"""Standalone AP parsing and end-to-end topology fixtures. No LAN access."""

import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace as Box

spec = importlib.util.spec_from_file_location(
    "reader", Path(__file__).resolve().parents[1] / "custom_components/nexus_ap/reader.py"
)
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
class TestAccessPoint(unittest.TestCase):
    def setUp(self):
        self.ap = "00:11:22:33:44:55"
        self.mac = "10:11:22:33:44:55"
        self.rows = []
        self.data = reader.parse(
            dict(
                device={"DeviceName": "IC5980", "MacAddress1": self.ap},
                status={"CurrentWifiUser": "0"},
                lan={
                    "Hosts": {
                        "Host": [
                            dict(
                                MacAddress=self.mac, InterfaceType="Ethernet", Active=1
                            )
                        ]
                    }
                },
                wlan={
                    "Hosts": {
                        "Host": dict(
                            MacAddress=self.mac,
                            HostName="Camera",
                            IpAddress="192.168.10.51",
                        )
                    }
                },
            )
        )
        self.now = int(self.data["last_updated"].timestamp())
        self.entry = Box(
            entry_id="native",
            data={"host": "http://192.168.10.50", "map_id": "old"},
            title="Outdoor",
            runtime_data=Box(data=self.data, last_update_success=True),
        )

    def test_mismatch(self):
        self.assertEqual(self.data["coverage"],"Count mismatch")
        self.assertEqual(self.data["station_count"],1)
        self.assertEqual(self.data["stations"][0]["HostName"],"Camera")

    def test_no_phantom_clients(self):
        lan = [
            {
                "MacAddress": "10:11:22:33:44:%02x" % i,
                "Active": "1",
                "InterfaceType": "Ethernet",
            }
            for i in range(14)
        ]
        result = reader.parse(
            dict(lan={"Hosts": {"Host": lan}}, status={"CurrentWifiUser": "0"})
        )
        self.assertIsNone(result["station_count"])
        self.assertEqual(result["total_connected"], 14)
        self.assertEqual(result["stations"], [])

    def test_address(self):
        self.assertEqual(reader.endpoint("192.168.10.50"), "http://192.168.10.50")
        for addr in (
            "http://user:pw@192.168.10.50",
            "https://example.org",
            "127.0.0.1",
            "10.0.0.2/url",
            "10.0.0.2?key=secret",
        ):
            with self.assertRaises(ValueError):
                reader.endpoint(addr)
