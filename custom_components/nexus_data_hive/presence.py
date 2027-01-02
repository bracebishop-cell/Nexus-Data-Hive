"""Bounded presence checks for existing RouterOS IPv4 neighbours only."""
from collections import defaultdict
from time import monotonic

from .routeros import mac_key, normalize, plain_host, yes


def candidates(tables, router):
    hosts = normalize(tables)
    owners = defaultdict(set)
    targets = set()
    for row in tables.get("arp", []):
        ip = row.get("address")
        key = mac_key(row.get("mac-address"))
        interface = row.get("interface")
        if not key or not ip or yes(row.get("disabled")):
            continue
        owners[ip].add(key)
        h = hosts.get(key)
        if (not h or h.get("online") or h.get("ip") != ip or ip == router
                or not interface or not plain_host(ip)
                or row.get("status") in ("failed", "incomplete", "permanent")):
            continue
        targets.add((key, ip, interface))
    return sorted(t for t in targets if len(owners[t[1]]) == 1)


class Presence:
    def __init__(self):
        self.cursor = 0
        self.retry = 0
        self.confirmed = {}
        self.state = "Starting"

    def check(self, api, tables, router):
        now = monotonic()
        targets = candidates(tables, router)
        eligible = set(targets)
        self.confirmed = {key: ts for key, ts in self.confirmed.items()
                          if key in eligible and 0 <= now - ts < 120}
        attempted = replies = 0
        if now >= self.retry:
            self.state = "Monitoring" if targets else "Idle"
            for _ in range(min(12, len(targets))):
                if monotonic() - now >= 4:
                    break
                target = targets[self.cursor % len(targets)]
                self.cursor = (self.cursor + 1) % len(targets)
                key, ip, interface = target
                attempted += 1
                try:
                    rows = list(api("/ping", address=ip, interface=interface,
                                    count=1, interval="250ms", **{"arp-ping":"yes"}))
                except Exception as exc:
                    self.state = "Permission denied" if "permission" in str(exc).lower() else "Unavailable"
                    self.retry = monotonic() + 300
                    break
                hosts = {mac_key(r.get("host")) for r in rows if not r.get("status")
                         and ("time" in r or str(r.get("received")) == "1")}
                hosts.discard("")
                if hosts == {key}:
                    self.confirmed[target] = monotonic()
                    replies += 1
                elif hosts:
                    self.confirmed.pop(target, None)
        return {"state":self.state, "eligible":len(targets), "attempted":attempted,
                "replies":replies, "recent":len(self.confirmed),
                "verified":{t[0]:int(monotonic()-stamp) for t, stamp in self.confirmed.items()}}
