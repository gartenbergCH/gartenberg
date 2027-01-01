"""
Ein Beispielprozess (gartenberg/processes/types/example.py) vom Start bis zum Abschluss.

Den Anlass liefert Rolf Beispiel aus tooling/demo-start.sh. Der abgeschlossene Prozess wird am Schluss gelöscht: Mit dem
nächsten Lauf der Aufgabe startet er neu, der Test ist dadurch wiederholbar.
"""
import datetime

from conftest import shot
from playwright.sync_api import expect
from pages.admin_contact_sync_page import AdminJobRunPage
from pages.admin_processes_page import AdminProcessesPage

PERSON = "Rolf Beispiel"  # «Unterlagen verschickt» steht schon in den Notizen
JOB = "processes-update"


def test_prozess_vom_start_bis_zum_abschluss(admin_page):
    runs = AdminJobRunPage(admin_page)
    runs.navigate()
    runs.start(JOB, "Jetzt ausführen")
    runs.wait_until_finished()
    expect(runs.field("status")).to_have_text("erfolgreich")

    overview = AdminProcessesPage(admin_page)
    overview.open_via_menu()
    overview.filter("beispiel")
    expect(overview.running(PERSON)).to_contain_text("Termin vereinbaren")
    expect(overview.running(PERSON)).to_contain_text("nicht zugewiesen")
    shot(admin_page, "admin_processes_01_overview")

    process = overview.open_process(overview.running(PERSON))
    process.expect_step("unterlagen", "done")
    process.expect_step("termin", "open")
    process.expect_step("zusage", "waiting")
    shot(admin_page, "admin_processes_02_started")

    admin = admin_page.locator("#assign-form select option").nth(1).inner_text()
    process.assign(admin)
    process.expect_message("Zuweisung ist gespeichert")
    assert process.assignee() == admin

    date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
    process.fill("termin", date=date, children="-1")
    process.complete("termin")
    expect(process.step("termin").locator(".invalid-feedback")).to_be_visible()
    expect(process.field("termin", "date")).to_have_value(date)
    shot(admin_page, "admin_processes_03_invalid")
    process.fill("termin", children="0")
    process.save("termin")
    process.expect_step("termin", "open")
    process.complete("termin")
    process.expect_step("termin", "done")

    process.complete("zusage")
    expect(process.step("zusage")).to_contain_text("Bitte einen Ausgang wählen.")
    process.choose("zusage", "Nimmt nicht teil (mit Begründung)")
    process.fill("zusage", note="Keine Zeit")
    process.complete("zusage")
    process.expect_step("fuehrung", "not_applicable")
    process.expect_step("warteliste", "open")
    shot(admin_page, "admin_processes_04_decided")

    process.complete("warteliste")
    process.complete("ablegen")
    process.expect_status("completed")
    shot(admin_page, "admin_processes_05_completed")

    overview.open_via_menu()
    expect(overview.running(PERSON)).to_have_count(0)
    expect(overview.ended(PERSON)).to_contain_text("abgeschlossen")
    shot(admin_page, "admin_processes_06_ended")
    overview.open_process(overview.ended(PERSON)).delete()
    expect(overview.ended(PERSON)).to_have_count(0)


def test_ablaeufe(admin_page):
    overview = AdminProcessesPage(admin_page)
    overview.open_via_menu()
    overview.open_flows()
    diagram = overview.diagram("example")
    expect(diagram.locator("g[data-step]")).to_have_count(7)
    expect(diagram).to_contain_text("nur falls: Nimmt teil")
    shot(admin_page, "admin_processes_07_flows")
