"""Account polling and command orchestration; no writes during discovery."""

from __future__ import annotations
from datetime import timedelta
import logging
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .api import NomaAuthError, NomaError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class NomaIQDataUpdateCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, transport):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
            config_entry=entry,
        )
        self.transport = transport
        self.local = None
        self.cloud_online = {}
        self.cloud_available = False

    async def _async_update_data(self):
        try:
            devices = await self.transport.devices()
            self.cloud_available = True
            self.cloud_online = {serial: d.online for serial, d in devices.items()}
            if self.local:
                await self.local.sync(devices, self.transport.metadata)
                for serial, device in devices.items():
                    if self.local.connected(serial):
                        device.online = True
                        device.source = "ayla_lan"
            return devices
        except NomaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except NomaError as err:
            self.cloud_available = False
            if self.local and self.local.fallback():
                # Retain disconnected devices as unavailable so discovery remains stable.
                from copy import deepcopy

                devices = deepcopy(self.data or {})
                for device in devices.values():
                    device.online = False
                devices.update(self.local.fallback())
                return devices
            raise UpdateFailed(str(err)) from err

    def local_changed(self):
        if self.data:
            for serial, snapshot in self.data.items():
                connected = self.local.connected(serial)
                snapshot.online = connected or (self.cloud_available and self.cloud_online.get(serial, False))
                snapshot.source = "ayla_lan" if connected else "ayla"
                local_snapshot = self.local.snapshots.get(serial)
                if connected and local_snapshot:
                    snapshot.properties = local_snapshot.properties
            self.async_set_updated_data(dict(self.data))

    async def async_shutdown(self):
        if self.local:
            await self.local.stop()
        await super().async_shutdown()

    def device(self, serial):
        return (self.data or {}).get(serial)

    async def write(self, serial, values):
        device = self.device(serial)
        if device is None or not device.online:
            raise HomeAssistantError("NOMA iQ device is unavailable")
        try:
            await self.transport.write(device, values)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except NomaAuthError as err:
            raise HomeAssistantError("NOMA iQ needs reauthentication") from err
        except NomaError as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_request_refresh()
