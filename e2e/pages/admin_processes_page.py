from playwright.sync_api import Page, expect

from pages.navigation import goto, navigation


class AdminProcessesPage:
    """Übersicht «Prozesse» (/manage/processes) und die Seite «Abläufe»."""

    PATH = "/manage/processes"

    def __init__(self, page: Page):
        self.page = page

    def open_via_menu(self):
        """Das Menü ist doppelt vorhanden, nur eines ist sichtbar."""
        goto(self.page, "/")
        with navigation(self.page, url=f"**{self.PATH}"):
            self.page.locator(".menu-processes:visible").click()

    def filter(self, person: str):
        self.page.locator("#id_person").fill(person)
        with navigation(self.page):
            self.page.get_by_role("button", name="Filtern", exact=True).click()

    def running(self, person: str):
        return self.page.locator("#running-processes tbody tr").filter(has_text=person)

    def ended(self, person: str):
        return self.page.locator("#ended-processes tbody tr").filter(has_text=person)

    def open_process(self, row) -> "ProcessPage":
        with navigation(self.page):
            row.get_by_role("link").first.click()
        return ProcessPage(self.page)

    def open_flows(self):
        with navigation(self.page, url=f"**{self.PATH}/flows"):
            self.page.locator("#process-flows-link").click()

    def diagram(self, process_type: str):
        return self.page.locator(f".process-diagram[data-process-type='{process_type}']")


class ProcessPage:
    """Ansicht eines einzelnen Prozesses."""

    def __init__(self, page: Page):
        self.page = page

    def step(self, key: str):
        return self.page.locator(f"#step-{key}")

    def expect_step(self, key: str, status: str):
        """Stand in der Liste und im Diagramm."""
        expect(self.step(key)).to_have_attribute("data-status", status)
        expect(self.page.locator(f".process-diagram g[data-step='{key}'].{status}")).to_have_count(1)

    def expect_status(self, status: str):
        expect(self.page.locator("#process-status")).to_have_attribute("data-status", status)

    def expect_message(self, text: str):
        expect(self.page.locator(".messages .alert")).to_contain_text(text)

    def assign(self, name: str):
        form = self.page.locator("#assign-form")
        form.locator("select").select_option(label=name)
        with navigation(self.page):
            form.get_by_role("button", name="Zuweisen").click()

    def assignee(self) -> str:
        return self.page.locator("#assign-form select option:checked").inner_text()

    def field(self, key: str, name: str):
        """Eingabefeld zum Schritt; das Formular für die Frist daneben hat eigene."""
        return self.step(key).locator(f".step-input [name='{name}']")

    def fill(self, key: str, **fields: str):
        for name, value in fields.items():
            self.field(key, name).fill(value)

    def choose(self, key: str, outcome: str):
        """Die Auswahl ist ein Bootstrap-Element, dessen Eingabefeld unter der Beschriftung liegt."""
        self.step(key).get_by_text(outcome, exact=True).click()

    def complete(self, key: str):
        self._submit(key, "Erledigen")

    def save(self, key: str):
        self._submit(key, "Nur speichern")

    def _submit(self, key: str, button: str):
        with navigation(self.page):
            self.step(key).get_by_role("button", name=button, exact=True).click()

    def delete(self):
        """Löscht den beendeten Prozess und bestätigt die Rückfrage."""
        self.page.get_by_role("button", name="Prozess löschen").click()
        dialog = self.page.locator("#delete-dialog")
        expect(dialog).to_contain_text("Besteht sein Anlass weiterhin")
        # Bootstrap blendet den Dialog ein; vorher geht der Klick ins Leere
        expect(dialog).to_have_css("opacity", "1")
        with navigation(self.page, url=f"**{AdminProcessesPage.PATH}"):
            dialog.get_by_role("button", name="Endgültig löschen").click()

    def mail_form(self, key: str):
        return self.step(key).locator(".process-mail")

    def mail_editor(self, key: str) -> "MailEditor":
        return MailEditor(self.page, f"mail-{key}-body")

    def send_mail(self, key: str):
        with navigation(self.page):
            self.mail_form(key).get_by_role("button", name="Mail versenden").click()


class MailEditor:
    """Grafischer Editor (TinyMCE) für den Text einer Mail; `field_id` ist die Id des Eingabefelds dahinter."""

    def __init__(self, page: Page, field_id: str):
        # Vorher Geschriebenes ginge beim Einrichten des Editors verloren
        page.wait_for_function("id => window.tinymce?.get(id)?.initialized", arg=field_id)
        self.page = page
        self.content = page.frame_locator(f"#{field_id}_ifr").locator("body")

    def clear(self):
        self.content.click()
        self.page.keyboard.press("Control+a")
        self.page.keyboard.press("Delete")

    def write(self, text: str, bold: bool = False):
        """Schreibt an der Stelle des Cursors weiter, `\n` beginnt einen Absatz."""
        if bold:
            self.page.keyboard.press("Control+b")
        self.page.keyboard.type(text)
        if bold:
            self.page.keyboard.press("Control+b")

    def append(self, text: str):
        self.content.click()
        self.page.keyboard.press("Control+End")
        self.write(text)


class AdminMailTemplatePage:
    """Mailvorlagen der Prozesse in der Datenverwaltung."""

    PATH = "/admin/gartenberg/processmailtemplate/"

    def __init__(self, page: Page):
        self.page = page

    def open(self, label: str):
        goto(self.page, self.PATH)
        with navigation(self.page):
            self.page.get_by_role("link", name=label).click()

    def editor(self) -> MailEditor:
        return MailEditor(self.page, "id_body")

    def replace_attachments(self, name: str, content: bytes):
        """Entfernt die bisherigen Beilagen und lädt eine neue hoch."""
        for checkbox in self.page.locator("#attachments-group input[type='checkbox'][name$='-DELETE']").all():
            checkbox.check()
        self.page.locator("#attachments-group input[type='file']:visible").set_input_files(
            {"name": name, "mimeType": "application/pdf", "buffer": content})

    def save(self):
        """Speichert und bleibt auf der Vorlage."""
        with navigation(self.page):
            self.page.locator("input[name='_continue']").click()
        expect(self.page.locator(".messagelist .success")).to_be_visible()
