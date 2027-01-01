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
