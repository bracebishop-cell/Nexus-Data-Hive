"""Normalise device reports. Do not infer presence from a DHCP lease alone."""
import asyncio
from datetime import datetime, timezone
from math import isfinite
from time import monotonic

from .reader import mac, clean
from .deco.exceptions import LoginInvalidException, LoginForbiddenException
from . import routeros


def number(v, divisor=1):
    try:
        n = float(v) / divisor
        return round(n, 3) if isfinite(n) else None
    except (ValueError, TypeError, ZeroDivisionError):
        return None


def snapshot(model, version, readings, stations, complete=True):
    return dict(model_name=model, sw_version=version, readings=readings,
                stations=stations, tables=["wlan"] if complete else [],
                polled_at=datetime.now(timezone.utc), station_count=len(stations))


def router_snapshot(tables, previous=None):
    now = monotonic()
    if previous:
        routeros.sample_rates(previous["router_tables"], tables, now - previous["sample"])
    system = tables["resource"][0]
    readings = {}

    def add(key, name, value, unit=None, attrs=None):
        if value is not None:
            readings[key] = (name, value, unit, attrs or {})

    add("system_cpu_load", "CPU load", number(system.get("cpu-load")), "%")
    add("system_uptime", "Router uptime", system.get("uptime"))
    for key, label in (("memory", "Memory"), ("hdd-space", "Storage")):
        total, free = (number(system.get(prefix + key)) for prefix in ("total-", "free-"))
        if total and free is not None:
            add("system_" + key + "_usage", label + " usage", round(100*(1-free/total), 1), "%")
    for item in tables.get("health", []):
        name = item.get("name")
        if name:
            add("system_" + name, name.replace("-", " ").title(), number(item.get("value")),
                {"C": "°C", "V": "V", "W": "W", "rpm": "rpm"}.get(item.get("type")))
    active = {str(r["immediate-gw"]).split("%")[-1] for r in tables.get("routes", [])
              if routeros.yes(r.get("active")) and r.get("immediate-gw")}
    if len(active) == 1:
        add("active_wan", "Active WAN", next(iter(active)))
    for r in tables.get("ports", []):
        name = r.get("name")
        if not name:
            continue
        key = r.get("default-name") or name
        attrs = {k.replace("-", "_"): v for k, v in r.items() if not k.startswith(".")}
        if "running" in r:
            add("port_"+key, name+" link", "Up" if routeros.yes(r["running"]) else "Down", None, attrs)
        for side in ("rx", "tx"):
            rate = r.get(side+"_rate")
            if rate:
                add("traffic_"+side+"_"+key, name+" "+side.upper(), rate[0], "Mbps", {"name": name})
    for table, label in (("leases","Bound leases"),("neighbors","Neighbours"),("vpn","Enabled WireGuard peers"),
                         ("containers","Running containers"),("netwatch","Netwatch down"),("ppp","Active PPP sessions"),
                         ("queues","Enabled queues"),("firewall","Enabled filter rules")):
        if table in tables:
            status = {"leases":"bound","containers":"running","netwatch":"down"}.get(table)
            add(table, label, sum(1 for r in tables[table] if not routeros.yes(r.get("disabled"))
                                  and (not status or r.get("status")==status)))
    checks = tables.pop("arp_checks", {"state":"Starting"})
    verified = checks.pop("verified", {})
    add("active_arp", "Active ARP checks", checks["state"], None, checks)
    stations=[]
    for address, h in routeros.normalize(tables).items():
        if address in verified:
            h["sources"].append("ARP reply")
        if address in verified or h.get("online") or h.get("bridge_port"):
            stations.append(dict(MacAddress=mac(address), HostName=h.get("hostname"), IpAddress=h.get("ip"),
                                 Rssi=h.get("signal"), Evidence=", ".join(h["sources"]),
                                 attrs={"interface":h.get("wifi") or h.get("bridge_port") or h.get("arp_interface"),
                                        "connection_type":"Wi-Fi" if h.get("wifi") else None,
                                        "arp_reply_age":verified.get(address),
                                        "radio_interface":h.get("wifi"),
                                        "radio_source":next((s for s in ("capsman","wifi","wireless") if s in h["sources"]), None),
                                        "bridge_port":h.get("bridge_port"),"vlan":h.get("vlan")}))
    result=snapshot(system.get("board-name"),system.get("version"),readings,stations,
                    any(k in tables for k in ("bridge","arp","wifi","wireless","capsman")))
    return dict(result, router_tables=tables, sample=now)


DECO_NODES_TIMEOUT = 15
DECO_CLIENTS_TIMEOUT = 24
DECO_GLOBAL_TIMEOUT = 6
DECO_METRICS_TIMEOUT = 6


def _online(row):
    return str(row.get("online", True)).lower() not in ("offline", "0", "false", "disconnected")


