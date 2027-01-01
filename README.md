<div align="center">

<img src="https://raw.githubusercontent.com/bracebishop-cell/Nexus-Data-Hive/main/custom_components/nexus_data_hive/brand/icon.png" width="88" height="88" alt="Nexus Data Hive icon">

# Nexus Data Hive

**Collect MikroTik, TP-Link Deco and Huawei network data in one read-only Home Assistant integration.**

[![Latest release](https://img.shields.io/github/v/release/bracebishop-cell/Nexus-Data-Hive?color=2587e5&label=release)](https://github.com/bracebishop-cell/Nexus-Data-Hive/releases/latest)
[![Home Assistant](https://img.shields.io/badge/Home_Assistant-2025.1%2B-168abb)](https://www.home-assistant.io/)
[![Integration checks](https://github.com/bracebishop-cell/Nexus-Data-Hive/actions/workflows/release.yml/badge.svg?branch=main)](https://github.com/bracebishop-cell/Nexus-Data-Hive/actions/workflows/release.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-228666)](LICENSE)

[![Install via Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=bracebishop-cell&repository=Nexus-Data-Hive&category=integration)
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bracebishop-cell&repository=Nexus-Data-Hive&category=integration)

[Quick start](#quick-start) · [Setup](docs/setup.md) · [Updates](docs/updates.md) · [Troubleshooting](docs/troubleshooting.md) · [Releases](https://github.com/bracebishop-cell/Nexus-Data-Hive/releases)

</div>

![Example of a HiLink access point reporting 14 LAN records, four Wi-Fi users and three identified stations](https://raw.githubusercontent.com/bracebishop-cell/Nexus-Data-Hive/main/docs/readings.svg)

*Illustrative readings. In this example the access point reports four Wi-Fi users but only supplies enough detail to create three trackers.*

## Quick start

Pair with Nexus Flow 1.5.0 for [shared monitoring](docs/setup.md#shared-monitoring-with-nexus-flow-150). Hive runs the network checks. Flow provides the interactive topology and settings.

1. Open the HACS link above or add `https://github.com/bracebishop-cell/Nexus-Data-Hive` under **HACS → Custom repositories → Integration**.
2. Download **Nexus Data Hive**. Pause other vendor integrations polling the same device to avoid competing web sessions.
3. Restart Home Assistant and [add Nexus Data Hive](https://my.home-assistant.io/redirect/config_flow_start/?domain=nexus_data_hive).
4. Choose MikroTik, TP-Link Deco or Huawei. Add each connection separately using the [setup guide](docs/setup.md).
5. Check **Last successful poll** for each source. Run **Nexus Data Hive → Get network inventory** in Developer tools → Actions for the combined device list.

## What you can see

- **MikroTik** — RouterOS resources, interface rates and errors, Wi-Fi registrations, bridge ports, ARP and DHCP evidence.
- **TP-Link Deco** — Mesh nodes and backhaul, connected clients, upload and download rates, CPU, memory and supported Wi-Fi status.
- **Shared inventory** — One result per observed MAC address, with source status and separate observations.

- **Wi-Fi clients** — Track individual stations and inspect signal strength, band and network name when the firmware provides them.
- **Access point health** — Check both radios, uptime, firmware and the last successful poll.
- **Data quality** — Compare the Wi-Fi count with the clients the access point identifies. A shared LAN can include devices connected elsewhere.

Hive connects directly to each local API. It runs independently and leaves your router settings unchanged. Huawei and TD Tech firmware varies. IC5980 testing used simulated responses. Check [compatibility and setup](docs/setup.md) before switching integrations.


## See clients on your network map

[Nexus Flow 1.4.0 or later](https://github.com/bracebishop-cell/Nexus-Flow) discovers Data Hive automatically. Open **Setup** to confirm the uplink. Assign a dedicated MikroTik interface only when that cable serves this access point alone. Leave it blank for a shared switch.

[Report a compatibility issue](https://github.com/bracebishop-cell/Nexus-Data-Hive/issues/new/choose) · [Browse the integration](custom_components/nexus_data_hive)

## Installation and support

For a manual install, open [Releases](https://github.com/bracebishop-cell/Nexus-Data-Hive/releases) and follow the [installation and rollback guide](docs/updates.md). To register the repository manually, use `https://github.com/bracebishop-cell/Nexus-Data-Hive` with category **Integration**.

[Add Nexus Data Hive to Home Assistant](https://my.home-assistant.io/redirect/config_flow_start/?domain=nexus_data_hive) · [Report a problem](https://github.com/bracebishop-cell/Nexus-Data-Hive/issues/new/choose) · [Development checks](AGENTS.md)

## License

[MIT](LICENSE) covers the original project code. Third-party components retain their own licences.

The local Deco API is adapted from [dkwolf1/ha-deco 4.9.2](https://github.com/dkwolf1/ha-deco) under its [MIT licence](custom_components/nexus_data_hive/deco/LICENSE). RouterOS collection builds on Nexus Flow's reader using librouteros. [MikroTik Extended](https://github.com/Csontikka/ha-mikrotik-extended) informed feature selection.
