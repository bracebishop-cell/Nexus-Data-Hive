"""Simulate both local APIs and the cross-provider inventory."""
import json
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType, SimpleNamespace as Box
import sys
import unittest

pkg = ModuleType("hive_fixture")
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/nexus_data_hive")]
sys.modules[pkg.__name__] = pkg
from hive_fixture import observations, inventory, routeros

MASTER = "10:00:00:00:00:01"
SAT = "10:00:00:00:00:02"
CLIENT = "10:00:00:00:00:03"


class Mesh:
    async def async_list_devices(self):
        return [{"mac":MASTER, "role":"master", "device_id":"a"},
                {"mac":SAT, "parent_device_id":"a", "group_status":"connected"}]

    async def async_list_clients(self, addr=None, **kw):
        if addr == MASTER:
            return []
        return [{"mac":CLIENT, "name":"Tablet", "online":True,
                 "down_speed":800, "up_speed":80,"connection_type":"band5"}]

    async def async_get_performance(self):
        return {"result":{"cpu_usage":0.23, "mem_usage":0.4}}

    async def async_get_operating_mode(self):
        return "access_point"

    async def async_get_wireless(self, form):
        return {"band5":{"guest":{"enable":"on","password":"private-value"}}}


class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_topology(self):
        data = await observations.mesh_snapshot(Mesh())
        self.assertEqual(data["station_count"], 1)
        self.assertEqual(data["stations"][1]["attrs"]["parent_mac"], MASTER)
        self.assertEqual(data["stations"][2]["attrs"]["deco_mac"], SAT)
        self.assertEqual(data["readings"]["total_down"][1], .8)
        self.assertEqual(data["readings"]["cpu_usage"][1], 23)
        self.assertEqual(data["readings"]["wifi_band5_guest"][1], "On")
        self.assertNotIn("private-value", str(data))

    async def test_location_fallback(self):
        class Global(Mesh):
            async def async_list_clients(self, addr=None, **kw):
                if addr:
                    raise ValueError
                return await super().async_list_clients()
        data = await observations.mesh_snapshot(Global())
        self.assertIsNone(data["stations"][-1]["attrs"]["deco_mac"])

    def test_router(self):
        tables = {"resource":[{"total-memory":100,"free-memory":18}],
                  "ports":[{"name":"ether1","running":True,"rx-byte":200}],
                  "leases":[{"mac-address":CLIENT,"status":"bound","host-name":"Phone"}]}
        self.assertFalse(observations.router_snapshot(tables)["stations"])
        tables["bridge"]=[{"mac-address":CLIENT,"on-interface":"ether1"}]
        routeros.sample_rates({"ports":[{"name":"ether1","rx-byte":100}]}, tables, 1)
        snap = observations.router_snapshot(tables)
        self.assertEqual(snap["readings"]["system_memory_usage"][1],82)
        self.assertEqual(snap["readings"]["traffic_rx_ether1"][1], .001)
        self.assertEqual(snap["stations"][0]["HostName"], "Phone")
        self.assertEqual(snap["stations"][0]["attrs"]["bridge_port"],"ether1")
        self.assertTrue(all(path.endswith("/print") for path,_ in routeros.TABLES.values()))
        self.assertFalse(routeros.plain_host("8.8.8.8"))

    def test_inventory(self):
        entries=[]
        for provider in ("mikrotik","deco","huawei"):
            co=Box(last_update_success=True, data={
                "polled_at":datetime.fromtimestamp(1000, timezone.utc),
                "stations":[{"MacAddress":CLIENT,"HostName":"Phone"}]})
            entries.append(Box(entry_id=provider, title=provider, runtime_data=co,
                               data={"provider":provider,"password":"private-value"}))
        result=inventory.inventory(entries,1010)
        self.assertEqual(result["device_count"],1)
        self.assertEqual(len(result["devices"][0]["observations"]),3)
        self.assertNotIn("private-value",json.dumps(result))
        entries[0].runtime_data.last_update_success=False
        self.assertEqual(len(inventory.inventory(entries,1010)["devices"][0]["observations"]),2)
        self.assertEqual(inventory.inventory(entries,1400)["device_count"],0)

    def test_routeros_contract(self):
        class Api:
            def __call__(self, command, /, **params):
                if command == "/container/print":
                    raise PermissionError
                return []

            def rawCmd(self, command, *words):
                self.query = (command, words)
                return []

        api = Api()
        tables = routeros.read_tables(api, PermissionError)
        self.assertIn("resource", tables)
        self.assertNotIn("containers", tables)
        self.assertEqual(api.query[0], "/ip/route/print")
        self.assertIn("?dst-address=0.0.0.0/0", api.query[1])

    def test_snapshot_expires_and_hides_unloaded_sources(self):
        entry = Box(data={"provider":"mikrotik"}, state=Box(name="LOADED"))
        co = Box(last_update_success=True, data={"polled_at":datetime.fromtimestamp(1000, timezone.utc),
                                                "router_tables":{"ports":[{}]}, "stations":[{}]})
        self.assertTrue(inventory.source_snapshot(entry,co,1150)["current"])
        self.assertFalse(inventory.source_snapshot(entry,co,1151)["stations"])
        entry.state = "not_loaded"
        self.assertFalse(inventory.source_snapshot(entry,co,1100)["router_tables"])
