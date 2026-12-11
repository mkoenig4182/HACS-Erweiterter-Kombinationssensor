"""Lokaler Funktionstest ohne laufende HA-Instanz."""

import importlib
import json
import pathlib
import sys
from types import SimpleNamespace

sys.path.insert(0, "custom_components")

from homeassistant.const import ATTR_DEVICE_CLASS, ATTR_UNIT_OF_MEASUREMENT

sensor_mod = importlib.import_module("erweiterter_kombinationssensor.sensor")
flow_mod = importlib.import_module("erweiterter_kombinationssensor.config_flow")
preview_mod = importlib.import_module("erweiterter_kombinationssensor.preview")
const = importlib.import_module("erweiterter_kombinationssensor.const")


class FakeStates:
    def __init__(self, states):
        self._states = states

    def get(self, entity_id):
        return self._states.get(entity_id)


def make_hass(states):
    return SimpleNamespace(states=FakeStates(states), data={})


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
    const.CONF_SENSORS_PLUS: ["sensor.ref", "sensor.a"],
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
check("Referenz abgeleitet", e.extra_state_attributes["reference_sensor"], "sensor.ref")
check("Referenzrolle", e.extra_state_attributes["reference_role"], "plus")

# 2) Ausreisser wird nicht aufgezeichnet (0-Beitrag) + ausgewiesen
e = make_entity(base, {"sensor.ref": st(10), "sensor.a": st(99999), "sensor.b": st(3)})
check("Ausreisser 0-Beitrag", e.native_value, 7.0)
check(
    "Ausreisser gelistet", e.extra_state_attributes["excluded_entities"], ["sensor.a"]
)

# 3) Wert unter Minimum / NaN / inf
e = make_entity(base, {"sensor.ref": st(10), "sensor.a": st(-500), "sensor.b": st(3)})
check("unter Minimum ignoriert", e.native_value, 7.0)
e = make_entity(base, {"sensor.ref": st(10), "sensor.a": st("nan"), "sensor.b": st(3)})
check("NaN ignoriert", e.native_value, 7.0)
e = make_entity(base, {"sensor.ref": st(10), "sensor.a": st("inf"), "sensor.b": st(3)})
check("inf ignoriert", e.native_value, 7.0)

# 4) Einheiten-Mismatch zur Laufzeit
e = make_entity(
    base,
    {
        "sensor.ref": st(10),
        "sensor.a": st(5, unit="W", device_class="power"),
        "sensor.b": st(3),
    },
)
check("Einheitenmix ignoriert", e.native_value, 7.0)

# 5) Alle Quellen unbekannt -> unavailable, keine falsche 0
unknown = SimpleNamespace(state="unknown", attributes={})
e = make_entity(base, {"sensor.ref": unknown, "sensor.a": unknown, "sensor.b": unknown})
check("alle unknown -> Wert", e.native_value, None)
check("alle unknown -> verfuegbar", e.available, False)

# 6) Nur Minus-Sensoren: Referenz ist der erste Minus-Sensor
minus_only = dict(
    base,
    **{const.CONF_SENSORS_PLUS: [], const.CONF_SENSORS_MINUS: ["sensor.b", "sensor.c"]},
)
e = make_entity(minus_only, {"sensor.b": st(5), "sensor.c": st(2)})
check("Minus-only Wert", e.native_value, -7.0)
check("Minus-only Referenz", e.extra_state_attributes["reference_sensor"], "sensor.b")
check("Minus-only Rolle", e.extra_state_attributes["reference_role"], "minus")

# 7) Ohne Einheit keine state_class
no_unit = dict(
    base, **{const.CONF_UNIT_OF_MEASUREMENT: None, const.CONF_DEVICE_CLASS: None}
)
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
    const.CONF_SENSORS_PLUS: ["sensor.ref", "sensor.a"],
    const.CONF_SENSORS_MINUS: ["sensor.b"],
    const.CONF_MIN_VALUE: -100.0,
    const.CONF_MAX_VALUE: 100.0,
    const.CONF_STATE_CLASS: "total",
}
settings, errors, _ = flow_mod._build_settings(hass, user_input)
check("gueltig: keine Fehler", errors, {})
check(
    "gueltig: Referenz = erster Plus-Sensor",
    settings[const.CONF_REFERENCE_SENSOR],
    "sensor.ref",
)
check("gueltig: Einheit gespeichert", settings[const.CONF_UNIT_OF_MEASUREMENT], "kWh")
check("gueltig: device_class gespeichert", settings[const.CONF_DEVICE_CLASS], "energy")

