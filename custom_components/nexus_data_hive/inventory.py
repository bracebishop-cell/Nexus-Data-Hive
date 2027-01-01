"""Build a shared read-only inventory from the latest per-device snapshots."""
from .reader import mac


def source_snapshot(entry, coordinator, now):
    """One freshness decision for the admin inventory and dashboard."""
    data = getattr(coordinator, "data", None) or {}
    stamp = data.get("polled_at") or data.get("last_updated")
    kind = entry.data.get("provider", "huawei")
    age = int(now - stamp.timestamp()) if stamp else None
    state = getattr(entry, "state", "loaded")
    active = getattr(state, "name", state) in ("LOADED", "loaded")
    current = bool(
        active and not getattr(entry, "disabled_by", None)
        and getattr(coordinator, "last_update_success", False)
        and age is not None and 0 <= age <= (300 if kind == "huawei" else 150)
    )
    return {
        "provider": kind, "current": current, "age": age,
        "last_success": stamp.isoformat() if stamp else None,
        "stations": data.get("stations", []) if current else [],
        "router_tables": data.get("router_tables", {}) if current else {},
        "mac": data.get("mac"),
    }


def inventory(entries, now):
    devices = {}
    sources = []
    for entry in entries:
        view = source_snapshot(entry, getattr(entry, "runtime_data", None), now)
        kind = view["provider"]
        sources.append({"entry_id": entry.entry_id, "provider": kind, "name": entry.title,
                        "current": view["current"], "last_success": view["last_success"]})
        for item in view["stations"]:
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
                "access_point":view["mac"] if kind == "huawei" else attrs.get("deco_mac") or attrs.get("parent_mac"),
            })
    return {"sources":sources, "device_count":len(devices), "devices":list(devices.values())}
