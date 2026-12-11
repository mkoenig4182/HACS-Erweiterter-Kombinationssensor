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

from .calculation import calculate, format_preview
from .const import (
    CONF_CONFIRM,
    CONF_DEVICE_CLASS,
    CONF_FIRST_SENSOR,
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


def _first_sensor_selector(exclude: list[str] | None = None) -> selector.EntitySelector:
    """Einzelauswahl des ersten Sensors (bestimmt Sensorklasse und Einheit)."""
    config: dict[str, Any] = {"domain": "sensor"}
    if exclude:
        config["exclude_entities"] = exclude
    return selector.EntitySelector(selector.EntitySelectorConfig(**config))


def _list_selector(
    device_class: Any, exclude: list[str] | None = None
) -> selector.EntitySelector:
    """Mehrfachauswahl, gefiltert nach der Sensorklasse der Referenz."""
    config: dict[str, Any] = {"domain": "sensor", "multiple": True}
    if device_class:
        config["device_class"] = device_class
    if exclude:
        config["exclude_entities"] = exclude
    return selector.EntitySelector(selector.EntitySelectorConfig(**config))


def _first_step_schema(
    defaults: dict[str, Any] | None = None,
    exclude: list[str] | None = None,
) -> vol.Schema:
    """Schritt 1: Name und erster Sensor."""
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_NAME, default=str(defaults.get(CONF_NAME) or "")
            ): selector.TextSelector(),
            vol.Required(
                CONF_FIRST_SENSOR,
                default=defaults.get(CONF_REFERENCE_SENSOR) or vol.UNDEFINED,
            ): _first_sensor_selector(exclude),
        }
    )


