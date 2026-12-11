"""Formularschema muss serialisierbar sein - sonst HTTP 500 im Frontend."""

import json

import pytest
import voluptuous as vol
from homeassistant.helpers import config_validation as cv
from voluptuous_serialize import convert

from custom_components.erweiterter_kombinationssensor import config_flow


def _serialize(schema):
    """Schema wie HA in der HTTP-Antwort serialisieren."""
    return json.dumps(convert(schema, custom_serializer=cv.custom_serializer))


def test_empty_form_serializes():
    """Frisches Formular (ohne Eingaben) muss serialisierbar sein."""
    assert _serialize(config_flow._form_schema(None, None, None, ""))


def test_filled_form_serializes():
    """Ausgefuelltes Formular inkl. Ausschluessen muss serialisierbar sein."""
    schema = config_flow._form_schema(
        "energy",
        {
            config_flow.CONF_NAME: "Summe",
            config_flow.CONF_FIRST_SENSOR: "sensor.ref",
            config_flow.CONF_SENSORS_PLUS: ["sensor.a"],
            config_flow.CONF_SENSORS_MINUS: ["sensor.b"],
            config_flow.CONF_MIN_VALUE: -100.0,
            config_flow.CONF_MAX_VALUE: 100.0,
            config_flow.CONF_STATE_CLASS: "total",
        },
        ["sensor.own"],
        "sensor.ref",
    )
    assert _serialize(schema)


@pytest.mark.parametrize("device_class", [None, "energy", "power"])
def test_form_serializes_per_device_class(device_class):
    """Serialisierung unabhaengig von der Sensorklasse."""
    assert _serialize(config_flow._form_schema(device_class, None, None, ""))


def test_no_composite_validators():
    """Keine vol.Any/vol.Equal um Selectoren - die sind nicht serialisierbar."""
    schema = config_flow._form_schema("energy", None, None, "sensor.ref")
    for value in schema.schema.values():
        assert not isinstance(value, (vol.Any, vol.All, vol.Equal)), value
