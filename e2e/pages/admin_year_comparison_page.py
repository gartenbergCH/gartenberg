from playwright.sync_api import Page


class AdminYearComparisonPage:
    """«Arbeitseinsätze im Jahresvergleich» (/manage/assignments/year-comparison)."""

    PATH = "/manage/assignments/year-comparison"

    def __init__(self, page: Page):
        self.page = page

    def open_via_menu(self):
        """Über «Arbeitseinsätze» > «Jahresvergleich»; das Menü ist doppelt vorhanden, nur eines ist sichtbar."""
        self.page.goto("/manage/assignments")
        with self.page.expect_navigation(url=f"**{self.PATH}"):
            self.page.locator(".menu-year-comparison:visible").first.click()
        self.page.wait_for_load_state("networkidle")

    def menu_is_open(self) -> bool:
        return self.page.locator("#assman.show .menu-year-comparison:visible").count() == 1

    def title(self) -> str:
        return self.page.locator("h3").first.inner_text().strip()

    def choices(self, number: int) -> list[str]:
        return self.page.locator(f"#year{number} option").all_inner_texts()

    def selected_years(self) -> tuple[str, str]:
        return self.page.locator("#year1").input_value(), self.page.locator("#year2").input_value()

    def compare(self, year1: int, year2: int):
        self.page.locator("#year1").select_option(str(year1))
        self.page.locator("#year2").select_option(str(year2))
        with self.page.expect_navigation(url=f"**{self.PATH}?year1={year1}&year2={year2}"):
            self.page.locator("#year-comparison-form button[type=submit]").click()
        self.page.wait_for_load_state("networkidle")

    def compared_years(self) -> list[str]:
        return self.page.locator("#year-comparison-table thead tr:first-child th[colspan]").all_inner_texts()

    def months(self) -> dict[str, list[str]]:
        """Texte der vier Wertespalten je Monatsname."""
        return self._rows("tbody")

    def totals(self) -> list[str]:
        return self._rows("tfoot")["Gesamttotal"]

    def _rows(self, section: str) -> dict[str, list[str]]:
        rows = self.page.locator(f"#year-comparison-table {section}").evaluate(
            "body => [...body.rows].map(row => [...row.cells].map(c => c.textContent.trim().replace(/\\s+/g, ' ')))")
        return {row[0]: row[1:] for row in rows}
