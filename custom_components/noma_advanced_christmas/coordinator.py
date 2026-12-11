"""DataUpdateCoordinator for NOMA Advanced Christmas.

Owns the single NomaClient for the account. State is seeded from the
cloud's /device/searchlist snapshot, kept fresh by MQTT push updates, and
reconciled on a slow poll (devices are poll-triggered responders, so each
poll also re-asks every device for a fresh status frame).
"""

from __future__ import annotations

import logging
import asyncio
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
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
        self.entry = entry
        self.local_task = None
        self.client = client
        self.client.set_state_callback(self._handle_push_update)

    def _handle_push_update(self) -> None:
        """Called by the client (on the event loop) when MQTT push or a
        connection change alters device state."""
        self.async_set_updated_data(dict(self.client.devices))

    async def _async_update_data(self) -> dict[str, NomaDevice]:
        try:
            devices = await self.client.async_refresh_devices()
            if (
                self.entry.options.get("christmas_local", True)
                and self.client.local is None
            ):
                from .local import ChristmasLocal
                from .local_network import async_callback_host

                try:
                    host = await async_callback_host(self.hass, self.entry.options)
                    self.client.local = await ChristmasLocal.acquire(
                        self.hass, host, self.client
                    )
                    self.local_task = asyncio.create_task(self.poll_local())
                except OSError, ValueError, HomeAssistantError:
                    _LOGGER.warning(
                        "NOMA Christmas local listener unavailable; using cloud fallback and retrying"
                    )
        except NomaAuthError as err:
            # Password no longer works: let HA start a reauth flow.
            raise ConfigEntryAuthFailed(str(err)) from err
        except (OSError, ValueError) as err:
            raise UpdateFailed(
                "NOMA LAN listener could not start; check its address and port"
            ) from err
        except NomaApiError as err:
            if self.client.local and any(
                self.client.local.connected(d.endpoint_mac)
                for d in self.client.devices.values()
            ):
                return dict(self.client.devices)
            raise UpdateFailed(str(err)) from err
        # Re-ask every device for a live status frame (power is not in
        # the searchlist snapshot). No-op until MQTT is connected.
        self.client.request_all_status()
        return dict(devices)

    async def poll_local(self):
        from .protocol import build_frame
        from .const import OP_READ_STATUS

        while True:
            for device in list(self.client.devices.values()):
                if device.is_hub and self.client.local.connected(device.mac):
                    self.client.local.send(device.mac, b"ble?")
                if not device.is_hub and self.client.local.connected(
                    device.endpoint_mac
                ):
                    try:
                        self.client._send(device, build_frame(OP_READ_STATUS))
                    except NomaApiError:
                        pass
            await asyncio.sleep(30)

    async def async_shutdown(self):
        if self.local_task:
            self.local_task.cancel()
            await asyncio.gather(self.local_task, return_exceptions=True)
            self.local_task = None
        if getattr(self.client, "local", None):
            await self.client.local.release(self.hass, self.client)
            self.client.local = None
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
