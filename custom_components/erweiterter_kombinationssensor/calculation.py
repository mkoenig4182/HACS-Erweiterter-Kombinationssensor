"""Gemeinsame Berechnung fuer Entitaet und Vorschau im Flow."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant

STATUS_OK = "ok"
STATUS_EXCLUDED = "excluded"
STATUS_UNKNOWN = "unknown"
STATUS_UNIT_MISMATCH = "unit_mismatch"

STATUS_LABELS = {
    STATUS_EXCLUDED: "ausserhalb der Grenzen",
    STATUS_UNKNOWN: "nicht verfuegbar",
    STATUS_UNIT_MISMATCH: "Einheit passt nicht",
}

MAX_PREVIEW_ROWS = 15


@dataclass(frozen=True)
class SensorEntry:
    """Ein einzelner Sensor der Berechnung."""

    entity_id: str
    sign: int
    value: float | None
    status: str


@dataclass
class CalculationResult:
    """Ergebnis der Summenbildung."""

    total: float | None
    entries: list[SensorEntry] = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)
    usable: int = 0


def _read_value(
    hass: HomeAssistant,
    entity_id: str,
    min_value: float,
    max_value: float,
    unit: Any,
) -> tuple[float | None, str]:
    """Lies einen Sensorwert und pruefe Einheit sowie Grenzen."""
    state = hass.states.get(entity_id)
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None, STATUS_UNKNOWN

    if unit is not None and state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) != unit:
        return None, STATUS_UNIT_MISMATCH

    try:
        value = float(state.state)
    except (TypeError, ValueError):
        return None, STATUS_UNKNOWN

    if not math.isfinite(value) or value < min_value or value > max_value:
        return None, STATUS_EXCLUDED

    return value, STATUS_OK


def calculate(
    hass: HomeAssistant,
    plus: list[str],
    minus: list[str],
    min_value: float,
    max_value: float,
    unit: Any,
) -> CalculationResult:
    """Berechne die Summe aller Sensoren (Plus addiert, Minus subtrahiert)."""
    result = CalculationResult(total=None)

    for sign, entity_ids in ((1, plus), (-1, minus)):
        for entity_id in entity_ids:
            value, status = _read_value(hass, entity_id, min_value, max_value, unit)
            result.entries.append(
                SensorEntry(
                    entity_id=entity_id,
                    sign=sign,
                    value=value,
                    status=status,
                )
            )
            if status != STATUS_OK:
                result.excluded.append(entity_id)

    usable_entries = [entry for entry in result.entries if entry.status == STATUS_OK]
    result.usable = len(usable_entries)
    if usable_entries:
        result.total = sum(
            entry.sign * (entry.value or 0.0) for entry in usable_entries
        )

    return result


def format_number(value: float | None) -> str:
    """Formatiere eine Zahl mit Komma und ohne unnoetige Nullen."""
    if value is None:
        return "-"
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


MAX_OVERVIEW_ROWS = 40

STATUS_COLORS = {
    STATUS_OK: "#2e7d32",
    STATUS_EXCLUDED: "#ef6c00",
    STATUS_UNKNOWN: "#c62828",
    STATUS_UNIT_MISMATCH: "#c62828",
}

MINUS_SIGN = "\u2212"


def _cell(text: str) -> str:
    """Escape text for a markdown table cell."""
    return text.replace("|", "\\|").replace("\n", " ").strip()


def format_overview(hass: HomeAssistant, result: CalculationResult, unit: Any) -> str:
    """Markdown-Tabelle mit allen Sensoren, Vorzeichen, Wert und Status."""
    if not result.entries:
        return "_Noch keine Sensoren ausgewaehlt._"

    suffix = f" {unit}" if unit else ""
    rows = [
        "| Sensor | Wert |",
        "|:-------|-----:|",
    ]

    for entry in result.entries[:MAX_OVERVIEW_ROWS]:
        state = hass.states.get(entry.entity_id)
        name = _cell(getattr(state, "name", None) or entry.entity_id)
        sign = "+" if entry.sign > 0 else MINUS_SIGN
        color = STATUS_COLORS.get(entry.status, "#616161")

        if entry.status == STATUS_OK:
            text = f"{sign}{format_number(entry.value)}{suffix}"
        else:
            label = STATUS_LABELS.get(entry.status, entry.status)
            text = f"{sign}0 \u2022 {_cell(label)}"

        rows.append(f'| {name} | <font color="{color}">{text}</font> |')

    remaining = len(result.entries) - MAX_OVERVIEW_ROWS
    if remaining > 0:
        rows.append(f"| ... und {remaining} weitere Sensoren | |")

    if result.total is None:
        total = "nicht verfuegbar"
    else:
        total = f"{format_number(result.total)}{suffix}"
    rows.append(f"| **Summe** | **{total}** |")

    if result.excluded:
        rows.append(f"| _Nicht aufgezeichnet_ | {len(result.excluded)} |")

    return "\n".join(rows)


def format_preview(hass: HomeAssistant, result: CalculationResult, unit: Any) -> str:
    """Erzeuge eine mehrzeilige Vorschau der Berechnung."""
    if not result.entries:
        return "Keine Sensoren ausgewaehlt."

    suffix = f" {unit}" if unit else ""
    lines: list[str] = []

    for entry in result.entries[:MAX_PREVIEW_ROWS]:
        state = hass.states.get(entry.entity_id)
        name = getattr(state, "name", None) or entry.entity_id
        sign = "+" if entry.sign > 0 else "-"
        if entry.status == STATUS_OK:
            lines.append(f"- {name}: {sign}{format_number(entry.value)}{suffix}")
        else:
            label = STATUS_LABELS.get(entry.status, entry.status)
            lines.append(f"- {name}: {label} (wird nicht aufgezeichnet)")

    remaining = len(result.entries) - MAX_PREVIEW_ROWS
    if remaining > 0:
        lines.append(f"- ... und {remaining} weitere Sensoren")

    if result.total is None:
        lines.append(
            "**Summe: nicht verfuegbar** (kein Sensor liefert einen gueltigen Wert)"
        )
    else:
        lines.append(f"**Summe: {format_number(result.total)}{suffix}**")

    if result.excluded:
        lines.append(f"Ausgeschlossen: {len(result.excluded)}")

    return "\n".join(lines)
