"""Curated app-derived property entities; unsupported controls stay hidden."""

from .entity import NomaProperty
from .profiles import extra_controls
from .discovery import setup_entities
from homeassistant.components.sensor import SensorEntity, SensorStateClass


class NomaSensor(NomaProperty, SensorEntity):
    def __init__(self, coordinator, device, spec):
        super().__init__(coordinator, device, spec)
        if spec.unit:
            self._attr_native_unit_of_measurement = spec.unit
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        return self.value(self.spec.prop)


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        hass,
        entry,
        async_add_entities,
        lambda coordinator, device: [
            NomaSensor(coordinator, device, spec)
            for spec in extra_controls(device)
            if spec.platform == "sensor"
        ],
    )
