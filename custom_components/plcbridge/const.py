"""Constants for the PLC-Bridge integration."""
DOMAIN = "plcbridge"
CONF_BASE_TOPIC = "base_topic"
DEFAULT_BASE_TOPIC = "plcbridge"
BRIDGE_ID = "bridge"  # <base>/bridge/status is the daemon's last will


def signal_update(entry_id: str) -> str:
    return f"{DOMAIN}_{entry_id}_update"
