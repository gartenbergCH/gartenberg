"""Registrierung der wiederkehrenden Aufgaben, geladen von `GartenbergConfig.ready()` (siehe gartenberg/jobs).

Fällige Aufgaben laufen in dieser Reihenfolge.
"""
from gartenberg import early_assignments, tellidepot
from gartenberg.brevo import blocked, sync
from gartenberg.jobs.registry import daily_job

daily_job('tellidepot-chat', 'Tellidepot-Chat', hour=6)(tellidepot.report_open_changes)
daily_job('brevo-sync', 'Brevo: Synchronisation', hour=6, preview=sync.preview_contacts)(sync.sync_contacts)
# Nach dem Abgleich, damit die Meldung den abgeglichenen Stand zeigt
daily_job('brevo-blocked', 'Brevo: Blockierte Kontakte melden', hour=6)(blocked.report_blocked_contacts)
daily_job('early-assignments', 'Verfrühte Arbeitseinsätze melden', hour=6)(early_assignments.report_early_assignments)
