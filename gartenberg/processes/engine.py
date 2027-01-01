"""Ablauf der Prozesse: Stand der Schritte, Abgleich mit den Betriebsdaten und die Handlungen.

Jede Handlung sperrt den Prozess und urteilt nach dem Stand, der danach gilt. Zwei gleichzeitige gelten deshalb
nacheinander, und die zweite wird abgewiesen, wenn sie nicht mehr passt.
"""
import datetime
import logging
from contextlib import contextmanager, suppress
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from gartenberg.models import Process, ProcessMail, ProcessStep
from gartenberg.processes import mails
from gartenberg.processes.access import can_manage
from gartenberg.processes.definition import Context, Step
from gartenberg.processes.forms import MailForm
from gartenberg.processes.registry import process_types

logger = logging.getLogger(__name__)

DEFAULT_PERIOD = datetime.timedelta(days=7)

DONE, OPEN, WAITING, NOT_APPLICABLE = 'done', 'open', 'waiting', 'not_applicable'


class ActionRejected(Exception):
    """Die Handlung ist nicht möglich, der Prozess bleibt unverändert; der Text ist für die handelnde Person."""


class StepNotOpen(ActionRejected):
    """Der Schritt ist nicht (mehr) offen."""


class NotAssessable(ActionRejected):
    """Der Stand lässt sich nicht beurteilen, weil Gegenstand, Mitglied oder Prozessart fehlen."""


@dataclass(frozen=True)
class StepState:
    step: Step
    status: str
    record: ProcessStep | None
    settled_at: datetime.datetime | None = None  # ab wann er Folgeschritte nicht mehr aufhält
    released_at: datetime.datetime | None = None  # nur bei offenen
    due: datetime.date | None = None  # nur bei offenen und wartenden
    overdue: bool = False

    @property
    def has_custom_due(self):
        return bool(self.record and self.record.custom_due)


# Beurteilen

def build_context(process, subjects=None):
    """Aktueller Stand eines Prozesses; `NotAssessable`, wenn die Grundlage dafür fehlt.

    `subjects` sind die bereits geladenen Gegenstände seiner Prozessart (`ProcessDefinition.subjects`).
    """
    definition = process_types.get(process.type)
    if definition is None:
        raise NotAssessable('Diese Prozessart gibt es nicht mehr.')
    if subjects is None:
        subjects = definition.subjects([process.subject_id])
    subject = subjects.get(process.subject_id)
    if process.member_id is None or subject is None:
        raise NotAssessable('Das Mitglied oder der Gegenstand dieses Prozesses ist nicht mehr vorhanden.')
    return Context(process, definition, subject)


def evaluate(context):
    """Stand aller Schritte eines laufenden Prozesses nach Schlüssel, in der Reihenfolge der Definition."""
    states = {}
    for step in context.definition.steps:
        states[step.key] = _assess(step, context, [states[key] for key in step.after])
    return states


def _assess(step, context, prerequisites):
    record = context.record(step.key)
    if record and record.completed_at:
        return StepState(step, DONE, record, settled_at=record.completed_at)
    if any(state.settled_at is None for state in prerequisites):
        return StepState(step, WAITING, record, due=_due(step, context, record))
    released_at = max((state.settled_at for state in prerequisites), default=context.process.started_at)
    if step.condition and not step.condition.test(context):
        return StepState(step, NOT_APPLICABLE, record, settled_at=released_at)
    due = _due(step, context, record, released_at)
    return StepState(
        step, OPEN, record, released_at=released_at, due=due, overdue=due is not None and due <= context.today)


def _due(step, context, record, released_at=None):
    if record and record.custom_due:
        return record.custom_due
    if step.due:
        return step.due(context)
    return timezone.localdate(released_at) + DEFAULT_PERIOD if released_at else None


# Abgleichen

def reconcile(process, context=None):
    """Bringt einen laufenden Prozess auf den Stand der Betriebsdaten und gibt zurück, ob sich etwas änderte.

    `process` ist danach aktuell, ein mitgegebener `context` nicht mehr, wenn sich etwas änderte.

    Gesperrt und geschrieben wird nur, wenn es etwas zu ändern gibt: Die Seiten rufen dies bei jedem Öffnen auf.
    """
    if process.status != Process.RUNNING or not _needs_change(context or build_context(process)):
        return False
    with transaction.atomic():
        locked = Process.objects.select_for_update().get(pk=process.pk)
        # Ein gleichzeitiger Abgleich kann ihn inzwischen beendet haben
        changed = locked.status == Process.RUNNING and _settle(locked)
    process.refresh_from_db()
    return changed


