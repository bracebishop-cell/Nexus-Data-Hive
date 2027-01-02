"""One local session per Hive config entry."""
import asyncio
from contextlib import suppress
from urllib.parse import urlsplit

from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .deco.api import TplinkDecoApi
from .deco.exceptions import LoginForbiddenException, LoginInvalidException
from .deco.tls import normalize_tls_fingerprint
from .reader import endpoint, LoginFailed, read
from .observations import mesh_snapshot, router_snapshot
from .routeros import fetch, plain_host
from .presence import Presence

LABELS = {"huawei":"Huawei / TD Tech", "deco":"TP-Link Deco", "mikrotik":"MikroTik"}


def validate(data):
    kind = data.get("provider", "huawei")
    if kind == "mikrotik":
        if not plain_host(data["host"]):
            raise ValueError
        return data["host"]
    data["host"] = endpoint(data["host"])
    if data.get("fingerprint"):
        if not data["host"].startswith("https://"):
            raise ValueError
        data["fingerprint"] = normalize_tls_fingerprint(data["fingerprint"])
    return urlsplit(data["host"]).hostname


class Provider:
    def __init__(self, hass, data):
        self.hass = hass
        self.data = data
        self.kind = data.get("provider", "huawei")
        self.api = None
        self.presence = Presence() if data.get('active_arp', True) else None

    async def poll(self, previous=None):
        if self.kind == "huawei":
            return await self.hass.async_add_executor_job(read, self.data)
        if self.kind == "mikrotik":
            tables = await self.hass.async_add_executor_job(fetch, self.data, self.presence if previous else None)
            if self.presence is None:
                tables["arp_checks"] = {"state":"Disabled"}
            return router_snapshot(tables, previous)
        if self.api is None:
            pin = self.data.get("fingerprint") or None
            self.api = TplinkDecoApi(
                async_get_clientsession(self.hass), self.data["host"],
                self.data["username"], self.data["password"], not pin,
                timeout_error_retries=0, timeout_seconds=10, tls_fingerprint=pin,
            )
        try:
            return await mesh_snapshot(
                self.api, discovery_only=previous is None, previous=previous
            )
        except (LoginForbiddenException, LoginInvalidException):
            raise LoginFailed from None

    async def close(self):
        if self.api:
            api, self.api = self.api, None
            with suppress(Exception):
                async with asyncio.timeout(2):
                    await api.async_logout()
