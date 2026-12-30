"""Arbeitseinsätze im Jahresvergleich: ausgeschriebene Plätze und belegte Einsätze zweier Jahre je Monat.

Regeln: openspec/specs/assignment-year-comparison.
"""
import datetime
from dataclasses import dataclass

from django.db.models import Sum
from django.db.models.functions import ExtractMonth, ExtractYear
from django.utils import timezone
from django.views.generic import TemplateView

from juntagrico.entity.jobs import Assignment, Job
from juntagrico.util.auth import MultiplePermissionsRequiredMixin

SELECTABLE_YEARS = 6


@dataclass(frozen=True)
class MonthFigures:
    """Werte eines Monats; None heisst «kein Einsatz» und ist etwas anderes als null."""
    slots: int | None
    amount: float | None
    running_slots: int
    running_amount: float


@dataclass(frozen=True)
class YearFigures:
    year: int
    months: list[MonthFigures]

    @property
    def total_slots(self):
        return self.months[-1].running_slots

    @property
    def total_amount(self):
        return self.months[-1].running_amount


def _monthly_sums(queryset, time_field, value_field, years):
    """Summe je (Jahr, Monat) in Schweizer Zeit; Monate ohne Datensatz fehlen."""
    rows = (
        queryset.annotate(job_year=ExtractYear(time_field), job_month=ExtractMonth(time_field))
        .filter(job_year__in=years)
        .order_by()
        .values_list('job_year', 'job_month')
        .annotate(total=Sum(value_field))
    )
    return {(year, month): total for year, month, total in rows}


def compare_years(*years):
    # Getrennte Abfragen: Ein Join würde die Plätze eines Jobs mit jeder Zuweisung vervielfachen
    slots = _monthly_sums(Job.objects.filter(canceled=False), 'time', 'slots', years)
    amounts = _monthly_sums(Assignment.objects.filter(job__canceled=False), 'job__time', 'amount', years)
    return [_year_figures(year, slots, amounts) for year in years]


def _year_figures(year, slots, amounts):
    months = []
    running_slots, running_amount = 0, 0
    for key in ((year, month) for month in range(1, 13)):
        month_slots = slots.get(key)
        month_amount = None if month_slots is None else amounts.get(key, 0)
        running_slots += month_slots or 0
        running_amount += month_amount or 0
        months.append(MonthFigures(month_slots, month_amount, running_slots, running_amount))
    return YearFigures(year, months)


class YearComparisonView(MultiplePermissionsRequiredMixin, TemplateView):
    # wie juntagricos AssignmentsView und der Menüpunkt
    permission_required = [['juntagrico.view_assignment', 'juntagrico.change_assignment']]
    template_name = 'gartenberg/year_comparison.html'

    def get_context_data(self, **kwargs):
        current = timezone.localdate().year
        choices = list(range(current - SELECTABLE_YEARS + 1, current + 1))
        year1 = self._selected_year('year1', choices, default=current - 1)
        year2 = self._selected_year('year2', choices, default=current)
        figures = compare_years(year1, year2)
        return super().get_context_data(
            choices=choices,
            selections=[('year1', 'Jahr 1', year1), ('year2', 'Jahr 2', year2)],
            figures=figures,
            # Das Jahr ist beliebig, die Vorlage zeigt nur den Monatsnamen
            rows=[
                (datetime.date(year2, number, 1), months)
                for number, months in enumerate(zip(*(f.months for f in figures), strict=True), 1)
            ],
            **kwargs,
        )

    def _selected_year(self, parameter, choices, default):
        raw = self.request.GET.get(parameter, '')
        return next((year for year in choices if str(year) == raw), default)
