"""Was die Seiten zu einem Prozess zeigen.

Ein Fehler in einer Definition betrifft nur die Prozesse, bei denen er auftritt: Statt ihres Stands erscheint ein Hinweis.
"""
import datetime
import logging
from dataclasses import dataclass, field
from itertools import groupby
from typing import Any

from django.core.exceptions import ValidationError
from django.forms import Media

from gartenberg.models import Process, ProcessMail, ProcessMailAttachment, ProcessStep
from gartenberg.processes import mails
from gartenberg.processes.definition import Info
from gartenberg.processes.diagram import STATUS_LABELS, Diagram, build_diagram
from gartenberg.processes.engine import (
    DONE, NOT_APPLICABLE, OPEN, NotAssessable, StepState, build_context, evaluate, reconcile,
)
from gartenberg.processes.forms import AbortForm, DueForm, MailForm, RecordForm, StepForm
from gartenberg.processes.registry import process_types

logger = logging.getLogger(__name__)


def type_label(process):
    definition = process_types.get(process.type)
    return definition.label if definition else process.type


def _assess(process, subjects=None):
    """Gleicht ab und gibt den Kontext und den Stand der Schritte zurück, `None`, wenn der Prozess damit endete."""
    context = build_context(process, subjects)
    if reconcile(process, context):
        if process.status != Process.RUNNING:
            return None
        context = build_context(process)
    return context, evaluate(context)


def _problem(process, error):
    """Hinweis, weshalb sich der Stand nicht zeigen lässt."""
    if isinstance(error, NotAssessable):
        return str(error)
    logger.error('Stand von Prozess %s («%s») nicht ermittelt', process.pk, process.type, exc_info=error)
    return 'Der Stand lässt sich wegen eines Fehlers nicht ermitteln.'


# Übersicht

@dataclass(frozen=True)
class RunningRow:
    process: Process
    label: str
    open_steps: list[StepState] = field(default_factory=list)
    done: int = 0
    applicable: int = 0
    problem: str = ''

    @property
    def next_due(self):
        return min((state.due for state in self.open_steps if state.due), default=datetime.date.max)


def running_rows(processes):
    """Gleicht die laufenden Prozesse ab und gibt jene zurück, die danach noch laufen, die früheste Fälligkeit zuerst."""
    rows = []
    processes = processes.filter(status=Process.RUNNING).select_related('assignee').prefetch_related('steps', 'mails')
    for key, group in groupby(processes.order_by('type', 'started_at', 'pk'), key=lambda process: process.type):
        group = list(group)
        subjects = _load_subjects(key, group)
        rows += [row for process in group if (row := _running_row(process, subjects))]
    return sorted(rows, key=lambda row: (row.next_due, row.process.started_at))


def _load_subjects(key, processes):
    """Alle Gegenstände einer Prozessart auf einmal; scheitert das, lädt sie jeder Prozess für sich und meldet es dort."""
    definition = process_types.get(key)
    try:
        return definition and definition.subjects([process.subject_id for process in processes])
    except Exception:
        return None


def _running_row(process, subjects):
    label = type_label(process)
    try:
        assessed = _assess(process, subjects)
    except Exception as error:
        return RunningRow(process, label, problem=_problem(process, error))
    if assessed is None:
        return None
    states = assessed[1].values()
    return RunningRow(
        process, label, open_steps=[state for state in states if state.status == OPEN],
        done=sum(state.status == DONE for state in states),
        applicable=sum(state.status != NOT_APPLICABLE for state in states))


# Ansicht eines Prozesses

@dataclass(frozen=True)
class Rejected:
    """Abgewiesene Eingabe, damit die Seite sie mit den Fehlern wieder zeigt."""
    form: str  # record, mail, due oder abort
    data: Any
    step_key: str = ''
    errors: ValidationError | None = None


@dataclass
class MailEntry:
    """Mail, die sich aus einem offenen Schritt versenden lässt."""
    label: str
    recipient: str
    completes: bool
    form: MailForm
    attachments: list[ProcessMailAttachment]
    template_missing: bool
    problem: str


@dataclass
class StepEntry:
    key: str
    label: str
    status: str
    status_label: str
    record: ProcessStep | None = None
    outcome: str = ''
    data: list[Info] = field(default_factory=list)
    sent: list[ProcessMail] = field(default_factory=list)
    # Ab hier nur in laufenden Prozessen
    state: StepState | None = None
    description: str = ''
    condition: str = ''
    info: list[Info] = field(default_factory=list)
    links: list[tuple[str, str]] = field(default_factory=list)
    obstacle: str | None = None
    can_reopen: bool = False
    forms: list = field(default_factory=list)  # Eingaben zum Schritt, falls es welche gibt
    can_complete: bool = False
    mail: MailEntry | None = None
    due_form: DueForm | None = None


