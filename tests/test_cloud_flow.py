from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import pytest
from custom_components.noma_advanced_christmas import config_flow as module
from custom_components.noma_advanced_christmas.iq import setup as iq_setup
from custom_components.noma_advanced_christmas.iq.api import NomaAuthError


def flow():
    f = module.NomaConfigFlow()
    f.hass = SimpleNamespace()
    f.async_show_menu = Mock(return_value={"menu": True})
    f.async_show_form = Mock(side_effect=lambda **kwargs: kwargs)
    f.async_create_entry = Mock(side_effect=lambda **kwargs: kwargs)
    f.async_set_unique_id = AsyncMock()
    f._abort_if_unique_id_configured = Mock()
    f._async_current_entries = Mock(return_value=[])
    return f


@pytest.mark.asyncio
async def test_service_selection_is_explicit():
    f = flow()
    await f.async_step_user()
    assert f.async_show_menu.call_args.kwargs["menu_options"] == [
        "christmas",
        "iq",
        "both",
    ]
    f.async_show_form.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provider,step,unique",
    [
        ("advanced_christmas", "christmas", "test@example.invalid"),
        ("noma_iq", "iq", "noma_iq:test@example.invalid"),
    ],
)
async def test_family_accounts_do_not_collide(provider, step, unique):
    f = flow()
    f._validate_provider = AsyncMock()
    result = await getattr(f, "async_step_" + step)(
        {"email": " Test@example.invalid ", "password": "unused"}
    )
    f.async_set_unique_id.assert_awaited_once_with(unique)
    f._abort_if_unique_id_configured.assert_called_once()
    assert result["data"]["provider"] == provider
    assert result["data"]["email"] == "Test@example.invalid"


@pytest.mark.asyncio
async def test_iq_validation_uses_only_iq(monkeypatch):
    f = flow()
    f._provider = "noma_iq"
    transport = SimpleNamespace(
        authenticate=AsyncMock(), devices=AsyncMock(), write=Mock()
    )
    monkeypatch.setattr(iq_setup, "make_transport", lambda *args: transport)
    christmas = AsyncMock()
    monkeypatch.setattr(module, "_async_validate", christmas)
    await f._validate_provider("test@example.invalid", "unused")
    transport.authenticate.assert_awaited_once()
    transport.devices.assert_awaited_once()
    transport.write.assert_not_called()
    christmas.assert_not_called()


@pytest.mark.asyncio
async def test_iq_auth_error_is_sanitized(monkeypatch):
    f = flow()
    transport = SimpleNamespace(
        authenticate=AsyncMock(side_effect=NomaAuthError("rejected"))
    )
    monkeypatch.setattr(iq_setup, "make_transport", lambda *args: transport)
    result = await f.async_step_iq(
        {"email": "test@example.invalid", "password": "unused"}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    f.async_create_entry.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "data,expected", [({}, "advanced_christmas"), ({"provider": "noma_iq"}, "noma_iq")]
)
async def test_reauth_retains_family(data, expected):
    f = flow()
    entry = SimpleNamespace(data={**data, "email": "test@example.invalid"})
    f._get_reauth_entry = Mock(return_value=entry)
    f._validate_provider = AsyncMock()
    f.async_update_reload_and_abort = Mock(return_value={"done": True})
    await f.async_step_reauth_confirm({"password": "new-unused"})
    assert f._provider == expected
    f.async_update_reload_and_abort.assert_called_once_with(
        entry, data_updates={"password": "new-unused"}
    )
