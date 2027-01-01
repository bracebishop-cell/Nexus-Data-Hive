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
