"""Hub connectivity for Christmas, plus capability-driven iQ binary sensors."""

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorDeviceClass,
)
from homeassistant.core import callback
from homeassistant.helpers.entity import EntityCategory, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN, DEFAULT_POLL_INTERVAL


async def async_setup_entry(hass, entry, async_add_entities):
    from .providers import setup_platform

    await setup_platform(
        hass, entry, async_add_entities, "binary_sensor", _async_setup_christmas
    )


async def _async_setup_christmas(hass, entry, async_add_entities):
    from .providers import christmas_coordinator

    coordinator = christmas_coordinator(hass, entry)
    seen = set()

    @callback
    def discover():
        entities = []
        for device in (coordinator.data or {}).values():
            if device.is_hub and device.key not in seen:
                seen.add(device.key)
                entities.append(NomaHubOnline(coordinator, device))
        if entities:
            async_add_entities(entities)

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))


class NomaHubOnline(CoordinatorEntity, BinarySensorEntity):
    """Vendor-reported hub reachability, never inferred from a broker connection."""

    _attr_has_entity_name = True
    _attr_name = "Online"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, device):
        super().__init__(coordinator, context=device.key)
        self._key = device.key
        self._attr_unique_id = f"{device.key}_online"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device.key)},
            name=device.name or "NOMA Hub",
            manufacturer="Gemmy",
            model="NOMA Advanced Smart 2.0 Hub",
        )

    @property
    def available(self):
        return bool(
            super().available
            and self._key in (self.coordinator.data or {})
            and self.coordinator.client.mqtt_connected
        )

    @property
    def is_on(self):
        device = (self.coordinator.data or {}).get(self._key)
        return bool(device.online) if device is not None else None

    @property
    def extra_state_attributes(self):
        return {
            "status_source": "NOMA cloud device report",
            "cloud_connected": self.coordinator.client.mqtt_connected,
            "cloud_poll_interval_seconds": DEFAULT_POLL_INTERVAL,
        }
