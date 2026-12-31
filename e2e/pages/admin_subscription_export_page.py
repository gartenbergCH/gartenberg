from playwright.sync_api import Page

from pages.navigation import goto


class AdminSubscriptionExportPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/manage/subscription")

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
