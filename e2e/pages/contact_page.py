from playwright.sync_api import Page

from pages.navigation import goto, navigation


class ContactPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/my/contact")

    def send_message(self, subject: str, message: str):
        self.page.locator("input[name='subject']").fill(subject)
        self.page.locator("textarea[name='message']").fill(message)
        with navigation(self.page):
            self.page.get_by_role("button", name="Nachricht verschicken").click()

    def is_sent(self) -> bool:
        return self.page.locator(".alert-success").count() > 0

    def content(self) -> str:
        return self.page.content()
