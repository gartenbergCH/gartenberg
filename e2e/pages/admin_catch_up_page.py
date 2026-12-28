from playwright.sync_api import Page, expect


class AdminCatchUpPage:
    """Übersicht «Arbeitseinsätze nachholen» (/manage/assignments/catch-up) samt Formular zum Eintragen."""

    PATH = "/manage/assignments/catch-up"

    def __init__(self, page: Page):
        self.page = page

    def open_via_menu(self):
        """Über «Arbeitseinsätze» > «Nachholen»; das Menü ist doppelt vorhanden, nur eines ist sichtbar."""
        self.page.goto("/manage/assignments")
        with self.page.expect_navigation(url=f"**{self.PATH}"):
            self.page.locator(".menu-catch-up:visible").first.click()
        self.page.wait_for_load_state("networkidle")

    def open_form(self):
        self.page.locator("#catch-up-add summary").click()
        self.page.locator("#catch-up-form").wait_for(state="visible")

    def choose_member(self, email: str):
        self.page.locator("#catch-up-form .select2-selection--single").click()
        self.page.locator(".select2-search__field").fill(email)
        # Lade- und Hinweiszeilen sind ebenfalls Optionen
        option = self.page.locator(".select2-results__option:not(.loading-results):not(.select2-results__message)")
        expect(option).to_have_count(1, timeout=10000)
        option.click()

    def submit(self, year: int, amount: int):
        self.page.locator("#id_year").select_option(str(year))
        self.page.locator("#id_amount").fill(str(amount))
        with self.page.expect_response(
            lambda r: f"{self.PATH}?year={year}" in r.url and r.request.method == "GET" and r.status == 200
        ):
            self.page.locator("#submit-id-submit").click()
        self.page.wait_for_load_state("networkidle")

    def messages(self) -> str:
        return " ".join(self.page.locator(".messages .alert").all_inner_texts())

    def selected_year(self) -> str:
        return self.page.locator("#catch-up-year").input_value()

    def legend(self):
        return self.page.locator("#catch-up-legend li")

    def statuses(self) -> list[str]:
        """Status der Zeilen in Tabellenreihenfolge."""
        cells = self.page.locator("#filter-table tbody td[data-status]")
        return [cell.get_attribute("data-status") for cell in cells.all()]

    def sort_by_status(self, direction: str):
        """Klickt auf den Spaltentitel und wartet auf die Sortierung ('ascending' oder 'descending')."""
        self.page.locator("#filter-table thead th").first.click()
        self.page.locator(f"#filter-table thead th:first-child[aria-sort='{direction}']").wait_for()

    def row(self, email: str):
        row = self.page.locator("#filter-table tbody tr[data-subscription-id]").filter(has_text=email)
        row.wait_for(state="visible", timeout=10000)
        return row
