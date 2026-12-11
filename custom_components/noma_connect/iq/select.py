"""Curated app-derived property entities; unsupported controls stay hidden."""

from .entity import NomaProperty
from .profiles import extra_controls
from .discovery import setup_entities
from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import ServiceValidationError


class NomaSelect(NomaProperty, SelectEntity):
    def __init__(self, coordinator, device, spec):
        super().__init__(coordinator, device, spec)
        self._attr_options = [x[0] for x in spec.options]

    @property
    def current_option(self):
        return next(
            (
                name
                for name, value in self.spec.options
                if value == self.value(self.spec.prop)
            ),
            None,
        )

    async def async_select_option(self, option):
        choices = dict(self.spec.options)
        if option not in choices:
            raise ServiceValidationError("Invalid NOMA iQ option")
        await self.write((self.spec.prop, choices[option]))


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        hass,
        entry,
        async_add_entities,
        lambda coordinator, device: [
            NomaSelect(coordinator, device, spec)
            for spec in extra_controls(device)
            if spec.platform == "select"
        ],
    )
