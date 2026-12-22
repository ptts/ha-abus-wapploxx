"""Raw answers of the device, exactly as they arrive.

Every endpoint answers with JSON, except the cylinder list, which is JSON embedded
in an HTML page. See docs/protocol.md for how these shapes were verified.
"""

from typing import Literal, TypedDict

type OnOff = Literal["ON", "OFF"]


class LoginPayload(TypedDict):
    """Answer of ``login.cgi``."""

    Status: Literal["SUCCESS", "FAIL"]
    ErrMsg: str
    """Empty on success, otherwise a code such as ``UNAUTH``."""
    Permission: Literal["ADMIN", "USER", "NA"]
    BlockTime: str
    """Remaining login block in seconds as text; can be empty."""


class CommandPayload(TypedDict):
    """Answer of ``setRemoteAccess.cgi`` and ``setPanel.cgi``."""

    Status: str
    """``SUCCESS`` or an error."""
    ErrMsg: str


class PanelStatusPayload(TypedDict):
    """Answer of ``getPanelStatus.cgi``."""

    Armed: Literal["ON", "OFF", "BUSY", "UNKNOWN"]
    ReadyForSet: OnOff
    """Whether this user could arm right now."""
    SetUnset: Literal["ON", "OFF", "SET_ONLY"]
    """Whether this user may arm and disarm, or only arm."""
    Alarmed: str
    """``UNKNOWN`` if the device does not know whether an alarm is active."""
    ArmInput: OnOff
    AvailableHotkey: list[bool]
    AvailableLoxx: list[str]
    """IDs of the cylinders this user may release right now."""
    RemoteAccessTime: list[int]
    """Remaining release time, at the same index as ``AvailableLoxx``."""


class CylinderPayload(TypedDict):
    """One entry of ``gSmartloxxList``."""

    ID: str
    """Slot number, used in commands."""
    Disabled: OnOff
    Name: str
    HwId: str
    """Hardware ID of the cylinder; empty if none is paired."""
    Cluster: str
    """``0`` if the door may be released while the alarm system is armed."""


class CylinderListPayload(TypedDict):
    """``gSmartloxxList`` in ``user_smartloxx.cgi``."""

    List: list[CylinderPayload]
    Index: int
    ListCount: int
    TotalCount: int
