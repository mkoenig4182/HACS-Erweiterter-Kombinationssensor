"""Constants for the Erweiterter Kombinationssensor (+-) integration."""

from __future__ import annotations

from typing import Any

DOMAIN = "erweiterter_kombinationssensor"
PLATFORMS = ["sensor"]

NAME = "Erweiterter Kombinationssensor (+-)"

CONF_NAME = "name"
CONF_FIRST_SENSOR = "first_sensor"
CONF_REFERENCE_SENSOR = "reference_sensor"
CONF_SENSORS_PLUS = "sensors_plus"
CONF_SENSORS_MINUS = "sensors_minus"
CONF_MIN_VALUE = "min_value"
CONF_MAX_VALUE = "max_value"
CONF_STATE_CLASS = "state_class"
CONF_OVERVIEW = "sensor_overview"
CONF_UNIT_OF_MEASUREMENT = "unit_of_measurement"
CONF_DEVICE_CLASS = "device_class"

DEFAULT_MIN_VALUE = -99999.0
DEFAULT_MAX_VALUE = 99999.0

STATE_CLASS_NONE = "none"
STATE_CLASS_TOTAL = "total"
STATE_CLASS_TOTAL_INCREASING = "total_increasing"
STATE_CLASS_MEASUREMENT = "measurement"

_TOTAL_CLASSES = (STATE_CLASS_TOTAL, STATE_CLASS_TOTAL_INCREASING)
_MEASUREMENT_CLASSES = (STATE_CLASS_MEASUREMENT,)

# Welche state_class eine Sensorklasse erlaubt (Home Assistant lehnt die
# uebrigen ab und protokolliert eine Warnung je Entitaet).
DEVICE_CLASS_STATE_CLASSES: dict[str, tuple[str, ...]] = {
    "energy": _TOTAL_CLASSES,
    "gas": _TOTAL_CLASSES,
    "water": _TOTAL_CLASSES,
    "volume": _TOTAL_CLASSES,
    "monetary": _TOTAL_CLASSES,
    "reactive_energy": _TOTAL_CLASSES,
    "power": _MEASUREMENT_CLASSES,
    "reactive_power": _MEASUREMENT_CLASSES,
    "apparent_power": _MEASUREMENT_CLASSES,
    "current": _MEASUREMENT_CLASSES,
    "voltage": _MEASUREMENT_CLASSES,
    "temperature": _MEASUREMENT_CLASSES,
    "temperature_delta": _MEASUREMENT_CLASSES,
    "humidity": _MEASUREMENT_CLASSES,
    "pressure": _MEASUREMENT_CLASSES,
    "frequency": _MEASUREMENT_CLASSES,
    "power_factor": _MEASUREMENT_CLASSES,
    "battery": _MEASUREMENT_CLASSES,
    "energy_storage": _MEASUREMENT_CLASSES,
    "volume_storage": _MEASUREMENT_CLASSES,
    "volume_flow_rate": _MEASUREMENT_CLASSES,
    "precipitation_intensity": _MEASUREMENT_CLASSES,
    "irradiance": _MEASUREMENT_CLASSES,
    "illuminance": _MEASUREMENT_CLASSES,
    "signal_strength": _MEASUREMENT_CLASSES,
    "speed": _MEASUREMENT_CLASSES,
    "distance": (
        *_MEASUREMENT_CLASSES,
        STATE_CLASS_TOTAL,
        STATE_CLASS_TOTAL_INCREASING,
    ),
    "duration": (
        *_MEASUREMENT_CLASSES,
        STATE_CLASS_TOTAL,
        STATE_CLASS_TOTAL_INCREASING,
    ),
}

ALLOWED_NONE = ("none",)

STATE_CLASS_LABELS = {
    STATE_CLASS_TOTAL: "total (Summe - Energie-Dashboard)",
    STATE_CLASS_TOTAL_INCREASING: "total_increasing (nur steigend)",
    STATE_CLASS_MEASUREMENT: "measurement (Momentanwert)",
    STATE_CLASS_NONE: "keine (keine Langzeitstatistik)",
}


def allowed_state_classes(device_class: Any) -> tuple[str, ...]:
    """Erlaubte state_class-Werte inkl. "keine" fuer eine Sensorklasse."""
    values = DEVICE_CLASS_STATE_CLASSES.get(str(device_class or ""))
    if not values:
        # Unbekannte oder fehlende Sensorklasse: alles erlauben.
        return (
            STATE_CLASS_TOTAL,
            STATE_CLASS_TOTAL_INCREASING,
            STATE_CLASS_MEASUREMENT,
            STATE_CLASS_NONE,
        )
    return (*values, STATE_CLASS_NONE)


def default_state_class(device_class: Any) -> str:
    """Sinnvoller Standard: Summe fuer Zaehler, sonst Momentanwert."""
    values = DEVICE_CLASS_STATE_CLASSES.get(str(device_class or ""))
    if not values:
        return STATE_CLASS_TOTAL
    if STATE_CLASS_TOTAL in values:
        return STATE_CLASS_TOTAL
    return STATE_CLASS_MEASUREMENT


def normalize_state_class(value: Any, device_class: Any) -> str:
    """state_class an die Sensorklasse anpassen (leerer Wert -> Standard)."""
    chosen = str(value or "")
    allowed = allowed_state_classes(device_class)
    if chosen in allowed:
        return chosen
    return default_state_class(device_class)


def state_class_options(device_class: Any) -> list[dict[str, str]]:
    """Auswahlliste fuer das Formular, gefiltert nach der Sensorklasse."""
    return [
        {"value": value, "label": STATE_CLASS_LABELS[value]}
        for value in allowed_state_classes(device_class)
    ]


CONFIG_ENTRY_VERSION = 5
