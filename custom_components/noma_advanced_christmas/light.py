"""Light platform for NOMA Advanced Christmas.

One light entity per controllable device: every Gen 1 standalone device
and every Gen 2 hub product. Entities are built from whatever the
account's device list reports (capability/type-driven), never from a
hard-coded product list, so any product type the app supports gets a
working light.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, THEME_ID_BY_NAME, THEME_NAMES, THEME_RGB
from .coordinator import NomaCoordinator
from .protocol import NomaDevice

_LOGGER = logging.getLogger(__name__)

EFFECT_LIST = [THEME_NAMES[tid] for tid in sorted(THEME_NAMES)]


def _nearest_theme_id(rgb: tuple[int, int, int]) -> int:
    """Map an RGB colour to the closest solid-colour app theme."""
    best_id = 4
    best_dist = None
    for theme_id, theme_rgb in THEME_RGB.items():
        dist = sum((a - b) ** 2 for a, b in zip(rgb, theme_rgb))
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best_id = theme_id
    return best_id


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up NOMA lights from a config entry."""
    coordinator: NomaCoordinator = hass.data[DOMAIN][entry.entry_id]

    # Register hub devices so products can hang off them via via_device.
    from homeassistant.helpers import device_registry as dr

    registry = dr.async_get(hass)
    for device in coordinator.data.values():
        if device.is_hub:
            registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={(DOMAIN, device.key)},
                name=device.name or "NOMA Hub",
                manufacturer="Gemmy",
                model="NOMA Advanced Smart 2.0 Hub",
            )

    entities = [
        NomaLight(coordinator, device)
        for device in coordinator.data.values()
        if not device.is_hub
    ]
    async_add_entities(entities)


class NomaLight(CoordinatorEntity[NomaCoordinator], LightEntity):
    """One NOMA light / product."""

    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_color_mode = ColorMode.RGB
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = EFFECT_LIST
    _attr_has_entity_name = True
    _attr_name = None  # use the device name

    def __init__(self, coordinator: NomaCoordinator, device: NomaDevice) -> None:
        super().__init__(coordinator, context=device.key)
        self._key = device.key
        self._attr_unique_id = device.key
        info = DeviceInfo(
            identifiers={(DOMAIN, device.key)},
            name=device.name or f"NOMA {device.key[-4:]}",
            manufacturer="Gemmy",
            model=f"NOMA Advanced (type {device.type_code})"
            if device.type_code
            else "NOMA Advanced",
        )
        if device.hub_mac:
            from .protocol import normalize_mac

            info["via_device"] = (DOMAIN, normalize_mac(device.hub_mac))
        self._attr_device_info = info

    @property
    def _device(self) -> NomaDevice | None:
        return self.coordinator.data.get(self._key)

    @property
    def available(self) -> bool:
        device = self._device
        return (
            super().available
            and device is not None
            and device.online
            and self.coordinator.client.mqtt_connected
        )

    @property
    def is_on(self) -> bool | None:
        device = self._device
        return device.power if device else None

    @property
    def brightness(self) -> int | None:
        device = self._device
        if device is None or device.brightness is None:
            return None
        return round(device.brightness * 255 / 100)

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        device = self._device
        return device.rgb if device else None

    @property
    def effect(self) -> str | None:
        device = self._device
        if device is None or device.theme is None:
            return None
        return THEME_NAMES.get(device.theme)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        device = self._device
        if device is None:
            return {}
        attrs: dict[str, Any] = {
            "type_code": device.type_code or None,
            "mac": device.key,
        }
        if device.hub_mac:
            from .protocol import normalize_mac

            attrs["hub"] = normalize_mac(device.hub_mac)
        if device.speed is not None:
            attrs["speed"] = device.speed
        if device.effect is not None:
            attrs["lightshow_effect"] = device.effect
        if device.motion is not None:
            attrs["motion"] = device.motion
        # Airblown extras appear once a 0xAC status frame has been seen.
        if device.ab_playing is not None:
            attrs["airblown_playing"] = device.ab_playing
        if device.ab_song is not None:
            attrs["airblown_song"] = device.ab_song
        if device.ab_volume is not None:
            attrs["airblown_volume"] = device.ab_volume
        if device.ab_mode is not None:
            attrs["airblown_mode"] = device.ab_mode
        if device.ab_song_count is not None:
            attrs["airblown_song_count"] = device.ab_song_count
        return attrs

    async def async_turn_on(self, **kwargs: Any) -> None:
        device = self._device
        if device is None:
            return
        client = self.coordinator.client

        if ATTR_EFFECT in kwargs:
            theme_id = THEME_ID_BY_NAME.get(kwargs[ATTR_EFFECT])
            if theme_id is not None:
                await self.hass.async_add_executor_job(
                    client.set_theme, device, theme_id
                )
        if ATTR_RGB_COLOR in kwargs:
            # v0.1: the app sets solid colours by theme id, so map the
            # requested colour to the nearest solid-colour theme.
            theme_id = _nearest_theme_id(tuple(kwargs[ATTR_RGB_COLOR]))
            await self.hass.async_add_executor_job(
                client.set_theme, device, theme_id
            )
        if ATTR_BRIGHTNESS in kwargs:
            percent = round(kwargs[ATTR_BRIGHTNESS] * 100 / 255)
            if percent <= 0:
                await self.async_turn_off()
                return
            await self.hass.async_add_executor_job(
                client.set_brightness, device, percent
            )
        if not device.power:
            await self.hass.async_add_executor_job(client.set_power, device, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        device = self._device
        if device is None:
            return
        await self.hass.async_add_executor_job(
            self.coordinator.client.set_power, device, False
        )
        self.async_write_ha_state()
