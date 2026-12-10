"""Lokaler Funktionstest ohne laufende HA-Instanz."""

import importlib
import sys
from types import SimpleNamespace

sys.path.insert(0, "custom_components")

from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_UNIT_OF_MEASUREMENT

sensor_mod = importlib.import_module("erweiterter_kombinationssensor.sensor")
flow_mod = importlib.import_module("erweiterter_kombinationssensor.config_flow")
const = importlib.import_module("erweiterter_kombinationssensor.const")


class FakeStates:
    def __init__(self, states):
        self._states = states

    def get(self, entity_id):
        return self._states.get(entity_id)


def make_hass(states):
    return SimpleNamespace(states=FakeStates(states))


def st(value, unit="kWh", device_class="energy"):
    return SimpleNamespace(
        state=str(value),
        attributes={
            ATTR_UNIT_OF_MEASUREMENT: unit,
            ATTR_DEVICE_CLASS: device_class,
        },
    )


def entry(data, options=None):
    return SimpleNamespace(
        data=data, options=options or {}, entry_id="entry1", title="Test"
    )


def make_entity(data, states):
    entity = sensor_mod.ErweiterterKombinationssensor(entry(data))
    entity.hass = make_hass(states)
    entity._update_value()
    return entity


results = []


def check(name, actual, expected):
    ok = actual == expected
    results.append(ok)
    print(f"{'OK  ' if ok else 'FAIL'} {name}: {actual!r} (erwartet {expected!r})")


base = {
    const.CONF_NAME: "Summe",
    const.CONF_REFERENCE_SENSOR: "sensor.ref",
    const.CONF_SENSORS_PLUS: ["sensor.a"],
    const.CONF_SENSORS_MINUS: ["sensor.b"],
    const.CONF_MIN_VALUE: -100.0,
    const.CONF_MAX_VALUE: 100.0,
    const.CONF_STATE_CLASS: "total",
    const.CONF_UNIT_OF_MEASUREMENT: "kWh",
    const.CONF_DEVICE_CLASS: "energy",
}

# 1) Normale Addition/Subtraktion
e = make_entity(base, {"sensor.ref": st(10), "sensor.a": st(5), "sensor.b": st(3)})
check("10+5-3", e.native_value, 12.0)
check("verfuegbar", e.available, True)
check("state_class", str(e.state_class), "total")
check("device_class", str(e.device_class), "energy")
check("unit", e.native_unit_of_measurement, "kWh")

# 2) Ausreisser wird nicht aufgezeichnet (0-Beitrag) + ausgewiesen
e = make_entity(
    base,
    {"sensor.ref": st(10), "sensor.a": st(99999), "sensor.b": st(3)},
)
check("Ausreisser 0-Beitrag", e.native_value, 7.0)
check("Ausreisser gelistet", e.extra_state_attributes["excluded_entities"], ["sensor.a"])

# 3) Wert unter Minimum
e = make_entity(
    base,
    {"sensor.ref": st(10), "sensor.a": st(-500), "sensor.b": st(3)},
)
check("unter Minimum ignoriert", e.native_value, 7.0)

# 4) NaN / inf
e = make_entity(
    base,
    {"sensor.ref": st(10), "sensor.a": st("nan"), "sensor.b": st(3)},
)
check("NaN ignoriert", e.native_value, 7.0)
e = make_entity(
    base,
    {"sensor.ref": st(10), "sensor.a": st("inf"), "sensor.b": st(3)},
)
check("inf ignoriert", e.native_value, 7.0)

# 5) Einheiten-Mismatch zur Laufzeit
e = make_entity(
    base,
    {"sensor.ref": st(10), "sensor.a": st(5, unit="W", device_class="power"), "sensor.b": st(3)},
)
check("Einheitenmix ignoriert", e.native_value, 7.0)

# 6) Alle Quellen unbekannt -> unavailable, keine falsche 0
unknown = SimpleNamespace(state="unknown", attributes={})
e = make_entity(base, {"sensor.ref": unknown, "sensor.a": unknown, "sensor.b": unknown})
check("alle unknown -> Wert", e.native_value, None)
check("alle unknown -> verfuegbar", e.available, False)

# 7) Keine Quellen
empty = dict(base, **{const.CONF_SENSORS_PLUS: [], const.CONF_SENSORS_MINUS: []})
e = make_entity(empty, {"sensor.ref": st(0)})
check("nur Referenz", e.native_value, 0.0)

# 8) Referenz ist immer in der Plus-Liste (keine Doppelzaehlung)
e = make_entity(
    dict(base, **{const.CONF_SENSORS_PLUS: ["sensor.ref", "sensor.a"]}),
    {"sensor.ref": st(10), "sensor.a": st(5), "sensor.b": st(3)},
)
check("Referenz nicht doppelt", e.native_value, 12.0)

# 9) Ohne Einheit keine state_class
no_unit = dict(base, **{const.CONF_UNIT_OF_MEASUREMENT: None, const.CONF_DEVICE_CLASS: None})
e = make_entity(no_unit, {"sensor.ref": st(1, unit=None, device_class=None)})
check("ohne Einheit keine state_class", e.state_class, None)

# --- Config-Flow-Validierung ---
states = {
    "sensor.ref": st(10),
    "sensor.a": st(5),
    "sensor.b": st(3),
    "sensor.w": st(500, unit="W", device_class="power"),
}
hass = make_hass(states)

user_input = {
    const.CONF_NAME: "Test",
    const.CONF_REFERENCE_SENSOR: "sensor.ref",
    const.CONF_SENSORS_PLUS: ["sensor.a"],
    const.CONF_SENSORS_MINUS: ["sensor.b"],
    const.CONF_MIN_VALUE: -100.0,
    const.CONF_MAX_VALUE: 100.0,
    const.CONF_STATE_CLASS: "total",
}
settings, errors, _ = flow_mod._build_settings(hass, user_input)
check("gueltig: keine Fehler", errors, {})
check("gueltig: Referenz in Plus", settings[const.CONF_SENSORS_PLUS], ["sensor.a"])
check("gueltig: Einheit gespeichert", settings[const.CONF_UNIT_OF_MEASUREMENT], "kWh")
check("gueltig: device_class gespeichert", settings[const.CONF_DEVICE_CLASS], "energy")

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_SENSORS_PLUS: ["sensor.a", "sensor.w"]})
)
check("Einheitenmix abgelehnt", errors.get("base"), "unit_mismatch")

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_SENSORS_MINUS: ["sensor.a"]})
)
check("Duplikat erkannt", errors.get("base"), "duplicate_sensor")

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_MIN_VALUE: 100.0, const.CONF_MAX_VALUE: -100.0})
)
check("min>=max erkannt", errors.get("base"), "min_greater_than_max")

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_NAME: "   "})
)
check("leerer Name erkannt", errors.get("base"), "name_required")

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_REFERENCE_SENSOR: "sensor.weg"})
)
check("Referenz fehlt erkannt", errors.get("base"), "reference_unavailable")

_, errors, _ = flow_mod._build_settings(hass, user_input, own_entity_id="sensor.ref")
check("Selbstreferenz erkannt", errors.get("base"), "self_reference")

# Options-Flow-Klasse muss ohne config_entry-Argument instanziierbar sein
flow_mod.ErweiterterKombinationssensorOptionsFlow()
print("\nErgebnis:", "ALLES OK" if all(results) else f"{results.count(False)} FEHLER")
sys.exit(0 if all(results) else 1)
