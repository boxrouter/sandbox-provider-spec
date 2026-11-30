# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""Connections that dial only what `public_network.public_addresses` answers.

`PublicNetworkBackend` is that check for an `httpcore` connection pool, and `connect_websocket`
for a WebSocket. Each checks once, when it opens a connection, so a request on a pooled
connection pays nothing. The addresses are tried in the resolver's order within the one connect
timeout, and TLS still verifies the host name. This module needs the `http` extra.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable, Iterator, Sequence
from typing import Any, cast
from urllib.parse import urlsplit

import httpcore
import websockets.asyncio.client

from sandbox_provider_spec.v1.public_network import AddressRefused, public_addresses

__all__ = ["PublicNetworkBackend", "RefusedConnection", "connect_websocket"]

#: Answers the addresses to dial for a host and port, or raises `OSError` to refuse.
Addresses = Callable[[str, int], Awaitable[Sequence[str]]]


class RefusedConnection(httpcore.ConnectError):
    """A connection the address check refused: nothing was sent, and a retry would be refused."""


def _attempts(
    addresses: Sequence[str], seconds: float | None
) -> Iterator[tuple[str, float | None]]:
    """Each address in turn with the seconds it may take of `seconds`: half of what is left while
    another address follows, so that one that never answers leaves time for the next, and all of
    it for the last."""
    loop = asyncio.get_running_loop()
    deadline = None if seconds is None else loop.time() + seconds
    for index, address in enumerate(addresses):
        if deadline is None:
            yield address, None
            continue
        left = deadline - loop.time()
        if left <= 0:
            return
        yield address, left if index == len(addresses) - 1 else left / 2


class PublicNetworkBackend(httpcore.AsyncNetworkBackend):
    """Resolve and check once, then give `httpcore` a checked IP literal to dial."""

    def __init__(self) -> None:
        # `cast`: a type checker that cannot see the class's optional imports misses its methods.
        self._backend = cast(httpcore.AsyncNetworkBackend, httpcore.AnyIOBackend())

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        loop = asyncio.get_running_loop()
        started = loop.time()
        try:
            addresses = await public_addresses(host, port, timeout)
        except AddressRefused as error:
            raise RefusedConnection(str(error)) from error
        except TimeoutError as error:
            raise httpcore.ConnectTimeout("The name lookup timed out.") from error
        except OSError as error:
            raise httpcore.ConnectError(str(error)) from error
        left = None if timeout is None else timeout - (loop.time() - started)
        failure: Exception = httpcore.ConnectTimeout("The connection timed out.")
        for address, seconds in _attempts(addresses, left):
            try:
                return await self._backend.connect_tcp(
                    address,
                    port,
                    timeout=seconds,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as error:
                failure = error
        raise failure

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        return await self._backend.connect_unix_socket(
            path, timeout=timeout, socket_options=socket_options
        )

    async def sleep(self, seconds: float) -> None:
        await self._backend.sleep(seconds)


class _LinkConnect(websockets.asyncio.client.connect):
    """A WebSocket connection that follows no redirect, as a provider's HTTP clients follow
    none."""

    def process_redirect(self, exc: Exception) -> Exception | str:
        return exc


async def connect_websocket(
    url: str,
    *,
    timeout: float,
    addresses: Addresses | None = public_addresses,
    **options: Any,
) -> websockets.asyncio.client.ClientConnection:
    """Open the WebSocket at `url` within `timeout` seconds, following no redirect.

    `addresses` answers what to dial for the URL's host and port, by default the public-only
    check, and TLS still verifies the host name. None dials the host as the system resolves it,
    for a URL on a host that the caller was configured with. The connection is direct, never
    through an environment proxy: the address that is checked is the one that is dialed.
    `options` are `websockets`' own. A failure is `websockets`' or an `OSError`, a refused
    address included.
    """
    options["proxy"] = None
    if addresses is None:
        return await _LinkConnect(url, open_timeout=timeout, **options)
    parts = urlsplit(url)
    port = parts.port or (443 if parts.scheme == "wss" else 80)
    loop = asyncio.get_running_loop()
    started = loop.time()
    async with asyncio.timeout(timeout):
        found = await addresses(parts.hostname or "", port)
    failure: OSError = TimeoutError("The connection timed out.")
    for address, seconds in _attempts(found, timeout - (loop.time() - started)):
        try:
            return await _LinkConnect(url, host=address, port=port, open_timeout=seconds, **options)
        except OSError as error:  # a refused or silent address, or a failed TLS handshake
            failure = error
    raise failure
