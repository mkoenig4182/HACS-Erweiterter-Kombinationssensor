# Changelog

Versionsschema: `YYYY.MM.NNN`. Die Zaehler `NNN` beginnt mit jedem Monatswechsel neu bei `001` (z. B. `2026.12.001`, `2026.12.002`, `2027.01.001`).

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
