"""Preserve the original GDO ID; don't pretend a toggle is directional."""

import time
from homeassistant.components.cover import (
    CoverEntity,
    CoverDeviceClass,
    CoverEntityFeature,
)
from homeassistant.exceptions import HomeAssistantError
from .entity import NomaEntity
from .discovery import setup_entities


class NomaGarageDoor(NomaEntity, CoverEntity):
    _attr_device_class = CoverDeviceClass.GARAGE
    _attr_supported_features = (
        CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
    )

    def __init__(self, coordinator, device):
        super().__init__(
            coordinator, device, "cover", required=("door_status", "door_toggle")
        )
        self._nonce = 0

    @property
    def is_closed(self):
        value = self.value("door_status")
        if value == "closed":
            return True
        if value in {"opened", "open", "opening", "closing"}:
            return False
        return None

    @property
    def is_opening(self):
        return self.value("door_status") == "opening"

    @property
    def is_closing(self):
        return self.value("door_status") == "closing"

    async def _toggle(self):
        self._nonce = max(int(time.time()), self._nonce + 1)
        await self.write(("door_toggle", str(self._nonce)))

    async def async_open_cover(self, **kwargs):
        state = self.value("door_status")
        if state in {"open", "opened", "opening"}:
            return
        if state != "closed":
            raise HomeAssistantError(
                "Cannot safely open a toggle-only door without a closed status"
            )
        await self._toggle()

    async def async_close_cover(self, **kwargs):
        state = self.value("door_status")
        if state in {"closed", "closing"}:
            return
        if state not in {"open", "opened"}:
            raise HomeAssistantError(
                "Cannot safely close a toggle-only door without an open status"
            )
        await self._toggle()

    async def async_stop_cover(self, **kwargs):
        if self.value("door_status") in {"opening", "closing"}:
            await self._toggle()


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        hass,
        entry,
        async_add_entities,
        lambda coordinator, d: (
            [NomaGarageDoor(coordinator, d)]
            if d.model == "gdo" and d.writable("door_toggle") and d.has("door_status")
            else []
        ),
    )
