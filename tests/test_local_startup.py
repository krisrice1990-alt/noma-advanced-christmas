"""Cached startup must not call cloud authentication or discovery."""

from dataclasses import asdict
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import time

import pytest
from custom_components.noma_advanced_christmas import local_cache
from custom_components.noma_advanced_christmas.providers import IQ, CHRISTMAS
from custom_components.noma_advanced_christmas.iq.model import DeviceState
from custom_components.noma_advanced_christmas.iq.coordinator import (
    NomaIQDataUpdateCoordinator,
)
from custom_components.noma_advanced_christmas.coordinator import (
    NomaCoordinator,
    NomaHubPresenceCoordinator,
)
from custom_components.noma_advanced_christmas.api import NomaClient
from custom_components.noma_advanced_christmas.protocol import NomaDevice
from homeassistant.helpers.update_coordinator import UpdateFailed


def entry():
    return SimpleNamespace(
        entry_id="test",
        options={},
        data={
            "email": "test@example.invalid",
            "password": "private-password",
        },
    )


@pytest.mark.asyncio
async def test_cache_is_account_bound_and_contains_no_account_credentials(monkeypatch):
    store = SimpleNamespace(async_load=AsyncMock(), async_save=AsyncMock())
    monkeypatch.setattr(local_cache, "Store", lambda *args: store)
    cache = local_cache.LocalDeviceCache(None, entry(), IQ)
    await cache.save([{"serial": "test"}])
    payload = store.async_save.call_args.args[0]
    assert "test@example.invalid" not in str(payload)
    assert "private-password" not in str(payload)
    store.async_load.return_value = payload
    assert await cache.load() == payload
    assert cache.fresh()
    other = entry()
    other.data = {**other.data, "email": "different@example.invalid"}
    assert await local_cache.LocalDeviceCache(None, other, IQ).load() is None
    store.async_load.return_value = {"account": cache.account, "devices": "broken"}
    assert await cache.load() is None


@pytest.mark.asyncio
async def test_iq_restores_capabilities_and_known_keys_without_cloud(monkeypatch):
    device = DeviceState(
        "TEST1",
        "a19-edison",
        "Test",
        {"power": {"value": 1, "base_type": "integer", "read_only": False}},
    )
    cache = SimpleNamespace(
        load=AsyncMock(
            return_value={
                "devices": [asdict(device)],
                "metadata": {"TEST1": {"lan_ip": "192.168.90.10", "lan_enabled": True}},
            }
        )
    )
    monkeypatch.setattr(local_cache, "LocalDeviceCache", lambda *args: cache)
    c = object.__new__(NomaIQDataUpdateCoordinator)
    c.entry, c.hass = entry(), None
    c.transport = SimpleNamespace(authenticate=AsyncMock(), devices=AsyncMock())
    local = SimpleNamespace(
        keys={"TEST1": {"key": "test-only", "key_id": 1}}, sync=AsyncMock()
    )
    c.local = local
    c.ensure_local = AsyncMock()
    c.cloud_retry_after = 0
    c.async_set_updated_data = Mock()
    assert await c.async_restore_local()
    c.transport.authenticate.assert_not_called()
    c.transport.devices.assert_not_called()
    assert local.sync.call_args.kwargs == {"allow_key_fetch": False}
    restored = c.async_set_updated_data.call_args.args[0]["TEST1"]
    assert not restored.online
    assert restored.writable("power")
    assert not c.cloud_authenticated
    assert c.startup_source == "local_cache"


@pytest.mark.asyncio
async def test_iq_normal_setup_returns_cached_coordinator_before_sign_in(monkeypatch):
    from custom_components.noma_advanced_christmas.iq import setup

    transport = SimpleNamespace(authenticate=AsyncMock())
    coordinator = SimpleNamespace(async_restore_local=AsyncMock(return_value=True))
    monkeypatch.setattr(setup, "make_transport", lambda *args: transport)
    monkeypatch.setattr(setup, "NomaIQDataUpdateCoordinator", lambda *args: coordinator)
    assert await setup.setup_coordinator(None, entry()) is coordinator
    transport.authenticate.assert_not_called()


@pytest.mark.asyncio
async def test_christmas_normal_setup_avoids_cloud_and_mqtt_on_cache_hit(monkeypatch):
    import custom_components.noma_advanced_christmas as integration

    client = SimpleNamespace(async_start_mqtt=AsyncMock())
    c = SimpleNamespace(async_restore_local=AsyncMock(return_value=True))
    monkeypatch.setattr(integration, "async_get_clientsession", lambda *args: None)
    monkeypatch.setattr(integration, "NomaClient", lambda *args: client)
    monkeypatch.setattr(integration, "NomaCoordinator", lambda *args: c)
    assert await integration.setup_christmas(None, entry()) is c
    client.async_start_mqtt.assert_not_called()


@pytest.mark.asyncio
async def test_christmas_restores_device_identity_and_defers_cloud_presence(
    monkeypatch,
):
    device = NomaDevice("001122334455", name="Test hub", is_hub=True, online=True)
    cache = SimpleNamespace(load=AsyncMock(return_value={"devices": [asdict(device)]}))
    monkeypatch.setattr(local_cache, "LocalDeviceCache", lambda *args: cache)
    c = object.__new__(NomaCoordinator)
    c.entry, c.hass = entry(), None
    c.client = NomaClient(None, "", "")
    c.client.local = SimpleNamespace()
    c.client.async_refresh_devices = AsyncMock()
    c.ensure_local = AsyncMock()
    c.cloud_retry_after = 0
    c.async_set_updated_data = Mock()
    assert await c.async_restore_local()
    c.client.async_refresh_devices.assert_not_called()
    assert not c.client.devices[device.key].online
    assert c.client.rest.defer_cloud_presence
    assert c.startup_source == "local_cache"
    presence = object.__new__(NomaHubPresenceCoordinator)
    presence.rest = c.client.rest
    presence.rest.async_get_linelist = AsyncMock()
    with pytest.raises(UpdateFailed):
        await presence._async_update_data()
    presence.rest.async_get_linelist.assert_not_called()


@pytest.mark.asyncio
async def test_healthy_cached_iq_poll_uses_lan_and_skips_sign_in():
    d = DeviceState("TEST1", "a19-edison", "Test")
    c = object.__new__(NomaIQDataUpdateCoordinator)
    c.ensure_local = AsyncMock()
    c.cloud_retry_after = 0
    c.cache = SimpleNamespace(fresh=lambda: True)
    c.data = {d.serial: d}
    c.local = SimpleNamespace(
        connected=lambda serial: True,
        devices={d.serial: SimpleNamespace(request_properties=Mock())},
        supports=lambda *args: True,
        fallback=lambda: c.data,
    )
    c.transport = SimpleNamespace(authenticate=AsyncMock(), devices=AsyncMock())
    assert await c._async_update_data() == c.data
    c.transport.authenticate.assert_not_called()
    c.transport.devices.assert_not_called()
