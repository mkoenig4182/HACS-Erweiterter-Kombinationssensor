"""Constants for the Erweiterter Kombinationssensor (+-) integration."""

DOMAIN = "erweiterter_kombinationssensor"
PLATFORMS = ["sensor"]

NAME = "Erweiterter Kombinationssensor (+-)"

CONF_NAME = "name"
CONF_FIRST_SENSOR = "first_sensor"
CONF_REFERENCE_SENSOR = "reference_sensor"
CONF_SENSORS_PLUS = "sensors_plus"
CONF_SENSORS_MINUS = "sensors_minus"
CONF_MIN_VALUE = "min_value"
CONF_MAX_VALUE = "max_value"
CONF_STATE_CLASS = "state_class"
CONF_OVERVIEW = "sensor_overview"
CONF_UNIT_OF_MEASUREMENT = "unit_of_measurement"
CONF_DEVICE_CLASS = "device_class"

DEFAULT_MIN_VALUE = -99999.0
DEFAULT_MAX_VALUE = 99999.0

STATE_CLASS_NONE = "none"
STATE_CLASS_TOTAL = "total"

STATE_CLASS_OPTIONS = [
    {
        "value": STATE_CLASS_TOTAL,
        "label": "total (Summe - Energie-Dashboard)",
    },
    {
        "value": "total_increasing",
        "label": "total_increasing (nur steigend)",
    },
    {
        "value": "measurement",
        "label": "measurement (Momentanwert)",
    },
    {
        "value": STATE_CLASS_NONE,
        "label": "keine (keine Langzeitstatistik)",
    },
]

CONFIG_ENTRY_VERSION = 4
