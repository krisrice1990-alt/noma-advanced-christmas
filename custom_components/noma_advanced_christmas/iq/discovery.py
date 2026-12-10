"""Discover reported capabilities at setup and when later polls add devices."""

from homeassistant.core import callback


def setup_entities(hass, entry, add_entities, factory):
    coordinator = entry.runtime_data
    seen = set()

    @callback
    def discover():
        new = []
        for device in (coordinator.data or {}).values():
            for entity in factory(coordinator, device):
                if entity.unique_id in seen:
                    continue
                seen.add(entity.unique_id)
                new.append(entity)
        if new:
            add_entities(new)

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))
