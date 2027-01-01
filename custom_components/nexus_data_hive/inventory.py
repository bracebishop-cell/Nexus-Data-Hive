"""Build a shared read-only inventory from the latest per-device snapshots."""
from .reader import mac


def inventory(entries, now):
    devices = {}
    sources = []
    for entry in entries:
        co = getattr(entry, "runtime_data", None)
        data = getattr(co, "data", None) or {}
        stamp = data.get("polled_at") or data.get("last_updated")
        kind = entry.data.get("provider", "huawei")
        fresh = bool(stamp and getattr(co, "last_update_success", False)
                     and 0 <= now - stamp.timestamp() <= (300 if kind == "huawei" else 150))
        sources.append({"entry_id":entry.entry_id, "provider":kind, "name":entry.title,
                        "current":fresh, "last_success":stamp.isoformat() if stamp else None})
        if not fresh:
            continue
        for item in data.get("stations", []):
            address = mac(item.get("MacAddress"))
            if not address or not item.get("connected", True):
                continue
            row = devices.setdefault(address, {"mac":address, "names":[], "addresses":[], "observations":[]})
            for field, key in (("names","HostName"), ("addresses","IpAddress")):
                value = item.get(key)
                if value and value not in row[field]:
                    row[field].append(value)
            attrs = item.get("attrs", {})
            row["observations"].append({
                "entry_id":entry.entry_id, "provider":kind,
                "connection":attrs.get("connection_type") or item.get("Band"),
                "port":attrs.get("bridge_port"), "signal":item.get("Rssi"),
                "access_point":data.get("mac") if kind == "huawei" else attrs.get("deco_mac") or attrs.get("parent_mac"),
            })
    return {"sources":sources, "device_count":len(devices), "devices":list(devices.values())}
