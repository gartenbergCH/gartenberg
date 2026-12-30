"""Registrierung der wiederkehrenden Aufgaben, geladen von `GartenbergConfig.ready()` (siehe gartenberg/jobs)."""
from gartenberg import tellidepot
from gartenberg.jobs.registry import daily_job

daily_job('tellidepot-chat', 'Tellidepot-Chat', hour=6)(tellidepot.report_open_changes)