@dataclass
class ProcessPage:
    process: Process
    label: str
    steps: list[StepEntry]
    info: list[Info] = field(default_factory=list)
    diagram: Diagram | None = None
    problem: str = ''
    abort_form: AbortForm | None = None

    @property
    def media(self):
        """Skripte des Editors, nur wenn er auf der Seite vorkommt."""
        return sum((entry.mail.form.media for entry in self.steps if entry.mail), Media())


def process_page(process, member, rejected=None):
    """Gleicht den Prozess ab und stellt zusammen, was seine Seite dem angemeldeten Mitglied zeigt."""
    abort_form = AbortForm(rejected.data if rejected and rejected.form == 'abort' else None)
    problem = ''
    if process.status == Process.RUNNING:
        try:
            if assessed := _assess(process):
                context, states = assessed
                return ProcessPage(
                    process, type_label(process), info=context.definition.info(context),
                    diagram=build_diagram(context.definition, states), abort_form=abort_form,
                    steps=[_step_entry(state, context, member, rejected) for state in states.values()] + _removed(context))
        except Exception as error:
            problem = _problem(process, error)
    records = [_record_entry(process, record) for record in process.steps.all()
               if record.completed_at or record.note or record.data or _sent(process, record.key)]
    return ProcessPage(process, type_label(process), records, info=_info(process), problem=problem, abort_form=abort_form)


def _info(process):
    """Informationen zu einem Prozess ohne Stand, soweit die Grundlage dafür noch vorhanden ist."""
    try:
        context = build_context(process)
        return context.definition.info(context)
    except NotAssessable:
        return []
    except Exception:
        logger.exception('Informationen zu Prozess %s («%s») nicht ermittelt', process.pk, process.type)
        return []


def _removed(context):
    """Erledigte Schritte, welche die Definition nicht mehr kennt."""
    return [_record_entry(context.process, record) for record in context.process.steps.all()
            if record.completed_at and context.definition.step(record.key) is None]


def _sent(process, step_key):
    return [mail for mail in process.mails.all() if mail.step_key == step_key]


def _record_entry(process, record):
    """Schritt so, wie er festgehalten ist."""
    definition = process_types.get(process.type)
    step = definition and definition.step(record.key)
    return StepEntry(
        record.key, record.label, DONE if record.completed_at else '',
        STATUS_LABELS[DONE] if record.completed_at else 'nicht erledigt', record=record,
        outcome=step.outcome_label(record.outcome) if step else record.outcome,
        data=(step and step.form or StepForm).describe(record.data), sent=_sent(process, record.key))


def _step_entry(state, context, member, rejected):
    step, record = state.step, state.record
    entry = StepEntry(
        step.key, step.label, state.status, STATUS_LABELS[state.status], record=record, state=state,
        description=step.description, condition=context.definition.condition_label(step),
        sent=context.mails(step.key),
        info=step.info(context) if step.info else [], links=step.links(context) if step.links else [])
    if record:
        entry.outcome = step.outcome_label(record.outcome)
        entry.data = (step.form or StepForm).describe(record.data)
    if state.status == DONE:
        entry.can_reopen = record.source != ProcessStep.AUTO
        return entry

    if rejected and rejected.step_key != step.key:
        rejected = None
    entry.due_form = DueForm(
        rejected.data if rejected and rejected.form == 'due' else None, auto_id=f'{step.key}-due-%s',
        initial={'date': record and record.custom_due})
    if state.status == OPEN:
        entry.obstacle = step.obstacle(context) if step.obstacle else None
        entry.can_complete = step.completable_by_hand and not entry.obstacle
        if step.completable_by_hand or step.form:
            entry.forms = _input_forms(step, context, rejected if rejected and rejected.form == 'record' else None)
        if step.mail and not entry.obstacle:
            entry.mail = _mail_entry(step, context, member, rejected if rejected and rejected.form == 'mail' else None)
    return entry


def _mail_entry(step, context, member, rejected):
    recipient = context.process.member
    subject, body = mails.prepare(context, step, member)
    # Fehler an den Feldern findet das Formular selbst, übrig bleibt der gescheiterte Versand
    error = rejected and not hasattr(rejected.errors, 'error_dict') and rejected.errors or None
    form = MailForm(
        rejected.data if rejected else None, auto_id=f'mail-{step.key}-%s', error=error,
        initial={'subject': subject, 'body': body, 'previous': len(context.mails(step.key))})
    return MailEntry(
        step.mail.label, f'{recipient.get_name()} <{recipient.email}>', step.mail.completes, form,
        mails.attachments(context, step), template_missing=not (subject and body), problem=mails.recipient_problem(recipient))


def _input_forms(step, context, rejected):
    record = context.record(step.key)
    fields = {'data': rejected.data if rejected else None, 'auto_id': f'{step.key}-%s'}
    forms = [RecordForm(step, errors=rejected and rejected.errors, initial={'note': record.note if record else ''},
                        **fields)]
    if step.form:
        forms.insert(0, step.form(initial=context.data(step.key), context=context, **fields))
    return forms
