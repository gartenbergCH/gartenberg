from playwright.sync_api import Page

from pages.navigation import goto


class DepotPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/my/depot/")

    def is_on_depot_page(self) -> bool:
        return "/my/depot/" in self.page.url

    def heading(self) -> str:
        return self.page.locator("h3").first.inner_text()

    def content(self) -> str:
        return self.page.content()
