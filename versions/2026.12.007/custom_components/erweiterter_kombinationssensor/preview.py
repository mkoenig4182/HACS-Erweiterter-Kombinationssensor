"""Live-Vorschau fuer Config- und Options-Flow.

Die Vorschau wird vom Frontend ueber das Websocket-Kommando
``<domain>/start_preview`` abonniert (siehe ``preview`` in ``async_show_form``).
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

from .calculation import STATUS_UNIT_MISMATCH, calculate, format_overview
from .const import (
    CONF_MAX_VALUE,
    CONF_MIN_VALUE,
    CONF_SENSORS_MINUS,
    CONF_SENSORS_PLUS,
    DEFAULT_MAX_VALUE,
    DEFAULT_MIN_VALUE,
    DOMAIN,
)

DATA_PREVIEW = f"{DOMAIN}_preview"
DATA_PREVIEW_CONTEXT = f"{DOMAIN}_preview_context"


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


@callback
def async_set_context(
    hass: HomeAssistant,
    flow_id: str,
    *,
    name: str,
    unit: Any,
    device_class: Any,
    reference: str,
) -> None:
    """Merke die Eckdaten des laufenden Flows fuer die Vorschau."""
    hass.data.setdefault(DATA_PREVIEW_CONTEXT, {})[flow_id] = {
        "name": name,
        "unit": unit,
        "device_class": device_class,
        "reference": reference,
    }


@callback
def async_clear_context(hass: HomeAssistant, flow_id: str) -> None:
    """Vergiss die Eckdaten eines beendeten Flows."""
    contexts: dict[str, dict[str, Any]] = hass.data.get(DATA_PREVIEW_CONTEXT, {})
    contexts.pop(flow_id, None)


def _unit_of(hass: HomeAssistant, entity_id: str) -> Any:
    """Einheit eines Sensors (None, wenn nicht ermittelbar)."""
    state = hass.states.get(entity_id) if entity_id else None
    if state is None:
        return None
    return state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)


def _state_text(value: float | None) -> str:
    """Zustand als Zahl (Punkt als Dezimaltrenner, max. 4 Nachkommastellen)."""
    if value is None:
        return STATE_UNAVAILABLE
    return f"{round(value, 4):.4f}".rstrip("0").rstrip(".")


@callback
def _build_preview(
    hass: HomeAssistant, context: dict[str, Any], user_input: dict[str, Any]
) -> dict[str, Any]:
    """Erzeuge die Vorschau fuer die aktuellen Formulardaten."""
    # Der im Formular gewaehlte erste Sensor hat Vorrang; sonst der Kontext.
    reference = str(user_input.get("first_sensor") or context.get("reference") or "")
    plus = list(
        dict.fromkeys(
            [reference, *_as_list(user_input.get(CONF_SENSORS_PLUS))]
            if reference
            else _as_list(user_input.get(CONF_SENSORS_PLUS))
        )
    )
    minus = [
        item
        for item in dict.fromkeys(_as_list(user_input.get(CONF_SENSORS_MINUS)))
        if item not in plus
    ]

    unit = _unit_of(hass, reference) or context.get("unit")
    min_value = _as_float(user_input.get(CONF_MIN_VALUE), DEFAULT_MIN_VALUE)
    max_value = _as_float(user_input.get(CONF_MAX_VALUE), DEFAULT_MAX_VALUE)

    if min_value >= max_value:
        return {
            "error": (
                f"Das Minimum ({min_value:g}) ist nicht kleiner als das "
                f"Maximum ({max_value:g})."
            )
        }

    result = calculate(hass, plus, minus, min_value, max_value, unit)

    mismatched = [
        entry.entity_id
        for entry in result.entries
        if entry.status == STATUS_UNIT_MISMATCH
    ]
    if mismatched:
        suffix = f" ({unit})" if unit else ""
        return {
            "error": (
                f"Einheit passt nicht zu {suffix or 'der Referenz'}: "
                f"{', '.join(mismatched)}"
            )
        }

    attributes: dict[str, Any] = {
        "friendly_name": str(context.get("name") or ""),
        "excluded_entities": result.excluded,
    }
    if unit:
        attributes[ATTR_UNIT_OF_MEASUREMENT] = unit
    if context.get("device_class"):
        attributes[ATTR_DEVICE_CLASS] = context["device_class"]

    attributes["sensor_overview"] = format_overview(hass, result, unit)

    return {
        "state": _state_text(0.0 if not result.entries else result.total),
        "attributes": attributes,
    }


@callback
def register_preview(hass: HomeAssistant) -> None:
    """Registriere das Vorschau-Kommando (idempotent)."""
    if hass.data.get(DATA_PREVIEW):
        return
    websocket_api.async_register_command(hass, ws_start_preview)
    hass.data[DATA_PREVIEW] = True


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/start_preview",
        vol.Required("flow_id"): str,
        vol.Required("flow_type"): vol.In(["config_flow", "options_flow"]),
        vol.Required("user_input"): dict,
    }
)
@websocket_api.async_response
async def ws_start_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Abonniere die Live-Vorschau der Summe."""
    context = hass.data.get(DATA_PREVIEW_CONTEXT, {}).get(msg["flow_id"])
    if context is None:
        connection.send_error(
            msg["id"], "not_found", "Keine Vorschau fuer diesen Dialog verfuegbar."
        )
        return

    user_input: dict[str, Any] = msg["user_input"]
    entities = list(
        dict.fromkeys(
            [
                *(_as_list(user_input.get(CONF_SENSORS_PLUS))),
                *(_as_list(user_input.get(CONF_SENSORS_MINUS))),
            ]
        )
    )

    def _send(_event: Any = None) -> None:
        connection.send_event(msg["id"], _build_preview(hass, context, user_input))

    remove_listener: CALLBACK_TYPE | None = None
    if entities:
        remove_listener = async_track_state_change_event(hass, entities, _send)

    @callback
    def _unsubscribe() -> None:
        if remove_listener is not None:
            remove_listener()

    _send()
    connection.subscriptions[msg["id"]] = _unsubscribe
