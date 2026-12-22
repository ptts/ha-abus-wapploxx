"""Base for all wAppLoxx entities."""

from collections.abc import Awaitable

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import CommandNotPossibleError, WAppLoxxError
from .const import DOMAIN
from .coordinator import WAppLoxxCoordinator


class WAppLoxxEntity(CoordinatorEntity[WAppLoxxCoordinator]):
    """An entity that can send commands."""

    _attr_has_entity_name = True

    async def _async_send(self, command: Awaitable[None]) -> None:
        """Run a command, explain errors and show the state the device reports."""
        try:
            await command
        except CommandNotPossibleError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=err.obstacle.value
            ) from err
        except WAppLoxxError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        finally:
            await self.coordinator.async_refresh()
