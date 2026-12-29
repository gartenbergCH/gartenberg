import datetime

from django import forms
from django.utils import timezone
from django.views.generic import TemplateView

from juntagrico.util.auth import MultiplePermissionsRequiredMixin

from gartenberg.key_figures import history
from gartenberg.key_figures.charts import history_chart, yearly_charts
from gartenberg.key_figures.data import OperatingData, missing_names
from gartenberg.key_figures.yearly import reporting_dates, year_figures

DEFAULT_DAYS = 30


class KeyFiguresView(MultiplePermissionsRequiredMixin, TemplateView):
    permission_required = ['gartenberg.view_key_figures']


class YearlyKeyFiguresView(KeyFiguresView):
    template_name = 'gartenberg/key_figures/yearly.html'

    def get_context_data(self, **kwargs):
        today = timezone.localdate()
        data = OperatingData()
        years = [year_figures(data, day) for day in reporting_dates(data, today)]
        return super().get_context_data(
            charts=yearly_charts(years, today) if years else [],
            today=today, missing_names=missing_names(), **kwargs)


class PeriodForm(forms.Form):
    """Zeitraum aus der Adresse; <input type="date"> liefert ISO-Daten, DATE_INPUT_FORMATS kennt nur 31.12.2026."""
    start = forms.DateField(required=False, input_formats=['%Y-%m-%d'])
    end = forms.DateField(required=False, input_formats=['%Y-%m-%d'])

    def period(self, first_day, today):
        """Gewählter Zeitraum, begrenzt auf Datenbeginn und heute; None, wenn er ungültig oder leer ist."""
        if not self.is_valid():
            return None
        end = min(self.cleaned_data['end'] or today, today)
        start = max(self.cleaned_data['start'] or last_days(DEFAULT_DAYS, end), first_day)
        return (start, end) if start <= end else None


def last_days(count, end):
    return end - datetime.timedelta(days=count - 1)


class HistoryView(KeyFiguresView):
    template_name = 'gartenberg/key_figures/history.html'
    title = label = since_text = None

    def first_day(self, data):
        raise NotImplementedError

    def count(self, data, day):
        raise NotImplementedError

    def get_context_data(self, **kwargs):
        context = super().get_context_data(title=self.title, since_text=self.since_text, **kwargs)
        today = timezone.localdate()
        data = OperatingData()
        first_day = self.first_day(data)
        if first_day is None or first_day > today:
            return context

        presets = [
            (label, max(start, first_day), today) for label, start in (
                (f'Letzte {DEFAULT_DAYS} Tage', last_days(DEFAULT_DAYS, today)),
                ('Letzte 365 Tage', last_days(365, today)),
                ('Gesamter Zeitraum', first_day),
            )
        ]
        period = PeriodForm(self.request.GET).period(first_day, today)
        start, end = period or presets[0][1:]
        resolution, days = history.reporting_days(start, end)
        values = [self.count(data, day) for day in days]
        chart = history_chart(self.label, days, values, history.value_axis(values))
        return context | {
            'first_day': first_day, 'today': today, 'start': start, 'end': end, 'invalid_period': period is None,
            'presets': [
                {'label': label, 'start': s, 'end': e, 'active': (s, e) == (start, end)} for label, s, e in presets
            ],
            'resolution': resolution, 'chart': chart,
            # Neuste zuerst: der aktuelle Wert interessiert am meisten
            'rows': list(zip(chart['labels'], chart['series'][0]['texts'], strict=True))[::-1],
        }


class SubscriptionHistoryView(HistoryView):
    title = 'Aboverlauf'
    label = 'Aktive Abos'
    since_text = 'der ersten Aktivierung eines Abos'

    def first_day(self, data):
        return history.first_subscription_day(data)

    def count(self, data, day):
        return history.active_subscriptions(data, day)


class ShareHistoryView(HistoryView):
    title = 'Anteilscheinverlauf'
    label = 'Aktive Anteilscheine'
    since_text = 'der ersten Bezahlung eines Anteilscheins'

    def first_day(self, data):
        return history.first_share_day(data)

    def count(self, data, day):
        return history.active_shares(data, day)
