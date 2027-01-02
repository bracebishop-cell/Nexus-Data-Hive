"""Nexus Data Hive, local network data collection."""

import asyncio
import logging
from datetime import timedelta
from time import time

from homeassistant.core import SupportsResponse
from homeassistant.helpers.service import async_register_admin_service

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from homeassistant.helpers.dispatcher import async_dispatcher_send

from .inventory import inventory, source_snapshot
from .monitoring import NetworkSession
from .reader import LoginFailed
from .provider import LABELS, Provider

DOMAIN = "nexus_data_hive"
PLATFORMS = ["sensor", "device_tracker"]


async def async_setup(hass, config):
    hass.data["nexus_data_hive.monitoring.v1"] = NetworkSession
    async_dispatcher_send(hass, "nexus_data_hive_ready")

    def current_inventory(now):
        return inventory(hass.config_entries.async_entries(DOMAIN), now)

    hass.data["nexus_data_hive.inventory.v1"] = current_inventory

    async def get_inventory(call):
        return current_inventory(time())

    async_register_admin_service(
        hass, DOMAIN, "get_inventory", get_inventory, supports_response=SupportsResponse.ONLY
    )
    return True


class HiveCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.provider = Provider(hass, entry.data)
        super().__init__(
            hass,
            logging.getLogger(__name__),
            name=DOMAIN,
            update_interval=timedelta(seconds=90 if self.provider.kind == 'huawei' else 45),
        )
        self.entry = entry
        self.last_update_success_time = None

    def network_snapshot(self, now):
        """Return local evidence for Flow without requesting another poll."""
        return source_snapshot(self.entry, self, now)

    async def _async_update_data(self):
        try:
            result = await self.provider.poll(self.data)
        except LoginFailed:
            raise ConfigEntryAuthFailed("Check the device login") from None
        except Exception:
            raise UpdateFailed(
                "No readable device response. Check the address, certificate and web session."
            ) from None
        self.last_update_success_time = result.get("last_updated") or result["polled_at"]
        return result

    @property
    def info(self):
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=self.entry.title,
            manufacturer=LABELS[self.provider.kind],
            model=self.data.get("model_name") or None,
            sw_version=self.data.get("sw_version") or None,
            configuration_url=self.entry.data["host"] if self.provider.kind != "mikrotik" else None,
        )


async def async_setup_entry(hass, entry):
    coordinator = HiveCoordinator(hass, entry)
    try:
        await coordinator.async_config_entry_first_refresh()
        entry.runtime_data = coordinator
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        await coordinator.provider.close()
        raise
    if coordinator.provider.kind == "deco":
        async def load_clients():
            # Let setup return first. The coordinator serialises later refreshes.
            await asyncio.sleep(1)
            await coordinator.async_request_refresh()

        entry.async_create_background_task(hass, load_clients(), "Hive Deco client discovery")
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.provider.close()
    return True
