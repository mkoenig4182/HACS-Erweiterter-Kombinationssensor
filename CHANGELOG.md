# Changelog

Versionsschema: `YYYY.MM.NNN`. Die Zaehler `NNN` beginnt mit jedem Monatswechsel neu bei `001` (z. B. `2026.12.001`, `2026.12.002`, `2027.01.001`).

## 2026.12.010

* **`hacs.json` wieder gueltig:** Die aktuelle HACS-Action hat die Pruefung verschaerft und verlangt das Feld `country`. Ergaenzt (`["DE"]`), Reihenfolge der Schluessel aufgeraeumt.
* **Integration-Kategorien ergaenzt:** `helpers.calculate_value` und `energy.meters_monitoring` im Manifest - damit entfaellt die HACS-Warnung "manifest has no categories". Hinweis: Hassfest verbietet eine Oberkategorie, wenn eine Unterkategorie angegeben ist, deshalb `helpers.calculate_value` statt `helpers`.
* Beide Pruefungen lokal mit den echten Containern (`ghcr.io/hacs/action:main` und `ghcr.io/home-assistant/hassfest`) verifiziert: Hassfest 0 Fehler, HACS 10/10 Checks.

## 2026.12.009

* **Keine ungueltigen state_class mehr:** Bisher wurde standardmaessig `total` gespeichert - auch bei Leistungssensoren (`device_class: power`), wo Home Assistant nur `measurement` akzeptiert. Das erzeugte Warnungen im Log und machte die Langzeitstatistik ungueltig.
* **Standard richtet sich nach der Sensorklasse:** Zaehler (energy, gas, water, volume, monetary) bekommen `total`, Momentanwerte (power, current, temperature, ...) `measurement`.
* **Formular bietet nur gueltige Optionen:** Die Auswahlliste "Statistik-Klasse" zeigt je Sensorklasse nur die erlaubten Werte.
* **Laufzeit-Korrektur (A):** Passt eine gespeicherte Kombination nicht (z. B. `total` bei `power`), setzt die Entitaet automatisch den gueltigen Wert - ohne Warnungen im Log.
* **Migration (B):** Eintraege werden auf Version 5 angehoben und die gespeicherte `state_class` in Config und Optionen korrigiert - ohne Zutun des Nutzers, ein Log-Eintrag pro Korrektur.
* Neue Tests fuer die Zuordnung Sensorklasse -> state_class, den Formular-Default und die Migration.

## 2026.12.008

* **Fix HTTP 500 beim Bearbeiten:** Das Feld "Erster Sensor" war mit `vol.Any(vol.Equal(""), EntitySelector)` gebaut. Diesen Verbund kann Home Assistant nicht nach JSON serialisieren (`ValueError: unable to serialize schema: Equal('')`), deshalb antwortete `POST /api/config/config_entries/options/flow` mit 500 und der Dialog "Bearbeiten" liess sich nicht oeffnen. Das Feld nutzt jetzt wieder den reinen Entity-Selector.
* **Regressionstests:** Neuer Test serialisiert Formular-Ergebnisse wie die HTTP-Antwort (`tests/test_flow_integration.py`) und ein eigener Test fuer das Schema (`tests/test_schema_serialization.py`, parameterisiert ueber die Sensorklasse).
* `pytest.ini` mit `asyncio_mode = auto` fuer die Integrationstests.

## 2026.12.007

* **Alles in einem Formular:** Der erste Sensor steht jetzt direkt auf der Hauptseite zusammen mit Name, Plus- und Minus-Liste, Grenzen und Statistik-Klasse. Die separaten Schritte "Name + erster Sensor" und "Sensoren" entfallen - beim Anlegen wie beim Bearbeiten.
* **Live-Uebersicht aller Sensoren:** Unter dem Formular steht eine live aktualisierte Markdown-Tabelle mit Plus/Minus-Zeichen, aktuellem Wert, Statusfarbe (gruen ok, orange ausserhalb der Grenzen, rot nicht verfuegbar), Summe und Anzahl nicht aufgezeichneter Werte. Sie aktualisiert sich bei Sensor- und Listen-Aenderungen.
* **Neuer Hinweis:** Fehlt der erste Sensor, meldet das Formular "Bitte den ersten Sensor (Referenz) auswaehlen" statt nur "kein Sensor gewaehlt".
* **Integrationstests:** Neue pytest-Suite mit echter HA-Instanz (`tests/test_flow_integration.py`) fuer Ein-Seiten-Flow, Options-Flow und Websocket-Vorschau.

## 2026.12.006

* **CI-Haertung (Hassfest/HACS):**
  * Brand-Icon zusaetzlich unter `brand/icon.png` im Repo-Root - HACS sucht die Datei relativ zum Integrationsordner (Repo-Root) und findet sie dort jetzt ohne Fallback auf das brands-Repository.
  * HACS-Action bekommt `github_token: ${{ secrets.GITHUB_TOKEN }}` plus `permissions: contents: read`, damit die Repository-Topics beim `push`-Event nicht leer sind.
  * `actions/checkout@v5` und `actions/setup-python@v6` (keine Node-20-Deprecation mehr), Ruff laeuft jetzt auch ueber `tests/`.
