"""Account families and dispatch for single-family or automatic accounts."""

from importlib import import_module

CONF_PROVIDER = "provider"
CHRISTMAS = "advanced_christmas"
IQ = "noma_iq"
AUTO = "auto"


def is_iq(entry):
    return entry.data.get(CONF_PROVIDER, CHRISTMAS) == IQ


def christmas_coordinator(hass, entry):
    runtime = hass.data["noma_advanced_christmas"][entry.entry_id]
    return (
        runtime.coordinators[CHRISTMAS] if hasattr(runtime, "coordinators") else runtime
    )


async def setup_platform(hass, entry, add_entities, platform, christmas_setup=None):
    runtime = hass.data["noma_advanced_christmas"][entry.entry_id]

    async def setup_iq():
        module = import_module(f"{__package__}.iq.{platform}")
        await module.async_setup_entry(hass, entry, add_entities)

    if hasattr(runtime, "coordinators"):
        if platform != "number":
            await runtime.when_ready(IQ, setup_iq)
        if christmas_setup:
            await runtime.when_ready(
                CHRISTMAS, lambda: christmas_setup(hass, entry, add_entities)
            )
    elif is_iq(entry):
        if platform != "number":
            await setup_iq()
    elif christmas_setup:
        await christmas_setup(hass, entry, add_entities)
