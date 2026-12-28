"""Nachholen von Arbeitseinsätzen: Übersicht pro Jahr und Eintragen.

Fehlen einem Abo am Jahresende Einsätze, wird ihm für das Folgejahr je fehlendem Einsatz ein Bestandteil aus dem
Paket «Einsatz nachholen» zugewiesen. juntagrico rechnet ihn zum Soll des Abos, zeigt aber nirgends, wer wie viel
nachholen muss.
"""
import datetime

from crispy_forms.helper import FormHelper
from crispy_forms.layout import Submit
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, F, Min, OuterRef, Q, Subquery
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.functional import cached_property
from django.views.generic import ListView

from juntagrico.entity.member import Member
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico.entity.subtypes import SubscriptionType
from juntagrico.forms.account import MemberSelect2Widget
from juntagrico.util.auth import MultiplePermissionsRequiredMixin
from juntagrico.util.temporal import get_business_date_range, get_business_year

MAX_PER_ENTRY = 10

STATUS_DONE = {'key': 'done', 'order': 2, 'css': 'text-success', 'label': 'Alle benötigten Einsätze geleistet'}
STATUS_CAUGHT_UP = {
    'key': 'caught-up', 'order': 1, 'css': 'text-warning',
    'label': 'Mindestens die nachzuholenden Einsätze geleistet, aber noch nicht alle benötigten',
}
STATUS_OPEN = {
    'key': 'open', 'order': 0, 'css': 'text-danger', 'label': 'Noch nicht so viele Einsätze geleistet, wie nachzuholen sind',
}
STATUSES = (STATUS_DONE, STATUS_CAUGHT_UP, STATUS_OPEN)


def catch_up_status(done, required, catch_up):
    if done >= required:
        return STATUS_DONE
    if done >= catch_up:
        return STATUS_CAUGHT_UP
    return STATUS_OPEN


# --- Abfragen ----------------------------------------------------------

def all_catch_up_parts():
    """Alle Nachholeinsätze, ohne nie aktivierte und solche, die juntagrico mangels Laufzeit nicht zählt."""
    return SubscriptionPart.objects.filter(
        Q(deactivation_date__isnull=True) | Q(deactivation_date__gt=F('activation_date')),
        type__bundle__long_name__iexact=settings.CATCH_UP_BUNDLE_NAME,
        activation_date__isnull=False,
    )


def catch_up_parts(year):
    """Nachholeinsätze eines Geschäftsjahres.

    Massgebend ist das Deaktivierungsdatum und nicht die Laufzeit: von Hand erfasste Bestandteile für das nächste
    Jahr beginnen oft schon am Tag der Erfassung im Dezember. Ohne Deaktivierungsdatum fordert juntagrico den
    Einsatz jedes Jahr.
    """
    start, end = get_business_date_range(year)
    return all_catch_up_parts().filter(
        Q(deactivation_date__range=(start, end)) | Q(deactivation_date__isnull=True, activation_date__lte=end)
    )


def available_years():
    """Vom ältesten Jahr mit einem Nachholeinsatz bis heute; das nächste nur, wenn dafür etwas eingetragen ist."""
    current = get_business_year()
    parts = all_catch_up_parts()
    first_dates = parts.aggregate(
        ended=Min('deactivation_date'),
        open=Min('activation_date', filter=Q(deactivation_date__isnull=True)),
    ).values()
    first = min([current, *(get_business_year(date) for date in first_dates if date)])
    has_next = parts.filter(deactivation_date__range=get_business_date_range(current + 1)).exists()
    return list(range(first, current + 1 + has_next))


def subscriptions_to_catch_up(year):
    """Abos mit Nachholeinsätzen im Jahr, annotiert mit `catch_up_count`, `required_assignments`,
    `assignment_count` (bis und mit heute) und `planned_assignment_count` (danach)."""
    start, end = get_business_date_range(year)
    today = datetime.date.today()
    parts = catch_up_parts(year)
    # Subquery statt Join: ein Filter über parts würde das von juntagrico aus denselben Zeilen summierte Soll verfälschen
    count = parts.filter(subscription=OuterRef('pk')).order_by().values('subscription').annotate(n=Count('pk')).values('n')
    return (
        Subscription.objects.filter(pk__in=parts.values('subscription'))
        .annotate_required_assignments(start, end)
        # Liegt das Jahr ganz in der Vergangenheit oder Zukunft, ist einer der beiden Zeiträume leer und ergibt 0
        .annotate_assignment_counts(start, min(end, today))
        .annotate_assignment_counts(max(start, today + datetime.timedelta(days=1)), end, prefix='planned_')
        .annotate(catch_up_count=Subquery(count))
        .cache_members()
        .order_by('primary_member__first_name', 'primary_member__last_name', 'pk')
    )


# --- Eintragen ---------------------------------------------------------

def catch_up_type():
    """Der Abo-Typ für einen Nachholeinsatz oder None, wenn er in der Datenverwaltung nicht eindeutig ist."""
    types = list(SubscriptionType.objects.filter(
        bundle__long_name__iexact=settings.CATCH_UP_BUNDLE_NAME, required_assignments=1,
    )[:2])
    return types[0] if len(types) == 1 else None


def part_period(subscription, year):
    """Laufzeit eines Nachholeinsatzes: das Geschäftsjahr, begrenzt auf die Laufzeit des Abos.

    None, wenn das Abo im Jahr nicht läuft oder bereits beendet ist.
    """
    start, end = get_business_date_range(year)
    sub_end = subscription.deactivation_date or (subscription.end_date if subscription.canceled else None)
    if sub_end and sub_end < datetime.date.today():
        return None
    start = max(start, subscription.activation_date)
    end = min(end, sub_end) if sub_end else end
    # Bestandteile, die am selben Tag beginnen und enden, zählt juntagrico nicht
    return (start, end) if start < end else None


