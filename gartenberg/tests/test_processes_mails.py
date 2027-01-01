"""Mails aus einem Prozessschritt (openspec: process-mails)."""
import datetime
import re
from unittest import mock

from django.apps import apps
from django.contrib.auth.models import Permission
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from juntagrico.entity.member import Member

from gartenberg.models import (
    Process, ProcessMail, ProcessMailAttachment, ProcessMailTemplate, ProcessStep, WatchedEmailAddress, WatchedEmailLog,
    create_process_mail_templates,
)
from gartenberg.processes import mails
from gartenberg.processes.definition import Link, StepMail, Variable
from gartenberg.tests.processes_base import ProcessMixin, at, moment, noted, step
from gartenberg.tests.test_assignment_amount import STORAGES, make_member
from gartenberg.tests.test_processes_pages import DetailTestBase

PDF, PNG = b'%PDF-1.7 Merkblatt', b'\x89PNG\r\n\x1a\n Bild'
WELCOME = StepMail('willkommen', 'Willkommen')
REMINDER = StepMail('mahnung', 'Mahnung', completes=False)
SMTP_SEND = 'django.core.mail.backends.smtp.EmailBackend.send_messages'


def create_templates():
    """Was nach `migrate` geschieht."""
    create_process_mail_templates(apps.get_app_config('gartenberg'))


class VariableTest(SimpleTestCase):
    """Variablen"""
    values = {'vorname': 'Anna', 'frist': None, 'web': Link('Hof & Feld', 'https://a.ch/?a=1&b=2'), 'x': '<b>\nC&A'}

    def test_schreibweisen(self):
        for text in ('{{ Vorname }}', '{{vorname}}', '{{&nbsp;VORNAME&nbsp;}}', '{{ <strong>Vor</strong>name }}'):
            with self.subTest(text=text):
                self.assertEqual(mails.fill_body(f'<p>Hallo {text}!</p>', self.values), '<p>Hallo Anna!</p>')

    def test_umlaut_und_leerzeichen(self):
        self.assertEqual(mails.fill_body('{{ Datum der  Führung }}', {'datum der führung': '3. Mai'}), '3. Mai')

    def test_wert_mit_sonderzeichen(self):
        self.assertEqual(mails.fill_body('{{ x }}', self.values), '&lt;b&gt;<br>C&amp;A')
        self.assertEqual(mails.fill_subject('{{ x }}', self.values), '<b> C&A')  # ohne Zeilenumbruch

    def test_link(self):
        self.assertEqual(mails.fill_body('{{ web }}', self.values),
                         '<a href="https://a.ch/?a=1&amp;b=2">Hof &amp; Feld</a>')
        self.assertEqual(mails.fill_subject('{{ web }}', self.values), 'Hof & Feld')

    def test_ohne_wert_bleibt_sie_stehen(self):
        text = mails.fill_body('{{ Frist }} {{ Fehlt }} {{ Vorname }} {{ Frist }}', self.values)
        self.assertEqual(text, '{{ Frist }} {{ Fehlt }} Anna {{ Frist }}')
        self.assertEqual(mails.variables_in(text), ['Frist', 'Fehlt'])

    def test_werte_werden_nicht_erneut_ersetzt(self):
        self.assertEqual(mails.fill_subject('{{ a }}', {'a': '{{ b }}', 'b': 'nein'}), '{{ b }}')

    def test_fehlerhafte_schreibweise(self):
        for text, expected in (('{{ Vorname }', 'unvollständig'), ('Vorname }}', 'unvollständig'),
                               ('<a href="{{ Link }}">x</a>', 'Adresse eines Links'),
                               ('<a href="https://a.ch/%7B%7BLink%7D%7D">x</a>', 'Adresse eines Links')):
            with self.subTest(text=text):
                self.assertIn(expected, mails.syntax_error(text))
        for text in ('<p><a href="https://a.ch">{{ Link }}</a></p>', 'a < b {{ Link }}', 'ohne {einfache} Klammern'):
            self.assertEqual(mails.syntax_error(text), '')

    def test_textfassung(self):
        self.assertEqual(
            mails.as_text('<p>Hallo&nbsp;Anna<br>wie geht es?</p>\n<ul><li>Eins</li><li>&lt;Zwei&gt;</li></ul>'
                          '<p><a href="https://a.ch/?a=1&amp;b=2">Hier</a></p>'),
            'Hallo Anna\nwie geht es?\n- Eins\n- <Zwei>\n\nHier ( https://a.ch/?a=1&b=2 )')


