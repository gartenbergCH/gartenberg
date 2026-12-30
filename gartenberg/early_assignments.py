"""Verfrühte Arbeitseinsätze: vor Abobeginn geleistet und deshalb keinem Abo angerechnet (openspec: early-assignments).

Gespeichert ist nur die Bestätigung eines Nachtrags (`EarlyAssignmentEntry`). Welche Einsätze verfrüht sind, ergibt sich
bei jedem Aufruf aus den aktuellen Daten.
"""
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import Exists, F, OuterRef, Q, Subquery, Value
from django.db.models.functions import Coalesce, NullIf, TruncDate
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View
from django.views.generic import ListView

from juntagrico.entity.jobs import Assignment
from juntagrico.entity.member import SubscriptionMembership
from juntagrico.util.auth import MultiplePermissionsRequiredMixin

from gartenberg.jobs.recipients import mail_to_permission
from gartenberg.models import EarlyAssignmentEntry


class NoLongerEarly(Exception):
    """Der Einsatz ist gelöscht oder erfüllt die Bedingungen nicht mehr."""


# --- Abfrage -----------------------------------------------------------

def early_assignments():
    """Verfrühte Einsätze mit `subscription_start`, `title` und `is_open`.

    Gegenstück zu juntagricos `assignments_in_subscription_membership`: Beitritts- und Austrittstag zählen als beteiligt,
    anders als bei `SubscriptionMembership.objects.joined()`.
    """
    memberships = SubscriptionMembership.objects.filter(member=OuterRef('member'))
    return (
        Assignment.objects.filter(job__canceled=False, job__time__lte=timezone.now())
        .annotate(
            day=TruncDate('job__time'),
            subscription_start=Subquery(
                memberships.filter(join_date__gt=OuterRef('day')).order_by('join_date').values('join_date')[:1]),
            # wie `get_name`; über `job.type` bräuchte es je Einsatz eine Abfrage
            title=Coalesce(
                NullIf('job__recuringjob__type__displayed_name', Value('')), 'job__recuringjob__type__name',
                NullIf('job__onetimejob__displayed_name', Value('')), 'job__onetimejob__name'),
            is_open=Q(early_entry__isnull=True),
        )
        .filter(
            ~Exists(memberships.filter(Q(leave_date__isnull=True) | Q(leave_date__gte=OuterRef('day')),
                                       join_date__lte=OuterRef('day'))),
            subscription_start__isnull=False,
        )
        .select_related('job', 'member', 'early_entry')
    )


# --- Bestätigen --------------------------------------------------------

def confirm_entry(assignment_id, user):
    """Vermerkt den Nachtrag und gibt zurück, ob er neu ist; ein bestehender Vermerk bleibt unverändert."""
    if EarlyAssignmentEntry.objects.filter(assignment=assignment_id).exists():
        return False
    if not early_assignments().filter(pk=assignment_id).exists():
        raise NoLongerEarly
    member = getattr(user, 'member', None)
    _, created = EarlyAssignmentEntry.objects.get_or_create(assignment_id=assignment_id, defaults={
        'confirmed_at': timezone.now(),
        'confirmed_by': user,
        'confirmed_by_name': member.get_name() if member else user.get_username(),
    })
    return created


# --- Tägliche Meldung --------------------------------------------------

def report_early_assignments(log):
    """Mailt die offenen verfrühten Einsätze, täglich, bis sie bestätigt sind."""
    assignments = list(early_assignments().filter(is_open=True).order_by('job__time', 'pk'))
    if not assignments:
        return 'Keine offenen verfrühten Einsätze.'
    for assignment in assignments:
        log(f'Offen: Einsatz {assignment.pk}, Mitglied {assignment.member_id}')
    mailed = mail_to_permission(
        'receive_early_assignments', f'Verfrühte Arbeitseinsätze nachtragen ({len(assignments)})',
        'gartenberg/mails/early_assignments.txt', {'assignments': assignments}, log)
    return f'Offene verfrühte Einsätze: {len(assignments)}. {mailed}'


# --- Seite -------------------------------------------------------------

class EarlyAssignmentsView(MultiplePermissionsRequiredMixin, ListView):
    # wie juntagricos AssignmentsView und der Menüpunkt
    permission_required = [['juntagrico.view_assignment', 'juntagrico.change_assignment']]
    template_name = 'gartenberg/early_assignments.html'

    def get_queryset(self):
        return early_assignments().order_by(F('is_open').desc(), '-job__time', 'pk')


class ConfirmEarlyAssignmentView(PermissionRequiredMixin, View):
    permission_required = 'juntagrico.change_assignment'

    def post(self, request, pk):
        try:
            if confirm_entry(pk, request.user):
                messages.success(request, 'Der Nachtrag ist vermerkt.')
            else:
                messages.warning(request, 'Der Einsatz war bereits als nachgetragen vermerkt. Der bestehende Vermerk '
                                          'bleibt unverändert.')
        except NoLongerEarly:
            messages.warning(request, 'Nichts vermerkt: Der Einsatz gilt nicht mehr als verfrüht.')
        return redirect('manage-assignments-early')
