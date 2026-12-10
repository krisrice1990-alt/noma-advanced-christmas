"""Async client for the NOMA Advanced Christmas cloud.

HA-free: this module knows nothing about Home Assistant. It implements,
exactly like the Android app:

* REST login at noma-api.echo-xm.com (OAuth2 password grant using the
  app's own hard-coded client credentials) and /device/searchlist.
* Guest AWS credentials from the app's Cognito Identity pool
  (GetId -> GetCredentialsForIdentity, no user identity, like the app).
* MQTT over WebSocket to the app's AWS IoT endpoint using a SigV4
  presigned URL and paho-mqtt in its own thread, with callbacks
  marshalled onto the asyncio event loop.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import ssl
import time
import urllib.parse
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Optional

import aiohttp

try:  # Home Assistant package context
    from .const import (
        API_ACCEPT_HEADER,
        API_LINELIST_URL,
        API_SEARCHLIST_URL,
        API_TOKEN_URL,
        AWS_REGION,
        COGNITO_IDENTITY_POOL_ID,
        COGNITO_IDENTITY_URL,
        CREDENTIAL_REFRESH_MARGIN,
        EFFECT_MODE_RAW,
        IOT_ENDPOINT,
        IOT_PORT,
        OAUTH_CLIENT_ID,
        OAUTH_CLIENT_SECRET,
        OP_COMBO,
        OP_DIMMER,
        OP_LIGHTSHOW,
        OP_MOTION,
        OP_POWER,
        OP_READ_AIRBLOWN,
        OP_READ_STATUS,
        OP_READ_TYPE,
        OP_SPEED,
        OP_THEME,
        PUBLISH_TOPIC_TEMPLATE,
        SUBSCRIBE_TOPIC_TEMPLATE,
    )
    from .protocol import (
        NomaDevice,
        StateUpdate,
        build_frame,
        merge_searchlist,
        normalize_mac,
        parse_message,
        parse_searchlist,
        wrap_sendb,
    )
except ImportError:  # standalone / test context
    from const import (  # type: ignore[no-redef]
        API_ACCEPT_HEADER,
        API_LINELIST_URL,
        API_SEARCHLIST_URL,
        API_TOKEN_URL,
        AWS_REGION,
        COGNITO_IDENTITY_POOL_ID,
        COGNITO_IDENTITY_URL,
        CREDENTIAL_REFRESH_MARGIN,
        EFFECT_MODE_RAW,
        IOT_ENDPOINT,
        IOT_PORT,
        OAUTH_CLIENT_ID,
        OAUTH_CLIENT_SECRET,
        OP_COMBO,
        OP_DIMMER,
        OP_LIGHTSHOW,
        OP_MOTION,
        OP_POWER,
        OP_READ_AIRBLOWN,
        OP_READ_STATUS,
        OP_READ_TYPE,
        OP_SPEED,
        OP_THEME,
        PUBLISH_TOPIC_TEMPLATE,
        SUBSCRIBE_TOPIC_TEMPLATE,
    )
    from protocol import (  # type: ignore[no-redef]
        NomaDevice,
        StateUpdate,
        build_frame,
        merge_searchlist,
        normalize_mac,
        parse_message,
        parse_searchlist,
        wrap_sendb,
    )

_LOGGER = logging.getLogger(__name__)


class NomaError(Exception):
    """Base error for the NOMA client."""


class NomaAuthError(NomaError):
    """The account credentials were rejected (re-login will not help)."""


class NomaApiError(NomaError):
    """The cloud API or transport failed in a retryable way."""


# ---------------------------------------------------------------------------
# REST client
# ---------------------------------------------------------------------------


class NomaRestClient:
    """OAuth2 login + device list against noma-api.echo-xm.com."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        password: str,
    ) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._access_token: Optional[str] = None
        self._refresh_token: Optional[str] = None

    @property
    def access_token(self) -> Optional[str]:
        return self._access_token

    async def async_login(self) -> None:
        """Log in with the account email/password (password grant)."""
        form = {
            "username": self._email,
            "password": self._password,
            "grant_type": "password",
            "client_id": OAUTH_CLIENT_ID,
            "client_secret": OAUTH_CLIENT_SECRET,
        }
        try:
            async with self._session.post(
                API_TOKEN_URL,
                data=form,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                body = await resp.json(content_type=None)
                if resp.status in (400, 401, 403):
                    raise NomaAuthError(
                        f"NOMA login rejected (HTTP {resp.status})"
                    )
                if resp.status != 200:
                    raise NomaApiError(f"NOMA login failed (HTTP {resp.status})")
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise NomaApiError(f"NOMA login request failed: {err}") from err
        if not isinstance(body, dict) or not body.get("access_token"):
            raise NomaAuthError("NOMA login response carried no access token")
        self._access_token = body["access_token"]
        self._refresh_token = body.get("refresh_token")

    async def _async_get(self, url: str) -> Any:
        """Authenticated GET with one re-login retry on 401."""
        for attempt in (1, 2):
            if self._access_token is None:
                await self.async_login()
            headers = {
                "Authorization": f"Bearer {self._access_token}",
                "Accept": API_ACCEPT_HEADER,
            }
            try:
                async with self._session.get(
                    url, headers=headers, timeout=aiohttp.ClientTimeout(total=30)
                ) as resp:
                    if resp.status == 401:
                        if attempt == 1:
                            # Token expired/revoked: the app simply logs in
                            # again with the stored password. Do the same.
                            self._access_token = None
                            continue
                        raise NomaAuthError("NOMA API kept rejecting the token")
                    if resp.status != 200:
                        raise NomaApiError(f"GET {url} failed (HTTP {resp.status})")
                    return await resp.json(content_type=None)
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                raise NomaApiError(f"GET {url} request failed: {err}") from err
        raise NomaApiError("unreachable")  # pragma: no cover

    async def async_get_searchlist(self) -> list[NomaDevice]:
        """Fetch and parse the account's full device list."""
        data = await self._async_get(API_SEARCHLIST_URL)
        if not isinstance(data, dict):
            raise NomaApiError("Unexpected /device/searchlist response shape")
        return parse_searchlist(data)

    async def async_get_linelist(self) -> list[str]:
        """Fetch the list of currently-online device MACs."""
        data = await self._async_get(API_LINELIST_URL)
        macs: list[str] = []
        if isinstance(data, dict):
            for entry in data.get("devices", []) or []:
                if isinstance(entry, dict) and entry.get("mac"):
                    macs.append(str(entry["mac"]))
                elif isinstance(entry, str):
                    macs.append(entry)
        return macs

    async def async_validate(self) -> list[NomaDevice]:
        """Login + searchlist, used by the config flow to prove the
        credentials work before an entry is created."""
        await self.async_login()
        return await self.async_get_searchlist()


# ---------------------------------------------------------------------------
# Cognito guest credentials + SigV4 presigned IoT websocket URL
# ---------------------------------------------------------------------------


class AwsGuestCredentials:
    """Temporary guest credentials from the app's Cognito Identity pool."""

    def __init__(
        self,
        access_key_id: str,
        secret_access_key: str,
        session_token: str,
        expiration: Optional[float],
    ) -> None:
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.session_token = session_token
        # Unix epoch seconds; AWS guest credentials last about an hour.
        self.expiration = expiration or (time.time() + 3600)

    def expires_within(self, seconds: float) -> bool:
        return time.time() + seconds >= self.expiration


async def async_get_guest_credentials(
    session: aiohttp.ClientSession,
) -> AwsGuestCredentials:
    """GetId -> GetCredentialsForIdentity with no logins, like the app."""

    async def _call(target: str, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Content-Type": "application/x-amz-json-1.1",
            "X-Amz-Target": f"AWSCognitoIdentityService.{target}",
        }
        try:
            async with session.post(
                COGNITO_IDENTITY_URL,
                data=json.dumps(payload),
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                body = await resp.json(content_type=None)
                if resp.status != 200:
                    raise NomaApiError(
                        f"Cognito {target} failed (HTTP {resp.status})"
                    )
                return body
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise NomaApiError(f"Cognito {target} request failed: {err}") from err

    identity = await _call("GetId", {"IdentityPoolId": COGNITO_IDENTITY_POOL_ID})
    identity_id = identity.get("IdentityId")
    if not identity_id:
        raise NomaApiError("Cognito GetId returned no identity id")
    result = await _call(
        "GetCredentialsForIdentity", {"IdentityId": identity_id}
    )
    creds = result.get("Credentials") or {}
    if not creds.get("AccessKeyId") or not creds.get("SecretKey"):
        raise NomaApiError("Cognito returned no guest credentials")
    return AwsGuestCredentials(
        access_key_id=creds["AccessKeyId"],
        secret_access_key=creds["SecretKey"],
        session_token=creds.get("SessionToken", ""),
        expiration=creds.get("Expiration"),
    )


def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def build_iot_websocket_path(creds: AwsGuestCredentials) -> str:
    """SigV4-presigned /mqtt path for AWS IoT MQTT-over-WebSocket.

    Follows the AWS recipe the app's AWSIotMqttManager uses internally:
    the session token is appended *after* the signature is computed.
    """
    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    scope = f"{date_stamp}/{AWS_REGION}/iotdevicegateway/aws4_request"

    query = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{creds.access_key_id}/{scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-SignedHeaders": "host",
    }
    canonical_qs = "&".join(
        f"{urllib.parse.quote(k, safe='-_.~')}="
        f"{urllib.parse.quote(v, safe='-_.~')}"
        for k, v in sorted(query.items())
    )
    canonical_request = "\n".join(
        [
            "GET",
            "/mqtt",
            canonical_qs,
            f"host:{IOT_ENDPOINT}",
            "",
            "host",
            hashlib.sha256(b"").hexdigest(),
        ]
    )
    string_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )
    k_date = _sign(("AWS4" + creds.secret_access_key).encode("utf-8"), date_stamp)
    k_region = _sign(k_date, AWS_REGION)
    k_service = _sign(k_region, "iotdevicegateway")
    k_signing = _sign(k_service, "aws4_request")
    signature = hmac.new(
        k_signing, string_to_sign.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    path = f"/mqtt?{canonical_qs}&X-Amz-Signature={signature}"
    if creds.session_token:
        path += (
            "&X-Amz-Security-Token="
            + urllib.parse.quote(creds.session_token, safe="-_.~")
        )
    return path


# ---------------------------------------------------------------------------
# MQTT client (paho in its own thread)
# ---------------------------------------------------------------------------


class NomaMqttClient:
    """Persistent MQTT-over-WebSocket connection to the app's IoT endpoint."""

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop,
        on_update: Callable[[list[StateUpdate]], None],
        on_connection: Callable[[bool], None],
    ) -> None:
        self._loop = loop
        self._on_update = on_update
        self._on_connection = on_connection
        self._client: Any = None
        self._connected = False
        self._topics: list[str] = []
        self._creds: Optional[AwsGuestCredentials] = None

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def credentials(self) -> Optional[AwsGuestCredentials]:
        return self._creds

    def set_endpoints(self, endpoint_macs: list[str]) -> None:
        """(Re)build the subscription list from the account's endpoints
        (standalone devices + hubs)."""
        self._topics = [
            SUBSCRIBE_TOPIC_TEMPLATE.format(mac=mac) for mac in endpoint_macs
        ]
        if self._client is not None and self._connected:
            for topic in self._topics:
                self._client.subscribe(topic, qos=0)

    async def async_connect(self, creds: AwsGuestCredentials) -> None:
        self._creds = creds
        await self._loop.run_in_executor(None, self._connect_blocking, creds)

    def _connect_blocking(self, creds: AwsGuestCredentials) -> None:
        import paho.mqtt.client as mqtt  # deferred: heavy-ish import

        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:  # noqa: BLE001 - best effort teardown
                pass
            self._client = None

        client_kwargs: dict[str, Any] = {}
        # paho-mqtt 2.x (the version Home Assistant ships and pins in its
        # package constraints) wants an explicit callback API version.
        # VERSION1 keeps the 1.x callback signatures used by the handlers
        # below. The guard keeps paho 1.x working too.
        if hasattr(mqtt, "CallbackAPIVersion"):
            client_kwargs["callback_api_version"] = (
                mqtt.CallbackAPIVersion.VERSION1
            )
        client = mqtt.Client(
            **client_kwargs,
            client_id=str(uuid.uuid4()),
            transport="websockets",
            protocol=mqtt.MQTTv311,
        )
        client.ws_set_options(path=build_iot_websocket_path(creds))
        client.tls_set_context(ssl.create_default_context())
        client.reconnect_delay_set(min_delay=5, max_delay=300)
        client.on_connect = self._handle_connect
        client.on_disconnect = self._handle_disconnect
        client.on_message = self._handle_message
        self._client = client
        client.connect(IOT_ENDPOINT, IOT_PORT, keepalive=60)
        client.loop_start()

    async def async_refresh_credentials(self, creds: AwsGuestCredentials) -> None:
        """Reconnect with fresh credentials before the old ones expire."""
        _LOGGER.debug("Refreshing AWS guest credentials for MQTT reconnect")
        await self.async_connect(creds)

    async def async_disconnect(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            await self._loop.run_in_executor(None, self._stop_blocking, client)
        self._connected = False

    @staticmethod
    def _stop_blocking(client: Any) -> None:
        try:
            client.loop_stop()
            client.disconnect()
        except Exception:  # noqa: BLE001
            pass

    # -- paho callbacks (run on paho's thread) -----------------------------

    def _handle_connect(self, client, userdata, flags, rc):  # noqa: ANN001
        if rc == 0:
            self._connected = True
            for topic in self._topics:
                client.subscribe(topic, qos=0)
            _LOGGER.debug("NOMA MQTT connected; subscribed to %d topics", len(self._topics))
        else:
            self._connected = False
            _LOGGER.warning("NOMA MQTT connect failed, rc=%s", rc)
        self._loop.call_soon_threadsafe(self._on_connection, self._connected)

    def _handle_disconnect(self, client, userdata, rc):  # noqa: ANN001
        self._connected = False
        if rc != 0:
            _LOGGER.debug("NOMA MQTT disconnected unexpectedly, rc=%s", rc)
        self._loop.call_soon_threadsafe(self._on_connection, False)

    def _handle_message(self, client, userdata, msg):  # noqa: ANN001
        try:
            topic = msg.topic or ""
            endpoint_mac = topic.rsplit("/", 1)[-1]
            updates = parse_message(endpoint_mac, bytes(msg.payload))
        except Exception:  # noqa: BLE001 - never crash paho's thread
            _LOGGER.exception("Failed to parse NOMA MQTT message")
            return
        if updates:
            self._loop.call_soon_threadsafe(self._on_update, updates)

    # -- publishing ---------------------------------------------------------

    def publish(self, endpoint_mac: str, payload: bytes) -> None:
        """Publish raw bytes to an endpoint's command topic (QoS 0)."""
        if self._client is None:
            return
        topic = PUBLISH_TOPIC_TEMPLATE.format(mac=endpoint_mac)
        try:
            self._client.publish(topic, payload, qos=0)
        except Exception:  # noqa: BLE001
            _LOGGER.exception("NOMA MQTT publish to %s failed", endpoint_mac)


# ---------------------------------------------------------------------------
# High-level client: REST + MQTT + device registry + commands
# ---------------------------------------------------------------------------


class NomaClient:
    """Owns the account session: device registry, MQTT, commands."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        password: str,
    ) -> None:
        self.rest = NomaRestClient(session, email, password)
        self._session = session
        self.devices: dict[str, NomaDevice] = {}
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._state_callback: Optional[Callable[[], None]] = None
        self._mqtt: Optional[NomaMqttClient] = None
        self._cred_task: Optional[asyncio.Task] = None

    # -- wiring -------------------------------------------------------------

    def set_state_callback(self, callback: Callable[[], None]) -> None:
        """Callback invoked (on the event loop) whenever device state
        changes via MQTT push."""
        self._state_callback = callback

    @property
    def mqtt_connected(self) -> bool:
        return bool(self._mqtt and self._mqtt.connected)

    # -- device list ----------------------------------------------------------

    async def async_refresh_devices(self) -> dict[str, NomaDevice]:
        """Re-fetch searchlist and merge it into the live registry."""
        fresh = await self.rest.async_get_searchlist()
        self.devices = merge_searchlist(self.devices, fresh)
        if self._mqtt is not None:
            self._mqtt.set_endpoints(self._endpoint_macs())
        return self.devices

    def _endpoint_macs(self) -> list[str]:
        """MACs that own an MQTT topic: standalone devices and hubs."""
        return [d.mac for d in self.devices.values() if d.hub_mac is None]

    def get_device(self, mac: str) -> Optional[NomaDevice]:
        return self.devices.get(normalize_mac(mac))

    # -- MQTT lifecycle ----------------------------------------------------

    async def async_start_mqtt(self) -> None:
        """Fetch guest credentials and open the MQTT connection."""
        self._loop = asyncio.get_running_loop()
        self._mqtt = NomaMqttClient(
            self._loop, self._apply_updates, self._connection_changed
        )
        self._mqtt.set_endpoints(self._endpoint_macs())
        creds = await async_get_guest_credentials(self._session)
        await self._mqtt.async_connect(creds)
        self._cred_task = asyncio.ensure_future(self._credential_watchdog())

    async def async_stop(self) -> None:
        if self._cred_task is not None:
            self._cred_task.cancel()
            self._cred_task = None
        if self._mqtt is not None:
            await self._mqtt.async_disconnect()
            self._mqtt = None

    async def _credential_watchdog(self) -> None:
        """Refresh guest credentials before expiry and reconnect MQTT
        with a fresh presigned URL (the old URL cannot be reused)."""
        while True:
            await asyncio.sleep(60)
            if self._mqtt is None or self._mqtt.credentials is None:
                continue
            if self._mqtt.credentials.expires_within(CREDENTIAL_REFRESH_MARGIN):
                try:
                    creds = await async_get_guest_credentials(self._session)
                    await self._mqtt.async_refresh_credentials(creds)
                except NomaError as err:
                    _LOGGER.warning("AWS credential refresh failed: %s", err)

    # -- MQTT callbacks (already on the event loop) -------------------------

    def _apply_updates(self, updates: list[StateUpdate]) -> None:
        changed = False
        for update in updates:
            _LOGGER.debug("NOMA update for %s: %s", update.mac_key, update.updates)
            device = self.devices.get(update.mac_key)
            if device is None:
                continue
            for attr, value in update.updates.items():
                if getattr(device, attr, None) != value:
                    setattr(device, attr, value)
                    changed = True
        if changed and self._state_callback is not None:
            self._state_callback()

    def _connection_changed(self, connected: bool) -> None:
        if connected:
            # Resync after (re)connect: ask every device for its status,
            # because these devices are poll-triggered responders.
            self.request_all_status()
        if self._state_callback is not None:
            self._state_callback()

    # -- commands ------------------------------------------------------------

    def _send(self, device: NomaDevice, frame: bytes) -> None:
        if self._mqtt is None:
            _LOGGER.debug("NOMA send skipped (MQTT not started) for %s", device.key)
            return
        if device.hub_mac:
            hub = self.devices.get(normalize_mac(device.hub_mac))
            endpoint = hub.mac if hub is not None else device.hub_mac
            payload = wrap_sendb(frame, [device.mac])
        else:
            endpoint = device.mac
            payload = frame
        _LOGGER.debug(
            "NOMA send to %s via %s: %s",
            device.key,
            normalize_mac(endpoint),
            payload.hex(),
        )
        self._mqtt.publish(endpoint, payload)

    def request_all_status(self) -> None:
        """Send a read-status frame to every controllable device."""
        for device in self.devices.values():
            if device.is_hub:
                continue
            self._send(device, build_frame(OP_READ_STATUS))

    def set_power(self, device: NomaDevice, on: bool) -> None:
        self._send(device, build_frame(OP_POWER, bytes([1 if on else 0])))
        device.power = on

    def set_brightness(self, device: NomaDevice, percent: int) -> None:
        """percent is the app's 0-100 dimmer scale. 0 means power off,
        exactly like the app (it never sends dimmer 0)."""
        percent = max(0, min(100, percent))
        if percent == 0:
            self.set_power(device, False)
            return
        self._send(device, build_frame(OP_DIMMER, bytes([percent])))
        device.brightness = percent

    def set_theme(self, device: NomaDevice, theme_id: int) -> None:
        """Set the programme, exactly like the app (MyApp.N0, opcode
        0xC4, one programme byte). The app sends only this frame when a
        programme is picked; the device keeps its animation mode and
        speed."""
        self._send(device, build_frame(OP_THEME, bytes([theme_id & 0xFF])))
        device.theme = theme_id

    def set_lightshow(self, device: NomaDevice, value: int) -> None:
        """Send the raw animation-mode byte (MyApp.B0, opcode 0xCD)."""
        self._send(device, build_frame(OP_LIGHTSHOW, bytes([value & 0xFF])))

    def set_effect_mode(self, device: NomaDevice, mode: int) -> None:
        """Set the animation mode (internal numbering: 1 Steady,
        2 Glimmer, 3 Chasing), the way the app does: the B0 lightshow
        frame with the raw mode byte, then the t0 combo frame carrying
        programme + raw mode + speed so the mode applies to the
        programme currently showing."""
        raw = EFFECT_MODE_RAW.get(mode)
        if raw is None:
            return
        self.set_lightshow(device, raw)
        device.effect = mode
        self._send_combo(device)

    def _send_combo(self, device: NomaDevice) -> None:
        """MyApp.t0 combo frame (opcode 0xCF): programme byte, raw
        animation-mode byte, speed byte (0 when Steady, like the app)."""
        programme = device.theme if device.theme is not None else 1
        raw = EFFECT_MODE_RAW.get(device.effect or 1, 2)
        speed = 0 if (device.effect or 1) == 1 else (device.speed or 5)
        self._send(
            device,
            build_frame(
                OP_COMBO,
                bytes([programme & 0xFF, raw & 0xFF, speed & 0xFF]),
            ),
        )

    def set_speed(self, device: NomaDevice, value: int) -> None:
        """Set speed the way the app's product-page speed slider does
        (MyApp.t0 combo frame with the current programme and animation
        mode). For the LightShow programmes (1-5) the app's replay path
        also uses the plain speed frame (MyApp.M0, opcode 0xCE)."""
        value = max(1, min(10, value))
        device.speed = value
        if device.theme is not None and 1 <= device.theme <= 5:
            self._send(device, build_frame(OP_SPEED, bytes([value])))
        self._send_combo(device)

    def set_motion(self, device: NomaDevice, on: bool) -> None:
        self._send(device, build_frame(OP_MOTION, bytes([1 if on else 0])))
        device.motion = on

    def request_type(self, device: NomaDevice) -> None:
        self._send(device, build_frame(OP_READ_TYPE))

    def request_airblown_status(self, device: NomaDevice) -> None:
        self._send(device, build_frame(OP_READ_AIRBLOWN))
