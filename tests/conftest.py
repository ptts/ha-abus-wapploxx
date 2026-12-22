"""Shared fixtures."""

from collections.abc import AsyncGenerator, Generator
import ssl
from unittest.mock import patch

from aiohttp import ClientTimeout
from aiohttp.test_utils import TestServer
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.abus_wapploxx.const import DEFAULT_NAME, DOMAIN
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .fake_device import PASSWORD, USERNAME, FakeDevice, create_server_context


@pytest.fixture(scope="session")
def server_context(tmp_path_factory: pytest.TempPathFactory) -> ssl.SSLContext:
    return create_server_context(tmp_path_factory.mktemp("tls"))


@pytest.fixture
async def device(
    socket_enabled: None, server_context: ssl.SSLContext
) -> AsyncGenerator[FakeDevice]:
    fake = FakeDevice()
    server = TestServer(fake.app(), scheme="https")
    await server.start_server(ssl=server_context)
    fake.host = f"127.0.0.1:{server.port}"
    yield fake
    await server.close()


@pytest.fixture
def short_timeout() -> Generator[None]:
    """Do not wait ten seconds for a device that never answers."""
    with patch(
        "custom_components.abus_wapploxx.api.client._TIMEOUT", ClientTimeout(total=0.5)
    ):
        yield


@pytest.fixture
async def entry(hass: HomeAssistant, device: FakeDevice) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=DEFAULT_NAME,
        data={
            CONF_HOST: device.host,
            CONF_USERNAME: USERNAME,
            CONF_PASSWORD: PASSWORD,
        },
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def loaded_entry(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
