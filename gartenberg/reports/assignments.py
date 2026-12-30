"""Meldungen zu Arbeitseinsätzen: Ersteinschreibungen, nicht gepinnte Einsätze, Besetzung der Ernteverteilung."""
import datetime

from django.conf import settings
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, OuterRef, Subquery
from django.utils import timezone
from django.utils.formats import date_format
from juntagrico.entity.jobs import Assignment, Job, JobType, OneTimeJob, RecuringJob
from juntagrico.entity.member import Member

from gartenberg.job_title import job_title
from gartenberg.jobs.recipients import mail_to_permission
from gartenberg.models import FirstSignupNotice


class JobTypeMissing(Exception):
    """Eine Jobart aus `DISTRIBUTION_JOB_TYPES` gibt es in der Datenverwaltung nicht."""


# --- Ersteinschreibungen -----------------------------------------------

def first_signups():
    """Noch nicht gemeldete Mitglieder, deren erster Einsatz in der Zukunft liegt, mit `job_id`, `job_time`, `job_title`."""
    first = (Assignment.objects.filter(member=OuterRef('pk'), job__canceled=False)
             .annotate(title=job_title('job__')).order_by('job__time', 'pk'))
    return (
        Member.objects.filter(first_signup_notice__isnull=True)
        .annotate(job_id=Subquery(first.values('job_id')[:1]), job_time=Subquery(first.values('job__time')[:1]),
                  job_title=Subquery(first.values('title')[:1]))
        .filter(job_time__gt=timezone.now())
        .order_by('job_time', 'pk')
    )


def report_first_signups(log):
    """Mailt die neuen Ersteinschreibungen, jedes Mitglied nur einmal."""
    members = list(first_signups())
    if not members:
        return 'Keine neuen Ersteinschreibungen.'
    for member in members:
        log(f'Ersteinschreibung: Mitglied {member.pk}, Einsatz {member.job_id}')
    mailed = mail_to_permission(
        'receive_first_signups', f'Neue Ersteinschreibungen ({len(members)})', 'gartenberg/mails/first_signups.txt',
        {'members': members}, log)
    if mailed.recipients:
        # Erst nach dem Versand: Lieber meldet ein Abbruch dazwischen jemanden doppelt als nie
        now = timezone.now()
        FirstSignupNotice.objects.bulk_create(FirstSignupNotice(member=member, notified_at=now) for member in members)
    return f'Ersteinschreibungen: {len(members)}. {mailed.text}'


# --- Nicht gepinnte Einsätze -------------------------------------------

def unpinned_jobs():
    """Künftige Einsätze, die auf der Startseite fehlen, obwohl sie freie Plätze haben, mit `title` und `assignments`."""
    return (
        Job.objects.non_polymorphic().filter(pinned=False, canceled=False, time__gt=timezone.now())
        # Selbständige Einsätze legt juntagrico-assignment-request mit einer unsichtbaren Jobart an
        .exclude(recuringjob__type__visible=False)
        .with_free_slots()  # wie die Startseite von juntagrico
        .annotate(title=job_title())
        .select_related('recuringjob', 'onetimejob')
        .order_by('time', 'pk')
    )


def creation_entries(jobs):
    """Protokolleintrag der Datenverwaltung über das Anlegen, je Id des Einsatzes; er kann fehlen, etwa nach dem Kopieren."""
    entries = LogEntry.objects.filter(
        action_flag=ADDITION, object_id__in=[str(job.pk) for job in jobs],
        content_type__in=ContentType.objects.get_for_models(RecuringJob, OneTimeJob).values(),
    ).select_related('user__member').order_by('-action_time', '-pk')
    return {int(entry.object_id): entry for entry in entries}  # der älteste überschreibt die neueren


def report_unpinned_jobs(log):
    """Mailt die nicht gepinnten Einsätze, täglich, bis sie gepinnt sind."""
    jobs = list(unpinned_jobs())
    if not jobs:
        return 'Keine nicht gepinnten Einsätze.'
    created = creation_entries(jobs)
    rows = []
    for job in jobs:
        log(f'Nicht gepinnt: Einsatz {job.pk}')
        entry = created.get(job.pk)
        rows.append({
            'job': job,
            'free': None if job.infinite_slots else job.slots - job.assignments,
            'url_name': f'admin:juntagrico_{"recuringjob" if hasattr(job, "recuringjob") else "onetimejob"}_change',
            'created_at': entry and entry.action_time,
            'created_by': entry and _person(entry.user),
        })
    mailed = mail_to_permission(
        'receive_unpinned_jobs', f'Nicht gepinnte Einsätze ({len(jobs)})', 'gartenberg/mails/unpinned_jobs.txt',
        {'rows': rows}, log)
    return f'Nicht gepinnte Einsätze: {len(jobs)}. {mailed.text}'


def _person(user):
    member = getattr(user, 'member', None)
    return member.get_name() if member else user.get_username()


# --- Besetzung der Ernteverteilung -------------------------------------

def distribution_job_types():
    """Jobarten aus `DISTRIBUTION_JOB_TYPES`, erkannt am Namen, der auch in der Mail steht."""
    expected = settings.DISTRIBUTION_JOB_TYPES
    types = [job_type for job_type in JobType.objects.all() if job_type.get_name in expected]
    found = {job_type.get_name for job_type in types}
    if missing := [name for name in expected if name not in found]:
        names = ', '.join(f'«{name}»' for name in missing)
        raise JobTypeMissing(f'Jobart der Ernteverteilung nicht gefunden: {names}. '
                             'Name in der Datenverwaltung oder DISTRIBUTION_JOB_TYPES in den Einstellungen anpassen.')
    return types


def next_month(day):
    """Erster Tag des Folgemonats."""
    return (day.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)


def distribution_jobs(month):
    """Nicht abgesagte Einsätze der Ernteverteilung im Monat, der am Tag `month` beginnt, mit `occupied`."""
    start, end = (timezone.make_aware(datetime.datetime.combine(day, datetime.time())) for day in (month, next_month(month)))
    return (
        RecuringJob.objects.filter(type__in=distribution_job_types(), canceled=False, time__gte=start, time__lt=end)
        .select_related('type').annotate(occupied=Count('assignment')).order_by('time', 'pk')
    )


def report_distribution_staffing(log):
    """Mailt die Besetzung der Ernteverteilung im Folgemonat."""
    month = next_month(timezone.localdate())
    label = date_format(month, 'F Y')
    rows = [{'job': job, 'free': 0 if job.infinite_slots else max(0, job.slots - job.occupied)}
            for job in distribution_jobs(month)]
    if not rows:
        return f'Keine Einsätze der Ernteverteilung im {label}.'
    for row in rows:
        log(f'Einsatz {row["job"].pk}: ' + (f'unterbesetzt, {row["free"]} frei' if row['free'] else 'besetzt'))
    understaffed = sum(1 for row in rows if row['free'])
    mailed = mail_to_permission(
        'receive_distribution_staffing', f'Besetzung der Ernteverteilung {label}',
        'gartenberg/mails/distribution_staffing.txt', {'rows': rows, 'month': month, 'understaffed': understaffed}, log)
    return f'Einsätze der Ernteverteilung im {label}: {len(rows)}, davon unterbesetzt: {understaffed}. {mailed.text}'
