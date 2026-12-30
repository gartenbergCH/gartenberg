"""
Kontaktsync mit Brevo gegen einen Stub (e2e/brevo_stub.py).

Das Konto wird am Ende wieder entfernt und nie aktiviert, damit der Test wiederholbar ist und nichts abgeglichen wird.
"""
from conftest import shot
from playwright.sync_api import expect
from pages.admin_contact_sync_page import AdminBrevoAccountPage, AdminContactSyncPage, AdminJobRunPage

ACCOUNT = "GartenBerg"


def test_konto_erfassen_blockierte_ansehen_und_vorschau(admin_page):
    page, account, runs = AdminContactSyncPage(admin_page), AdminBrevoAccountPage(admin_page), AdminJobRunPage(admin_page)
    account.remove(ACCOUNT)  # Rest eines abgebrochenen Laufs
    page.open_via_menu()
    expect(page.not_set_up_hint).to_be_visible()
    shot(admin_page, "admin_contact_sync_01_not_set_up")
    try:
        account.add(ACCOUNT, main_list=11, co_list=12, no_subscription_list=13, interested_list=14)
        shot(admin_page, "admin_contact_sync_02_account")

        page.open_via_menu()
        expect(page.count).to_contain_text("1 Kontakt ist bei Brevo blockiert")
        expect(page.rows).to_have_count(1)
        expect(page.rows).to_contain_text("berta@brevo-e2e.local")
        expect(page.rows).to_contain_text("Hauptbezüger E2E, Newsletter E2E")
        expect(page.rows.get_by_role("link", name="Kontakt bei Brevo")).to_have_attribute(
            "href", "https://app.brevo.com/contact/index/501")
        shot(admin_page, "admin_contact_sync_03_blocked")

        runs.navigate()
        shot(admin_page, "admin_contact_sync_04_buttons")
        runs.start("brevo-sync", "Vorschau")
        runs.wait_until_finished()
        shot(admin_page, "admin_contact_sync_05_preview")
        expect(runs.field("status")).to_have_text("erfolgreich")
        expect(runs.field("day")).to_have_text("Vorschau")
        expect(runs.field("result")).to_contain_text("GartenBerg:")
        log = runs.field("log")
        expect(log).to_contain_text("Gestartet von Mitglied")
        # Berta steht auch auf einer fremden Liste, Fritz nur auf einer abgeglichenen
        expect(log).to_contain_text("GartenBerg: Brevo 501: aus Hauptbezüger entfernt")
        expect(log).to_contain_text("GartenBerg: Brevo 502: gelöscht, bisher in Nebenbezüger")
        expect(log).to_contain_text("neu angelegt in Hauptbezüger")
        expect(log).not_to_contain_text("@")
    finally:
        account.remove(ACCOUNT)
