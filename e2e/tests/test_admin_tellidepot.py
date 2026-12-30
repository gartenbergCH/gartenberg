"""
Abgleich des WhatsApp-Chats mit dem Depot «Aarau Telli» (gartenberg/fixtures/tellidepot_testdata.json).

Deepak Olvirsson hat in den Testdaten ein aktives Abo im Depot «Siemens». Am Ende sind Depot und Mobilnummer wieder wie
vorher, damit der Test wiederholbar ist und andere Tests nicht berührt.
"""
from conftest import shot
from playwright.sync_api import expect
from pages.admin_subscription_page import AdminSubscriptionChangePage
from pages.admin_tellidepot_page import AdminMemberChangePage, AdminTellidepotPage

LAST_NAME, EMAIL = "Olvirsson", "deepak.olvirsson@juntagico.juntagrico"
PHONE, MOBILE = "079 123 45 99", "078 765 43 21"
HOME_DEPOT, TELLIDEPOT = "Siemens", "Aarau Telli"


def _move_to(admin_page, depot: str):
    subscription = AdminSubscriptionChangePage(admin_page)
    subscription.open_for_member(LAST_NAME)
    subscription.set_depot(depot)
    assert subscription.was_saved(), f"Depot nicht gespeichert: {subscription.errors()}"


def test_chat_eintragen_nummer_aendern_und_austragen(admin_page):
    page = AdminTellidepotPage(admin_page)
    member = AdminMemberChangePage(admin_page)
    try:
        _move_to(admin_page, TELLIDEPOT)
        page.open_via_menu()
        page.expect_status(EMAIL, "to-add")
        shot(admin_page, "admin_tellidepot_01_to_add")
        page.confirm(page.member_row(EMAIL), "Im Chat eingetragen")
        page.expect_status(EMAIL, "added")
        shot(admin_page, "admin_tellidepot_02_added")

        member.set_mobile_phone(EMAIL, MOBILE)
        page.navigate()
        page.expect_status(EMAIL, "number-changed")
        expect(page.member_row(EMAIL)).to_contain_text(f"bisher {PHONE}, neu {MOBILE}")
        shot(admin_page, "admin_tellidepot_03_number_changed")
        page.confirm(page.member_row(EMAIL), "Nummer im Chat geändert")
        page.expect_status(EMAIL, "added")

        _move_to(admin_page, HOME_DEPOT)
        page.navigate()
        expect(page.member_row(EMAIL)).to_have_count(0)
        expect(page.leaving_row(EMAIL)).to_contain_text(MOBILE)
        shot(admin_page, "admin_tellidepot_04_to_remove")
        page.confirm(page.leaving_row(EMAIL), "Aus Chat ausgetragen")
        expect(page.leaving_row(EMAIL)).to_have_count(0)
        shot(admin_page, "admin_tellidepot_05_removed")
    finally:
        _move_to(admin_page, HOME_DEPOT)
        member.set_mobile_phone(EMAIL, "")
