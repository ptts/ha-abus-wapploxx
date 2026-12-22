"""State of the alarm system connected to the wAppLoxx Control."""

from typing import override

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ArmedState
from .const import DOMAIN
from .coordinator import WAppLoxxConfigEntry, WAppLoxxCoordinator

PARALLEL_UPDATES = 0

_STATES: dict[ArmedState, str] = {
    ArmedState.ARMED: "armed",
    ArmedState.DISARMED: "disarmed",
    ArmedState.CHANGING: "changing",
}


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: WAppLoxxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the alarm system sensor."""
    async_add_entities([WAppLoxxAlarmSensor(entry.runtime_data)])


class WAppLoxxAlarmSensor(CoordinatorEntity[WAppLoxxCoordinator], SensorEntity):
    """Whether the alarm system is armed.

    A sensor and not an alarm control panel, because that entity always offers to
    disarm, and this integration only reads the state.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "alarm_system"
    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, coordinator: WAppLoxxCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_options = list(_STATES.values())
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_alarm_system"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)})

    @property
    @override
    def native_value(self) -> str | None:
        """Return the state, or None if the device does not know it."""
        return _STATES.get(self.coordinator.data.armed)
