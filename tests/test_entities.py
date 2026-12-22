"""Tests for the locks and the alarm sensor."""

import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.components.lock.const import DOMAIN as LOCK_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_LOCK,
    SERVICE_UNLOCK,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from . import state_of
from .fake_device import FakeDevice

FRONT = "lock.front_door"


async def _call(hass: HomeAssistant, service: str, entity_id: str = FRONT) -> None:
    await hass.services.async_call(
        LOCK_DOMAIN, service, {ATTR_ENTITY_ID: entity_id}, blocking=True
    )


async def test_unlock_and_lock(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    assert state_of(hass, FRONT) == "locked"
    await _call(hass, SERVICE_UNLOCK)
    assert state_of(hass, FRONT) == "unlocked"
    assert state_of(hass, "lock.garage") == "locked"
    await _call(hass, SERVICE_LOCK)
    assert state_of(hass, FRONT) == "locked"
    assert device.commands == [("2", "Start"), ("2", "Stop")]


async def test_unlock_while_armed(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.armed = "ON"
    with pytest.raises(ServiceValidationError):
        await _call(hass, SERVICE_UNLOCK)
    assert device.commands == []


async def test_unlock_shows_the_state_after_a_timeout(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    device: FakeDevice,
    short_timeout: None,
) -> None:
    device.hang_after = "setRemoteAccess.cgi"
    with pytest.raises(HomeAssistantError):
        await _call(hass, SERVICE_UNLOCK)
    assert device.commands == [("2", "Start")]
    assert state_of(hass, FRONT) == "unlocked"


async def test_door_without_access(
    hass: HomeAssistant, entry: MockConfigEntry, device: FakeDevice
) -> None:
    device.remaining = {"4": 0}
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert state_of(hass, FRONT) is None

    device.remaining = {"2": 0}
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state_of(hass, FRONT) == "locked"
    assert state_of(hass, "lock.garage") == STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("armed", "state"),
    [
        ("ON", "armed"),
        ("OFF", "disarmed"),
        ("BUSY", "changing"),
        ("UNKNOWN", STATE_UNKNOWN),
    ],
)
async def test_alarm_sensor(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    device: FakeDevice,
    armed: str,
    state: str,
) -> None:
    device.armed = armed
    await loaded_entry.runtime_data.async_refresh()
    assert state_of(hass, "sensor.wapploxx_control_alarm_system") == state


async def test_unique_ids(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeDevice
) -> None:
    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, loaded_entry.entry_id)
    assert {entry.unique_id for entry in entries} == {
        "00000000000000a2",
        "00000000000000a4",
        f"{loaded_entry.entry_id}_alarm_system",
    }
