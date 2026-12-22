"""Config flow for the ABUS wAppLoxx integration."""

from collections.abc import Mapping
from typing import Any, override

import probatio

from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    ArmPermission,
    AuthenticationError,
    LoginBlockedError,
    LoginUnavailableError,
    WAppLoxxError,
)
from .const import CONF_ALARM_CONTROL, DEFAULT_NAME, DOMAIN, LOGGER
from .coordinator import WAppLoxxConfigEntry, create_client

_CREDENTIALS_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_USERNAME): TextSelector(
            TextSelectorConfig(autocomplete="off")
        ),
        probatio.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.PASSWORD, autocomplete="new-password"
            )
        ),
    }
)
_USER_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): TextSelector(),
        **_CREDENTIALS_SCHEMA.schema,
    }
)

_OPTIONS_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_ALARM_CONTROL, default=False): BooleanSelector()}
)


class WAppLoxxConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the address and the user of the device."""

    VERSION = 1

    @staticmethod
    @callback
    @override
    def async_get_options_flow(
        config_entry: WAppLoxxConfigEntry,
    ) -> WAppLoxxOptionsFlow:
        """Return the flow for the optional features."""
        return WAppLoxxOptionsFlow()

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up a new device."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})
            errors = await self._async_validate(user_input)
            if not errors:
                return self.async_create_entry(title=DEFAULT_NAME, data=user_input)
        return self._async_show("user", _USER_SCHEMA, user_input, errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address or the user."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})
            # The device allows one session per user, so end the running one first.
            if entry.state is ConfigEntryState.LOADED:
                await self.hass.config_entries.async_unload(entry.entry_id)
            errors = await self._async_validate(user_input)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=user_input)
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self._async_show(
            "reconfigure", _USER_SCHEMA, user_input or entry.data, errors
        )

    async def async_step_reauth(
        self,
        entry_data: Mapping[str, Any],  # noqa: ARG002
    ) -> ConfigFlowResult:
        """Start when the device rejected the credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for new credentials."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._async_validate({**entry.data, **user_input})
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )
        return self._async_show(
            "reauth_confirm", _CREDENTIALS_SCHEMA, user_input or entry.data, errors
        )

    def _async_show(
        self,
        step_id: str,
        schema: probatio.Schema,
        values: Mapping[str, Any] | None,
        errors: dict[str, str],
    ) -> ConfigFlowResult:
        """Show a form with the known values, but never the password."""
        suggested = {k: v for k, v in (values or {}).items() if k != CONF_PASSWORD}
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
        )

    async def _async_validate(self, data: Mapping[str, Any]) -> dict[str, str]:
        """Log in once and return the errors for the form."""
        client = create_client(self.hass, data)
        try:
            await client.get_status()
        except AuthenticationError:
            return {"base": "invalid_auth"}
        except LoginBlockedError:
            return {"base": "login_blocked"}
        except LoginUnavailableError as err:
            if err.reason == "UNAVAILABLE_BY_ADMIN":
                return {"base": "admin_logged_in"}
            return {"base": "user_logged_in"}
        except WAppLoxxError as err:
            LOGGER.debug("Setup failed: %s", err)
            return {"base": "cannot_connect"}
        finally:
            await client.logout()
        return {}


class WAppLoxxOptionsFlow(OptionsFlowWithReload):
    """Turn optional features on or off."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Check that the device allows what the user turns on."""
        entry: WAppLoxxConfigEntry = self.config_entry
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input[CONF_ALARM_CONTROL]:
                return self.async_create_entry(data=user_input)
            if entry.state is not ConfigEntryState.LOADED:
                errors["base"] = "cannot_connect"
            elif entry.runtime_data.data.arm_permission is ArmPermission.NONE:
                errors["base"] = "no_arm_permission"
            else:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _OPTIONS_SCHEMA, user_input or entry.options
            ),
            errors=errors,
        )