# Ohne Referenzfeld: erster Plus-Sensor bestimmt die Referenz
settings, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_SENSORS_PLUS: ["sensor.a", "sensor.ref"]})
)
check("Referenz folgt Reihenfolge", settings[const.CONF_REFERENCE_SENSOR], "sensor.a")

# Minus-only: erster Minus-Sensor wird Referenz
settings, errors, _ = flow_mod._build_settings(
    hass,
    dict(
        user_input,
        **{const.CONF_SENSORS_PLUS: [], const.CONF_SENSORS_MINUS: ["sensor.b"]},
    ),
)
check("Minus-only erlaubt", errors, {})
check("Minus-only Referenz", settings[const.CONF_REFERENCE_SENSOR], "sensor.b")
check("Minus-only Plus-Liste leer", settings[const.CONF_SENSORS_PLUS], [])

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_SENSORS_PLUS: ["sensor.ref", "sensor.w"]})
)
check("Einheitenmix abgelehnt", errors.get("base"), "unit_mismatch")

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_SENSORS_MINUS: ["sensor.a"]})
)
check("Duplikat erkannt", errors.get("base"), "duplicate_sensor")

_, errors, _ = flow_mod._build_settings(
    hass,
    dict(user_input, **{const.CONF_MIN_VALUE: 100.0, const.CONF_MAX_VALUE: -100.0}),
)
check("min>=max erkannt", errors.get("base"), "min_greater_than_max")

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_NAME: "   "})
)
check("leerer Name erkannt", errors.get("base"), "name_required")

_, errors, _ = flow_mod._build_settings(
    hass,
    dict(user_input, **{const.CONF_SENSORS_PLUS: [], const.CONF_SENSORS_MINUS: []}),
)
check("kein Sensor erkannt", errors.get("base"), "no_sensors")

_, errors, _ = flow_mod._build_settings(
    hass, dict(user_input, **{const.CONF_SENSORS_PLUS: ["sensor.weg"]})
)
check("Referenz nicht verfuegbar", errors.get("base"), "reference_unavailable")

_, errors, _ = flow_mod._build_settings(hass, user_input, own_entity_id="sensor.a")
check("Selbstreferenz erkannt", errors.get("base"), "self_reference")

# Schema und Filter pruefen
first_schema = flow_mod._first_step_schema()
check(
    "Schritt 1 Felder",
    sorted(first_schema.schema),
    sorted(
        [
            flow_mod.vol.Required(const.CONF_NAME),
            flow_mod.vol.Required(const.CONF_FIRST_SENSOR),
        ]
    ),
)

lists = flow_mod._lists_schema(
    "power",
    {
        const.CONF_SENSORS_PLUS: ["sensor.a", "sensor.ref"],
        const.CONF_SENSORS_MINUS: ["sensor.b"],
        const.CONF_MIN_VALUE: "-5",
        const.CONF_MAX_VALUE: 50,
        const.CONF_STATE_CLASS: "total",
    },
    None,
    "sensor.ref",
)


def selector_config(schema, key_name):
    for key, value in schema.schema.items():
        if getattr(key, "schema", None) == key_name:
            return value.config
    raise AssertionError(key_name)


plus_cfg = selector_config(lists, const.CONF_SENSORS_PLUS)
minus_cfg = selector_config(lists, const.CONF_SENSORS_MINUS)
check("Plus-Filter Sensorklasse", plus_cfg.get("device_class"), ["power"])
check("Minus-Filter Sensorklasse", minus_cfg.get("device_class"), ["power"])
check("Erster Sensor ausgeschlossen", plus_cfg.get("exclude_entities"), ["sensor.ref"])
check("Minus schliesst ersten aus", minus_cfg.get("exclude_entities"), ["sensor.ref"])

out = lists(
    {
        const.CONF_SENSORS_PLUS: ["sensor.a"],
        const.CONF_SENSORS_MINUS: [],
        const.CONF_MIN_VALUE: "-5",
        const.CONF_MAX_VALUE: "50",
        const.CONF_STATE_CLASS: "total",
    }
)
check("Schema min_value float", out[const.CONF_MIN_VALUE], -5.0)

