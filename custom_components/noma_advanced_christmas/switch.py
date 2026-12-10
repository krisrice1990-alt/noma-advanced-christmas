"""NOMA Cloud switch platform."""


async def async_setup_entry(hass, entry, async_add_entities):
    from .providers import is_iq

    if is_iq(entry):
        from .iq.switch import async_setup_entry as setup_iq

        await setup_iq(hass, entry, async_add_entities)
