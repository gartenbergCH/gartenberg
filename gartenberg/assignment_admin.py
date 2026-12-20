"""Wertebereich für das Feld «Wert» einer Zuweisung im Admin.

juntagrico definiert ``Assignment.amount`` als FloatField ohne Grenzen. Im Admin lassen sich damit auch negative
Werte erfassen (Tippfehler, z. B. -2 statt 2). Das Formular hier lässt nur ``0 < Wert <= 10`` zu. Es wird in
``GartenbergConfig.ready()`` (apps.py) in die von juntagrico registrierten Admins eingehängt.
"""
from django import forms
from django.contrib import admin
from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext as _

from juntagrico.admins.inlines.assignment_inline import AssignmentInline
from juntagrico.entity.jobs import Assignment, OneTimeJob, RecuringJob

AMOUNT_MIN_EXCLUSIVE = 0
AMOUNT_MAX = 10


class AssignmentAmountForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ('job', 'member', 'core_cache', 'job_extras', 'amount')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields.get('amount')
        if field is not None:
            field.widget.attrs.update(min=AMOUNT_MIN_EXCLUSIVE, max=AMOUNT_MAX, step='any')

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        # Unveränderte bestehende Werte nicht prüfen: abgesagte Jobs (Wert 0) und Altdaten bleiben bearbeitbar.
        is_new = self.instance._state.adding
        if amount is not None and (is_new or 'amount' in self.changed_data):
            if not (AMOUNT_MIN_EXCLUSIVE < amount <= AMOUNT_MAX):
                raise forms.ValidationError(
                    _('Der Wert muss grösser als %(min)s und höchstens %(max)s sein.'),
                    code='amount_out_of_range',
                    params={'min': AMOUNT_MIN_EXCLUSIVE, 'max': AMOUNT_MAX},
                )
        return amount


def _with_amount_form(inline):
    """Unterklasse des registrierten Inlines mit dem Formular, damit dessen übrige Anpassungen erhalten bleiben."""
    return type(inline.__name__, (inline,), {'form': AssignmentAmountForm, '__module__': __name__})


def install(site=admin.site):
    """Hängt das Formular in die registrierten juntagrico-Admins ein (Instanzen, nicht die Klassen).

    Bricht ab, wenn ein erwarteter Admin oder das Inline fehlt, damit der Schutz nach einem juntagrico-Upgrade nicht
    unbemerkt verloren geht.
    """
    try:
        assignment_admin = site.get_model_admin(Assignment)
    except admin.sites.NotRegistered as e:
        raise ImproperlyConfigured('juntagrico-Admin für Assignment nicht registriert') from e
    assignment_admin.form = AssignmentAmountForm

    for model in (RecuringJob, OneTimeJob):
        try:
            model_admin = site.get_model_admin(model)
        except admin.sites.NotRegistered as e:
            raise ImproperlyConfigured(f'juntagrico-Admin für {model.__name__} nicht registriert') from e
        inlines = list(model_admin.inlines)
        found = False
        for index, inline in enumerate(inlines):
            if issubclass(inline, AssignmentInline):
                found = True
                if not issubclass(inline.form, AssignmentAmountForm):
                    inlines[index] = _with_amount_form(inline)
        if not found:
            raise ImproperlyConfigured(f'AssignmentInline im Admin von {model.__name__} nicht gefunden')
        model_admin.inlines = inlines
