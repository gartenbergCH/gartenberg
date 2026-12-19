"""Wertebereich für das Feld «Wert» einer Zuweisung im Admin (openspec: assignment-admin)."""
import datetime

from django.contrib import admin
from django.forms import CheckboxInput, MultiWidget
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from juntagrico.entity.jobs import ActivityArea, AreaCoordinator, Assignment, JobType, OneTimeJob, RecuringJob
from juntagrico.entity.location import Location
from juntagrico.entity.member import Member

from gartenberg.assignment_admin import AssignmentAmountForm

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
ERROR_TEXT = 'Der Wert muss grösser als 0 und höchstens 10 sein.'


def make_member(first_name, email):
    return Member.objects.create(
        first_name=first_name, last_name='Test', email=email,
        addr_street='Teststrasse 1', addr_zipcode='5000', addr_location='Aarau',
        phone='079 333 33 33', confirmed=True, reachable_by_email=False,
    )


class Fixtures:
    @classmethod
    def set_up_data(cls):
        location = Location.objects.create(name='Hof')
        cls.area = ActivityArea.objects.create(name='Feld')
        cls.job_type = JobType.objects.create(
            name='Aktionstag', activityarea=cls.area, default_duration=2, location=location,
        )
        future = (timezone.now() + datetime.timedelta(days=7)).replace(second=0, microsecond=0)
        cls.job = RecuringJob.objects.create(type=cls.job_type, slots=4, time=future)
        cls.one_time_job = OneTimeJob.objects.create(
            name='Einzeleinsatz', activityarea=cls.area, location=location, slots=4, time=future,
            default_duration=2,
        )
        cls.member = make_member('Helen', 'helen@e2e-test.local')
        cls.member2 = make_member('Nadja', 'nadja@e2e-test.local')
        cls.admin_user = make_member('Karin', 'karin@e2e-test.local').user
        cls.admin_user.is_superuser = True
        cls.admin_user.is_staff = True
        cls.admin_user.save()


class AssignmentAmountFormTest(Fixtures, TestCase):
    """Formular allein: Wertebereich und Ausnahme für unveränderte Werte."""

    @classmethod
    def setUpTestData(cls):
        cls.set_up_data()

    def form(self, amount, instance=None):
        data = {'job': self.job.pk, 'member': self.member.pk, 'amount': amount}
        return AssignmentAmountForm(data=data, instance=instance)

    def test_gueltige_werte(self):
        for amount in ('2', '0.5', '10'):
            with self.subTest(amount=amount):
                form = self.form(amount)
                self.assertTrue(form.is_valid(), form.errors)

    def test_ungueltige_werte(self):
        for amount in ('-2', '0', '10.5', '11'):
            with self.subTest(amount=amount):
                form = self.form(amount)
                self.assertFalse(form.is_valid())
                self.assertEqual(form.errors['amount'], [ERROR_TEXT])

    def test_unveraenderter_bestehender_wert_wird_nicht_geprueft(self):
        for amount in (0, -2):
            with self.subTest(amount=amount):
                assignment = Assignment.objects.create(job=self.job, member=self.member, amount=amount)
                form = AssignmentAmountForm(
                    data={'job': self.job.pk, 'member': self.member.pk, 'amount': str(amount)},
                    initial={'amount': amount}, instance=assignment,
                )
                self.assertTrue(form.is_valid(), form.errors)

    def test_korrektur_eines_ungueltigen_altwerts(self):
        assignment = Assignment.objects.create(job=self.job, member=self.member, amount=-2)
        form = self.form('2', instance=assignment)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        assignment.refresh_from_db()
        self.assertEqual(assignment.amount, 2)

    def test_widget_hinweise(self):
        attrs = self.form('2').fields['amount'].widget.attrs
        self.assertEqual((attrs['min'], attrs['max'], attrs['step']), (0, 10, 'any'))


def form_data(response):
    """POST-Daten aus einer Admin-Changeform-Antwort, wie sie der Browser unverändert senden würde."""
    data = {}

    def add_form(form):
        for bound_field in form:
            widget = bound_field.field.widget
            value = bound_field.value()
            if isinstance(widget, MultiWidget):
                for index, part in enumerate(widget.decompress(value)):
                    if part is not None:
                        data[f'{bound_field.html_name}_{index}'] = part
            elif isinstance(widget, CheckboxInput):
                if value:
                    data[bound_field.html_name] = 'on'
            elif isinstance(value, (list, tuple)):
                data[bound_field.html_name] = [str(v) for v in value]
            elif value is not None:
                data[bound_field.html_name] = str(value)

    add_form(response.context['adminform'].form)
    for inline in response.context['inline_admin_formsets']:
        formset = inline.formset
        add_form(formset.management_form)
        for form in formset.initial_forms:
            add_form(form)
    return data


def assignment_prefix(response):
    for inline in response.context['inline_admin_formsets']:
        if inline.formset.model is Assignment:
            return inline.formset.prefix
    raise AssertionError('Kein Assignment-Inline auf der Seite')


def add_inline_assignment(data, prefix, member, amount):
    total = int(data[f'{prefix}-TOTAL_FORMS'])
    data[f'{prefix}-{total}-member'] = str(member.pk)
    data[f'{prefix}-{total}-amount'] = str(amount)
    data[f'{prefix}-TOTAL_FORMS'] = str(total + 1)


def inline_amount_errors(response):
    for inline in response.context['inline_admin_formsets']:
        if inline.formset.model is Assignment:
            return [error for form in inline.formset.forms for error in form.errors.get('amount', [])]
    return []


