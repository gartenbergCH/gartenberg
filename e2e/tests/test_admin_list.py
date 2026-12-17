from conftest import shot
from pages.admin_list_page import AdminListPage


def test_admin_can_generate_depot_list(admin_page):
    page = AdminListPage(admin_page)
    page.navigate()
    shot(admin_page, "admin_list_01_form")

    page.generate("2027-01-01")
    shot(admin_page, "admin_list_02_result")

    assert page.was_successful(), \
        "Nach der Listenerzeugung sollte die Erfolgsmeldung 'Listen erstellt' erscheinen"

    # EX-AL01: Erste generierte Liste ist abrufbar (kein 404/500)
    page.open_first_generated_link()
    shot(admin_page, "admin_list_03_generated_file")
    assert page.is_accessible(), \
        "Generierte Depotliste sollte abrufbar sein (kein 404)"


def test_hofprodukte_mengen_uebersicht_wird_erzeugt(admin_page):
    page = AdminListPage(admin_page)
    page.navigate()
    page.generate("2027-01-01")
    assert page.was_successful(), "Depotlisten wurden nicht erzeugt"

    link = admin_page.get_by_role("link", name="Hofprodukte Mengen Übersicht", exact=True)
    link.scroll_into_view_if_needed()
    shot(admin_page, "admin_list_hofprodukte_01_link")
    assert link.is_visible(), "Link 'Hofprodukte Mengen Übersicht' fehlt in der Listenübersicht"

    text = page.list_text("amount_overview_hofprodukte")
    assert "Hofprodukte Mengen Übersicht" in text
    assert "Stichtag 01.01.2027" in text
    for spalte in ("Produkt", "Produktgrösse", "Anzahl"):
        assert spalte in text, f"Spalte '{spalte}' fehlt im PDF"
    assert "Gemüse" not in text, "Die Hofprodukte Mengen Übersicht darf kein Gemüse enthalten"
