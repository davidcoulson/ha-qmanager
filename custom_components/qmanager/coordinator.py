"""Data update coordinator for QManager."""

from __future__ import annotations

import logging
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
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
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

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the status, turning API errors into the errors Home Assistant understands."""
        try:
            return await self.client.status()
        except QManagerAuthError as err:
            raise ConfigEntryAuthFailed("QManager rejected the password") from err
        except QManagerRateLimitedError as err:
            raise UpdateFailed(f"QManager is refusing logins for {err.retry_after}s") from err
        except QManagerConnectionError as err:
            raise UpdateFailed(str(err)) from err
