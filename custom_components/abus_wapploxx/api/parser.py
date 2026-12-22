"""Turn raw answers into validated models."""

import json
from typing import Any, cast

from .exceptions import ProtocolError
from .models import ArmedState, ArmPermission, Cylinder, Status
from .payloads import CylinderListPayload, PanelStatusPayload

_CYLINDER_LIST_MARKER = "var gSmartloxxList="


def parse_json(text: str) -> dict[str, Any]:
    """Parse a JSON object."""
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        msg = "Expected a JSON object"
        raise ProtocolError(msg)
    return data


def parse_cylinder_list(page: str) -> CylinderListPayload:
    """Extract the cylinder list from its HTML page."""
    _, _, script = page.partition(_CYLINDER_LIST_MARKER)
    try:
        data, _ = json.JSONDecoder().raw_decode(script.lstrip())
    except ValueError:
        msg = "Cylinder list not found"
        raise ProtocolError(msg) from None
    return cast("CylinderListPayload", data)


def parse_status(cylinder_list: CylinderListPayload, panel_json: str) -> Status:
    """Combine the cylinder list and the panel status.

    Both are joined by cylinder ID, never by position: a wrong match would open the
    wrong door.
    """
    try:
        panel = cast("PanelStatusPayload", parse_json(panel_json))
        remaining = {
            cylinder_id: int(seconds)
            for cylinder_id, seconds in zip(
                panel["AvailableLoxx"], panel["RemoteAccessTime"], strict=True
            )
        }
        cylinders = [
            Cylinder(
                id=item["ID"],
                hardware_id=item["HwId"],
                name=item["Name"],
                enabled=item["Disabled"] == "OFF",
                blocked_when_armed=item["Cluster"] != "0",
                remaining=remaining.get(item["ID"]),
            )
            for item in cylinder_list["List"]
            if item["HwId"]
        ]
        status = Status(
            armed=ArmedState(panel["Armed"]),
            arm_permission=ArmPermission(panel["SetUnset"]),
            ready_to_arm=panel["ReadyForSet"] == "ON",
            cylinders={cylinder.hardware_id: cylinder for cylinder in cylinders},
        )
    except (KeyError, TypeError, ValueError) as err:
        msg = f"Unexpected status: {type(err).__name__}"
        raise ProtocolError(msg) from err

    if not (len({c.id for c in cylinders}) == len(status.cylinders) == len(cylinders)):
        msg = "Cylinder IDs are not unique"
        raise ProtocolError(msg)
    return status
