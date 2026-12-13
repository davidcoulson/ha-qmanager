"""Base entity for QManager."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import QManagerCoordinator, dig


class QManagerEntity(CoordinatorEntity[QManagerCoordinator]):
    """One entity of the modem."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: QManagerCoordinator, key: str) -> None:
        """Attach the entity to the modem's device."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            manufacturer=dig(coordinator.data, "device", "manufacturer") or "Quectel",
            model=dig(coordinator.data, "device", "model"),
            sw_version=dig(coordinator.data, "device", "firmware"),
            configuration_url=f"https://{entry.data['host']}",
            name="QManager modem",
        )
