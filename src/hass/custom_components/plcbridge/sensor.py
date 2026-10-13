"""Sensor platform: mirrors device online status from the MQTT bridge."""
from __future__ import annotations

from homeassistant.components import mqtt
from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([BridgeStatusSensor(entry)])


class BridgeStatusSensor(SensorEntity):
    """Shows the online status of configured bridge devices."""

    _attr_icon = "mdi:bridge"

    def __init__(self, entry: ConfigEntry) -> None:
        self._attr_name = f"{entry.title} Status"
        self._attr_unique_id = f"plcbridge_{entry.entry_id}_status"
        self._attr_native_value = "unknown"

    async def async_added_to_hass(self) -> None:
        await mqtt.async_subscribe(
            self.hass, "plcbridge/+/status", self._message_received, 1
        )

    async def _message_received(self, msg) -> None:
        device = msg.topic.split("/")[1]
        status = msg.payload.decode()
        self._attr_native_value = f"{device}: {status}"
        self.async_write_ha_state()
