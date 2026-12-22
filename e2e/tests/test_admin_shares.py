from conftest import shot
from pages.admin_shares_page import AdminShareChangePage, AdminShareListPage


def test_borrowed_flag_in_share_lists(admin_page):
    """«Ausgeliehen» im Admin setzen, danach beide Listen nach der Spalte sortieren und filtern."""
    active = AdminShareListPage(admin_page, "/manage/share")
    canceled = AdminShareListPage(admin_page, "/manage/share/canceled")

    active.navigate()
    active_ids = list(active.borrowed_by_id())
    canceled.navigate()
    already_canceled = next(iter(canceled.borrowed_by_id()))
    # Die Testdaten enthalten nur einen gekündigten Anteilschein: für die Filterprüfung einen zweiten kündigen
    borrowed, to_cancel = [i for i in active_ids if i != already_canceled][:2]

    form = AdminShareChangePage(admin_page)
    for share_id in (borrowed, already_canceled):
        form.open(share_id)
        assert not form.borrowed_checkbox().is_checked()
        form.borrowed_checkbox().check()
        shot(admin_page, f"admin_shares_01_borrowed_{share_id}")
        form.save()
        assert form.borrowed_checkbox().is_checked(), "Flag nach dem Speichern nicht gesetzt"
    form.open(to_cancel)
    form.set_cancelled("01.06.2026", "31.12.2026")
    form.save()

    for name, page, expected in (("active", active, {borrowed, already_canceled}),
                                 ("canceled", canceled, {already_canceled})):
        page.navigate()
        values = page.borrowed_by_id()
        assert {i for i, value in values.items() if value == "ja"} == expected
        assert "nein" in values.values(), "ohne nicht ausgeliehene Zeile prüft der Filter nichts"

        page.sort("ascending")
        assert list(page.borrowed_by_id().values()) == sorted(values.values())
        page.sort("descending")
        assert list(page.borrowed_by_id().values()) == sorted(values.values(), reverse=True)
        shot(admin_page, f"admin_shares_02_{name}_sorted")

        page.filter("ja")
        assert set(page.borrowed_by_id()) == expected
        shot(admin_page, f"admin_shares_03_{name}_filtered")
