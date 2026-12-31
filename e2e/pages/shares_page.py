from playwright.sync_api import Page

from pages.navigation import goto, navigation


class SharesPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/my/share/manage/")

    def order_shares(self, count: int):
        # bootstrap-input-spinner wraps the input; use the + button to increment
        for _ in range(count):
            self.page.locator(".btn-increment").first.click()
        # Auf die Form-Submit-Navigation (POST → 302 → GET) warten, bevor der
        # Test weiter navigiert: ein sofortiges goto() kollidiert sonst mit der
        # noch laufenden Navigation und das "load"-Event bleibt aus (Timeout).
        with navigation(self.page):
            self.page.get_by_role("button", name="Bestellen").click()

    def shares_count(self) -> int:
        return self.page.locator("#filter-table tbody tr").count()

    def last_row_status(self) -> str:
        """Return the status-column text of the last share row."""
        rows = self.page.locator("#filter-table tbody tr")
        return rows.last.locator("td:nth-child(2)").inner_text().strip()

    def content(self) -> str:
        return self.page.content()
