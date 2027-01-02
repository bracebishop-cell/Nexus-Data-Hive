# Setup and troubleshooting

[Quick start](../README.md#quick-start) · [Sensor guide](entities.md)
## One Hive, multiple sources

Install Nexus Data Hive once. Under **Settings → Devices & services → Add integration**, select Nexus Data Hive once per source. Each connection has its own credentials and last successful poll. Hive works without Nexus Flow or separate vendor integrations. Use Flow 1.4.0 or newer for the map.

### MikroTik RouterOS 7

Use the router's private IPv4 address without a URL prefix. Use a dedicated read-only account with API access. API-SSL on 8729 requires a trusted certificate matching the address. For an isolated trusted LAN with standard API on 8728, select the unencrypted API checkbox. This sends credentials in clear text. Limit access to the Home Assistant host. No write rights are required.

Hive checks RouterOS every 45 seconds. Rates need two samples. Port attributes include available speed, errors, drops and PoE. Resource and health sensors depend on model. Optional counts cover leases, neighbours, active PPP sessions, WireGuard peers, containers, queues, filter rules and Netwatch. A bound lease alone does not establish presence. Bridge learning can persist briefly after a client leaves.

### TP-Link Deco

Add the main Deco once per mesh with its final local web URL, admin username and owner password. Pause other Deco pollers first. Prefer trusted HTTPS. For a self-signed certificate use its independently verified SHA-256 fingerprint with HTTPS. A bare address selects unencrypted HTTP. Redirects are blocked.

Hive reads the node and client lists every 45 seconds. Node trackers include available parent, signal, model, firmware and backhaul details. Client tracker attributes include attachment and traffic. A global client list does not prove which node serves a client. Wireless status, operating mode and performance depend on firmware.

### Combined inventory

In **Developer tools → Actions** run **nexus_data_hive.get_inventory** as an administrator. It reads saved observations without making network requests. It groups online stations and mesh nodes by MAC, preserves conflicting IP reports and lists source status separately. Private MAC randomisation can create separate records. Unavailable or stale reports are excluded after failure or expiry (150 seconds for MikroTik and Deco, 300 seconds for Huawei). Per-source Home Assistant trackers remain separate.

Keep previous integrations disabled until you verify the results. Update manual entity references before uninstalling them. Flow prioritises the matching Hive router when loaded. Disable Flow's direct connection for a single Hive router to avoid start-up polling.

## Huawei / TD Tech


Use Home Assistant 2025.1 or later and a device with a compatible HiLink web API. Use version 1.0.1 or later for the `nexus_data_hive` domain. The 1.0.0 preview used a different folder.

For a manual install, copy [the integration folder](../custom_components/nexus_data_hive) to `config/custom_components/nexus_data_hive`, restart Home Assistant and add the integration under **Settings → Devices & services**. Choose one installation method.

## Connection checks

| Symptom | Next step |
| --- | --- |
| Address rejected | Enter a private IPv4 address, optionally with scheme and port. Use the final URL without a path. Redirects are rejected. |
| Cannot connect | Check LAN reachability from Home Assistant. For HTTPS, confirm the certificate is trusted and matches the address. |
| Login rejected or locked | Pause competing pollers, check the local web credentials and wait for any lockout to expire before retrying. |
| Poll succeeds but no trackers appear | Connect a phone directly to this access point. Wait for the next 90-second poll and inspect **Association data**. Some firmware exposes only totals. |
| Old automations stopped updating | Point them at the new entities. Keep the previous integration disabled until you have checked the replacement. |

For [firmware reports](https://github.com/bracebishop-cell/Nexus-Data-Hive/issues/new/choose), include your model, firmware, operating mode and association state. Remove IP addresses, MAC addresses, SSIDs, serial numbers, passwords, cookies and tokens.

## Shared monitoring with Nexus Flow 1.5.0

Hive 1.2.0 provides the monitoring session. Flow supplies the selected devices and saved monitoring preferences. Existing choices for SNMP, DNS, link checks, WAN diagnostics and traffic exports are preserved. Optional services remain opt-in. The session follows the loaded Flow integration and ends when Flow unloads. The three vendor connections and combined inventory run independently of that session.

### Link checks

Each check sends three pings. If none reply, Hive retries up to twice before publishing total loss. A local ICMP error stops retries. The last reply time applies to the current monitored path and resets when the automatic path changes.

### Deco startup in 1.2.2

The node list loads first. Client location shows Loading until the first background scan completes. Connected clients and traffic totals can be unknown during this time. The normal polling interval remains 45 seconds.

### Client discovery

Allow the first background poll to finish after setup. Hive combines individual Deco responses with mesh-wide observations. RouterOS CAPsMAN registration data is optional and read-only.

### Active ARP and wireless associations

Hive 1.3.0 enables local ARP checks for existing and new MikroTik entries. Use Reconfigure to turn them off. The first poll is passive. Later polls check up to 12 uncertain private IPv4 neighbours on their recorded interfaces, rotating through the list. No subnet sweep runs. Hive sends one ARP request per eligible target and accepts only the expected MAC. A recent reply can cover a missed poll for up to two minutes. The router configuration is unchanged.

The Active ARP checks sensor reports attempts, matching replies and recent confirmations. RouterOS ping requires test permission, which also allows other diagnostic tools. Keep passive monitoring if the account must remain restricted. Hive never changes account permissions.

With Flow 1.7.0, open Devices to see the reporting Deco, Huawei AP or MikroTik radio. The get_inventory action includes association, associations, ap_conflict and arp_reply_age when applicable. A radio interface name alone does not identify a physical access point.

### Deco client locations

The Client location sensor includes counts of responding nodes, currently located clients and previous locations. Hive rotates the first node queried each cycle. A unique radio identifier in a mesh-wide wireless response can resolve a missing node.