def _needs_change(context):
    states = evaluate(context)
    return bool(context.definition.obsolete(context) or _detected(context, states) or _is_complete(states))


def _settle(process):
    """Gleicht den gesperrten Prozess ab und gibt zurück, ob sich etwas änderte."""
    context = build_context(process)
    if reason := context.definition.obsolete(context):
        _end(process, Process.ABORTED, end_reason=reason, abort_report_pending=True)
        return True
    changed = False
    # Jeder Durchgang erledigt mindestens einen Schritt und gibt damit vielleicht weitere frei
    while detected := _detected(context, states := evaluate(context)):
        for step in detected:
            _save_record(process, step, completed_at=timezone.now(), source=ProcessStep.AUTO)
        context = build_context(process)
        changed = True
    if _is_complete(states):
        _end(process, Process.COMPLETED)
        changed = True
    return changed


def _detected(context, states):
    return [state.step for state in states.values()
            if state.status == OPEN and state.step.detect and state.step.detect(context)]


def _is_complete(states):
    return all(state.settled_at for state in states.values())


def _end(process, status, **fields):
    process.status, process.ended_at = status, timezone.now()
    for name, value in fields.items():
        setattr(process, name, value)
    process.save(update_fields=['status', 'ended_at', *fields])


def _save_record(process, step, **fields):
    ProcessStep.objects.update_or_create(process=process, key=step.key, defaults={'label': step.label, **fields})


# Handlungen. Ungültige Eingaben lösen `ValidationError` mit den Meldungen je Feld aus, alles andere `ActionRejected`

def complete_step(process, key, user, outcome='', note='', data=None):
    """Erledigt einen offenen Schritt von Hand; `data` sind die Eingaben zu `Step.form`."""
    with _running(process) as locked:
        context, step = _open_step(locked, key)
        if not step.completable_by_hand:
            raise ActionRejected(f'«{step.label}» lässt sich nicht von Hand erledigen.')
        if obstacle := step.obstacle and step.obstacle(context):
            raise ActionRejected(obstacle)
        fields, errors = _clean(step, context, note, data)
        errors |= _check_outcome(step, outcome, fields['note'])
        if errors:
            raise ValidationError(errors)
        _save_record(locked, step, **fields, outcome=outcome, completed_at=timezone.now(), completed_by=user,
                     completed_by_name=user.member.get_name(), source=ProcessStep.MANUAL)


def save_step(process, key, note='', data=None):
    """Hält Angaben und Notiz eines offenen Schritts fest, ohne ihn zu erledigen."""
    with _running(process) as locked:
        context, step = _open_step(locked, key)
        fields, errors = _clean(step, context, note, data)
        if errors:
            raise ValidationError(errors)
        _save_record(locked, step, **fields)


def send_mail(process, key, user, data):
    """Versendet die Mail eines offenen Schritts und erledigt ihn, falls so definiert; `data` sind die Eingaben zu `MailForm`.

    Der Vermerk folgt nach dem Versand statt davor: So bleibt bei einem Fehler der Eintrag im Protokoll der beobachteten
    Adressen erhalten. Abgeglichen wird vorher, denn ein Fehler danach machte den Vermerk einer versendeten Mail
    rückgängig; was sie auslöst, holt das nächste Öffnen der Seite nach.
    """
    with _locked(process) as locked:
        _settle(locked)
        if locked.status != Process.RUNNING:
            raise ActionRejected('Der Prozess ist inzwischen beendet.')
        context, step = _open_step(locked, key)
        if step.mail is None:
            raise ActionRejected(f'«{step.label}» sieht keine Mail vor.')
        if problem := step.obstacle and step.obstacle(context) or mails.recipient_problem(locked.member):
            raise ActionRejected(problem)
        form = MailForm(data)
        if not form.is_valid():
            raise ValidationError(form.errors.as_data())
        if form.cleaned_data['previous'] != len(context.mails(key)):
            raise ActionRejected(f'Aus «{step.label}» ging inzwischen bereits eine Mail hinaus.')
        subject, attachments = form.cleaned_data['subject'], mails.attachments(context, step)
        sent = _deliver(locked, mails.compose(locked.member, subject, form.cleaned_data['body'], attachments))
        if sent:
            now, name = timezone.now(), user.member.get_name()
            ProcessMail.objects.create(
                process=locked, step_key=key, sent_at=now, sent_by=user, sent_by_name=name, subject=subject,
                attachments=[attachment.name for attachment in attachments])
            _save_record(locked, step, **({
                'completed_at': now, 'completed_by': user, 'completed_by_name': name, 'source': ProcessStep.MAIL,
            } if step.mail.completes else {}))
    if not sent:
        raise ValidationError('Die Mail liess sich nicht versenden. Der Schritt ist weiterhin offen.')


