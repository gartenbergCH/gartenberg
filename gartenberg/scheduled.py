"""Registrierung der wiederkehrenden Aufgaben, geladen von `GartenbergConfig.ready()` (siehe gartenberg/jobs).

Fällige Aufgaben laufen in dieser Reihenfolge.
"""
from gartenberg import early_assignments, tellidepot
from gartenberg.brevo import blocked, sync
from gartenberg.jobs.registry import daily_job, hourly_job, monthly_job, weekly_job
from gartenberg.processes import automation
from gartenberg.reports import assignments, bills, business_year, shares, subscriptions

daily_job('tellidepot-chat', 'Tellidepot-Chat', hour=6)(tellidepot.report_open_changes)
daily_job('brevo-sync', 'Brevo: Synchronisation', hour=6, preview=sync.preview_contacts)(sync.sync_contacts)
# Nach dem Abgleich, damit die Meldung den abgeglichenen Stand zeigt
daily_job('brevo-blocked', 'Brevo: Blockierte Kontakte melden', hour=6)(blocked.report_blocked_contacts)
daily_job('early-assignments', 'Verfrühte Arbeitseinsätze melden', hour=6)(early_assignments.report_early_assignments)

daily_job('first-signups', 'Ersteinschreibungen melden', hour=6)(assignments.report_first_signups)
daily_job('unpinned-jobs', 'Nicht gepinnte Einsätze melden', hour=6)(assignments.report_unpinned_jobs)
daily_job('inconsistent-subscriptions', 'Inkonsistente Abos melden', hour=6)(
    subscriptions.report_inconsistent_subscriptions)
weekly_job('unpaid-shares', 'Unbezahlte Anteilscheine melden', hour=6)(shares.report_unpaid_shares)
# Meldet inzwischen mehr als unbezahlte Rechnungen. Der Name bleibt: An ihm hängen das bisherige Protokoll und die
# Wochensperre, umbenannt liefe die Aufgabe in der Woche des Deployments ein zweites Mal.
weekly_job('unpaid-bills', 'Offene Punkte bei Rechnungen melden', hour=6)(bills.report_bills)
weekly_job('missing-business-year', 'Fehlendes Geschäftsjahr melden', hour=6)(
    business_year.report_missing_business_year)
monthly_job('distribution-staffing', 'Besetzung der Ernteverteilung melden', hour=6)(
    assignments.report_distribution_staffing)

hourly_job('processes-update', 'Prozesse abgleichen und starten', preview=automation.preview_update)(
    automation.update_processes)
# Danach, damit die Meldung den abgeglichenen Stand zeigt
daily_job('processes-report', 'Prozesse melden und aufräumen', hour=6, preview=automation.preview_report)(
    automation.report_processes)
