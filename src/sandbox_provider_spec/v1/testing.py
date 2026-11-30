# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""Checks that a provider package runs in its own tests, over its own fake of the platform.

Asking for the facts. A `create` can ask, in its `resources`, for a yes-or-no fact that the class
states `true`, and a package must not attach extra provider work to a fact being asked.
`assert_stated_asks_change_no_call` sends one plain create and one create that asks every such
fact, and requires the same calls to the platform of both.

Asking for the claims. A router sends a `create` to a class whose gate claim meets the request,
and a request may name a value as a list that holds it, or say `any` for a knob that must be named.
`assert_claimed_asks_are_accepted` sends such a create for each value that the class claims, and
requires the package to refuse none of them. It cannot tell whether a package honors a value that
it accepts.
"""

from __future__ import annotations

import asyncio
import difflib
import itertools
import re
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager, nullcontext
from types import MappingProxyType
from typing import Any, TypeVar

from sandbox_provider_spec.matcher import GATES, validate_request
from sandbox_provider_spec.matcher.catalog import PICK
from sandbox_provider_spec.v1 import idempotency
from sandbox_provider_spec.v1.errors import SpsError
from sandbox_provider_spec.v1.provider import Provider
from sandbox_provider_spec.v1.suite_driver_stated_facts import stated_asks
from sandbox_provider_spec.v1.types import CreateRequest, SandboxClass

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


def claimed_asks(gate: str, variant: Mapping[str, object]) -> list[dict[str, object]]:
    """The requirements of `gate` that one claimed `variant` meets, one for each create to send:
    every claimed value of every knob that picks among values, as a list that holds it, and `any`
    for each knob that must be named. A knob that takes exactly one value is sent as that value. A
    gate with no such knob is asked once. Each ask holds the settings its gate requires."""
    picks = {name: knob for name, knob in GATES[gate].knobs.items() if knob.kind == PICK}
    claimed: dict[str, list[object]] = {}
    for name, knob in picks.items():
        stated = variant.get(name)
        values = stated if isinstance(stated, (list, tuple)) else [stated]
        claimed[name] = [value for value in values if value in knob.values]

    def shaped(name: str, value: object) -> object:
        return value if picks[name].one_value else [value]

    base = {
        name: shaped(name, claimed[name][0]) if claimed[name] else "any"
        for name, knob in picks.items()
        if knob.must_be_named
    }

    def naming(name: str, value: object) -> dict[str, object]:
        ask = {**base, name: shaped(name, value)}
        if condition := picks[name].only_when:  # the knob is read only beside this sibling value
            sibling, needed = condition
            ask[sibling] = shaped(sibling, needed)
        return ask

    asks = [naming(name, value) for name in picks for value in claimed[name]]
    asks += [
        {**base, name: "any"}
        for name, knob in picks.items()
        if knob.must_be_named and not knob.one_value
    ]
    unique = {repr(sorted(ask.items())): ask for ask in asks or [base]}
    return [{**ask, **_settings(gate, ask, variant)} for ask in unique.values()]


def _settings(
    gate: str, ask: Mapping[str, object], variant: Mapping[str, object]
) -> dict[str, object]:
    """What the specification requires a request to state beside the knobs of `gate`."""
    if gate in ("previews", "tcp_ports"):
        return {"ports": [3000]}
    if gate != "network_lockdown":
        return {}
    kinds = variant.get("entry_kinds")
    entry = "203.0.113.7" if kinds == ["addresses"] else "example.com"
    policy = ask.get("policy")
    if policy == "allowlist":
        return {"allow": [entry]}
    if policy == "denylist":
        return {"deny": [entry]}
    if policy != "open":
        return {}
    stated = variant.get("policy")
    offered = stated if isinstance(stated, (list, tuple)) else [stated]
    # `open` is asked with a switch: to another policy that the same variant claims.
    target = next((other for other in offered if other != policy), "deny_all")
    return {"switchable": True, "switches_to": [target]}


def _askable(made: SandboxClass) -> list[str]:
    """The gates that a `create` names under `requirements` with no more than their settings:
    `custom_images` is asked with the request's `image`, which only the package can name."""
    return [gate for gate in GATES if gate != "custom_images" and made.claims(gate)]


def claimed_ask_classes(provider: type[Provider]) -> list[str]:
    """The ids of the provider's classes that claim a gate to ask for."""
    return [made.id for made in provider.static_discovery().classes if _askable(made)]


def assert_claimed_asks_are_accepted(
    provider: type[Provider],
    sandbox_class: str,
    over_fake: Callable[[list[str]], Provider | AbstractAsyncContextManager[Provider]],
    exceptions: Mapping[str, str] = MappingProxyType({}),
) -> None:
    """Send one create for each of `claimed_asks` of every gate that `sandbox_class` claims, each
    through a new provider from `over_fake` (as `assert_stated_asks_change_no_call` takes it).
    Raise `AssertionError`, with the asks, if a create is refused as `unsupported` or
    `invalid_request`. `exceptions` names each gate that is refused today, with why; it fails when
    a named gate is refused no longer. `custom_images` is not asked."""
    (made,) = (c for c in provider.static_discovery().classes if c.id == sandbox_class)

    keys = (f"claimed-asks-{number:04d}" for number in itertools.count(1))

    async def refusal(gate: str, ask: dict[str, object]) -> str | None:
        key = next(keys)  # a new create each time, also for a fake that outlives its provider
        requirements = {gate: ask}
        validate_request({"requirements": requirements})  # the ask is one a router can send
        built = over_fake([])
        async with nullcontext(built) if isinstance(built, Provider) else built as connected:
            try:
                request = CreateRequest(sandbox_class=sandbox_class, requirements=requirements)
                with idempotency.fresh_key(key), idempotency.attempt(key, 1):
                    await connected.create(request, idempotency_key=key)
            except SpsError as error:
                if error.code not in ("unsupported", "invalid_request"):
                    raise
                return f"{gate} {ask}: {error.code}: {error.message}"
            finally:
                await connected.aclose()
        return None

    refused: dict[str, list[str]] = {}
    for gate in _askable(made):
        for variant in made.claims(gate):
            for ask in claimed_asks(gate, variant):
                if why := asyncio.run(refusal(gate, ask)):
                    refused.setdefault(gate, []).append(why)
    unexpected = [
        why for gate, all_why in refused.items() if gate not in exceptions for why in all_why
    ]
    assert not unexpected, "claimed asks were refused:\n" + "\n".join(unexpected)
    stale = sorted(set(exceptions) - set(refused))
    assert not stale, f"no ask of {stale} is refused any longer: remove the exception"
