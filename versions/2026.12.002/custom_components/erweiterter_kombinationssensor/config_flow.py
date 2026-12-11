"""Config und Options Flow fuer den Erweiterten Kombinationssensor (+-)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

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
    DEFAULT_MAX_VALUE,
    DEFAULT_MIN_VALUE,
    DOMAIN,
    STATE_CLASS_OPTIONS,
    STATE_CLASS_TOTAL,
)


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


def _sensor_attributes(hass: HomeAssistant, entity_id: str) -> tuple[Any, Any] | None:
    """Return (unit, device_class) of a sensor, or None if it is not readable."""
    state = hass.states.get(entity_id)
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    return (
        state.attributes.get(ATTR_UNIT_OF_MEASUREMENT),
        state.attributes.get(ATTR_DEVICE_CLASS),
    )


def derive_reference(settings: dict[str, Any]) -> str | None:
    """Der Referenzsensor ist der erste Plus-Sensor, sonst der erste Minus-Sensor."""
    plus = _as_list(settings.get(CONF_SENSORS_PLUS))
    if plus:
        return plus[0]
    minus = _as_list(settings.get(CONF_SENSORS_MINUS))
    return minus[0] if minus else None


def _sensor_selector(exclude: list[str] | None = None) -> selector.EntitySelector:
    """Freie Sensor-Auswahl (kein Filter, damit die Referenz wechseln kann)."""
    config: dict[str, Any] = {"domain": "sensor", "multiple": True}
    if exclude:
        config["exclude_entities"] = exclude
    return selector.EntitySelector(selector.EntitySelectorConfig(**config))


def _settings_schema(
    defaults: dict[str, Any] | None = None,
    exclude: list[str] | None = None,
) -> vol.Schema:
    """Formular fuer Name, Sensoren und Grenzwerte."""
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_NAME, default=str(defaults.get(CONF_NAME) or "")
            ): selector.TextSelector(),
            vol.Optional(
                CONF_SENSORS_PLUS,
                default=_as_list(defaults.get(CONF_SENSORS_PLUS)),
            ): _sensor_selector(exclude),
            vol.Optional(
                CONF_SENSORS_MINUS,
                default=_as_list(defaults.get(CONF_SENSORS_MINUS)),
            ): _sensor_selector(exclude),
            vol.Optional(
                CONF_MIN_VALUE,
                default=_as_float(defaults.get(CONF_MIN_VALUE), DEFAULT_MIN_VALUE),
            ): vol.Coerce(float),
            vol.Optional(
                CONF_MAX_VALUE,
                default=_as_float(defaults.get(CONF_MAX_VALUE), DEFAULT_MAX_VALUE),
            ): vol.Coerce(float),
            vol.Optional(
                CONF_STATE_CLASS,
                default=str(defaults.get(CONF_STATE_CLASS) or STATE_CLASS_TOTAL),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=STATE_CLASS_OPTIONS,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )


def _build_settings(
    hass: HomeAssistant,
    user_input: dict[str, Any],
    existing: dict[str, Any] | None = None,
    own_entity_id: str | None = None,
) -> tuple[dict[str, Any], dict[str, str], dict[str, str]]:
    """Pruefe die Eingaben und baue die zu speichernden Einstellungen.

    Returns (settings, errors, description_placeholders).
    """
    existing = existing or {}
    placeholders: dict[str, str] = {}

    name = str(user_input.get(CONF_NAME) or existing.get(CONF_NAME) or "").strip()

    plus = list(dict.fromkeys(_as_list(user_input.get(CONF_SENSORS_PLUS))))
    minus = list(dict.fromkeys(_as_list(user_input.get(CONF_SENSORS_MINUS))))

    if not plus and not minus:
        return {}, {"base": "no_sensors"}, placeholders

    reference = plus[0] if plus else minus[0]

    if own_entity_id and own_entity_id in (*plus, *minus):
        return {}, {"base": "self_reference"}, placeholders

    duplicates = sorted({item for item in minus if item in plus})
    if duplicates:
        return {}, {"base": "duplicate_sensor"}, {"entities": ", ".join(duplicates)}

    min_value = _as_float(user_input.get(CONF_MIN_VALUE), DEFAULT_MIN_VALUE)
    max_value = _as_float(user_input.get(CONF_MAX_VALUE), DEFAULT_MAX_VALUE)
    if min_value >= max_value:
        return {}, {"base": "min_greater_than_max"}, placeholders

    attributes = _sensor_attributes(hass, reference)
    if attributes is not None:
        unit, device_class = attributes
    elif reference == str(existing.get(CONF_REFERENCE_SENSOR) or "") and (
        existing.get(CONF_UNIT_OF_MEASUREMENT) is not None
        or existing.get(CONF_DEVICE_CLASS) is not None
    ):
        # Referenz unveraendert, aber gerade nicht verfuegbar: Werte behalten.
        unit = existing.get(CONF_UNIT_OF_MEASUREMENT)
        device_class = existing.get(CONF_DEVICE_CLASS)
    else:
        placeholders["reference"] = reference
        return {}, {"base": "reference_unavailable"}, placeholders

    mismatched: list[str] = []
    for entity_id in [*plus, *minus]:
        if entity_id == reference:
            continue
        sensor_attributes = _sensor_attributes(hass, entity_id)
        if sensor_attributes is None:
            # Nicht verfuegbar: wird zur Laufzeit erneut geprueft.
            continue
        if sensor_attributes != (unit, device_class):
            mismatched.append(entity_id)

    if mismatched:
        return (
            {},
            {"base": "unit_mismatch"},
            {
                "entities": ", ".join(sorted(mismatched)),
                "unit": str(unit) if unit else "-",
                "reference": reference,
            },
        )

    if not name:
        return {}, {"base": "name_required"}, placeholders

    settings = {
        CONF_NAME: name,
        CONF_REFERENCE_SENSOR: reference,
        CONF_SENSORS_PLUS: plus,
        CONF_SENSORS_MINUS: minus,
        CONF_MIN_VALUE: min_value,
        CONF_MAX_VALUE: max_value,
        CONF_STATE_CLASS: str(user_input.get(CONF_STATE_CLASS) or STATE_CLASS_TOTAL),
        CONF_UNIT_OF_MEASUREMENT: unit,
        CONF_DEVICE_CLASS: device_class,
    }
    return settings, {}, placeholders


class ErweiterterKombinationssensorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Erstellung des Helfers."""

    VERSION = 3

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name, Sensoren und Grenzwerte erfassen."""
        if user_input is not None:
            settings, errors, placeholders = _build_settings(self.hass, user_input)
            if not errors:
                return self.async_create_entry(title=settings[CONF_NAME], data=settings)
            return self.async_show_form(
                step_id="user",
                data_schema=_settings_schema(user_input),
                errors=errors,
                description_placeholders=placeholders,
            )

        return self.async_show_form(
            step_id="user",
            data_schema=_settings_schema(),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return ErweiterterKombinationssensorOptionsFlow()


class ErweiterterKombinationssensorOptionsFlow(OptionsFlow):
    """Bearbeiten eines bestehenden Helfers."""

    def _current_settings(self) -> dict[str, Any]:
        """Merge stored data and options (options win)."""
        entry = self.config_entry
        settings: dict[str, Any] = dict(entry.data)
        settings.update(dict(entry.options))
        settings[CONF_NAME] = str(settings.get(CONF_NAME) or entry.title or "")
        return settings

    def _own_entity_id(self) -> str | None:
        """Return the helper's own entity id (to prevent self references)."""
        return er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, self.config_entry.entry_id
        )

    def _placeholders(self, current: dict[str, Any]) -> dict[str, str]:
        """Zeigt die aktuell gueltige Referenz im Formular an."""
        reference = derive_reference(current) or "—"
        return {"reference": reference}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Einstellungen anzeigen und speichern."""
        current = self._current_settings()
        own_entity_id = self._own_entity_id()
        exclude = [own_entity_id] if own_entity_id else None

        if user_input is not None:
            settings, errors, placeholders = _build_settings(
                self.hass, user_input, existing=current, own_entity_id=own_entity_id
            )
            if not errors:
                self.hass.config_entries.async_update_entry(
                    self.config_entry, title=settings[CONF_NAME]
                )
                return self.async_create_entry(title="", data=settings)

            placeholders = {**self._placeholders(current), **placeholders}
            return self.async_show_form(
                step_id="init",
                data_schema=_settings_schema(user_input, exclude),
                errors=errors,
                description_placeholders=placeholders,
            )

        return self.async_show_form(
            step_id="init",
            data_schema=_settings_schema(current, exclude),
            description_placeholders=self._placeholders(current),
        )
