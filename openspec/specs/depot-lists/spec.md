# depot-lists Specification

## Purpose

Depotlisten-PDFs von GartenBerg, die über die juntagrico-Standardlisten hinausgehen und das Bereitstellen der
Produkte für die Depots unterstützen.

## Requirements

### Requirement: Hofprodukte Mengen Übersicht wird mit den Depotlisten erzeugt
Das System SHALL beim Erzeugen der Depotlisten zusätzlich eine Liste "Hofprodukte Mengen Übersicht" als PDF
erzeugen und sie zusammen mit den übrigen Depotlisten zum Abruf anbieten.

#### Scenario: Erzeugen der Depotlisten
- **WHEN** die Depotlisten erzeugt werden (manuell oder geplant)
- **THEN** liegt neben den bestehenden Listen ein PDF "Hofprodukte Mengen Übersicht" vor
- **AND** die bestehenden Listen, einschliesslich der "Mengen Übersicht" für Gemüse, bleiben unverändert

### Requirement: Eine Zeile je Produktgrösse der Hofprodukte
Die Hofprodukte Mengen Übersicht SHALL eine Tabelle mit den Spalten Produkt, Produktgrösse und Anzahl enthalten,
mit genau einer Zeile je Produktgrösse, die auf der Depotliste sichtbar ist und zu einem Hofprodukt gehört.
Hofprodukte sind alle auf den Depotlisten geführten Produkte ausser Gemüse.

#### Scenario: Zeilen für Mehl
- **GIVEN** das Produkt "Mehl" hat die auf der Depotliste sichtbaren Grössen "Weizen HW 1kg" und "Weizen HW 3kg"
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** enthält die Tabelle je eine Zeile "Mehl" / "Weizen HW 1kg" und "Mehl" / "Weizen HW 3kg"

#### Scenario: Gemüse erscheint nicht
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** enthält die Tabelle keine Zeile für Grössen des Produkts "Gemüse"

#### Scenario: Grösse nicht auf Depotliste
- **GIVEN** eine Grösse eines Hofprodukts ist nicht als "Sichtbar auf Depotliste" markiert
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** erscheint diese Grösse nicht in der Tabelle

#### Scenario: Grösse ohne Bezug
- **GIVEN** am Stichtag bezieht niemand die Grösse "Dinkel Ruch 3kg"
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** erscheint die Zeile "Mehl" / "Dinkel Ruch 3kg" mit der Anzahl 0

### Requirement: Anzahl wie auf den Hofprodukte-Listen
Die Anzahl einer Zeile MUST der Summe aller Depots auf der Liste des Produkts am Stichtag entsprechen: gezählt
werden die am Stichtag aktiven Bestandteile der Grösse, ohne Abos mit Absenz am Stichtag, und Abo-Typen nur in
der ihnen zugeordneten Produktgrösse.

#### Scenario: Summe über Depots
- **GIVEN** am Stichtag beziehen in Depot A zwei und in Depot B ein Abo je einen Bestandteil "Weizen HW 1kg"
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** zeigt die Zeile "Mehl" / "Weizen HW 1kg" die Anzahl 3

#### Scenario: Mehrere Bestandteile eines Abos
- **GIVEN** ein Abo hat am Stichtag zwei aktive Bestandteile "Weizen HW 1kg"
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** zählen beide Bestandteile zur Anzahl der Zeile "Mehl" / "Weizen HW 1kg"

#### Scenario: Nicht aktive Bestandteile und Absenzen
- **GIVEN** ein Bestandteil ist am Stichtag erst bestellt oder bereits deaktiviert, oder sein Abo hat am Stichtag eine Absenz
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** zählt dieser Bestandteil nicht zur Anzahl

#### Scenario: Gleiche Zahl wie die Produktliste
- **WHEN** die Hofprodukte Mengen Übersicht und die Mehl-Liste für denselben Stichtag erzeugt werden
- **THEN** stimmt die Anzahl jeder Mehl-Zeile mit dem Total derselben Grösse auf der Mehl-Liste überein

### Requirement: Sortierung nach Produkt und Produktgrösse
Die Zeilen der Hofprodukte Mengen Übersicht SHALL alphabetisch aufsteigend nach Produkt sortiert sein, bei
gleichem Produkt alphabetisch aufsteigend nach Produktgrösse, ohne Unterscheidung von Gross- und Kleinschreibung.

#### Scenario: Reihenfolge
- **GIVEN** die Hofprodukte "Mehl", "Kartoffeln" und "Glarner Alpkäse" mit mehreren Grössen
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** erscheinen zuerst alle Zeilen "Glarner Alpkäse", dann "Kartoffeln", dann "Mehl"
- **AND** innerhalb von "Mehl" steht "Dinkel HW 1kg" vor "Weizen HW 1kg" und "Weizen HW 1kg" vor "Weizen HW 3kg"

### Requirement: Kopfzeile und Hinweise
Die Hofprodukte Mengen Übersicht SHALL wie die übrigen Depotlisten Erstellungszeitpunkt und Stichtag ausweisen
sowie die aktiven Listenhinweise und die Hinweise zu Abo-Typen anzeigen, die mangels Zuordnung zu einer
Produktgrösse nicht gezählt werden.

#### Scenario: Stichtag
- **WHEN** die Hofprodukte Mengen Übersicht für den Stichtag 18.12.2026 erzeugt wird
- **THEN** zeigt sie den Stichtag 18.12.2026 und den Erstellungszeitpunkt

#### Scenario: Nicht zugeordneter Abo-Typ
- **GIVEN** ein Abo-Typ ohne Zuordnung, dessen Paket mehrere Mehl-Grössen enthält, hat am Stichtag einen aktiven Bestandteil
- **WHEN** die Hofprodukte Mengen Übersicht erzeugt wird
- **THEN** wird der Bestandteil nicht gezählt
- **AND** die Liste zeigt den Hinweis, dass dieser Abo-Typ keine Produktgrösse zugeordnet hat
