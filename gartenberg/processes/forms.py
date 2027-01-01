"""Formulare der Prozesse."""
from django import forms
from django.forms.utils import pretty_name
from django.utils import formats
from django.utils.dateparse import parse_date
from djrichtextfield.widgets import RichTextWidget

from gartenberg.processes.access import unassigned
from gartenberg.processes.definition import Info
from gartenberg.processes.mails import is_blank, syntax_error, variables_in
from gartenberg.processes.registry import process_types


def date_input():
    """Datumsauswahl des Browsers; sie verlangt das Datum in dieser Schreibweise."""
    return forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')


class StepForm(forms.Form):
    """Basis für die eigenen Angaben eines Schritts (`Step.form`); `self.context` ist der Stand des Prozesses.

    Gespeichert werden die geprüften Werte als JSON. Ein Datum kommt in `Context.data()` deshalb als Text «2026-05-03»
    zurück, Felder mit Datenbankobjekten sind nicht möglich.
    """
    def __init__(self, *args, context, **kwargs):
        self.context = context
        super().__init__(*args, **kwargs)

    @classmethod
    def describe(cls, data):
        """Gespeicherte Angaben zum Anzeigen; auch solche, deren Feld es nicht mehr gibt."""
        names = [*cls.base_fields, *(name for name in data if name not in cls.base_fields)]  # JSON behält keine Reihenfolge
        return [Info(_label(cls.base_fields.get(name), name), _display(cls.base_fields.get(name), data[name]))
                for name in names if data.get(name) not in (None, '', [])]


def _label(field, name):
    return str(field.label) if field and field.label else pretty_name(name)


def _display(field, value):
    if isinstance(value, bool):
        return 'Ja' if value else 'Nein'
    if isinstance(value, list):
        return ', '.join(_display(field, entry) for entry in value)
    if isinstance(field, forms.DateField) and (date := parse_date(value)):
        return formats.date_format(date, 'd.m.Y')
    if isinstance(field, forms.ChoiceField):
        return str(dict(field.choices).get(value, value))
    return str(value)


class RecordForm(forms.Form):
    """Ausgang und Notiz eines Schritts. Geprüft werden sie in `engine.complete_step`, die Fehler kommen von dort."""
    outcome = forms.ChoiceField(label='Ausgang', required=False, widget=forms.RadioSelect)
    note = forms.CharField(label='Notiz', required=False, widget=forms.Textarea(attrs={'rows': 2}))

    def __init__(self, step, *args, errors=None, **kwargs):
        super().__init__(*args, **kwargs)
        if step.outcomes:
            self.fields['outcome'].choices = [
                (outcome.key, f'{outcome.label} (mit Begründung)' if outcome.note_required else outcome.label)
                for outcome in step.outcomes]
        else:
            del self.fields['outcome']
        for name in self.fields:
            if errors and name in errors.error_dict and not self.has_error(name):
                self.add_error(name, errors.error_dict[name])


class MailContentForm(forms.Form):
    """Betreff und Text, an der Vorlage und am Schritt im selben Editor. Nicht vorgesehenes HTML entfernt das Widget."""
    subject = forms.CharField(label='Betreff', max_length=500, required=False)
    body = forms.CharField(
        label='Text', required=False, widget=RichTextWidget(field_settings='gartenberg.process_mail'))

    def clean_subject(self):
        return self._checked(' '.join(self.cleaned_data['subject'].split()))  # Kopfzeilen vertragen keinen Umbruch

    def clean_body(self):
        body = self.cleaned_data['body']
        return '' if is_blank(body) else self._checked(body)

    def _checked(self, text):
        if error := syntax_error(text):
            raise forms.ValidationError(error)
        return text


class MailForm(MailContentForm):
    """Mail aus einem Schritt; versendet wird sie nur vollständig."""
    # Anzahl der Mails, die beim Öffnen der Seite schon aus dem Schritt versendet waren
    previous = forms.IntegerField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, error=None, **kwargs):
        super().__init__(*args, **kwargs)
        if error:
            self.add_error(None, error)

    def _checked(self, text):
        text = super()._checked(text)
        if names := variables_in(text):
            raise forms.ValidationError(
                f'Ohne Wert: {", ".join(names)}. Bitte die Variable von Hand ersetzen oder entfernen.')
        return text

    def clean(self):
        for name, error in (('subject', 'Bitte einen Betreff eingeben.'), ('body', 'Bitte einen Text eingeben.')):
            if self.cleaned_data.get(name) == '':
                self.add_error(name, error)


class DueForm(forms.Form):
    date = forms.DateField(label='Eigene Frist', widget=date_input())


class AbortForm(forms.Form):
    reason = forms.CharField(label='Begründung', widget=forms.Textarea(attrs={'rows': 2}))


class AssignForm(forms.Form):
    member = forms.ModelChoiceField(None, label='Zuständig', required=False, empty_label='Nicht zugewiesen')

    def __init__(self, managers, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['member'].queryset = managers
        self.fields['member'].label_from_instance = lambda member: member.get_name()
        self.fields['member'].widget.attrs['class'] = 'form-control form-control-sm'


class FilterForm(forms.Form):
    """Filter der Übersicht aus der Adresse. Ein unbekannter Wert wirkt wie «alle», Fehler werden nicht gezeigt."""
    MINE, NOBODY = 'me', 'none'

    type = forms.ChoiceField(label='Prozessart', required=False)
    person = forms.CharField(label='Person', required=False)
    assignee = forms.ChoiceField(label='Zuständig', required=False)

    def __init__(self, managers, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['type'].choices = [('', 'Alle'), *((key, kind.label) for key, kind in process_types.items())]
        self.fields['assignee'].choices = [
            ('', 'Alle'), (self.MINE, 'Mir zugewiesen'), (self.NOBODY, 'Nicht zugewiesen'),
            *((str(member.pk), member.get_name()) for member in managers)]
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'
        self.full_clean()

    @property
    def is_active(self):
        return any(self.cleaned_data.values())

    def apply(self, processes, member):
        """Schränkt die Prozesse ein; `member` ist das angemeldete Mitglied."""
        if key := self.cleaned_data.get('type'):
            processes = processes.filter(type=key)
        for word in self.cleaned_data.get('person', '').split():
            processes = processes.filter(member_name__icontains=word)
        assignee = self.cleaned_data.get('assignee')
        if assignee == self.NOBODY:
            return unassigned(processes)
        if assignee:
            return processes.filter(assignee=member.pk if assignee == self.MINE else assignee)
        return processes
