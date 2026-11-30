# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""Which addresses a connection to a provider may dial: public ones only.

A caller that connects to a URL that a provider answered (an endpoint's terminal link, a
sandbox's data plane, an upload link) dials public addresses only. `public_addresses` is the one
check: it resolves a host and refuses it unless every answer is a public address. The connections
that apply it are in `sandbox_provider_spec.v1.public_transport`, which needs the
`http` extra; this module needs only the standard library.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Sequence
from typing import Any

__all__ = [
    "AddressRefused",
    "is_public",
    "public_addresses",
    "public_addresses_sync",
    "reachable_address",
]

# Some cloud-local services use otherwise globally routable or ULA addresses.
# AWS reserves fd00:ec2::/32 for host services; Azure's platform VIP is fixed.
_HOST_SERVICES = tuple(
    ipaddress.ip_network(value) for value in ("fd00:ec2::/32", "168.63.129.16/32")
)
#: A name with more answers than this is refused.
_MAX_ANSWERS = 64


class AddressRefused(OSError):
    """A destination that is not at public addresses only: nothing was dialed."""


def reachable_address(address: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    """`address` with an IPv4-mapped IPv6 address read as its IPv4 one, or None for an address
    that no destination may have, whatever exceptions a caller makes for private networks:
    loopback, link-local, unspecified, multicast, reserved, site-local, scoped, a transition
    address (6to4, Teredo) or a cloud host service."""
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address):
        if (
            ip.is_site_local
            or ip.scope_id is not None
            or ip.sixtofour is not None
            or ip.teredo is not None
        ):
            return None
        ip = ip.ipv4_mapped or ip
    if any(
        (ip.is_loopback, ip.is_link_local, ip.is_unspecified, ip.is_multicast, ip.is_reserved)
    ) or any(ip in net for net in _HOST_SERVICES):
        return None
    return ip


def is_public(address: str) -> bool:
    """Whether `address` is a public address."""
    ip = reachable_address(address)
    return ip is not None and ip.is_global


async def public_addresses(host: str, port: int, timeout: float | None = None) -> tuple[str, ...]:
    """The addresses a connection to `host` may dial, in the resolver's order.

    Every answer is checked before any is returned, and one that is not public refuses them all
    (`AddressRefused`). A caller dials these literals and keeps `host` for TLS, so that the name
    is not resolved a second time. A lookup that fails is the resolver's `OSError`, and one past
    `timeout` seconds a `TimeoutError`.
    """
    async with asyncio.timeout(timeout):
        answers = await asyncio.get_running_loop().getaddrinfo(
            host, port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
        )
    return _all_public(answers)


def public_addresses_sync(host: str, port: int, timeout: float | None = None) -> tuple[str, ...]:
    """`public_addresses` for a caller with no event loop. The system resolver alone bounds the
    lookup: `timeout` is not applied to it."""
    del timeout
    return _all_public(
        socket.getaddrinfo(host, port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    )


def _all_public(answers: Sequence[tuple[Any, ...]]) -> tuple[str, ...]:
    """The addresses of a name's `getaddrinfo` answers, refused together unless all are public."""
    addresses = [str(answer[4][0]) for answer in answers]
    if not 0 < len(addresses) <= _MAX_ANSWERS or not all(map(is_public, addresses)):
        raise AddressRefused("The destination is not at public addresses only.")
    return tuple(dict.fromkeys(addresses))
