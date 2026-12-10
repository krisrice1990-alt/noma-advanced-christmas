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

    async def _async_update_data(self):
        try:
            return await self.transport.devices()
        except NomaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except NomaError as err:
            raise UpdateFailed(str(err)) from err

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
