"""Tests for the client against the fake device."""

from collections.abc import AsyncGenerator
import ssl
from unittest.mock import patch

from aiohttp import ClientSession, CookieJar, web
import pytest

from custom_components.abus_wapploxx.api import (
    ArmedState,
    AuthenticationError,
    CommandNotPossibleError,
    CommandRejectedError,
    CommunicationError,
    LoginBlockedError,
    LoginUnavailableError,
    Obstacle,
    ProtocolError,
    WAppLoxxClient,
    WAppLoxxError,
)

from .fake_device import PASSWORD, USERNAME, FakeDevice

FRONT = "00000000000000a2"
GARAGE = "00000000000000a4"


@pytest.fixture
async def session() -> AsyncGenerator[ClientSession]:
    async with ClientSession(cookie_jar=CookieJar(unsafe=True)) as session:
        yield session


@pytest.fixture
def client(session: ClientSession, device: FakeDevice) -> WAppLoxxClient:
    return WAppLoxxClient(session, device.host, USERNAME, PASSWORD)


async def test_status(client: WAppLoxxClient, device: FakeDevice) -> None:
    device.remaining = {"4": 7, "2": 0}

    status = await client.get_status()

    assert status.armed is ArmedState.DISARMED
    assert set(status.cylinders) == {FRONT, GARAGE}  # Without the empty slot.
    assert status.cylinders[FRONT].name == "Front door"
    assert status.cylinders[FRONT].remaining == 0
    assert status.cylinders[GARAGE].remaining == 7


async def test_keeps_one_session(client: WAppLoxxClient, device: FakeDevice) -> None:
    await client.get_status()
    await client.get_status()

    assert device.requests == [
        "login.cgi",
        "getPanelStatus.cgi",
        "user_smartloxx.cgi",
        "getPanelStatus.cgi",
    ]


async def test_resumes_tls(client: WAppLoxxClient, device: FakeDevice) -> None:
    reused = []
    original = ssl.SSLObject.do_handshake

    def do_handshake(self: ssl.SSLObject) -> None:
        original(self)
        if not self.server_side:
            reused.append(self.session_reused)

    with patch.object(ssl.SSLObject, "do_handshake", do_handshake):
        await client.get_status()

    assert reused == [False, True, True]


async def test_refreshes_the_cylinder_list(
    client: WAppLoxxClient, device: FakeDevice
) -> None:
    with patch("custom_components.abus_wapploxx.api.client._CYLINDER_LIST_MAX_AGE", -1):
        await client.get_status()
        device.cylinders[0]["Name"] = "New name"
        status = await client.get_status()

    assert status.cylinders[FRONT].name == "New name"


async def test_logs_in_again_and_drops_the_list(
    client: WAppLoxxClient, device: FakeDevice
) -> None:
    await client.get_status()
    device.session = None
    device.cylinders[0]["HwId"] = "00000000000000b2"

    status = await client.get_status()

    assert set(status.cylinders) == {"00000000000000b2", GARAGE}
    assert device.requests.count("login.cgi") == 2


async def test_gives_up_if_new_session_is_dropped(
    client: WAppLoxxClient, device: FakeDevice
) -> None:
    device.expire_before = "getPanelStatus.cgi"

    with pytest.raises(CommunicationError):
        await client.get_status()
    assert device.requests == ["login.cgi", "getPanelStatus.cgi"]

    await client.get_status()


async def test_logout(client: WAppLoxxClient, device: FakeDevice) -> None:
    await client.logout()
    assert device.requests == []

    await client.get_status()
    await client.logout()
    assert device.session is None


async def test_logout_ignores_errors(
    client: WAppLoxxClient, device: FakeDevice
) -> None:
    await client.get_status()
    device.session = None
    await client.logout()


async def test_release_and_stop(client: WAppLoxxClient, device: FakeDevice) -> None:
    await client.release(FRONT)
    assert (await client.get_status()).cylinders[FRONT].remaining == 5
    await client.stop_release(FRONT)
    assert (await client.get_status()).cylinders[FRONT].remaining == 0
    assert device.commands == [("2", "Start"), ("2", "Stop")]


@pytest.mark.parametrize("armed", ["ON", "BUSY"])
async def test_release_while_armed(
    client: WAppLoxxClient, device: FakeDevice, armed: str
) -> None:
    await client.get_status()
    device.armed = armed  # After the last poll.

    with pytest.raises(CommandNotPossibleError) as error:
        await client.release(FRONT)
    assert error.value.obstacle is Obstacle.DOOR_BLOCKED_BY_ALARM
    await client.release(GARAGE)  # Does not belong to the alarm system.

    assert device.commands == [("4", "Start")]


async def test_command_without_access(
    client: WAppLoxxClient, device: FakeDevice
) -> None:
    device.remaining = {"4": 0}
    for door in (FRONT, "unknown"):
        with pytest.raises(CommandNotPossibleError) as error:
            await client.release(door)
        assert error.value.obstacle is Obstacle.NO_DOOR_ACCESS
    assert device.commands == []


async def test_arm_and_disarm(client: WAppLoxxClient, device: FakeDevice) -> None:
    device.permission = "ON"
    for _ in range(2):  # The second time must not toggle anything.
        await client.arm()
    for _ in range(2):
        await client.disarm()
    assert device.commands == [("panel", "Arm"), ("panel", "Disarm")]


