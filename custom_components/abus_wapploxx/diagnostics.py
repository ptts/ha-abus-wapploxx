"""Diagnostics without names, addresses or credentials."""

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import WAppLoxxConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001
    entry: WAppLoxxConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    private = {"name", "hardware_id"}
    return {
        "last_update_success": coordinator.last_update_success,
        "last_error": str(coordinator.last_exception),
        "armed": coordinator.data.armed,
        "arm_permission": coordinator.data.arm_permission,
        "ready_to_arm": coordinator.data.ready_to_arm,
        "options": dict(entry.options),
        "cylinders": [
            {k: v for k, v in asdict(cylinder).items() if k not in private}
            for cylinder in coordinator.data.cylinders.values()
        ],
    }
