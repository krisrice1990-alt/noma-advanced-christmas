"""Ayla LAN sessions and an isolated callback listener.

The cloud still supplies device capability metadata during setup. LAN keys are
kept in HA private storage and never included in diagnostics.
"""

from __future__ import annotations

import asyncio
from copy import deepcopy
import ipaddress
import logging
import json
from urllib.parse import quote
from pathlib import Path

from aiohttp import web
from aioayla_lan import (
    AylaLanDevice,
    AylaLanServer,
    LanKey,
    AylaLanError,
    InvalidKeyError,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .api import NomaError

_LOGGER = logging.getLogger(__name__)


class IQLocal:
    """One callback server per account, with authenticated device sessions."""

    def __init__(self, hass, entry, transport, changed):
        self.hass = hass
        self.entry = entry
        self.transport = transport
        self.changed = changed
        self.server = AylaLanServer()
        self.runner = None
        self.devices = {}
        self.tasks = {}
        self.snapshots = {}
        self.keys = {}
        self.cloud_properties = {}
        self.store = Store(hass, 1, f"noma_iq_lan.{entry.entry_id}")

    async def start(self):
        self.keys = await self.store.async_load() or {}
        self.cloud_properties = await self.hass.async_add_executor_job(
            lambda: json.loads(
                Path(__file__).with_name("lan_cloud_properties.json").read_text()
            )
        )
        app = web.Application(client_max_size=65536)
        app.router.add_route("*", "/local_lan/{path:.*}", self.handle)
        self.runner = web.AppRunner(app, access_log=None)
        try:
            await self.runner.setup()
            site = web.TCPSite(
                self.runner,
                self.entry.options["local_host"],
                self.entry.options.get("iq_local_port", 8081),
            )
            await site.start()
        except BaseException:
            await self.stop()
            raise

    async def handle(self, request):
        # Use the actual TCP peer. Forwarded HTTP headers cannot select a device.
        peer = request.transport.get_extra_info("peername")
        remote = peer[0] if peer else None
        status, body = self.server.handle(
            remote,
            request.method,
            request.match_info["path"],
            await request.read(),
            request.query_string,
        )
        return web.json_response(body, status=status)

    async def sync(self, snapshots, metadata):
        self.snapshots = snapshots
        for serial in set(self.devices) - set(snapshots):
            await self.remove(serial)
        dirty = bool(set(self.keys) - set(snapshots))
        self.keys = {
            serial: key for serial, key in self.keys.items() if serial in snapshots
        }
        for serial, raw in metadata.items():
            if serial not in snapshots:
                continue
            host = raw.get("lan_ip")
            try:
                address = ipaddress.ip_address(host)
            except ValueError, TypeError:
                if serial in self.devices:
                    await self.remove(serial)
                continue
            if not address.is_private or address.is_loopback or address.version != 4:
                continue
            if raw.get("lan_enabled") is not True:
                if serial in self.devices:
                    await self.remove(serial)
                continue
            existing = self.devices.get(serial)
            if existing and existing.host == host and not self.tasks[serial].done():
                existing.request_properties(
                    name
                    for name in snapshots[serial].properties
                    if self.supports(snapshots[serial], name)
                )
                continue
            if existing:
                await self.remove(serial)
            if serial not in self.keys:
                try:
                    result = await self.transport.request(
                        "GET", f"dsns/{quote(serial, safe='')}/lan.json"
                    )
                    key = result["lanip"]
                    if (
                        not isinstance(key["lanip_key"], str)
                        or not key["lanip_key"]
                        or type(key["lanip_key_id"]) is not int
                    ):
                        continue
                    self.keys[serial] = {
                        "key": key["lanip_key"],
                        "key_id": key["lanip_key_id"],
                    }
                    dirty = True
                except NomaError, KeyError, TypeError:
                    continue
            key = self.keys[serial]
            device = AylaLanDevice(
                async_get_clientsession(self.hass),
                host,
                serial,
                LanKey(key["key"], key["key_id"]),
                self.entry.options["local_host"],
                self.entry.options.get("iq_local_port", 8081),
                lambda point, serial=serial: self.datapoint(serial, point),
                lambda connected: self.changed(),
                prime_properties=[
                    name
                    for name in snapshots[serial].properties
                    if self.supports(snapshots[serial], name)
                ],
            )
            self.server.add_device(device)
            self.devices[serial] = device
            self.tasks[serial] = asyncio.create_task(self.run(device))
        if dirty:
            await self.store.async_save(self.keys)

    async def run(self, device):
        try:
            await device.run()
        except InvalidKeyError:
            self.keys.pop(device.dsn, None)
            await self.store.async_save(self.keys)
            _LOGGER.warning("NOMA iQ LAN key requires renewal")
        except AylaLanError, OSError, TimeoutError:
            _LOGGER.warning("NOMA iQ LAN session stopped")
        finally:
            self.server.remove_device(device)
            if self.devices.get(device.dsn) is device:
                self.devices.pop(device.dsn, None)
            self.changed()

    def connected(self, serial):
        device = self.devices.get(serial)
        task = self.tasks.get(serial)
        return bool(device and task and not task.done() and device.connected)

    def datapoint(self, serial, point):
        snapshot = self.snapshots.get(serial)
        if snapshot is None or point.name not in snapshot.properties:
            return
        # Preserve cloud-supplied writability and capability metadata.
        snapshot.properties[point.name]["value"] = point.value
        self.changed()

    def fallback(self):
        result = {
            serial: deepcopy(snapshot)
            for serial, snapshot in self.snapshots.items()
            if self.connected(serial)
        }
        for snapshot in result.values():
            snapshot.online = True
            snapshot.source = "ayla_lan"
        return result

    def supports(self, snapshot, name):
        return name not in self.cloud_properties.get(snapshot.model, ())

    async def write(self, snapshot, values):
        device = self.devices[snapshot.serial]
        for name, value in values:
            try:
                await device.async_set_property(
                    name, value, snapshot.properties[name]["base_type"]
                )
            except AylaLanError as err:
                # A missing acknowledgement may follow an applied command.
                # Never repeat it through the cloud.
                device.request_properties([name])
                raise NomaError(
                    "NOMA iQ local write could not be confirmed; refresh state"
                ) from err
        device.request_properties([name for name, _ in values])

    async def remove(self, serial):
        task = self.tasks.pop(serial, None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        device = self.devices.pop(serial, None)
        if device:
            self.server.remove_device(device)

    async def stop(self):
        for serial in set(self.devices) | set(self.tasks):
            await self.remove(serial)
        if self.runner:
            await self.runner.cleanup()
            self.runner = None
