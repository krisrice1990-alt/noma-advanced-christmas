"""Private, account-bound discovery metadata for local startup."""

import hashlib
import time
from homeassistant.helpers.storage import Store
from .providers import credentials

DISCOVERY_INTERVAL = 6 * 60 * 60


class LocalDeviceCache:
    def __init__(self, hass, entry, provider):
        email, _ = credentials(entry.data, provider)
        self.account = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        self.store = Store(hass, 1, f"noma_local_devices.{entry.entry_id}.{provider}")
        self.updated_at = 0

    async def load(self):
        payload = await self.store.async_load()
        if not isinstance(payload, dict) or payload.get("account") != self.account:
            return None
        if not isinstance(payload.get("devices"), list):
            return None
        self.updated_at = payload.get("updated_at", 0)
        if not isinstance(self.updated_at, (int, float)):
            self.updated_at = 0
        return payload

    async def save(self, devices, metadata=None):
        self.updated_at = time.time()
        await self.store.async_save(
            {
                "account": self.account,
                "updated_at": self.updated_at,
                "devices": devices,
                "metadata": metadata or {},
            }
        )

    def fresh(self):
        return 0 <= time.time() - self.updated_at < DISCOVERY_INTERVAL
