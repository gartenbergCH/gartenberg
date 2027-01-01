"""Definition und Verzeichnis der Prozessarten (openspec: processes, «Fehlerhafte Definition»)."""
from unittest import mock

from django import forms
from django.apps import apps
from django.test import SimpleTestCase

from gartenberg.processes import registry
from gartenberg.processes.definition import Condition, Outcome, StepMail, Variable, outcome_is
from gartenberg.processes.forms import StepForm
from gartenberg.tests.processes_base import Flow, step

DECISION = step('entscheid', outcomes=(Outcome('ja', 'Verlängern'), Outcome('nein', 'Nicht verlängern')))


class NoteForm(StepForm):
    note = forms.CharField()


class DefinitionTest(SimpleTestCase):
    def setUp(self):
        patcher = mock.patch.dict(registry.process_types, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def assertRejected(self, *texts, steps, **fields):
        with self.assertRaises(ValueError) as caught:
            registry.register(Flow(*steps, **fields))
        for text in texts:
            self.assertIn(text, str(caught.exception))
        self.assertEqual(registry.process_types, {})

    def test_gueltig(self):
        flow = Flow(
            DECISION,
            step('umwandeln', 'entscheid', condition=outcome_is('entscheid', 'ja')),
            step('beenden', 'entscheid', condition=outcome_is('entscheid', 'nein'), mail=StepMail('ende', 'Ende')),
            step('ablegen', 'umwandeln', 'beenden', condition=outcome_is('entscheid', 'ja')))
        registry.register(flow)
        self.assertEqual(registry.process_types, {'test': flow})

    def test_doppelter_schritt(self):
        self.assertRejected('«test»', '«a»', 'doppelt', steps=[step('a'), step('a')])

    def test_unbekannte_voraussetzung(self):
        self.assertRejected('«test»', '«a»', '«fehlt» gibt es nicht', steps=[step('a', 'fehlt')])

    def test_nicht_vorangehende_voraussetzung(self):
        self.assertRejected('«test»', '«a»', '«b» muss vor', steps=[step('a', 'b'), step('b')])
        self.assertRejected('«test»', '«a»', '«a» muss vor', steps=[step('a', 'a')])

    def test_nicht_definierte_mail(self):
        for mail, name in (('willkommen', 'willkommen'), (StepMail('willkommen', ''), 'willkommen')):
            with self.subTest(mail=mail):
                self.assertRejected('«test»', '«a»', f'«{name}» ist nicht definiert', steps=[step('a', mail=mail)])

    def test_doppelte_mail(self):
        mail = StepMail('willkommen', 'Willkommen')
        self.assertRejected(
            '«test»', '«b»', '«willkommen» ist doppelt', steps=[step('a', mail=mail), step('b', mail=mail)])

    def test_ungueltige_variable(self):
        for names, text in ((['a{b'], 'nur Buchstaben'), (['<b>'], 'nur Buchstaben'), (['Datum', 'DATUM'], 'bereits'),
                            (['vorname'], 'bereits')):
            with self.subTest(names=names):
                self.assertRejected('«test»', f'«{names[-1]}»', text, steps=[step('a')],
                                    variables={name: Variable('', lambda context: '') for name in names})

    def test_bedingung_ohne_passenden_entscheid(self):
        for steps, text in (
            ([DECISION, step('b', condition=outcome_is('entscheid', 'ja'))], 'keine Voraussetzung'),
            ([DECISION, step('b', 'entscheid', condition=outcome_is('entscheid', 'vielleicht'))], '«vielleicht»'),
        ):
            with self.subTest(text=text):
                self.assertRejected('«test»', '«b»', text, steps=steps)

    def test_eigene_bedingung(self):
        registry.register(Flow(step('a', condition=Condition('Nur ausgeliehene', lambda context: True))))

    def test_nicht_erledigbarer_schritt(self):
        self.assertRejected('«test»', '«a»', 'nicht erledigen', steps=[step('a', manual=False)])
        reminder = StepMail('mahnung', 'Mahnung', completes=False)
        self.assertRejected('«a»', 'nicht erledigen', steps=[step('a', manual=False, mail=reminder)])

    def test_reservierter_feldname(self):
        self.assertRejected('«test»', '«a»', '«note»', steps=[step('a', form=NoteForm)])

    def test_ungueltiger_schluessel(self):
        for key in ('Kündigung', 'a b', '', 'a' * 51):
            with self.subTest(key=key):
                self.assertRejected(f'«{key}»', steps=[step(key)])
                self.assertRejected(f'«{key}»', steps=[], key=key)

    def test_doppelte_prozessart(self):
        first = Flow(step('a'))
        registry.register(first)
        with self.assertRaisesMessage(ValueError, 'Die Prozessart «test» ist bereits registriert.'):
            registry.register(Flow(step('b')))
        self.assertIs(registry.process_types['test'], first)

    def test_verhindert_den_start(self):
        """`ready()` registriert die Prozessarten und fängt Fehler nicht ab."""
        with mock.patch('gartenberg.processes.types.install', side_effect=ValueError('fehlerhaft')):
            with self.assertRaisesMessage(ValueError, 'fehlerhaft'):
                apps.get_app_config('gartenberg').ready()
