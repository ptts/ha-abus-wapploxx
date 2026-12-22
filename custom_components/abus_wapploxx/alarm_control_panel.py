"""Optional control of the alarm system connected to the wAppLoxx Control."""

from typing import override

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import ArmedState
from .const import CONF_ALARM_CONTROL, DOMAIN
from .coordinator import WAppLoxxConfigEntry, WAppLoxxCoordinator
from .entity import WAppLoxxEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WAppLoxxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the control panel if the user turned it on, otherwise remove it."""
    panel = WAppLoxxAlarmControlPanel(entry.runtime_data)
    if entry.options.get(CONF_ALARM_CONTROL):
        async_add_entities([panel])
        return
    registry = er.async_get(hass)
    if entity_id := registry.async_get_entity_id(
        Platform.ALARM_CONTROL_PANEL, DOMAIN, str(panel.unique_id)
    ):
        registry.async_remove(entity_id)


class WAppLoxxAlarmControlPanel(WAppLoxxEntity, AlarmControlPanelEntity):
    """Arm and disarm the alarm system.

    The device knows only one way to arm, which matches "armed away".
    """

    _attr_translation_key = "alarm_system"
    _attr_alarm_state: AlarmControlPanelState | None = None
    _attr_code_arm_required = False
    _attr_supported_features = AlarmControlPanelEntityFeature.ARM_AWAY

    def __init__(self, coordinator: WAppLoxxCoordinator) -> None:
        """Initialize the control panel."""
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_alarm_control"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry_id)})
        self._update_state()

    @callback
    def _update_state(self) -> None:
        """Translate the state; while it changes, the last one tells the direction."""
        match self.coordinator.data.armed:
            case ArmedState.ARMED:
                self._attr_alarm_state = AlarmControlPanelState.ARMED_AWAY
            case ArmedState.DISARMED:
                self._attr_alarm_state = AlarmControlPanelState.DISARMED
            case ArmedState.CHANGING:
                if self._attr_alarm_state is AlarmControlPanelState.DISARMED:
                    self._attr_alarm_state = AlarmControlPanelState.ARMING
                elif self._attr_alarm_state is AlarmControlPanelState.ARMED_AWAY:
                    self._attr_alarm_state = AlarmControlPanelState.DISARMING
            case ArmedState.UNKNOWN:
                self._attr_alarm_state = None

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        self._update_state()
        super()._handle_coordinator_update()

    @override
    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        """Arm the alarm system."""
        await self._async_send(self.coordinator.client.arm())

    @override
    async def async_alarm_disarm(self, code: str | None = None) -> None:
        """Disarm the alarm system."""
        await self._async_send(self.coordinator.client.disarm())
