# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The public-only address check, and the connections that apply it."""

from __future__ import annotations

import asyncio
import socket
from typing import Any

import httpcore
import pytest
import websockets.asyncio.server

from sandbox_provider_spec.v1 import public_transport
from sandbox_provider_spec.v1.public_network import AddressRefused, public_addresses
from sandbox_provider_spec.v1.public_transport import (
    PublicNetworkBackend,
    RefusedConnection,
    connect_websocket,
)

PUBLIC = "93.184.216.34"


def answers(monkeypatch: pytest.MonkeyPatch, *addresses: str) -> None:
    """Every name resolves to `addresses`."""
    found = [
        (
            socket.AF_INET6 if ":" in address else socket.AF_INET,
            socket.SOCK_STREAM,
            socket.IPPROTO_TCP,
            "",
            (address, 443),
        )
        for address in addresses
    ]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_args: found)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "100.64.0.1",
        "169.254.169.254",
        "168.63.129.16",
        "::1",
        "fe80::1",
        "fc00::1",
        "fd00:ec2::254",
        "::ffff:127.0.0.1",
        "::ffff:10.0.0.1",
        "2002:7f00:1::",
    ],
)
def test_an_address_that_is_not_public_is_refused(
    address: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers(monkeypatch, address)
    with pytest.raises(AddressRefused):
        asyncio.run(public_addresses("provider.example", 443))


def test_one_answer_that_is_not_public_refuses_them_all(monkeypatch: pytest.MonkeyPatch) -> None:
    answers(monkeypatch, PUBLIC, "::ffff:10.0.0.1")
    with pytest.raises(AddressRefused):
        asyncio.run(public_addresses("provider.example", 443))


def test_public_answers_come_back_in_the_resolvers_order(monkeypatch: pytest.MonkeyPatch) -> None:
    answers(monkeypatch, "2606:2800:220:1::1", PUBLIC, PUBLIC)
    assert asyncio.run(public_addresses("provider.example", 443)) == ("2606:2800:220:1::1", PUBLIC)


def _dials(monkeypatch: pytest.MonkeyPatch, *refused: str) -> list[str]:
    """The addresses that the backend dials, where one in `refused` does not connect."""
    dialed: list[str] = []

    async def connect(_self: httpcore.AnyIOBackend, host: str, *_args: Any, **_kwargs: Any) -> str:
        dialed.append(host)
        if host in refused:
            raise httpcore.ConnectError("refused")
        return host

    monkeypatch.setattr(httpcore.AnyIOBackend, "connect_tcp", connect)
    return dialed


def test_the_next_address_is_dialed_when_the_first_does_not_connect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers(monkeypatch, "93.184.216.35", PUBLIC)
    dialed = _dials(monkeypatch, "93.184.216.35")
    asyncio.run(PublicNetworkBackend().connect_tcp("provider.example", 443, timeout=5))
    assert dialed == ["93.184.216.35", PUBLIC]


def test_an_address_that_never_answers_holds_up_no_other(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers(monkeypatch, "93.184.216.35", PUBLIC)

    async def connect(_self: httpcore.AnyIOBackend, host: str, *_args: Any, **_kwargs: Any) -> str:
        if host != PUBLIC:
            await asyncio.sleep(60)
        return host

    monkeypatch.setattr(httpcore.AnyIOBackend, "connect_tcp", connect)

    async def main() -> object:
        dial = PublicNetworkBackend().connect_tcp("provider.example", 443, timeout=30)
        return await asyncio.wait_for(dial, 5)  # far under the half of the connect timeout

    assert asyncio.run(main()) == PUBLIC


def test_a_refused_host_is_not_dialed(monkeypatch: pytest.MonkeyPatch) -> None:
    answers(monkeypatch, "127.0.0.1")
    dialed = _dials(monkeypatch)
    with pytest.raises(RefusedConnection):
        asyncio.run(PublicNetworkBackend().connect_tcp("provider.example", 443, timeout=5))
    assert not dialed


def test_a_websocket_tries_the_next_address_and_keeps_the_urls_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hosts: list[str] = []
    for name in ("http_proxy", "https_proxy"):  # the connection is direct all the same
        monkeypatch.setenv(name, "http://127.0.0.1:9")

    async def addresses(_host: str, _port: int) -> tuple[str, ...]:
        return ("127.0.0.2", "127.0.0.1")  # nothing listens at the first one

    async def serve(connection: websockets.asyncio.server.ServerConnection) -> None:
        assert connection.request is not None
        hosts.append(connection.request.headers["Host"])

    async def main() -> None:
        async with websockets.asyncio.server.serve(serve, "127.0.0.1", 0) as server:
            port = next(iter(server.sockets)).getsockname()[1]
            socket_ = await connect_websocket(
                f"ws://provider.example:{port}/t", timeout=5, addresses=addresses
            )
            await socket_.close()
            assert hosts == [f"provider.example:{port}"]

    asyncio.run(main())


def test_a_websocket_to_a_refused_host_opens_no_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers(monkeypatch, "127.0.0.1")
    opened: list[str] = []
    monkeypatch.setattr(
        public_transport, "_link_class", lambda: lambda url, **_options: opened.append(url)
    )
    with pytest.raises(AddressRefused):
        asyncio.run(connect_websocket("wss://provider.example/t", timeout=5))
    assert not opened
