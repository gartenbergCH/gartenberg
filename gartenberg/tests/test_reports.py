"""Gemeinsame Regeln aller Meldungen (openspec: scheduled-jobs, Empfänger einer Meldung)."""
import datetime

from django.contrib.auth.models import Group, Permission
from django.core import mail
from juntagrico.entity.member import SubscriptionMembership
from juntagrico.entity.share import Share
from juntagrico.entity.subs import Subscription
from juntagrico_billing.models.bill import Bill, BusinessYear

from gartenberg.jobs import registry
from gartenberg.jobs.runner import run_due_jobs
from gartenberg.models import FirstSignupNotice
from gartenberg.tests.reports_base import ReportTestBase
from gartenberg.tests.test_jobs import at

REPORTS = {
    'first-signups': 'receive_first_signups',
    'unpinned-jobs': 'receive_unpinned_jobs',
    'inconsistent-subscriptions': 'receive_inconsistent_subscriptions',
    'unpaid-shares': 'receive_unpaid_shares',
    'unpaid-bills': 'receive_unpaid_bills',
    'missing-business-year': 'receive_missing_business_year',
    'distribution-staffing': 'receive_distribution_staffing',
}


class AllReportsTest(ReportTestBase):
    def add_cases(self):
        """Je Meldung ein Fall, bei den Rechnungen je Punkt, alle zu Anna. Das Geschäftsjahr endet gestern, damit das
        laufende fehlt."""
        long_ago = self.days(-60)
        self.assignment(self.days(5))  # Ersteinschreibung und nicht gepinnt
        self.join(self.anna, long_ago)
        Subscription.objects.update(primary_member=self.anna)  # sonst steht keine Rechnung an
        SubscriptionMembership.objects.update(join_date=None)
        Share.objects.create(member=self.anna, creation_date=long_ago)
        year = BusinessYear.objects.create(name='A', start_date=long_ago, end_date=self.days(-1))
        for published in (True, False):
            Bill.objects.create(
                business_year=year, member=self.anna, bill_date=long_ago, booking_date=long_ago, published=published)
        next_month = (self.today.replace(day=1) + datetime.timedelta(days=32)).replace(day=15)
        self.job(next_month, job_type=self.tour, pinned=True)

    def setUp(self):
        *_, self.tour = self.distribution_types()

    def recipients(self, name):
        # Ein Mitglied wird nur einmal als Ersteinschreibung gemeldet
        FirstSignupNotice.objects.all().delete()
        run, messages = self.run_report(name)
        return run, sorted(message.to[0].split('@')[0] for message in messages)

    def test_rhythmus(self):
        """Montag, 1.2.2027: alle fällig; am Dienstag nur noch die täglichen."""
        monday = datetime.date(2027, 2, 1)
        daily = ['first-signups', 'inconsistent-subscriptions', 'unpinned-jobs']
        for hour, day, expected in ((5, monday, []), (6, monday, sorted(REPORTS)),
                                    (6, monday + datetime.timedelta(days=1), daily)):
            with self.subTest(day=day, hour=hour), at(hour, day=day):
                self.assertEqual(sorted(run.job for run in run_due_jobs() if run.job in REPORTS), expected)

    def test_nur_die_eigene_berechtigung(self):
        self.add_cases()
        for name, codename in REPORTS.items():
            self.assign(self.member(name), codename)
        for name in REPORTS:
            with self.subTest(name=name):
                self.assertEqual(self.recipients(name)[1], [name])

    def test_superuser_nur_mit_zuweisung(self):
        self.add_cases()
        self.superuser('Sam')
        emil = self.superuser('Emil')
        for name, codename in REPORTS.items():
            with self.subTest(name=name):
                run, recipients = self.recipients(name)
                self.assertEqual(recipients, [])
                permission = Permission.objects.get(codename=codename)
                self.assertIn(f'«{permission.name}» ist niemandem zugewiesen', run.result)

                # am Benutzer und über eine Gruppe, trotzdem nur eine Mail
                group = Group.objects.create(name=name)
                group.permissions.add(permission)
                emil.groups.add(group)
                emil.user_permissions.add(permission)
                self.assertEqual(self.recipients(name)[1], ['emil'])

    def test_ohne_anlass(self):
        BusinessYear.objects.create(name='A', start_date=self.today, end_date=self.today)
        for name, codename in REPORTS.items():
            self.assign(self.anna, codename)
            with self.subTest(name=name):
                self.assertSilent(name)
        self.assertEqual(mail.outbox, [])

    def test_protokoll_ohne_personendaten(self):
        self.add_cases()
        rita = self.member('Rita')
        for name, codename in REPORTS.items():
            self.assign(rita, codename)
            with self.subTest(name=name):
                run, recipients = self.recipients(name)
                self.assertEqual(recipients, ['rita'])
                self.assertIn('Mail an 1 Empfänger.', run.result)
                self.assertRegex(run.log, r'\d\d:\d\d:\d\d \D+ \d+')
                for text in ('Anna', 'Rita', 'Test', '@'):
                    self.assertNotIn(text, run.log + run.result)
                if name == 'unpaid-bills':
                    self.assertIn(
                        'Rechnungen: 1 anstehend, 1 unveröffentlicht, 1 nicht angekündigt, 1 unbezahlt.', run.result)

    def test_keine_vorschau(self):
        self.assertFalse(any(registry.jobs[name].has_preview for name in REPORTS))
