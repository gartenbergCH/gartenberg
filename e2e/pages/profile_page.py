from playwright.sync_api import Page

from pages.navigation import goto


class ProfilePage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/my/profile")

    def change_phone(self, new_phone: str):
        self.page.get_by_label("Telefonnummer").fill(new_phone)

    def save(self):
        self.page.get_by_role("button", name="Speichern").click()

    def assert_success(self):
        self.page.get_by_text("Personalien erfolgreich geändert").wait_for()

    def get_phone_value(self) -> str:
        return self.page.get_by_label("Telefonnummer").input_value()

    def content(self) -> str:
        return self.page.content()
