"""Errors raised by the wAppLoxx client.

Messages never contain URLs: the login URL carries the credentials.
"""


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


class DoorBlockedByAlarmError(WAppLoxxError):
    """The door must not be released while the alarm system is armed."""
