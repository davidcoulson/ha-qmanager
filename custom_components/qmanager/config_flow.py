"""Config flow for QManager."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers import selector

from .api import (
    QManagerAuthError,
    QManagerClient,
    QManagerConnectionError,
    QManagerRateLimitedError,
    create_session,
)
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .coordinator import QManagerConfigEntry, dig


def _clean_host(value: str) -> str:
    """Accept 192.168.225.1, 192.168.225.1:8443 or a pasted URL; return host[:port]."""
    host = value.strip().removeprefix("https://").removeprefix("http://")
    return host.split("/", 1)[0]


# Mask the password in the UI; never pre-fill it with the stored one.
_PASSWORD_SELECTOR = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)


class QManagerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for QManager."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: QManagerConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return QManagerOptionsFlow()

    async def _validate(self, host: str, password: str, verify_ssl: bool) -> tuple[str | None, str]:
        """Log in and read the status. Returns (error key or None, device id)."""
        session = create_session(self.hass, verify_ssl)
        try:
            status = await QManagerClient(session, host, password).status()
        except QManagerAuthError:
            return "invalid_auth", ""
        except QManagerRateLimitedError:
            return "rate_limited", ""
        except QManagerConnectionError:
            return "cannot_connect", ""
        finally:
            await session.close()
        imei = dig(status, "device", "imei")
        return None, imei if isinstance(imei, str) and imei else host

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the modem's address and password."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = _clean_host(user_input[CONF_HOST])
            error, device_id = await self._validate(
                host, user_input[CONF_PASSWORD], user_input[CONF_VERIFY_SSL]
            )
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(
                    title="QManager modem", data={**user_input, CONF_HOST: host}
                )

        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "192.168.225.1")): str,
                vol.Required(CONF_PASSWORD): _PASSWORD_SELECTOR,
                vol.Required(
                    CONF_VERIFY_SSL,
                    default=defaults.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
                ): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Start re-authentication after the password was rejected."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new password."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            error, _ = await self._validate(
                entry.data[CONF_HOST],
                user_input[CONF_PASSWORD],
                entry.data[CONF_VERIFY_SSL],
            )
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): _PASSWORD_SELECTOR}),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address, password or certificate setting."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            host = _clean_host(user_input[CONF_HOST])
            error, _ = await self._validate(
                host, user_input[CONF_PASSWORD], user_input[CONF_VERIFY_SSL]
            )
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={**user_input, CONF_HOST: host}
                )
        current = user_input or entry.data
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=current[CONF_HOST]): str,
                vol.Required(CONF_PASSWORD): _PASSWORD_SELECTOR,
                vol.Required(CONF_VERIFY_SSL, default=current[CONF_VERIFY_SSL]): bool,
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)


class QManagerOptionsFlow(OptionsFlow):
    """Handle QManager options."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                    int, vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
