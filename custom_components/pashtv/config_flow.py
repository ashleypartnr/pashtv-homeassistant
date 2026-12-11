"""Setup screen."""

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_PASSWORD, CONF_URL
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import DOMAIN, InvalidAuth, async_save

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL, default="https://pashtv.co.uk"): str,
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)


class PashTVConfigFlow(ConfigFlow, domain=DOMAIN):
    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            user_input[CONF_URL] = user_input[CONF_URL].strip().rstrip("/")
            self._async_abort_entries_match({CONF_URL: user_input[CONF_URL]})
            try:
                await async_save(self.hass, user_input, {})
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except HomeAssistantError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="Pash TV", data=user_input)
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)
