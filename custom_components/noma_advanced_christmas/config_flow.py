"""Config flow for NOMA Advanced Christmas.

The user signs in with the same email/password they use in the official
NOMA Advanced Christmas app. Credentials are validated with a real login
plus a device-list fetch before the entry is created.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import NomaApiError, NomaAuthError, NomaRestClient
from .const import DOMAIN
from .providers import CONF_PROVIDER, CHRISTMAS, IQ

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
    }
)


async def _async_validate(hass: HomeAssistant, email: str, password: str) -> None:
    """Raise NomaAuthError / NomaApiError if the credentials don't work."""
    session = async_get_clientsession(hass)
    client = NomaRestClient(session, email, password)
    await client.async_validate()


class NomaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for NOMA Advanced Christmas."""

    VERSION = 1
    _provider = CHRISTMAS

    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id="user", menu_options=["christmas", "iq"])

    async def async_step_christmas(self, user_input=None):
        self._provider = CHRISTMAS
        return await self.async_step_credentials(user_input)

    async def async_step_iq(self, user_input=None):
        self._provider = IQ
        return await self.async_step_credentials(user_input)

    async def _validate_provider(self, email, password):
        if self._provider == CHRISTMAS:
            await _async_validate(self.hass, email, password)
            return
        from .iq.setup import make_transport
        from .iq.api import NomaAuthError as IQAuthError, NomaError

        transport = make_transport(self.hass, email, password)
        try:
            await transport.authenticate()
            await transport.devices()
        except IQAuthError as err:
            raise NomaAuthError("NOMA iQ credentials rejected") from err
        except NomaError as err:
            raise NomaApiError("NOMA iQ service unavailable") from err

    async def async_step_credentials(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip()
            password = user_input[CONF_PASSWORD]
            try:
                await self._validate_provider(email, password)
            except NomaAuthError:
                errors["base"] = "invalid_auth"
            except NomaApiError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error during NOMA validation")
                errors["base"] = "unknown"
            else:
                unique_id = ("noma_iq:" if self._provider == IQ else "") + email.lower()
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{'NOMA iQ' if self._provider == IQ else 'Advanced Christmas'} ({email})",
                    data={
                        CONF_EMAIL: email,
                        CONF_PASSWORD: password,
                        CONF_PROVIDER: self._provider,
                    },
                )
        return self.async_show_form(
            step_id="credentials", data_schema=STEP_USER_SCHEMA, errors=errors
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> FlowResult:
        """Start a reauthentication flow."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()
        self._provider = reauth_entry.data.get(CONF_PROVIDER, CHRISTMAS)
        if user_input is not None:
            email = reauth_entry.data[CONF_EMAIL]
            password = user_input[CONF_PASSWORD]
            try:
                await self._validate_provider(email, password)
            except NomaAuthError:
                errors["base"] = "invalid_auth"
            except NomaApiError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error during NOMA reauth")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry, data_updates={CONF_PASSWORD: password}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            errors=errors,
        )
