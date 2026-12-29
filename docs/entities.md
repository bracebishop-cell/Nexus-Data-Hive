# Reading your access point

[Back to Nexus Data Hive](../README.md) · [Troubleshooting](setup.md)

Start with **Last successful poll**. If the time is current, check **Association data** before drawing conclusions from the counts.

| Sensor | What to look for |
| --- | --- |
| Identified Wi-Fi clients | Unique clients with wireless evidence. A missing list can leave this value unknown. |
| Reported Wi-Fi users | Aggregate count supplied by the firmware. |
| Active LAN records | Active hosts visible in the LAN table, possibly including devices on other access points. |
| Association data | How much of the station list is visible. The `readable_tables` attribute lists responding sources. |
| 2.4 GHz radio | Reported state of the lower-frequency radio. |
| 5 GHz radio | Reported state of the higher-frequency radio. |
| Uptime | Time since the access point booted, in seconds. |
| Last successful poll | Time of the most recent successful read. |
| Model | Product identifier supplied by the device. |
| Firmware | Software version to include in a compatibility report. |

## Association data

| State | Meaning |
| --- | --- |
| Wi-Fi clients identified | Wireless records are available. Any available aggregate count agrees. |
| Count mismatch | Some stations were identified and their count differs from the reported total. Check again after the next poll. |
| No identified stations | The station list responded, but no qualifying records were found. |
| Station list unavailable | The station list could not be read and no usable wireless records were found elsewhere. |

## Trackers and roaming

A tracker follows a device on this access point. A phone can disappear here while remaining at home on another access point. Check multiple sources before using this signal for presence automations.

When available, tracker attributes include `associated_ssid`, `rssi`, `band` and `evidence`. Nexus Flow may also infer a shared path from a dedicated bridge port and VLAN. That path alone cannot establish whether the final hop is wireless.
