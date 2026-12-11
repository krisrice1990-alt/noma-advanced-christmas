"""Hub connectivity for Christmas, plus capability-driven iQ binary sensors."""

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorDeviceClass,
)
from homeassistant.core import callback
from homeassistant.helpers.entity import EntityCategory, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN, DEFAULT_POLL_INTERVAL
from .coordinator import NomaHubPresenceCoordinator, ONLINE_STATUS_INTERVAL


async def async_setup_entry(hass, entry, async_add_entities):
    from .providers import setup_platform

    await setup_platform(
        hass, entry, async_add_entities, "binary_sensor", _async_setup_christmas
    )


async def _async_setup_christmas(hass, entry, async_add_entities):
    from .providers import christmas_coordinator

    coordinator = christmas_coordinator(hass, entry)
    presence = NomaHubPresenceCoordinator(hass, entry, coordinator.client.rest)
    coordinator.hub_presence = presence
    # A temporary presence failure leaves this sensor unavailable, not the whole integration.
    await presence.async_refresh()
    seen = set()

    @callback
    def discover():
        entities = []
        for device in (coordinator.data or {}).values():
            if device.is_hub and device.key not in seen:
                seen.add(device.key)
                entities.append(NomaHubOnline(coordinator, device, presence))
                entities.append(NomaHubLocalOnline(coordinator, device))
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

    def __init__(self, coordinator, device, presence):
        super().__init__(presence, context=device.key)
        self._device_coordinator = coordinator
        self._key = device.key
        self._attr_unique_id = f"{device.key}_online"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device.key)},
            name=device.name or "NOMA Hub",
            manufacturer="Gemmy",
            model="NOMA Advanced Smart 2.0 Hub",
        )

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        # Mark transport loss immediately instead of waiting for the next online-list poll.
        self.async_on_remove(
            self._device_coordinator.async_add_listener(self._handle_coordinator_update)
        )

    @property
    def available(self):
        return bool(
            super().available
            and self._key in (self._device_coordinator.data or {})
            and self._device_coordinator.client.mqtt_connected
        )

    @property
    def is_on(self):
        if self.coordinator.data is None or self._key not in (
            self._device_coordinator.data or {}
        ):
            return None
        return self._key in self.coordinator.data

    @property
    def extra_state_attributes(self):
        return {
            "status_source": "NOMA cloud online list",
            "cloud_connected": self._device_coordinator.client.mqtt_connected,
            "online_status_interval_seconds": ONLINE_STATUS_INTERVAL,
            "device_refresh_interval_seconds": DEFAULT_POLL_INTERVAL,
        }


class NomaHubLocalOnline(CoordinatorEntity, BinarySensorEntity):
    """Hub LAN session status, independent of cloud polling and credentials."""

    _attr_has_entity_name = True
    _attr_name = "Local Online"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, device):
        super().__init__(coordinator, context=device.key)
        self._key = device.key
        self._attr_unique_id = f"{device.key}_local_online"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device.key)},
            name=device.name or "NOMA Hub",
            manufacturer="Gemmy",
            model="NOMA Advanced Smart 2.0 Hub",
        )

    @property
    def available(self):
        local = getattr(self.coordinator.client, "local", None)
        return bool(
            self._key in (self.coordinator.data or {})
            and local is not None
            and local.server is not None
            and local.server.is_serving()
        )

    @property
    def is_on(self):
        if not self.available:
            return None
        return self.coordinator.client.local.connected(self._key)

    @property
    def extra_state_attributes(self):
        return {
            "status_source": "NOMA local TCP connection",
            "connection_timeout_seconds": 90,
            "status_refresh_interval_seconds": 30,
        }
