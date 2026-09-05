"""Constants for the SolarEdge to PVOutput integration."""

DOMAIN = "solaredge2pvoutput"

# --- config entry data (set once during setup) ---
CONF_NAME = "name"
CONF_ENTITY_POWER = "entity_power"
CONF_ENTITY_ENERGY_TOTAL = "entity_energy_total"
CONF_ENTITY_TEMPERATURE = "entity_temperature"
CONF_ENTITY_VOLTAGE = "entity_voltage"
CONF_ENTITY_STATUS = "entity_status"
CONF_API_KEY = "api_key"
CONF_SYSTEM_ID = "system_id"

# --- config entry options (changeable later) ---
CONF_INTERVAL = "interval_seconds"
CONF_INCLUDE_TEMPERATURE = "include_temperature"
CONF_INCLUDE_VOLTAGE = "include_voltage"
CONF_SKIP_STATUSES = "skip_statuses"
CONF_DRY_RUN = "dry_run"

DEFAULT_INTERVAL = 300  # PVOutput erlaubt ohne Donation-Account minimal 300s
MIN_INTERVAL = 60
DEFAULT_INCLUDE_TEMPERATURE = True
DEFAULT_INCLUDE_VOLTAGE = True
DEFAULT_SKIP_STATUSES = "Sleeping"
DEFAULT_DRY_RUN = False

PVOUTPUT_URL = "https://pvoutput.org/service/r2/addstatus.jsp"
PVOUTPUT_TIMEOUT = 15

# SunSpec/SolarEdge Inverter-Status-Codes (Modbus-Register "status")
INVERTER_STATUS_LABELS = {
    1: "Off",
    2: "Sleeping",
    3: "Starting",
    4: "Producing",
    5: "Producing (Throttled)",
    6: "Shutting Down",
    7: "Fault",
    8: "Standby",
}

STATE_OK = "ok"
STATE_SKIPPED = "skipped"
STATE_DRY_RUN = "dry_run"
