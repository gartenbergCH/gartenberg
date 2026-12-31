from playwright.sync_api import Page

from pages.navigation import goto


class ConfigPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate_contact(self):
        goto(self.page, "/my/contact")

    def navigate_unpaid_shares(self):
        goto(self.page, "/my/info/unpaidshares")

    def navigate_signup(self):
        goto(self.page, "/my/signup/")

    def content(self) -> str:
        return self.page.content()
