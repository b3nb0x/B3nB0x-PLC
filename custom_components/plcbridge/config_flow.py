"""Config flow: ask only for the MQTT base topic the bridge publishes on."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME

from .const import CONF_BASE_TOPIC, DEFAULT_BASE_TOPIC, DOMAIN

DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_NAME, default="PLC-Bridge"): str,
    vol.Required(CONF_BASE_TOPIC, default=DEFAULT_BASE_TOPIC): str,
})


class PLCBridgeConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            topic = user_input[CONF_BASE_TOPIC].strip().strip("/")
            if not topic or any(c in topic for c in "+#"):
                errors[CONF_BASE_TOPIC] = "invalid_topic"
            else:
                await self.async_set_unique_id(topic)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={**user_input, CONF_BASE_TOPIC: topic},
                )
        return self.async_show_form(step_id="user", data_schema=DATA_SCHEMA, errors=errors)
