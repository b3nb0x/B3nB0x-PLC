"""Constants for the B3nB0x-PLC integration."""
DOMAIN = "b3nb0x_plc"
CONF_BASE_TOPIC = "base_topic"
DEFAULT_BASE_TOPIC = "b3nb0x_plc"
BRIDGE_ID = "bridge"  # <base>/bridge/status is the daemon's last will


def signal_update(entry_id: str) -> str:
    return f"{DOMAIN}_{entry_id}_update"