@pytest.mark.parametrize(
    ("permission", "armed", "ready", "arm", "obstacle"),
    [
        ("OFF", "OFF", "ON", True, Obstacle.NO_ARM_PERMISSION),
        ("OFF", "ON", "ON", False, Obstacle.NO_DISARM_PERMISSION),
        ("SET_ONLY", "ON", "ON", False, Obstacle.NO_DISARM_PERMISSION),
        ("ON", "OFF", "OFF", True, Obstacle.NOT_READY_TO_ARM),
        ("ON", "BUSY", "ON", True, Obstacle.ALARM_STATE_UNCLEAR),
        ("ON", "UNKNOWN", "ON", False, Obstacle.ALARM_STATE_UNCLEAR),
    ],
)
async def test_arm_not_possible(
    client: WAppLoxxClient,
    device: FakeDevice,
    permission: str,
    armed: str,
    ready: str,
    arm: bool,  # noqa: FBT001
    obstacle: Obstacle,
) -> None:
    device.permission = permission
    device.armed = armed
    device.ready_to_arm = ready
    with pytest.raises(CommandNotPossibleError) as error:
        await (client.arm() if arm else client.disarm())
    assert error.value.obstacle is obstacle
    assert device.commands == []


async def test_command_rejected(client: WAppLoxxClient, device: FakeDevice) -> None:
    device.command_error = "Some error"
    with pytest.raises(CommandRejectedError, match="Some error"):
        await client.release(FRONT)


async def test_command_with_expired_session(
    client: WAppLoxxClient, device: FakeDevice
) -> None:
    device.expire_before = "setRemoteAccess.cgi"
    await client.release(FRONT)
    assert device.commands == [("2", "Start")]


async def test_command_is_not_repeated_after_a_timeout(
    client: WAppLoxxClient, device: FakeDevice, short_timeout: None
) -> None:
    device.hang_after = "setRemoteAccess.cgi"
    with pytest.raises(CommunicationError):
        await client.release(FRONT)
    assert device.commands == [("2", "Start")]


async def test_wrong_password_is_tried_once(
    session: ClientSession, device: FakeDevice
) -> None:
    client = WAppLoxxClient(session, device.host, USERNAME, "wrong")
    for _ in range(3):
        with pytest.raises(AuthenticationError):
            await client.get_status()
    assert device.requests == ["login.cgi"]


@pytest.mark.parametrize(("block_time", "wait"), [("120", 120), ("", 60)])
async def test_waits_for_login_block(
    client: WAppLoxxClient, device: FakeDevice, block_time: str, wait: int
) -> None:
    device.login_error = "LOGIN_IP_BLOCKED"
    device.block_time = block_time
    with pytest.raises(LoginBlockedError) as error:
        await client.get_status()
    assert error.value.retry_after == wait

    with pytest.raises(LoginBlockedError):
        await client.get_status()
    assert device.requests == ["login.cgi"]


async def test_login_unavailable(client: WAppLoxxClient, device: FakeDevice) -> None:
    device.login_error = "UNAVAILABLE_BY_ADMIN"
    with pytest.raises(LoginUnavailableError) as error:
        await client.get_status()
    assert error.value.reason == "UNAVAILABLE_BY_ADMIN"

    device.login_error = None
    await client.get_status()


async def test_http_error(client: WAppLoxxClient, device: FakeDevice) -> None:
    await client.get_status()
    with pytest.raises(CommunicationError, match="404"):
        await client._request("missing.cgi")  # noqa: SLF001


async def test_login_answered_with_401(
    client: WAppLoxxClient, device: FakeDevice
) -> None:
    with (
        patch.object(device, "_login", return_value=web.Response(status=401)),
        pytest.raises(ProtocolError),
    ):
        await client.get_status()


async def test_errors_do_not_contain_credentials(
    session: ClientSession, socket_enabled: None
) -> None:
    client = WAppLoxxClient(session, "127.0.0.1:1", USERNAME, PASSWORD)
    with pytest.raises(CommunicationError) as error:
        await client.get_status()
    assert str(error.value) == "login.cgi failed: ClientConnectorError"
    assert error.value.__suppress_context__


PANEL = "getPanelStatus.cgi"
PAGE = "user_smartloxx.cgi"
HEAD = '{"Armed": "OFF", "SetUnset": "OFF", "ReadyForSet": "OFF", '


@pytest.mark.parametrize(
    ("endpoint", "answer"),
    [
        (PANEL, ""),
        (PANEL, "[]"),
        (PANEL, "{}"),
        (PANEL, HEAD + '"AvailableLoxx": ["2", "4"], "RemoteAccessTime": [0]}'),
        (PANEL, HEAD + '"Armed": "?", "AvailableLoxx": [], "RemoteAccessTime": []}'),
        (PAGE, "<html></html>"),
        (PAGE, "var gSmartloxxList={"),
        (PAGE, "var gSmartloxxList=[];"),
        (
            PAGE,
            'var gSmartloxxList={"List": ['
            + ",".join(
                ['{"ID": "2", "HwId": "a", "Name": "", "Disabled": "", "Cluster": ""}']
                * 2
            )
            + "]};",
        ),
    ],
)
async def test_broken_answers(
    client: WAppLoxxClient, device: FakeDevice, endpoint: str, answer: str
) -> None:
    device.overrides[endpoint] = answer
    with pytest.raises(ProtocolError):
        await client.get_status()

    device.overrides.clear()
    try:
        await client.get_status()
    except WAppLoxxError:
        pytest.fail("The client did not recover from a broken answer")
