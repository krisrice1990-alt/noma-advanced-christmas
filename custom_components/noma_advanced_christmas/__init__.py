"""The NOMA Advanced Christmas integration.

Cloud integration that controls Gemmy NOMA Advanced Christmas lights
(Gen 1 Wi-Fi strings and Gen 2 Smart 2.0 hub products) exactly the way
the official app does: REST login + AWS IoT MQTT.
"""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import NomaClient
from .const import CONF_EMAIL, CONF_PASSWORD, DOMAIN
from .coordinator import NomaCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.LIGHT, Platform.NUMBER, Platform.SELECT]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up NOMA Advanced Christmas from a config entry."""
    session = async_get_clientsession(hass)
    client = NomaClient(
        session,
        entry.data[CONF_EMAIL],
        entry.data[CONF_PASSWORD],
    )
    coordinator = NomaCoordinator(hass, client, entry)

    # First refresh logs in and fetches the device list; it raises
    # ConfigEntryAuthFailed / ConfigEntryNotReady on failure.
    await coordinator.async_config_entry_first_refresh()

    # MQTT push is best-effort at setup time: if AWS is briefly
    # unreachable the entities still load from the searchlist snapshot
    # and the coordinator's poll keeps retrying state.
    try:
        await client.async_start_mqtt()
    except Exception:  # noqa: BLE001 - never fail setup over MQTT
        _LOGGER.exception(
            "NOMA MQTT initial connect failed; continuing with cloud poll only"
        )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator: NomaCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.client.async_stop()
    return unload_ok
