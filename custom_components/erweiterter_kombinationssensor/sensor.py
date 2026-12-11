"""Sensor-Plattform fuer den Erweiterten Kombinationssensor (+-)."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .calculation import (
    STATUS_EXCLUDED,
    STATUS_UNIT_MISMATCH,
    calculate,
)
from .const import (
    CONF_DEVICE_CLASS,
    CONF_MAX_VALUE,
    CONF_MIN_VALUE,
    CONF_NAME,
    CONF_SENSORS_MINUS,
    CONF_SENSORS_PLUS,
    CONF_STATE_CLASS,
    CONF_UNIT_OF_MEASUREMENT,
    DEFAULT_MAX_VALUE,
    DEFAULT_MIN_VALUE,
    STATE_CLASS_NONE,
    allowed_state_classes,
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


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor from a config entry."""
    async_add_entities([ErweiterterKombinationssensor(config_entry)])


class ErweiterterKombinationssensor(SensorEntity):
    """Summensensor mit Plus-/Minus-Liste und Plausibilitaetsgrenzen."""

    _attr_should_poll = False
    _attr_has_entity_name = False
    _attr_suggested_display_precision = 2

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialise the sensor from the stored settings."""
        self._config_entry = config_entry
        settings: dict[str, Any] = dict(config_entry.data)
        settings.update(dict(config_entry.options))

        self._attr_unique_id = config_entry.entry_id
        self._attr_name = str(settings.get(CONF_NAME) or config_entry.title)

        plus = _as_list(settings.get(CONF_SENSORS_PLUS))
        minus = _as_list(settings.get(CONF_SENSORS_MINUS))

        self._plus = list(dict.fromkeys(plus))
        self._minus = [item for item in dict.fromkeys(minus) if item not in self._plus]
        # Referenz: erster Plus-Sensor, sonst erster Minus-Sensor.
        self._reference = (
            self._plus[0] if self._plus else (self._minus[0] if self._minus else "")
        )
        self._reference_role = (
            "plus" if self._plus else ("minus" if self._minus else "none")
        )

        self._min_value = _as_float(settings.get(CONF_MIN_VALUE), DEFAULT_MIN_VALUE)
        self._max_value = _as_float(settings.get(CONF_MAX_VALUE), DEFAULT_MAX_VALUE)

        self._attr_device_class = self._parse_device_class(
            settings.get(CONF_DEVICE_CLASS)
        )
        self._attr_native_unit_of_measurement = settings.get(CONF_UNIT_OF_MEASUREMENT)
        self._state_class_raw = settings.get(CONF_STATE_CLASS)
        self._attr_state_class = self._parse_state_class(self._state_class_raw)

        self._available = True
        self._excluded: list[str] = []
        self._warned: set[str] = set()

    @staticmethod
    def _parse_device_class(value: Any) -> SensorDeviceClass | None:
        """Convert a stored device class into the enum, if possible."""
        if not value:
            return None
        try:
            return SensorDeviceClass(value)
        except ValueError:
            return None

    def _parse_state_class(self, value: Any) -> SensorStateClass | None:
        """Convert the stored state class, adjusted to unit and device class."""
        if not value or value == STATE_CLASS_NONE:
            return None
        if self._attr_native_unit_of_measurement is None:
            # Ohne Einheit sind Langzeitstatistiken nicht moeglich.
            return None

        device_class = getattr(
            self._attr_device_class, "value", self._attr_device_class
        )
        if str(value) not in allowed_state_classes(device_class):
            # z. B. "total" bei einer Leistung - HA lehnt das ab.
            _LOGGER.debug(
                "state_class %s passt nicht zu %s, verwende %s",
                value,
                device_class,
                normalize_state_class(value, device_class),
            )
            value = normalize_state_class(value, device_class)
            if value == STATE_CLASS_NONE:
                return None

        try:
            return SensorStateClass(value)
        except ValueError:
            return None

    @property
    def available(self) -> bool:
        """Return True while at least one source delivers data."""
        return self._available

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the reference sensor and the currently excluded values."""
        return {
            "reference_sensor": self._reference,
            "reference_role": self._reference_role,
            "excluded_entities": self._excluded,
        }

    async def async_added_to_hass(self) -> None:
        """Inherit missing attributes and start listening for changes."""
        if (
            self._attr_native_unit_of_measurement is None
            or self._attr_device_class is None
        ):
            state = self.hass.states.get(self._reference)
            if state is not None:
                if self._attr_native_unit_of_measurement is None:
                    self._attr_native_unit_of_measurement = state.attributes.get(
                        ATTR_UNIT_OF_MEASUREMENT
                    )
                if self._attr_device_class is None:
                    self._attr_device_class = self._parse_device_class(
                        state.attributes.get(ATTR_DEVICE_CLASS)
                    )
                self._attr_state_class = self._parse_state_class(self._state_class_raw)

        sources = list(dict.fromkeys([*self._plus, *self._minus]))
        self.async_on_remove(
            async_track_state_change_event(self.hass, sources, self._handle_event)
        )
        self._update_value()

    @callback
    def _handle_event(self, event: Event) -> None:
        """Recalculate on any source change."""
        self.async_set_context(event.context)
        self._update_value()
        self.async_write_ha_state()

    def _update_value(self) -> None:
        """Calculate and cache the current value."""
        result = calculate(
            self.hass,
            self._plus,
            self._minus,
            self._min_value,
            self._max_value,
            self._attr_native_unit_of_measurement,
        )

        for entry in result.entries:
            if entry.status == STATUS_UNIT_MISMATCH:
                self._warn_once(
                    entry.entity_id,
                    "Einheit von %s passt nicht zu %s - Wert wird ignoriert",
                    entry.entity_id,
                    self._attr_native_unit_of_measurement,
                )
            elif entry.status == STATUS_EXCLUDED:
                self._warn_once(
                    entry.entity_id,
                    "Wert von %s liegt ausserhalb von %s bis %s - wird nicht aufgezeichnet",
                    entry.entity_id,
                    self._min_value,
                    self._max_value,
                )

        self._excluded = sorted(result.excluded)

        if result.total is None:
            self._attr_native_value = None
            self._available = not self._has_sources()
            if self._available:
                # Keine Quellen konfiguriert: 0 ist der korrekte Wert.
                self._attr_native_value = 0.0
            return

        self._attr_native_value = round(result.total, 4)
        self._available = True

    def _has_sources(self) -> bool:
        """Return True if any sensor is configured."""
        return bool(self._plus or self._minus)

    def _warn_once(self, entity_id: str, message: str, *args: Any) -> None:
        """Log a condition for an entity only once."""
        if entity_id in self._warned:
            return
        self._warned.add(entity_id)
        _LOGGER.debug(message, *args)
