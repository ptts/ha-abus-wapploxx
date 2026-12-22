"""Tests for the ABUS wAppLoxx integration."""

from homeassistant.core import HomeAssistant


def state_of(hass: HomeAssistant, entity_id: str) -> str | None:
    """Return the state of an entity, or None if it does not exist."""
    state = hass.states.get(entity_id)
    return state.state if state else None
