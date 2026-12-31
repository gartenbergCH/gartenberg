from playwright.sync_api import Page, expect

from pages.navigation import goto


class AdminPgPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/jpg/home")

    def execute_sql(self, sql: str) -> str:
        self.page.locator("input#sql").fill(sql)
        self.page.locator("input#execute").click()
        # Die Seite trägt zuerst das Ergebnis ein und leert danach das Eingabefeld
        expect(self.page.locator("input#sql")).to_have_value("")
        return self.page.locator("textarea#textarea_id").input_value()
