from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import pytest
import custom_components.noma_advanced_christmas as integration
from custom_components.noma_advanced_christmas.iq import setup as iq_setup
from custom_components.noma_advanced_christmas.iq.api import NomaError, NomaAuthError
from custom_components.noma_advanced_christmas.iq.discovery import setup_entities
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady


def setup(monkeypatch):
    transport = SimpleNamespace(authenticate=AsyncMock(), write=AsyncMock())
    coordinator = SimpleNamespace(
        async_config_entry_first_refresh=AsyncMock(),
        async_restore_local=AsyncMock(return_value=False),
        async_shutdown=AsyncMock(),
    )
    hass = SimpleNamespace(
        data={},
        config_entries=SimpleNamespace(
            async_forward_entry_setups=AsyncMock(),
            async_unload_platforms=AsyncMock(return_value=True),
        ),
    )
    entry = SimpleNamespace(
        entry_id="iq",
        data={
            "provider": "noma_iq",
            "email": "test@example.invalid",
            "password": "unused",
        },
    )
    monkeypatch.setattr(iq_setup, "make_transport", lambda *args: transport)
    monkeypatch.setattr(
        iq_setup, "NomaIQDataUpdateCoordinator", lambda *args: coordinator
    )
    return hass, entry, transport, coordinator


@pytest.mark.asyncio
async def test_setup_reload_never_writes(monkeypatch):
    hass, entry, transport, c = setup(monkeypatch)
    for _ in range(2):
        assert await integration.async_setup_entry(hass, entry)
        assert entry.runtime_data is c
        assert await integration.async_unload_entry(hass, entry)
        assert not hass.data[integration.DOMAIN]
    transport.write.assert_not_called()
    assert c.async_config_entry_first_refresh.await_count == 2
    assert c.async_shutdown.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cause,expected",
    [
        (NomaError("offline"), ConfigEntryNotReady),
        (NomaAuthError("expired"), ConfigEntryAuthFailed),
    ],
)
async def test_startup_failure_recovers(monkeypatch, cause, expected):
    hass, entry, transport, c = setup(monkeypatch)
    transport.authenticate.side_effect = [cause, None]
    with pytest.raises(expected):
        await integration.async_setup_entry(hass, entry)
    hass.config_entries.async_forward_entry_setups.assert_not_called()
    assert not hass.data
    assert await integration.async_setup_entry(hass, entry)
    transport.write.assert_not_called()


@pytest.mark.asyncio
async def test_refused_unload_preserves_session(monkeypatch):
    hass, entry, transport, c = setup(monkeypatch)
    await integration.async_setup_entry(hass, entry)
    hass.config_entries.async_unload_platforms.return_value = False
    assert not await integration.async_unload_entry(hass, entry)
    c.async_shutdown.assert_not_called()
    assert hass.data[integration.DOMAIN][entry.entry_id] is c


@pytest.mark.asyncio
async def test_platform_failure_cleans_up(monkeypatch):
    hass, entry, transport, c = setup(monkeypatch)
    hass.config_entries.async_forward_entry_setups.side_effect = RuntimeError(
        "platform"
    )
    with pytest.raises(RuntimeError):
        await integration.async_setup_entry(hass, entry)
    c.async_shutdown.assert_awaited_once()
    assert not hass.data[integration.DOMAIN]


def test_legacy_platforms_and_provider_isolation():
    legacy = SimpleNamespace(data={})
    assert integration.platforms_for(legacy) == integration.PLATFORMS
    assert "number" in integration.platforms_for(legacy)
    iq = SimpleNamespace(data={"provider": "noma_iq"})
    assert "climate" in integration.platforms_for(iq)
    assert "lock" not in integration.platforms_for(iq)
    assert "number" not in integration.platforms_for(iq)


def test_later_discovery_without_duplicates():
    listeners = []
    c = SimpleNamespace(
        data={}, async_add_listener=lambda cb: listeners.append(cb) or Mock()
    )
    entry = SimpleNamespace(runtime_data=c, async_on_unload=Mock())
    add = Mock()
    setup_entities(
        None, entry, add, lambda coordinator, d: [SimpleNamespace(unique_id=d)]
    )
    add.assert_not_called()
    c.data = {"a": "one"}
    listeners[0]()
    listeners[0]()
    assert add.call_count == 1
    c.data["b"] = "two"
    listeners[0]()
    assert add.call_count == 2
