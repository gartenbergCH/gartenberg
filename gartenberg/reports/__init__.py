"""Wiederkehrende Meldungen an Zuständige (openspec: assignment-reports, subscription-consistency-report,
unpaid-items-reports, business-year-report).

Jede besteht aus einer Abfrage und einer Funktion `report_…(log)`, registriert in `gartenberg/scheduled.py`.
"""
import datetime

from django.utils import timezone

UNPAID_DAYS = 30  # ab diesem Alter gelten Anteilscheine und Rechnungen als liegen geblieben


def latest_unpaid_date():
    """Letztes Datum, das mindestens `UNPAID_DAYS` zurückliegt."""
    return timezone.localdate() - datetime.timedelta(days=UNPAID_DAYS)
