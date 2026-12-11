import pytest
from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

DOMAIN = "erweiterter_kombinationssensor"


def _set(hass, entity_id, value, unit="kWh", device_class="energy"):
    hass.states.async_set(
        entity_id,
        value,
        {ATTR_UNIT_OF_MEASUREMENT: unit, ATTR_DEVICE_CLASS: device_class},
    )


def _fields(result):
    return [str(key) for key in result["data_schema"].schema]


@pytest.mark.asyncio
async def test_single_page_config_flow(hass: HomeAssistant):
    _set(hass, "sensor.ref", 10)
    _set(hass, "sensor.a", 5)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] is FlowResultType.FORM
    # Nur ein Schritt, alle Felder auf der Seite
    assert result["step_id"] == "user"
    assert result["preview"] == DOMAIN
    fields = _fields(result)
    for expected in (
        "name",
        "first_sensor",
        "sensors_plus",
        "sensors_minus",
        "min_value",
        "max_value",
        "state_class",
        "sensor_overview",
    ):
        assert expected in fields, (expected, fields)

    # Ohne Referenz abgeschickt -> Fehler, kein zweiter Screen
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Summe", "sensors_plus": ["sensor.a"]}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"]["base"] == "reference_required"

    # Unbekannter Sensor als Referenz
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Summe", "first_sensor": "sensor.weg", "sensors_plus": ["sensor.a"]},
    )
    assert result["errors"]["base"] == "reference_unavailable"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Summe",
            "first_sensor": "sensor.ref",
            "sensors_plus": ["sensor.a"],
            "sensors_minus": [],
            "min_value": -100.0,
            "max_value": 100.0,
            "state_class": "total",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Summe"
    assert result["data"]["sensors_plus"] == ["sensor.ref", "sensor.a"]


@pytest.mark.asyncio
async def test_single_page_options_flow(hass: HomeAssistant):
    _set(hass, "sensor.ref", 10)
    _set(hass, "sensor.a", 5)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Summe",
            "first_sensor": "sensor.ref",
            "sensors_plus": ["sensor.a"],
            "min_value": -100.0,
            "max_value": 100.0,
            "state_class": "total",
        },
    )
    entry = result["result"]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    assert result["preview"] == DOMAIN
    assert "sensor_overview" in _fields(result)

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "name": "Summe neu",
            "first_sensor": "sensor.ref",
            "sensors_plus": ["sensor.a"],
            "min_value": -50.0,
            "max_value": 50.0,
            "state_class": "total",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["min_value"] == -50.0


@pytest.mark.asyncio
async def test_preview_websocket(hass: HomeAssistant):
    import importlib

    preview_mod = importlib.import_module(
        "custom_components.erweiterter_kombinationssensor.preview"
    )
    _set(hass, "sensor.ref", 10)
    _set(hass, "sensor.a", 5)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )

    events = []
    conn = type(
        "Conn",
        (),
        {
            "subscriptions": {},
            "send_event": lambda s, i, p: events.append(p),
            "send_error": lambda s, i, c, m: events.append({"error": m}),
        },
    )()
    preview_mod.ws_start_preview(
        hass,
        conn,
        {
            "id": 7,
            "flow_id": result["flow_id"],
            "flow_type": "config_flow",
            "user_input": {
                "first_sensor": "sensor.ref",
                "sensors_plus": ["sensor.a"],
                "min_value": -100.0,
                "max_value": 100.0,
            },
        },
    )
    assert events[-1]["state"] == "15"
    assert "| Sensor | Wert |" in events[-1]["attributes"]["sensor_overview"]
    hass.states.async_set(
        "sensor.a", 20, {ATTR_UNIT_OF_MEASUREMENT: "kWh", ATTR_DEVICE_CLASS: "energy"}
    )
    await hass.async_block_till_done()
    assert events[-1]["state"] == "30"


@pytest.mark.asyncio
async def test_flow_results_are_json_serializable(hass: HomeAssistant):
    """Formular-Ergebnisse muessen sich wie in der HTTP-Antwort serialisieren lassen."""
    import json

    from homeassistant.helpers import config_validation as cv
    from voluptuous_serialize import convert

    def _check(result):
        assert result["data_schema"] is not None
        json.dumps(
            convert(result["data_schema"], custom_serializer=cv.custom_serializer)
        )

    _set(hass, "sensor.ref", 10)
    _set(hass, "sensor.a", 5)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    _check(result)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Summe", "first_sensor": "sensor.weg"}
    )
    assert result["type"] is FlowResultType.FORM
    _check(result)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Summe",
            "first_sensor": "sensor.ref",
            "sensors_plus": ["sensor.a"],
            "min_value": -100.0,
            "max_value": 100.0,
            "state_class": "total",
        },
    )
    entry = result["result"]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    _check(result)

    # Fehlerfall im Options-Flow: Name fehlt -> Formular mit Fehlern
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "  ", "first_sensor": "sensor.ref"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"]["base"] == "name_required"
    _check(result)


@pytest.mark.asyncio
async def test_state_class_follows_device_class(hass: HomeAssistant):
    """Leistungssensoren bekommen measurement statt total."""
    _set(hass, "sensor.pref", 500, unit="W", device_class="power")
    _set(hass, "sensor.a", 100, unit="W", device_class="power")

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Leistung",
            "first_sensor": "sensor.pref",
            "sensors_plus": ["sensor.a"],
            "min_value": -5000.0,
            "max_value": 5000.0,
            "state_class": "measurement",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["state_class"] == "measurement"
    assert result["data"]["device_class"] == "power"


@pytest.mark.asyncio
async def test_migration_fixes_state_class(hass: HomeAssistant):
    """Version 4 mit total + power wird auf Version 5 korrigiert."""
    from homeassistant.config_entries import ConfigEntry

    _set(hass, "sensor.pref", 500, unit="W", device_class="power")

    entry = ConfigEntry(
        version=4,
        minor_version=1,
        domain=DOMAIN,
        title="Leistung",
        data={
            "name": "Leistung",
            "reference_sensor": "sensor.pref",
            "sensors_plus": ["sensor.pref"],
            "sensors_minus": [],
            "min_value": -5000.0,
            "max_value": 5000.0,
            "state_class": "total",
            "unit_of_measurement": "W",
            "device_class": "power",
        },
        options={},
        source="user",
        unique_id=None,
        discovery_keys={},
        subentries_data=None,
    )
    hass.config_entries._entries[entry.entry_id] = entry

    from custom_components.erweiterter_kombinationssensor import async_migrate_entry

    assert await async_migrate_entry(hass, entry)
    assert entry.version == 5
    assert entry.data["state_class"] == "measurement"
