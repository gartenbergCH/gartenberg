"""Übersicht und Ansicht eines Prozesses (openspec: processes)."""
import datetime
import re

from django import forms
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from juntagrico.entity.member import Member

from gartenberg.models import Process, ProcessStep
from gartenberg.processes.definition import Condition, Info, Outcome
from gartenberg.processes.forms import StepForm
from gartenberg.tests.processes_base import ProcessMixin, at, moment, noted, step
from gartenberg.tests.test_assignment_amount import STORAGES, make_member

LIST = reverse('process-list')


@override_settings(STORAGES=STORAGES)
class PageTestBase(ProcessMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.anna = self.manager('Anna')
        self.client.force_login(self.anna)

    def start_for(self, first_name, type='test', **fields):
        """Laufender Prozess zu einem eigenen Mitglied."""
        member = make_member(first_name, f'{first_name.lower()}@e2e-test.local')
        return Process.objects.create(**{
            'type': type, 'key': first_name, 'subject_id': member.pk, 'member': member,
            'member_name': member.get_name(), 'started_at': moment(1), **fields})

    def text(self, response, pattern):
        """Text der ersten Stelle im HTML, auf die `pattern` passt, ohne Tags und mehrfache Leerzeichen."""
        found = re.search(pattern, response.content.decode(), re.DOTALL)
        self.assertIsNotNone(found, pattern)
        return ' '.join(re.sub(r'<[^>]+>', ' ', found.group()).split())


class ListTest(PageTestBase):
    """Übersicht"""
    def row(self, response, process):
        return self.text(response, rf'<tr data-process="{process.pk}">.*?</tr>')

    def order(self, response):
        return [int(pk) for pk in re.findall(r'<tr data-process="(\d+)"', response.content.decode())]

    def test_zwei_offene_schritte(self):
        self.start(*(step(key) for key in 'abc'), step('d', 'a'), step('e', 'a'), step('f', 'd', 'e'),
                   step('g', condition=Condition('Nie', lambda context: False)), started_at=moment(3))
        for key in 'abc':
            self.done(key, moment(4))
        with at(5):
            row = self.row(self.client.get(LIST), self.process)
        self.assertIn('D, 11.05.2026 E, 11.05.2026 3 / 6', row)
        for text in ('Mia Test', 'Testablauf', 'nicht zugewiesen', '03.05.2026'):
            self.assertIn(text, row)
        self.assertNotIn('überfällig', row)

    def test_ueberfaellig_ab_dem_tag(self):
        self.start(step('a'), started_at=moment(3))
        for day, expected in ((9, False), (10, True)):
            with self.subTest(day=day), at(day):
                self.assertEqual('überfällig' in self.row(self.client.get(LIST), self.process), expected)

    def test_frueheste_faelligkeit_zuerst(self):
        days = {'Spät': 20, 'Früh': 5, 'Ohne': None}
        self.define(step('a', due=lambda context: days[context.subject.first_name]
                         and datetime.date(2026, 5, days[context.subject.first_name])))
        late, early, never = (self.start_for(name) for name in days)
        self.assertEqual(self.order(self.client.get(LIST)), [early.pk, late.pk, never.pk])

    def test_beendete(self):
        self.define(step('a'))
        completed = self.start_for('Beat', status=Process.COMPLETED, ended_at=moment(7), assignee=self.anna.member)
        aborted = self.start_for('Carla', status=Process.ABORTED, ended_at=moment(8), type='frueher')
        ProcessStep.objects.create(process=completed, key='a', label='A', completed_at=moment(7))
        response = self.client.get(LIST)
        self.assertEqual(self.order(response), [aborted.pk, completed.pk])
        self.assertEqual(self.row(response, completed),
                         'Beat Test Testablauf abgeschlossen 1 erledigt Anna Test 01.05.2026 07.05.2026')
        self.assertIn('frueher abgebrochen 0 erledigt', self.row(response, aborted))
        self.assertNotContains(response, 'id="running-processes"')

    def test_gleicht_ab(self):
        self.start(step('a', detect=noted('aktiv')))
        self.note('aktiv')
        response = self.client.get(LIST)
        self.assertStatus(Process.COMPLETED)
        self.assertContains(response, 'id="ended-processes"')
        self.assertNotContains(response, 'id="running-processes"')

    def test_noch_keine_prozesse(self):
        response = self.client.get(LIST)
        self.assertContains(response, 'Es gibt noch keine Prozesse.')
        self.assertNotContains(response, '<table')

    def test_gleich_viele_abfragen(self):
        self.define(step('a', detect=noted('aktiv')), step('b', 'a'))

        for number in range(2):
            self.start_for(f'M{number}', assignee=self.anna.member)
        self.client.get(LIST)  # Zwischenspeicher wie ContentType und Site füllen
        few = self.count_queries()
        for number in range(2, 20):
            self.start_for(f'M{number}', assignee=self.anna.member)
        self.assertEqual(self.count_queries(), few)

    def count_queries(self):
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(self.client.get(LIST).status_code, 200)
        return len(queries)

    def test_fehlerhafter_prozess(self):
        def failing(context):
            if context.subject.first_name == 'Defekt':
                raise RuntimeError
        self.define(step('a', detect=failing))
        broken, working = self.start_for('Defekt'), self.start_for('Beat')
        with self.assertLogs('gartenberg', 'ERROR') as logs:
            response = self.client.get(LIST)
        self.assertIn(f'Prozess {broken.pk}', logs.output[0])
        self.assertIn('wegen eines Fehlers', self.row(response, broken))
        self.assertIn('0 / 1', self.row(response, working))

    def test_laden_der_gegenstaende_scheitert(self):
        def subjects(ids):
            if broken.subject_id in ids:
                raise RuntimeError
            return Member.objects.in_bulk(ids)
        self.define(step('a'), subjects=subjects)
        broken, working = self.start_for('Defekt'), self.start_for('Beat')
        with self.assertLogs('gartenberg', 'ERROR'):
            response = self.client.get(LIST)
        self.assertIn('wegen eines Fehlers', self.row(response, broken))
        self.assertIn('0 / 1', self.row(response, working))

    def test_ohne_gegenstand_oder_prozessart(self):
        self.define(step('a'))
        gone, unknown = self.start_for('Beat'), self.start_for('Carla', type='frueher')
        gone.member.delete()
        response = self.client.get(LIST)
        self.assertIn('Beat Test', self.row(response, gone))
        self.assertIn('nicht mehr vorhanden', self.row(response, gone))
        self.assertIn('Diese Prozessart gibt es nicht mehr.', self.row(response, unknown))


class FilterTest(PageTestBase):
    """Filter der Übersicht"""
    def setUp(self):
        super().setUp()
        self.beat = self.manager('Beat')
        self.define(step('a'))
        self.define(step('a'), key='zweite', label='Zweiter Ablauf')
        self.start_for('Ida', assignee=self.anna.member)
        self.start_for('Ivo', assignee=self.beat.member, status=Process.ABORTED, ended_at=moment(5))
        self.start_for('Jan')
        self.start_for('Jil', type='zweite', status=Process.COMPLETED, ended_at=moment(5))
        self.start_for('Jost', type='zweite')

    def shown(self, **filters):
        """Vornamen in der Reihenfolge des Alphabets."""
        self.response = self.client.get(LIST, filters)
        return sorted(re.findall(r'processes/\d+">(\w+) Test', self.response.content.decode()))

    def test_einzeln(self):
        everyone = ['Ida', 'Ivo', 'Jan', 'Jil', 'Jost']
        for filters, expected in (
            ({}, everyone),
            ({'type': 'zweite'}, ['Jil', 'Jost']),
            ({'person': 'i'}, ['Ida', 'Ivo', 'Jil']),
            ({'person': 'test ja'}, ['Jan']),
            ({'assignee': 'me'}, ['Ida']),
            ({'assignee': self.beat.member.pk}, ['Ivo']),
            ({'assignee': 'none'}, ['Jan', 'Jil', 'Jost']),
        ):
            with self.subTest(filters=filters):
                self.assertEqual(self.shown(**filters), expected)

    def test_kombiniert(self):
        self.assertEqual(self.shown(type='zweite', assignee='none'), ['Jil', 'Jost'])
        self.assertEqual(self.shown(type='zweite', assignee='me'), [])
        self.assertContains(self.response, 'Zu dieser Auswahl gibt es keine Prozesse.')

    def test_unbekannter_wert(self):
        for filters in ({'type': 'fehlt'}, {'assignee': '999999'}, {'assignee': 'x'}):
            with self.subTest(filters=filters):
                self.assertEqual(len(self.shown(**filters)), 5)
                self.assertNotContains(self.response, 'Zurücksetzen')
        self.assertEqual(self.shown(type='fehlt', person='ida'), ['Ida'])

    def test_zugriff_entzogen(self):
        self.beat.user_permissions.clear()
        self.assertEqual(self.shown(assignee='none'), ['Ivo', 'Jan', 'Jil', 'Jost'])


class DetailTestBase(PageTestBase):
    def open(self):
        return self.client.get(reverse('process-detail', args=[self.process.pk]))

    def act(self, action, key=None, follow=True, **data):
        args = [self.process.pk] + ([key] if key else [])
        return self.client.post(reverse(f'process-{action}', args=args), data, follow=follow)

    def step_text(self, response, key):
        return self.text(response, rf'<section [^>]*id="step-{key}".*?</section>')

    def step_html(self, response, key):
        return re.search(rf'<section [^>]*id="step-{key}".*?</section>', response.content.decode(), re.DOTALL).group()


class VisitForm(StepForm):
    datum = forms.DateField(label='Datum der Führung')
    fehlende = forms.IntegerField(label='Fehlende Einsätze', min_value=0)
    art = forms.ChoiceField(label='Art', choices=[('hof', 'Auf dem Hof'), ('feld', 'Auf dem Feld')], required=False)
    bestaetigt = forms.BooleanField(label='Bestätigt', required=False)


class DetailTest(DetailTestBase):
    """Ansicht eines Prozesses"""
    def test_erledigter_und_offener_schritt(self):
        self.start(
            step('a', outcomes=(Outcome('ja', 'Nimmt teil'),)),
            step('b', 'a', description='Bitte anrufen', info=lambda context: [Info('Telefon', '062 555')],
                 links=lambda context: [('Zum Mitglied', '/mitglied')]))
        with at(5, hour=14):
            self.act('step-complete', 'a', outcome='ja', note='Angerufen')
            response = self.open()
        self.assertIn('Erledigt 05.05.2026 14:00, von Hand, Anna Test Ausgang Nimmt teil Notiz Angerufen',
                      self.step_text(response, 'a'))
        following = self.step_text(response, 'b')
        for text in ('● offen', 'fällig am 12.05.2026', 'Bitte anrufen', 'Telefon 062 555', 'Zum Mitglied', 'Erledigen'):
            self.assertIn(text, following)
        self.assertIn('href="/mitglied"', self.step_html(response, 'b'))

    def test_informationen_der_prozessart(self):
        self.define(step('a'), info=lambda context: [Info('Wohnort', context.subject.addr_location, '/karte')])
        self.start()
        self.assertContains(self.open(), '<a href="/karte">Aarau</a>')
        self.done('a')
        response = self.open()  # schliesst ab
        self.assertStatus(Process.COMPLETED)
        self.assertContains(response, '<a href="/karte">Aarau</a>')

    def test_gleicht_ab(self):
        self.start(step('a', detect=noted('aktiv')), step('b', 'a'))
        self.note('aktiv')
        response = self.open()
        self.assertIn('automatisch erkannt', self.step_text(response, 'a'))
        self.assertNotIn('Wieder öffnen', self.step_text(response, 'a'))
        self.assertIn('● offen', self.step_text(response, 'b'))

    def test_nur_moegliche_handlungen(self):
        self.start(step('a', manual=False, detect=noted('aktiv')), step('b', 'a'),
                   step('c', obstacle=lambda context: 'Das Kündigungsdatum fehlt.'))
        response = self.open()
        for key in 'abc':
            self.assertNotIn('Erledigen', self.step_text(response, key))
        self.assertIn('Das Kündigungsdatum fehlt.', self.step_text(response, 'c'))
        self.assertIn('Frist ändern', self.step_text(response, 'b'))

    def test_abgebrochen_ohne_diagramm(self):
        self.start(step('a'), step('b', 'a'))
        self.done('a')
        Process.objects.update(status=Process.ABORTED, ended_at=moment(7), end_reason='Zurückgezogen')
        response = self.open()
        self.assertContains(response, 'Zurückgezogen')
        self.assertContains(response, 'id="step-a"')
        for text in ('<svg', 'id="step-b"', 'Wieder öffnen', 'Frist ändern', 'id="assign-form"', 'id="abort"'):
            self.assertNotContains(response, text)

    def test_entfernter_schritt_bleibt_sichtbar(self):
        self.start(step('a'), step('b'))
        self.done('a')
        self.define(step('b'))
        response = self.open()
        self.assertContains(response, 'id="step-a"')
        self.assertNotIn('Wieder öffnen', self.step_text(response, 'a'))

    def test_prozess_nicht_mehr_vorhanden(self):
        self.start(step('a'))
        Process.objects.all().delete()
        for response in (self.open(), self.act('step-complete', 'a', follow=False)):
            self.assertRedirects(response, LIST, fetch_redirect_response=False)
        self.assertContains(self.client.get(LIST), 'Diesen Prozess gibt es nicht mehr.')

    def test_mitglied_geloescht(self):
        self.start(step('a'), step('b'))
        self.done('a')
        self.member.delete()
        response = self.open()
        self.assertContains(response, 'Mia Test')
        self.assertContains(response, 'nicht mehr vorhanden')
        self.assertContains(response, 'id="step-a"')
        self.act('abort', reason='Ausgetreten')
        self.assertStatus(Process.ABORTED)
        self.assertEqual(self.open().status_code, 200)

    def test_fehler_in_der_definition(self):
        def failing(context):
            raise RuntimeError
        self.start(step('a', info=failing))
        with self.assertLogs('gartenberg', 'ERROR'):
            self.assertContains(self.open(), 'wegen eines Fehlers')

    def test_html_wird_maskiert(self):
        self.start(step('a'))
        Process.objects.update(member_name='<b>Mia</b>')
        self.done('a', note='<script>x</script>')
        response = self.open()
        self.assertContains(response, '&lt;b&gt;Mia&lt;/b&gt;')
        self.assertNotContains(response, '<script>x')


class ActionViewTest(DetailTestBase):
    """Handlungen auf der Seite"""
    def test_nur_post(self):
        self.start(step('a'))
        for action, key in (('assign', None), ('abort', None), ('delete', None), ('step-complete', 'a'),
                            ('step-save', 'a'), ('step-reopen', 'a'), ('step-due', 'a'), ('step-mail', 'a')):
            with self.subTest(action=action):
                args = [self.process.pk] + ([key] if key else [])
                self.assertEqual(self.client.get(reverse(f'process-{action}', args=args)).status_code, 405)

    def test_angaben_erledigen_und_wieder_oeffnen(self):
        self.start(step('a', form=VisitForm), step('b', 'a'))
        data = {'datum': '2026-05-20', 'fehlende': '2', 'art': 'hof', 'bestaetigt': 'on', 'note': 'Bei Regen drinnen'}
        self.assertContains(self.act('step-save', 'a', **data), 'weiterhin offen')
        html = self.step_html(self.open(), 'a')
        for value in ('value="2026-05-20"', 'value="2"', 'Bei Regen drinnen', 'checked'):
            self.assertIn(value, html)

        response = self.act('step-complete', 'a', **data)
        self.assertContains(response, 'Der Schritt ist erledigt.')
        self.assertIn('Datum der Führung 20.05.2026 Fehlende Einsätze 2 Art Auf dem Hof Bestätigt Ja',
                      self.step_text(response, 'a'))

        response = self.act('step-reopen', 'a')
        self.assertContains(response, 'Der Schritt ist wieder offen.')
        self.assertIn('value="2026-05-20"', self.step_html(response, 'a'))
        self.assertStates(a='open', b='waiting')

    def test_ungueltige_eingabe_bleibt(self):
        self.start(step('a', form=VisitForm), step('b', form=VisitForm))
        for action in ('step-complete', 'step-save'):
            with self.subTest(action=action):
                response = self.act(action, 'a', datum='2026-05-20', fehlende='-1', note='Wichtig')
                html = self.step_html(response, 'a')
                for text in ('value="-1"', 'grösser oder gleich 0', 'Wichtig', 'value="2026-05-20"'):
                    self.assertIn(text, html.replace('größer', 'grösser'))
                self.assertNotIn('invalid-feedback', self.step_html(response, 'b'))
        self.assertFalse(ProcessStep.objects.exists())

    def test_ausgang_fehlt(self):
        self.start(step('a', outcomes=(Outcome('ja', 'Ja'), Outcome('nein', 'Nein', note_required=True))))
        response = self.act('step-complete', 'a', note='Notiert')
        self.assertIn('Bitte einen Ausgang wählen.', self.step_text(response, 'a'))
        self.assertContains(response, 'Notiert')
        response = self.act('step-complete', 'a', outcome='nein')
        self.assertIn('«Nein» verlangt eine Begründung.', self.step_text(response, 'a'))
        self.assertRegex(self.step_html(response, 'a'), r'value="nein"[^>]*checked|checked[^>]*value="nein"')
        self.assertStates(a='open')

    def test_bereits_erledigt(self):
        self.start(step('a'), step('b'))
        self.done('a', note='Zuerst')
        response = self.act('step-complete', 'a', note='Danach')
        self.assertContains(response, 'Nicht übernommen: «A» ist bereits erledigt.')
        self.assertEqual(self.record('a').note, 'Zuerst')

    def test_eigene_frist(self):
        self.start(step('a'), step('b', 'a'), started_at=moment(3))
        with at(10):
            response = self.act('step-due', 'a', date='2026-06-01')
            self.assertIn('fällig am 01.06.2026 (eigene Frist)', self.step_text(response, 'a'))
            self.assertNotIn('überfällig', self.step_text(response, 'a'))
            response = self.act('step-due', 'a', date='')
            self.assertIn('Dieses Feld ist zwingend erforderlich', self.step_text(response, 'a'))
            self.assertEqual(self.record('a').custom_due, datetime.date(2026, 6, 1))
            response = self.act('step-due', 'a', remove='1', date='2026-06-01')
            self.assertIn('fällig am 10.05.2026', self.step_text(response, 'a'))

    def test_zuweisen(self):
        beat = self.manager('Beat').member
        self.start(step('a'))
        form = self.text(self.open(), r'<form[^>]*id="assign-form".*?</form>')
        self.assertIn('Nicht zugewiesen Anna Test Beat Test', form)
        self.assertNotIn('Mia Test', form)
        for member, expected in ((beat.pk, beat), (self.member.pk, beat), ('x', beat), ('', None)):
            with self.subTest(member=member):
                self.act('assign', member=member)
                self.process.refresh_from_db()
                self.assertEqual(self.process.assignee, expected)

    def test_abbrechen(self):
        self.start(step('a'))
        self.assertContains(self.act('abort', reason='  '), 'id="abort" open')
        self.assertStatus(Process.RUNNING)
        response = self.act('abort', reason='Doppelt erfasst')
        self.assertContains(response, 'Doppelt erfasst')
        self.assertStatus(Process.ABORTED)

    def test_loeschen(self):
        self.start(step('a'))
        self.assertNotContains(self.open(), 'Endgültig löschen')
        self.assertContains(self.act('delete'), 'Ein laufender Prozess lässt sich nicht löschen.')
        self.act('abort', reason='Doppelt erfasst')
        self.assertContains(self.open(), 'Besteht sein Anlass weiterhin')
        self.assertRedirects(self.act('delete'), LIST)
        self.assertFalse(Process.objects.exists())