def _lists_schema(
    device_class: Any,
    defaults: dict[str, Any] | None = None,
    exclude: list[str] | None = None,
    first_sensor: str | None = None,
) -> vol.Schema:
    """Schritt 2: Plus-/Minus-Listen, gefiltert nach der Sensorklasse."""
    defaults = defaults or {}
    excluded = [*(exclude or [])]
    if first_sensor and first_sensor not in excluded:
        excluded.append(first_sensor)
    plus = [
        item
        for item in _as_list(defaults.get(CONF_SENSORS_PLUS))
        if item != first_sensor
    ]
    minus = [
        item
        for item in _as_list(defaults.get(CONF_SENSORS_MINUS))
        if item != first_sensor
    ]

    return vol.Schema(
        {
            vol.Optional(CONF_SENSORS_PLUS, default=plus): _list_selector(
                device_class, excluded
            ),
            vol.Optional(CONF_SENSORS_MINUS, default=minus): _list_selector(
                device_class, excluded
            ),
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


def _filter_matching(
    hass: HomeAssistant, entity_ids: list[str], unit: Any, device_class: Any
) -> list[str]:
    """Behalte nur Sensoren, die zu Einheit und Sensorklasse passen."""
    result: list[str] = []
    for entity_id in entity_ids:
        attributes = _sensor_attributes(hass, entity_id)
        if attributes is None or attributes == (unit, device_class):
            result.append(entity_id)
    return result


def _preview_text(hass: HomeAssistant, settings: dict[str, Any]) -> str:
    """Vorschau der Summe fuer die aktuellen Einstellungen."""
    plus = _as_list(settings.get(CONF_SENSORS_PLUS))
    minus = _as_list(settings.get(CONF_SENSORS_MINUS))
    if not plus and not minus:
        return "Noch keine Sensoren ausgewaehlt."

    unit = settings.get(CONF_UNIT_OF_MEASUREMENT)
    result = calculate(
        hass,
        plus,
        minus,
        _as_float(settings.get(CONF_MIN_VALUE), DEFAULT_MIN_VALUE),
        _as_float(settings.get(CONF_MAX_VALUE), DEFAULT_MAX_VALUE),
        unit,
    )
    return format_preview(hass, result, unit)


def _preview_schema() -> vol.Schema:
    """Bestaetigung der Vorschau."""
    return vol.Schema(
        {
            vol.Required(CONF_CONFIRM, default=True): selector.BooleanSelector(),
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

    VERSION = 4

    def __init__(self) -> None:
        """Initialise the flow."""
        self._name = ""
        self._first_sensor = ""
        self._pending_settings: dict[str, Any] | None = None
        self._pending_input: dict[str, Any] = {}
        self._preview = ""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 1: Name und erster Sensor (bestimmt Einheit und Sensorklasse)."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            name = str(user_input.get(CONF_NAME) or "").strip()
            first_sensor = str(user_input.get(CONF_FIRST_SENSOR) or "")

            if not name:
                errors["base"] = "name_required"
            elif _sensor_attributes(self.hass, first_sensor) is None:
                errors["base"] = "reference_unavailable"
                placeholders["reference"] = first_sensor
            else:
                self._name = name
                self._first_sensor = first_sensor
                return await self.async_step_sensors()

        return self.async_show_form(
            step_id="user",
            data_schema=_first_step_schema(user_input),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _device_class(self) -> Any:
        """Sensorklasse des ersten Sensors."""
        attributes = _sensor_attributes(self.hass, self._first_sensor)
        return attributes[1] if attributes else None

    def _show_sensors(
        self,
        defaults: dict[str, Any],
        errors: dict[str, str],
        placeholders: dict[str, str],
    ) -> ConfigFlowResult:
        """Schritt 2 mit Vorschau-Zeile anzeigen."""
        return self.async_show_form(
            step_id="sensors",
            data_schema=_lists_schema(
                self._device_class(), defaults, first_sensor=self._first_sensor
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 2: Weitere Sensoren, gefiltert nach dem ersten Sensor."""
        if user_input is not None:
            merged = {
                **user_input,
                CONF_NAME: self._name,
                CONF_SENSORS_PLUS: [
                    self._first_sensor,
                    *_as_list(user_input.get(CONF_SENSORS_PLUS)),
                ],
            }
            settings, errors, placeholders = _build_settings(self.hass, merged)
            if not errors:
                self._pending_settings = settings
                self._pending_input = user_input
                self._preview = _preview_text(self.hass, settings)
                return await self.async_step_preview()

            placeholders.setdefault("reference", self._first_sensor)
            placeholders["preview"] = _preview_text(self.hass, merged)
            return self._show_sensors(user_input, errors, placeholders)

        return self._show_sensors(
            {CONF_REFERENCE_SENSOR: self._first_sensor},
            {},
            {
                "reference": self._first_sensor,
                "preview": "Noch keine Sensoren ausgewaehlt.",
            },
        )

    async def async_step_preview(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 3: Summe der gewaehlten Sensoren anzeigen und bestaetigen."""
        if user_input is not None:
            if user_input.get(CONF_CONFIRM, True) and self._pending_settings:
                return self.async_create_entry(
                    title=self._pending_settings[CONF_NAME],
                    data=self._pending_settings,
                )
            return self._show_sensors(
                self._pending_input,
                {},
                {"reference": self._first_sensor, "preview": self._preview},
            )

        return self.async_show_form(
            step_id="preview",
            data_schema=_preview_schema(),
            description_placeholders={"preview": self._preview},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return ErweiterterKombinationssensorOptionsFlow()


class ErweiterterKombinationssensorOptionsFlow(OptionsFlow):
    """Bearbeiten eines bestehenden Helfers (drei Schritte)."""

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

    def _exclude(self) -> list[str]:
        """Eigene Entitaet aus den Listen ausschliessen."""
        own_entity_id = self._own_entity_id()
        return [own_entity_id] if own_entity_id else []

    def _attributes(self, current: dict[str, Any]) -> tuple[Any, Any]:
        """Einheit und Sensorklasse des (neuen) ersten Sensors."""
        attributes = _sensor_attributes(self.hass, self._first_sensor)
        if attributes is not None:
            return attributes
        return (
            current.get(CONF_UNIT_OF_MEASUREMENT),
            current.get(CONF_DEVICE_CLASS),
        )

    def _filtered_defaults(
        self, current: dict[str, Any], unit: Any, device_class: Any
    ) -> dict[str, Any]:
        """Gespeicherte Sensoren, die noch zur neuen Referenz passen."""
        plus = _filter_matching(
            self.hass,
            [
                item
                for item in _as_list(current.get(CONF_SENSORS_PLUS))
                if item != self._first_sensor
            ],
            unit,
            device_class,
        )
        minus = _filter_matching(
            self.hass,
            [
                item
                for item in _as_list(current.get(CONF_SENSORS_MINUS))
                if item != self._first_sensor
            ],
            unit,
            device_class,
        )
        return {**current, CONF_SENSORS_PLUS: plus, CONF_SENSORS_MINUS: minus}

    def _show_sensors(
        self,
        defaults: dict[str, Any],
        device_class: Any,
        errors: dict[str, str],
        placeholders: dict[str, str],
    ) -> ConfigFlowResult:
        """Schritt 2 mit Vorschau-Zeile anzeigen."""
        return self.async_show_form(
            step_id="sensors",
            data_schema=_lists_schema(
                device_class, defaults, self._exclude(), self._first_sensor
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 1: Name und erster Sensor aendern."""
        current = self._current_settings()
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            name = str(user_input.get(CONF_NAME) or "").strip()
            first_sensor = str(user_input.get(CONF_FIRST_SENSOR) or "")
            attributes = _sensor_attributes(self.hass, first_sensor)
            unchanged_reference = first_sensor == str(
                current.get(CONF_REFERENCE_SENSOR) or derive_reference(current) or ""
            )

            if not name:
                errors["base"] = "name_required"
            elif attributes is None and not (
                unchanged_reference
                and (
                    current.get(CONF_UNIT_OF_MEASUREMENT) is not None
                    or current.get(CONF_DEVICE_CLASS) is not None
                )
            ):
                errors["base"] = "reference_unavailable"
                placeholders["reference"] = first_sensor
            else:
                self._name = name
                self._first_sensor = first_sensor
                return await self.async_step_sensors()

        defaults = {
            CONF_NAME: str(
                (user_input or {}).get(CONF_NAME) or current.get(CONF_NAME) or ""
            ),
            CONF_REFERENCE_SENSOR: str(
                (user_input or {}).get(CONF_FIRST_SENSOR)
                or derive_reference(current)
                or ""
            ),
        }

        return self.async_show_form(
            step_id="init",
            data_schema=_first_step_schema(defaults, self._exclude()),
            errors=errors,
            description_placeholders={
                "reference": derive_reference(current) or "—",
                **placeholders,
            },
        )

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 2: Listen gefiltert nach dem ersten Sensor."""
        current = self._current_settings()
        unit, device_class = self._attributes(current)

        if user_input is not None:
            merged = {
                **user_input,
                CONF_NAME: self._name,
                CONF_SENSORS_PLUS: [
                    self._first_sensor,
                    *_as_list(user_input.get(CONF_SENSORS_PLUS)),
                ],
            }
            settings, errors, placeholders = _build_settings(
                self.hass,
                merged,
                existing=current,
                own_entity_id=self._own_entity_id(),
            )
            if not errors:
                self._pending_settings = settings
                self._pending_input = user_input
                self._preview = _preview_text(self.hass, settings)
                return await self.async_step_preview()

            placeholders.setdefault("reference", self._first_sensor)
            placeholders["preview"] = _preview_text(self.hass, merged)
            return self._show_sensors(user_input, device_class, errors, placeholders)

        defaults = self._filtered_defaults(current, unit, device_class)
        return self._show_sensors(
            defaults,
            device_class,
            {},
            {
                "reference": self._first_sensor,
                "preview": _preview_text(self.hass, defaults),
            },
        )

    async def async_step_preview(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 3: Summe der gewaehlten Sensoren anzeigen und bestaetigen."""
        if user_input is not None:
            settings = self._pending_settings
            if user_input.get(CONF_CONFIRM, True) and settings:
                self.hass.config_entries.async_update_entry(
                    self.config_entry, title=settings[CONF_NAME]
                )
                return self.async_create_entry(title="", data=settings)
            current = self._current_settings()
            _, device_class = self._attributes(current)
            return self._show_sensors(
                self._pending_input,
                device_class,
                {},
                {"reference": self._first_sensor, "preview": self._preview},
            )

        return self.async_show_form(
            step_id="preview",
            data_schema=_preview_schema(),
            description_placeholders={"preview": self._preview},
        )
