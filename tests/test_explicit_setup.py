from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import pytest
from custom_components.noma_advanced_christmas.config_flow import NomaConfigFlow
from custom_components.noma_advanced_christmas.api import NomaAuthError
from custom_components.noma_advanced_christmas.providers import (
    CHRISTMAS,
    IQ,
    AUTO,
    credentials,
    account_keys,
)


def flow():
    f = NomaConfigFlow()
    f.hass = SimpleNamespace()
    f._async_current_entries = Mock(return_value=[])
    f.async_set_unique_id = AsyncMock()
    f._abort_if_unique_id_configured = Mock()
    f.async_create_entry = Mock(side_effect=lambda **kwargs: kwargs)
    f.async_show_form = Mock(side_effect=lambda **kwargs: kwargs)
    f._validate_one = AsyncMock()
    return f


@pytest.mark.asyncio
@pytest.mark.parametrize("step,provider", [("christmas", CHRISTMAS), ("iq", IQ)])
async def test_single_service_only_validates_selected_provider(step, provider):
    f = flow()
    f._validate_provider = AsyncMock()
    await getattr(f, "async_step_" + step)(
        {"email": "test@example.invalid", "password": "single-password"}
    )
    assert f._provider == provider
    f._validate_provider.assert_awaited_once_with(
        "test@example.invalid", "single-password"
    )
    assert f.async_create_entry.call_args.kwargs["data"]["provider"] == provider


@pytest.mark.asyncio
async def test_both_requires_shared_choice_before_login():
    f = flow()
    result = await f.async_step_both()
    assert result["step_id"] == "both"
    assert not f.async_create_entry.called
    assert (await f.async_step_both({"shared_credentials": True}))[
        "step_id"
    ] == "credentials"
    assert f._required_providers == [CHRISTMAS, IQ]


@pytest.mark.asyncio
async def test_shared_both_creates_only_one_entry(monkeypatch):
    f = flow()
    seen = []
    original = NomaConfigFlow._validate_provider

    async def validate(self, email, password):
        if self._provider == AUTO:
            return await original(self, email, password)
        seen.append((self._provider, email, password))

    monkeypatch.setattr(NomaConfigFlow, "_validate_provider", validate)
    await f.async_step_both({"shared_credentials": True})
    result = await f.async_step_credentials(
        {"email": "test@example.invalid", "password": "shared-password"}
    )
    assert {p for p, e, pw in seen} == {CHRISTMAS, IQ}
    assert all(pw == "shared-password" for p, e, pw in seen)
    assert result["data"]["credential_mode"] == "shared"
    f.async_create_entry.assert_called_once()


@pytest.mark.asyncio
async def test_both_does_not_silently_accept_only_one(monkeypatch):
    f = flow()
    original = NomaConfigFlow._validate_provider

    async def validate(self, email, password):
        if self._provider == AUTO:
            return await original(self, email, password)
        if self._provider == IQ:
            raise NomaAuthError("rejected")

    monkeypatch.setattr(NomaConfigFlow, "_validate_provider", validate)
    await f.async_step_both({"shared_credentials": True})
    result = await f.async_step_credentials(
        {"email": "test@example.invalid", "password": "unused"}
    )
    assert result["errors"] == {"base": "invalid_auth_iq"}
    f.async_create_entry.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "iq_email", ["same@example.invalid", "different@example.invalid"]
)
async def test_separate_logins_keep_credentials_independent(iq_email):
    f = flow()
    assert (await f.async_step_both({"shared_credentials": False}))[
        "step_id"
    ] == "christmas_credentials"
    result = await f.async_step_christmas_credentials(
        {"email": "same@example.invalid", "password": "christmas-password"}
    )
    assert result["step_id"] == "iq_credentials"
    f.async_create_entry.assert_not_called()
    result = await f.async_step_iq_credentials(
        {"email": iq_email, "password": "iq-password"}
    )
    data = result["data"]
    assert credentials(data, CHRISTMAS) == (
        "same@example.invalid",
        "christmas-password",
    )
    assert credentials(data, IQ) == (iq_email, "iq-password")
    assert data["provider"] == AUTO
    assert data["credential_mode"] == "separate"
    assert f._validate_one.await_args_list[0].args[0] == CHRISTMAS
    assert f._validate_one.await_args_list[1].args[0] == IQ
    f.async_create_entry.assert_called_once()


