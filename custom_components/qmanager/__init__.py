"""The QManager modem integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant

from . import hot_reload
from .api import QManagerClient, create_session
from .const import DEFAULT_VERIFY_SSL
from .coordinator import QManagerConfigEntry, QManagerCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: QManagerConfigEntry) -> bool:
    """Set up QManager from a config entry."""
    hot_reload.async_register(hass)
    session = create_session(hass, entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL))
    entry.async_on_unload(session.close)
    client = QManagerClient(session, entry.data[CONF_HOST], entry.data[CONF_PASSWORD])
    coordinator = QManagerCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hot_reload.async_setup_entry_done(hass)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: QManagerConfigEntry) -> None:
    """Reload when the options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: QManagerConfigEntry) -> bool:
    """Unload a config entry."""
    if ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hot_reload.unload_entry_done(hass, entry)
    return ok
