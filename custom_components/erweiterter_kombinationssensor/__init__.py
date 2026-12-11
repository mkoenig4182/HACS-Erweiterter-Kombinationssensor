"""Setup fuer den Erweiterten Kombinationssensor (+-)."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant

from .const import (
    CONF_DEVICE_CLASS,
    CONF_MAX_VALUE,
    CONF_MIN_VALUE,
    CONF_NAME,
    CONF_REFERENCE_SENSOR,
    CONF_SENSORS_MINUS,
    CONF_SENSORS_PLUS,
    CONF_STATE_CLASS,
    CONF_UNIT_OF_MEASUREMENT,
    CONFIG_ENTRY_VERSION,
    DEFAULT_MAX_VALUE,
    DEFAULT_MIN_VALUE,
    PLATFORMS,
    normalize_state_class,
)

_LOGGER = logging.getLogger(__name__)


def _as_list(value: Any) -> list[str]:
    """Return a clean list of entity ids."""
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value if item]


def _as_float(value: Any, default: float) -> float:
    """Return a float or the given default."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Erweiterter Kombinationssensor (+-) from a config entry."""
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the config entry after settings changed."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate old entries to the current schema (reference is derived)."""
    if entry.version > CONFIG_ENTRY_VERSION:
        return False

    if entry.version == CONFIG_ENTRY_VERSION - 1 and _fix_state_class(hass, entry):
        return True

    if entry.version >= CONFIG_ENTRY_VERSION:
        return True

    settings: dict[str, Any] = dict(entry.data)
    settings.update(dict(entry.options))

    plus = _as_list(settings.get(CONF_SENSORS_PLUS))
    minus = _as_list(settings.get(CONF_SENSORS_MINUS))
    old_reference = str(settings.get(CONF_REFERENCE_SENSOR) or "")

    # Version 1/2: Die Referenz war ein eigenes Feld und wurde der Plus-Liste
    # vorangestellt. Version 3 leitet sie aus der ersten Position ab.
    if old_reference and old_reference not in plus and old_reference not in minus:
        plus = [old_reference, *plus]

    if not plus and not minus:
        _LOGGER.error(
            "Migration von %s nicht moeglich: Es ist kein Sensor hinterlegt. "
            "Bitte den Helfer neu erstellen",
            entry.title,
        )
        return False

    reference = plus[0] if plus else minus[0]
    state = hass.states.get(reference)
    unit = settings.get(CONF_UNIT_OF_MEASUREMENT)
    device_class = settings.get(CONF_DEVICE_CLASS)
    if state is not None:
        unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT, unit)
        device_class = state.attributes.get(ATTR_DEVICE_CLASS, device_class)

    new_data = {
        CONF_NAME: str(entry.title or settings.get(CONF_NAME) or ""),
        CONF_REFERENCE_SENSOR: reference,
        CONF_SENSORS_PLUS: plus,
        CONF_SENSORS_MINUS: minus,
        CONF_MIN_VALUE: _as_float(settings.get(CONF_MIN_VALUE), DEFAULT_MIN_VALUE),
        CONF_MAX_VALUE: _as_float(settings.get(CONF_MAX_VALUE), DEFAULT_MAX_VALUE),
        CONF_STATE_CLASS: normalize_state_class(
            settings.get(CONF_STATE_CLASS), device_class
        ),
        CONF_UNIT_OF_MEASUREMENT: unit,
        CONF_DEVICE_CLASS: device_class,
    }

    hass.config_entries.async_update_entry(
        entry,
        data=new_data,
        options={},
        version=CONFIG_ENTRY_VERSION,
    )
    _LOGGER.info(
        "Helfer %s auf Version %s migriert (Referenzsensor: %s)",
        entry.title,
        CONFIG_ENTRY_VERSION,
        reference,
    )
    return True


def _fix_state_class(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Version 4 -> 5: state_class an die Sensorklasse anpassen.

    Beispiel: "total" bei einer Leistung (device_class "power") ist laut
    Home Assistant unzulaessig und fuehrt zu Warnungen im Log.
    """
    values: dict[str, Any] = dict(entry.data)
    values.update(dict(entry.options))
    device_class = values.get(CONF_DEVICE_CLASS)
    stored = values.get(CONF_STATE_CLASS)
    if device_class is None:
        reference = str(values.get(CONF_REFERENCE_SENSOR) or "")
        state = hass.states.get(reference)
        if state is not None:
            device_class = state.attributes.get(ATTR_DEVICE_CLASS)

    fixed = normalize_state_class(stored, device_class)
    if fixed != (stored or ""):
        _LOGGER.info(
            "Helfer %s: state_class von %s auf %s korrigiert (Sensorklasse %s)",
            entry.title,
            stored,
            fixed,
            device_class,
        )

    hass.config_entries.async_update_entry(
        entry,
        version=CONFIG_ENTRY_VERSION,
        data={**entry.data, CONF_STATE_CLASS: fixed},
        options={**entry.options, CONF_STATE_CLASS: fixed},
    )
    return True
