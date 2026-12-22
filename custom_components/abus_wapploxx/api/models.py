"""Validated state of the device."""

from dataclasses import dataclass
from enum import StrEnum


class ArmedState(StrEnum):
    """State of the alarm system connected to the device."""

    ARMED = "ON"
    DISARMED = "OFF"
    CHANGING = "BUSY"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True, slots=True, kw_only=True)
class Cylinder:
    """A door cylinder, or a repeater, which the device lists the same way."""

    id: str
    hardware_id: str
    name: str
    enabled: bool
    blocked_when_armed: bool
    remaining: int | None
    """Remaining release time, 0 if not released, None if the user has no access."""

    @property
    def accessible(self) -> bool:
        """Whether the user may release this cylinder right now."""
        return self.enabled and self.remaining is not None


@dataclass(frozen=True, slots=True, kw_only=True)
class Status:
    """Everything one poll returns."""

    armed: ArmedState
    cylinders: dict[str, Cylinder]
    """Paired cylinders by hardware ID."""

    def is_blocked_by_alarm(self, cylinder: Cylinder) -> bool:
        """Return whether releasing the door could trigger the armed alarm system."""
        return cylinder.blocked_when_armed and self.armed in (
            ArmedState.ARMED,
            ArmedState.CHANGING,
        )
