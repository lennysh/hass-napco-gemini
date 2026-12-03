"""Config flow for Napco Gemini (iSee keypad)."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_HOST,
    CONF_KEYPAD_MODEL,
    CONF_PORT,
    DEFAULT_KEYPAD_MODEL,
    DEFAULT_PORT,
    DOMAIN,
)
from .napco_keypad import KEYPAD_MODELS, NapcoKeypad


async def _test_connection(hass, host: str, port: int) -> bool:
    """Return True if we can read status from the gateway."""
    def _try() -> bool:
        kp = NapcoKeypad(host, port, timeout=4.0)
        try:
            kp.connect()
            kp.get_status(settle=2.0)
            return True
        finally:
            kp.close()
    return await hass.async_add_executor_job(_try)


class NapcoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Napco Gemini."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST]
            port = user_input[CONF_PORT]
            await self.async_set_unique_id(f"{host}:{port}")
            self._abort_if_unique_id_configured()
            try:
                ok = await _test_connection(self.hass, host, port)
            except Exception:  # noqa: BLE001
                ok = False
            if ok:
                return self.async_create_entry(
                    title=f"Napco Gemini ({host})", data=user_input
                )
            errors["base"] = "cannot_connect"

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): cv.string,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): cv.port,
                vol.Required(
                    CONF_KEYPAD_MODEL, default=DEFAULT_KEYPAD_MODEL
                ): vol.In(sorted(KEYPAD_MODELS)),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
