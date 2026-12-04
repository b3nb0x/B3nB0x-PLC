"""Summary sensor: how many PLCs are online right now."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import Hub, B3nB0xPLCConfigEntry
from .const import signal_update


async def async_setup_entry(
    hass: HomeAssistant, entry: B3nB0xPLCConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([PLCsOnline(entry.runtime_data)])


class PLCsOnline(SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "plcs_online"
    _attr_icon = "mdi:lan-connect"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_should_poll = False

    def __init__(self, hub: Hub) -> None:
        self._hub = hub
        self._attr_unique_id = f"{hub.entry_id}_plcs_online"
        self._attr_device_info = hub.device_info

    @property
    def native_value(self) -> int:
        return sum(self._hub.online.values())

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {
            "total": len(self._hub.online),
            "offline": sorted(p for p, on in self._hub.online.items() if not on),
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(
            self.hass, signal_update(self._hub.entry_id), self.async_write_ha_state
        ))
