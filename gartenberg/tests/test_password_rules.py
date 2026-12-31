from django.test import TestCase, override_settings

from gartenberg.tests.test_assignment_amount import STORAGES, make_member


@override_settings(STORAGES=STORAGES)
class PasswordRulesTest(TestCase):
    """Zu schwache Passwörter muss man nach dem Login ändern, bevor andere Seiten zugänglich sind."""

    @classmethod
    def setUpTestData(cls):
        cls.member = make_member('Anna', 'anna@e2e-test.local')
        # juntagrico setzt confirmed beim Anlegen zurück, das Login verlangt aber eine bestätigte Adresse
        type(cls.member).objects.filter(pk=cls.member.pk).update(confirmed=True)

    def login(self, password):
        self.client.logout()
        self.member.set_password(password)
        response = self.client.post('/accounts/login/', {'username': self.member.email, 'password': password})
        self.assertEqual(response.status_code, 302)

    def change(self, old, new):
        return self.client.post('/my/password', {'old_password': old, 'new_password1': new, 'new_password2': new})

    def test_schwaches_passwort_muss_geaendert_werden(self):
        self.login('ABCD1234')  # so lang wie das von juntagrico erzeugte Passwort neuer Mitglieder
        self.assertRedirects(self.client.get('/my/profile'), '/my/password')
        self.assertEqual(self.change('ABCD1234', 'kurz').status_code, 200)
        self.assertRedirects(self.client.get('/my/profile'), '/my/password')
        self.assertEqual(self.change('ABCD1234', 'blaue-karotten-tanzen').status_code, 302)
        self.assertEqual(self.client.get('/my/profile').status_code, 200)

    def test_sicheres_passwort_bleibt(self):
        self.login('blaue-karotten-tanzen')
        self.assertEqual(self.client.get('/my/profile').status_code, 200)
