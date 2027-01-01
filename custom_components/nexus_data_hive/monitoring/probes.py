"""Bounded, scheduled and focused local ICMP measurements."""

import asyncio
from time import time, monotonic
from collections import Counter
from ipaddress import IPv4Address, IPv4Network
from .sources import mac_key


def local(ip):
    try:
        v = IPv4Address(ip)
    except ValueError:
        return False
    return any(
        v in IPv4Network(c) for c in ("10.0.0.0/8", "192.168.0.0/16", "172.16.0.0/12")
    ) and int(v) % 256 not in (0, 255)


async def measure(ip, count):
    from icmplib import async_ping, SocketPermissionError, ICMPLibError

    try:
        async with asyncio.timeout(2 if count == 1 else 6):
            for privileged in (False, True):
                try:
                    r = await async_ping(
                        ip, count=count, interval=0.35, timeout=1, privileged=privileged
                    )
                    break
                except SocketPermissionError:
                    if privileged:
                        raise
            if not r.packets_sent:
                raise OSError()
            return {
                "loss": round(100 * (1 - r.packets_received / r.packets_sent), 1),
                "latency": round(r.avg_rtt, 2) if r.packets_received else None,
            }
    except (ICMPLibError, OSError, TimeoutError):
        return {"error": "ICMP unavailable on this host"}


class FocusChecks:
    """One echo per panel request. No background job or queued work."""

    def __init__(self, shared=None):
        self.shared = shared
        self.hits = {}
        self.targets = {}
        self.updated = 0
        self.running = set()
        self.last = {}

    def refresh(self, nodes):
        counts = Counter(n.get("ip") for n in nodes if n.get("ip"))
        self.targets = {
            n["id"]: n["ip"]
            for n in nodes
            if not n.get("address_conflict")
            and n.get("ip")
            and counts[n["ip"]] == 1
            and local(n["ip"])
        }
        self.hits = {key: value for key, value in self.hits.items() if key in self.targets}
        self.updated = monotonic()
        self.last = {ip: t for ip, t in self.last.items() if self.updated - t < 2}

    async def once(self, key, expected):
        ip = self.targets.get(key)
        now = monotonic()
        if not ip or ip != expected or now - self.updated > 25:
            return {"error": "Waiting for a unique private device address"}
        if (
            len(self.running) >= 4
            or ip in self.running
            or now - self.last.get(ip, -10) < 1
        ):
            return {"busy": True}
        self.running.add(ip)
        self.last[ip] = now
        try:
            path = self.shared.targets.get(key) if self.shared else None
            result = await measure(ip, 1)
            if (path and path[0] == ip and self.shared.targets.get(key) == path
                    and self.targets.get(key) == ip and result.get("latency") is not None
                    and result.get("loss") == 0):
                old, stamp, samples = self.hits.get(key, (None, 0, []))
                if old != path or now - stamp > 6:
                    samples = []
                samples = (samples + [result["latency"]])[-3:]
                self.hits[key] = path, now, samples
                if len(samples) == 3:
                    self.shared.recent[key] = dict(
                        latency=round(sum(samples)/3, 2), loss=0, ip=ip,
                        ts=int(time()), last_reply=int(time()), automatic=True, focused=True,
                    )
                    self.shared.attempts[key] = monotonic()
            else:
                self.hits.pop(key, None)
            return result
        finally:
            self.running.discard(ip)


async def confirmed_measurement(ip, current):
    """Retry total loss twice. Local ICMP errors are never evidence of an outage."""
    for attempt in range(1, 4):
        if not current():
            return None
        result = await measure(ip, 3)
        if result.get("loss") != 100 or result.get("error"):
            break
    if not current():
        return None
    return dict(result, attempts=attempt, ip=ip, ts=int(time()))


def with_reply(result, previous):
    if result.get("latency") is not None:
        result["last_reply"] = result["ts"]
    elif previous and previous.get("ip") == result["ip"] and previous.get("last_reply"):
        result["last_reply"] = previous["last_reply"]
    return result


