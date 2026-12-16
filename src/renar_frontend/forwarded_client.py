#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/14 02:53:14.249638
Revised: 2026/12/14 02:56:51.478021

The visitor's address behind a trusted proxy: the address the abuse guard counts each visitor under.

The visitor's address is the connection's peer, unless that peer is a trusted proxy (RENAR_TRUSTED_PROXIES,
default loopback): then CF-Connecting-IP, else the right-most X-Forwarded-For entry that is not a trusted proxy,
names the visitor. Only a trusted peer's headers are believed, so a client that reaches this server directly
cannot claim an exempt address.

`anti_abuse` keys every request by `client_ip` and asks `bannable` whether that key may be banned. The shared keys
(`UNUSABLE_FORWARDED`, `NO_CLIENT`) are counted and throttled, never banned, since one ban would hit every visitor
that shares the key.
"""

import ipaddress
import logging
import os
import threading

from starlette.types import Scope

# The records keep the logger name they had before this module was split out of anti_abuse; the tests capture on it.
_log = logging.getLogger("anti_abuse")


def parse_trusted_proxies(text: str) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """The networks named by RENAR_TRUSTED_PROXIES: IP addresses or CIDR ranges. A bad entry is logged at ERROR
    and skipped; a blank value trusts no proxy."""
    networks = []
    for entry in text.split(","):
        if not entry.strip():
            continue
        try:
            networks.append(ipaddress.ip_network(entry.strip(), strict=False))
        except ValueError:
            _log.error("RENAR_TRUSTED_PROXIES entry %r is not an IP address or CIDR range; it is skipped", entry)
    return tuple(networks)


# Connections from these proxies are believed about the visitor's address (see client_ip). Loopback is where a
# reverse proxy or a Cloudflare Tunnel on this machine connects from.
TRUSTED_PROXIES = parse_trusted_proxies(os.environ.get("RENAR_TRUSTED_PROXIES", "127.0.0.1,::1"))


def _is_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def _is_trusted_proxy(peer: str) -> bool:
    """Whether the connection's peer is one of TRUSTED_PROXIES; "unknown" (no client) and names are not."""
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return False
    if address.version == 6 and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return any(address in network for network in TRUSTED_PROXIES)


def _header_values(scope: Scope, name: bytes) -> list[str]:
    return [value.decode("latin1") for key, value in scope.get("headers", []) if key == name]


UNUSABLE_FORWARDED = (
    "unknown-forwarded"  # the counting key of every visitor a trusted proxy sent with no usable address
)
NO_CLIENT = "unknown"  # the counting key of a request the server gave no client address
unusable_logged = threading.Event()
_SHARED_KEYS = frozenset({UNUSABLE_FORWARDED, NO_CLIENT})


def bannable(ip: str) -> bool:
    """Whether `ip` can be banned: the visitors with no usable address (a forwarded one not an IP, or no client at all)
    share one key, so a ban on it would hit all of them."""
    return ip not in _SHARED_KEYS


def _forwarded_ip(scope: Scope) -> str | None:
    """The visitor's address as a trusted proxy reported it: CF-Connecting-IP, else the right-most X-Forwarded-For
    entry that is not a trusted proxy itself (the left-most when every entry is one). None when no address is forwarded.
    A right-most entry that is not an IP, such as "ip:port", is UNUSABLE_FORWARDED: never the peer's own address, which
    would exempt the visitor as loopback."""
    for value in _header_values(scope, b"cf-connecting-ip"):
        if _is_ip(value.strip()):
            return value.strip()
    hops = [hop.strip() for value in _header_values(scope, b"x-forwarded-for") for hop in value.split(",")]
    for hop in reversed(hops):
        if not _is_ip(hop):
            return UNUSABLE_FORWARDED
        if not _is_trusted_proxy(hop):
            return hop
    return hops[0] if hops else None


def client_ip(scope: Scope) -> str:
    """The visitor's address: the connection's peer, unless that peer is a trusted proxy and names the visitor."""
    client = scope.get("client")
    peer = client[0] if client else NO_CLIENT
    if not _is_trusted_proxy(peer):
        return peer
    forwarded = _forwarded_ip(scope)
    if forwarded == UNUSABLE_FORWARDED and not unusable_logged.is_set():
        unusable_logged.set()
        _log.warning(
            "a trusted proxy forwarded an address that is not an IP; such visitors share the key %r", UNUSABLE_FORWARDED
        )
    return forwarded or peer
