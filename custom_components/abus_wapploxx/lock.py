"""Doors of the wAppLoxx Control."""

from collections.abc import Awaitable
from typing import Any, override

from homeassistant.components.lock import LockEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import (
    DeviceInfo,
    async_get_device_id_by_identifier,
)
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Cylinder, DoorBlockedByAlarmError, WAppLoxxError
from .const import DOMAIN
from .coordinator import WAppLoxxConfigEntry, WAppLoxxCoordinator

PARALLEL_UPDATES = 0  # The client sends one request at a time.


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: WAppLoxxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a lock for every door the user may release, now and later."""
    coordinator = entry.runtime_data
    added: set[str] = set()

    @callback
    def add_new_doors() -> None:
        new = {
            hardware_id
            for hardware_id, cylinder in coordinator.data.cylinders.items()
            if cylinder.accessible
        } - added
        added.update(new)
        async_add_entities(WAppLoxxLock(coordinator, item) for item in new)

    add_new_doors()
    entry.async_on_unload(coordinator.async_add_listener(add_new_doors))


class WAppLoxxLock(CoordinatorEntity[WAppLoxxCoordinator], LockEntity):
    """A door cylinder.

    "Unlocked" means the device currently releases the cylinder, "locked" means it does
    not. The device does not know whether the door is closed or bolted.
    """

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(self, coordinator: WAppLoxxCoordinator, hardware_id: str) -> None:
        """Initialize the lock."""
        super().__init__(coordinator)
        self._hardware_id = hardware_id
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = hardware_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, hardware_id)},
            manufacturer="ABUS",
            model="wAppLoxx",
            name=coordinator.data.cylinders[hardware_id].name,
            via_device_id=async_get_device_id_by_identifier(
                coordinator.hass,
                (DOMAIN, entry_id),
                config_entry_id=entry_id,
            ),
        )

    @property
    def _cylinder(self) -> Cylinder | None:
        return self.coordinator.data.cylinders.get(self._hardware_id)

    @property
    @override
    def available(self) -> bool:
        """Return whether the user may release the door right now."""
        return (
            super().available
            and self._cylinder is not None
            and self._cylinder.accessible
        )

    @property
    @override
    def is_locked(self) -> bool | None:
        """Return whether the door is not released."""
        if self._cylinder is None or self._cylinder.remaining is None:
            return None
        return self._cylinder.remaining == 0

    @override
    async def async_unlock(self, **kwargs: Any) -> None:
        """Release the door for the time configured on the device."""
        await self._send(self.coordinator.client.release(self._hardware_id))

    @override
    async def async_lock(self, **kwargs: Any) -> None:
        """End the release early."""
        await self._send(self.coordinator.client.stop_release(self._hardware_id))

    async def _send(self, command: Awaitable[None]) -> None:
        """Run a command, then show the state the device reports."""
        try:
            await command
        except DoorBlockedByAlarmError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="blocked_by_alarm"
            ) from err
        except WAppLoxxError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        finally:
            await self.coordinator.async_refresh()
