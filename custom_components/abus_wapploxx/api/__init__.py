"""Async client for the local web interface of the ABUS wAppLoxx Control.

This package does not import Home Assistant.
"""

from .client import WAppLoxxClient
from .exceptions import (
    AuthenticationError,
    CommandRejectedError,
    CommunicationError,
    DoorBlockedByAlarmError,
    LoginBlockedError,
    LoginUnavailableError,
    ProtocolError,
    WAppLoxxError,
)
from .models import ArmedState, Cylinder, Status

__all__ = [
    "ArmedState",
    "AuthenticationError",
    "CommandRejectedError",
    "CommunicationError",
    "Cylinder",
    "DoorBlockedByAlarmError",
    "LoginBlockedError",
    "LoginUnavailableError",
    "ProtocolError",
    "Status",
    "WAppLoxxClient",
    "WAppLoxxError",
]