# --- Rechenkern und Vorschau ---
calc = importlib.import_module("erweiterter_kombinationssensor.calculation")
hass2 = make_hass(
    {
        "sensor.ref": st(10),
        "sensor.a": st(5),
        "sensor.b": st(3),
        "sensor.bad": st(99999),
        "sensor.w": st(7, unit="W", device_class="power"),
        "sensor.off": SimpleNamespace(state="unavailable", attributes={}),
    }
)
res = calc.calculate(
    hass2,
    ["sensor.ref", "sensor.a", "sensor.bad"],
    ["sensor.b"],
    -100.0,
    100.0,
    "kWh",
)
check("Rechenkern Summe", res.total, 12.0)
check("Rechenkern usable", res.usable, 3)
check("Rechenkern ausgeschlossen", res.excluded, ["sensor.bad"])
check(
    "Rechenkern Status",
    [entry.status for entry in res.entries],
    ["ok", "ok", "excluded", "ok"],
)

preview = calc.format_preview(hass2, res, "kWh")
check("Vorschau enthaelt Summe", "Summe: 12 kWh" in preview, True)
check("Vorschau enthaelt Ausschluss", "wird nicht aufgezeichnet" in preview, True)

res_unit = calc.calculate(hass2, ["sensor.ref", "sensor.w"], [], -100.0, 100.0, "kWh")
check(
    "Rechenkern Einheitenmix",
    [entry.status for entry in res_unit.entries],
    ["ok", "unit_mismatch"],
)
check("Rechenkern Einheitenmix Summe", res_unit.total, 10.0)

res_unknown = calc.calculate(hass2, ["sensor.off"], [], -100.0, 100.0, "kWh")
check("Rechenkern unknown", res_unknown.total, None)
check(
    "Vorschau ohne Wert",
    "nicht verfuegbar" in calc.format_preview(hass2, res_unknown, "kWh"),
    True,
)

check(
    "Vorschau leer",
    calc.format_preview(hass2, calc.CalculationResult(total=None), "kWh"),
    "Keine Sensoren ausgewaehlt.",
)
check("Zahlformat", calc.format_number(12.5), "12,5")

# --- Live-Vorschau ---
hass3 = make_hass(
    {
        "sensor.ref": st(10),
        "sensor.a": st(5),
        "sensor.b": st(3),
        "sensor.w": st(7, unit="W", device_class="power"),
    }
)
preview_mod.async_set_context(
    hass3,
    "flow1",
    name="Summe",
    unit="kWh",
    device_class="energy",
    reference="sensor.ref",
)
ctx = hass3.data[preview_mod.DATA_PREVIEW_CONTEXT]["flow1"]
check("Preview Kontext Name", ctx["name"], "Summe")
check("Preview Kontext Referenz", ctx["reference"], "sensor.ref")

preview = preview_mod._build_preview(
    hass3,
    ctx,
    {
        const.CONF_SENSORS_PLUS: ["sensor.a"],
        const.CONF_SENSORS_MINUS: ["sensor.b"],
        const.CONF_MIN_VALUE: -100.0,
        const.CONF_MAX_VALUE: 100.0,
    },
)
check("Preview Zustand", preview["state"], "12")
check("Preview Name", preview["attributes"]["friendly_name"], "Summe")
check("Preview Einheit", preview["attributes"][ATTR_UNIT_OF_MEASUREMENT], "kWh")
check("Preview Sensorklasse", preview["attributes"][ATTR_DEVICE_CLASS], "energy")
check("Preview ohne Fehler", "error" in preview, False)

preview = preview_mod._build_preview(
    hass3,
    ctx,
    {
        const.CONF_SENSORS_PLUS: ["sensor.a", "sensor.w"],
        const.CONF_SENSORS_MINUS: [],
        const.CONF_MIN_VALUE: -100.0,
        const.CONF_MAX_VALUE: 100.0,
    },
)
check(
    "Preview Einheitenfehler", "Einheit passt nicht" in preview.get("error", ""), True
)
check(
    "Preview Einheitenfehler nennt Sensor", "sensor.w" in preview.get("error", ""), True
)