* Manifest: leere `dependencies`/`requirements` entfernt, Reihenfolge unveraendert Hassfest-konform.
* Neue Tests: Manifest-Sortierung (domain, name, dann alphabetisch), `VERSION` == `manifest.version`, Brand-Icons vorhanden und identisch, Workflow-Konfiguration, keine Vorschau-Reste in den Uebersetzungen.

## 2026.12.005

* **Live-Summe im Formular:** Schritt 2 nutzt jetzt die echte HA-Flow-Vorschau (`preview=DOMAIN`, Websocket-Kommando `<domain>/start_preview`). Unter dem Formular steht die Summe der aktuellen Auswahl mit Einheit und aktualisiert sich live, sobald sich ein gewaehlter Sensor aendert – wie beim nativen Helfer.
* **Bestätigungsschritt entfernt:** Der separate Schritt "Vorschau" ist weg; "Absenden" speichert die Auswahl direkt. Kein Schema-Wechsel, Version bleibt 4.
* **Alert bei Problemen:** Sensoren mit abweichender Einheit oder ein Minimum >= Maximum werden als Fehlerhinweis direkt in der Vorschau angezeigt.
* **Gemeinsamer Rechenkern:** Vorschau und Entitaet nutzen weiterhin `calculation.py`, damit Einheit, Grenzen und Ausschluesse identisch bewertet werden.

## 2026.12.004

* **Vorschau-Zeile in Schritt 2:** Unter den Feldern steht die Summe der gespeicherten Auswahl inkl. Aufschluesselung pro Sensor und Anzahl ausgeschlossener Werte.
* **Neuer Schritt 3 "Vorschau":** Nach dem Absenden von Schritt 2 zeigt der Flow die Summe der gerade gewaehlten Sensoren und bietet "Speichern" / "Zurueck".
* Rechenkern nach `calculation.py` ausgelagert - Entitaet und Vorschau rechnen identisch (Einheit, min/max, NaN, unavailable).
* Options-Flow zeigt die Vorschau ebenfalls (Bestand und neue Auswahl).

## 2026.12.003

* **Zweistufiger Flow mit echtem Filter:** Schritt 1 waehlt Name + ersten Sensor, Schritt 2 zeigt Plus- und Minus-Liste gefiltert auf dessen Sensorklasse (`device_class`) - ein W-Sensor blendet kWh-Entitaeten aus.
* Der erste Sensor wird in beiden Listen ausgeschlossen (kein Doppel-Eintrag) und bleibt automatisch erster Plus-Sensor.
* Einheitenpruefung beim Speichern bleibt zusaetzlich aktiv (faengt z. B. Wh vs. kWh innerhalb derselben Sensorklasse).
* Options-Flow ebenfalls zweistufig: Wechsel des ersten Sensors filtert die Listen neu, nicht mehr passende Sensoren werden entfernt.
* Schema-Version 4 (Migration ohne Datenverlust).

## 2026.12.002

* **Kein Referenzsensor-Feld mehr:** Der erste Sensor der Plus-Liste bestimmt Einheit und Sensorklasse. Ist die Plus-Liste leer, gilt der erste Minus-Sensor als Referenz.
* Erstellung in einem einzigen Formular (Name, Plus-/Minus-Listen, Grenzwerte, `state_class`).
* Options-Flow zeigt die aktuelle Referenz an; Aenderungen an der Reihenfolge wechseln die Referenz.
* Validierung: alle Sensoren muessen Einheit und `device_class` der Referenz teilen, mindestens ein Sensor, keine Duplikate in Plus/Minus, keine Selbstreferenz.
* Migration v2 -> v3: Referenz wird aus der Listenreihenfolge abgeleitet, bestehende Helfer bleiben erhalten.
* Neue Attribute: `reference_sensor`, `reference_role`.

## 2026.12.001

Ersetzt die kurzzeitig verwendete Nummer `2026.12.124` (gleicher Funktionsstand, neues Zaehlschema).

* Referenzsensor: Der erste gewählte Sensor bestimmt Einheit und Sensorklasse; alle weiteren Selektoren werden danach gefiltert (kein Einheitenmix mehr).
* `min_value`/`max_value` gelten nur noch als Plausibilitätsgrenzen für Eingangswerte, das Ergebnis wird nicht mehr gekappt.
* Werte außerhalb der Grenzen, `NaN` und `inf` werden nicht aufgezeichnet und als `excluded_entities` ausgewiesen.
* `state_class` (Standard `total`) übernommen -> Energie-Dashboard und Langzeitstatistiken.
* Name, Referenzsensor, Sensoren, Grenzen und Statistik-Klasse nachträglich über den Options-Flow änderbar.
* HACS-Manifest korrigiert, `iot_class` auf `local_push`, Brand-Icon und CI-Validierung (hassfest/HACS/ruff).
