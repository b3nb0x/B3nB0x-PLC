"""Config flow: the integration just monitors MQTT discovery from the bridge."""
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import config_validation as cv

DATA_SCHEMA = vol.Schema({
    vol.Required("name", default="PLC Bridge"): str,
})


class PLCBridgeConfigFlow(config_entries.ConfigFlow, domain="plcbridge"):
    """Handle the plcbridge config flow."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=DATA_SCHEMA)
        return self.async_create_entry(title=user_input["name"], data=user_input)

    async def async_step_import(self, user_input=None):
        return await self.async_step_user(user_input)
