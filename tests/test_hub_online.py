from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.helpers.entity import EntityCategory
from custom_components.noma_advanced_christmas.binary_sensor import (
    NomaHubOnline,
    _async_setup_christmas,
)
from custom_components.noma_advanced_christmas.protocol import NomaDevice
from custom_components.noma_advanced_christmas.const import DOMAIN


def setup():
    hub = NomaDevice(mac="000000000001", name="Hub", is_hub=True, online=True)
    c = SimpleNamespace(
        data={hub.key: hub},
        client=SimpleNamespace(mqtt_connected=True),
        last_update_success=True,
        config_entry=None,
    )
    return c, hub, NomaHubOnline(c, hub)


def test_hub_has_diagnostic_connectivity_entity_on_same_device():
    c, hub, e = setup()
    assert e.unique_id == hub.key + "_online"
    assert e.device_class == BinarySensorDeviceClass.CONNECTIVITY
    assert e.entity_category == EntityCategory.DIAGNOSTIC
    assert e.device_info["identifiers"] == {(DOMAIN, hub.key)}
    assert e.entity_registry_enabled_default


def test_cloud_mqtt_connection_is_not_proof_hub_online():
    c, hub, e = setup()
    assert e.available and e.is_on
    hub.online = False
    assert e.available and e.is_on is False
    assert e.extra_state_attributes["cloud_connected"] is True


def test_unknown_after_transport_loss_failed_refresh_or_device_removal():
    c, hub, e = setup()
    c.client.mqtt_connected = False
    assert not e.available
    c.client.mqtt_connected = True
    c.last_update_success = False
    assert not e.available
    c.last_update_success = True
    c.data = {}
    assert not e.available and e.is_on is None


def test_reads_replaced_cloud_snapshot_instead_of_stale_device():
    c, hub, e = setup()
    c.data = {hub.key: NomaDevice(mac=hub.mac, is_hub=True, online=False)}
    assert e.is_on is False
    c.data = {hub.key: NomaDevice(mac=hub.mac, is_hub=True, online=True)}
    assert e.available and e.is_on is True


@pytest.mark.asyncio
async def test_hubs_only_and_late_discovery_without_duplicates():
    c, hub, e = setup()
    listeners = []
    c.data["light"] = NomaDevice(mac="000000000002", online=True)
    c.async_add_listener = lambda callback: listeners.append(callback) or Mock()
    entry = SimpleNamespace(entry_id="entry", async_on_unload=Mock())
    hass = SimpleNamespace(data={DOMAIN: {"entry": c}})
    add = Mock()
    await _async_setup_christmas(hass, entry, add)
    assert len(add.call_args.args[0]) == 1
    listeners[0]()
    assert add.call_count == 1
    c.data["another"] = NomaDevice(mac="000000000003", is_hub=True, online=False)
    listeners[0]()
    assert add.call_count == 2 and len(add.call_args.args[0]) == 1
    entry.async_on_unload.assert_called_once()
