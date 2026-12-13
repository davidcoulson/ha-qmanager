"""Diagnostics support for QManager."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import QManagerConfigEntry

TO_REDACT = {
    CONF_HOST,
    CONF_PASSWORD,
    "imei",
    "imsi",
    "iccid",
    "phone_number",
    "wan_ipv4",
    "wan_ipv6",
    "primary_dns",
    "secondary_dns",
    "cell_id",
    "enodeb_id",
    "tac",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: QManagerConfigEntry
) -> dict[str, Any]:
    """Return diagnostics with credentials, identifiers and addresses redacted."""
    # runtime_data is missing when setup failed or the entry is unloaded
    coordinator = getattr(entry, "runtime_data", None)
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "data": async_redact_data(coordinator.data, TO_REDACT) if coordinator else None,
    }
