"""Meldung, solange das laufende Geschäftsjahr für die Rechnungen nicht angelegt ist."""
from django.utils import timezone
from juntagrico.util.temporal import get_business_date_range, get_business_year
from juntagrico_billing.models.bill import BusinessYear

from gartenberg.jobs.recipients import mail_to_permission


def current_business_year_exists():
    """Ob ein Geschäftsjahr heute abdeckt. Der Name zählt nicht: Er ist freier Text und darf fehlen."""
    today = timezone.localdate()
    return BusinessYear.objects.filter(start_date__lte=today, end_date__gte=today).exists()


def report_missing_business_year(log):
    """Mailt, dass das laufende Geschäftsjahr fehlt, wöchentlich, bis es angelegt ist."""
    if current_business_year_exists():
        return 'Keine Meldung nötig, das laufende Geschäftsjahr ist angelegt.'
    start, end = get_business_date_range(get_business_year(timezone.localdate()))
    log(f'Geschäftsjahr ab {start:%d.%m.%Y} fehlt')
    mailed = mail_to_permission(
        'receive_missing_business_year', 'Geschäftsjahr nicht angelegt', 'gartenberg/mails/missing_business_year.txt',
        {'start': start, 'end': end}, log)
    return f'Das Geschäftsjahr ab {start:%d.%m.%Y} fehlt. {mailed.text}'
