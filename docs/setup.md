# Setup and troubleshooting

[Quick start](../README.md#quick-start) · [Sensor guide](entities.md)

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
