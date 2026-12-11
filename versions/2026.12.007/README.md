# Erweiterter Kombinationssensor (+-) for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Version](https://img.shields.io/badge/dynamic/json?url=https://raw.githubusercontent.com/mkoenig4182/HACS-Erweiterter-Kombinationssensor/main/custom_components/erweiterter_kombinationssensor/manifest.json&query=$.version&label=version&color=blue)](https://github.com/mkoenig4182/HACS-Erweiterter-Kombinationssensor)
[![Validate](https://github.com/mkoenig4182/HACS-Erweiterter-Kombinationssensor/actions/workflows/validate.yml/badge.svg)](https://github.com/mkoenig4182/HACS-Erweiterter-Kombinationssensor/actions/workflows/validate.yml)

Ein mächtiger, über die Benutzeroberfläche (UI) gesteuerter Helfer für Home Assistant. Er addiert und subtrahiert beliebig viele Sensoren und blendet unplausible Werte automatisch aus.

*A powerful UI-managed helper for Home Assistant that adds and subtracts any number of sensors and filters out implausible values.*

---

## Funktionen (Deutsch)

* **Dynamische Plus/Minus-Listen:** Beliebig viele Sensoren addieren, beliebig viele abziehen.
* **Automatischer Filter:** Schritt 1 wählt den **ersten Sensor** – er bestimmt Einheit und Sensorklasse. In Schritt 2 sind Plus- und Minus-Liste auf genau diese Sensorklasse gefiltert (ein W-Sensor blendet kWh-Entitäten aus); die Einheit wird beim Speichern zusätzlich geprüft.
* **Plausibilitätsgrenzen:** Globales Minimum und Maximum für **Eingangswerte**. Werte außerhalb werden nicht aufgezeichnet (tragen 0 bei, werden als `excluded_entities` ausgewiesen). Das Ergebnis selbst wird nicht gekappt.
* **Energie-Dashboard:** `device_class`, `unit_of_measurement` und `state_class` (Standard `total`) werden übernommen, damit die Entität in Langzeitstatistiken und im Energie-Dashboard nutzbar ist.
* **Ein einziges Formular:** Name, erster Sensor, Plus-/Minus-Listen, Grenzen und Statistik-Klasse stehen gemeinsam auf einer Seite – kein Schrittwechsel mehr.
* **Live-Übersicht aller Sensoren:** Unter dem Formular steht eine live aktualisierte Tabelle mit Plus/Minus-Zeichen, aktuellem Wert und Status (farbig: ok, außerhalb der Grenzen, nicht verfügbar) plus Summe – wie beim nativen Helfer, inklusive Fehlerhinweis bei abweichenden Einheiten.
* **Nachträglich editierbar:** Name, Sensoren, Grenzen und Statistik-Klasse lassen sich jederzeit über „Konfigurieren" ändern; die Live-Summe steht auch im Bearbeiten-Dialog zur Verfügung.
* **100 % UI:** Keine `configuration.yaml` nötig – ein einziges Formular beim Anlegen und beim Bearbeiten.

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
3. Schritt 1: Name + ersten Sensor wählen. Schritt 2: Plus-/Minus-Sensoren (bereits gefiltert) und Grenzwerte eintragen.

Voraussetzung: Home Assistant **2024.11** oder neuer.

---

## Features (English)

* **Dynamic plus/minus lists:** Add and subtract as many sensors as you like.
* **Automatic filter:** Step 1 picks the **first sensor**, which defines unit and device class. Step 2 filters both the plus and minus list to that device class (a power sensor hides kWh entities); the unit is verified when saving.
* **Plausibility limits:** Global min/max for **input values**. Values outside are not recorded (they contribute 0 and are listed in `excluded_entities`). The result itself is not clamped.
* **Energy dashboard:** `device_class`, `unit_of_measurement` and `state_class` (default `total`) are inherited, so the entity works in long-term statistics and the energy dashboard.
* **Editable later:** name, sensors, limits and statistics class can be changed at any time via "Configure"; the dialog shows the current reference.

Requires Home Assistant **2024.11** or newer.

<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=mkoenig4182&repository=HACS-Erweiterter-Kombinationssensor&category=integration" rel="nofollow">
  <img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.">
</a>
