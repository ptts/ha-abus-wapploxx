"""A wAppLoxx Control for tests, with TLS and the quirks of the real device."""

import asyncio
from base64 import b64decode
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import ssl
from typing import Any
import uuid

from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

USERNAME = "homeassistant"
PASSWORD = "pässword"  # Not ASCII on purpose.


def create_server_context(directory: Path) -> ssl.SSLContext:
    """Offer only what the real device offers: TLS 1.2 with RSA key exchange."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "device.invalid")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    pem = directory / "device.pem"
    pem.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        + certificate.public_bytes(serialization.Encoding.PEM)
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.set_ciphers("AES256-GCM-SHA384")
    context.load_cert_chain(pem)
    return context


class FakeDevice:
    """State and web server of the fake device."""

    def __init__(self) -> None:
        """Start with two paired doors, one empty slot and a disarmed alarm."""
        self.host = ""
        self.session: str | None = None
        self.login_error: str | None = None
        self.block_time = ""
        self.armed = "OFF"
        self.permission = "OFF"
        self.ready_to_arm = "ON"
        self.release_time = 5
        self.command_error: str | None = None
        self.overrides: dict[str, str] = {}
        """Raw answers by endpoint, to simulate broken ones."""
        self.expire_before: str | None = None
        """Endpoint that finds the session expired, once."""
        self.hang_after: str | None = None
        """Endpoint that does its work but never answers."""
        self.requests: list[str] = []
        self.commands: list[tuple[str, str]] = []
        self.cylinders = [
            self.cylinder("2", "00000000000000a2", "Front door"),
            self.cylinder("4", "00000000000000a4", "Garage", cluster="0"),
            self.cylinder("5", "", "Empty slot"),
        ]
        # The order differs from the cylinder list on purpose.
        self.remaining = {"4": 0, "2": 0}

    @staticmethod
    def cylinder(
        slot: str, hardware_id: str, name: str, *, cluster: str = "1"
    ) -> dict[str, str]:
        """Return a cylinder as the device lists it."""
        return {
            "ID": slot,
            "Disabled": "OFF",
            "Name": name,
            "HwId": hardware_id,
            "Cluster": cluster,
        }

    def app(self) -> web.Application:
        """Return the web server."""
        app = web.Application()
        app.router.add_get("/{endpoint}", self._handle)
        return app

    async def _handle(self, request: web.Request) -> web.Response:
        endpoint = request.match_info["endpoint"]
        self.requests.append(endpoint)
        assert request.query["Source"] == "Webpage"
        assert request.query["ts"].isdecimal()

        if endpoint == "login.cgi":
            return self._login(request)
        if self.expire_before == endpoint:
            self.expire_before = None
            self.session = None
        if self.session is None or request.cookies.get("SESSION") != self.session:
            return web.Response(status=401)

        answer = self._answer(endpoint, request)
        if self.hang_after == endpoint:
            await asyncio.sleep(5)
        return web.Response(text=self.overrides.get(endpoint, answer))

    def _login(self, request: web.Request) -> web.Response:
        username = b64decode(request.query["Username"]).decode()
        password = b64decode(request.query["Password"]).decode()
        error = self.login_error
        if error is None and (username, password) != (USERNAME, PASSWORD):
            error = "UNAUTH"
        if error is None and self.session is not None:
            error = "ACCOUNT_LOGGED"
        response = web.Response(
            text=json.dumps(
                {
                    "Status": "FAIL" if error else "SUCCESS",
                    "ErrMsg": error or "",
                    "Username": request.query["Username"],
                    "Permission": "NA" if error else "USER",
                    "BlockTime": self.block_time if error else "0",
                }
            )
        )
        if error is None:
            self.session = uuid.uuid4().hex
            response.set_cookie("SESSION", self.session)
        return response

    def _answer(self, endpoint: str, request: web.Request) -> str:
        match endpoint:
            case "logout.cgi":
                self.session = None
                return ""
            case "user_smartloxx.cgi":
                return self._cylinder_page()
            case "getPanelStatus.cgi":
                return json.dumps(self.panel())
            case "setRemoteAccess.cgi":
                return self._command(request.query["LoxxId"], request.query["Action"])
            case "setPanel.cgi":
                return self._command("panel", request.query["Action"])
        raise web.HTTPNotFound

    def panel(self) -> dict[str, Any]:
        """Return the panel status."""
        return {
            "Armed": self.armed,
            "ReadyForSet": "OFF" if self.permission == "OFF" else self.ready_to_arm,
            "SetUnset": self.permission,
            "Alarmed": "UNKNOWN",
            "ArmInput": "ON",
            "AvailableHotkey": [False, False],
            "AvailableLoxx": list(self.remaining),
            "RemoteAccessTime": list(self.remaining.values()),
        }

    def _cylinder_page(self) -> str:
        cylinders = json.dumps(
            {
                "List": self.cylinders,
                "Index": 0,
                "ListCount": len(self.cylinders),
                "TotalCount": len(self.cylinders),
            },
            indent=0,
            ensure_ascii=False,
        )
        return (
            '<script language="JavaScript">\n'
            f"var gSmartloxxList={cylinders};\nvar gMaxLoxxCnt = 20;\n</script>"
        )

    def _command(self, slot: str, action: str) -> str:
        self.commands.append((slot, action))
        if self.command_error is not None:
            return json.dumps({"Status": "FAIL", "ErrMsg": self.command_error})
        if slot == "panel":
            self.armed = {"Arm": "ON", "Disarm": "OFF"}[action]
        else:
            self.remaining[slot] = self.release_time if action == "Start" else 0
        return json.dumps({"Status": "SUCCESS", "ErrMsg": ""})
