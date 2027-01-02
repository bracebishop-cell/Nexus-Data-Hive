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

    async def test_setup_only_reads_nodes(self):
        from unittest.mock import AsyncMock
        mesh = Mesh()
        mesh.async_list_clients = AsyncMock()
        mesh.async_get_performance = AsyncMock()
        data = await observations.mesh_snapshot(mesh, discovery_only=True)
        mesh.async_list_clients.assert_not_awaited()
        mesh.async_get_performance.assert_not_awaited()
        self.assertEqual(data["mac"], MASTER)
        self.assertEqual(len(data["stations"]), 2)
        self.assertIsNone(data["station_count"])
        self.assertEqual(data["readings"]["coverage"][1], "Loading")
        self.assertNotIn("wlan", data["tables"])

    async def test_slow_satellite_fallback_and_cooldown(self):
        import asyncio
        from unittest.mock import patch
        calls = []

        class Slow(Mesh):
            async def async_list_clients(self, addr=None, **kwargs):
                calls.append(addr)
                if addr == SAT:
                    await asyncio.Event().wait()
                return await super().async_list_clients(addr)

        with patch.object(observations, "DECO_CLIENTS_TIMEOUT", .01):
            mesh = Slow()
            data = await observations.mesh_snapshot(mesh)
            self.assertEqual(data["readings"]["coverage"][1], "Mesh only")
            self.assertEqual(data["station_count"], 1)
            self.assertIsNone(data["stations"][-1]["attrs"]["deco_mac"])
            await observations.mesh_snapshot(mesh, previous=data)
            self.assertEqual(calls, [MASTER, SAT, None, None])

    async def test_both_client_reads_stall(self):
        import asyncio
        from unittest.mock import patch

        class Stalled(Mesh):
            async def async_list_clients(self, *args, **kwargs):
                await asyncio.Event().wait()

        with patch.multiple(observations, DECO_CLIENTS_TIMEOUT=.01, DECO_GLOBAL_TIMEOUT=.01):
            data = await observations.mesh_snapshot(Stalled())
        self.assertEqual(data["readings"]["coverage"][1], "Unavailable")
        self.assertEqual(len(data["stations"]), 2)
        self.assertIsNone(data["station_count"])
        self.assertNotIn("wlan", data["tables"])
        self.assertNotIn("total_down", data["readings"])

    async def test_external_cancel_and_auth_are_not_converted_to_timeouts(self):
        import asyncio
        from unittest.mock import AsyncMock
        for failure in (asyncio.CancelledError(), observations.LoginInvalidException(2)):
            mesh = Mesh()
            mesh.async_list_clients = AsyncMock(side_effect=failure)
            with self.assertRaises(type(failure)):
                await observations.mesh_snapshot(mesh)
            mesh.async_list_clients.assert_awaited_once()

    async def test_optional_timeout_preserves_clients(self):
        import asyncio
        from unittest.mock import patch

        class SlowStats(Mesh):
            async def async_get_performance(self):
                await asyncio.Event().wait()

        with patch.object(observations, "DECO_METRICS_TIMEOUT", .01):
            data = await observations.mesh_snapshot(SlowStats())
        self.assertEqual(data["station_count"], 1)
        self.assertNotIn("cpu_usage", data["readings"])

    async def test_mesh_reconciles_successful_but_incomplete_lists(self):
        extra = "10:00:00:00:00:04"

        class Incomplete(Mesh):
            async def async_list_clients(self, addr=None, **kw):
                rows = await super().async_list_clients(addr)
                if not addr:
                    rows += [{"mac":extra, "name":"Tablet", "online":True},
                             {"mac":"10:00:00:00:00:05", "online":"False"}]
                return rows

        data = await observations.mesh_snapshot(Incomplete())
        self.assertEqual(data["station_count"], 2)
        self.assertEqual(data["readings"]["coverage"][1], "Mixed")
        self.assertEqual(data["stations"][2]["attrs"]["deco_mac"], SAT)
        self.assertIsNone(data["stations"][3]["attrs"]["deco_mac"])

    async def test_global_failure_keeps_locations(self):
        class Local(Mesh):
            async def async_list_clients(self, addr=None, **kw):
                if not addr:
                    raise TimeoutError
                return await super().async_list_clients(addr)

        data = await observations.mesh_snapshot(Local())
        self.assertEqual(data["station_count"], 1)
        self.assertEqual(data["stations"][-1]["attrs"]["deco_mac"], SAT)

    async def test_failed_first_node_does_not_hide_satellite(self):
        class Partial(Mesh):
            async def async_list_clients(self, addr=None, **kw):
                if addr == MASTER:
                    raise TimeoutError
                return await super().async_list_clients(addr)

        result = await observations.mesh_snapshot(Partial())
        self.assertEqual(result["stations"][-1]["attrs"]["deco_mac"], SAT)

    def test_radio_and_attachment_conflicts(self):
        nodes = [{"role":"master","mac":MASTER,"bssid_5g":CLIENT},
                 {"mac":SAT,"bssid_sta_5g":CLIENT}]
        self.assertEqual(observations._uplinks(nodes), {SAT:MASTER})
        nodes[1]["connection_type"] = ["wired"]
        self.assertFalse(observations._uplinks(nodes))
        rows = [(MASTER, {"mac":CLIENT,"connection_type":"band5"}),
                (SAT, {"mac":CLIENT,"connection_type":"band2_4"})]
        for sample in (rows, rows[::-1]):
            parent, row = next(observations._attachments(sample))
            self.assertIsNone(parent)
            self.assertNotIn("connection_type", row)
        rows[1][1]["connection_type"] = "wired"
        self.assertEqual(next(observations._attachments(rows))[0], MASTER)

    def test_capsman(self):
        snap = observations.router_snapshot({"resource":[{}], "capsman":[
            {"mac-address":CLIENT, "interface":"cap1", "rx-signal":-55}]})
        self.assertEqual(snap["stations"][0]["Rssi"], -55)

    def test_arp_presence(self):
        from hive_fixture.presence import Presence
        from unittest.mock import Mock, patch
        ip = "192.168.1.21"
        row = {"mac-address":CLIENT,"address":ip,"interface":"bridge","status":"stale"}
        tables = {"resource":[{}],"arp":[row]}
        probe = Presence()
        api = Mock(return_value=[{"host":CLIENT.upper(), "time":"1ms"}])
        with patch("hive_fixture.presence.monotonic", return_value=10):
            checks = probe.check(api, tables, "192.168.1.1")
        api.assert_called_once_with("/ping",address=ip,interface="bridge",count=1,
                                    interval="250ms",**{"arp-ping":"yes"})
        snapshot = observations.router_snapshot(dict(tables,arp_checks=checks))
        self.assertEqual(snapshot["stations"][0]["attrs"]["arp_reply_age"],0)
        api.return_value = [{"status":"timeout"}]
        for at, expected in [(55,1),(140,0)]:
            with patch("hive_fixture.presence.monotonic", return_value=at):
                self.assertEqual(probe.check(api,tables,"192.168.1.1")["recent"],expected)
        api.return_value = [{"host":MASTER,"time":"1ms"}]
        self.assertFalse(probe.check(api,tables,"192.168.1.1")["verified"])

    def test_targets_and_permission_backoff(self):
        from hive_fixture.presence import Presence, candidates
        from unittest.mock import Mock
        row = {"mac-address":CLIENT,"address":"192.168.1.20","interface":"bridge"}
        for rows in ([row,dict(row,**{"mac-address":MASTER})], [dict(row,address="8.8.8.8")],
                     [dict(row,status="reachable")], [dict(row,interface="")]):
            self.assertFalse(candidates({"arp":rows},"192.168.1.1"))
        probe = Presence()
        api = Mock(side_effect=PermissionError("not enough permissions"))
        for _ in range(2):
            state = probe.check(api,{"arp":[row]},"192.168.1.1")
            self.assertEqual(state["state"],"Permission denied")
        api.assert_called_once()

    async def test_inventory_associations(self):
        data = await observations.mesh_snapshot(Mesh())
        data["polled_at"] = datetime.fromtimestamp(1000, timezone.utc)
        def entry(kind, data):
            return Box(entry_id=kind, title=kind, data={"provider":kind},
                       runtime_data=Box(last_update_success=True,data=data))
        entries = [entry("deco",data)]
        def client():
            return next(d for d in inventory.inventory(entries,1010)["devices"] if d["mac"] == CLIENT)
        self.assertEqual(client()["association"]["mac"], SAT)
        entries.append(entry("huawei",{"mac":MASTER,"polled_at":data["polled_at"],
                                       "stations":[{"MacAddress":CLIENT}]}))
        self.assertTrue(client()["ap_conflict"])
        self.assertNotIn("association", client())
        data["stations"][-1]["attrs"]["connection_type"]="wired"
        self.assertEqual(client()["association"]["source"],"Huawei")

    async def test_short_lived_last_node_and_roaming(self):
        class Roaming(Mesh):
            failed = True
            async def async_list_clients(self, addr=None, **kw):
                if addr == SAT:
                    raise TimeoutError
                if addr == MASTER and not self.failed:
                    return await super().async_list_clients(None)
                return await super().async_list_clients(addr)

        first = await observations.mesh_snapshot(Mesh())
        mesh = Roaming()
        second = await observations.mesh_snapshot(mesh,previous=first)
        attrs = second["stations"][-1]["attrs"]
        self.assertIsNone(attrs["deco_mac"])
        self.assertEqual(attrs["previous_node"], SAT)
        self.assertEqual(second["readings"]["coverage"][3]["last_known"],1)
        first["locations"][CLIENT] = (SAT,observations.monotonic()-190,"band5")
        expired = await observations.mesh_snapshot(mesh,previous=first)
        self.assertNotIn("previous_node", expired["stations"][-1]["attrs"])
        mesh.failed = False
        second["retry_per_node"] = 0
        moved = await observations.mesh_snapshot(mesh,previous=second)
        self.assertEqual(moved["stations"][-1]["attrs"]["deco_mac"],MASTER)
        self.assertNotIn("previous_node", moved["stations"][-1]["attrs"])

    async def test_mesh_wide_bssid(self):
        class Radios(Mesh):
            async def async_list_devices(self):
                nodes = await super().async_list_devices()
                nodes[1]["bssid_5g"] = "02:00:00:00:00:91"
                return nodes
            async def async_list_clients(self, addr=None, **kw):
                if addr:
                    return []
                return [{"mac":CLIENT, "bssid":"02-00-00-00-00-91","connection_type":"band5"}]

        snap = await observations.mesh_snapshot(Radios())
        self.assertEqual(snap["stations"][-1]["attrs"]["deco_mac"], SAT)
