"""Curated app-derived property entities; unsupported controls stay hidden."""

from .entity import NomaProperty
from .profiles import extra_controls
from .discovery import setup_entities
from homeassistant.components.binary_sensor import BinarySensorEntity
from .model import boolean


class NomaBinarySensor(NomaProperty, BinarySensorEntity):
    @property
    def is_on(self):
        return boolean(self.value(self.spec.prop))


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        hass,
        entry,
        async_add_entities,
        lambda coordinator, device: [
            NomaBinarySensor(coordinator, device, spec)
            for spec in extra_controls(device)
            if spec.platform == "binary_sensor"
        ],
    )
