"""Polling of the wAppLoxx Control."""

from collections.abc import Mapping
from typing import Any, override

from aiohttp import CookieJar

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    AuthenticationError,
    LoginBlockedError,
    LoginUnavailableError,
    Status,
    WAppLoxxClient,
    WAppLoxxError,
)
from .const import DOMAIN, LOGGER, LOGIN_RETRY_AFTER, SCAN_INTERVAL

type WAppLoxxConfigEntry = ConfigEntry[WAppLoxxCoordinator]


def create_client(hass: HomeAssistant, data: Mapping[str, Any]) -> WAppLoxxClient:
    """Create a client with its own cookies."""
    return WAppLoxxClient(
        async_create_clientsession(
            hass, verify_ssl=False, cookie_jar=CookieJar(unsafe=True)
        ),
        data[CONF_HOST],
        data[CONF_USERNAME],
        data[CONF_PASSWORD],
    )


class WAppLoxxCoordinator(DataUpdateCoordinator[Status]):
    """Poll the state of all doors and the alarm system."""

    config_entry: WAppLoxxConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: WAppLoxxConfigEntry, client: WAppLoxxClient
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
            always_update=False,
        )
        self.client = client

    @override
    async def _async_update_data(self) -> Status:
        try:
            return await self.client.get_status()
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except LoginBlockedError as err:
            raise UpdateFailed(str(err), retry_after=err.retry_after) from err
        except LoginUnavailableError as err:
            raise UpdateFailed(str(err), retry_after=LOGIN_RETRY_AFTER) from err
        except WAppLoxxError as err:
            raise UpdateFailed(str(err)) from err
