"""Shared fixtures."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow loading custom_components."""


STATUS = {
    "system_state": "ok",
    "modem_reachable": True,
    "network": {
        "type": "5G-NSA",
        "carrier": "T-Mobile",
        "service_status": "connected",
        "wan_ipv4": "100.64.0.2",
        "ca_count": 2,
    },
    "nr": {"band": "n41", "rsrp": -95, "sinr": 12, "pci": 328, "cell_id": None},
    "lte": {"band": "B2", "rsrp": -100, "sinr": 8, "pci": 379, "cell_id": 6356236, "tac": 41207},
    "sim": {"status": "ready"},
    "system_health": {"crash_count": 0},
    "device": {
        "imei": "123456789012345",
        "temperature": 41,
        "memory_used_mb": 50,
        "memory_total_mb": 200,
        "uptime_seconds": 100,
        "firmware": "x",
    },
    "traffic": {
        "rx_bytes_per_sec": 10,
        "tx_bytes_per_sec": 5,
        "total_rx_bytes": 1000,
        "total_tx_bytes": 500,
    },
    "connectivity": {
        "internet_available": True,
        "latency_ms": 30,
        "packet_loss_pct": 0,
    },
    "watchcat": {"state": "monitoring", "total_recoveries": 0},
}
BASE = "https://192.168.225.1/cgi-bin/quecmanager"
