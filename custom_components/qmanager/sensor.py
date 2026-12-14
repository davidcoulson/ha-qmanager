"""Sensors for QManager."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfDataRate,
    UnitOfFrequency,
    UnitOfInformation,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import QManagerConfigEntry, QManagerCoordinator, dig
from .entity import QManagerEntity

PARALLEL_UPDATES = 0  # the coordinator does the polling


def _number(value: Any) -> float | int | None:
    """Return a real number (not a bool), else None."""
    return value if isinstance(value, int | float) and not isinstance(value, bool) else None


def _text(value: Any) -> str | None:
    """Return a non-empty string, else None."""
    return value if isinstance(value, str) and value else None


def _memory_percent(data: dict[str, Any]) -> float | None:
    used, total = (
        _number(dig(data, "device", "memory_used_mb")),
        _number(dig(data, "device", "memory_total_mb")),
    )
    return round(used / total * 100, 1) if used is not None and total else None


@dataclass(frozen=True, kw_only=True)
class QManagerSensorDescription(SensorEntityDescription):
    """A sensor and how to read it from the status."""

    value_fn: Callable[[dict[str, Any]], Any]


def _num(*path: str) -> Callable[[dict[str, Any]], Any]:
    return lambda data: _number(dig(data, *path))


def _str(*path: str) -> Callable[[dict[str, Any]], Any]:
    return lambda data: _text(dig(data, *path))


def _id(*path: str) -> Callable[[dict[str, Any]], Any]:
    """An identifier as text, so it is not shown with thousands separators."""
    return lambda data: None if (v := _number(dig(data, *path))) is None else str(v)


def _diag(key: str, value_fn: Callable[[dict[str, Any]], Any]) -> QManagerSensorDescription:
    return QManagerSensorDescription(
        key=key,
        translation_key=key,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=value_fn,
    )


def _signal(
    key: str, path: tuple[str, str], unit: str, *, enabled: bool = True
) -> QManagerSensorDescription:
    return QManagerSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement=unit,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=enabled,
        value_fn=_num(*path),
    )


DBM, DB = SIGNAL_STRENGTH_DECIBELS_MILLIWATT, SIGNAL_STRENGTH_DECIBELS

SENSORS: tuple[QManagerSensorDescription, ...] = (
    QManagerSensorDescription(
        key="network_type",
        translation_key="network_type",
        value_fn=_str("network", "type"),
    ),
    QManagerSensorDescription(
        key="carrier", translation_key="carrier", value_fn=_str("network", "carrier")
    ),
    QManagerSensorDescription(
        key="apn",
        translation_key="apn",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_str("network", "apn"),
    ),
    QManagerSensorDescription(
        key="service_status",
        translation_key="service_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_str("network", "service_status"),
    ),
    QManagerSensorDescription(
        key="nr_band", translation_key="nr_band", value_fn=_str("nr", "band")
    ),
    _signal("nr_rsrp", ("nr", "rsrp"), DBM),
    _signal("nr_rsrq", ("nr", "rsrq"), DB, enabled=False),
    _signal("nr_sinr", ("nr", "sinr"), DB),
    QManagerSensorDescription(
        key="lte_band", translation_key="lte_band", value_fn=_str("lte", "band")
    ),
    _signal("lte_rsrp", ("lte", "rsrp"), DBM),
    _signal("lte_rsrq", ("lte", "rsrq"), DB, enabled=False),
    _signal("lte_sinr", ("lte", "sinr"), DB),
    QManagerSensorDescription(
        key="total_bandwidth",
        translation_key="total_bandwidth",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.MEGAHERTZ,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_num("network", "total_bandwidth_mhz"),
    ),
    QManagerSensorDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_num("device", "temperature"),
    ),
    QManagerSensorDescription(
        key="cpu_usage",
        translation_key="cpu_usage",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_num("device", "cpu_usage"),
    ),
    QManagerSensorDescription(
        key="memory_usage",
        translation_key="memory_usage",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_memory_percent,
    ),
    QManagerSensorDescription(
        key="uptime",
        translation_key="uptime",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_num("device", "uptime_seconds"),
    ),
    QManagerSensorDescription(
        key="connection_uptime",
        translation_key="connection_uptime",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_num("device", "conn_uptime_seconds"),
    ),
    QManagerSensorDescription(
        key="download_speed",
        translation_key="download_speed",
        device_class=SensorDeviceClass.DATA_RATE,
        native_unit_of_measurement=UnitOfDataRate.BYTES_PER_SECOND,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_num("traffic", "rx_bytes_per_sec"),
    ),
    QManagerSensorDescription(
        key="upload_speed",
        translation_key="upload_speed",
        device_class=SensorDeviceClass.DATA_RATE,
        native_unit_of_measurement=UnitOfDataRate.BYTES_PER_SECOND,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_num("traffic", "tx_bytes_per_sec"),
    ),
    QManagerSensorDescription(
        key="total_download",
        translation_key="total_download",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_unit_of_measurement="GB",
        value_fn=_num("traffic", "total_rx_bytes"),
    ),
    QManagerSensorDescription(
        key="total_upload",
        translation_key="total_upload",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_unit_of_measurement="GB",
        value_fn=_num("traffic", "total_tx_bytes"),
    ),
    QManagerSensorDescription(
        key="latency",
        translation_key="latency",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_num("connectivity", "latency_ms"),
    ),
    QManagerSensorDescription(
        key="jitter",
        translation_key="jitter",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=_num("connectivity", "jitter_ms"),
    ),
    QManagerSensorDescription(
        key="packet_loss",
        translation_key="packet_loss",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_num("connectivity", "packet_loss_pct"),
    ),
    QManagerSensorDescription(
        key="watchcat_state",
        translation_key="watchcat_state",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_str("watchcat", "state"),
    ),
    QManagerSensorDescription(
        key="watchcat_recoveries",
        translation_key="watchcat_recoveries",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_num("watchcat", "total_recoveries"),
    ),
    _diag("lte_cell_id", _id("lte", "cell_id")),
    _diag("lte_tac", _id("lte", "tac")),
    _diag("lte_pci", _id("lte", "pci")),
    _diag("nr_pci", _id("nr", "pci")),
    _diag("wan_ipv4", _str("network", "wan_ipv4")),
    _diag("wan_ipv6", _str("network", "wan_ipv6")),
    _diag("sim_status", _str("sim", "status")),
    _diag("carrier_components", _num("network", "ca_count")),
    _diag("modem_crashes", _num("system_health", "crash_count")),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: QManagerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(QManagerSensor(entry.runtime_data, d) for d in SENSORS)


class QManagerSensor(QManagerEntity, SensorEntity):
    """A value from the modem's status."""

    entity_description: QManagerSensorDescription

    def __init__(
        self, coordinator: QManagerCoordinator, description: QManagerSensorDescription
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the value, or None (unknown) when the modem did not report it."""
        return self.entity_description.value_fn(self.coordinator.data)
