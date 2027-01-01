from homeassistant.core import callback
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

FIELDS = {
    "station_count": "Identified Wi-Fi clients",
    "wifi_users": "Reported Wi-Fi users",
    "total_connected": "Active LAN records",
    "coverage": "Association data",
    "wifi24g_status": "2.4 GHz radio",
    "wifi5g_status": "5 GHz radio",
    "uptime": "Uptime",
    "last_updated": "Last successful poll",
    "model_name": "Model",
    "sw_version": "Firmware",
}


async def async_setup_entry(hass, entry, async_add_entities):
    co = entry.runtime_data
    if co.provider.kind == "huawei":
        async_add_entities(Reading(co, k) for k in FIELDS)
        return
    known = set()

    @callback
    def discover():
        fields = {"station_count": "Connected clients", "model_name": "Model",
                  "sw_version": "Firmware", "polled_at": "Last successful poll"}
        values = {k: (v, None, None, {}) for k,v in fields.items()}
        values.update(co.data["readings"])
        additions = [NetworkReading(co,k,v[0],v[2]) for k,v in values.items() if k not in known]
        if additions:
            known.update(values)
            async_add_entities(additions)

    entry.async_on_unload(co.async_add_listener(discover))
    discover()


class Reading(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self.key = key
        self._attr_name = FIELDS[key]
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        self._attr_device_info = coordinator.info
        if key == "last_updated":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        if key == "uptime":
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = "s"

    @property
    def native_value(self):
        return self.coordinator.data.get(self.key)

    @property
    def extra_state_attributes(self):
        if self.key == "coverage":
            return {"readable_tables": self.coordinator.data["tables"]}
        return None


class NetworkReading(Reading):
    def __init__(self, co, key, label, unit):
        super().__init__(co, key)
        self._attr_name = label
        self._attr_native_unit_of_measurement = unit
        if key == "polled_at":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def value(self):
        return self.coordinator.data["readings"].get(self.key)

    @property
    def native_value(self):
        return self.value[1] if self.value else self.coordinator.data.get(self.key)

    @property
    def extra_state_attributes(self):
        return self.value[3] if self.value else None
