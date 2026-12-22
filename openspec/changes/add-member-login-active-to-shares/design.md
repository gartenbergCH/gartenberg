# Design

## Context

`ShareOut.member` nutzt das Schema `MemberBankOut`, das nur an Anteilscheinen vorkommt. `_shares()` lädt das Mitglied per `select_related('member')`, das Benutzerkonto nicht.

juntagrico 2.1.3 kennt zwei unabhängige Sperren (`.reference-src/juntagrico/juntagrico/util/auth.py`):

| Sperre | Gesetzt über | Wirkung |
|---|---|---|
| `User.is_active = False` | Benutzer im Django-Admin | Login abgelehnt |
| `Member.deactivation_date <= heute` (`Member.inactive`) | Mitgliederverwaltung oder Mitglied im Admin | Login abgelehnt (`user_can_authenticate`, `confirm_login_allowed`) |

Keine setzt die andere. Beide kommen in der Praxis infrage: `Member.deactivate()` tut ohne Kündigungsdatum oder bei aktiven Anteilscheinen stillschweigend nichts, und `check_member_consistency` lehnt das Deaktivierungsdatum ab, solange das Mitglied Hauptbezüger irgendeines Abos ist, auch eines beendeten. Dann bleibt nur die Sperre am Benutzerkonto.

## Goals / Non-Goals

**Goals:** `login_active` entspricht der Sperre, die juntagrico beim Login anwendet, ohne Abfrage pro Anteilschein.

**Non-Goals:** Vorhersage, ob ein Login gelingt. Unbestätigte E-Mail, fehlendes Passwort und die temporäre Sperre durch django-axes sind keine Deaktivierung und zählen nicht.

## Decisions

- **`member.user.is_active and not member.inactive`** als Resolver am Schema. `Member.inactive` wird wiederverwendet statt der Datumsvergleich kopiert, damit die Regel bei einem juntagrico-Update mitzieht. Alternative: nur `user.is_active` (Anforderung). Verworfen, weil ein in der Mitgliederverwaltung deaktiviertes Mitglied weiterhin `true` ergäbe. Alternative: zwei getrennte Felder. Verworfen, weil das Dashboard nur eine Antwort braucht und die Regel sonst dort nachgebaut würde.
- **Keine Prüfung auf `member.user is None`:** `Member.user` ist ein Pflichtfeld (`OneToOneField` ohne `null`). Der Zweig wäre toter, nicht testbarer Code.
- **Feld an `MemberBankOut`, nicht an `MemberOut`:** `MemberOut` steckt auch in Rechnungen und wird vom Hauptbezüger der Abos geerbt. Dort käme das Feld ungewollt mit und bräuchte in deren Abfragen ebenfalls das Benutzerkonto. Der Schemaname bleibt, weil er in der öffentlichen Spezifikation steht.
- **`select_related('member__user')`** in `_shares()`: ein zusätzlicher Join statt einer Abfrage pro Mitglied; schliesst `member` ein.

## Risks / Trade-offs

- [Dashboard erwartet reines `user.is_active`] → Die Bedeutung steht in der OpenAPI-Beschreibung, und der Abnehmer wird informiert. Für den Zweck «Login gesperrt» ist die erweiterte Regel die richtige.
- [Mitglied behält weitere Anteilscheine oder ein Abo] → `login_active` bleibt zu Recht `true`; das Dashboard hat dafür «Login bleibt aktiv».
- [`false` schon vor der Auszahlung] → Das Feld beschreibt nur das Login. Die Reihenfolge der Schritte prüft das Dashboard.
