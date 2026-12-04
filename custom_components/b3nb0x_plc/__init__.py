"""B3nB0x-PLC for Home Assistant.

The bridge daemon (b3nb0x-plc-core) creates the PLC entities itself via MQTT
discovery, including a "Verbindung" sensor per PLC. This integration adds the
overview on top: is the bridge daemon running, and how many PLCs are online.
"""
from __future__ import annotations

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import BRIDGE_ID, CONF_BASE_TOPIC, DEFAULT_BASE_TOPIC, DOMAIN, signal_update

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

type B3nB0xPLCConfigEntry = ConfigEntry[Hub]


class Hub:
    """Tracks the online state of every PLC the bridge reports."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry_id = entry.entry_id
        self.base_topic = entry.data.get(CONF_BASE_TOPIC, DEFAULT_BASE_TOPIC)
        self.bridge_online = False
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="B3nB0x-PLC",
            model="MQTT-Bridge",
        )
        self._plc_online: dict[str, bool] = {}

    @property
    def online(self) -> dict[str, bool]:
        """PLC id -> reachable; everything counts as offline while the daemon is gone."""
        return {p: on and self.bridge_online for p, on in self._plc_online.items()}

    @callback
    def on_status(self, msg: mqtt.ReceiveMessage) -> None:
        plc = msg.topic.split("/")[-2]
        if plc == BRIDGE_ID:  # daemon's own last-will topic
            self.bridge_online = msg.payload == "online"
        elif not msg.payload:  # retained message cleared -> PLC removed from config
            self._plc_online.pop(plc, None)
        else:
            self._plc_online[plc] = msg.payload == "online"
        async_dispatcher_send(self.hass, signal_update(self.entry_id))


async def async_setup_entry(hass: HomeAssistant, entry: B3nB0xPLCConfigEntry) -> bool:
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady("MQTT ist nicht verfügbar")
    entry.runtime_data = hub = Hub(hass, entry)
    # platforms first, so their entities are listening when retained messages arrive
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(await mqtt.async_subscribe(
        hass, f"{hub.base_topic}/+/status", hub.on_status, 1
    ))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: B3nB0xPLCConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
