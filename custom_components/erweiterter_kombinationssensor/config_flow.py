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
    CONF_FIRST_SENSOR,
    CONF_MAX_VALUE,
    CONF_MIN_VALUE,
    CONF_NAME,
    CONF_OVERVIEW,
    CONF_REFERENCE_SENSOR,
    CONF_SENSORS_MINUS,
    CONF_SENSORS_PLUS,
    CONF_STATE_CLASS,
    CONF_UNIT_OF_MEASUREMENT,
    CONFIG_ENTRY_VERSION,
    DEFAULT_MAX_VALUE,
    DEFAULT_MIN_VALUE,
    DOMAIN,
    normalize_state_class,
    state_class_options,
)
from .preview import async_clear_context, async_set_context, register_preview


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


def _first_sensor_selector(
    exclude: list[str] | None = None,
) -> selector.EntitySelector:
    """Auswahl des ersten Sensors (bestimmt Sensorklasse und Einheit)."""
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


def _overview_field() -> selector.ConstantSelector:
    """Platzhalter fuer die Live-Uebersicht (wird vom Frontend gefuellt)."""
    return selector.ConstantSelector(selector.ConstantSelectorConfig(value=""))


def _form_schema(
    device_class: Any,
    defaults: dict[str, Any] | None = None,
    exclude: list[str] | None = None,
    locked_reference: str | None = None,
) -> vol.Schema:
    """Ein einziges Formular: Name, erster Sensor, Listen, Grenzen, Uebersicht.

    Der erste Sensor wird nur in ``user_input`` uebernommen; ``defaults``
    entscheidet, welcher Wert im Formular steht (der Nutzer kann ihn frei
    wechseln, die Listen filtern beim naechsten Absenden).
    """
    defaults = defaults or {}
    reference = str(defaults.get(CONF_FIRST_SENSOR) or locked_reference or "")
    excluded = [*(exclude or [])]
    if reference and reference not in excluded:
        excluded.append(reference)

    plus = [
        item for item in _as_list(defaults.get(CONF_SENSORS_PLUS)) if item != reference
    ]
    minus = [
        item for item in _as_list(defaults.get(CONF_SENSORS_MINUS)) if item != reference
    ]

    return vol.Schema(
        {
            vol.Required(
                CONF_NAME, default=str(defaults.get(CONF_NAME) or "")
            ): selector.TextSelector(),
            vol.Optional(
                CONF_FIRST_SENSOR,
                default=reference or vol.UNDEFINED,
            ): _first_sensor_selector([item for item in excluded if item != reference]),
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
                default=normalize_state_class(
                    defaults.get(CONF_STATE_CLASS), device_class
                ),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=state_class_options(device_class),
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(CONF_OVERVIEW, default=""): _overview_field(),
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
    # Das Uebersichtsfeld ist reine Anzeige (Frontend fuellt es aus der Vorschau).
    user_input = {k: v for k, v in user_input.items() if k != CONF_OVERVIEW}

    name = str(user_input.get(CONF_NAME) or existing.get(CONF_NAME) or "").strip()

    reference = str(user_input.get(CONF_FIRST_SENSOR) or "").strip()
    plus = list(dict.fromkeys(_as_list(user_input.get(CONF_SENSORS_PLUS))))
    minus = list(dict.fromkeys(_as_list(user_input.get(CONF_SENSORS_MINUS))))

    if not reference and not plus and not minus:
        return {}, {"base": "no_sensors"}, placeholders

    if not reference:
        # Ohne ersten Sensor ist keine Einheit bestimmbar.
        return {}, {"base": "reference_required"}, placeholders

    if own_entity_id and own_entity_id in (*plus, *minus):
        return {}, {"base": "self_reference"}, placeholders

    duplicates = sorted({item for item in minus if item in plus})
    if duplicates:
        return {}, {"base": "duplicate_sensor"}, {"entities": ", ".join(duplicates)}

    # Der erste Sensor steht immer vorn und taucht nur einmal auf.
    plus = [reference, *[item for item in plus if item != reference]]
    minus = [item for item in minus if item != reference and item not in plus]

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
        CONF_STATE_CLASS: normalize_state_class(
            user_input.get(CONF_STATE_CLASS), device_class
        ),
        CONF_UNIT_OF_MEASUREMENT: unit,
        CONF_DEVICE_CLASS: device_class,
    }
    return settings, {}, placeholders


class ErweiterterKombinationssensorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Erstellung des Helfers in einem einzigen Formular."""

    VERSION = CONFIG_ENTRY_VERSION

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name, erster Sensor, Listen, Grenzen und Live-Uebersicht."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        current: dict[str, Any] = {}
        data = dict(user_input or {})

        if user_input is not None:
            settings, errors, placeholders = _build_settings(self.hass, user_input)
            if not errors:
                async_clear_context(self.hass, self.flow_id)
                return self.async_create_entry(title=settings[CONF_NAME], data=settings)
            current = user_input

        return self._show_form(data, current, errors, placeholders)

    def _show_form(
        self,
        data: dict[str, Any],
        current: dict[str, Any],
        errors: dict[str, str],
        placeholders: dict[str, str],
    ) -> ConfigFlowResult:
        """Formular inkl. Live-Vorschau anzeigen."""
        # Der eingegebene Wert hat Vorrang, sonst der zuletzt bestaetigte.
        entered = data.get(CONF_FIRST_SENSOR)
        reference = str(
            entered if entered is not None else current.get(CONF_FIRST_SENSOR) or ""
        )
        attributes = _sensor_attributes(self.hass, reference)
        unit, device_class = attributes if attributes else (None, None)

        async_set_context(
            self.hass,
            self.flow_id,
            name=str(data.get(CONF_NAME) or ""),
            unit=unit,
            device_class=device_class,
            reference=reference,
        )
        placeholders.setdefault("reference", reference or "\u2014")

        return self.async_show_form(
            step_id="user",
            data_schema=_form_schema(
                device_class,
                {**current, **data, CONF_FIRST_SENSOR: reference},
                locked_reference=reference,
            ),
            errors=errors,
            description_placeholders=placeholders,
            preview=DOMAIN,
        )

    @callback
    def async_remove(self) -> None:
        """Aufraeumen, wenn der Dialog geschlossen wird."""
        async_clear_context(self.hass, self.flow_id)
        super().async_remove()

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return ErweiterterKombinationssensorOptionsFlow()

    @staticmethod
    async def async_setup_preview(hass: HomeAssistant) -> None:
        """Registriere das Websocket-Kommando fuer die Live-Vorschau."""
        register_preview(hass)


class ErweiterterKombinationssensorOptionsFlow(OptionsFlow):
    """Bearbeiten eines bestehenden Helfers in einem einzigen Formular."""

    def _current_settings(self) -> dict[str, Any]:
        """Merge stored data and options (options win)."""
        entry = self.config_entry
        settings: dict[str, Any] = dict(entry.data)
        settings.update(dict(entry.options))
        settings[CONF_NAME] = str(settings.get(CONF_NAME) or entry.title or "")
        settings[CONF_REFERENCE_SENSOR] = str(
            settings.get(CONF_REFERENCE_SENSOR) or derive_reference(settings) or ""
        )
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

    def _attributes(self, reference: str, current: dict[str, Any]) -> tuple[Any, Any]:
        """Einheit und Sensorklasse des gewaehlten ersten Sensors."""
        attributes = _sensor_attributes(self.hass, reference)
        if attributes is not None:
            return attributes
        if reference and reference == current.get(CONF_REFERENCE_SENSOR):
            return (
                current.get(CONF_UNIT_OF_MEASUREMENT),
                current.get(CONF_DEVICE_CLASS),
            )
        return (None, None)

    def _filtered_defaults(
        self, current: dict[str, Any], unit: Any, device_class: Any
    ) -> dict[str, Any]:
        """Gespeicherte Sensoren, die noch zur Referenz passen."""
        reference = str(current.get(CONF_REFERENCE_SENSOR) or "")
        plus = _filter_matching(
            self.hass,
            [
                item
                for item in _as_list(current.get(CONF_SENSORS_PLUS))
                if item != reference
            ],
            unit,
            device_class,
        )
        minus = _filter_matching(
            self.hass,
            [
                item
                for item in _as_list(current.get(CONF_SENSORS_MINUS))
                if item != reference
            ],
            unit,
            device_class,
        )
        return {**current, CONF_SENSORS_PLUS: plus, CONF_SENSORS_MINUS: minus}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name, erster Sensor, Listen, Grenzen und Live-Uebersicht."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        data = dict(user_input or {})
        current = self._current_settings()

        if user_input is not None:
            settings, errors, placeholders = _build_settings(
                self.hass,
                user_input,
                existing=current,
                own_entity_id=self._own_entity_id(),
            )
            if not errors:
                async_clear_context(self.hass, self.flow_id)
                self.hass.config_entries.async_update_entry(
                    self.config_entry, title=settings[CONF_NAME]
                )
                return self.async_create_entry(title="", data=settings)
            current = {**current, **user_input}

        entered = data.get(CONF_FIRST_SENSOR)
        reference = str(
            entered if entered is not None else current.get(CONF_REFERENCE_SENSOR) or ""
        )
        unit, device_class = self._attributes(reference, current)

        async_set_context(
            self.hass,
            self.flow_id,
            name=str(data.get(CONF_NAME) or current.get(CONF_NAME) or ""),
            unit=unit,
            device_class=device_class,
            reference=reference,
        )
        placeholders.setdefault("reference", reference or "\u2014")

        defaults = self._filtered_defaults({**current, **data}, unit, device_class)

        return self.async_show_form(
            step_id="init",
            data_schema=_form_schema(
                device_class,
                {**defaults, CONF_FIRST_SENSOR: reference},
                self._exclude(),
                locked_reference=reference,
            ),
            errors=errors,
            description_placeholders=placeholders,
            preview=DOMAIN,
        )

    @callback
    def async_remove(self) -> None:
        """Aufraeumen, wenn der Dialog geschlossen wird."""
        async_clear_context(self.hass, self.flow_id)
        super().async_remove()

    @staticmethod
    async def async_setup_preview(hass: HomeAssistant) -> None:
        """Registriere das Websocket-Kommando fuer die Live-Vorschau."""
        register_preview(hass)