class Probes:
    def __init__(self):
        self.results = {}
        self.busy = False
        self.auto_busy = False
        self.targets = {}
        self.recent = {}
        self.attempts = {}

    async def run_auto(self):
        """Rotate the oldest known paths first, sharing results across panels."""
        if self.auto_busy:
            return
        self.auto_busy = True
        try:
            now = monotonic()
            due = sorted(
                (
                    key
                    for key in self.targets
                    if key not in self.attempts or now - self.attempts[key] >= (
                        15 if self.recent.get(key, {}).get("loss", 0) == 100 else 55
                    )
                ),
                key=lambda key: self.attempts.get(key, -1),
            )[:12]
            pool = asyncio.Semaphore(4)

            async def read(key, path):
                async with pool:
                    if self.targets.get(key) != path:
                        return
                    if self.attempts.get(key, -1) > now:
                        return
                    self.attempts[key] = now
                    result = await confirmed_measurement(
                        path[0], lambda: self.targets.get(key) == path and self.attempts.get(key) == now
                    )
                    if result is not None:
                        result["automatic"] = True
                        self.recent[key] = with_reply(result, self.recent.get(key))

            await asyncio.gather(*(read(k, self.targets[k]) for k in due))
        finally:
            self.auto_busy = False

    def refresh_paths(self, nodes, opts, counts, enabled):
        paths = {}
        for n in nodes if enabled else ():
            key, ip = n["id"], n.get("ip")
            opt = opts.get(key, opts.get(n.get("also"), {}))
            if (
                not ip
                or counts[ip] != 1
                or not local(ip)
                or n.get("address_conflict")
                or opt.get("ping")
                or (opt.get("latency_sensor") and opt.get("loss_sensor"))
                or (
                    n.get("role") == "client"
                    and n.get("status") != "Online"
                    and not n.get("arp_match")
                )
            ):
                continue
            paths[key] = (
                ip,
                mac_key(n.get("mac")),
                n.get("parent"),
                n.get("observed_port"),
                n.get("health", {}).get("port"),
                n.get("link"),
            )
        for key, path in self.targets.items():
            if paths.get(key) != path:
                self.attempts.pop(key, None)
                self.recent.pop(key, None)
        self.targets = paths

    async def run(self, opts):
        if self.busy:
            return
        self.busy = True
        try:
            pool = asyncio.Semaphore(4)

            async def read(k, ip):
                async with pool:
                    info = await confirmed_measurement(ip, lambda: (k, ip) in targets)
                    if info is not None:
                        self.results[k] = with_reply(info, self.results.get(k))

            targets = [
                (k, o["ip"])
                for k, o in opts.items()
                if o.get("ping") and local(o.get("ip"))
            ][:48]
            self.results = {
                k: v for k, v in self.results.items() if (k, v["ip"]) in targets
            }
            await asyncio.gather(*(read(k, ip) for k, ip in targets))
        finally:
            self.busy = False

    def attach(self, nodes, opts, rows, now, metric, enabled=True):
        from collections import Counter

        lookup = {r["id"]: r for r in rows}
        counts = Counter(n.get("ip") for n in nodes)
        self.refresh_paths(nodes, opts, counts, enabled)
        automatic = {}
        for row in rows:
            ip = row.get("ping_host")
            field = {"round_trip_time_avg": "latency", "loss": "loss"}.get(
                row.get("ping_key")
            )
            if (
                row.get("source") != "ping"
                or not field
                or not ip
                or counts[ip] != 1
                or not local(ip)
                or row["a"].get("restored")
                or not 0 <= now - (row.get("reported") or 0) < 150
            ):
                continue
            pair = metric(row)
            if (
                not pair
                or pair[1] != ("ms" if field == "latency" else "%")
                or (field == "loss" and pair[0] > 100)
            ):
                continue
            old = automatic.get((ip, field))
            if not old or old["reported"] < row["reported"]:
                automatic[ip, field] = row
        for n in nodes:
            o = opts.get(n["id"], opts.get(n.get("also"), {}))
            result = self.results.get(n["id"], {})
            p = {}
            if o.get("ping"):
                if result.get("ip") == o.get("ip") and now - result.get("ts", 0) < 150:
                    p = dict(result)
                else:
                    p["error"] = "Waiting for ICMP"
            elif recent := self.recent.get(n["id"]):
                if 0 <= now - recent["ts"] < 150:
                    p = dict(recent)
            for k, unit in (("latency", "ms"), ("loss", "%")):
                sensor = o.get(k + "_sensor") or automatic.get(
                    (n.get("ip"), k), {}
                ).get("id")
                r = lookup.get(sensor)
                pair = metric(r)
                if (
                    pair
                    and not r["a"].get("restored")
                    and pair[1] == unit
                    and (k != "loss" or pair[0] <= 100)
                    and (
                        not p.get("ts")
                        or (p.get("automatic") and o.get(k + "_sensor"))
                        or (r.get("reported") or 0) > p["ts"]
                    )
                ):
                    p[k] = pair[0]
                    p[k + "_source"] = sensor
                elif p.get(k) is not None:
                    p[k + "_source"] = "ICMP"
                elif sensor:
                    p[k + "_source"] = "Check sensor or unit"
            if p.get("latency") is not None and p.get("loss") is not None:
                p.pop("error", None)
            n["probe"] = p
            health = n["health"]
            for k, unit, limit in (("latency", "ms", 100), ("loss", "%", 2)):
                if p.get(k) is None:
                    continue
                health["data"].append(f"HA path {k} {p[k]} {unit}")
                if p[k] > limit:
                    health["issues"].append(
                        "No ICMP replies"
                        if k == "loss" and p[k] == 100 and p[k + "_source"] == "ICMP"
                        else "High device " + k
                    )
                    if health["grade"] in ("OK", "Unknown"):
                        health["grade"] = "Warning"
                elif health["grade"] == "Unknown":
                    health["grade"] = "OK"
            if (
                n["status"] == "Unknown"
                and p.get("latency_source") == "ICMP"
                and p.get("latency") is not None
            ):
                n["status"] = "Online"
