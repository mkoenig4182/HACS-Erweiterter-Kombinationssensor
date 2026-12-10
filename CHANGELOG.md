# Changelog

## 1.2.4

* Referenzsensor: Der erste gewählte Sensor bestimmt Einheit und Sensorklasse; alle weiteren Selektoren werden danach gefiltert (kein Einheitenmix mehr).
* `min_value`/`max_value` gelten nur noch als Plausibilitätsgrenzen für Eingangswerte, das Ergebnis wird nicht mehr gekappt.
* Werte außerhalb der Grenzen, `NaN` und `inf` werden nicht aufgezeichnet und als `excluded_entities` ausgewiesen.
* `state_class` (Standard `total`) übernommen -> Energie-Dashboard und Langzeitstatistiken.
* Name, Referenzsensor, Sensoren, Grenzen und Statistik-Klasse nachträglich über den Options-Flow änderbar.
* `available` korrekt: keine falsche 0, wenn alle Quellen fehlen.
* Selbstreferenz, doppelte Sensoren in Plus/Minus und `min >= max` werden abgefangen.
* `should_poll` deaktiviert, `update_before_add` entfernt, Logging auf lazy Debug umgestellt.
* HACS-Manifest korrigiert (`type` entfernt, `homeassistant`-Mindestversion), `iot_class` auf `local_push`.
* `strings.json`, englische Übersetzung, LICENSE, CI-Validierung (hassfest/HACS/ruff).
* Migration v1 -> v2: Referenzsensor wird aus dem ersten Plus-Sensor gesetzt.

## 1.2.3

* Ausgangsstand (GitHub).