def _deliver(process, message):
    """Gibt zurück, ob der Mailserver die Mail angenommen hat."""
    try:
        return bool(message.send())  # 0, wenn im Debug-Modus die Whitelist die Adresse entfernt
    except Exception:
        logger.exception('Mail aus Prozess %s («%s») nicht versendet', process.pk, process.type)
        return False


def reopen_step(process, key):
    """Öffnet einen Schritt wieder, den jemand erledigt hat. Angaben und Notiz bleiben, der Ausgang entfällt."""
    with _running(process) as locked:
        state = _step_state(build_context(locked), key)
        if state.status != DONE:
            raise ActionRejected(f'«{state.step.label}» ist nicht erledigt.')
        if state.record.source == ProcessStep.AUTO:
            raise ActionRejected(f'«{state.step.label}» wurde automatisch erkannt und lässt sich nicht wieder öffnen.')
        _save_record(locked, state.step, completed_at=None, completed_by=None, completed_by_name='', source='',
                     outcome='')


def set_custom_due(process, key, date):
    """Setzt die eigene Frist eines nicht erledigten Schritts, mit `None` gilt wieder die Regel."""
    with _running(process) as locked:
        state = _step_state(build_context(locked), key)
        if state.status == DONE:
            raise StepNotOpen(f'«{state.step.label}» ist bereits erledigt.')
        _save_record(locked, state.step, custom_due=date)


def assign(process, member):
    """Weist den Prozess einem Mitglied zu, mit `None` niemandem."""
    with _running(process) as locked:
        if member and not can_manage(member.user):
            raise ActionRejected(f'{member.get_name()} hat keinen Zugriff auf die Prozesse.')
        locked.assignee = member
        locked.save(update_fields=['assignee'])


def abort(process, reason):
    with _running(process) as locked:
        if not reason.strip():
            raise ValidationError({'reason': 'Bitte den Abbruch begründen.'})
        _end(locked, Process.ABORTED, end_reason=reason.strip())


def delete(process):
    """Löscht einen beendeten Prozess. Besteht sein Anlass weiterhin, startet er neu."""
    with transaction.atomic():
        locked = Process.objects.select_for_update().get(pk=process.pk)
        if locked.status == Process.RUNNING:
            raise ActionRejected('Ein laufender Prozess lässt sich nicht löschen.')
        locked.delete()


@contextmanager
def _locked(process):
    """Sperrt den laufenden Prozess bis zum Ende der Transaktion."""
    with transaction.atomic():
        locked = Process.objects.select_for_update().get(pk=process.pk)
        if locked.status != Process.RUNNING:
            raise ActionRejected('Der Prozess ist bereits beendet.')
        yield locked


@contextmanager
def _running(process):
    """Sperrt den laufenden Prozess für eine Handlung und gleicht ihn danach ab, alles in einer Transaktion."""
    with _locked(process) as locked:
        yield locked
        if locked.status == Process.RUNNING:
            with suppress(NotAssessable):  # zuweisen lässt er sich trotzdem
                _settle(locked)


def _step_state(context, key):
    state = evaluate(context).get(key)
    if state is None:
        raise StepNotOpen('Diesen Schritt gibt es nicht mehr.')
    return state


def _open_step(process, key):
    context = build_context(process)
    state = _step_state(context, key)
    if state.status != OPEN:
        reason = {DONE: 'bereits erledigt', WAITING: 'noch nicht an der Reihe', NOT_APPLICABLE: 'nicht zutreffend'}
        raise StepNotOpen(f'«{state.step.label}» ist {reason[state.status]}.')
    return context, state.step


def _clean(step, context, note, data):
    """Zu speichernde Felder und Fehler je Eingabefeld."""
    fields = {'note': note.strip()}
    if step.form is None:
        return fields, {}
    form = step.form(data or {}, context=context)
    errors = form.errors.as_data()
    return {**fields, 'data': form.cleaned_data}, errors


def _check_outcome(step, key, note):
    if not step.outcomes and not key:
        return {}
    outcome = next((outcome for outcome in step.outcomes if outcome.key == key), None)
    if outcome is None:
        return {'outcome': 'Bitte einen Ausgang wählen.'}
    if outcome.note_required and not note:
        return {'note': f'«{outcome.label}» verlangt eine Begründung.'}
    return {}
