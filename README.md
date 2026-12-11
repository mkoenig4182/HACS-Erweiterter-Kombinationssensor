# Erweiterter Kombinationssensor (+-) for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Version](https://img.shields.io/badge/dynamic/json?url=https://raw.githubusercontent.com/mkoenig4182/HACS-Erweiterter-Kombinationssensor/main/custom_components/erweiterter_kombinationssensor/manifest.json&query=$.version&label=version&color=blue)](https://github.com/mkoenig4182/HACS-Erweiterter-Kombinationssensor)
[![Validate](https://github.com/mkoenig4182/HACS-Erweiterter-Kombinationssensor/actions/workflows/validate.yml/badge.svg)](https://github.com/mkoenig4182/HACS-Erweiterter-Kombinationssensor/actions/workflows/validate.yml)

Ein mächtiger, über die Benutzeroberfläche (UI) gesteuerter Helfer für Home Assistant. Er addiert und subtrahiert beliebig viele Sensoren und blendet unplausible Werte automatisch aus.

*A powerful UI-managed helper for Home Assistant that adds and subtracts any number of sensors and filters out implausible values.*

---

## Funktionen (Deutsch)

* **Dynamische Plus/Minus-Listen:** Beliebig viele Sensoren addieren, beliebig viele abziehen.
* **Referenz automatisch:** Der **erste Sensor der Plus-Liste** bestimmt Einheit und Sensorklasse (bei leerer Plus-Liste der erste Minus-Sensor). Alle anderen Sensoren müssen dazu passen, sonst lehnt das Formular das Speichern ab – kein Einheitenmix (Wh + kWh).
* **Plausibilitätsgrenzen:** Globales Minimum und Maximum für **Eingangswerte**. Werte außerhalb werden nicht aufgezeichnet (tragen 0 bei, werden als `excluded_entities` ausgewiesen). Das Ergebnis selbst wird nicht gekappt.
* **Energie-Dashboard:** `device_class`, `unit_of_measurement` und `state_class` (Standard `total`) werden übernommen, damit die Entität in Langzeitstatistiken und im Energie-Dashboard nutzbar ist.
* **Nachträglich editierbar:** Name, Sensoren, Grenzen und Statistik-Klasse lassen sich jederzeit über „Konfigurieren" ändern; die aktuelle Referenz wird im Dialog angezeigt.
* **100 % UI:** Keine `configuration.yaml` nötig.

### Verhalten im Detail

| Situation | Ergebnis |
|---|---|
| Sensor `unknown`/`unavailable` | Wert zählt 0, Status bleibt verfügbar solange eine andere Quelle liefert |
| Alle Quellen `unknown`/`unavailable` | Entität wird `unavailable` (keine falsche 0 in der Statistik) |
| Wert außerhalb min/max, `NaN`, `inf` | Wert wird nicht aufgezeichnet (0-Beitrag, in `excluded_entities` gelistet) |
| Abweichende Einheit zur Laufzeit | Sensor wird ignoriert, Warnung im Log (einmalig) |
| Keine Sensoren konfiguriert | Wert 0 |

### Installation via HACS

1. **HACS** öffnen.
2. Drei Punkte → **Benutzerdefinierte Repositories**.
3. URL dieses Repos hinzufügen, Kategorie **Integration**.
4. Installieren und Home Assistant neu starten.

### Einrichtung

1. **Einstellungen** ➔ **Geräte & Dienste** ➔ **Helfer**.
2. **Helfer erstellen** ➔ **Erweiterter Kombinationssensor (+-)**.
3. Name, Plus-Sensoren (der erste = Referenz), Minus-Sensoren und Grenzen eintragen.

Voraussetzung: Home Assistant **2024.11** oder neuer.

---

## Features (English)

* **Dynamic plus/minus lists:** Add and subtract as many sensors as you like.
* **Automatic reference:** The **first plus sensor** defines unit and device class (or the first minus sensor when no plus sensors are set). All other sensors must match it, otherwise saving is rejected – no mixed units (Wh + kWh).
* **Plausibility limits:** Global min/max for **input values**. Values outside are not recorded (they contribute 0 and are listed in `excluded_entities`). The result itself is not clamped.
* **Energy dashboard:** `device_class`, `unit_of_measurement` and `state_class` (default `total`) are inherited, so the entity works in long-term statistics and the energy dashboard.
* **Editable later:** name, sensors, limits and statistics class can be changed at any time via "Configure"; the dialog shows the current reference.

Requires Home Assistant **2024.11** or newer.

<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=mkoenig4182&repository=HACS-Erweiterter-Kombinationssensor&category=integration" rel="nofollow">
  <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.">
</a>
