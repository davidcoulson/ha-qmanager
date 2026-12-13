"""Binary sensors for QManager."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import QManagerConfigEntry, QManagerCoordinator, dig
from .entity import QManagerEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class QManagerBinarySensorDescription(BinarySensorEntityDescription):
    """A binary sensor and where its flag lives in the status."""

    value_fn: Callable[[dict[str, Any]], Any]


def _flag(*path: str) -> Callable[[dict[str, Any]], bool | None]:
    def read(data: dict[str, Any]) -> bool | None:
        value = dig(data, *path)
        return value if isinstance(value, bool) else None

    return read


BINARY_SENSORS: tuple[QManagerBinarySensorDescription, ...] = (
    QManagerBinarySensorDescription(
        key="internet",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        value_fn=_flag("connectivity", "internet_available"),
    ),
    QManagerBinarySensorDescription(
        key="modem_reachable",
        translation_key="modem_reachable",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_flag("modem_reachable"),
    ),
    QManagerBinarySensorDescription(
        key="recovering",
        translation_key="recovering",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=_flag("connectivity", "during_recovery"),
    ),
    QManagerBinarySensorDescription(
        key="sim_failover",
        translation_key="sim_failover",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=_flag("sim_failover", "active"),
    ),
    QManagerBinarySensorDescription(
        key="sim_swap",
        translation_key="sim_swap",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_flag("sim_swap", "detected"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: QManagerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    async_add_entities(QManagerBinarySensor(entry.runtime_data, d) for d in BINARY_SENSORS)


class QManagerBinarySensor(QManagerEntity, BinarySensorEntity):
    """A flag from the modem's status."""

    entity_description: QManagerBinarySensorDescription

    def __init__(
        self,
        coordinator: QManagerCoordinator,
        description: QManagerBinarySensorDescription,
    ) -> None:
        """Initialise the binary sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return the flag, or None (unknown) when the modem did not report it."""
        return self.entity_description.value_fn(self.coordinator.data)
