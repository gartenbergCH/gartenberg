# Design

## Context

`list_shares` in `gartenberg/api.py` verknüpft Filter über `_filtered` (UND, Filterpflicht über die Zählung gesetzter Filter). `list_bills` zeigt das Muster: `member_id` wird direkt als Feld-Filter (`member_id=member_id`) übergeben. `Share.member` ist ein Fremdschlüssel; die Liste lädt das Mitglied bereits per `select_related('member')`.

## Goals / Non-Goals

**Goals:**
- Anteilscheine eines Mitglieds in einem Aufruf abrufen.

**Non-Goals:**
- Keine Änderung der Antwortfelder; keine Datumsfilterung durch `member_id`.

## Decisions

- **Direkter Feld-Filter** `member_id=member_id` in `_filtered`, wie bei `list_bills`. Kein `Q`/Unterabfrage nötig, da ein Anteilschein genau ein Mitglied hat. Typ `int`: ungültige Werte ergeben automatisch `422` (wie bei Abos).
- **Beschreibung** des Parameters: «Nur Anteilscheine dieses Mitglieds (auch gekündigte und zurückbezahlte)».

## Risks / Trade-offs

- [Unbekannte Mitglieds-Id] → leere Liste statt `404`, wie bei den übrigen Listenfiltern; kein Risiko.
