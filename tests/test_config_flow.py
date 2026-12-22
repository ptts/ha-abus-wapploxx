"""Tests for the config flow."""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.abus_wapploxx.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .fake_device import PASSWORD, USERNAME, FakeDevice


@pytest.fixture
def user_input(device: FakeDevice) -> dict[str, Any]:
    return {
        CONF_HOST: device.host,
        CONF_USERNAME: USERNAME,
        CONF_PASSWORD: PASSWORD,
    }


async def test_user(
    hass: HomeAssistant,
    device: FakeDevice,
    user_input: dict[str, Any],
) -> None:
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await flow.async_configure(result["flow_id"], user_input)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == user_input
    await hass.async_block_till_done()
    assert result["result"].state is ConfigEntryState.LOADED


@pytest.mark.parametrize(
    ("login_error", "form_error"),
    [
        ("UNAUTH", "invalid_auth"),
        ("LOGIN_IP_BLOCKED", "login_blocked"),
        ("UNAVAILABLE_BY_ADMIN", "admin_logged_in"),
        ("ACCOUNT_LOGGED", "user_logged_in"),
    ],
)
async def test_login_errors(
    hass: HomeAssistant,
    device: FakeDevice,
    user_input: dict[str, Any],
    login_error: str,
    form_error: str,
) -> None:
    device.login_error = login_error
    flow = hass.config_entries.flow
    result = await flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=user_input
    )
    assert result["errors"] == {"base": form_error}

    device.login_error = None
    result = await flow.async_configure(result["flow_id"], user_input)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_cannot_connect(hass: HomeAssistant, user_input: dict[str, Any]) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
        data={**user_input, CONF_HOST: "127.0.0.1:1"},
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_already_configured(
    hass: HomeAssistant, entry: MockConfigEntry, user_input: dict[str, Any]
) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data=user_input
    )
    assert result["reason"] == "already_configured"


async def test_reauth(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.session = None
    device.login_error = "UNAUTH"
    await loaded_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    (progress,) = hass.config_entries.flow.async_progress()
    credentials = {CONF_USERNAME: USERNAME, CONF_PASSWORD: PASSWORD}

    flow = hass.config_entries.flow
    result = await flow.async_configure(progress["flow_id"], credentials)
    assert result["errors"] == {"base": "invalid_auth"}

    device.login_error = None
    result = await flow.async_configure(progress["flow_id"], credentials)
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert loaded_entry.state is ConfigEntryState.LOADED


async def test_reconfigure(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    device: FakeDevice,
    user_input: dict[str, Any],
) -> None:
    flow = hass.config_entries.flow
    result = await loaded_entry.start_reconfigure_flow(hass)
    result = await flow.async_configure(
        result["flow_id"], {**user_input, CONF_HOST: "127.0.0.1:1"}
    )
    assert result["errors"] == {"base": "cannot_connect"}
    await hass.async_block_till_done()
    assert loaded_entry.state is ConfigEntryState.LOADED  # With the old settings.

    result = await flow.async_configure(result["flow_id"], user_input)
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert loaded_entry.state is ConfigEntryState.LOADED