@pytest.mark.asyncio
async def test_second_login_failure_retains_first_for_retry():
    f = flow()
    await f.async_step_both({"shared_credentials": False})
    await f.async_step_christmas_credentials(
        {"email": "test@example.invalid", "password": "first"}
    )
    f._validate_one.side_effect = [NomaAuthError("rejected"), None]
    assert (
        await f.async_step_iq_credentials(
            {"email": "iq@example.invalid", "password": "wrong"}
        )
    )["errors"] == {"base": "invalid_auth"}
    f.async_create_entry.assert_not_called()
    result = await f.async_step_iq_credentials(
        {"email": "iq@example.invalid", "password": "correct"}
    )
    assert credentials(result["data"], CHRISTMAS)[1] == "first"
    assert f._validate_one.await_count == 3


@pytest.mark.asyncio
async def test_separate_reauth_updates_same_entry():
    f = flow()
    data = {
        "provider": AUTO,
        "credential_mode": "separate",
        "email": "c@example.invalid",
        "password": "old-c",
        "iq_email": "i@example.invalid",
        "iq_password": "old-i",
    }
    entry = SimpleNamespace(entry_id="entry", data=data)
    f._get_reauth_entry = Mock(return_value=entry)
    f._async_current_entries = Mock(return_value=[entry])
    f.async_update_reload_and_abort = Mock(side_effect=lambda *args, **kwargs: kwargs)
    assert (await f.async_step_reauth_confirm())["step_id"] == "christmas_credentials"
    await f.async_step_christmas_credentials(
        {"email": "c@example.invalid", "password": "new-c"}
    )
    result = await f.async_step_iq_credentials(
        {"email": "i@example.invalid", "password": "new-i"}
    )
    assert result["data"]["password"] == "new-c"
    assert result["data"]["iq_password"] == "new-i"
    assert f.async_update_reload_and_abort.call_args.args[0] is entry
    f.async_create_entry.assert_not_called()


def test_duplicate_check_uses_each_service_email():
    data = {
        "provider": AUTO,
        "credential_mode": "separate",
        "email": "C@Example.invalid",
        "iq_email": "I@Example.invalid",
    }
    assert account_keys(data) == {
        (CHRISTMAS, "c@example.invalid"),
        (IQ, "i@example.invalid"),
    }


@pytest.mark.asyncio
async def test_backend_factories_receive_their_own_credentials(monkeypatch):
    import custom_components.noma_advanced_christmas as integration
    from custom_components.noma_advanced_christmas.iq import setup as iq_setup

    entry = SimpleNamespace(
        data={
            "provider": AUTO,
            "credential_mode": "separate",
            "email": "c@example.invalid",
            "password": "christmas-secret",
            "iq_email": "i@example.invalid",
            "iq_password": "iq-secret",
        }
    )
    c = SimpleNamespace(
        async_config_entry_first_refresh=AsyncMock(),
        async_restore_local=AsyncMock(return_value=False),
        async_shutdown=AsyncMock(),
    )
    client = SimpleNamespace(async_start_mqtt=AsyncMock())
    christmas_client = Mock(return_value=client)
    iq_transport = SimpleNamespace(authenticate=AsyncMock())
    transport_factory = Mock(return_value=iq_transport)
    monkeypatch.setattr(integration, "async_get_clientsession", lambda hass: None)
    monkeypatch.setattr(integration, "NomaClient", christmas_client)
    monkeypatch.setattr(integration, "NomaCoordinator", lambda *args: c)
    monkeypatch.setattr(iq_setup, "make_transport", transport_factory)
    monkeypatch.setattr(iq_setup, "NomaIQDataUpdateCoordinator", lambda *args: c)
    await integration.setup_christmas(None, entry)
    await iq_setup.setup_coordinator(None, entry)
    assert christmas_client.call_args.args[1:] == (
        "c@example.invalid",
        "christmas-secret",
    )
    assert transport_factory.call_args.args[1:] == ("i@example.invalid", "iq-secret")
