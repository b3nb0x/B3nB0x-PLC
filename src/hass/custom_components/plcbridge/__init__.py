"""PLC-Bridge Home Assistant integration.

The bridge daemon (plcbridge-core) publishes Home Assistant MQTT discovery
messages itself, so this integration mainly registers the hub entry and
starts an MQTT sensor listener for diagnostics.
"""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

_PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH]
_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up plcbridge from a config entry."""
    await hass.config_entries.async_forward_platform_setups(entry, _PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, _PLATFORMS)
