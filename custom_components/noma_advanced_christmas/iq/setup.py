"""Read-only initial discovery for the NOMA iQ account family."""

import ayla_iot_unofficial
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import AylaTransport, NomaAuthError, NomaError
from .const import CLIENT_ID, CLIENT_SECRET
from .coordinator import NomaIQDataUpdateCoordinator


def make_transport(hass, email, password):
    api = ayla_iot_unofficial.new_ayla_api(
        email, password, CLIENT_ID, CLIENT_SECRET, async_get_clientsession(hass)
    )
    return AylaTransport(api)


async def setup_coordinator(hass, entry):
    from ..providers import credentials, IQ

    email, password = credentials(entry.data, IQ)
    transport = make_transport(hass, email, password)
    try:
        await transport.authenticate()
    except NomaAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except NomaError as err:
        raise ConfigEntryNotReady(str(err)) from err
    coordinator = NomaIQDataUpdateCoordinator(hass, entry, transport)
    from ..providers import first_refresh

    try:
        if getattr(entry, "options", {}).get("iq_local"):
            from .local import IQLocal

            local = IQLocal(hass, entry, transport, coordinator.local_changed)
            coordinator.local = transport.local = local
            await local.start()
        await first_refresh(coordinator, entry)
    except (OSError, ValueError) as err:
        await coordinator.async_shutdown()
        raise ConfigEntryNotReady(
            "NOMA iQ LAN listener could not start; check its address and port"
        ) from err
    except BaseException:
        await coordinator.async_shutdown()
        raise
    return coordinator
