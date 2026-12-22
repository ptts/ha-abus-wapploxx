"""Constants for the ABUS wAppLoxx integration."""

from datetime import timedelta
import logging
from typing import Final

DOMAIN: Final = "abus_wapploxx"
LOGGER = logging.getLogger(__package__)

CONF_ALARM_CONTROL: Final = "alarm_control"

DEFAULT_NAME: Final = "wAppLoxx Control"
SCAN_INTERVAL = timedelta(seconds=2)
LOGIN_RETRY_AFTER: Final = 15
