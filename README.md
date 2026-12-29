# Nexus Data Hive

A standalone Home Assistant integration for Huawei and TD Tech access points with the HiLink web API. Monitor the AP locally, see which clients it identifies, and compare reported counts with actual station records. Works independently or with [Nexus Flow](https://github.com/bracebishop-cell/Nexus-Flow).

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bracebishop-cell&repository=Nexus-Data-Hive&category=integration)

## Install with HACS

1. Open HACS → ⋮ → Custom repositories. Add `https://github.com/bracebishop-cell/Nexus-Data-Hive` as an **Integration**.
2. Download Nexus Data Hive. Disable other Huawei polling integrations for the same device to avoid competing web sessions. Keep the old configuration until the new one works.
3. Restart Home Assistant and open [Add Nexus Data Hive](https://my.home-assistant.io/redirect/config_flow_start/?domain=nexus_data_hive).
4. Enter the AP's private IPv4 address and local web credentials. Prefer an HTTPS URL with a trusted certificate. A bare address uses unencrypted HTTP. Use the final address with any required port. Redirects are rejected.
5. Check **Last successful poll** and **Association data**. Update automations that used your old sensor IDs.

## What you get

The reader polls every 90 seconds. Ten sensors cover station counts, reported Wi-Fi users, active LAN records, association data quality, two radios, firmware, model, uptime and the last successful poll. Individual Wi-Fi clients receive device trackers. A tracker represents association with this AP and can go away when the device roams.

A successful login does not guarantee the firmware exposes all these fields. The IC5980 tests used simulated responses. No other Huawei Home Assistant integration is required.

## Topology

Nexus Flow 1.3.0 or newer discovers Nexus Data Hive automatically. Check the uplink in Setup before relying on inferred paths.
## Reading the results

- The router can include unrelated LAN devices in its host table. Nexus Data Hive only attaches Wi-Fi clients reported by a wireless host list or an active LAN record with a wireless interface. The number of identified clients may differ from the firmware's aggregate Wi-Fi count. Some firmwares omit client identities entirely.
- Nexus Flow lists devices that MikroTik learned on the same bridge port and VLAN. If the cable is dedicated to this AP, set the gateway uplink and dedicated interface in Setup. Unambiguous same-port peers may then appear on an inferred path. This does not establish the final Wi-Fi or Ethernet medium. Leave the dedicated interface blank for a shared switch.
- Login and logout are the only intended session changes. No router settings, SMS or traffic payloads are needed. The integration uses the open-source huawei-lte-api library, and Home Assistant must be able to install it. Some firmware permits one session only. If login fails, close the web UI and disable other pollers before retrying.

## Compatibility

Install version 1.0.1 or newer. The Home Assistant domain is `nexus_data_hive`. The initial 1.0.0 preview used a different folder. Use the [issue tracker](https://github.com/bracebishop-cell/Nexus-Data-Hive/issues) for firmware-specific reports and omit credentials and network identifiers.