class CreateTemplatesTest(ProcessMixin, TestCase):
    """Vorlagen in der Datenverwaltung: Anlegen"""
    def test_neue_prozessart(self):
        self.define(step('a', mail=WELCOME))
        create_templates()
        ProcessMailTemplate.objects.update(subject='Hallo', body='<p>Text</p>')
        self.define(step('a', mail=WELCOME), key='zweite')
        self.define(step('a', mail=WELCOME), step('b', mail=REMINDER), step('c'))
        for _ in range(2):  # das zweite `migrate` ändert nichts
            call_command('migrate', verbosity=0)
            self.assertEqual(
                list(ProcessMailTemplate.objects.values_list('key', 'subject', 'body')),
                [('test.mahnung', '', ''), ('test.willkommen', 'Hallo', '<p>Text</p>'), ('zweite.willkommen', '', '')])


@override_settings(STORAGES=STORAGES)
class TemplateAdminTestBase(ProcessMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.define(step('a', mail=WELCOME), step('b', mail=REMINDER),
                    variables={'Kündigungsdatum': Variable('Wann gekündigt wurde', lambda context: None)})
        create_templates()
        self.template = ProcessMailTemplate.objects.get(key='test.willkommen')
        self.user = make_member('Karin', 'karin@e2e-test.local').user
        self.user.is_staff = True
        self.user.save()
        self.login('view', 'change', 'delete')

    def login(self, *actions):
        self.user.user_permissions.set(Permission.objects.filter(
            codename__in=[f'{action}_processmailtemplate' for action in actions]))
        self.client.force_login(self.user)

    def url(self, template=None, action='change'):
        return reverse(f'admin:gartenberg_processmailtemplate_{action}', args=[(template or self.template).pk])

    def list(self):
        return self.client.get(reverse('admin:gartenberg_processmailtemplate_changelist'))

    def save(self, *files, remove=(), follow=True, **fields):
        existing = list(self.template.attachments.values_list('pk', flat=True))
        data = {'subject': 'Hallo', 'body': '<p>Text</p>', **fields, 'attachments-INITIAL_FORMS': len(existing),
                'attachments-TOTAL_FORMS': len(existing) + len(files)}
        for index, pk in enumerate(existing):
            data |= {f'attachments-{index}-id': pk, f'attachments-{index}-template': self.template.pk}
            if pk in remove:
                data[f'attachments-{index}-DELETE'] = 'on'
        for index, (name, content) in enumerate(files, len(existing)):
            data[f'attachments-{index}-file'] = SimpleUploadedFile(name, content, 'application/x-beliebig')
        response = self.client.post(self.url(), data, follow=follow)
        self.template.refresh_from_db()
        return response

    def attach(self, name='Merkblatt.pdf', content=PDF, **fields):
        return ProcessMailAttachment.objects.create(**{
            'template': self.template, 'name': name, 'content': content, 'content_type': 'application/pdf',
            'size': len(content), **fields})

    def names(self):
        return list(self.template.attachments.values_list('name', flat=True))


class TemplateAdminTest(TemplateAdminTestBase):
    """Vorlagen in der Datenverwaltung, Grafischer Editor, Variablen"""
    def row(self, label):
        return re.search(rf'<tr><th class="field-__str__">[^/]*{label}<.*?</tr>|<tr>(?:(?!</tr>).)*{label}.*?</tr>',
                         self.list().content.decode(), re.DOTALL).group()

    def test_liste(self):
        self.save()
        self.assertEqual(self.row('Testablauf: Willkommen').count('alt="True"'), 2)
        self.assertEqual(self.row('Testablauf: Mahnung').count('alt="False"'), 1)
        self.assertNotContains(self.list(), 'processmailtemplate/add')

    def test_mail_entfaellt(self):
        self.define(step('b', mail=REMINDER))
        self.assertIn('alt="False"', self.row('test.willkommen'))
        self.assertContains(self.client.get(self.url()), 'sieht keine Prozessart mehr vor')
        used = ProcessMailTemplate.objects.get(key='test.mahnung')
        self.assertEqual(self.client.post(self.url(used, 'delete'), {'post': 'yes'}).status_code, 403)
        self.client.post(self.url(action='delete'), {'post': 'yes'})
        self.assertEqual(ProcessMailTemplate.objects.get(), used)

    def test_sammelaktion_loescht_keine_verwendete(self):
        self.client.post(reverse('admin:gartenberg_processmailtemplate_changelist'), {
            'action': 'delete_selected', '_selected_action': [self.template.pk], 'post': 'yes'})
        self.assertEqual(ProcessMailTemplate.objects.count(), 2)

    def test_formatierter_text_bleibt(self):
        body = '<p style="text-align:center"><strong>Hallo</strong> <em>du</em></p><ul><li>Eins</li></ul>'
        self.save(body=body)
        self.assertEqual(self.template.body, body)
        self.assertContains(self.client.get(self.url()), '&lt;strong&gt;Hallo&lt;/strong&gt;')

    def test_skript_wird_entfernt(self):
        self.save(body='<p onclick="x()">Hallo<script>alert(1)</script><img src="x"></p>')
        self.assertEqual(self.template.body, '<p>Hallo</p>')

    def test_leerer_absatz_gilt_als_leer(self):
        self.save(body='<p>&nbsp;</p>')
        self.assertEqual(self.template.body, '')

    def test_unbekannte_variable(self):
        for fields in ({'body': '<p>{{ Vornmae }}</p>'}, {'subject': 'Hallo {{ Vornmae }}'}):
            with self.subTest(fields=fields):
                self.assertContains(self.save(**fields), 'Unbekannte Variable: Vornmae')
                self.assertEqual(self.template.subject, '')

    def test_bekannte_variablen(self):
        self.save(subject='{{ VORNAME }}', body='<p>{{ kündigungsdatum }} {{ Absender }} {{ Nachname }}</p>')
        self.assertEqual(self.template.subject, '{{ VORNAME }}')

    def test_liste_der_variablen(self):
        response = self.client.get(self.url())
        for text in ('{{ Kündigungsdatum }}</code> Wann gekündigt wurde', '{{ Vorname }}', '{{ Nachname }}',
                     '{{ Absender }}'):
            self.assertContains(response, text)

    def test_rechte(self):
        self.login('view')
        self.assertContains(self.client.get(self.url()), 'Testablauf: Willkommen')
        self.assertEqual(self.save(follow=False).status_code, 403)
        self.login()
        self.assertEqual(self.client.get(self.url()).status_code, 403)


class AttachmentTest(TemplateAdminTestBase):
    """Beilagen einer Vorlage, Zulässige Beilagen"""
    def test_zwei_beilagen(self):
        self.save(('Merkblatt für Köche.pdf', PDF), ('Plan.PNG', PNG))
        self.assertEqual(
            list(self.template.attachments.values_list('name', 'content_type', 'size')),
            [('Merkblatt für Köche.pdf', 'application/pdf', len(PDF)), ('Plan.PNG', 'image/png', len(PNG))])
        response = self.client.get(self.url())
        for text in ('Merkblatt für Köche.pdf</a>', 'Plan.PNG</a>', f'{len(PDF)}\xa0Bytes'):
            self.assertContains(response, text)

    def test_ersetzen(self):
        old = self.attach('Merkblatt 2026.pdf')
        self.save(('Merkblatt 2027.pdf', PDF), remove=[old.pk])
        self.assertEqual(self.names(), ['Merkblatt 2027.pdf'])

    def test_unveraendert(self):
        self.attach()
        self.save(subject='Neu')
        self.assertEqual((self.template.subject, self.names()), ('Neu', ['Merkblatt.pdf']))
        self.assertEqual(bytes(self.template.attachments.get().content), PDF)

    def test_unzulaessig(self):
        for name, content, reason in (
            ('Rechnung.pdf', b'MZ Programm', 'Der Inhalt passt nicht zur Endung.'),
            ('Bild.png', PDF, 'Der Inhalt passt nicht zur Endung.'),
            ('leer.pdf', b'', 'Die Datei ist leer.'),
            ('Brief.docx', b'PK', 'Erlaubt sind nur PDF, PNG und JPEG.'),
            ('ohne', PDF, 'Erlaubt sind nur PDF, PNG und JPEG.'),
        ):
            with self.subTest(name=name):
                self.assertContains(self.save((name, content)), f'«{name}»: {reason}')
                self.assertEqual((self.template.subject, self.names()), ('', []))

    def test_zusammen_zu_gross(self):
        large = self.attach('gross.pdf', size=8 * 1024 ** 2)
        addition = ('neu.pdf', PDF.ljust(3 * 1024 ** 2))
        response = self.save(addition)
        self.assertContains(response, '«neu.pdf»: Alle Beilagen zusammen dürfen höchstens 10,0\xa0MB gross sein.')
        self.assertEqual(self.names(), ['gross.pdf'])
        self.save(addition, remove=[large.pk])
        self.assertEqual(self.names(), ['neu.pdf'])

    def test_herunterladen(self):
        attachment = self.attach('Merkblatt für Köche.pdf')
        for actions in (['view'], ['change']):
            self.login(*actions)
            response = self.client.get(reverse('process-attachment', args=[attachment.pk]))
            self.assertEqual((response.content, response['Content-Type']), (PDF, 'application/pdf'))
            self.assertEqual(response['Content-Disposition'],
                             "attachment; filename*=utf-8''Merkblatt%20f%C3%BCr%20K%C3%B6che.pdf")

    def test_ohne_zugriff(self):
        address = reverse('process-attachment', args=[self.attach().pk])
        self.login()
        self.assertEqual(self.client.get(address).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(address).status_code, 302)
        self.client.force_login(self.manager('Anna'))
        self.assertEqual(self.client.get(address).status_code, 200)

    def test_nur_leserecht(self):
        attachment = self.attach()
        self.save()
        self.login('view')
        response = self.client.get(self.url())
        self.assertContains(response, 'Merkblatt.pdf</a>')
        self.assertContains(response, '<p>Text</p>')  # formatiert statt als Quelltext
        for text in ('type="file"', 'name="attachments-0-DELETE"'):
            self.assertNotContains(response, text)
        self.assertEqual(self.save(('neu.pdf', PDF), remove=[attachment.pk], follow=False).status_code, 403)
        self.assertEqual(self.names(), ['Merkblatt.pdf'])

    def test_laedt_keine_inhalte(self):
        self.attach()
        for name, load in (('Liste', self.list), ('Formular', lambda: self.client.get(self.url()))):
            with self.subTest(name), CaptureQueriesContext(connection) as queries:
                self.assertEqual(load().status_code, 200)
            self.assertFalse([query['sql'] for query in queries if '"content"' in query['sql']])


class MailTestBase(DetailTestBase):
    def start_mail(self, *steps, subject='Hallo {{ Vorname }}', body='<p>Hallo {{ Vorname }}</p>', **fields):
        """Prozess, zu dessen Mails es gleich lautende Vorlagen gibt."""
        self.define(*(steps or [step('a', mail=WELCOME), step('b', 'a')]), **fields)
        create_templates()
        ProcessMailTemplate.objects.update(subject=subject, body=body)
        return self.start()

    def attach(self, name='Merkblatt.pdf', content=PDF):
        return ProcessMailAttachment.objects.create(
            template=ProcessMailTemplate.objects.first(), name=name, content=content, size=len(content),
            content_type='application/pdf')

    def send(self, key='a', previous=0, **fields):
        return self.act('step-mail', key, **{
            'subject': 'Willkommen', 'body': '<p>Hallo Mia</p>', 'previous': previous, **fields})

    def value(self, response, name, key='a'):
        html = self.step_html(response, key)
        if name == 'body':
            return re.search(r'<textarea name="body".*?>\s*(.*?)</textarea>', html, re.DOTALL)[1]
        return re.search(r'<input[^>]*name="subject"[^>]*>', html)[0]


class PrepareTest(MailTestBase):
    """Mail vorbereiten"""
    def test_ausgefuellt(self):
        self.start_mail(body='<p>Hallo {{ Vorname }} {{ Nachname }}, {{ Absender }}</p>')
        Member.objects.filter(pk=self.member.pk).update(email='neu@e2e-test.local')
        response = self.open()
        self.assertIn('value="Hallo Mia"', self.value(response, 'subject'))
        self.assertEqual(self.value(response, 'body'), '&lt;p&gt;Hallo Mia Test, Anna Test&lt;/p&gt;')
        self.assertIn('An: Mia Test &lt;neu@e2e-test.local&gt;', self.step_html(response, 'a'))
        self.assertContains(response, 'tinymce.min.js', count=1)

    def test_anpassen_aendert_die_vorlage_nicht(self):
        self.start_mail()
        self.send(subject='Anders', body='<p>Anders</p>')
        self.assertEqual(ProcessMailTemplate.objects.get().subject, 'Hallo {{ Vorname }}')

    def test_leere_vorlage(self):
        self.start_mail(subject='', body='')
        response = self.open()
        self.assertEqual(self.value(response, 'body'), '')
        self.assertContains(response, 'noch nicht ausgefüllt')
        ProcessMailTemplate.objects.all().delete()
        self.assertContains(self.open(), 'noch nicht ausgefüllt')

    def test_nur_an_offenen_schritten(self):
        self.start_mail(step('a', detect=noted('nie')), step('b', 'a', mail=WELCOME))
        response = self.open()
        self.assertNotContains(response, 'Mail versenden')
        self.assertNotContains(response, 'tinymce')

    def test_ohne_adresse_oder_mitglied(self):
        self.start_mail()
        Member.objects.filter(pk=self.member.pk).update(email='')
        response = self.open()
        self.assertContains(response, 'Am Mitglied fehlt eine E-Mail-Adresse.')
        self.assertNotContains(response, 'Mail versenden')
        self.assertContains(self.send(), 'Nicht übernommen: Am Mitglied fehlt')
        Member.objects.filter(pk=self.member.pk).delete()
        for response in (self.open(), self.send()):
            self.assertContains(response, 'nicht mehr vorhanden')
            self.assertNotContains(response, 'Mail versenden')
        self.assertEqual(mail.outbox, [])

    def test_beilagen_zum_herunterladen(self):
        self.start_mail()
        attachment = self.attach()
        html = self.step_html(self.open(), 'a')
        self.assertIn(reverse('process-attachment', args=[attachment.pk]), html)
        self.assertIn('Merkblatt.pdf</a> (18\xa0Bytes)', html)
        self.assertNotIn('type="file"', html)


class SendTest(MailTestBase):
    """Versand, Beilagen beim Versand, Wirkung auf den Schritt"""
    def test_formatiert_und_als_text(self):
        self.start_mail()
        with override_settings(CONTACTS={'general': 'hof@gartenberg.ch'}):
            self.send(body='<ul><li>Eins</li><li>Zwei</li></ul><p><a href="https://a.ch/x">Hier</a></p>'
                           '<script>alert(1)</script>')
        message = mail.outbox[0]
        self.assertEqual((message.to, message.cc, message.bcc, message.from_email, message.subject),
                         (['mia@e2e-test.local'], [], [], 'hof@gartenberg.ch', 'Willkommen'))
        for text in ('- Eins\n- Zwei', 'Hier ( https://a.ch/x )', 'https://www.gartenberg.ch'):
            self.assertIn(text, message.body)
        html, content_type = message.alternatives[0]
        self.assertEqual(content_type, 'text/html')
        self.assertIn('<li>Eins</li>', html)
        self.assertIn('<a href="https://www.gartenberg.ch">', html)  # Signatur
        self.assertNotIn('alert', html + message.body)
        self.assertEqual(message.attachments, [])

    def test_beilagen(self):
        self.start_mail()
        self.attach('Merkblatt für Köche.pdf')
        self.attach('Plan.pdf', b'%PDF-2')
        self.send()
        names = ['Merkblatt für Köche.pdf', 'Plan.pdf']
        self.assertEqual([tuple(attachment) for attachment in mail.outbox[0].attachments],
                         [(names[0], PDF, 'application/pdf'), (names[1], b'%PDF-2', 'application/pdf')])
        received = [part.get_filename() for part in mail.outbox[0].message().walk() if part.get_filename()]
        self.assertEqual(received, names)
        ProcessMailAttachment.objects.all().delete()
        self.assertEqual(ProcessMail.objects.get().attachments, names)
        self.assertIn('Beilagen: Merkblatt für Köche.pdf, Plan.pdf', self.step_text(self.open(), 'a'))

    def test_erledigt_den_schritt(self):
        self.start_mail()
        with at(5, hour=14):
            response = self.send()
        self.assertContains(response, 'Die Mail ist versendet.')
        self.assertStates(a='done', b='open')
        record = self.record('a')
        self.assertEqual((record.completed_at, record.completed_by, record.completed_by_name, record.source),
                         (moment(5, hour=14), self.anna, 'Anna Test', ProcessStep.MAIL))
        text = self.step_text(response, 'a')
        self.assertIn('05.05.2026 14:00, durch Mail, Anna Test', text)
        self.assertIn('Mail versendet 05.05.2026 14:00, Anna Test: «Willkommen»', text)

    def test_letzter_schritt_schliesst_ab(self):
        self.start_mail(step('a', mail=WELCOME))
        self.assertIn('«Willkommen»', self.step_text(self.send(), 'a'))
        self.assertStatus(Process.COMPLETED)

    def test_zweite_mahnung(self):
        def two_weeks_later(context):
            sent = context.mails('a')
            return sent[-1].sent_at.date() + datetime.timedelta(days=14) if sent else None
        self.start_mail(step('a', mail=REMINDER, due=two_weeks_later))
        with at(20):
            self.send(subject='Erste')
        with at(1, month=6):
            response = self.send(subject='Zweite', previous=1)
        text = self.step_text(response, 'a')
        self.assertIn('fällig am 15.06.2026', text)
        self.assertIn('«Erste»', text)
        self.assertIn('«Zweite»', text)
        self.assertStates(a='open')
        self.act('abort', reason='Bezahlt')  # der Vermerk bleibt auch ohne Erledigung sichtbar
        self.assertIn('«Zweite»', self.step_text(self.open(), 'a'))

    def test_ohne_mail_erledigen(self):
        self.start_mail()
        self.act('step-complete', 'a')
        self.assertStates(a='done', b='open')
        self.assertEqual(mail.outbox, [])

    def test_wieder_oeffnen_und_erneut_senden(self):
        self.start_mail()
        self.send()
        self.act('step-reopen', 'a')
        self.assertIn('name="previous" value="1"', self.step_html(self.open(), 'a'))
        self.send(previous=1)
        self.assertEqual(len(mail.outbox), 2)

    def test_beobachtete_adresse(self):
        self.start_mail()
        WatchedEmailAddress.objects.create(address='mia@e2e-test.local')
        with override_settings(EMAIL_BACKEND='gartenberg.mail_backend.WatchedEmailBackend'):
            with mock.patch(SMTP_SEND, return_value=1):
                self.send()
        log = WatchedEmailLog.objects.get()
        self.assertEqual((log.subject, log.role, log.status), ('Willkommen', 'to', 'sent'))


class RejectedMailTest(MailTestBase):
    """Keine unvollständigen Mails, Kein falscher oder doppelter Versand"""
    def assertNotSent(self):
        self.assertEqual(mail.outbox, [])
        self.assertFalse(ProcessMail.objects.exists())
        self.assertStates(a='open', b='waiting')

    def test_wert_fehlt(self):
        self.start_mail(body='<p>Ende: {{ Beendigungsdatum }}</p>',
                        variables={'Beendigungsdatum': Variable('', lambda context: None)})
        self.assertIn('{{ Beendigungsdatum }}', self.value(self.open(), 'body'))
        response = self.send(body='<p>Mein Ende: {{ Beendigungsdatum }}</p>')
        self.assertIn('Ohne Wert: Beendigungsdatum.', self.step_text(response, 'a'))
        self.assertIn('Mein Ende', self.value(response, 'body'))
        self.assertNotSent()
        self.send(body='<p>Mein Ende: 3. Mai</p>')
        self.assertEqual(len(mail.outbox), 1)

    def test_unvollstaendig(self):
        self.start_mail()
        for fields, error in (
            ({'subject': ' '}, 'Bitte einen Betreff eingeben.'),
            ({'body': '<p>&nbsp;</p>'}, 'Bitte einen Text eingeben.'),
            ({'body': '<script>x</script>'}, 'Bitte einen Text eingeben.'),
            ({'subject': 'Hallo {{ Vorname }}'}, 'Ohne Wert: Vorname.'),
            ({'body': '<p>{{ Vorname }</p>'}, 'unvollständig'),
        ):
            with self.subTest(fields=fields):
                self.assertIn(error, self.step_text(self.send(**fields), 'a'))
                self.assertNotSent()

    def test_umbruch_im_betreff(self):
        self.start_mail()
        self.send(subject='Hallo\r\nBcc: alle@example.com')
        self.assertEqual(mail.outbox[0].subject, 'Hallo Bcc: alle@example.com')
        self.assertEqual(mail.outbox[0].recipients(), ['mia@e2e-test.local'])

    def test_mailserver_nicht_erreichbar(self):
        self.start_mail()
        WatchedEmailAddress.objects.create(address='mia@e2e-test.local')
        with override_settings(EMAIL_BACKEND='gartenberg.mail_backend.WatchedEmailBackend'):
            with mock.patch(SMTP_SEND, side_effect=ConnectionRefusedError), self.assertLogs('gartenberg', 'ERROR'):
                response = self.send(body='<p>Lange geschrieben</p>')
        self.assertIn('Die Mail liess sich nicht versenden.', self.step_text(response, 'a'))
        self.assertIn('Lange geschrieben', self.value(response, 'body'))
        self.assertNotSent()
        self.assertEqual(WatchedEmailLog.objects.get().status, 'error')

    def test_nichts_versendet(self):
        """Etwa im Debug-Modus, wenn die Whitelist die Adresse entfernt."""
        self.start_mail()
        with mock.patch('django.core.mail.EmailMultiAlternatives.send', return_value=0):
            self.assertIn('liess sich nicht versenden', self.step_text(self.send(), 'a'))
        self.assertNotSent()

    def test_doppelt_geklickt(self):
        self.start_mail(step('a', mail=REMINDER))
        self.send()
        self.assertContains(self.send(), 'ging inzwischen bereits eine Mail hinaus')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(ProcessMail.objects.count(), 1)

    def test_nicht_mehr_offen(self):
        self.start_mail()
        self.send()
        self.assertContains(self.send(), '«A» ist bereits erledigt.')
        self.assertEqual(len(mail.outbox), 1)

    def test_anlass_inzwischen_weggefallen(self):
        self.start_mail()
        self.note('zurückgezogen')
        self.assertContains(self.send(), 'Der Prozess ist inzwischen beendet.')
        self.assertStatus(Process.ABORTED)
        self.assertEqual(mail.outbox, [])

    def test_hindernis(self):
        self.start_mail(step('a', mail=WELCOME, obstacle=lambda context: 'Das Kündigungsdatum fehlt.'), step('b', 'a'))
        self.assertNotContains(self.open(), 'Mail versenden')
        self.assertContains(self.send(), 'Nicht übernommen: Das Kündigungsdatum fehlt.')
        self.assertNotSent()

    def test_schritt_ohne_mail(self):
        self.start_mail(step('a'), step('b', 'a'))
        self.assertContains(self.send(), 'sieht keine Mail vor')
        self.assertNotSent()

    def test_fehler_nach_dem_versand(self):
        """Ein Fehler in der Definition des Folgeschritts macht den Vermerk nicht rückgängig."""
        def failing(context):
            raise RuntimeError
        self.start_mail(step('a', mail=WELCOME), step('b', 'a', detect=failing))
        with self.assertLogs('gartenberg', 'ERROR'):
            self.send()
        self.assertEqual((len(mail.outbox), ProcessMail.objects.count()), (1, 1))
        self.assertEqual(self.record('a').source, ProcessStep.MAIL)
