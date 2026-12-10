"""Humidity appliances: do not invent target humidity on mist-only units."""

from homeassistant.components.humidifier import (
    HumidifierEntity,
    HumidifierDeviceClass,
    HumidifierEntityFeature,
)
from homeassistant.exceptions import ServiceValidationError
from .entity import NomaEntity
from .model import boolean
from .profiles import HUMIDIFIER_MODELS
from .discovery import setup_entities

MODES = {"Manual": "Normal", "Continuous": "Persistent", "Auto dry": "Auto"}


class NomaHumidity(NomaEntity, HumidifierEntity):
    def __init__(self, coordinator, device):
        super().__init__(coordinator, device, "humidity", None)
        self.dehumidifier = device.model == "dehum"
        self.power = "power" if self.dehumidifier else "power_switch"
        self._attr_device_class = (
            HumidifierDeviceClass.DEHUMIDIFIER
            if self.dehumidifier
            else HumidifierDeviceClass.HUMIDIFIER
        )
        self._attr_min_humidity = 30
        self._attr_max_humidity = 80
        self._attr_supported_features = (
            HumidifierEntityFeature.MODES
            if self.dehumidifier and device.writable("mode")
            else HumidifierEntityFeature(0)
        )
        if self.supported_features & HumidifierEntityFeature.MODES:
            self._attr_available_modes = list(MODES)
        self.required = (self.power,)

    @property
    def is_on(self):
        return boolean(self.value(self.power))

    @property
    def target_humidity(self):
        return self.value("humidity") if self.dehumidifier else None

    @property
    def current_humidity(self):
        return self.value("indoor_humidity")

    @property
    def mode(self):
        return next(
            (name for name, raw in MODES.items() if raw == self.value("mode")), None
        )

    async def async_turn_on(self, **kwargs):
        await self.write((self.power, 1))

    async def async_turn_off(self, **kwargs):
        await self.write((self.power, 0))

    async def async_set_humidity(self, humidity):
        if not self.dehumidifier:
            raise ServiceValidationError(
                "This mist humidifier has no target humidity control"
            )
        if not 30 <= humidity <= 80:
            raise ServiceValidationError("Humidity must be 30 to 80 percent")
        target = round(humidity / 5) * 5
        await self.write(("humidity", target))

    async def async_set_mode(self, mode):
        if mode not in MODES:
            raise ServiceValidationError("Unsupported humidity mode")
        await self.write(("mode", MODES[mode]))


async def async_setup_entry(hass, entry, async_add_entities):
    def factory(coordinator, d):
        power = "power" if d.model == "dehum" else "power_switch"
        return (
            [NomaHumidity(coordinator, d)]
            if d.model in HUMIDIFIER_MODELS | {"dehum"} and d.writable(power)
            else []
        )

    setup_entities(hass, entry, async_add_entities, factory)
