"""Formulare der Prozesse."""
from django import forms


class StepForm(forms.Form):
    """Basis für die eigenen Angaben eines Schritts (`Step.form`); `self.context` ist der Stand des Prozesses.

    Gespeichert werden die geprüften Werte als JSON. Ein Datum kommt in `Context.data()` deshalb als Text «2026-05-03»
    zurück, Felder mit Datenbankobjekten sind nicht möglich.
    """
    def __init__(self, *args, context, **kwargs):
        self.context = context
        super().__init__(*args, **kwargs)
