"""Client that keeps one session with the device."""

import asyncio
from base64 import b64encode
from contextlib import suppress
from http import HTTPStatus
import time
from typing import cast

import aiohttp

from .exceptions import (
    AuthenticationError,
    CommandNotPossibleError,
    CommandRejectedError,
    CommunicationError,
    LoginBlockedError,
    LoginUnavailableError,
    Obstacle,
    ProtocolError,
)
from .models import ArmedState, ArmPermission, Cylinder, Status
from .parser import parse_cylinder_list, parse_json, parse_status
from .payloads import CommandPayload, CylinderListPayload, LoginPayload
from .tls import create_ssl_context

_TIMEOUT = aiohttp.ClientTimeout(total=10)
_DEFAULT_BLOCK_TIME = 60
_CYLINDER_LIST_MAX_AGE = 60


class _SessionExpiredError(Exception):
    """The device no longer accepts the session cookie."""


class WAppLoxxClient:
    """Talk to one device as one user.

    The device allows one session per user and ends it after ten minutes, unless the
    cylinder list is loaded. The client sends one request at a time and logs in again
    when needed.

    The aiohttp session must have its own cookie jar that accepts IP addresses.
    """

    def __init__(
        self, session: aiohttp.ClientSession, host: str, username: str, password: str
    ) -> None:
        """Prepare the client without connecting."""
        self._session = session
        self.base_url = f"https://{host}"
        self._credentials = {
            "Username": b64encode(username.encode()).decode(),
            "Password": b64encode(password.encode()).decode(),
        }
        self._ssl = create_ssl_context()
        self._lock = asyncio.Lock()
        self._logged_in = False
        self._cylinder_list: CylinderListPayload | None = None
        self._cylinder_list_expires = 0.0
        self._credentials_rejected = False
        self._blocked_until = 0.0

    async def get_status(self) -> Status:
        """Read the cylinders and the state of the alarm system."""
        async with self._lock:
            return await self._get_status()

    async def release(self, hardware_id: str) -> None:
        """Release a door for the time configured on the device."""
        async with self._lock:
            # Read first: the alarm system may have been armed since the last poll.
            status = await self._get_status()
            cylinder = self._find(status, hardware_id)
            if status.is_blocked_by_alarm(cylinder):
                raise CommandNotPossibleError(Obstacle.DOOR_BLOCKED_BY_ALARM)
            await self._command(
                "setRemoteAccess.cgi", {"LoxxId": cylinder.id, "Action": "Start"}
            )

    async def stop_release(self, hardware_id: str) -> None:
        """End the release of a door early."""
        async with self._lock:
            cylinder = self._find(await self._get_status(), hardware_id)
            await self._command(
                "setRemoteAccess.cgi", {"LoxxId": cylinder.id, "Action": "Stop"}
            )

    async def arm(self) -> None:
        """Arm the alarm system, or do nothing if it is armed."""
        async with self._lock:
            status = await self._get_status()
            if status.arm_permission is ArmPermission.NONE:
                raise CommandNotPossibleError(Obstacle.NO_ARM_PERMISSION)
            if status.armed is ArmedState.ARMED:
                return
            self._require_state(status, ArmedState.DISARMED)
            if not status.ready_to_arm:
                raise CommandNotPossibleError(Obstacle.NOT_READY_TO_ARM)
            await self._command("setPanel.cgi", {"Action": "Arm"})

    async def disarm(self) -> None:
        """Disarm the alarm system, or do nothing if it is disarmed."""
        async with self._lock:
            status = await self._get_status()
            if status.arm_permission is not ArmPermission.ARM_AND_DISARM:
                raise CommandNotPossibleError(Obstacle.NO_DISARM_PERMISSION)
            if status.armed is ArmedState.DISARMED:
                return
            self._require_state(status, ArmedState.ARMED)
            await self._command("setPanel.cgi", {"Action": "Disarm"})

    async def logout(self) -> None:
        """Free the only session of this user, as far as possible."""
        async with self._lock:
            if self._logged_in:
                self._logged_in = False
                with suppress(CommunicationError, _SessionExpiredError):
                    await self._get("logout.cgi")

    @staticmethod
    def _find(status: Status, hardware_id: str) -> Cylinder:
        cylinder = status.cylinders.get(hardware_id)
        if cylinder is None or not cylinder.accessible:
            raise CommandNotPossibleError(Obstacle.NO_DOOR_ACCESS)
        return cylinder

    @staticmethod
    def _require_state(status: Status, state: ArmedState) -> None:
        """Never switch from an unclear state: the output may toggle the alarm."""
        if status.armed is not state:
            raise CommandNotPossibleError(Obstacle.ALARM_STATE_UNCLEAR)

    async def _get_status(self) -> Status:
        # In this order: a login while reading the panel drops the cached list.
        panel = await self._request("getPanelStatus.cgi")
        if (
            self._cylinder_list is None
            or time.monotonic() > self._cylinder_list_expires
        ):
            self._cylinder_list = parse_cylinder_list(
                await self._request("user_smartloxx.cgi")
            )
            self._cylinder_list_expires = time.monotonic() + _CYLINDER_LIST_MAX_AGE
        try:
            return parse_status(self._cylinder_list, panel)
        except ProtocolError:
            self._cylinder_list = None
            raise

    async def _command(self, endpoint: str, params: dict[str, str]) -> None:
        text = await self._request(endpoint, params)
        answer = cast("CommandPayload", parse_json(text))
        if answer.get("Status") != "SUCCESS":
            msg = f"Device rejected the command: {answer.get('ErrMsg')}"
            raise CommandRejectedError(msg)

    async def _request(
        self, endpoint: str, params: dict[str, str] | None = None
    ) -> str:
        """Send a request with a valid session.

        Only an expired session is retried, because the device did nothing then.
        After any other error a command may have been carried out.
        """
        if self._logged_in:
            try:
                return await self._get(endpoint, params)
            except _SessionExpiredError:
                self._logged_in = False
        await self._login()
        try:
            return await self._get(endpoint, params)
        except _SessionExpiredError:
            self._logged_in = False
            msg = "Device dropped a new session"
            raise CommunicationError(msg) from None

    async def _login(self) -> None:
        """Log in once, and never while the device would count it as an attack."""
        if self._credentials_rejected:
            msg = "Username or password is wrong"
            raise AuthenticationError(msg)
        if (wait := self._blocked_until - time.monotonic()) > 0:
            raise LoginBlockedError(wait)

        # An administrator may have changed the doors, which ends all user sessions.
        self._cylinder_list = None
        self._session.cookie_jar.clear()
        try:
            text = await self._get("login.cgi", self._credentials)
        except _SessionExpiredError:
            msg = "Unexpected answer to the login"
            raise ProtocolError(msg) from None
        answer = cast("LoginPayload", parse_json(text))
        if answer.get("Status") == "SUCCESS":
            self._logged_in = True
            return

        match reason := str(answer.get("ErrMsg")):
            case "UNAUTH":
                self._credentials_rejected = True
                msg = "Username or password is wrong"
                raise AuthenticationError(msg)
            case "LOGIN_IP_BLOCKED" | "LOGIN_ACCOUNT_BLOCKED":
                block_time = str(answer.get("BlockTime"))
                wait = int(block_time) if block_time.isdecimal() else 0
                wait = wait or _DEFAULT_BLOCK_TIME
                self._blocked_until = time.monotonic() + wait
                raise LoginBlockedError(wait)
            case _:
                raise LoginUnavailableError(reason)

    async def _get(self, endpoint: str, params: dict[str, str] | None = None) -> str:
        """Send one GET request, the only method the device supports."""
        try:
            async with self._session.get(
                f"{self.base_url}/{endpoint}",
                params={
                    "ts": str(time.time_ns() // 1_000_000),
                    "Source": "Webpage",
                    **(params or {}),
                },
                # A reused connection would let aiohttp repeat a command on its own.
                headers={"Connection": "close"},
                allow_redirects=False,
                ssl=self._ssl,
                timeout=_TIMEOUT,
            ) as response:
                if response.status == HTTPStatus.UNAUTHORIZED:
                    raise _SessionExpiredError
                if response.status >= HTTPStatus.BAD_REQUEST:
                    msg = f"{endpoint} answered with HTTP {response.status}"
                    raise CommunicationError(msg)
                return await response.text(encoding="utf-8", errors="replace")
        except (aiohttp.ClientError, TimeoutError) as err:
            # "from None": aiohttp errors can contain the URL with the credentials.
            msg = f"{endpoint} failed: {type(err).__name__}"
            raise CommunicationError(msg) from None
