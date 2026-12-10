from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from homeassistant.exceptions import HomeAssistantError
from custom_components.noma_advanced_christmas.iq.model import DeviceState
from custom_components.noma_advanced_christmas.iq.light import NomaLight
from custom_components.noma_advanced_christmas.iq.cover import NomaGarageDoor
from custom_components.noma_advanced_christmas.iq.fan import NomaFan
from custom_components.noma_advanced_christmas.iq.climate import NomaClimate


def fixture(model, values):
    d = DeviceState(
        "serial",
        model,
        "Test",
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
        device=lambda serial: d,
        write=AsyncMock(),
        last_update_success=True,
        config_entry=None,
    )
    return c, d


@pytest.mark.asyncio
async def test_light_command_matches_app_not_hue():
    c, d = fixture(
        "a19-color",
        dict(
            power=0,
            brightness=50,
            color_select=0,
            color_saturation=100,
            mode="white",
            color_bright=50,
        ),
    )
    light = NomaLight(c, d)
    c.write.assert_not_called()
    await light.async_turn_on(rgb_color=(255, 0, 0), brightness=255)
    assert c.write.await_args.args == (
        "serial",
        [
            ("color_select", 16711680),
            ("color_saturation", 100),
            ("mode", "colour"),
            ("brightness", 100),
            ("color_bright", 100),
            ("power", 1),
        ],
    )
    assert light.is_on is False
    assert light.unique_id == "nomaiq_light_serial"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "state,method,allowed",
    [
        ("closed", "async_open_cover", True),
        ("opened", "async_close_cover", True),
        ("closed", "async_close_cover", False),
        ("opened", "async_open_cover", False),
    ],
)
async def test_garage_direction_and_noop(state, method, allowed):
    c, d = fixture("gdo", dict(door_status=state, door_toggle="0"))
    entity = NomaGarageDoor(c, d)
    c.write.assert_not_called()
    await getattr(entity, method)()
    assert c.write.await_count == int(allowed)
    assert entity.unique_id == "nomaiq_cover_serial"


@pytest.mark.asyncio
async def test_unknown_garage_never_toggles():
    c, d = fixture("gdo", dict(door_status="unknown", door_toggle="0"))
    entity = NomaGarageDoor(c, d)
    for method in [entity.async_open_cover, entity.async_close_cover]:
        with pytest.raises(HomeAssistantError):
            await method()
    c.write.assert_not_called()


def test_entities_read_replacement_snapshots():
    c, d = fixture("ceiling-fan", dict(fan_control=1, fan_speed=6))
    fan = NomaFan(c, d)
    assert fan.percentage == 100
    c.device = lambda serial: DeviceState(
        "serial", "ceiling-fan", "Test", {"fan_control": {"value": 0}}
    )
    assert fan.percentage == 0
    c.device = lambda serial: DeviceState(
        "serial", "ceiling-fan", "Test", {"fan_control": {"value": "unknown"}}
    )
    assert fan.percentage is None


@pytest.mark.asyncio
async def test_ac_units_and_reported_mode():
    c, d = fixture(
        "port-ac",
        dict(
            power=1,
            mode="Cool",
            mode_status="Dry",
            temp_unit="F",
            ambient_temp=74,
            target_temp=72,
        ),
    )
    ac = NomaClimate(c, d)
    assert ac.native_temperature_unit == "°F"
    assert ac.min_temp == 61
    assert ac.hvac_mode == "dry"
    await ac.async_set_temperature(temperature=70)
    assert c.write.await_args.args == ("serial", [("target_temp", 70)])