async def _client_list(api, online, retry_after, answered):
    """Bound the entire sweep, including any internal session renewals."""
    sightings = []
    complete = False
    if monotonic() >= retry_after:
        deadline = monotonic() + DECO_CLIENTS_TIMEOUT
        successes = 0
        for index, node in enumerate(online):
            budget = min(8, deadline - monotonic())
            if budget <= 0:
                break
            try:
                async with asyncio.timeout(budget):
                    rows = await api.async_list_clients(node["mac"], timeout_error_retries=0)
                if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                    continue
                sightings.extend((mac(node["mac"]), row) for row in rows)
                answered.add(mac(node["mac"]))
                successes += 1
            except (LoginInvalidException, LoginForbiddenException):
                raise
            except Exception:
                continue
        complete = successes == len(online)
        retry_after = 0 if complete or sightings else monotonic() + 60
    try:
        async with asyncio.timeout(DECO_GLOBAL_TIMEOUT):
            rows = await api.async_list_clients(timeout_error_retries=0)
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise ValueError("Invalid mesh client list")
            # A successful per-node sweep can still omit online clients.
            located = {mac(row.get("mac")) for _, row in sightings if _online(row)}
            extras = [(None, row) for row in rows
                      if _online(row) and mac(row.get("mac")) and mac(row.get("mac")) not in located]
            coverage = "Mesh only" if not located and not complete else (
                "Mixed" if extras or not complete else "Per node"
            )
            return sightings + extras, coverage, retry_after
    except (LoginInvalidException, LoginForbiddenException):
        raise
    except Exception:
        if complete:
            return sightings, "Per node", 0
        # Missing clients are unknown, never disconnected on a failed sweep.
        return sightings, "Partial" if sightings else "Unavailable", 0


def _uplinks(nodes):
    """Follow explicit IDs or unambiguous wireless backhaul radios."""
    peers = {mac(n["mac"]): n for n in nodes}
    links = {}
    for addr, n in peers.items():
        if n.get("role") == "master":
            continue
        target = str(n.get("parent_device_id") or "").strip()
        matches = {k for k, peer in peers.items() if target and
                   str(peer.get("device_id") or "").strip() == target}
        if not matches and not any(x in str(n.get("connection_type")).lower()
                                   for x in ("wired", "ethernet", "lan")):
            exact, similar = set(), set()
            for band in ("2g", "5g"):
                sta = mac(n.get("bssid_sta_" + band))
                if not sta:
                    continue
                for key, peer in peers.items():
                    radio = mac(peer.get("bssid_" + band))
                    if key != addr and radio and radio[2:] == sta[2:]:
                        (exact if radio == sta else similar).add(key)
            matches = exact or similar
        if len(matches) == 1 and addr not in matches:
            links[addr] = matches.pop()
    for start in list(links):
        path = []
        while start in links:
            if start in path:
                for key in path[path.index(start):]:
                    del links[key]
                break
            path.append(start)
            start = links[start]
    return links


def _attachments(sightings):
    """Resolve each MAC independently of API response order."""
    groups = {}
    for parent, row in sightings:
        key = mac(row.get("mac"))
        if not key or not _online(row):
            continue
        medium = str(row.get("connection_type")).lower()
        rank = (str(row.get("online")).lower() in ("true", "1", "online"),
                2 if medium.startswith("band") else int(medium == "wired"))
        groups.setdefault(key, []).append((rank, parent, row))
    for items in groups.values():
        best = max(score for score, _, _ in items)
        winners = [(p, r) for score, p, r in items if score == best]
        parent, row = min(winners, key=lambda item: item[0] or "")
        if len({p for p, _ in winners}) > 1:
            parent, row = None, row.copy()
            row["ambiguous"] = True
            for field in ("connection_type", "interface"):
                if any(r.get(field) != row.get(field) for _, r in winners):
                    row.pop(field, None)
        yield parent, row


