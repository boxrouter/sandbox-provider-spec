# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""Checks that a provider package runs in its own tests, over its own fake of the platform.

Asking for the facts. A `create` can ask, in its `resources`, for a yes-or-no fact that the class
states `true`, and a package must not attach extra provider work to a fact being asked.
`assert_stated_asks_change_no_call` sends one plain create and one create that asks every such
fact, and requires the same calls to the platform of both.
"""

from __future__ import annotations

import asyncio
import difflib
import re
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, nullcontext
from typing import Any, TypeVar

from sandbox_provider_spec.v1 import idempotency
from sandbox_provider_spec.v1.provider import Provider
from sandbox_provider_spec.v1.suite_driver_stated_facts import stated_asks
from sandbox_provider_spec.v1.types import CreateRequest

_Transport = TypeVar("_Transport")
_KEY = "stated-asks-0001"
#: A run of hex digits this long is a digest or a random id: a package's digest of the request
#: body differs between the two creates by design.
_DIGEST = re.compile(r"[0-9a-f]{16,}")


def stated_fact_classes(provider: type[Provider]) -> list[str]:
    """The ids of the provider's classes that state a yes-or-no resource fact `true`."""
    return [made.id for made in provider.static_discovery().classes if stated_asks(made.resources)]


def record_http(transport: _Transport, calls: list[str]) -> _Transport:
    """The `httpx.MockTransport` given, changed to append the method, URL and body of each request
    to `calls` before its handler answers it."""
    mock: Any = transport
    handler = mock.handler

    def record(request: Any) -> Any:
        body = request.content.decode("utf-8", "replace")
        calls.append(f"{request.method} {request.url} {body}".rstrip())
        return handler(request)

    mock.handler = record
    return transport


def assert_stated_asks_change_no_call(
    provider: type[Provider],
    sandbox_class: str,
    over_fake: Callable[[list[str]], Provider | AbstractAsyncContextManager[Provider]],
) -> None:
    """`over_fake` returns a new provider over a new fake of the platform, which appends to the
    list it is given every call it receives, with what the call sent. A fake that must be started
    in the event loop returns an async context manager that yields the provider; what it does
    before it yields is not counted. Each create is sent as the first send of a new
    `Idempotency-Key`. Raise `AssertionError`, with
    the calls that differ, unless a create of `sandbox_class` that asks every yes-or-no resource
    fact the class states `true` makes the calls of a plain create, in the same order."""
    (made,) = (c for c in provider.static_discovery().classes if c.id == sandbox_class)
    asks = stated_asks(made.resources)
    assert asks, f"class {sandbox_class} states no yes-or-no resource fact"

    async def sent(request: CreateRequest) -> list[str]:
        calls: list[str] = []
        made = over_fake(calls)
        async with nullcontext(made) if isinstance(made, Provider) else made as connected:
            try:
                calls.clear()  # only the create's own calls
                with idempotency.fresh_key(_KEY), idempotency.attempt(_KEY, 1):
                    await connected.create(request, idempotency_key=_KEY)
                create_calls = [_DIGEST.sub("<digest>", call) for call in calls]
            finally:
                await connected.aclose()
        assert create_calls, "the create made no call: the fake records nothing"
        return create_calls

    plain = asyncio.run(sent(CreateRequest(sandbox_class=sandbox_class)))
    asked = asyncio.run(sent(CreateRequest(sandbox_class=sandbox_class, resources=asks)))
    if asked != plain:
        difference = "\n".join(
            difflib.unified_diff(plain, asked, "plain create", f"asking {asks}", lineterm="")
        )
        raise AssertionError(
            f"asking the stated facts changed the calls of a create:\n{difference}"
        )
