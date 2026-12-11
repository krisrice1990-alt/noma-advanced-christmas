"""Resolve the callback address through Home Assistant's network settings."""

import ipaddress
from homeassistant.components.network import async_get_source_ip


async def async_callback_host(hass, options):
    host = options.get("local_host") or await async_get_source_ip(hass)
    address = ipaddress.IPv4Address(host)
    if not address.is_private or address.is_loopback or address.is_unspecified:
        raise ValueError("A private LAN IPv4 callback address is required")
    return str(address)