def running_subscriptions(member, year):
    """Aktivierte Abos, denen die Person im Jahr angehört, mit der Laufzeit für einen Nachholeinsatz."""
    start, end = get_business_date_range(year)
    memberships = member.subscriptionmembership_set.filter(
        Q(leave_date__isnull=True) | Q(leave_date__gte=max(start, datetime.date.today())),
        join_date__lte=end, subscription__activation_date__isnull=False,
    )
    subscriptions = Subscription.objects.filter(pk__in=memberships.values('subscription'))
    return [(sub, period) for sub in subscriptions if (period := part_period(sub, year))]


class CatchUpForm(forms.Form):
    member = forms.ModelChoiceField(Member.objects.none(), label='Person', widget=MemberSelect2Widget)
    year = forms.TypedChoiceField(label='Jahr', coerce=int)
    amount = forms.IntegerField(label='Anzahl Einsätze', min_value=1, max_value=MAX_PER_ENTRY, initial=1)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['member'].queryset = Member.objects.active()
        current = get_business_year()
        self.fields['year'].choices = [(year, year) for year in (current, current + 1)]
        self.helper = FormHelper()
        self.helper.form_id = 'catch-up-form'
        self.helper.add_input(Submit('submit', 'Eintragen'))

    def clean(self):
        cleaned_data = super().clean()
        member, year = cleaned_data.get('member'), cleaned_data.get('year')
        if member and year:
            running = running_subscriptions(member, year)
            if not running:
                self.add_error('member', ValidationError(f'{member} hat {year} kein laufendes, aktiviertes Abo.'))
            elif len(running) > 1:
                self.add_error('member', ValidationError(
                    f'{member} hat {year} mehrere Abos. Bitte den Bestandteil «{settings.CATCH_UP_BUNDLE_NAME}» in der '
                    'Datenverwaltung beim richtigen Abo erfassen.'
                ))
            else:
                self.subscription, self.period = running[0]
        return cleaned_data

    @property
    def covers_whole_year(self):
        return self.period == get_business_date_range(self.cleaned_data['year'])

    @transaction.atomic
    def save(self, part_type, user):
        start, end = self.period
        for _ in range(self.cleaned_data['amount']):
            # Einzeln speichern: juntagrico prüft die Daten in pre_save, das bulk_create auslässt. Kündigung und
            # Ende von Anfang an setzen, sonst zählt der Einsatz auch im Folgejahr.
            part = SubscriptionPart.objects.create(
                subscription=self.subscription, type=part_type,
                activation_date=start, cancellation_date=datetime.date.today(), deactivation_date=end,
            )
            LogEntry.objects.create(
                user=user, content_type=ContentType.objects.get_for_model(part), object_id=part.pk,
                object_repr=str(part)[:200], action_flag=ADDITION,
                change_message=f'Nachholeinsatz {self.cleaned_data["year"]} für Abo {self.subscription.pk}',
            )


# --- Seite -------------------------------------------------------------

class CatchUpView(MultiplePermissionsRequiredMixin, ListView):
    # wie juntagricos AssignmentsView und der Menüpunkt
    permission_required = [['juntagrico.view_assignment', 'juntagrico.change_assignment']]
    template_name = 'gartenberg/catch_up.html'

    @cached_property
    def years(self):
        return available_years()

    @cached_property
    def year(self):
        raw = self.request.GET.get('year', '')
        return next((year for year in self.years if str(year) == raw), get_business_year())

    @cached_property
    def part_type(self):
        return catch_up_type()

    @property
    def can_add(self):
        return self.request.user.has_perm('juntagrico.add_subscriptionpart')

    def get_queryset(self):
        return subscriptions_to_catch_up(self.year)

    def get_context_data(self, **kwargs):
        if self.can_add and self.part_type:
            kwargs.setdefault('form', CatchUpForm(initial={'year': max(self.year, get_business_year())}))
        context = super().get_context_data(
            years=self.years, year=self.year, statuses=STATUSES, bundle_name=settings.CATCH_UP_BUNDLE_NAME,
            missing_type=self.can_add and not self.part_type, **kwargs,
        )
        for subscription in context['object_list']:
            subscription.catch_up_status = catch_up_status(
                subscription.assignment_count, subscription.required_assignments, subscription.catch_up_count,
            )
        return context

    def post(self, request, *args, **kwargs):
        if not self.can_add:
            raise PermissionDenied
        if not self.part_type:
            return self.get(request, *args, **kwargs)  # zeigt den Hinweis auf die fehlende Konfiguration
        form = CatchUpForm(request.POST)
        if not form.is_valid():
            self.object_list = self.get_queryset()
            return self.render_to_response(self.get_context_data(form=form))
        form.save(self.part_type, request.user)
        self._add_message(form)
        return redirect(f'{reverse("manage-assignments-catch-up")}?year={form.cleaned_data["year"]}')

    def _add_message(self, form):
        year, amount = form.cleaned_data['year'], form.cleaned_data['amount']
        total = catch_up_parts(year).filter(subscription=form.subscription).count()
        messages.success(
            self.request,
            f'{form.cleaned_data["member"]}: {amount} {"Einsatz" if amount == 1 else "Einsätze"} zum Nachholen für '
            f'{year} eingetragen, insgesamt {total}.',
        )
        if not form.covers_whole_year:
            messages.warning(
                self.request,
                f'Das Abo läuft {year} nicht das ganze Jahr. Die benötigten Einsätze steigen deshalb nur anteilig.',
            )
