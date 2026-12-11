"""Expose measured Wi-Fi signal only when the device reports the property."""

from types import SimpleNamespace
import pytest
from homeassistant.helpers.entity import EntityCategory
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from custom_components.noma_advanced_christmas.iq.model import DeviceState
from custom_components.noma_advanced_christmas.iq.profiles import extra_controls
from custom_components.noma_advanced_christmas.iq.sensor import NomaSensor


def test_signal_strength_requires_reported_property():
    device = DeviceState("TEST", "a19-edison", "Test")
    assert not any(s.prop == "wifi_rssi" for s in extra_controls(device))
    device.properties["wifi_rssi"] = {
        "value": -36,
        "base_type": "integer",
        "read_only": True,
    }
    spec = next(s for s in extra_controls(device) if s.prop == "wifi_rssi")
    c = SimpleNamespace(
        data={device.serial: device},
        device=lambda serial: device,
        last_update_success=True,
        config_entry=None,
    )
    sensor = NomaSensor(c, device, spec)
    assert sensor.native_value == -36
    assert sensor.device_class == SensorDeviceClass.SIGNAL_STRENGTH
    assert sensor.native_unit_of_measurement == "dBm"
    assert sensor.state_class == SensorStateClass.MEASUREMENT
    assert sensor.entity_category == EntityCategory.DIAGNOSTIC
    assert not spec.writable
    assert sensor.unique_id == "nomaiq_wifi_rssi_TEST"


@pytest.mark.parametrize(
    "value", [None, "not reported", float("nan"), float("inf"), True]
)
def test_invalid_rssi_is_unknown(value):
    device = DeviceState("TEST", "a19-edison", "Test", {"wifi_rssi": {"value": value}})
    spec = next(s for s in extra_controls(device) if s.prop == "wifi_rssi")
    c = SimpleNamespace(
        data={device.serial: device},
        device=lambda serial: device,
        last_update_success=True,
        config_entry=None,
    )
    assert NomaSensor(c, device, spec).native_value is None