preview = preview_mod._build_preview(
    hass3,
    ctx,
    {
        const.CONF_SENSORS_PLUS: ["sensor.a"],
        const.CONF_SENSORS_MINUS: [],
        const.CONF_MIN_VALUE: 50.0,
        const.CONF_MAX_VALUE: 10.0,
    },
)
check("Preview Grenzenfehler", "Minimum" in preview.get("error", ""), True)

preview = preview_mod._build_preview(hass3, ctx, {})
check("Preview nur Referenz", preview["state"], "10")

preview_mod.async_clear_context(hass3, "flow1")
check(
    "Preview Kontext geloescht",
    "flow1" in hass3.data[preview_mod.DATA_PREVIEW_CONTEXT],
    False,
)

calls = []
original_register = preview_mod.websocket_api.async_register_command
preview_mod.websocket_api.async_register_command = lambda hass, command: calls.append(
    command
)
try:
    fake_hass = SimpleNamespace(data={})
    preview_mod.register_preview(fake_hass)
    preview_mod.register_preview(fake_hass)
finally:
    preview_mod.websocket_api.async_register_command = original_register
check("Preview nur einmal registriert", len(calls), 1)
check("Preview Kommando registriert", calls[0] is not None, True)

check(
    "ConfigFlow hat Preview-Setup",
    isinstance(
        importlib.import_module("inspect").getattr_static(
            flow_mod.ErweiterterKombinationssensorConfigFlow, "async_setup_preview"
        ),
        staticmethod,
    ),
    True,
)
check(
    "OptionsFlow hat Preview-Setup",
    isinstance(
        importlib.import_module("inspect").getattr_static(
            flow_mod.ErweiterterKombinationssensorOptionsFlow, "async_setup_preview"
        ),
        staticmethod,
    ),
    True,
)

# --- Manifest und Repo-Struktur (Hassfest/HACS) ---
manifest_path = pathlib.Path(
    "custom_components/erweiterter_kombinationssensor/manifest.json"
)
manifest = json.loads(manifest_path.read_text())
manifest_keys = list(manifest)
sorted_keys = sorted(
    manifest_keys, key=lambda key: {"domain": "0", "name": "1"}.get(key, key)
)
check("Manifest-Keys sortiert", manifest_keys, sorted_keys)
check("Manifest domain zuerst", manifest_keys[0], "domain")
check("Manifest name zweitens", manifest_keys[1], "name")
check(
    "Manifest ohne leere Listen",
    [key for key in ("dependencies", "requirements") if key in manifest],
    [],
)

version = pathlib.Path("VERSION").read_text().strip()
check("VERSION == manifest version", manifest["version"], version)

root_icon = pathlib.Path("brand/icon.png")
check("brand/icon.png im Repo-Root", root_icon.is_file(), True)
integration_icon = pathlib.Path(
    "custom_components/erweiterter_kombinationssensor/brand/icon.png"
)
check("brand/icon.png in der Integration", integration_icon.is_file(), True)
check(
    "Icons identisch",
    root_icon.read_bytes() == integration_icon.read_bytes(),
    True,
)

workflow = pathlib.Path(".github/workflows/validate.yml").read_text()
check(
    "HACS-Action mit Token",
    "github_token: ${{ secrets.GITHUB_TOKEN }}" in workflow,
    True,
)
check("Workflow-Rechte gesetzt", "permissions:" in workflow, True)
check("checkout@v5", "actions/checkout@v5" in workflow, True)
check("setup-python@v6", "actions/setup-python@v6" in workflow, True)
check("Kein Node-20-Checkout", "actions/checkout@v4" in workflow, False)

base_dir = pathlib.Path("custom_components/erweiterter_kombinationssensor")
for name in ("strings.json", "translations/de.json", "translations/en.json"):
    data = json.loads((base_dir / name).read_text())
    check(f"{name}: kein preview-Schritt", "preview" in data["config"]["step"], False)
    check(
        f"{name}: kein preview-Platzhalter",
        "{preview}" in data["config"]["step"]["sensors"]["description"],
        False,
    )
    check(
        f"{name}: reference-Platzhalter vorhanden",
        "{reference}" in data["config"]["step"]["sensors"]["description"],
        True,
    )

flow_mod.ErweiterterKombinationssensorOptionsFlow()
print("\nErgebnis:", "ALLES OK" if all(results) else f"{results.count(False)} FEHLER")
sys.exit(0 if all(results) else 1)
