from conftest import shot
from pages.admin_assignment_amount_page import AMOUNT_ERROR, AdminJobAssignmentsPage

_JOB_DATE = "2027-07-01"


def test_negativer_wert_wird_im_job_inline_abgelehnt(admin_page):
    page = AdminJobAssignmentsPage(admin_page)
    member_id = page.first_member_id()

    # Eigener künftiger Job, damit das Inline freie Zeilen hat
    page.navigate_add_recurring_job()
    page.fill_job_form(slots=3, date=_JOB_DATE, time="07:15:00")
    page.save_and_continue()
    assert page.has_success_message(), "Der Job sollte angelegt sein"

    # Tippfehler wie bei #5503: -2 statt 2
    page.fill_assignment(0, member_id, "-2")
    page.save_and_continue()
    shot(admin_page, "admin_assignment_amount_01_error")

    assert page.has_error_note(), "Das Speichern sollte abgelehnt werden"
    assert page.amount_errors() == [AMOUNT_ERROR]

    # Korrektur auf 2 wird gespeichert
    page.set_amount(0, "2")
    page.save_and_continue()
    shot(admin_page, "admin_assignment_amount_02_saved")

    assert page.has_success_message(), "Der korrigierte Wert sollte gespeichert werden"
    assert not page.amount_errors()
    assert float(page.amount(0)) == 2
