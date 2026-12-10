"""Typed device snapshots; no Home Assistant or HTTP dependencies."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


def boolean(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if type(value) is int and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        if value.casefold() in {"true", "1", "on"}:
            return True
        if value.casefold() in {"false", "0", "off"}:
            return False
    return None


@dataclass
class DeviceState:
    serial: str
    model: str
    name: str
    properties: dict[str, dict[str, Any]] = field(default_factory=dict)
    online: bool = True
    hardware_model: str | None = None
    source: str = "ayla"

    def value(self, name: str, default: Any = None) -> Any:
        return self.properties.get(name, {}).get("value", default)

    def has(self, *names: str) -> bool:
        return all(n in self.properties for n in names)

    def writable(self, *names: str) -> bool:
        return all(
            n in self.properties and self.properties[n].get("read_only") is False
            for n in names
        )

    def validate(self, name: str, value: Any) -> None:
        if not self.writable(name):
            raise ValueError(f"Property {name} is absent or read-only")
        kind = self.properties[name].get("base_type")
        if kind == "boolean" and not (
            isinstance(value, bool) or type(value) is int and value in (0, 1)
        ):
            raise ValueError(f"Property {name} requires a boolean")
        if kind == "integer" and type(value) is not int:
            raise ValueError(f"Property {name} requires an integer")
        if kind in {"decimal", "float"} and (
            type(value) not in (int, float) or not __import__("math").isfinite(value)
        ):
            raise ValueError(f"Property {name} requires a finite number")
        if kind == "string" and not isinstance(value, str):
            raise ValueError(f"Property {name} requires text")
        if kind not in {"boolean", "integer", "decimal", "float", "string"}:
            raise ValueError(f"Property {name} has an unsupported data type")


def rgb_to_decimal(rgb: tuple[int, int, int]) -> int:
    if len(rgb) != 3 or any(type(c) is not int or c < 0 or c > 255 for c in rgb):
        raise ValueError("Invalid RGB")
    return (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]


def decimal_to_rgb(value: Any) -> tuple[int, int, int] | None:
    if type(value) is not int:
        return None
    value &= 0xFFFFFF
    return (value >> 16, value >> 8 & 255, value & 255)
