"""Four app AC profiles, adapted from lyntoo's explicit mode mappings."""

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import UnitOfTemperature, ATTR_TEMPERATURE
from homeassistant.exceptions import ServiceValidationError
from .entity import NomaEntity
from .model import boolean
from .profiles import AC_MODELS
from .discovery import setup_entities

MODES = {HVACMode.COOL: "Cool", HVACMode.DRY: "Dry", HVACMode.FAN_ONLY: "Fan"}
FANS = {"auto": "Auto", "low": "Low", "medium": "Med", "high": "High"}


class NomaClimate(NomaEntity, ClimateEntity):
    _attr_hvac_modes = [HVACMode.OFF, *MODES]
    _attr_target_temperature_step = 1

    def __init__(self, coordinator, device):
        super().__init__(
            coordinator, device, "climate", None, required=("power", "mode")
        )
        features = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
        if device.writable("target_temp"):
            features |= ClimateEntityFeature.TARGET_TEMPERATURE
        if device.writable("fan_speed"):
            features |= ClimateEntityFeature.FAN_MODE
            self._attr_fan_modes = list(FANS)
        if device.writable("swing"):
            features |= ClimateEntityFeature.SWING_MODE
            self._attr_swing_modes = ["off", "on"]
        self._attr_supported_features = features

    @property
    def native_temperature_unit(self):
        return (
            UnitOfTemperature.FAHRENHEIT
            if self.value("temp_unit") == "F"
            else UnitOfTemperature.CELSIUS
        )

    @property
    def min_temp(self):
        return (
            61 if self.native_temperature_unit == UnitOfTemperature.FAHRENHEIT else 16
        )

    @property
    def max_temp(self):
        return (
            89 if self.native_temperature_unit == UnitOfTemperature.FAHRENHEIT else 32
        )

    @property
    def hvac_mode(self):
        power = boolean(self.value("power"))
        if power is False:
            return HVACMode.OFF
        if power is None:
            return None
        mode = self.value("mode_status") or self.value("mode")
        return next((ha for ha, raw in MODES.items() if raw == mode), None)

    @property
    def native_current_temperature(self):
        return self.value("ambient_temp")

    @property
    def native_target_temperature(self):
        return self.value("target_temp")

    @property
    def fan_mode(self):
        raw = self.value("fan_speed_status") or self.value("fan_speed")
        return next((name for name, value in FANS.items() if value == raw), None)

    @property
    def swing_mode(self):
        value = boolean(self.value("swing"))
        return None if value is None else "on" if value else "off"

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode == HVACMode.OFF:
            await self.write(("power", 0))
            return
        if hvac_mode not in MODES:
            raise ServiceValidationError("Unsupported NOMA iQ AC mode")
        await self.write(("mode", MODES[hvac_mode]), ("power", 1))

    async def async_turn_on(self):
        await self.write(("power", 1))

    async def async_turn_off(self):
        await self.write(("power", 0))

    async def async_set_temperature(self, **kwargs):
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is None or not self.min_temp <= temp <= self.max_temp:
            raise ServiceValidationError(
                "NOMA iQ temperature is outside its supported range"
            )
        await self.write(("target_temp", round(temp)))

    async def async_set_fan_mode(self, fan_mode):
        if fan_mode not in FANS:
            raise ServiceValidationError("Unsupported NOMA iQ AC fan speed")
        await self.write(("fan_speed", FANS[fan_mode]))

    async def async_set_swing_mode(self, swing_mode):
        if swing_mode not in {"off", "on"}:
            raise ServiceValidationError("Unsupported NOMA iQ AC swing mode")
        await self.write(("swing", int(swing_mode == "on")))


async def async_setup_entry(hass, entry, async_add_entities):
    setup_entities(
        hass,
        entry,
        async_add_entities,
        lambda coordinator, d: (
            [NomaClimate(coordinator, d)]
            if d.model in AC_MODELS and d.writable("power", "mode")
            else []
        ),
    )
