"""Exercise paired monitoring without an HA instance or network I/O."""
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import AsyncMock, patch

pkg = ModuleType("monitor_fixture")
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/nexus_data_hive/monitoring")]
sys.modules[pkg.__name__] = pkg
from monitor_fixture import probes


class SharedTests(unittest.IsolatedAsyncioTestCase):
    async def test_focus_recovery_and_route_change(self):
        node = {"ip":"192.168.5.2", "id":"test", "role":"ap", "parent":"main"}
        shared = probes.Probes()
        counts = {node["ip"]:1}
        shared.refresh_paths([node], {}, counts, True)
        focus = probes.FocusChecks(shared)
        focus.refresh([node])
        with patch.object(probes, "measure", AsyncMock(return_value={"latency":2,"loss":0})):
            for i in range(3):
                focus.last.clear()
                await focus.once("test", node["ip"])
                self.assertEqual("test" in shared.recent, i == 2)
        node["parent"] = "other"
        shared.refresh_paths([node], {}, counts, True)
        self.assertNotIn("test", shared.recent)

    async def test_failed_paths_rechecked_before_healthy(self):
        shared = probes.Probes()
        shared.targets = {"failed":("192.168.5.3",), "ok":("192.168.5.4",)}
        shared.attempts = {key:probes.monotonic()-20 for key in shared.targets}
        shared.recent = {"failed":{"loss":100}, "ok":{"loss":0}}
        with patch.object(probes, "measure", AsyncMock(return_value={"latency":4,"loss":0})) as read:
            await shared.run_auto()
            read.assert_awaited_once_with("192.168.5.3", 3)

    async def test_retry_and_last_success(self):
        shared = probes.Probes()
        shared.targets = {"ap": ("192.168.5.2",)}
        miss = {"latency":None, "loss":100}
        ok = {"latency":7, "loss":0}
        with patch.object(probes, "measure", AsyncMock(side_effect=[miss, ok, miss, miss, miss])):
            await shared.run_auto()
            first = shared.recent["ap"]
            self.assertEqual((first["attempts"], first["loss"]), (2, 0))
            shared.attempts.clear()
            await shared.run_auto()
            last = shared.recent["ap"]
            self.assertEqual((last["attempts"], last["loss"]), (3, 100))
            self.assertEqual(last["last_reply"], first["ts"])

    async def test_local_error_and_cancel(self):
        with patch.object(probes, "measure", AsyncMock(return_value={"error":"unavailable"})) as read:
            result = await probes.confirmed_measurement("192.168.5.2", lambda: True)
            self.assertNotIn("loss", result)
            self.assertIsNone(await probes.confirmed_measurement("192.168.5.2", lambda: False))
            self.assertEqual(read.await_count, 1)
