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
