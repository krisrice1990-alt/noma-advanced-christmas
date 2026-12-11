"""NOMA Connect humidifier platform."""


async def async_setup_entry(hass, entry, async_add_entities):
    from .providers import setup_platform

    await setup_platform(hass, entry, async_add_entities, "humidifier")
