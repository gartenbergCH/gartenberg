"""
Anmeldevarianten bei der Mitgliedschaftsbeantragung, die das member_context-Fixture nicht abdeckt:

- Probeabo: Die Beitrittserklärung wird nicht angeboten, es braucht keine
  Anteilscheine und die Person ist nach der Anmeldung nicht Mitglied.
- Mitbezüger/in zusammen mit einem Probeabo: Der Anteilschein-Schritt wird
  übersprungen; genau dieser Weg liess die Zusammenfassung in juntagrico 2.1.1 mit
  KeyError 'shares' abstürzen.

Jeder Test meldet sich in einem frischen anonymen Browser an (siehe SignupWizardPage)
und mit einer eigenen E-Mail-Adresse.
"""
import uuid
from contextlib import contextmanager

from playwright.sync_api import Page, Playwright

from conftest import (
    extract_confirm_path, extract_password, new_context, replace_generated_password, shot, wait_for_email,
)
from pages.wizard_page import SignupWizardPage
from pages.navigation import arrived, goto, navigation


@contextmanager
def _anon_page(playwright: Playwright) -> Page:
    browser = playwright.chromium.launch(headless=True)
    context = new_context(browser)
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
    goto(page, extract_confirm_path(body))
    arrived(page, "**/")
    goto(page, "/accounts/login/")
    page.locator("#username").fill(email)
    page.locator("#password").fill(password)
    with navigation(page, lambda url: "/accounts/login/" not in url):  # "**/" träfe auch die Login-Seite
        page.get_by_role("button", name="Anmelden").click()
    replace_generated_password(page, password)


def test_signup_probeabo_ohne_beitrittserklaerung(playwright: Playwright):
    email = _unique_email("probe")
    with _anon_page(playwright) as page:
        wizard = _signup_trial_until_co_members(page, email, last_name="Probeabo")
        shot(page, "signup_probe_01_co_members")

        wizard.finish_co_members()
        # Kein Schritt "Mitglied werden", kein Anteilschein-Schritt
        wizard.wait_for_summary()
        shot(page, "signup_probe_02_summary")
        assert "/subscription/create/membership/" not in page.url

        wizard.place_order()
        shot(page, "signup_probe_03_welcome")

        _confirm_and_login(page, email)
        goto(page, "/my/profile")
        shot(page, "signup_probe_04_profile")

        # Wer nur Probe-Varianten bestellt, wird bei der Anmeldung nicht Mitglied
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

        # Mitbezüger/in erfassen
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
