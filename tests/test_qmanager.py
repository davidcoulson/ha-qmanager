"""Tests for the QManager integration."""

import time

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_VERIFY_SSL
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.qmanager.const import DOMAIN

from .conftest import BASE, STATUS

DATA = {CONF_HOST: "192.168.225.1", CONF_PASSWORD: "pw", CONF_VERIFY_SSL: False}


def mock_ok(mock, login=None):
    mock.post(f"{BASE}/auth/login.sh", json=login or {"success": True})
    mock.get(f"{BASE}/at_cmd/fetch_data.sh", json=STATUS)


async def test_setup_and_unload(hass, aioclient_mock):
    mock_ok(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="123456789012345")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    # No translation_key on the "internet" description, so HA names it after its
    # device class (connectivity).
    assert hass.states.get("binary_sensor.qmanager_modem_connectivity") is not None
    assert len(hass.states.async_all("sensor")) > 5
    states = {
        key: hass.states.get(f"sensor.qmanager_modem_{key}").state
        for key in (
            "lte_cell_id",
            "lte_tac",
            "lte_pci",
            "5g_pci",
            "wan_ipv4",
            "wan_ipv6",
            "sim_status",
            "aggregated_carriers",
            "modem_crashes",
            "uptime",
        )
    }
    assert states == {
        "lte_cell_id": "6356236",  # text, so no thousands separators
        "lte_tac": "41207",
        "lte_pci": "379",
        "5g_pci": "328",
        "wan_ipv4": "100.64.0.2",
        "wan_ipv6": "unknown",  # not reported
        "sim_status": "ready",
        "aggregated_carriers": "2",
        "modem_crashes": "0",
        "uptime": "100",
    }
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_bad_password_starts_reauth(hass, aioclient_mock):
    aioclient_mock.post(f"{BASE}/auth/login.sh", status=401, json={"error": "invalid_password"})
    aioclient_mock.get(f"{BASE}/at_cmd/fetch_data.sh", status=401)
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="x")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(
        f["context"]["source"] == SOURCE_REAUTH for f in hass.config_entries.flow.async_progress()
    )


async def test_expired_session_relogs_in(hass):
    from custom_components.qmanager.api import QManagerClient, create_session

    client = QManagerClient(create_session(hass, False), "192.168.225.1", "pw")
    calls = []
    gets = iter([(401, None), (200, STATUS)])

    async def fake(method, path, **kwargs):
        calls.append(method)
        return next(gets) if method == "GET" else (200, {"success": True})

    client._request = fake
    assert await client.status() == STATUS
    assert calls == ["GET", "POST", "GET"]


async def test_user_flow_and_errors(hass, aioclient_mock):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    aioclient_mock.get(f"{BASE}/at_cmd/fetch_data.sh", status=401)
    assert result["type"] is FlowResultType.FORM

    aioclient_mock.post(
        f"{BASE}/auth/login.sh",
        status=429,
        json={"error": "rate_limited", "retry_after": 30},
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["errors"] == {"base": "rate_limited"}

    aioclient_mock.clear_requests()
    mock_ok(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "123456789012345"


async def test_rate_limit_lockout_skips_polling(hass, aioclient_mock):
    """After a 429 the coordinator must not touch the modem again until the lockout ends."""
    mock_ok(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="x")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data

    # The modem now refuses logins. clear_requests() drops the earlier mocks too,
    # because the matcher answers with the first registration for a URL.
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        f"{BASE}/auth/login.sh", status=429, json={"error": "rate_limited", "retry_after": 120}
    )
    aioclient_mock.get(f"{BASE}/at_cmd/fetch_data.sh", status=401)

    await coordinator.async_refresh()
    assert coordinator._lockout_until > time.monotonic()

    # One GET (401) plus one locked-out login, and nothing after that.
    assert aioclient_mock.call_count == 2
    await coordinator.async_refresh()
    assert aioclient_mock.call_count == 2  # no request during the lockout

    # After a successful fetch the lockout is cleared. Use an expired-but-nonzero
    # deadline so the assertion fails if the clearing line were removed.
    aioclient_mock.clear_requests()
    mock_ok(aioclient_mock)
    coordinator._lockout_until = time.monotonic() - 1
    await coordinator.async_refresh()
    assert coordinator._lockout_until == 0.0


async def test_rate_limited_retry_after_types(hass):
    """bool must not become a number (bool is an int subclass); floats are truncated."""
    from custom_components.qmanager.api import (
        QManagerClient,
        QManagerRateLimitedError,
        create_session,
    )

    client = QManagerClient(create_session(hass, False), "192.168.225.1", "pw")

    async def fake(method, path, **kwargs):
        return 429, {"error": "rate_limited", "retry_after": retry_after}

    client._request = fake

    async def expect(retry):
        try:
            await client.login()
            raise AssertionError("expected QManagerRateLimitedError")
        except QManagerRateLimitedError as err:
            assert err.retry_after == retry

    retry_after = True
    await expect(0)
    retry_after = 120.7
    await expect(120)


async def test_options_flow(hass, aioclient_mock):
    mock_ok(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id="x")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 60}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["scan_interval"] == 60
