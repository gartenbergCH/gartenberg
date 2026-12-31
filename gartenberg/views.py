"""Einsatzliste mit den eingeschriebenen Personen.

juntagrico zeigt die Angemeldeten eines Einsatzes nur im Detail dieses einen Einsatzes.
Für die Koordination der Ernteverteilung (Abpacken, Leitung Abpacken, Verteilfahrten) und
der Setzlingsfahrten braucht es den Überblick über mehrere Einsätze hinweg — ohne ihn
werden diese Angaben parallel in Excel geführt.
"""
import logging

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import OuterRef, Subquery
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import TemplateView

from import_export import resources
from import_export.fields import Field
from import_export.formats.base_formats import CSV

from juntagrico.entity.jobs import ActivityArea, Job, JobType
from juntagrico.entity.membership import Membership
from juntagrico.entity.subs import Subscription
from juntagrico.util.auth import MultiplePermissionsRequiredMixin
from juntagrico.util.string import int_array_decompress
# Vor views.manage nötig: das Modul greift auf forms.membership zu, ohne es selbst zu importieren
import juntagrico.forms.membership  # noqa: F401
from juntagrico.view_decorators import requires_permission_to_contact
from juntagrico.views.email import count_recipients, email_view
from juntagrico.views.manage import ShareCanceledView, ShareView, SubscriptionView
from juntagrico_assignment_request.models import AssignmentRequest

from gartenberg import tellidepot
from gartenberg.brevo import blocked
from gartenberg.brevo.accounts import SetupError, is_enabled
from gartenberg.brevo.client import BrevoError
from gartenberg.email_forms import CategoryEmailForm, CategoryRecipientsForm

logger = logging.getLogger(__name__)

# Präfixe der Filterwerte im Auswahlfeld. Tätigkeitsbereiche und Einsatzarten teilen sich
# ein einziges Feld, deshalb muss der Wert seine Art mittragen.
AREA_SCOPE = 'area'
TYPE_SCOPE = 'type'


def _parse_scope(raw):
    """Zerlegt einen Filterwert 'area:<id>' bzw. 'type:<id>' in (Art, Id).

    Unbrauchbare Werte gelten als "kein Filter". So quittiert weder ein Tippfehler in der
    URL noch ein Lesezeichen auf einen inzwischen gelöschten Bereich die Seite mit einem
    Fehler; die Nutzerin sieht stattdessen wieder alle Einsätze.
    """
    scope, _, raw_id = (raw or '').partition(':')
    if scope in (AREA_SCOPE, TYPE_SCOPE) and raw_id.isdigit():
        return scope, int(raw_id)
    return None, None


def _participants(job):
    """Eingeschriebene Personen eines Einsatzes, je Mitglied genau ein Eintrag.

    Wer mehrere Plätze belegt, hat dafür mehrere Assignments und würde sonst mehrfach
    in der Liste stehen.
    """
    by_member = {}
    for assignment in job.assignment_set.all():
        entry = by_member.setdefault(assignment.member_id, {'member': assignment.member, 'slots': 0})
        entry['slots'] += 1
    return sorted(by_member.values(), key=lambda e: (e['member'].last_name, e['member'].first_name))


def _scope_choices():
    """Auswahl für das Filterfeld: erst die Tätigkeitsbereiche, dann die Einsatzarten.

    Die Einträge stammen aus der Datenbank statt aus einer Liste im Code, damit eine
    umbenannte oder neue Einsatzart die Liste nicht stillschweigend leert.
    """
    areas = ActivityArea.objects.order_by('sort_order', 'name')
    job_types = (
        JobType.objects.exclude(name__startswith=AssignmentRequest.JOB_NAME_PREFIX)
        .select_related('activityarea')
        .order_by('activityarea__sort_order', 'name')
    )
    return [
        ('Tätigkeitsbereiche', [
            {'value': f'{AREA_SCOPE}:{area.id}', 'label': area.name}
            for area in areas
        ]),
        ('Einsatzarten', [
            {'value': f'{TYPE_SCOPE}:{job_type.id}',
             'label': f'{job_type.activityarea.name} – {job_type.get_name}'}
            for job_type in job_types
        ]),
    ]


