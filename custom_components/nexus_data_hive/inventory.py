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
            link = str(attrs.get("connection_type") or "").lower()
            ap = None
            radio = attrs.get("radio_interface")
            if kind == "huawei":
                ap = {"name":entry.title, "mac":mac(view["mac"] or entry.data.get("ap_mac")),
                      "source":"Huawei", "key":entry.data.get("map_id") or entry.entry_id}
            elif kind == "deco" and attrs.get("deco_mac") and (
                    link.startswith("band") or link in ("wifi", "wireless", "wi-fi")):
                ap = {"name":attrs.get("access_point"), "mac":mac(attrs["deco_mac"]),
                      "source":"Deco", "key":attrs["deco_mac"]}
            elif kind == "mikrotik" and radio:
                ap = {"name":str(radio), "mac":None, "source":"MikroTik radio",
                      "key":entry.entry_id + "/" + str(radio)}
            if ap:
                row.setdefault("associations", []).append(ap)
            if attrs.get("ap_conflict"):
                row["ap_conflict"] = True
            if attrs.get("arp_reply_age") is not None:
                row["arp_reply_age"] = int(attrs["arp_reply_age"]) + (view["age"] or 0)
            row["observations"].append({
                "entry_id":entry.entry_id, "provider":kind,
                "connection":attrs.get("connection_type") or item.get("Band"),
                "port":attrs.get("bridge_port"), "signal":item.get("Rssi"),
                "access_point":ap["mac"] if ap else None,
                "mesh":view["mac"] if kind == "deco" and attrs.get("device_type") == "client" else None,
                "node":attrs.get("deco_mac"),
                "last_node":attrs.get("previous_node"),
                "last_age":attrs.get("previous_age", 0) + (view["age"] or 0),
            })
    for row in devices.values():
        reports = row.get("associations", [])
        if len({a["mac"] or a["key"] for a in reports}) > 1:
            row["ap_conflict"] = True
        if reports and not row.get("ap_conflict"):
            row["association"] = reports[0]
    return {"sources":sources, "device_count":len(devices), "devices":list(devices.values())}
