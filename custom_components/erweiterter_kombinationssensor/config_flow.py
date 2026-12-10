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


def _reference_attributes(
    hass: HomeAssistant, entity_id: str
) -> tuple[Any, Any] | None:
    """Return (unit, device_class) of a sensor, or None if it is not readable."""
    state = hass.states.get(entity_id)
    if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    return (
        state.attributes.get(ATTR_UNIT_OF_MEASUREMENT),
        state.attributes.get(ATTR_DEVICE_CLASS),
    )


def _entity_selector(
    device_class: Any, exclude: list[str] | None = None
) -> selector.EntitySelector:
    """Build a sensor selector, filtered by device class when known."""
    config: dict[str, Any] = {"domain": "sensor", "multiple": True}
    if device_class:
        config["device_class"] = device_class
    if exclude:
        config["exclude_entities"] = exclude
    return selector.EntitySelector(selector.EntitySelectorConfig(**config))


def _sensors_schema(
    device_class: Any,
    defaults: dict[str, Any] | None = None,
    exclude: list[str] | None = None,
) -> vol.Schema:
    """Schema fuer die Sensor-Auswahl (Plus/Minus + Grenzwerte)."""
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Optional(
                CONF_SENSORS_PLUS,
                default=_as_list(defaults.get(CONF_SENSORS_PLUS)),
            ): _entity_selector(device_class, exclude),
            vol.Optional(
                CONF_SENSORS_MINUS,
                default=_as_list(defaults.get(CONF_SENSORS_MINUS)),
            ): _entity_selector(device_class, exclude),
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


def _user_schema() -> vol.Schema:
    """Erster Schritt: Name und Referenzsensor."""
    return vol.Schema(
        {
            vol.Required(CONF_NAME): selector.TextSelector(),
            vol.Required(CONF_REFERENCE_SENSOR): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
        }
    )


def _build_settings(
    hass: HomeAssistant,
    user_input: dict[str, Any],
    existing: dict[str, Any] | None = None,
    own_entity_id: str | None = None,
) -> tuple[dict[str, Any], dict[str, str], dict[str, str]]:
    """Validate the input and build the stored settings.

    Returns (settings, errors, description_placeholders).
    """
    existing = existing or {}
    errors: dict[str, str] = {}
    placeholders: dict[str, str] = {}

    reference = str(user_input[CONF_REFERENCE_SENSOR])
    attributes = _reference_attributes(hass, reference)

    if attributes is not None:
        unit, device_class = attributes
    else:
        # Referenzsensor gerade nicht verfuegbar: gespeicherte Werte behalten.
        unit = existing.get(CONF_UNIT_OF_MEASUREMENT)
        device_class = existing.get(CONF_DEVICE_CLASS)
        if unit is None and device_class is None:
            return {}, {"base": "reference_unavailable"}, placeholders

    plus = _as_list(user_input.get(CONF_SENSORS_PLUS))
    minus = _as_list(user_input.get(CONF_SENSORS_MINUS))

    # Der Referenzsensor ist immer Teil der Plus-Seite.
    plus = list(
        dict.fromkeys([reference, *[item for item in plus if item != reference]])
    )
    minus = list(dict.fromkeys([item for item in minus if item != reference]))

    if own_entity_id and (own_entity_id == reference or own_entity_id in minus):
        return {}, {"base": "self_reference"}, placeholders

    duplicates = sorted({item for item in minus if item in plus})
    if duplicates:
        return (
            {},
            {"base": "duplicate_sensor"},
            {"entities": ", ".join(duplicates)},
        )

    min_value = _as_float(user_input.get(CONF_MIN_VALUE), DEFAULT_MIN_VALUE)
    max_value = _as_float(user_input.get(CONF_MAX_VALUE), DEFAULT_MAX_VALUE)
    if min_value >= max_value:
        return {}, {"base": "min_greater_than_max"}, placeholders

    mismatched: list[str] = []
    for entity_id in plus + minus:
        sensor_attributes = _reference_attributes(hass, entity_id)
        if sensor_attributes is None:
            # Nicht verfuegbar: spaeter zur Laufzeit pruefen.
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
            },
        )

    state_class = str(user_input.get(CONF_STATE_CLASS) or STATE_CLASS_TOTAL)

    settings = {
        CONF_NAME: str(
            user_input.get(CONF_NAME) or existing.get(CONF_NAME) or ""
        ).strip(),
        CONF_REFERENCE_SENSOR: reference,
        CONF_SENSORS_PLUS: plus[1:],
        CONF_SENSORS_MINUS: minus,
        CONF_MIN_VALUE: min_value,
        CONF_MAX_VALUE: max_value,
        CONF_STATE_CLASS: state_class,
        CONF_UNIT_OF_MEASUREMENT: unit,
        CONF_DEVICE_CLASS: device_class,
    }
    if not settings[CONF_NAME]:
        return {}, {"base": "name_required"}, placeholders

    return settings, errors, placeholders


class ErweiterterKombinationssensorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Erstellung des Helfers."""

    VERSION = 2

    def __init__(self) -> None:
        """Initialise the flow."""
        self._settings: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 1: Name und Referenzsensor (bestimmt Einheit und Sensorklasse)."""
        errors: dict[str, str] = {}

        if user_input is not None:
            name = str(user_input.get(CONF_NAME) or "").strip()
            reference = str(user_input[CONF_REFERENCE_SENSOR])
            if not name:
                errors["base"] = "name_required"
            elif _reference_attributes(self.hass, reference) is None:
                errors["base"] = "reference_unavailable"
            else:
                self._settings = {CONF_NAME: name, CONF_REFERENCE_SENSOR: reference}
                return await self.async_step_sensors()

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(),
            errors=errors,
        )

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 2: Weitere Sensoren und Grenzwerte."""
        reference = self._settings[CONF_REFERENCE_SENSOR]
        attributes = _reference_attributes(self.hass, reference)
        device_class = attributes[1] if attributes else None

        if user_input is not None:
            settings, errors, placeholders = _build_settings(
                self.hass, {**self._settings, **user_input}
            )
            if not errors:
                return self.async_create_entry(title=settings[CONF_NAME], data=settings)
            return self.async_show_form(
                step_id="sensors",
                data_schema=_sensors_schema(device_class, user_input),
                errors=errors,
                description_placeholders=placeholders,
            )

        return self.async_show_form(
            step_id="sensors",
            data_schema=_sensors_schema(device_class),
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

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Einstellungen anzeigen und speichern."""
        current = self._current_settings()
        own_entity_id = self._own_entity_id()
        exclude = [own_entity_id] if own_entity_id else None

        device_class = current.get(CONF_DEVICE_CLASS)

        if user_input is not None:
            settings, errors, placeholders = _build_settings(
                self.hass, user_input, existing=current, own_entity_id=own_entity_id
            )
            if not errors:
                self.hass.config_entries.async_update_entry(
                    self.config_entry, title=settings[CONF_NAME]
                )
                return self.async_create_entry(title="", data=settings)

            new_reference = str(user_input.get(CONF_REFERENCE_SENSOR) or "")
            new_attributes = _reference_attributes(self.hass, new_reference)
            if new_attributes is not None:
                device_class = new_attributes[1]

            return self.async_show_form(
                step_id="init",
                data_schema=self._options_schema(device_class, user_input, exclude),
                errors=errors,
                description_placeholders=placeholders,
            )

        return self.async_show_form(
            step_id="init",
            data_schema=self._options_schema(device_class, current, exclude),
        )

    def _options_schema(
        self,
        device_class: Any,
        defaults: dict[str, Any],
        exclude: list[str] | None,
    ) -> vol.Schema:
        """Options schema: Name, Referenzsensor und alle Sensordaten."""
        schema = dict(_sensors_schema(device_class, defaults, exclude).schema)
        return vol.Schema(
            {
                vol.Required(
                    CONF_NAME, default=str(defaults.get(CONF_NAME) or "")
                ): selector.TextSelector(),
                vol.Required(
                    CONF_REFERENCE_SENSOR,
                    default=str(defaults.get(CONF_REFERENCE_SENSOR) or vol.UNDEFINED),
                ): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="sensor", exclude_entities=exclude or []
                    )
                ),
                **schema,
            }
        )
