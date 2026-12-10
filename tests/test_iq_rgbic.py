import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homeassistant.components.light import ColorMode
from homeassistant.exceptions import ServiceValidationError
from custom_components.noma_advanced_christmas.iq.model import DeviceState
from custom_components.noma_advanced_christmas.iq.rgbic import NomaRGBIC


def make(**override):
    values = dict(
        power=0,
        mode="white",
        brightness=50,
        color_temp=1,
        color_select=0,
        color_saturation=100,
        color_bright=25,
        st_pat=0,
        st00=json.dumps({"n": "Warm", "c": [16711680], "cs": [100], "b": 50}),
    )
    values.update(override)
    d = DeviceState(
        "s",
        "rgbic",
        "Strip",
        {
            k: {
                "value": v,
                "read_only": False,
                "base_type": "string" if isinstance(v, str) else "integer",
            }
            for k, v in values.items()
        },
    )
    c = SimpleNamespace(
        device=lambda _: d,
        write=AsyncMock(),
        last_update_success=True,
        config_entry=None,
    )
    return NomaRGBIC(c, d), c, d


@pytest.mark.asyncio
async def test_rgbic_uses_color_not_legacy_colour_and_one_brightness_channel():
    light, c, d = make()
    await light.async_turn_on(rgb_color=(18, 52, 86), brightness=255)
    assert c.write.await_args.args == (
        "s",
        [
            ("color_select", 1193046),
            ("color_saturation", 100),
            ("mode", "color"),
            ("color_bright", 100),
            ("power", 1),
        ],
    )
    assert light.is_on is False
    assert light.unique_id == "nomaiq_light_s"


@pytest.mark.asyncio
@pytest.mark.parametrize("kelvin,raw", [(2200, 1), (3100, 50), (4000, 100)])
async def test_rgbic_white_range(kelvin, raw):
    light, c, d = make()
    await light.async_turn_on(color_temp_kelvin=kelvin, brightness=128)
    assert c.write.await_args.args[1] == [
        ("color_temp", raw),
        ("mode", "white"),
        ("brightness", 50),
        ("power", 1),
    ]


@pytest.mark.parametrize("raw,kelvin", [(1, 2200), (100, 4000)])
def test_rgbic_reported_white_endpoints(raw, kelvin):
    light, c, d = make(color_temp=raw)
    assert light.color_temp_kelvin == kelvin


@pytest.mark.asyncio
async def test_effect_only_uses_reported_populated_pattern():
    light, c, d = make()
    assert light.effect_list == ["Static 1: Warm"]
    await light.async_turn_on(effect="Static 1: Warm")
    assert c.write.await_args.args[1] == [
        ("st_pat", 0),
        ("mode", "f6static"),
        ("power", 1),
    ]
    with pytest.raises(ServiceValidationError):
        await light.async_turn_on(effect="not reported")
    assert c.write.await_count == 1


def test_malformed_or_unwritable_effect_hidden():
    light, c, d = make(st00="{}", st01="not json")
    assert light.effect_list == []
    d.properties["st00"]["value"] = json.dumps({"c": [1], "n": "Valid"})
    d.properties["st_pat"]["read_only"] = True
    assert light.effect_list == []


@pytest.mark.asyncio
async def test_effect_brightness_preserves_colors_and_saturation():
    light, c, d = make(mode="f6static")
    await light.async_turn_on(brightness=255)
    writes = c.write.await_args.args[1]
    assert writes[0][0] == "st00"
    assert json.loads(writes[0][1]) == {
        "n": "Warm",
        "c": [16711680],
        "cs": [100],
        "b": 100,
    }
    assert "brightness" not in dict(writes)
    assert light.brightness == 128


@pytest.mark.asyncio
async def test_zero_brightness_only_turns_off():
    light, c, d = make()
    await light.async_turn_on(brightness=0, rgb_color=(255, 0, 0))
    assert c.write.await_args.args[1] == [("power", 0)]


def test_readonly_color_does_not_advertise_rgb():
    light, c, d = make()
    d.properties["color_select"]["read_only"] = True
    assert ColorMode.RGB not in NomaRGBIC(c, d).supported_color_modes
