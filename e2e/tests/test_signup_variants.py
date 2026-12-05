"""
Anmeldevarianten von UC-001 (Mitgliedschaft beantragen), die das member_context-Fixture nicht abdeckt:

- Probeabo: Die Beitrittserklärung wird nicht angeboten (UC-001 A6, GR-007), es braucht keine
  Anteilscheine (GR-002, GR-004) und die Person ist nach der Anmeldung nicht Mitglied.
- Mitbezüger/in (UC-001 Schritt 9) zusammen mit einem Probeabo: Der Anteilschein-Schritt wird
  übersprungen; genau dieser Weg liess die Zusammenfassung in juntagrico 2.1.1 mit
  KeyError 'shares' abstürzen (Backport in gartenberg.views.SummaryView).

Jeder Test meldet sich in einem frischen anonymen Browser an (siehe e2e-reference.md:
"SignupView loggt authentifizierte User aus") und mit einer eigenen E-Mail-Adresse.
"""
import uuid
from contextlib import contextmanager

from playwright.sync_api import Page, Playwright

from conftest import (
    BASE_URL, _COOKIE_CONSENT_COOKIE, extract_confirm_path, extract_password, shot, wait_for_email,
)
from pages.wizard_page import SignupWizardPage


@contextmanager
def _anon_page(playwright: Playwright) -> Page:
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(base_url=BASE_URL)
    context.add_cookies([_COOKIE_CONSENT_COOKIE])
    page = context.new_page()
    try:
        yield page
    finally:
        page.close()
        context.close()
        browser.close()


def _unique_email(prefix: str) -> str:
    return f"e2e.{prefix}.{uuid.uuid4().hex[:8]}@gartenberg-e2e.local"


def _signup_trial_until_co_members(page: Page, email: str, last_name: str) -> SignupWizardPage:
    wizard = SignupWizardPage(page)
    wizard.fill_personal_data(email, last_name=last_name)
    wizard.select_trial_subscription_type()
    wizard.select_first_depot()
    wizard.fill_start_date()
    return wizard


def _confirm_and_login(page: Page, email: str) -> None:
    body = wait_for_email(email)
    password = extract_password(body)
    page.goto(extract_confirm_path(body))
    page.wait_for_url("**/")
    page.goto("/accounts/login/")
    page.locator("#username").fill(email)
    page.locator("#password").fill(password)
    page.get_by_role("button", name="Anmelden").click()
    page.wait_for_url("**/")


def test_signup_probeabo_ohne_beitrittserklaerung(playwright: Playwright):
    email = _unique_email("probe")
    with _anon_page(playwright) as page:
        wizard = _signup_trial_until_co_members(page, email, last_name="Probeabo")
        shot(page, "signup_probe_01_co_members")

        wizard.finish_co_members()
        # UC-001 A6: kein Schritt "Mitglied werden", GR-002: kein Anteilschein-Schritt
        wizard.wait_for_summary()
        shot(page, "signup_probe_02_summary")
        assert "/subscription/create/membership/" not in page.url

        wizard.place_order()
        shot(page, "signup_probe_03_welcome")

        _confirm_and_login(page, email)
        page.goto("/my/profile")
        page.wait_for_load_state("networkidle")
        shot(page, "signup_probe_04_profile")

        # GR-007: Wer nur Probe-Varianten bestellt, wird bei der Anmeldung nicht Mitglied
        status = page.locator(".membership-status")
        status_text = status.inner_text()
        assert "beantragt" not in status_text.lower(), \
            f"Probeabo darf keine beantragte Mitgliedschaft erzeugen, Status war: '{status_text}'"
        assert status.locator(".alert-warning").count() == 1, \
            f"Profil sollte 'kein Mitglied' anzeigen, Status war: '{status_text}'"


def test_signup_mit_mitbezueger(playwright: Playwright):
    email = _unique_email("haupt")
    co_member_email = _unique_email("mitbezueger")
    with _anon_page(playwright) as page:
        wizard = _signup_trial_until_co_members(page, email, last_name="Mitbezug")

        # UC-001 Schritt 9: Mitbezüger/in erfassen
        wizard.add_co_member("Mia", "Mitbezügerin", co_member_email)
        shot(page, "signup_comember_01_added")
        assert "Mia Mitbezügerin" in page.content(), "Erfasste Mitbezügerin fehlt in der Liste"

        wizard.finish_co_members()
        wizard.wait_for_summary()
        shot(page, "signup_comember_02_summary")
        assert co_member_email in page.content(), "Mitbezügerin fehlt in der Zusammenfassung"

        wizard.place_order()
        shot(page, "signup_comember_03_welcome")

    # Begrüssung an die Hauptperson und Einladung an die Mitbezügerin
    assert wait_for_email(email)
    assert wait_for_email(co_member_email)
