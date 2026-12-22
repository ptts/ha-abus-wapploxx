"""The ABUS wAppLoxx integration."""

from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DEFAULT_NAME, DOMAIN
from .coordinator import WAppLoxxConfigEntry, WAppLoxxCoordinator, create_client

PLATFORMS = [Platform.ALARM_CONTROL_PANEL, Platform.LOCK, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: WAppLoxxConfigEntry) -> bool:
    """Set up a wAppLoxx Control from a config entry."""
    client = create_client(hass, entry.data)
    coordinator = WAppLoxxCoordinator(hass, entry, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        # The retry uses a new client, which the device would refuse otherwise.
        await client.logout()
        raise
    entry.runtime_data = coordinator

    async def logout(_: Event) -> None:
        await client.logout()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, logout))

    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        manufacturer="ABUS",
        model="wAppLoxx Control",
        name=DEFAULT_NAME,
        configuration_url=client.base_url,
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WAppLoxxConfigEntry) -> bool:
    """Unload a config entry and free the session on the device."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.client.logout()
    return unloaded


async def async_remove_config_entry_device(
    hass: HomeAssistant,  # noqa: ARG001
    entry: WAppLoxxConfigEntry,
    device: dr.DeviceEntry,
) -> bool:
    """Allow deleting cylinders that no longer exist on the device."""
    known = {entry.entry_id, *entry.runtime_data.data.cylinders}
    return not any(
        domain == DOMAIN and identifier in known
        for domain, identifier in device.identifiers
    )
