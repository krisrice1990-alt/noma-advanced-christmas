"""Native color/white lights using the app's packed RGB and white anchors."""

from homeassistant.components.light import (
    LightEntity,
    ColorMode,
    ATTR_RGB_COLOR,
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_WHITE,
)
from homeassistant.exceptions import ServiceValidationError
from .entity import NomaEntity
from .model import boolean, rgb_to_decimal, decimal_to_rgb
from .profiles import LIGHT_MODELS
from .discovery import setup_entities

# App ExperienceActionsViewModel.setupTempBulbColorList, not guessed mireds.
WHITE_ANCHORS = ((0, 2000), (25, 2700), (40, 3000), (70, 4000), (100, 5000))
FAN_WHITES = (2700, 3500, 4000, 5000, 6500)


def interpolate(value, anchors):
    value = max(anchors[0][0], min(anchors[-1][0], value))
    for (a, x), (b, y) in zip(anchors, anchors[1:]):
        if a <= value <= b:
            return round(x + (value - a) * (y - x) / (b - a))
    return anchors[-1][1]


def light_profile(d):
    if d.model in LIGHT_MODELS:
        power = "power"
        brightness = "brightness"
    elif d.model in {"gdo", "ceiling-fan"}:
        power = "light_control"
        brightness = "light_rating"
    else:
        return None
    if not d.writable(power):
        return None
    return power, brightness


class NomaLight(NomaEntity, LightEntity):
    def __init__(self, coordinator, device):
        super().__init__(
            coordinator,
            device,
            "light",
            None if device.model not in {"gdo", "ceiling-fan"} else "Light",
        )
        self.power, self.bright = light_profile(device)
        modes = set()
        if device.writable(
            "color_select", "color_saturation", "mode"
        ) and device.model not in {"gdo", "ceiling-fan"}:
            modes.add(ColorMode.RGB)
        if device.model == "5m-color":
            if device.writable("mode"):
                modes.add(ColorMode.WHITE)
        elif device.writable("color_temp") and not device.model.endswith("-grow"):
            modes.add(ColorMode.COLOR_TEMP)
            self._attr_min_color_temp_kelvin = 2000
            self._attr_max_color_temp_kelvin = 5000
        elif device.model == "ceiling-fan" and device.writable("light_color_index"):
            modes.add(ColorMode.COLOR_TEMP)
            self._attr_min_color_temp_kelvin = FAN_WHITES[0]
            self._attr_max_color_temp_kelvin = FAN_WHITES[-1]
        self._attr_supported_color_modes = modes or (
            {ColorMode.BRIGHTNESS}
            if device.writable(self.bright)
            else {ColorMode.ONOFF}
        )
        self.required = (self.power,)

    @property
    def color_mode(self):
        modes = self.supported_color_modes
        if self.value("mode") == "colour" and ColorMode.RGB in modes:
            return ColorMode.RGB
        if ColorMode.WHITE in modes:
            return ColorMode.WHITE
        if ColorMode.COLOR_TEMP in modes:
            return ColorMode.COLOR_TEMP
        return next(iter(modes))

    @property
    def is_on(self):
        return boolean(self.value(self.power))

    @property
    def brightness(self):
        prop = (
            "color_bright"
            if self.color_mode == ColorMode.RGB and self.device.has("color_bright")
            else self.bright
        )
        value = self.value(prop)
        return (
            max(0, min(255, round(value * 255 / 100)))
            if isinstance(value, (int, float))
            else None
        )

    @property
    def rgb_color(self):
        return (
            decimal_to_rgb(self.value("color_select"))
            if self.color_mode == ColorMode.RGB
            else None
        )

    @property
    def color_temp_kelvin(self):
        if self.color_mode != ColorMode.COLOR_TEMP:
            return None
        if self.device.model == "ceiling-fan":
            index = self.value("light_color_index")
            return (
                FAN_WHITES[index - 1]
                if type(index) is int and 1 <= index <= 5
                else None
            )
        value = self.value("color_temp")
        return (
            interpolate(value, WHITE_ANCHORS) if type(value) in (int, float) else None
        )

    async def async_turn_on(self, **kwargs):
        d = self.device
        writes = []
        if ATTR_RGB_COLOR in kwargs:
            if ColorMode.RGB not in self.supported_color_modes:
                raise ServiceValidationError(
                    "This NOMA iQ light does not report RGB capability"
                )
            writes.extend(
                [
                    ("color_select", rgb_to_decimal(tuple(kwargs[ATTR_RGB_COLOR]))),
                    ("color_saturation", 100),
                    ("mode", "colour"),
                ]
            )
        elif ATTR_COLOR_TEMP_KELVIN in kwargs:
            if ColorMode.COLOR_TEMP not in self.supported_color_modes:
                raise ServiceValidationError(
                    "This NOMA iQ light does not report adjustable white"
                )
            kelvin = kwargs[ATTR_COLOR_TEMP_KELVIN]
            if d.model == "ceiling-fan":
                writes.append(
                    (
                        "light_color_index",
                        min(range(5), key=lambda n: abs(FAN_WHITES[n] - kelvin)) + 1,
                    )
                )
            else:
                writes.append(
                    (
                        "color_temp",
                        interpolate(kelvin, tuple((k, v) for v, k in WHITE_ANCHORS)),
                    )
                )
                if d.writable("mode"):
                    writes.append(("mode", "white"))
        elif ATTR_WHITE in kwargs:
            if ColorMode.WHITE not in self.supported_color_modes:
                raise ServiceValidationError("White-channel control is not supported")
            writes.append(("mode", "white"))
        bright = kwargs.get(ATTR_BRIGHTNESS, kwargs.get(ATTR_WHITE))
        if bright is not None:
            if bright == 0:
                await self.async_turn_off()
                return
            percent = max(1, min(100, round(bright * 100 / 255)))
            writes.append((self.bright, percent))
            if self.bright == "brightness" and d.writable("color_bright"):
                writes.append(("color_bright", percent))
        writes.append((self.power, 1))
        await self.coordinator.write(self.serial, writes)

    async def async_turn_off(self, **kwargs):
        await self.write((self.power, 0))


async def async_setup_entry(hass, entry, async_add_entities):
    from .rgbic import NomaRGBIC

    def factory(coordinator, device):
        if device.model == "rgbic":
            return [NomaRGBIC(coordinator, device)] if device.writable("power") else []
        return [NomaLight(coordinator, device)] if light_profile(device) else []

    setup_entities(
        hass,
        entry,
        async_add_entities,
        factory,
    )
