"""Connectivity sensor for the bridge daemon itself (driven by its MQTT last will)."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import Hub, PLCBridgeConfigEntry
from .const import signal_update


async def async_setup_entry(
    hass: HomeAssistant, entry: PLCBridgeConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([BridgeService(entry.runtime_data)])


class BridgeService(BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_has_entity_name = True
    _attr_translation_key = "bridge"
    _attr_should_poll = False

    def __init__(self, hub: Hub) -> None:
        self._hub = hub
        self._attr_unique_id = f"{hub.entry_id}_bridge"
        self._attr_device_info = hub.device_info

    @property
    def is_on(self) -> bool:
        return self._hub.bridge_online

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(
            self.hass, signal_update(self._hub.entry_id), self.async_write_ha_state
        ))
