"""Tests for the optional alarm control panel."""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.abus_wapploxx.const import CONF_ALARM_CONTROL
from homeassistant.components.alarm_control_panel.const import (
    DOMAIN as ALARM_DOMAIN,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_ALARM_ARM_AWAY,
    SERVICE_ALARM_DISARM,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError

from . import state_of
from .fake_device import FakeDevice

PANEL = "alarm_control_panel.wapploxx_control_alarm_system"


async def _set_option(
    hass: HomeAssistant, entry: MockConfigEntry, *, value: bool
) -> Any:
    flow = hass.config_entries.options
    result = await flow.async_init(entry.entry_id)
    result = await flow.async_configure(result["flow_id"], {CONF_ALARM_CONTROL: value})
    await hass.async_block_till_done()
    return result


async def _call(hass: HomeAssistant, service: str) -> None:
    await hass.services.async_call(
        ALARM_DOMAIN, service, {ATTR_ENTITY_ID: PANEL}, blocking=True
    )


async def test_turn_on_and_off(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.permission = "ON"
    await loaded_entry.runtime_data.async_refresh()
    assert state_of(hass, PANEL) is None

    result = await _set_option(hass, loaded_entry, value=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert state_of(hass, PANEL) == "disarmed"

    await _set_option(hass, loaded_entry, value=False)
    assert state_of(hass, PANEL) is None


async def test_turn_on_without_permission(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    result = await _set_option(hass, loaded_entry, value=True)
    assert result["errors"] == {"base": "no_arm_permission"}


async def test_turn_on_while_unloaded(
    hass: HomeAssistant, entry: MockConfigEntry, device: FakeDevice
) -> None:
    result = await _set_option(hass, entry, value=True)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_arm_and_disarm(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.permission = "ON"
    await loaded_entry.runtime_data.async_refresh()
    await _set_option(hass, loaded_entry, value=True)

    await _call(hass, SERVICE_ALARM_ARM_AWAY)
    assert state_of(hass, PANEL) == "armed_away"
    await _call(hass, SERVICE_ALARM_DISARM)
    assert state_of(hass, PANEL) == "disarmed"
    assert device.commands == [("panel", "Arm"), ("panel", "Disarm")]

    device.permission = "OFF"
    with pytest.raises(ServiceValidationError) as error:
        await _call(hass, SERVICE_ALARM_ARM_AWAY)
    assert error.value.translation_key == "no_arm_permission"


async def test_states(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.permission = "ON"
    await loaded_entry.runtime_data.async_refresh()
    await _set_option(hass, loaded_entry, value=True)

    for armed, state in (
        ("BUSY", "arming"),
        ("ON", "armed_away"),
        ("BUSY", "disarming"),
        ("OFF", "disarmed"),
        ("UNKNOWN", STATE_UNKNOWN),
        ("BUSY", STATE_UNKNOWN),
    ):
        device.armed = armed
        await loaded_entry.runtime_data.async_refresh()
        assert state_of(hass, PANEL) == state
