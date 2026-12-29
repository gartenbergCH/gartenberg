import re

from playwright.sync_api import Page

BORROWED = "Ausgeliehen"
MEMBERSHIP_YEARS = "Mitgliedschaftsjahre"


class AdminShareListPage:
    """Listen «Aktive» (/manage/share) und «Gekündigte Anteilscheine» (/manage/share/canceled)."""

    def __init__(self, page: Page, path: str, column: str):
        """`column`: Titel der Spalte, die gelesen, sortiert und gefiltert wird."""
        self.page = page
        self.path = path
        self.column = column

    def navigate(self):
        self.page.goto(self.path)
        # Filterfeld und Zeilen stehen erst, wenn DataTables initialisiert ist
        self._header().locator("input").wait_for(state="visible")
        self.page.locator("#filter-table tbody tr").first.wait_for(state="visible")

    def _header(self):
        return self.page.locator("#filter-table thead th").filter(has_text=self.column)

    def values_by_id(self) -> dict:
        """Sichtbare Zeilen in Tabellenreihenfolge: Id des Anteilscheins -> Wert der Spalte."""
        index = self._header().evaluate("th => th.cellIndex")
        result = {}
        for row in self.page.locator("#filter-table tbody tr").all():
            href = row.locator("a[href*='/admin/juntagrico/share/']").get_attribute("href")
            result[re.search(r"/share/(\d+)/", href)[1]] = row.locator("td").nth(index).inner_text().strip()
        return result

    def sort(self, direction: str):
        """Klickt auf den Spaltentitel und wartet auf die Sortierung ('ascending' oder 'descending')."""
        self._header().click(position={"x": 5, "y": 5})
        self.page.locator(f"#filter-table thead th[aria-sort='{direction}']").filter(has_text=self.column).wait_for()

    def filter(self, text: str):
        self._header().locator("input").press_sequentially(text)


class AdminShareChangePage:
    """Anteilschein im Django-Admin bearbeiten (/admin/juntagrico/share/<id>/change/)."""

    def __init__(self, page: Page):
        self.page = page

    def open(self, share_id: str):
        self.page.goto(f"/admin/juntagrico/share/{share_id}/change/")
        self.page.wait_for_load_state("networkidle")

    def borrowed_checkbox(self):
        # nach Rolle: ignoriert die versteckte Vorlagenzeile (__prefix__) des Inlines
        return self.page.get_by_role("checkbox", name=BORROWED, exact=True)

    def set_cancelled(self, cancelled: str, termination: str):
        """Kündigungsdaten im Format TT.MM.JJJJ."""
        self.page.locator("#id_cancelled_date").fill(cancelled)
        self.page.locator("#id_termination_date").fill(termination)

    def save(self):
        with self.page.expect_navigation():
            self.page.locator("input[name='_continue']").click()
        self.page.wait_for_load_state("networkidle")
        errors = self.page.locator(".errornote, .errorlist").all_text_contents()
        assert not errors, f"Anteilschein nicht gespeichert: {errors}"


class AdminMembershipPage:
    """Mitgliedschaft im Django-Admin bearbeiten (/admin/juntagrico/membership/)."""

    def __init__(self, page: Page):
        self.page = page

    def set_activation(self, member: str, date: str):
        """Aktivierungsdatum im Format TT.MM.JJJJ; leer = beantragt."""
        self.page.goto("/admin/juntagrico/membership/")
        row = self.page.locator("#result_list tbody tr").filter(has_text=member)
        self.page.goto(row.locator("th a").get_attribute("href"))
        self.page.locator("#id_activation_date").fill(date)
        with self.page.expect_navigation():
            self.page.locator("input[name='_continue']").click()
        errors = self.page.locator(".errornote, .errorlist").all_text_contents()
        assert not errors, f"Mitgliedschaft nicht gespeichert: {errors}"
