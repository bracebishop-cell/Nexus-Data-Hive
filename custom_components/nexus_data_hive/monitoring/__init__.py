"""Shared network monitoring session for a paired visual frontend.

Hive owns network I/O. The frontend supplies saved preferences, target lists
and lifecycle hooks. Its entry unload closes the listener and timers.
"""
import asyncio
from datetime import timedelta
from pathlib import Path
from time import time

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import area_registry
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from . import discovery, enrich, flows, intelligence, probes


class NetworkSession:
    def __init__(self, hass, entry, settings):
        self.hass = hass
        self.options = entry.options
        self.data = settings
        self.identity = enrich.Sources()
        self.probes = probes.Probes()
        self.focus = probes.FocusChecks(self.probes)
        self.collector = None
        self.checks = []
        self.checked = 0
        self.dns = {}
        self.registry = {}
        self.services = {}
        self.last_discovery = 0

    def discover(self, now):
        if now - self.last_discovery >= 30:
            self.registry = discovery.registry_info(
                dr.async_get(self.hass), area_registry.async_get(self.hass)
            )
            self.identity.dhcp, self.identity.ble = enrich.snapshot(self.hass, self.registry)
            self.services = discovery.cached_services(self.hass, self.identity.zc)
            self.last_discovery = now

    async def start(self, entry):
        hass = self.hass
        if entry.options.get("collect"):
            opts = entry.options
            self.collector = flows.Collector(
                opts["exporter"],
                flows.settings(opts["bind"], opts["exporter"], opts["networks"]),
            )
            try:
                transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
                    lambda: self.collector, local_addr=(opts["bind"], 2055)
                )
                entry.async_on_unload(transport.close)
            except OSError:
                self.collector.state = "Cannot bind UDP 2055"
        if "zeroconf" in hass.config.components:
            from homeassistant.components import zeroconf

            self.identity.zc = await zeroconf.async_get_instance(hass)
        if "ssdp" in hass.config.components:
            from homeassistant.components import ssdp

            @callback
            def observed(info, change):
                enrich.observe_ssdp(self.identity.ssdp, info, change)

            entry.async_on_unload(await ssdp.async_register_callback(hass, observed))

        async def refresh_identity(unused=None):
            await self.identity.poll(hass, self.options, self.data["cfg"].get("intel", {}))

        entry.async_on_unload(
            async_track_time_interval(hass, refresh_identity, timedelta(seconds=60))
        )
        entry.async_create_background_task(
            hass, refresh_identity(), "Nexus Data Hive device metadata"
        )

        async def run_extra(unused=None):
            opts = self.data["cfg"].get("intel", {})
            if opts.get("watchdog"):
                self.checks = await intelligence.watchdog()
                self.checked = int(time())
            if self.collector:
                addresses = self.collector.lookups()
                db = Path(hass.config.path("GeoLite2-City.mmdb"))
                (
                    self.collector.locations,
                    self.collector.geo_status,
                ) = await hass.async_add_executor_job(intelligence.locate, db, addresses)
            if host := opts.get("dns"):
                loop = asyncio.get_running_loop()
                start = loop.time()
                try:
                    async with asyncio.timeout(5):
                        await loop.getaddrinfo(host, None)
                    self.dns = {
                        "host": host,
                        "failed": False,
                        "ms": round(1000 * (loop.time() - start), 2),
                    }
                except (TimeoutError, OSError, UnicodeError, ValueError):
                    self.dns = {"host": host, "failed": True}
            now = dt_util.now()
            memory = self.data.setdefault("memory", {})
            today = now.date().isoformat()
            if (
                opts.get("speed_hour") == now.hour
                and now.minute == 0
                and (entity := opts.get("speed_entity"))
                and memory.get("speed_day") != today
            ):
                reg = er.async_get(hass).async_get(entity)
                if (
                    reg
                    and reg.platform == "speedtestdotnet"
                    and entity.startswith("sensor.")
                ):
                    memory["speed_day"] = today
                    try:
                        await hass.services.async_call(
                            "homeassistant",
                            "update_entity",
                            {"entity_id": entity},
                            blocking=True,
                        )
                        memory["speed_status"] = [int(time()), "Refresh requested"]
                    except (HomeAssistantError, TimeoutError, ValueError):
                        memory["speed_status"] = [int(time()), "Refresh failed"]

        entry.async_on_unload(
            async_track_time_interval(hass, run_extra, timedelta(seconds=60))
        )
        entry.async_create_background_task(hass, run_extra(), "Nexus Data Hive optional checks")

        async def run_probes(unused=None):
            await self.probes.run(self.data["cfg"].get("devices", {}))

        entry.async_on_unload(
            async_track_time_interval(hass, run_probes, timedelta(seconds=60))
        )
        entry.async_create_background_task(hass, run_probes(), "Network path measurements")
        async def automatic_paths(unused=None):
            await self.probes.run_auto()

        entry.async_on_unload(
            async_track_time_interval(hass, automatic_paths, timedelta(seconds=15))
        )
        entry.async_create_background_task(
            hass, automatic_paths(), "Nexus Data Hive link health"
        )
