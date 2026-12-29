<div align="center">

<img src="custom_components/nexus_data_hive/brand/icon.png" width="92" alt="Nexus Data Hive network hexagon">

# Nexus Data Hive

**See which devices are connected to your Huawei or TD Tech access point in Home Assistant.**

[![Release](https://img.shields.io/github/v/release/bracebishop-cell/Nexus-Data-Hive?color=36c5aa&label=release)](https://github.com/bracebishop-cell/Nexus-Data-Hive/releases/latest)
[![Home Assistant](https://img.shields.io/badge/Home_Assistant-2025.1%2B-28a9df)](https://www.home-assistant.io/)
[![Polling interval](https://img.shields.io/badge/local_polling-90_seconds-756ae8)](docs/entities.md)

[![Install via Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=bracebishop-cell&repository=Nexus-Data-Hive&category=integration)
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bracebishop-cell&repository=Nexus-Data-Hive&category=integration)

[Quick start](#quick-start) · [Sensor guide](docs/entities.md) · [Troubleshooting](docs/setup.md) · [Releases](https://github.com/bracebishop-cell/Nexus-Data-Hive/releases)

</div>

![Example of a HiLink access point reporting 14 LAN records, four Wi-Fi users and three identified stations](docs/readings.svg)

*Illustrative readings. In this example the access point reports four Wi-Fi users but only supplies enough detail to create three trackers.*

## What you can see

- **Wi-Fi clients** — Track individual stations and inspect signal strength, band and network name when the firmware provides them.
- **Access point health** — Check both radios, uptime, firmware and the last successful poll.
- **Data quality** — Compare the Wi-Fi count with the clients the access point identifies. A shared LAN can include devices connected elsewhere.

Nexus Data Hive reads the local HiLink API directly. It runs independently and leaves your router settings unchanged. Huawei and TD Tech firmware varies. IC5980 testing used simulated responses. Check [compatibility and setup](docs/setup.md) before switching integrations.

## Quick start

1. Open the HACS link above or add `https://github.com/bracebishop-cell/Nexus-Data-Hive` under **HACS → Custom repositories → Integration**.
2. Download **Nexus Data Hive**. Pause other Huawei integrations polling the same device to avoid competing web sessions.
3. Restart Home Assistant and [add Nexus Data Hive](https://my.home-assistant.io/redirect/config_flow_start/?domain=nexus_data_hive).
4. Enter the access point’s private IPv4 address and local web login. Prefer HTTPS with a trusted certificate. A bare IP uses unencrypted HTTP.
5. Check **Last successful poll** and **Association data** on the device page. [Interpret your readings](docs/entities.md).

## See clients on your network map

[Nexus Flow 1.3.0 or later](https://github.com/bracebishop-cell/Nexus-Flow) discovers Data Hive automatically. Open **Setup** to confirm the uplink. Assign a dedicated MikroTik interface only when that cable serves this access point alone. Leave it blank for a shared switch.

[Report a compatibility issue](https://github.com/bracebishop-cell/Nexus-Data-Hive/issues/new/choose) · [Browse the integration](custom_components/nexus_data_hive)
