"""Ceiling-fan and air-purifier native controls, adapted from bains9/app."""

from homeassistant.components.fan import (
    FanEntity,
    FanEntityFeature,
    DIRECTION_FORWARD,
    DIRECTION_REVERSE,
)
from homeassistant.exceptions import ServiceValidationError
from .entity import NomaEntity
from .model import boolean
from .discovery import setup_entities


class NomaFan(NomaEntity, FanEntity):
    def __init__(self, coordinator, device):
        super().__init__(coordinator, device, "fan", None)
        self.purifier = device.model == "purifier-prod"
        self.power = "power_prop" if self.purifier else "fan_control"
        self.speed = "purifierMode_prop" if self.purifier else "fan_speed"
        self._attr_speed_count = 3 if self.purifier else 6
        self._attr_supported_features = (
            FanEntityFeature.TURN_ON | FanEntityFeature.TURN_OFF
        )
        if device.writable(self.speed):
            self._attr_supported_features |= FanEntityFeature.SET_SPEED
        if self.purifier and device.writable(self.speed):
            self._attr_supported_features |= FanEntityFeature.PRESET_MODE
            self._attr_preset_modes = ["Auto"]
        if not self.purifier and device.writable("fan_direction"):
            self._attr_supported_features |= FanEntityFeature.DIRECTION
        self.required = (self.power,)

    @property
    def is_on(self):
        return boolean(self.value(self.power))

    @property
    def percentage(self):
        value = self.value(self.speed)
        if self.is_on is False:
            return 0
        if self.is_on is None:
            return None
        return (
            round(100 * value / self.speed_count)
            if type(value) is int and 1 <= value <= self.speed_count
            else None
        )

    @property
    def preset_mode(self):
        return "Auto" if self.purifier and self.value(self.speed) == 0 else None

    @property
    def current_direction(self):
        value = boolean(self.value("fan_direction"))
        return (
            None if value is None else DIRECTION_FORWARD if value else DIRECTION_REVERSE
        )

    async def async_turn_on(self, percentage=None, preset_mode=None, **kwargs):
        writes = []
        if preset_mode is not None:
            if not self.purifier or preset_mode != "Auto":
                raise ServiceValidationError("Unsupported fan preset")
            writes.append((self.speed, 0))
        elif percentage is not None:
            if not 0 <= percentage <= 100:
                raise ServiceValidationError("Fan percentage must be 0 to 100")
            if percentage == 0:
                await self.async_turn_off()
                return
            writes.append(
                (self.speed, max(1, round(percentage * self.speed_count / 100)))
            )
        writes.append((self.power, 1))
        await self.coordinator.write(self.serial, writes)

    async def async_turn_off(self, **kwargs):
        await self.write((self.power, 0))

    async def async_set_percentage(self, percentage):
        await self.async_turn_on(percentage=percentage)

    async def async_set_preset_mode(self, preset_mode):
        await self.async_turn_on(preset_mode=preset_mode)

    async def async_set_direction(self, direction):
        if direction not in {DIRECTION_FORWARD, DIRECTION_REVERSE}:
            raise ServiceValidationError("Unsupported fan direction")
        await self.write(("fan_direction", int(direction == DIRECTION_FORWARD)))


async def async_setup_entry(hass, entry, async_add_entities):
    def factory(coordinator, d):
        power = "power_prop" if d.model == "purifier-prod" else "fan_control"
        return (
            [NomaFan(coordinator, d)]
            if d.model in {"purifier-prod", "ceiling-fan"} and d.writable(power)
            else []
        )

    setup_entities(hass, entry, async_add_entities, factory)
