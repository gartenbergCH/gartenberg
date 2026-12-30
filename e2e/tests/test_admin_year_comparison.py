import re
from datetime import datetime
from zoneinfo import ZoneInfo

from conftest import shot
from pages.admin_assignment_amount_page import AdminJobAssignmentsPage
from pages.admin_year_comparison_page import AdminYearComparisonPage

MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
          "Dezember"]


def _numbers(text: str) -> tuple[int, int]:
    """«8 (18)» als Monatswert und laufendes Total; ein Strich zählt als 0."""
    value, running = re.fullmatch(r"(\d+|–) \((\d+)\)", text).groups()
    return 0 if value == "–" else int(value), int(running)


def test_jahresvergleich(admin_page):
    """Über das Menü öffnen, einen neuen Einsatz im laufenden Jahr wiederfinden und andere Jahre vergleichen."""
    today = datetime.now(ZoneInfo("Europe/Zurich")).date()
    year, month = today.year, MONTHS[today.month - 1]

    page = AdminYearComparisonPage(admin_page)
    page.open_via_menu()
    assert page.title() == "Arbeitseinsätze im Jahresvergleich" and page.menu_is_open()
    assert page.choices(1) == page.choices(2) == [str(y) for y in range(year - 5, year + 1)]
    assert page.selected_years() == (str(year - 1), str(year))
    assert page.compared_years() == [str(year - 1), str(year)]
    assert list(page.months()) == MONTHS
    slots, running = _numbers(page.months()[month][2])
    total = int(page.totals()[2])
    shot(admin_page, "admin_year_comparison_01_default")

    # Spät am Tag, damit der Job noch bearbeitbar ist
    job = AdminJobAssignmentsPage(admin_page)
    job.navigate_add_recurring_job()
    job.fill_job_form(slots=7, date=today.isoformat(), time="23:59:00")
    job.save_and_continue()
    assert job.has_success_message() and not job.has_error_note(), "Der Einsatz sollte gespeichert sein"

    page.open_via_menu()
    assert _numbers(page.months()[month][2]) == (slots + 7, running + 7)
    assert int(page.totals()[2]) == total + 7
    shot(admin_page, "admin_year_comparison_02_new_job")

    page.compare(year, year - 3)
    assert page.selected_years() == (str(year), str(year - 3))
    assert page.compared_years() == [str(year), str(year - 3)]
    assert int(page.totals()[0]) == total + 7
    shot(admin_page, "admin_year_comparison_03_other_years")
