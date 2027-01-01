"""Gemeinsame Grundlage der Tests zu `gartenberg.processes`."""
import datetime
from unittest import mock
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Permission, User
from django.utils import timezone
from juntagrico.entity.member import Member

from gartenberg.models import Process, ProcessStep
from gartenberg.processes import registry
from gartenberg.processes.definition import ProcessDefinition, Step
from gartenberg.processes.engine import build_context, evaluate
from gartenberg.tests.test_assignment_amount import make_member

ZURICH = ZoneInfo('Europe/Zurich')


def moment(day, month=5, hour=9, minute=0):
    return datetime.datetime(2026, month, day, hour, minute, tzinfo=ZURICH)


def at(*args, **kwargs):
    """Hält die Uhr auf einer Schweizer Zeit an."""
    return mock.patch('django.utils.timezone.now', return_value=moment(*args, **kwargs).astimezone(datetime.UTC))


def step(key, *after, **fields):
    """Schritt mit dem Schlüssel als Bezeichnung."""
    return Step(key, key.capitalize(), after=after, **fields)


def noted(text):
    """Für `detect` und Ähnliches: Die Notiz am Mitglied steht in den Tests für die Betriebsdaten."""
    return lambda context: text in context.subject.notes


class Flow(ProcessDefinition):
    """Prozessart zu einem Mitglied, deren Schritte der Test bestimmt."""
    key, label = 'test', 'Testablauf'

    def __init__(self, *steps, **fields):
        self.steps = steps
        for name, value in fields.items():
            setattr(self, name, value)

    def candidates(self):
        return []

    def subject(self, process):
        return Member.objects.filter(pk=process.subject_id).first()

    def obsolete(self, context):
        return 'Kündigung zurückgezogen' if 'zurückgezogen' in context.subject.notes else None


class ProcessMixin:
    """Leeres Verzeichnis der Prozessarten und Helfer; `self.process` ist der Prozess des Tests."""
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(registry.process_types, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.member = make_member('Mia', 'mia@e2e-test.local')

    def define(self, *steps, **fields):
        """Registriert eine Prozessart, auch anstelle der bisherigen mit demselben Schlüssel."""
        flow = Flow(*steps, **fields)
        registry.process_types.pop(flow.key, None)
        registry.register(flow)

    def start(self, *steps, started_at=None, key='1'):
        """Legt einen laufenden Prozess an, mit `steps` nach diesem Ablauf."""
        if steps:
            self.define(*steps)
        self.process = Process.objects.create(
            type='test', key=key, subject_id=self.member.pk, member=self.member, member_name=self.member.get_name(),
            started_at=started_at or timezone.now())
        return self.process

    def done(self, key, completed_at=None, source=ProcessStep.MANUAL, **fields):
        """Hält einen Schritt als erledigt fest, ohne abzugleichen."""
        return ProcessStep.objects.create(
            process=self.process, key=key, label=key, completed_at=completed_at or timezone.now(), source=source,
            **fields)

    def note(self, text):
        """Ändert die Betriebsdaten."""
        Member.objects.filter(pk=self.member.pk).update(notes=text)

    def states(self):
        return evaluate(build_context(Process.objects.get(pk=self.process.pk)))

    def record(self, key):
        return self.process.steps.get(key=key)

    def assertStates(self, **expected):
        self.assertEqual({key: state.status for key, state in self.states().items()}, expected)

    def assertStatus(self, status):
        self.process.refresh_from_db()
        self.assertEqual(self.process.status, status)

    @staticmethod
    def manager(first_name, **fields):
        """Benutzer mit «Prozesse bearbeiten»."""
        user = make_member(first_name, f'{first_name.lower()}@e2e-test.local').user
        user.user_permissions.add(Permission.objects.get(codename='manage_processes'))
        User.objects.filter(pk=user.pk).update(**fields)
        return User.objects.get(pk=user.pk)
