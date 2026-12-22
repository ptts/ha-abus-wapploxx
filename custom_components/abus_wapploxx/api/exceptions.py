"""Errors raised by the wAppLoxx client.

Messages never contain URLs: the login URL carries the credentials.
"""

from enum import StrEnum


class WAppLoxxError(Exception):
    """Base class for all client errors."""


class CommunicationError(WAppLoxxError):
    """The device could not be reached or did not answer in time."""


class ProtocolError(WAppLoxxError):
    """The device sent an answer this client does not understand."""


class AuthenticationError(WAppLoxxError):
    """The device rejected the username or password."""


class LoginUnavailableError(WAppLoxxError):
    """The device refuses the login for now, although the credentials may be right."""

    def __init__(self, reason: str) -> None:
        """Store the error code of the device, such as ACCOUNT_LOGGED."""
        super().__init__(f"Login currently not possible: {reason}")
        self.reason = reason


class LoginBlockedError(WAppLoxxError):
    """The device blocks logins after too many failed attempts."""

    def __init__(self, retry_after: float) -> None:
        """Store the number of seconds until the next login is allowed."""
        super().__init__(f"Login blocked for {retry_after:.0f} seconds")
        self.retry_after = retry_after


class CommandRejectedError(WAppLoxxError):
    """The device answered a command with an error."""


class Obstacle(StrEnum):
    """Reasons not to send a command to the device."""

    NO_DOOR_ACCESS = "no_door_access"
    DOOR_BLOCKED_BY_ALARM = "door_blocked_by_alarm"
    NO_ARM_PERMISSION = "no_arm_permission"
    NO_DISARM_PERMISSION = "no_disarm_permission"
    NOT_READY_TO_ARM = "not_ready_to_arm"
    ALARM_STATE_UNCLEAR = "alarm_state_unclear"


class CommandNotPossibleError(WAppLoxxError):
    """The client did not send a command, because the device would not allow it."""

    def __init__(self, obstacle: Obstacle) -> None:
        """Store the reason."""
        super().__init__(f"Command not possible: {obstacle}")
        self.obstacle = obstacle
