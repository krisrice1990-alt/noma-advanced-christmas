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
from .providers import CONF_PROVIDER, CHRISTMAS, IQ, AUTO
import asyncio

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
    _provider = AUTO

    async def async_step_user(self, user_input=None):
        self._provider = AUTO
        return await self.async_step_credentials(user_input)

    async def async_step_christmas(self, user_input=None):
        self._provider = CHRISTMAS
        return await self.async_step_credentials(user_input)

    async def async_step_iq(self, user_input=None):
        self._provider = IQ
        return await self.async_step_credentials(user_input)

    async def _validate_provider(self, email, password):
        if self._provider == AUTO:

            async def check(provider):
                candidate = NomaConfigFlow()
                candidate.hass = self.hass
                candidate._provider = provider
                try:
                    await candidate._validate_provider(email, password)
                except NomaAuthError:
                    return provider, "not_authenticated"
                except NomaApiError:
                    return provider, "temporarily_unavailable"
                return provider, "authenticated"

            outcomes = dict(await asyncio.gather(check(CHRISTMAS), check(IQ)))
            self._detected = [
                p for p, status in outcomes.items() if status == "authenticated"
            ]
            if not self._detected:
                if "temporarily_unavailable" in outcomes.values():
                    raise NomaApiError("NOMA services are temporarily unavailable")
                raise NomaAuthError("Neither service accepted the credentials")
            required = getattr(self, "_required_providers", [])
            if any(outcomes.get(p) == "not_authenticated" for p in required):
                raise NomaAuthError(
                    "A previously connected service rejected the credentials"
                )
            if any(outcomes.get(p) == "temporarily_unavailable" for p in required):
                raise NomaApiError("A previously connected service is unavailable")
            return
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
            self._provider = user_input.get(CONF_PROVIDER, self._provider)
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
                if self._provider == AUTO:
                    existing = next(
                        (
                            e
                            for e in self._async_current_entries()
                            if e.unique_id == "noma_iq:" + email.lower()
                        ),
                        None,
                    )
                    if existing:
                        return self.async_update_reload_and_abort(
                            existing,
                            unique_id=email.lower(),
                            data_updates={
                                CONF_PROVIDER: AUTO,
                                CONF_EMAIL: email,
                                CONF_PASSWORD: password,
                                "detected_providers": getattr(self, "_detected", []),
                            },
                        )
                return self.async_create_entry(
                    title=f"NOMA Cloud ({email})",
                    data={
                        CONF_EMAIL: email,
                        CONF_PASSWORD: password,
                        CONF_PROVIDER: self._provider,
                        "detected_providers": getattr(
                            self, "_detected", [self._provider]
                        ),
                    },
                )
        schema = STEP_USER_SCHEMA
        if self.show_advanced_options:
            schema = schema.extend(
                {
                    vol.Optional(CONF_PROVIDER, default=self._provider): vol.In(
                        {
                            AUTO: "Automatically check both apps",
                            CHRISTMAS: "Advanced Christmas only",
                            IQ: "NOMA iQ only",
                        }
                    )
                }
            )
        return self.async_show_form(
            step_id="credentials", data_schema=schema, errors=errors
        )

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        self._provider = AUTO
        if any(
            other.entry_id != entry.entry_id
            and other.data.get(CONF_EMAIL, "").strip().lower()
            == entry.data[CONF_EMAIL].strip().lower()
            for other in self._async_current_entries()
        ):
            return self.async_abort(reason="already_configured")
        errors = {}
        if user_input is not None:
            try:
                await self._validate_provider(
                    entry.data[CONF_EMAIL], user_input[CONF_PASSWORD]
                )
            except NomaAuthError:
                errors["base"] = "invalid_auth"
            except NomaApiError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_PROVIDER: AUTO,
                        "detected_providers": getattr(self, "_detected", []),
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                    },
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            errors=errors,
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
        self._required_providers = reauth_entry.data.get("detected_providers", [])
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
