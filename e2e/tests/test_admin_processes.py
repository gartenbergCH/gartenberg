"""
Ein Beispielprozess (gartenberg/processes/types/example.py) vom Start bis zum Abschluss.

Den Anlass liefert Rolf Beispiel aus tooling/demo-start.sh. Der abgeschlossene Prozess wird am Schluss gelöscht: Mit dem
nächsten Lauf der Aufgabe startet er neu, der Test ist dadurch wiederholbar.
"""
import datetime

import requests
from conftest import MAILHOG_URL, shot, wait_for_message
from playwright.sync_api import expect
from pages.admin_contact_sync_page import AdminJobRunPage
from pages.admin_processes_page import AdminMailTemplatePage, AdminProcessesPage

PERSON, ADDRESS = "Rolf Beispiel", "rolf.beispiel@example.com"  # «Unterlagen verschickt» steht schon in den Notizen
JOB = "processes-update"
ATTACHMENT, CONTENT = "Merkblatt für Gäste.pdf", b"%PDF-1.7 E2E"


def write_template(page):
    template = AdminMailTemplatePage(page)
    template.open("Beispiel: Hofführung: Bestätigung des Termins")
    page.locator("#id_subject").fill("Hofführung für {{ Vorname }}")
    editor = template.editor()
    editor.clear()
    editor.write("Hallo {{ Vorname }}\nWir treffen uns am ")
    editor.write("{{ Datum der Führung }}", bold=True)
    editor.write(". Mehr unter {{ Webseite }}.")
    template.replace_attachments(ATTACHMENT, CONTENT)
    template.save()
    expect(template.editor().content.locator("strong")).to_have_text("{{ Datum der Führung }}")
    expect(page.get_by_role("link", name=ATTACHMENT)).to_be_visible()
    shot(page, "admin_processes_00_template")


def test_prozess_vom_start_bis_zum_abschluss(admin_page):
    requests.delete(f"{MAILHOG_URL}/api/v1/messages", timeout=5)
    write_template(admin_page)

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

    form, editor = process.mail_form("bestaetigung"), process.mail_editor("bestaetigung")
    expect(form.locator("[name='subject']")).to_have_value("Hofführung für Rolf")
    expect(editor.content).to_contain_text("Hallo Rolf")
    expect(form.get_by_role("link", name=ATTACHMENT)).to_be_visible()
    editor.append("\nBis bald!")
    shot(admin_page, "admin_processes_08_mail")
    process.send_mail("bestaetigung")
    process.expect_message("Die Mail ist versendet")
    process.expect_step("bestaetigung", "done")
    expect(process.step("bestaetigung")).to_contain_text(f"Beilagen: {ATTACHMENT}")
    shot(admin_page, "admin_processes_09_mail_sent")

    message = wait_for_message(ADDRESS)
    assert message["Subject"] == "Hofführung für Rolf"
    html = message.get_body(("html",)).get_content()
    day = datetime.date.fromisoformat(date)
    assert f"<strong>{day.day}. " in html and "Bis bald!" in html
    assert '<a href="https://www.gartenberg.ch"' in html
    assert "( https://www.gartenberg.ch )" in message.get_body(("plain",)).get_content()
    assert [(part.get_filename(), part.get_content()) for part in message.iter_attachments()] == [(ATTACHMENT, CONTENT)]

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
    expect(diagram.locator("g[data-step]")).to_have_count(8)
    expect(diagram).to_contain_text("nur falls: Nimmt teil")
    shot(admin_page, "admin_processes_07_flows")
