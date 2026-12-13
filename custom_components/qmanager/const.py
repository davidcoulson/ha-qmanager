"""Constants for the QManager integration."""

from __future__ import annotations

DOMAIN = "qmanager"

CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 30  # seconds; the modem's own poller refreshes about every 4 s
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 300

# The modem serves a self-signed certificate, so verifying is off by default.
DEFAULT_VERIFY_SSL = False

REQUEST_TIMEOUT = 15

# How long to stop polling after a rate-limit error when the modem does not say.
DEFAULT_LOCKOUT_SECONDS = 300
# Ceiling on the backoff, so a bogus retry_after cannot freeze polling for years.
MAX_LOCKOUT_SECONDS = 3600

API_BASE = "/cgi-bin/quecmanager"
LOGIN_PATH = f"{API_BASE}/auth/login.sh"
STATUS_PATH = f"{API_BASE}/at_cmd/fetch_data.sh"
