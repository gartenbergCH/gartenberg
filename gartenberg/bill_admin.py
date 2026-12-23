"""Rechnungsbetrag im Admin nur anzeigen, nicht bearbeiten.

``Bill.amount`` ist die Summe der Rechnungspositionen; juntagrico-billing führt den Betrag beim Speichern und Löschen
einer Position nach (``lifecycle/billitem.py``). Im Admin-Formular ist er trotzdem ein Eingabefeld: Wer nur ihn ändert,
erzeugt eine Rechnung, deren Total nicht zu den Positionen passt. Hier wird das Feld durch die schreibgeschützte
Anzeige ersetzt. Eingehängt in ``GartenbergConfig.ready()`` (apps.py).

Upstream vorgeschlagen in https://github.com/juntagrico/juntagrico-billing/pull/106. Sobald ein Release mit dieser
Änderung im Einsatz ist, kann dieses Modul entfernt werden.
"""
from django import forms
from django.contrib import admin
from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext_lazy as _

from juntagrico_billing.models.bill import Bill

# Von BillAdmin für die Liste definierte Anzeige des Betrags mit zwei Nachkommastellen
AMOUNT_DISPLAY = 'amount_f'


class BillForm(forms.ModelForm):
    """Ergänzt nur den Hilfetext; Modell und Felder gibt der Admin vor (``ModelAdmin.get_form``)."""
    class Meta:
        help_texts = {
            AMOUNT_DISPLAY: _('Summe der Rechnungspositionen, wird beim Speichern berechnet. '
                              'Zum Ändern die Beträge der Positionen anpassen oder eine Position hinzufügen.'),
        }


def install(site=admin.site):
    """Passt den registrierten Admin von juntagrico-billing an (Instanz, nicht die Klasse)."""
    try:
        bill_admin = site.get_model_admin(Bill)
    except admin.sites.NotRegistered as e:
        raise ImproperlyConfigured('juntagrico-billing-Admin für Bill nicht registriert') from e
    bill_admin.form = BillForm
    bill_admin.exclude = [*(bill_admin.exclude or ()), 'amount']
    bill_admin.readonly_fields = [AMOUNT_DISPLAY, *bill_admin.readonly_fields]
