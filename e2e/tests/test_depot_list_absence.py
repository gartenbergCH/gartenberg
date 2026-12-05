"""
UC-004 GR-006: Ein Abo mit einer Absenz (Abo-Unterbruch, z.B. Ferienstopp) am Stichtag erscheint
auf keiner Depotliste. Die Absenz wird wie im Betrieb im Django-Admin beim Abo erfasst.

Testdaten aus generate_testdata: Boro Sadler und Deepak Olvirsson haben je ein aktives Gemüse-Abo.
Der Stichtag liegt weit in der Zukunft, damit die Absenz keine anderen Tests berührt; am Ende
wird sie wieder entfernt.
"""
from conftest import shot
from pages.admin_list_page import AdminListPage
from pages.admin_subscription_page import AdminSubscriptionChangePage

STICHTAG = "2030-06-12"
ABSENZ_VON, ABSENZ_BIS = "05.06.2030", "19.06.2030"
ABWESEND = "Boro Sadler"
ANWESEND = "Deepak Olvirsson"


def _abo_zeilen(text: str, name: str) -> list:
    """Zeilen der Liste mit diesem Namen, ohne die Depot-Köpfe ("Kontakt: ..."): Boro Sadler ist in
    den Testdaten zugleich Kontaktperson eines Depots."""
    return [line for line in text.splitlines() if name in line and "Kontakt:" not in line]


def _depotlist_text(admin_page) -> str:
    lists = AdminListPage(admin_page)
    lists.navigate()
    lists.generate(STICHTAG)
    assert lists.was_successful(), "Depotlisten wurden nicht erzeugt"
    return lists.list_text("depotlist")


def test_abo_mit_absenz_fehlt_auf_der_depotliste(admin_page):
    vorher = _depotlist_text(admin_page)
    shot(admin_page, "depot_absence_01_lists_before")
    assert _abo_zeilen(vorher, ABWESEND), f"'{ABWESEND}' sollte ohne Absenz auf der Depotliste stehen"
    assert _abo_zeilen(vorher, ANWESEND)

    abo = AdminSubscriptionChangePage(admin_page)
    abo.open_for_member("Sadler")
    abo.add_absence(ABSENZ_VON, ABSENZ_BIS)
    shot(admin_page, "depot_absence_02_absence_saved")
    try:
        assert abo.was_saved(), f"Absenz nicht gespeichert: {abo.errors()}"

        nachher = _depotlist_text(admin_page)
        shot(admin_page, "depot_absence_03_lists_after")
        assert not _abo_zeilen(nachher, ABWESEND), \
            f"'{ABWESEND}' hat am Stichtag eine Absenz und darf nicht erscheinen: {_abo_zeilen(nachher, ABWESEND)}"
        assert _abo_zeilen(nachher, ANWESEND), f"'{ANWESEND}' ohne Absenz muss weiterhin erscheinen"
    finally:
        abo.open_for_member("Sadler")
        abo.remove_absences()
        shot(admin_page, "depot_absence_04_absence_removed")
