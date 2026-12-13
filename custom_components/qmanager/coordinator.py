"""Data update coordinator for QManager."""

from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    QManagerAuthError,
    QManagerClient,
    QManagerConnectionError,
    QManagerRateLimitedError,
)
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_LOCKOUT_SECONDS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_LOCKOUT_SECONDS,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type QManagerConfigEntry = ConfigEntry[QManagerCoordinator]


def dig(data: dict[str, Any] | None, *path: str) -> Any:
    """Return a nested value, or None if any step is missing or not a dict."""
    value: Any = data
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


class QManagerCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll the modem's cached status."""

    config_entry: QManagerConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: QManagerConfigEntry, client: QManagerClient
    ) -> None:
        """Initialise the coordinator."""
        seconds = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=min(max(seconds, MIN_SCAN_INTERVAL), MAX_SCAN_INTERVAL)
            ),
        )
        self.client = client
        # Monotonic deadline until which the modem refuses logins. While it is set the
        # coordinator skips the modem entirely instead of hammering the locked-out
        # login endpoint every update interval.
        self._lockout_until = 0.0

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the status, turning API errors into the errors Home Assistant understands."""
        remaining = self._lockout_until - time.monotonic()
        if remaining > 0:
            raise UpdateFailed(f"QManager is refusing logins for another {int(remaining)}s")
        try:
            data = await self.client.status()
        except QManagerAuthError as err:
            raise ConfigEntryAuthFailed("QManager rejected the password") from err
        except QManagerRateLimitedError as err:
            wait = min(max(err.retry_after, DEFAULT_LOCKOUT_SECONDS), MAX_LOCKOUT_SECONDS)
            self._lockout_until = time.monotonic() + wait
            raise UpdateFailed(f"QManager is refusing logins; backing off for {wait}s") from err
        except QManagerConnectionError as err:
            raise UpdateFailed(str(err)) from err
        self._lockout_until = 0.0
        return data