class JobParticipantsView(MultiplePermissionsRequiredMixin, TemplateView):
    # wie juntagricos AssignmentsView und der Menüpunkt
    permission_required = [['juntagrico.view_assignment', 'juntagrico.change_assignment']]
    template_name = 'gartenberg/job_participants.html'

    def get_context_data(self, **kwargs):
        scope, scope_id = _parse_scope(self.request.GET.get('scope'))
        return super().get_context_data(
            rows=[{'job': job, 'participants': _participants(job)} for job in _upcoming_jobs(scope, scope_id)],
            scope_choices=_scope_choices(),
            selected_scope=f'{scope}:{scope_id}' if scope else '',
            **kwargs,
        )


def _upcoming_jobs(scope, scope_id):
    # Ab Tagesbeginn statt ab "jetzt": ein Einsatz von heute Morgen gehört noch auf die
    # Liste, solange der Tag läuft.
    since = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    jobs = (
        Job.objects.filter(time__gte=since)
        # Einsatzmeldungen (juntagrico-assignment-request) erzeugen im Hintergrund je einen
        # Einsatz. Sie sind nicht ausgeschrieben, es meldet sich niemand dafür an — auf der
        # Koordinationsliste wären sie nur Rauschen. juntagrico-assignment-request blendet
        # sie im Django-Admin über dieselbe Beziehung aus.
        .exclude(assignment__assignmentrequest__isnull=False)
        .order_by('time')
        .prefetch_related('assignment_set__member')
    )
    if scope == AREA_SCOPE:
        return jobs.in_areas([scope_id])
    if scope == TYPE_SCOPE:
        return jobs.filter(RecuringJob___type=scope_id)
    return jobs


# --- Rundmail nach Abokategorie ---------------------------------------

@requires_permission_to_contact
@csrf_exempt
def email_write(request):
    """Wie juntagrico.views.email.write, aber mit dem Feld "Abokategorien"."""
    initial = {
        'to_jobs': [request.GET.get('job')],
        'to_members': int_array_decompress(request.GET.get('members', '') or request.POST.get('members', '')),
    }
    if 'members' in request.POST:
        # Vorbefüllen per POST verhält sich wie GET (Vorgabe von juntagrico, kein Versand)
        request.method = 'GET'
    return email_view(request, CategoryEmailForm, initial)


@requires_permission_to_contact
@csrf_exempt
def email_count_recipients(request):
    form = CategoryRecipientsForm(request.user.member, data=request.GET or request.POST)
    return count_recipients(request, form)


def _csv_safe(value):
    """Entschärft Werte, die Excel als Formel ausführen würde (CSV-Injection)."""
    value = '' if value is None else str(value)
    if value.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'" + value
    return value


class SubscriptionExportResource(resources.Resource):
    """Spalten des Abo-Exports; Namen sind die des Hauptbezügers (`None` ergibt leere Felder)."""
    id = Field(attribute='id', column_name='AboId')
    depot = Field(column_name='Deptname')
    activation_date = Field(column_name='Aktivierungsdatum')
    first_name = Field(column_name='Vorname')
    last_name = Field(column_name='Nachname')
    content = Field(column_name='Inhalt')

    class Meta:
        export_order = ('id', 'depot', 'activation_date', 'first_name', 'last_name', 'content')

    def dehydrate_id(self, sub):
        return sub.id

    def dehydrate_depot(self, sub):
        return _csv_safe(sub.depot.name if sub.depot else '')

    def dehydrate_activation_date(self, sub):
        return sub.activation_date.strftime('%Y-%m-%d') if sub.activation_date else ''

    def dehydrate_first_name(self, sub):
        return _csv_safe(sub.primary_member.first_name if sub.primary_member else '')

    def dehydrate_last_name(self, sub):
        return _csv_safe(sub.primary_member.last_name if sub.primary_member else '')

    def dehydrate_content(self, sub):
        return _csv_safe('; '.join(sub.content_strings()))


