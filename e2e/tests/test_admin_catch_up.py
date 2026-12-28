import re
from datetime import date

from conftest import shot
from pages.admin_assignment_amount_page import AdminJobAssignmentsPage
from pages.admin_assignments_page import AdminAssignmentsPage
from pages.admin_catch_up_page import AdminCatchUpPage


def _members_with_active_subscription(admin_page) -> list[tuple[str, str]]:
    """E-Mail und Id der Hauptbezüger/innen aller aktiven Abos."""
    overview = AdminAssignmentsPage(admin_page)
    overview.navigate()
    rows = admin_page.locator("#filter-table tbody tr").filter(
        has=admin_page.locator(f"td:nth-child({overview.STATUS_COLUMN + 1})", has_text=re.compile(r"^\s*aktiv\s*$"))
    )
    return [
        (row.locator(".email").first.inner_text().strip(),
         row.locator("a[href*='/manage/account/']").first.get_attribute("href").rsplit("/", 1)[1])
        for row in rows.all()
    ]


def _add_done_assignment(admin_page, member_id: str):
    """Einsatz von heute erfassen; er zählt bereits als geleistet. Spät am Tag, damit der Job noch bearbeitbar ist."""
    job = AdminJobAssignmentsPage(admin_page)
    job.navigate_add_recurring_job()
    job.fill_job_form(slots=1, date=date.today().isoformat(), time="23:59:00")
    job.save_and_continue()
    job.fill_assignment(0, member_id, "1")
    job.save_and_continue()
    assert job.has_success_message() and not job.has_error_note(), "Der Einsatz sollte gespeichert sein"


def test_nachholeinsaetze_eintragen_und_uebersicht(admin_page):
    """Zwei Nachholeinsätze eintragen, in der Übersicht wiederfinden und von dort auf die Account-Seite."""
    email = _members_with_active_subscription(admin_page)[0][0]
    year = date.today().year

    page = AdminCatchUpPage(admin_page)
    page.open_via_menu()
    assert page.selected_year() == str(year)
    shot(admin_page, "admin_catch_up_01_overview")

    page.open_form()
    page.choose_member(email)
    shot(admin_page, "admin_catch_up_02_form")
    page.submit(year, 2)
    shot(admin_page, "admin_catch_up_03_added")
    assert f"2 Einsätze zum Nachholen für {year} eingetragen, insgesamt 2." in page.messages()

    assert page.selected_year() == str(year)
    assert page.legend().count() == 3
    row = page.row(email)
    assert row.locator(".catch-up-count").inner_text().strip() == "2"
    assert row.locator("td[data-status]").get_attribute("data-status") in ("done", "caught-up", "open")
    assert row.locator("td[data-status] .bi-circle-fill").is_visible()

    with admin_page.expect_navigation(url=re.compile(r"/manage/account/\d+$")):
        row.locator("a[href*='/manage/account/']").first.click()
    admin_page.wait_for_load_state("networkidle")
    shot(admin_page, "admin_catch_up_04_account")
    assert email in admin_page.content()


def test_uebersicht_nach_status_sortieren(admin_page):
    """Rot (nichts geleistet) und Gelb (nachzuholender Einsatz geleistet) lassen sich nach Status ordnen."""
    (red, _), (yellow, yellow_id) = _members_with_active_subscription(admin_page)[:2]
    _add_done_assignment(admin_page, yellow_id)

    page = AdminCatchUpPage(admin_page)
    page.open_via_menu()
    for email in (red, yellow):
        page.open_form()
        page.choose_member(email)
        page.submit(date.today().year, 1)
    assert page.row(red).locator("td[data-status]").get_attribute("data-status") == "open"
    assert page.row(yellow).locator("td[data-status]").get_attribute("data-status") == "caught-up"

    page.sort_by_status("ascending")
    assert page.statuses() == ["open", "caught-up"]
    shot(admin_page, "admin_catch_up_05_sorted_ascending")
    page.sort_by_status("descending")
    assert page.statuses() == ["caught-up", "open"]
    shot(admin_page, "admin_catch_up_06_sorted_descending")
