"""Beispielprozess für Demo und Browser-Tests, nur mit `JUNTAGRICO_EXAMPLE_PROCESS=1` vorhanden.

Er zeigt jede Möglichkeit von `Step`. Betriebsdaten sind Notizen am Mitglied, die sich in der Datenverwaltung ändern
lassen: `WISH` startet den Prozess und `SENT` erledigt den Versand der Unterlagen.
"""
import datetime

from django import forms
from django.urls import reverse
from django.utils.formats import date_format
from juntagrico.config import Config
from juntagrico.entity.member import Member

from gartenberg.processes.definition import (
    Condition, Info, Link, Outcome, ProcessDefinition, Start, Step, StepMail, Variable, no_due, outcome_is,
)
from gartenberg.processes.forms import StepForm, date_input

WISH = 'Hofführung gewünscht'
SENT = 'Unterlagen verschickt'


class TourForm(StepForm):
    date = forms.DateField(label='Datum der Führung', widget=date_input())
    children = forms.IntegerField(label='Anzahl Kinder', min_value=0, initial=0)

    def clean_date(self):
        date = self.cleaned_data['date']
        if date < self.context.today:
            raise forms.ValidationError('Das Datum liegt in der Vergangenheit.')
        return date


def _tour_date(context):
    date = context.data('termin').get('date')
    return datetime.date.fromisoformat(date) if date else None


def _formatted_tour_date(context):
    date = _tour_date(context)
    return date and date_format(date, 'j. F Y')


def _website(context):
    return Link(Config.organisation_website('name'), Config.organisation_website('url'))


def _children_take_part(context):
    return context.outcome('zusage') == 'ja' and context.data('termin').get('children', 0) > 0


def _missing_mobile_phone(context):
    return None if context.subject.mobile_phone else 'Am Mitglied fehlt die Mobilnummer.'


def _member_link(context):
    return reverse('admin:juntagrico_member_change', args=[context.subject.pk])


class ExampleProcess(ProcessDefinition):
    key, label = 'example', 'Beispiel: Hofführung'
    steps = (
        Step('termin', 'Termin vereinbaren', 'Das Mitglied anrufen und einen Termin abmachen.', form=TourForm,
             info=lambda context: [Info('Telefon', context.subject.phone)]),
        Step('unterlagen', 'Unterlagen verschicken',
             f'Gilt als erledigt, sobald «{SENT}» in den Notizen des Mitglieds steht.',
             detect=lambda context: SENT in context.subject.notes, manual=False,
             outcomes=(Outcome('nicht_noetig', 'Nicht nötig', note_required=True),),
             links=lambda context: [('Notizen bearbeiten', _member_link(context))]),
        Step('bestaetigung', 'Termin bestätigen', 'Dem Mitglied den Termin schriftlich bestätigen.', after=('termin',),
             mail=StepMail('bestaetigung', 'Bestätigung des Termins')),
        Step('zusage', 'Teilnahme klären', 'Nimmt das Mitglied an der Führung teil?', after=('termin',),
             outcomes=(Outcome('ja', 'Nimmt teil'), Outcome('nein', 'Nimmt nicht teil', note_required=True))),
        Step('fuehrung', 'Führung durchführen', 'Die Mobilnummer braucht es für Rückfragen unterwegs.',
             after=('zusage',), condition=outcome_is('zusage', 'ja'), due=_tour_date, obstacle=_missing_mobile_phone),
        Step('kinder', 'Kinderprogramm vorbereiten', after=('zusage',),
             condition=Condition('Mit Kindern', _children_take_part), due=_tour_date),
        Step('warteliste', 'Auf die Warteliste setzen', after=('zusage',), condition=outcome_is('zusage', 'nein'),
             due=no_due),
        Step('ablegen', 'Ablegen', after=('unterlagen', 'bestaetigung', 'fuehrung', 'kinder', 'warteliste')),
    )
    variables = {
        'Datum der Führung': Variable('Vereinbarter Termin, etwa «3. Mai 2027»', _formatted_tour_date),
        'Webseite': Variable('Link auf die Webseite', _website),
    }

    def candidates(self):
        return [Start(str(member.pk), member.pk, member) for member in Member.objects.filter(notes__contains=WISH)]

    def subjects(self, ids):
        return Member.objects.in_bulk(ids)

    def obsolete(self, context):
        return None if WISH in context.subject.notes else f'«{WISH}» steht nicht mehr in den Notizen.'

    def info(self, context):
        return [Info('Mitglied', context.subject.get_name(), _member_link(context)),
                Info('Wohnort', context.subject.addr_location)]