class SubscriptionExportView(MultiplePermissionsRequiredMixin, View):
    """CSV-Export der Abo-Übersicht (`/manage/subscription`): eine Zeile pro aktivem Abo.

    Berechtigung und Umfang entsprechen juntagricos `SubscriptionView`. Vor- und Nachname
    sind die des Hauptbezügers; weitere Mitglieder des Abos werden nicht exportiert.
    """
    permission_required = SubscriptionView.permission_required

    def get(self, request):
        queryset = Subscription.objects.active().prefetch_for_list().select_related('depot').order_by('id')
        dataset = SubscriptionExportResource().export(queryset)
        # Semikolon und UTF-8 mit BOM, damit Excel (de-CH) Spalten und Umlaute richtig liest
        content = '\ufeff' + CSV().export_data(dataset, delimiter=';')
        response = HttpResponse(content, content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="abos-{timezone.localdate():%Y-%m-%d}.csv"'
        return response


# --- Anteilschein-Listen mit Spalten «Ausgeliehen» und «Mitgliedschaftsjahre» ---

class ShareLoanListMixin:
    """Lädt das Flag «Ausgeliehen» mit, damit die Spalte keine Abfrage pro Zeile auslöst."""
    def get_queryset(self):
        queryset = super().get_queryset()
        if callable(queryset):  # juntagrico hinterlegt die Abfrage als Methode, damit sie pro Aufruf neu entsteht
            queryset = queryset()
        return queryset.select_related('share_loan')


class ActiveSharesView(ShareLoanListMixin, ShareView):
    """Liefert zusätzlich, seit wann die Person Mitglied ist (Spalte «Mitgliedschaftsjahre»)."""
    def get_queryset(self):
        # Unterabfrage statt Join: Beendete Mitgliedschaften würden sonst Zeilen verdoppeln
        active_membership = Membership.objects.active().filter(account=OuterRef('member'))
        return super().get_queryset().annotate(
            membership_since=Subquery(active_membership.values('activation_date')[:1]))


class CanceledSharesView(ShareLoanListMixin, ShareCanceledView):
    pass


# --- Tellidepot ---------------------------------------------------------

class TellidepotView(PermissionRequiredMixin, TemplateView):
    """Mitglieder des Depots Aarau Telli mit ihrem Status im WhatsApp-Chat; ändert keine Daten."""
    permission_required = 'gartenberg.manage_tellidepot'
    template_name = 'gartenberg/tellidepot.html'

    def get_context_data(self, **kwargs):
        try:
            kwargs['overview'] = tellidepot.chat_overview(timezone.localdate())
        except tellidepot.TellidepotMissing as error:
            kwargs['missing'] = error
        return super().get_context_data(depot_name=settings.TELLIDEPOT_NAME, **kwargs)


class TellidepotConfirmForm(forms.Form):
    """Angaben eines Knopfs: Aktion, Person und die Nummer, die beim Klick angezeigt war."""
    action = forms.ChoiceField(choices=tellidepot.Action.choices)
    person = forms.CharField()
    number = forms.CharField(required=False)


class TellidepotConfirmView(PermissionRequiredMixin, View):
    permission_required = 'gartenberg.manage_tellidepot'

    def post(self, request):
        form = TellidepotConfirmForm(request.POST)
        try:
            if not form.is_valid():
                raise tellidepot.OutdatedConfirmation
            person = tellidepot.confirm(today=timezone.localdate(), **form.cleaned_data)
        except (tellidepot.OutdatedConfirmation, tellidepot.TellidepotMissing):
            messages.warning(request, 'Nicht übernommen: Die Angaben haben sich inzwischen geändert. '
                                      'Hier ist der aktuelle Stand.')
        else:
            label = tellidepot.Action(form.cleaned_data['action']).label
            messages.success(request, f'{person.name}: «{label}» vermerkt.')
        return redirect('manage-depot-telli')


class ContactSyncView(PermissionRequiredMixin, TemplateView):
    """Blockierte Kontakte bei Brevo, bei jedem Aufruf frisch gelesen; ändert nichts."""
    permission_required = 'gartenberg.view_contact_sync'
    template_name = 'gartenberg/contact_sync.html'

    def get_context_data(self, **kwargs):
        if not is_enabled():
            return super().get_context_data(disabled=True, **kwargs)
        try:
            kwargs['entries'] = blocked.load_overview()
        except SetupError:
            kwargs['not_set_up'] = True
        except BrevoError as error:
            logger.warning('Blockierte Kontakte nicht geladen: %s', error)
            kwargs['failed'] = True
        return super().get_context_data(**kwargs)
