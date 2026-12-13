"""Minimal read-only client for QManager's CGI API."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .const import LOGIN_PATH, REQUEST_TIMEOUT, STATUS_PATH


class QManagerError(Exception):
    """Base error for QManager API problems."""


class QManagerConnectionError(QManagerError):
    """The modem could not be reached or answered badly."""


class QManagerAuthError(QManagerError):
    """The password was rejected."""


class QManagerRateLimitedError(QManagerError):
    """Too many failed logins; QManager is refusing logins for a while."""

    def __init__(self, retry_after: int) -> None:
        """Remember how long to wait."""
        super().__init__(f"login locked for {retry_after}s")
        self.retry_after = retry_after


def create_session(hass: HomeAssistant, verify_ssl: bool) -> aiohttp.ClientSession:
    """Return a session with its own cookie jar.

    QManager logs in with a cookie, and aiohttp's default jar drops cookies set by an IP
    address, so the jar must be unsafe. A private session also keeps the cookie out of
    Home Assistant's shared one.
    """
    return async_create_clientsession(
        hass, verify_ssl=verify_ssl, cookie_jar=aiohttp.CookieJar(unsafe=True)
    )


class QManagerClient:
    """Log in once and keep the session cookie; log in again if it expires."""

    def __init__(self, session: aiohttp.ClientSession, host: str, password: str) -> None:
        """Initialise the client."""
        self._session = session
        self._base_url = f"https://{host}"
        self._password = password

    async def _request(self, method: str, path: str, **kwargs: Any) -> tuple[int, Any]:
        """Send a request and return (HTTP status, decoded JSON or None)."""
        try:
            async with (
                asyncio.timeout(REQUEST_TIMEOUT),
                self._session.request(method, f"{self._base_url}{path}", **kwargs) as resp,
            ):
                try:
                    body = await resp.json(content_type=None)
                except ValueError:
                    body = None
                return resp.status, body
        except (aiohttp.ClientError, TimeoutError) as err:
            raise QManagerConnectionError(str(err)) from err

    async def login(self) -> None:
        """Log in and keep the session cookie."""
        status, body = await self._request("POST", LOGIN_PATH, json={"password": self._password})
        if isinstance(body, dict):
            if body.get("success") is True:
                return
            error = body.get("error")
            if status == 429 or error == "rate_limited":
                retry = body.get("retry_after")
                if isinstance(retry, bool) or not isinstance(retry, int | float):
                    retry = 0
                raise QManagerRateLimitedError(int(retry))
            if error == "invalid_password":
                raise QManagerAuthError("invalid password")
        raise QManagerConnectionError(f"login returned {status}")

    async def status(self) -> dict[str, Any]:
        """Fetch the modem status, logging in first or again when the session is missing."""
        status, body = await self._request("GET", STATUS_PATH)
        if status == 401:
            await self.login()
            status, body = await self._request("GET", STATUS_PATH)
        if status == 401:
            raise QManagerAuthError("session rejected after login")
        if status >= 400 or not isinstance(body, dict):
            raise QManagerConnectionError(f"status returned {status}")
        return body
