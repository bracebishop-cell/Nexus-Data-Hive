# Troubleshoot Nexus Data Hive

[Setup](setup.md) · [Understanding sensors](entities.md)


| Symptom | Next step |
| --- | --- |
| Address rejected | Enter a private IPv4 address, optionally with scheme and port. Use the final URL without a path. Redirects are rejected. |
| Cannot connect | Check LAN reachability from Home Assistant. For HTTPS, confirm the certificate is trusted and matches the address. |
| Login rejected or locked | Pause competing pollers, check the local web credentials and wait for any lockout to expire before retrying. |
| Poll succeeds but no trackers appear | Connect a phone directly to this access point. Wait for the next 90-second poll and inspect **Association data**. Some firmware exposes only totals. |
| Old automations stopped updating | Point them at the new entities. Keep the previous integration disabled until you have checked the replacement. |

For [firmware reports](https://github.com/bracebishop-cell/Nexus-Data-Hive/issues/new/choose), include your model, firmware, operating mode and association state. Remove IP addresses, MAC addresses, SSIDs, serial numbers, passwords, cookies and tokens.

## Router and mesh connections

- If RouterOS fails, confirm the IP, API service and read permissions. Ports 8728 and 8729 use different transports. Missing optional tables do not require enabling write access.
- If Deco fails, use the main unit and the final URL. Pause other web sessions. Verify any HTTPS fingerprint independently. A mesh-only result means the firmware could not provide reliable per-node lists.
- If a client appears twice, compare its MAC on both trackers. Run the combined inventory action to see a single record per MAC. Change saved automations manually when replacing vendor entities.

For paired monitoring use Flow 1.5.0 and Hive 1.2.0 together. Restart Home Assistant after updating both. Check the individual source timestamps before checking the dashboard. Disable the separate Flow API login once Hive has your router.

A missing ICMP reply can also mean the client is asleep or blocking ping. Check the recorded last reply and physical interface status separately. Source readings expire after 150 seconds for Deco and MikroTik or 300 seconds for Huawei.

### Deco setup cancelled during client discovery

Update Hive to 1.2.2 or later, restart Home Assistant and keep the existing entry. Pause competing Deco integrations or web sessions. Check Last successful poll and Client location. Per node means individual units responded. Mesh only means clients were returned without reliable location. Hive waits five minutes before trying individual nodes again. Partial or Unavailable means the scan was incomplete. The next regular poll retries.

The main node list has a 15-second limit. Client discovery has a separate 12-second budget plus up to six seconds for a mesh-wide fallback. Optional diagnostics have six seconds. An external cancellation during shutdown or reload still stops the task. If the entry repeatedly fails before the node list loads, check the main unit's local address, authentication and certificate settings.

### Missing client locations

Mixed coverage means several lists contributed. When multiple radios report the same client with equal confidence, Hive leaves its location unknown until they agree. Check again after the next poll.

### Presence and roaming

Idle means there are no uncertain neighbours eligible for ARP. Permission denied or Unavailable pauses active requests for five minutes while passive polling continues. ARP can confirm local presence but cannot identify a wireless access point. A mesh-wide client list may lack location. Conflicting AP reports can occur during roaming. Wait for the next successful node polls before assigning a manual path.

A previous node is reported separately for up to three minutes when a client remains in the mesh list but that node did not answer. A new attachment replaces it immediately. Check nodes_queried_successfully against nodes_online in the Client location sensor.
