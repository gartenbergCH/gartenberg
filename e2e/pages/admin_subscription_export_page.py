from playwright.sync_api import Page


class AdminSubscriptionExportPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto("/manage/subscription")
        self.page.wait_for_load_state("networkidle")

    @property
    def button(self):
        return self.page.locator("#subscription-export")

    def download(self):
        """Klickt auf den Button und liefert (Dateiname, Inhalt) des Downloads."""
        with self.page.expect_download() as info:
            self.button.click()
        download = info.value
        with open(download.path(), "rb") as f:
            return download.suggested_filename, f.read().decode("utf-8")
