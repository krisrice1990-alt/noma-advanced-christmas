import asyncio
from copy import deepcopy
from unittest.mock import AsyncMock
import pytest
from custom_components.noma_advanced_christmas.iq.api import (
    AylaTransport,
    NomaError,
    NomaAuthError,
)
from custom_components.noma_advanced_christmas.iq.model import DeviceState


class Response:
    def __init__(self, status, payload):
        self.status, self.payload = status, payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class Api:
    europe = False
    ads_url = "https://example.invalid"

    def __init__(self, responses):
        self.responses = iter(responses)
        self.async_refresh_auth = AsyncMock()
        self.calls = []

    def check_auth(self):
        pass

    async def async_request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return next(self.responses)


@pytest.mark.asyncio
async def test_401_renews_once_and_retries():
    api = Api([Response(401, None), Response(200, {"ok": True})])
    assert await AylaTransport(api).request("GET", "devices.json") == {"ok": True}
    api.async_refresh_auth.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,error", [(403, NomaAuthError), (500, NomaError), (401, NomaAuthError)]
)
async def test_http_failure_before_json(status, error):
    responses = [Response(status, ValueError("secret response"))] * 2
    with pytest.raises(error) as exc:
        await AylaTransport(Api(responses)).request("GET", "devices.json")
    assert "secret" not in str(exc.value)


@pytest.mark.asyncio
async def test_write_validates_all_before_any_network_call():
    api = Api([])
    device = DeviceState(
        "a",
        "plug-1",
        "Plug",
        {"outlet1": {"value": 0, "base_type": "boolean", "read_only": False}},
    )
    with pytest.raises(ValueError):
        await AylaTransport(api).write(device, [("outlet1", 1), ("missing", 1)])
    assert api.calls == []


@pytest.mark.asyncio
async def test_ack_does_not_mutate_reported_state():
    device = DeviceState(
        "a",
        "plug-1",
        "Plug",
        {"outlet1": {"value": 0, "base_type": "boolean", "read_only": False}},
    )
    before = deepcopy(device.properties)
    await AylaTransport(Api([Response(200, {"datapoint": {"value": 1}})])).write(
        device, [("outlet1", 1)]
    )
    assert device.properties == before


@pytest.mark.asyncio
async def test_bad_ack_rejected():
    device = DeviceState(
        "a",
        "plug-1",
        "Plug",
        {"outlet1": {"value": 0, "base_type": "boolean", "read_only": False}},
    )
    with pytest.raises(NomaError):
        await AylaTransport(Api([Response(200, {})])).write(device, [("outlet1", 1)])


@pytest.mark.asyncio
async def test_concurrent_401s_share_one_refresh():
    api = Api([])
    both = asyncio.Event()
    arrived = 0

    async def request(method, url, **kwargs):
        nonlocal arrived
        arrived += 1
        if arrived <= 2:
            if arrived == 2:
                both.set()
            await both.wait()
            return Response(401, None)
        return Response(200, [])

    api.async_request = request
    transport = AylaTransport(api)
    assert await asyncio.gather(
        transport.request("GET", "devices.json"),
        transport.request("GET", "devices.json"),
    ) == [[], []]
    api.async_refresh_auth.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload", [[None], [{"device": None}], [{"device": {"dsn": "a"}}]]
)
async def test_malformed_discovery_is_sanitized(payload):
    with pytest.raises(NomaError):
        await AylaTransport(
            Api([Response(200, payload), Response(200, [None])])
        ).devices()


@pytest.mark.asyncio
async def test_fully_expired_token_is_refreshed_not_stuck():
    import ayla_iot_unofficial as ayla

    api = Api([Response(200, [])])
    expired = True

    def check():
        if expired:
            raise ayla.AylaNotAuthedError()

    async def refresh():
        nonlocal expired
        expired = False

    api.check_auth = check
    api.async_refresh_auth = AsyncMock(side_effect=refresh)
    assert await AylaTransport(api).request("GET", "devices.json") == []
    api.async_refresh_auth.assert_awaited_once()


@pytest.mark.asyncio
async def test_failed_renewal_can_recover_on_next_poll():
    api = Api([Response(401, None), Response(200, [])])
    api.async_refresh_auth.side_effect = [TimeoutError(), None]
    transport = AylaTransport(api)
    with pytest.raises(NomaError):
        await transport.request("GET", "devices.json")
    assert await transport.request("GET", "devices.json") == []


@pytest.mark.asyncio
async def test_property_poll_concurrency_is_bounded():
    api = Api([])
    transport = AylaTransport(api)
    active = 0
    peak = 0

    async def request(method, path, body=None):
        nonlocal active, peak
        if path == "devices.json":
            return [
                {"device": {"dsn": str(n), "oem_model": "plug-1"}} for n in range(12)
            ]
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0)
        active -= 1
        return [
            {
                "property": {
                    "name": "outlet1",
                    "value": 0,
                    "read_only": False,
                    "base_type": "boolean",
                }
            }
        ]

    transport.request = request
    result = await transport.devices()
    assert len(result) == 12
    assert peak == 4
    assert active == 0
