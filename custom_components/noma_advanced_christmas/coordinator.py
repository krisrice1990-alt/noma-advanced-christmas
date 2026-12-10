"""DataUpdateCoordinator for NOMA Advanced Christmas.

Owns the single NomaClient for the account. State is seeded from the
cloud's /device/searchlist snapshot, kept fresh by MQTT push updates, and
reconciled on a slow poll (devices are poll-triggered responders, so each
poll also re-asks every device for a fresh status frame).
"""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import NomaApiError, NomaAuthError, NomaClient
from .const import DEFAULT_POLL_INTERVAL, DOMAIN
from .protocol import NomaDevice

_LOGGER = logging.getLogger(__name__)


class NomaCoordinator(DataUpdateCoordinator[dict[str, NomaDevice]]):
    """Coordinator for one NOMA account."""

    def __init__(
        self, hass: HomeAssistant, client: NomaClient, entry: ConfigEntry
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_POLL_INTERVAL),
            config_entry=entry,
        )
        self.client = client
        self.client.set_state_callback(self._handle_push_update)

    def _handle_push_update(self) -> None:
        """Called by the client (on the event loop) when MQTT push or a
        connection change alters device state."""
        self.async_set_updated_data(dict(self.client.devices))

    async def _async_update_data(self) -> dict[str, NomaDevice]:
        try:
            devices = await self.client.async_refresh_devices()
        except NomaAuthError as err:
            # Password no longer works: let HA start a reauth flow.
            raise ConfigEntryAuthFailed(str(err)) from err
        except NomaApiError as err:
            raise UpdateFailed(str(err)) from err
        # Re-ask every device for a live status frame (power is not in
        # the searchlist snapshot). No-op until MQTT is connected.
        self.client.request_all_status()
        return dict(devices)

    async def async_shutdown(self):
        presence = getattr(self, "hub_presence", None)
        if presence is not None:
            await presence.async_shutdown()
        await super().async_shutdown()


ONLINE_STATUS_INTERVAL = 30


class NomaHubPresenceCoordinator(DataUpdateCoordinator):
    """The app's lightweight online list, separate from full discovery/status requests."""

    def __init__(self, hass, entry, rest):
        super().__init__(
            hass,
            _LOGGER,
            name="NOMA hub online status",
            update_interval=timedelta(seconds=ONLINE_STATUS_INTERVAL),
            config_entry=entry,
        )
        self.rest = rest

    async def _async_update_data(self):
        from .protocol import normalize_mac

        try:
            macs = await self.rest.async_get_linelist()
        except NomaAuthError as err:
            raise ConfigEntryAuthFailed(
                "NOMA online-status authentication failed"
            ) from err
        except NomaApiError as err:
            raise UpdateFailed("NOMA online status is unavailable") from err
        return {normalize_mac(mac) for mac in macs}
