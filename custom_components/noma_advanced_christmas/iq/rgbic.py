"""RGBIC Ayla strip controls, separate from the legacy colour-bulb protocol."""

from __future__ import annotations
import json
from homeassistant.components.light import LightEntity, ColorMode, LightEntityFeature
from homeassistant.exceptions import ServiceValidationError
from .entity import NomaEntity
from .model import boolean, rgb_to_decimal, decimal_to_rgb

# LightstripConstants and LightstripMode (wrapper/lightstrips) in app 6.9.1.
WHITE_ANCHORS = ((1, 2200), (100, 4000))
PATTERNS = (
    ("st", "st_pat", "f6static", 16, "Static"),
    ("dyn", "dyn_pat", "dynamic", 16, "Dynamic"),
    ("diy", "diy_pat", "DIY", 16, "DIY"),
    ("mus", "mus_pat", "music", 6, "Music"),
    ("pic", "per_ic_pat", "per_ic", 5, "Segments"),
)


def effects(device):
    """Only offer populated, reported patterns with a writable selector."""
    result = {}
    if not device.writable("mode"):
        return result
    for prefix, selector, mode, count, category in PATTERNS:
        if not device.writable(selector):
            continue
        for index in range(count):
            prop = f"{prefix}{index:02}"
            raw = device.value(prop)
            if not isinstance(raw, str) or len(raw) > 131072:
                continue
            try:
                data = json.loads(raw)
            except (ValueError, TypeError):
                continue
            if (
                not isinstance(data, dict)
                or not isinstance(data.get("c"), list)
                or not data["c"]
            ):
                continue
            name = data.get("n")
            if not isinstance(name, str) or not name.strip():
                name = f"{index + 1}"
            label = f"{category} {index + 1}: {name.strip()}"
            result[label] = (selector, index, mode, prop, data)
    return result


class NomaRGBIC(NomaEntity, LightEntity):
    def __init__(self, coordinator, device):
        super().__init__(coordinator, device, "light", required=("power",))
        modes = set()
        if device.writable("mode", "color_select", "color_saturation", "color_bright"):
            modes.add(ColorMode.RGB)
        if device.writable("mode", "color_temp", "brightness"):
            modes.add(ColorMode.COLOR_TEMP)
            self._attr_min_color_temp_kelvin = 2200
            self._attr_max_color_temp_kelvin = 4000
        self._attr_supported_color_modes = modes or (
            {ColorMode.BRIGHTNESS}
            if device.writable("brightness")
            else {ColorMode.ONOFF}
        )

    @property
    def supported_features(self):
        return LightEntityFeature.EFFECT if self.effect_list else LightEntityFeature(0)

    @property
    def effect_list(self):
        return list(effects(self.device)) if self.device else []

    @property
    def effect(self):
        if not self.device:
            return None
        for name, (selector, index, mode, _, _) in effects(self.device).items():
            if self.value("mode") == mode and self.value(selector) == index:
                return name
        return None

    @property
    def color_mode(self):
        mode = self.value("mode")
        if mode == "color" and ColorMode.RGB in self.supported_color_modes:
            return ColorMode.RGB
        if mode == "white" and ColorMode.COLOR_TEMP in self.supported_color_modes:
            return ColorMode.COLOR_TEMP
        # Effects still use RGB emitters; do not report an unsupported mode.
        if ColorMode.RGB in self.supported_color_modes:
            return ColorMode.RGB
        return next(iter(self.supported_color_modes))

    @property
    def is_on(self):
        return boolean(self.value("power"))

    @property
    def rgb_color(self):
        return (
            decimal_to_rgb(self.value("color_select"))
            if self.value("mode") == "color"
            else None
        )

    @property
    def brightness(self):
        if self.device is None:
            return None
        active = effects(self.device).get(self.effect)
        raw = (
            active[4].get("b")
            if active
            else self.value(
                "color_bright" if self.value("mode") == "color" else "brightness"
            )
        )
        return (
            round(raw * 255 / 100)
            if type(raw) in (int, float) and 0 <= raw <= 100
            else None
        )

    @property
    def color_temp_kelvin(self):
        raw = self.value("color_temp")
        return (
            round(2200 + (raw - 1) * 1800 / 99)
            if self.value("mode") == "white" and type(raw) is int and 1 <= raw <= 100
            else None
        )

    async def async_turn_off(self, **kwargs):
        await self.write(("power", 0))

    async def async_turn_on(self, **kwargs):
        if not self.device:
            raise ServiceValidationError("RGBIC strip is unavailable")
        bright = kwargs.get("brightness")
        if bright is not None and (type(bright) is not int or not 0 <= bright <= 255):
            raise ServiceValidationError("Brightness must be 0 to 255")
        if bright == 0:
            await self.async_turn_off()
            return
        writes = []
        mode = self.value("mode")
        selected = None
        if "effect" in kwargs:
            selected = effects(self.device).get(kwargs["effect"])
            if selected is None:
                raise ServiceValidationError(
                    "This RGBIC effect is not reported by the strip"
                )
            selector, index, mode, _, _ = selected
            writes.extend([(selector, index), ("mode", mode)])
        elif "rgb_color" in kwargs:
            if ColorMode.RGB not in self.supported_color_modes:
                raise ServiceValidationError("RGB is not reported by this strip")
            try:
                packed = rgb_to_decimal(tuple(kwargs["rgb_color"]))
            except (ValueError, TypeError) as err:
                raise ServiceValidationError("Invalid RGB color") from err
            mode = "color"
            writes.extend(
                [("color_select", packed), ("color_saturation", 100), ("mode", mode)]
            )
        elif "color_temp_kelvin" in kwargs:
            kelvin = kwargs["color_temp_kelvin"]
            if (
                ColorMode.COLOR_TEMP not in self.supported_color_modes
                or type(kelvin) not in (int, float)
                or not 2200 <= kelvin <= 4000
            ):
                raise ServiceValidationError(
                    "RGBIC white temperature must be 2200 to 4000 K"
                )
            mode = "white"
            writes.extend(
                [("color_temp", round(1 + (kelvin - 2200) * 99 / 1800)), ("mode", mode)]
            )
        if bright is not None:
            percent = max(1, round(bright * 100 / 255))
            active = selected or (
                effects(self.device).get(self.effect) if not writes else None
            )
            if active:
                prop, data = active[3], dict(active[4])
                if not self.device.writable(prop):
                    raise ServiceValidationError("The reported effect cannot be edited")
                data["b"] = percent
                writes.append((prop, json.dumps(data, separators=(",", ":"))))
            else:
                if mode not in {"color", "white"} and (
                    ColorMode.RGB in self.supported_color_modes
                    or ColorMode.COLOR_TEMP in self.supported_color_modes
                ):
                    raise ServiceValidationError(
                        "No editable active RGBIC pattern was reported"
                    )
                writes.append(
                    ("color_bright" if mode == "color" else "brightness", percent)
                )
        writes.append(("power", 1))
        await self.coordinator.write(self.serial, writes)
