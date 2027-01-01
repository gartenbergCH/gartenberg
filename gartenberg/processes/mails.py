"""Mails aus einem Prozessschritt: Variablen, Vorbereiten aus der Vorlage und Versand (openspec: process-mails).

Variablen ersetzt ein eigener Ausdruck statt eines Django-Templates: Wer Vorlagen pflegt, könnte sonst über Attribute
beliebige Daten ausgeben.
"""
import html
import re

from django.core.mail import EmailMultiAlternatives
from django.template.loader import get_template
from django.utils.html import escape, strip_tags
from django.utils.safestring import mark_safe
from juntagrico.config import Config
from juntagrico.mailer import trim_newlines
from juntagrico.util.html import EmailHtmlParser

from gartenberg.models import ProcessMailAttachment, ProcessMailTemplate
from gartenberg.processes.definition import COMMON_VARIABLES, Link
from gartenberg.processes.registry import mail_key

PLACEHOLDER = re.compile(r'\{\{([^{}]*)\}\}')


# Variablen

def _name(placeholder):
    """Name ohne die Formatierung und die geschützten Leerzeichen, die der Editor einfügen kann."""
    return ' '.join(html.unescape(strip_tags(placeholder[1])).split())


def descriptions(definition):
    """Erklärung aller Variablen einer Prozessart nach Name."""
    return COMMON_VARIABLES | {name: variable.description for name, variable in definition.variables.items()}


def unknown_variables(text, definition):
    known = {name.casefold() for name in descriptions(definition)}
    return [name for name in variables_in(text) if name.casefold() not in known]


def variables_in(text):
    """Namen der Variablen in Betreff oder HTML-Text, jeder einmal."""
    return list(dict.fromkeys(_name(match) for match in PLACEHOLDER.finditer(text)))


def syntax_error(text):
    """Was an den Variablen in Betreff oder HTML-Text nicht stimmt, sonst leer."""
    if re.search(r'<a [^>]*(\{\{|%7B%7B)', text, re.IGNORECASE):
        return 'Eine Variable kann nicht die Adresse eines Links sein.'
    rest = PLACEHOLDER.sub('', text)
    if '{{' in rest or '}}' in rest:
        return 'Eine Variable ist unvollständig, sie braucht «{{» und «}}».'
    return ''


def variable_values(context, sender):
    """Aktuelle Werte nach kleingeschriebenem Namen; `sender` ist das Mitglied, das die Mail versendet."""
    member = context.process.member
    values = {'Vorname': member.first_name, 'Nachname': member.last_name, 'Absender': sender.get_name()}
    values |= {name: variable.value(context) for name, variable in context.definition.variables.items()}
    return {name.casefold(): value for name, value in values.items()}


def fill_subject(text, values):
    """Setzt die Werte ein; Variablen ohne Wert bleiben stehen."""
    return _fill(text, values, lambda value: value.label if isinstance(value, Link) else ' '.join(str(value).split()))


def fill_body(text, values):
    """Wie `fill_subject` für HTML: Werte erscheinen wörtlich, Links als solche."""
    return _fill(text, values, _as_html)


def _as_html(value):
    if isinstance(value, Link):
        return f'<a href="{escape(value.address)}">{escape(value.label)}</a>'
    return str(escape(value)).replace('\n', '<br>')


def _fill(text, values, render):
    def replacement(match):
        value = values.get(_name(match).casefold())
        return match[0] if value in (None, '') else render(value)
    return PLACEHOLDER.sub(replacement, text)


def is_blank(body):
    """Der Editor liefert auch für einen leeren Text Absätze."""
    return not html.unescape(strip_tags(body)).strip()


# Vorbereiten

def prepare(context, step, sender):
    """Betreff und Text aus der Vorlage, mit den aktuellen Werten."""
    template = ProcessMailTemplate.objects.filter(key=mail_key(context.definition, step.mail)).first()
    if template is None:  # entsteht erst mit dem nächsten `migrate`
        return '', ''
    values = variable_values(context, sender)
    return fill_subject(template.subject, values), fill_body(template.body, values)


def attachments(context, step):
    """Die im Moment an der Vorlage hinterlegten Beilagen; ihren Inhalt lädt erst der Zugriff darauf."""
    return list(ProcessMailAttachment.objects.filter(template__key=mail_key(context.definition, step.mail)))


def recipient_problem(member):
    """Weshalb sich dem Mitglied keine Mail senden lässt, sonst leer."""
    return '' if member.email else 'Am Mitglied fehlt eine E-Mail-Adresse.'


# Versand

class _TextParser(EmailHtmlParser):
    """Textfassung mit Listen; juntagrico setzt nur Absätze, Zeilenumbrüche und die Adressen der Links."""
    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == 'li':
            self.text = self.text.rstrip() + '\n- '

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag in ('ul', 'ol'):
            self.text = self.text.rstrip() + '\n\n'
        elif tag in ('div', 'blockquote'):
            self.text += '\n'


def as_text(body):
    parser = _TextParser()
    parser.feed(body)
    parser.close()
    return parser.text.replace('\xa0', ' ').strip()


def compose(member, subject, body, files):
    """Mail an das Mitglied, formatiert und als Text, mit Kontaktadresse und Signatur wie die Rundmail."""
    message = EmailMultiAlternatives(
        subject,
        trim_newlines(get_template('mails/email.txt').render({'subject': subject, 'content': as_text(body)})),
        Config.contacts('general'), [member.email])
    message.attach_alternative(
        get_template(Config.mail_template()).render({'subject': subject, 'content': mark_safe(body)}), 'text/html')
    for file in files:
        message.attach(file.name, bytes(file.content), file.content_type)
    return message
