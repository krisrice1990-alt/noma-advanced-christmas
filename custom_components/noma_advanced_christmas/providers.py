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


async def first_refresh(coordinator, entry):
    """Initial setup uses HA's setup gate; late recovery seeds a new coordinator."""
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.exceptions import ConfigEntryNotReady
    from homeassistant.helpers.update_coordinator import UpdateFailed

    if (
        getattr(entry, "state", ConfigEntryState.SETUP_IN_PROGRESS)
        is ConfigEntryState.SETUP_IN_PROGRESS
    ):
        await coordinator.async_config_entry_first_refresh()
        return
    # HA forbids async_config_entry_first_refresh once the shared entry is loaded.
    # The backend's update method already normalizes authentication/transport errors.
    try:
        data = await coordinator._async_update_data()
    except UpdateFailed as err:
        raise ConfigEntryNotReady("NOMA service is temporarily unavailable") from err
    coordinator.async_set_updated_data(data)


def credentials(data, provider):
    if provider == IQ and data.get("credential_mode") == "separate":
        return data["iq_email"], data["iq_password"]
    return data["email"], data["password"]


def account_keys(data):
    selected = data.get(CONF_PROVIDER, CHRISTMAS)
    providers = (CHRISTMAS, IQ) if selected == AUTO else (selected,)
    return {
        (
            provider,
            data[
                "iq_email"
                if provider == IQ and data.get("credential_mode") == "separate"
                else "email"
            ]
            .strip()
            .lower(),
        )
        for provider in providers
    }