@override_settings(STORAGES=STORAGES)
class AssignmentAmountAdminTest(Fixtures, TestCase):
    """Validierung in den drei Admin-Masken."""

    @classmethod
    def setUpTestData(cls):
        cls.set_up_data()

    def setUp(self):
        self.client.force_login(self.admin_user)

    def change_url(self, obj):
        return reverse(f'admin:juntagrico_{obj._meta.model_name}_change', args=(obj.pk,))

    def post_job_with_assignment(self, job, amount, **changes):
        url = self.change_url(job)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = form_data(response)
        add_inline_assignment(data, assignment_prefix(response), self.member, amount)
        data.update(changes)
        return self.client.post(url, data)

    def test_inline_am_job_lehnt_negativen_wert_ab(self):
        response = self.post_job_with_assignment(self.job, -2)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(inline_amount_errors(response), [ERROR_TEXT])
        self.assertFalse(self.job.assignment_set.exists())

    def test_inline_am_job_speichert_gueltigen_wert(self):
        response = self.post_job_with_assignment(self.job, 2)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(list(self.job.assignment_set.values_list('amount', flat=True)), [2])

    def test_inline_am_job_speichert_nichts_bei_ungueltigem_wert(self):
        self.post_job_with_assignment(self.job, -2, additional_description='geändert')
        self.job.refresh_from_db()
        self.assertEqual(self.job.additional_description, '')

    def test_inline_am_einzeljob_lehnt_wert_0_ab(self):
        response = self.post_job_with_assignment(self.one_time_job, 0)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(inline_amount_errors(response), [ERROR_TEXT])
        self.assertFalse(self.one_time_job.assignment_set.exists())

    def assignment_add_data(self, amount):
        return {'job': str(self.job.pk), 'member': str(self.member.pk), 'amount': str(amount)}

    def test_maske_einsaetze_lehnt_wert_15_ab(self):
        response = self.client.post(reverse('admin:juntagrico_assignment_add'), self.assignment_add_data(15))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['adminform'].form.errors['amount'], [ERROR_TEXT])
        self.assertFalse(Assignment.objects.exists())

    def test_maske_einsaetze_speichert_wert_2(self):
        response = self.client.post(reverse('admin:juntagrico_assignment_add'), self.assignment_add_data(2))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(list(Assignment.objects.values_list('amount', flat=True)), [2])

    def test_maske_einsaetze_korrigiert_altwert(self):
        assignment = Assignment.objects.create(job=self.job, member=self.member, amount=-2)
        response = self.client.post(self.change_url(assignment), self.assignment_add_data(2))
        self.assertEqual(response.status_code, 302)
        assignment.refresh_from_db()
        self.assertEqual(assignment.amount, 2)

    def test_maske_einsaetze_aenderung_auf_11_behaelt_alten_wert(self):
        assignment = Assignment.objects.create(job=self.job, member=self.member, amount=1)
        response = self.client.post(self.change_url(assignment), self.assignment_add_data(11))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['adminform'].form.errors['amount'], [ERROR_TEXT])
        assignment.refresh_from_db()
        self.assertEqual(assignment.amount, 1)

    def test_abgesagter_job_mit_wert_0_bleibt_bearbeitbar(self):
        Assignment.objects.create(job=self.job, member=self.member, amount=1)
        Assignment.objects.create(job=self.job, member=self.member2, amount=1)
        self.job.canceled = True
        self.job.save()
        self.assertEqual(set(self.job.assignment_set.values_list('amount', flat=True)), {0})

        url = self.change_url(self.job)
        data = form_data(self.client.get(url))
        data['additional_description'] = 'abgesagt wegen Regen'
        response = self.client.post(url, data)

        self.assertEqual(response.status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.additional_description, 'abgesagt wegen Regen')
        self.assertEqual(set(self.job.assignment_set.values_list('amount', flat=True)), {0})

    def test_absagen_setzt_werte_weiterhin_auf_0(self):
        Assignment.objects.create(job=self.job, member=self.member, amount=2)
        url = self.change_url(self.job)
        data = form_data(self.client.get(url))
        data['canceled'] = 'on'
        response = self.client.post(url, data)

        self.assertEqual(response.status_code, 302)
        self.job.refresh_from_db()
        self.assertTrue(self.job.canceled)
        self.assertEqual(list(self.job.assignment_set.values_list('amount', flat=True)), [0])

    def test_koordinator_erhaelt_fehlermeldung(self):
        coordinator = make_member('Kurt', 'kurt@e2e-test.local')
        AreaCoordinator.objects.create(area=self.area, member=coordinator)
        self.client.force_login(coordinator.user)

        response = self.post_job_with_assignment(self.job, -2)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(inline_amount_errors(response), [ERROR_TEXT])
        self.assertFalse(self.job.assignment_set.exists())


class AssignmentAmountWiringTest(TestCase):
    """Alle drei registrierten Admins verwenden das Formular (schützt vor stillen Regressionen bei Upgrades)."""

    def test_assignment_admin(self):
        self.assertTrue(issubclass(admin.site.get_model_admin(Assignment).form, AssignmentAmountForm))

    def test_job_inlines(self):
        for model in (RecuringJob, OneTimeJob):
            with self.subTest(model=model.__name__):
                forms = [
                    inline.form for inline in admin.site.get_model_admin(model).inlines
                    if inline.model is Assignment
                ]
                self.assertEqual(len(forms), 1)
                self.assertTrue(issubclass(forms[0], AssignmentAmountForm))
