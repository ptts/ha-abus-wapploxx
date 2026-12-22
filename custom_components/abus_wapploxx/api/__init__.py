"""Async client for the local web interface of the ABUS wAppLoxx Control.

This package does not import Home Assistant.
"""

from .client import WAppLoxxClient
from .exceptions import (
    AuthenticationError,
    CommandNotPossibleError,
    CommandRejectedError,
    CommunicationError,
    LoginBlockedError,
    LoginUnavailableError,
    Obstacle,
    ProtocolError,
    WAppLoxxError,
)
from .models import ArmedState, ArmPermission, Cylinder, Status

__all__ = [
    "ArmPermission",
    "ArmedState",
    "AuthenticationError",
    "CommandNotPossibleError",
    "CommandRejectedError",
    "CommunicationError",
    "Cylinder",
    "LoginBlockedError",
    "LoginUnavailableError",
    "Obstacle",
    "ProtocolError",
    "Status",
    "WAppLoxxClient",
    "WAppLoxxError",
]