async def mesh_snapshot(api, *, discovery_only=False, previous=None):
    async with asyncio.timeout(DECO_NODES_TIMEOUT):
        nodes = await api.async_list_devices()
    master = next(n for n in nodes if n.get("role")=="master" and mac(n.get("mac")))
    devices, clients, readings = {}, {}, {}
    online = []
    for n in nodes:
        key = mac(n.get("mac"))
        if not key:
            continue
        active = n is master or n.get("group_status")=="connected"
        if active:
            online.append(n)
        signal = n.get("signal_level") or {}
        attrs = dict(device_type="deco", master=n is master, connection_type=n.get("connection_type"),
                     parent_mac=None, deco_model=n.get("device_model"),
                     firmware=n.get("software_ver"), internet=n.get("inet_status"),
                     signal_band5=signal.get("band5"), signal_band2_4=signal.get("band2_4"),
                     backhaul_speed=n.get("backhaul_speed", n.get("backhual_speed")), bssid_5g=n.get("bssid_5g"))
        devices[key]=dict(MacAddress=key, HostName=clean(n.get("custom_nickname") or n.get("nickname") or n.get("device_model")),
                          IpAddress=n.get("device_ip"), connected=active, attrs=attrs)
    for child, parent in _uplinks(online).items():
        devices[child]["attrs"]["parent_mac"] = parent
    readings["nodes"] = ("Online mesh nodes", len(online), None, {"total": len(devices)})
    out = snapshot(master.get("device_model"), master.get("software_ver"),
                   readings, list(devices.values()), complete=False)
    out.update(station_count=None, mac=mac(master["mac"]))
    if discovery_only:
        readings["coverage"] = ("Client location", "Loading", None, {})
        return out

    previous = previous or {}
    answered = set()
    # A slow response must not starve the same satellites every cycle.
    start = previous.get("node_cursor", 0) % len(online)
    out["node_cursor"] = (start + 1) % len(online)
    sightings, coverage, retry_after = await _client_list(
        api, online[start:] + online[:start], previous.get("retry_per_node", 0), answered
    )
    out["retry_per_node"] = retry_after
    details = {"nodes_queried_successfully":len(answered), "nodes_online":len(online)}
    readings["coverage"] = ("Client location", coverage, None, details)
    radios = {}
    for node in online:
        for field in ("mac", "bssid_2g", "bssid_5g", "bssid_6g"):
            if bssid := mac(node.get(field)):
                radios.setdefault(bssid, set()).add(mac(node["mac"]))
    prior = previous.get("locations", {})
    locations = out["locations"] = {}
    now = monotonic()
    for parent,r in _attachments(sightings):
        key=mac(r.get("mac"))
        if not key or key in devices or not _online(r):
            continue
        link=r.get("connection_type")
        # Only use identifiers matching a unique active node in this mesh.
        exact = set()
        for field in ("deco_mac", "ap_mac", "bssid"):
            exact.update(radios.get(mac(r.get(field)), ()))
        if len(exact) == 1 and not parent and str(link).lower().startswith("band"):
            parent = exact.pop()
            r = dict(r, ambiguous=False)
        if parent:
            locations[key] = (parent, now, link)
        elif key in prior and not r.get("ambiguous"):
            old, stamp, medium = prior[key]
            if (old not in answered and old in devices and devices[old]["connected"]
                    and 0 <= now - stamp < 180 and (not link or medium == link)):
                locations[key] = prior[key]
        clients[key]=dict(MacAddress=key,HostName=clean(r.get("name")),IpAddress=r.get("ip"),
            attrs=dict(device_type="client", deco_mac=parent, connection_type=link,
                       ap_conflict=bool(r.get("ambiguous")),
                       access_point=devices.get(parent, {}).get("HostName") if str(link).startswith("band") else None, interface=r.get("interface"),
                       down_kilobytes_per_s=number(r.get("down_speed"),8), up_kilobytes_per_s=number(r.get("up_speed"),8)))
        if not parent and key in locations:
            clients[key]["attrs"]["previous_node"] = locations[key][0]
            clients[key]["attrs"]["previous_age"] = int(now - locations[key][1])
    details.update(located=sum(bool(c["attrs"]["deco_mac"]) for c in clients.values()),
                   last_known=sum("previous_node" in c["attrs"] for c in clients.values()),
                   total_clients=len(clients))
    out["stations"].extend(clients.values())
    if coverage in ("Partial", "Unavailable"):
        return out
    out.update(station_count=len(clients), tables=["wlan"])
    for direction in ("down","up"):
        rates=[r["attrs"][direction+"_kilobytes_per_s"] for r in clients.values()]
        if all(v is not None for v in rates):
            readings["total_"+direction]=("Client "+direction+"load",round(sum(rates)*.008,3),"Mbps",{})
    try:
        async with asyncio.timeout(DECO_METRICS_TIMEOUT):
            await _optional_readings(api, readings)
    except TimeoutError:
        pass
    return out


async def _optional_readings(api, readings):
    try:
        perf=(await api.async_get_performance())["result"]
        for key,label in (("cpu_usage","CPU load"),("mem_usage","Memory usage")):
            value=number(perf.get(key),.01)
            if value is not None:
                readings[key]=(label,value,"%",{})
    except (LoginInvalidException, LoginForbiddenException):
        raise
    except Exception:
        pass  # Optional on older firmware.
    try:
        mode = await api.async_get_operating_mode()
        readings["mode"] = ("Operating mode", mode, None, {})
        config = await api.async_get_wireless("wlan")
        for band, group in config.items():
            if not band.startswith("band") and band != "iot":
                continue
            for section in ("host", "guest"):
                flag = (group.get(section) or {}).get("enable")
                if flag is not None:
                    enabled = str(flag).lower() in ("true","1","on","enable","enabled")
                    readings[f"wifi_{band}_{section}"] = (
                        f"{band} {section} Wi-Fi", "On" if enabled else "Off", None, {}
                    )
    except (LoginInvalidException, LoginForbiddenException):
        raise
    except Exception:
        pass  # Wireless status is optional and never retained as raw configuration.
