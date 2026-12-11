"""Curated app-derived property entities; unsupported controls stay hidden."""

from .entity import NomaProperty
from .profiles import extra_controls
from .discovery import setup_entities
from homeassistant.components.switch import SwitchEntity
from .model import boolean


class NomaSwitch(NomaProperty, SwitchEntity):
    @property
    def is_on(self):
        return boolean(self.value(self.spec.state or self.spec.prop))

    async def async_turn_on(self, **kwargs):
        await self.write((self.spec.prop, 1))

    async def async_turn_off(self, **kwargs):
        await self.write((self.spec.prop, 0))


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        hass,
        entry,
        async_add_entities,
        lambda coordinator, device: [
            NomaSwitch(coordinator, device, spec)
            for spec in extra_controls(device)
            if spec.platform == "switch"
        ],
    )
