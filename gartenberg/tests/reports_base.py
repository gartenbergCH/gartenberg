"""Gemeinsame Grundlage der Tests zu `gartenberg.reports`."""
import datetime

from django.contrib.auth.models import Permission, User
from django.core import mail
from django.utils import timezone
from juntagrico.entity.jobs import Assignment, JobType, OneTimeJob, RecuringJob

from gartenberg.jobs import registry
from gartenberg.jobs.runner import run_job
from gartenberg.models import JobRun
from gartenberg.tests.test_early_assignments import EarlyTestBase


class ReportTestBase(EarlyTestBase):
    """Personen, Einsätze und Abos aus `EarlyTestBase`, dazu Rita als Empfängerin der Meldung `JOB`."""
    JOB = PERMISSION = None

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.today = timezone.localdate()
        if cls.PERMISSION:
            cls.rita = cls.member('Rita')
            cls.assign(cls.rita, cls.PERMISSION)

    @staticmethod
    def assign(member, codename):
        member.user.user_permissions.add(Permission.objects.get(codename=codename))

    def run_report(self, name=None, status=JobRun.SUCCEEDED):
        """Führt die Meldung aus und gibt den Lauf und die dabei versendeten Mails zurück."""
        mail.outbox.clear()
        run = run_job(registry.jobs[name or self.JOB])
        self.assertEqual(run.status, status, run.result)
        return run, list(mail.outbox)

    def body(self, name=None):
        _, (message,) = self.run_report(name)
        return message.body

    def assertSilent(self, name=None):
        run, messages = self.run_report(name)
        self.assertEqual(messages, [])
        self.assertTrue(run.result.startswith('Keine '), run.result)

    def days(self, count):
        return self.today + datetime.timedelta(days=count)

    @staticmethod
    def at_time(date, hour=9, minute=0):
        return timezone.make_aware(datetime.datetime.combine(date, datetime.time(hour, minute)))

    def job(self, date, hour=9, minute=0, job_type=None, slots=4, taken=0, **fields):
        job = RecuringJob.objects.create(
            type=job_type or self.job_type, slots=slots, time=self.at_time(date, hour, minute), **fields)
        for _ in range(taken):
            Assignment.objects.create(job=job, member=self.anna, amount=1)
        return job

    def one_time_job(self, date, **fields):
        return OneTimeJob.objects.create(**{
            'name': 'Hoffest', 'activityarea': self.area, 'location': self.location, 'slots': 4, 'default_duration': 2,
            'time': self.at_time(date), **fields})

    @classmethod
    def type(cls, name, **fields):
        return JobType.objects.create(
            name=name, activityarea=cls.area, default_duration=2, location=cls.location, **fields)

    @classmethod
    def distribution_types(cls):
        return (cls.type('Abpacken/Verteilen', displayed_name='Abpacken'), cls.type('Leitung Abpacken'),
                cls.type('Verteilfahrt'))

    def staff(self, first_name, *codenames, **fields):
        return self.user(first_name, *codenames, is_staff=True, **fields)

    def superuser(self, first_name='Sam'):
        user = self.member(first_name).user
        User.objects.filter(pk=user.pk).update(is_superuser=True, is_staff=True)
        return User.objects.get(pk=user.pk)
