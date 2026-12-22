"""Tests for setup, polling and recovery."""

from datetime import timedelta

import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.abus_wapploxx import async_remove_config_entry_device
from custom_components.abus_wapploxx.const import DOMAIN
from custom_components.abus_wapploxx.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from . import state_of
from .fake_device import FakeDevice

ALARM = "sensor.wapploxx_control_alarm_system"


async def test_unload_frees_the_session(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    assert device.session is not None
    assert await hass.config_entries.async_unload(loaded_entry.entry_id)
    assert device.session is None
    assert await hass.config_entries.async_setup(loaded_entry.entry_id)


async def test_stop_frees_the_session(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert device.session is None


async def test_failed_setup_frees_the_session(
    hass: HomeAssistant, entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.overrides["getPanelStatus.cgi"] = "broken"
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert device.session is None


@pytest.mark.parametrize("login_error", ["LOGIN_IP_BLOCKED", "UNAVAILABLE_BY_ADMIN"])
async def test_recovers_without_reauth(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    device: FakeDevice,
    login_error: str,
) -> None:
    device.session = None
    device.login_error = login_error
    device.block_time = "0"
    await loaded_entry.runtime_data.async_refresh()
    assert state_of(hass, ALARM) == STATE_UNAVAILABLE
    assert not hass.config_entries.flow.async_progress()

    device.login_error = None
    loaded_entry.runtime_data.client._blocked_until = 0  # noqa: SLF001
    await loaded_entry.runtime_data.async_refresh()
    assert state_of(hass, ALARM) == "disarmed"


async def test_polls(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.armed = "ON"
    async_fire_time_changed(
        hass, dt_util.utcnow() + timedelta(seconds=5), fire_all=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert state_of(hass, ALARM) == "armed"


async def test_wrong_password_starts_reauth(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.session = None
    device.login_error = "UNAUTH"
    await loaded_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH


async def test_remove_device(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(registry, loaded_entry.entry_id)
    assert len(devices) == 3

    del device.cylinders[0]
    loaded_entry.runtime_data.client._cylinder_list = None  # noqa: SLF001
    await loaded_entry.runtime_data.async_refresh()

    removable = [
        item.identifiers
        for item in devices
        if await async_remove_config_entry_device(hass, loaded_entry, item)
    ]
    assert removable == [{(DOMAIN, "00000000000000a2")}]


async def test_diagnostics(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    diagnostics = await async_get_config_entry_diagnostics(hass, loaded_entry)
    assert diagnostics == {
        "last_update_success": True,
        "last_error": "None",
        "armed": "OFF",
        "arm_permission": "OFF",
        "ready_to_arm": False,
        "options": {},
        "cylinders": [
            {"id": "2", "enabled": True, "blocked_when_armed": True, "remaining": 0},
            {"id": "4", "enabled": True, "blocked_when_armed": False, "remaining": 0},
        ],
    }
