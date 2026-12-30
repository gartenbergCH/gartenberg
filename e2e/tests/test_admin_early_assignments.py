import re

from conftest import shot
from pages.admin_assignment_amount_page import AdminJobAssignmentsPage
from pages.admin_early_assignments_page import AdminEarlyAssignmentsPage
from playwright.sync_api import expect

# Gehört in den Testdaten zu einem aktiven Abo; der Beitritt liegt nach DATE
EMAIL = "deepak.olvirsson@juntagico.juntagrico"
DATE = "2016-03-10"
SHOWN_DATE = "10.03.2016"


def test_verfruehten_einsatz_nachtragen(admin_page):
    """Einsatz vor Abobeginn erfassen, über das Menü wiederfinden und den Nachtrag bestätigen."""
    job = AdminJobAssignmentsPage(admin_page)
    member_id = job.member_id(EMAIL)
    job.navigate_add_recurring_job()
    job.fill_job_form(slots=1, date=DATE, time="09:00:00")
    job.save_and_continue()
    job.fill_assignment(0, member_id, "1")
    job.save_and_continue()
    assert job.has_success_message() and not job.has_error_note(), "Der Einsatz sollte gespeichert sein"

    page = AdminEarlyAssignmentsPage(admin_page)
    page.open_via_menu()
    # Einsätze früherer Läufe sind bestätigt, offen ist nur der neue
    opened = page.open_rows(EMAIL, SHOWN_DATE)
    expect(opened).to_have_count(1)
    assignment_id = opened.get_attribute("data-assignment-id")
    row = page.row(assignment_id)
    expect(row.locator(f"a[href*='/admin/juntagrico/assignment/{assignment_id}/change/']")).to_be_visible()
    shot(admin_page, "admin_early_assignments_01_open")

    page.confirm(row)
    expect(admin_page.locator(".messages .alert")).to_contain_text("Der Nachtrag ist vermerkt.")
    expect(row.locator("td[data-status='entered']")).to_contain_text(
        re.compile(r"Nachgetragen\s+\d\d\.\d\d\.\d{4} \d\d:\d\d durch \S+"))
    expect(row.get_by_role("button")).to_have_count(0)
    shot(admin_page, "admin_early_assignments_02_entered")
