"""NOMA Cloud binary_sensor platform."""


async def async_setup_entry(hass, entry, async_add_entities):
    from .providers import is_iq

    if is_iq(entry):
        from .iq.binary_sensor import async_setup_entry as setup_iq

        await setup_iq(hass, entry, async_add_entities)
