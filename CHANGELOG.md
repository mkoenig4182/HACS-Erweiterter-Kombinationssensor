# Changelog

Ab Version `2026.12.124` gilt das Format `YYYY.MM.NNN` (Jahr.Monat.laufende Nummer, ohne Punkte aus der alten Version). Die Nummer zählt monatsübergreifend weiter: `124`, `125`, `126` …

## 2026.12.124

Ersetzt `1.2.4` (gleicher Funktionsstand, neue Versionsnummer).

* Referenzsensor: Der erste gewählte Sensor bestimmt Einheit und Sensorklasse; alle weiteren Selektoren werden danach gefiltert (kein Einheitenmix mehr).
* `min_value`/`max_value` gelten nur noch als Plausibilitätsgrenzen für Eingangswerte, das Ergebnis wird nicht mehr gekappt.
* Werte außerhalb der Grenzen, `NaN` und `inf` werden nicht aufgezeichnet und als `excluded_entities` ausgewiesen.
* `state_class` (Standard `total`) übernommen -> Energie-Dashboard und Langzeitstatistiken.
* Name, Referenzsensor, Sensoren, Grenzen und Statistik-Klasse nachträglich über den Options-Flow änderbar.
* HACS-Manifest korrigiert, `iot_class` auf `local_push`, Brand-Icon und CI-Validierung (hassfest/HACS/ruff).

## 1.2.4

* Funktionsstand vor der Umstellung auf `YYYY.MM.NNN` (Referenzsensor, Plausibilitaetsgrenzen, Energie-Dashboard, HACS-Fixes).

## 1.2.3

* Ausgangsstand (GitHub).
