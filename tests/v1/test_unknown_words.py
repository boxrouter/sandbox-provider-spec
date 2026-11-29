# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""A word that a later 1.x minor adds never breaks a reader of this version (Provider API
section 2, rule `provider-api/unknown-words-left-out`): each reader leaves out the narrowest unit
that holds the word, a request that names it is refused, and the tester and the checker still
fail a provider that misspells one."""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import json
from collections.abc import AsyncIterator, Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest

from sandbox_provider_spec import check_declaration
from sandbox_provider_spec.load import load
from sandbox_provider_spec.matcher.catalog import SPEC_VERSION
from sandbox_provider_spec.matcher.declaration import Declaration, build_declaration
from sandbox_provider_spec.matcher.request import Rejected, validate_request
from sandbox_provider_spec.v1 import (
    AccountCapacity,
    AccountCost,
    Cost,
    CostBatch,
    CreateRequest,
    Discovery,
    ExcludedRoute,
    ExclusionCheck,
    Limits,
    MatchedRoute,
    MatchResult,
    NearestChange,
    RegistryCredentials,
    RouteName,
    RouterVolume,
    Sandbox,
    SandboxPage,
    SpsError,
    WireError,
    as_this_version,
    error_from_json,
    from_json,
)
from sandbox_provider_spec.v1.http_client import HttpProvider, _WebSocketTerminal
from sandbox_provider_spec.v1.tester import TestOptions, run_tests

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "spec" / "provider-api-1.0-examples"


def example(name: str) -> Any:
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def changed(name: str, change: Callable[[Any], None]) -> Any:
    document = copy.deepcopy(example(name))
    change(document)
    return document


def first_class(change: Callable[[dict[str, Any]], None]) -> Any:
    return changed("Discovery", lambda document: change(document["classes"][0]))


def resources(**facts: Any) -> Any:
    return first_class(lambda item: item["resources"].update(facts))


def gate(name: str, value: Any) -> Any:
    return first_class(lambda item: item.setdefault("gates", {}).__setitem__(name, value))


def add_price(**fields: Any) -> Any:
    return first_class(lambda item: item["prices"].append({**item["prices"][0], **fields}))


def second_class(**fields: Any) -> Any:
    def change(document: Any) -> None:
        document["classes"].append({**copy.deepcopy(document["classes"][0]), **fields})

    return changed("Discovery", change)


BASE = from_json(Discovery, example("Discovery")).classes[0]

# What a later minor might add to a discovery, and what a reader of this version reads.
DISCOVERY_CASES: dict[str, tuple[Any, Callable[[Discovery], object], object]] = {
    "new resource fact: the fact is left out": (
        resources(new_future_fact=True),
        lambda found: dict(found.classes[0].resources),
        dict(BASE.resources),
    ),
    "new value of a list fact: the fact is left out whole": (
        resources(arch=["riscv64", "amd64"]),
        lambda found: found.classes[0].resources.get("arch", "left out"),
        "left out",
    ),
    "new value of a single fact: the fact is left out": (
        resources(libc="bionic"),
        lambda found: found.classes[0].resources.get("libc", "left out"),
        "left out",
    ),
    "new field inside a fact: the fact is left out whole": (
        resources(sizes=[{"cpu": 2, "memory_mib": 2048, "gpus": 1}]),
        lambda found: found.classes[0].resources.get("sizes", "left out"),
        "left out",
    ),
    "new section: the section is left out": (
        gate("new_future_section", [{}]),
        lambda found: dict(found.classes[0].gates or {}),
        dict(BASE.gates or {}),
    ),
    "new knob of a section: the knob is left out": (
        gate("previews", [{"access": "public", "new_knob": 3}]),
        lambda found: (found.classes[0].gates or {})["previews"],
        [{"access": "public"}],
    ),
    "new value of a closed knob: the variant is left out": (
        gate("network_lockdown", [{"policy": "new_policy"}, {"policy": "allowlist"}]),
        lambda found: (found.classes[0].gates or {})["network_lockdown"],
        [{"policy": "allowlist"}],
    ),
    "no variant left: the section is left out": (
        gate("network_lockdown", [{"policy": "new_policy"}]),
        lambda found: "network_lockdown" in (found.classes[0].gates or {}),
        False,
    ),
    "new optional operation: the operation is left out": (
        first_class(lambda item: item.__setitem__("operations", ["labels.update", "files.watch"])),
        lambda found: tuple(found.classes[0].operations),
        ("labels.update",),
    ),
    "new price item: the price is left out": (
        add_price(item="quantum_second"),
        lambda found: [price.item for price in found.classes[0].prices],
        [price.item for price in BASE.prices],
    ),
    "new price unit: the price is left out": (
        add_price(item="cpu", unit="vcpu_minute"),
        lambda found: len(found.classes[0].prices),
        len(BASE.prices),
    ),
    "new field of a price: the price is left out whole": (
        first_class(lambda item: item["prices"][0].__setitem__("tiers", [{"up_to": 10}])),
        lambda found: [price.item for price in found.classes[0].prices],
        [price.item for price in BASE.prices[1:]],
    ),
    "new field of a price's size: the price is left out whole": (
        add_price(
            item="machine", unit="machine_second", size={"cpu": 2, "memory_mib": 2048, "gpus": 1}
        ),
        lambda found: len(found.classes[0].prices),
        len(BASE.prices),
    ),
    "a provider's own price field changes nothing": (
        first_class(lambda item: item["prices"][0].__setitem__("x-acme-sku", "c1")),
        lambda found: found.classes[0].prices[0],
        BASE.prices[0],
    ),
    "new class field: the field is left out": (
        first_class(lambda item: item.__setitem__("new_class_field", {"any": 1})),
        lambda found: found.classes[0],
        BASE,
    ),
    "new value of a class field: the class is left out": (
        second_class(id="other", lifetime_enforced_by="nobody"),
        lambda found: [item.id for item in found.classes],
        [BASE.id],
    ),
    "new value of an image binding: the class is left out": (
        second_class(
            id="other",
            operations=["image.prepare", "image.get", "image.list", "image.delete"],
            image_binds=["gpu_model"],
        ),
        lambda found: [item.id for item in found.classes],
        [BASE.id],
    ),  # fmt: skip
    "new limit: the limit is left out": (
        changed("Discovery", lambda document: document["limits"].__setitem__("new_limit", 7)),
        lambda found: found.limits,
        from_json(Limits, example("Discovery")["limits"]),
    ),
}


@pytest.mark.rule("provider-api/unknown-words-left-out")
@pytest.mark.parametrize("case", list(DISCOVERY_CASES))
def test_a_discovery_reader_leaves_out_the_narrowest_unit(case: str) -> None:
    document, read, expected = DISCOVERY_CASES[case]
    assert read(from_json(Discovery, document)) == expected


@pytest.mark.parametrize("case", [name for name in DISCOVERY_CASES if "own price" not in name])
def test_the_strict_reader_refuses_each_word(case: str) -> None:
    """The tester reads a provider strictly, so a misspelled word fails it."""
    document, _, _ = DISCOVERY_CASES[case]
    with pytest.raises(WireError):
        from_json(Discovery, document, strict=True)


def _add(path: tuple[str | int, ...], key: str) -> Any:
    def change(document: Any) -> None:
        target = document
        for step in path:
            target = target[step]
        target[key] = 1

    return changed("Discovery", change)


#: Every object of a discovery, as a path from the document.
DISCOVERY_OBJECTS: dict[str, tuple[str | int, ...]] = {
    "discovery": (),
    "provider": ("provider",),
    "limits": ("limits",),
    "class": ("classes", 0),
    "image": ("classes", 0, "images", 0),
    "price": ("classes", 0, "prices", 0),
}


@pytest.mark.parametrize("where", list(DISCOVERY_OBJECTS))
def test_a_misspelled_field_of_any_discovery_object_fails_strictly(where: str) -> None:
    """A field outside the contract without the provider's prefix fails the tester, such as a
    misspelled `lifetime_enforced_by`, which a reader would otherwise read as its default."""
    with pytest.raises(WireError):
        from_json(Discovery, _add(DISCOVERY_OBJECTS[where], "lifetime_enforcd_by"), strict=True)


@pytest.mark.parametrize("where", list(DISCOVERY_OBJECTS))
def test_a_providers_own_prefixed_field_passes_strictly_and_changes_nothing(where: str) -> None:
    found = from_json(Discovery, _add(DISCOVERY_OBJECTS[where], "x-acme-note"), strict=True)
    assert found == from_json(Discovery, example("Discovery"))


@pytest.mark.rule("provider-api/unknown-words-left-out")
@pytest.mark.parametrize("where", [name for name in DISCOVERY_OBJECTS if name != "price"])
def test_a_field_of_a_later_minor_on_a_discovery_object_is_left_out(where: str) -> None:
    found = from_json(Discovery, _add(DISCOVERY_OBJECTS[where], "new_field"))
    assert found == from_json(Discovery, example("Discovery"))


def _as_matched(facts: Any) -> Declaration:
    """The matcher's view of a class that states these facts."""
    return build_declaration(
        {
            "spec": SPEC_VERSION,
            "provider": "acme",
            "verified": {"date": "2026-11-29", "sdks": {"acme": "1.0"}},
            "resources": dict(facts),
            "gates": {},
        }
    )


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_new_fact_takes_its_conditions_and_ceilings_with_it() -> None:
    """A later minor's fact named in `resources.needs` and `resources.unmet_limits` is left out
    with those entries, so the matcher can still use the class; every other condition stays."""
    document = resources(
        new_future_fact=4,
        needs={"new_future_fact": ["pro_plan"], "max_lifetime_seconds": ["pro_plan"]},
        unmet_limits={
            "new_future_fact": {"pro_plan": 1},
            "max_lifetime_seconds": {"pro_plan": 3600},
        },
    )
    read = from_json(Discovery, document).classes[0].resources
    assert "new_future_fact" not in read
    assert read["needs"] == {"max_lifetime_seconds": ["pro_plan"]}
    assert read["unmet_limits"] == {"max_lifetime_seconds": {"pro_plan": 3600}}
    assert _as_matched(read).unusable is None
    with pytest.raises(WireError, match="new_future_fact"):
        from_json(Discovery, document, strict=True)


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_new_fact_with_only_a_condition_leaves_the_others_alone() -> None:
    document = resources(new_future_fact=4, needs={"new_future_fact": ["pro_plan"]})
    read = from_json(Discovery, document).classes[0].resources
    assert read["needs"] == {}
    assert "unmet_limits" not in read
    assert _as_matched(read).unusable is None


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_known_fact_left_out_for_a_new_value_keeps_its_conditions() -> None:
    """Its conditions still limit what an account is offered."""
    document = resources(
        max_lifetime_seconds="forever",
        needs={"max_lifetime_seconds": ["pro_plan"]},
        unmet_limits={"max_lifetime_seconds": {"pro_plan": 3600}},
    )
    read = from_json(Discovery, document).classes[0].resources
    assert "max_lifetime_seconds" not in read
    assert read["needs"] == {"max_lifetime_seconds": ["pro_plan"]}
    assert read["unmet_limits"] == {"max_lifetime_seconds": {"pro_plan": 3600}}


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_condition_on_a_fact_the_class_does_not_state_is_kept() -> None:
    """A later minor's fact is stated beside its condition, so a condition on a fact the class
    does not state is a misspelling: the reader keeps it, and the matcher refuses the class."""
    document = resources(needs={"max_lifetime_secs": ["pro_plan"]})
    read = from_json(Discovery, document).classes[0].resources
    assert read["needs"] == {"max_lifetime_secs": ["pro_plan"]}
    assert _as_matched(read).unusable


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_result_fields_of_a_later_minor_are_left_out() -> None:
    capacity = changed("AccountCapacity", lambda d: d["starts"][0].__setitem__("new", 1))
    capacity["new_field"] = {"any": 1}
    assert from_json(AccountCapacity, capacity) == from_json(
        AccountCapacity, example("AccountCapacity")
    )
    sandbox = changed("Sandbox", lambda d: d.__setitem__("new_field", 1))
    assert from_json(Sandbox, sandbox) == from_json(Sandbox, example("Sandbox"))


#: The codecs the router profile added (sections 27 and 1.7): each reads a document that holds a
#: field of a later minor by leaving the field out. The result-side schemas are open, as every
#: result schema is, so even the strict read accepts an added field; the request-side pair is
#: closed, so only their lenient read leaves it out.
ROUTER_CODECS: dict[str, type[Any]] = {
    "MatchResult": MatchResult,
    "MatchedRoute": MatchedRoute,
    "ExcludedRoute": ExcludedRoute,
    "ExclusionCheck": ExclusionCheck,
    "RouteName": RouteName,
    "NearestChange": NearestChange,
    "RegistryCredentials": RegistryCredentials,
    "RouterVolume": RouterVolume,
}
CLOSED_ROUTER_CODECS = (
    "RegistryCredentials",
    "RouterVolume",
    "MatchedRoute",
    "ExcludedRoute",
)


@pytest.mark.rule("provider-api/unknown-words-left-out")
@pytest.mark.parametrize("name", list(ROUTER_CODECS))
def test_a_router_field_of_a_later_minor_is_left_out(name: str) -> None:
    cls = ROUTER_CODECS[name]
    document = changed(name, lambda d: d.__setitem__("new_field", {"any": 1}))
    assert from_json(cls, document) == from_json(cls, example(name))
    if name in CLOSED_ROUTER_CODECS:
        with pytest.raises(WireError):
            from_json(cls, document, strict=True)
    else:
        assert from_json(cls, document, strict=True) == from_json(cls, example(name))


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_match_result_fields_of_a_later_minor_are_left_out() -> None:
    """A word inside a route item is left out on read and refuses the document strictly; a
    top-level field of the open result is left out even strictly."""

    def new_word(key: str) -> Callable[[Any], None]:
        def put(document: Any) -> None:
            document[key][0]["new_route_word"] = 1

        return put

    for key in ("routes", "excluded"):
        result = changed("MatchResult", new_word(key))
        assert from_json(MatchResult, result) == from_json(MatchResult, example("MatchResult"))
        with pytest.raises(WireError):
            from_json(MatchResult, result, strict=True)
    top = changed("MatchResult", lambda d: d.__setitem__("new_result_field", {"any": 1}))
    assert from_json(MatchResult, top) == from_json(MatchResult, example("MatchResult"))
    from_json(MatchResult, top, strict=True)


@pytest.mark.rule("provider-api/unknown-fields-refused")
def test_a_preference_field_of_a_later_minor_is_refused() -> None:
    """`preferences` is part of the strict create request: a word this version does not define
    refuses the request at once, as a top-level one does."""
    document = changed(
        "CreateRequest", lambda d: d.__setitem__("preferences", {"new_pref_word": 1})
    )
    with pytest.raises(WireError):
        from_json(CreateRequest, document)


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_routed_class_and_an_error_field_of_a_later_minor_are_left_out() -> None:
    """`routed` reads on a class beside a field left out (a reader leaves it out; a strict
    reader refuses it, as a misspelled word); so is a field of a later minor on an error body."""
    routed = second_class(id="routed-one", routed=True, new_class_field={"any": 1})
    found = from_json(Discovery, routed)
    assert [item.routed for item in found.classes] == [BASE.routed, True]
    with pytest.raises(WireError):
        from_json(Discovery, routed, strict=True)
    error = changed("ErrorResponse", lambda d: d["error"].__setitem__("new_error_word", 1))
    assert error_from_json(error).code == "not_found"


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_capacity_units_of_a_later_minor_are_left_out() -> None:
    """A field inside `concurrency` or `stored_artifacts` is left out on read."""
    concurrency = changed(
        "AccountCapacity", lambda d: d["concurrency"].__setitem__("new_unit_word", 1)
    )
    assert from_json(AccountCapacity, concurrency) == from_json(
        AccountCapacity, example("AccountCapacity")
    )
    stored = changed(
        "AccountCapacity",
        lambda d: d.__setitem__("stored_artifacts", {"used": 1, "limit": 5, "new_unit_word": 1}),
    )
    whole = changed(
        "AccountCapacity",
        lambda d: d.__setitem__("stored_artifacts", {"used": 1, "limit": 5}),
    )
    assert from_json(AccountCapacity, stored) == from_json(AccountCapacity, whole)
    for document in (concurrency, stored):
        with pytest.raises(WireError):
            from_json(AccountCapacity, document, strict=True)


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_provider_time_of_a_new_kind_is_left_out() -> None:
    time = {"kind": "hibernated", "at": "2026-11-13T10:00:00Z", "source": "provider"}
    sandbox = changed("Sandbox", lambda d: d.__setitem__("times", [time]))
    assert from_json(Sandbox, sandbox).times == ()
    page = changed("SandboxPage", lambda d: d["sandboxes"][0].__setitem__("times", [time]))
    assert len(from_json(SandboxPage, page).sandboxes) == len(example("SandboxPage")["sandboxes"])


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_cost_line_of_a_new_item_leaves_the_provider_total_alone() -> None:
    """A consumer that adds up lines would count too little without one, so it gets none."""

    def new_line(document: Any) -> None:
        document["lines"].append({**document["lines"][0], "item": "quantum_second"})

    cost = from_json(Cost, changed("Cost", new_line))
    assert (cost.lines, cost.total_usd) == ((), Decimal(example("Cost")["total_usd"]))
    assert from_json(AccountCost, changed("AccountCost", new_line)).lines == ()
    batch = changed("CostBatch", lambda d: new_line(d["costs"][0]))
    assert from_json(CostBatch, batch).costs[0].lines == ()


@pytest.mark.parametrize(
    ("name", "change"),
    [
        ("Sandbox", lambda d: d.__setitem__("state", "hibernated")),
        ("SandboxPage", lambda d: d["sandboxes"][0].__setitem__("state", "hibernated")),
        ("Cost", lambda d: d.__setitem__("status", "reconciling")),
        ("Discovery", lambda d: d["classes"][0].__setitem__("lifetime_enforced_by", "nobody")),
        ("Discovery", lambda d: d["classes"][0]["resources"].__setitem__("disk_mib", -5)),
    ],
)
def test_a_word_in_no_unit_or_a_malformed_value_still_refuses_the_result(
    name: str, change: Callable[[Any], None]
) -> None:
    """A record's state is fixed for 1.x, a discovery with no class left offers nothing, and a
    wrong value is not a newer word."""
    from sandbox_provider_spec.v1 import wire  # noqa: PLC0415

    cls = {codec.schema: kind for kind, codec in wire._CODECS.items()}[name]
    with pytest.raises(WireError) as raised:
        from_json(cls, changed(name, change))
    assert "should be non-empty" not in str(raised.value)  # names the document as sent


@pytest.mark.rule("provider-api/unknown-fields-refused")
def test_a_request_stays_strict() -> None:
    with pytest.raises(WireError):
        from_json(CreateRequest, changed("CreateRequest", lambda d: d.__setitem__("new", 1)))


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_request_that_requires_a_word_this_version_does_not_define_is_refused() -> None:
    """So a requirement is never dropped and an unknown word never satisfies one."""
    requests: list[dict[str, Any]] = [
        {"resources": {"new_future_fact": True}},
        {"requirements": {"new_future_section": {}}},
        {"resources": {"arch": "riscv64"}},
    ]
    for request in requests:
        with pytest.raises(Rejected):
            validate_request(request)


# --- over HTTP -----------------------------------------------------------------------------


def _client(answer: Callable[[httpx.Request], httpx.Response], strict: bool) -> HttpProvider:
    return HttpProvider(
        "https://provider.example",
        "token-0123",
        transport=httpx.MockTransport(answer),
        strict=strict,
    )


def _discover(document: Any, strict: bool) -> Discovery:
    async def read() -> Discovery:
        provider = _client(lambda _: httpx.Response(200, json=document), strict)
        try:
            return await provider.discovery()
        finally:
            await provider.aclose()

    return asyncio.run(read())


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_the_http_client_reads_a_later_minor_and_strictly_refuses_it() -> None:
    document = resources(new_future_fact=True)
    assert "new_future_fact" not in _discover(document, strict=False).classes[0].resources
    with pytest.raises(SpsError) as raised:
        _discover(document, strict=True)
    assert raised.value.code == "provider_error"


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_an_acknowledgement_with_a_field_of_a_later_minor_is_accepted() -> None:
    async def cancel(strict: bool) -> None:
        provider = _client(lambda _: httpx.Response(200, json={"new_field": 1}), strict)
        try:
            await provider.process_cancel("sbx-1", "proc-1")
        finally:
            await provider.aclose()

    asyncio.run(cancel(False))
    with pytest.raises(SpsError):
        asyncio.run(cancel(True))


class _Socket:
    """Messages that a provider's terminal sends, as a WebSocket yields them."""

    def __init__(self, messages: list[str | bytes]) -> None:
        self.messages = messages

    async def __aiter__(self) -> AsyncIterator[str | bytes]:
        for message in self.messages:
            yield message


def _terminal_output(strict: bool) -> list[bytes]:
    messages: list[str | bytes] = [
        b"one",
        json.dumps({"type": "progress", "percent": 50}),
        b"two",
        json.dumps({"type": "exit", "exit_code": 0}),
    ]

    async def read() -> list[bytes]:
        terminal = _WebSocketTerminal(_Socket(messages), strict=strict)  # type: ignore[arg-type]
        return [chunk async for chunk in terminal.output()]

    return asyncio.run(read())


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_terminal_message_of_a_new_type_is_left_out() -> None:
    assert _terminal_output(strict=False) == [b"one", b"two"]
    with pytest.raises(SpsError):
        _terminal_output(strict=True)


# --- the tester and the checker stay strict ------------------------------------------------


def _misspelled(document: Any) -> Any:
    facts = document["classes"][0]["resources"]
    facts["archh"] = facts.pop("arch")
    return document


def test_the_tester_fails_a_provider_that_misspells_a_fact_over_http() -> None:
    document = _misspelled(example("Discovery"))
    provider = _client(lambda _: httpx.Response(200, json=document), strict=True)
    report = run_tests(provider, TestOptions(tests=("contract.discovery_valid",)))
    assert not report.all_passed


def test_the_tester_fails_a_provider_that_misspells_a_fact_in_process() -> None:
    misspelled = from_json(Discovery, example("Discovery"))
    facts = dict(misspelled.classes[0].resources)
    facts["archh"] = facts.pop("arch")

    class Misspelled(HttpProvider, manifest=False):
        async def discovery(self) -> Discovery:
            item = misspelled.classes[0]
            return Discovery(
                misspelled.spec_version,
                misspelled.provider,
                misspelled.limits,
                (type(item)(**{**item.__dict__, "resources": facts}),),
            )

    provider = Misspelled("https://provider.example", "token-0123")
    report = run_tests(provider, TestOptions(tests=("contract.discovery_valid",)))
    rows = {row["id"]: row["result"] for row in report["tests"]}
    assert rows["contract.discovery_valid"] != "passed"


def test_the_checker_fails_a_declaration_that_misspells_a_fact() -> None:
    document = load(ROOT / "providers" / "agent37" / "declaration.yaml")
    document["resources"]["archh"] = document["resources"].pop("arch", ["amd64"])
    assert any("archh" in error for error in check_declaration(document).errors)


# --- a value made in this process by a package of a later minor -----------------------------


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_typed_value_of_a_later_minor_is_read_as_a_document_is() -> None:
    """A package built against a later minor runs in the consumer's process: its typed values
    carry the same words a document would, and are left out the same way."""
    found = from_json(Discovery, example("Discovery"))
    item = found.classes[0]
    newer = dataclasses.replace(
        found,
        classes=(dataclasses.replace(item, resources={**item.resources, "new_future_fact": 1}),),
    )
    assert as_this_version(newer) == found
    sandbox = from_json(Sandbox, example("Sandbox"))
    assert as_this_version(sandbox) == sandbox
    with pytest.raises(WireError):
        as_this_version(dataclasses.replace(sandbox, state="hibernated"))  # type: ignore[arg-type]
    with pytest.raises(WireError):
        as_this_version(dataclasses.replace(sandbox, created_at="yesterday"))  # type: ignore[arg-type]


def test_a_value_with_no_json_form_is_returned_as_it_is() -> None:
    for value in (None, b"bytes", "text", ("a", "tuple")):
        assert as_this_version(value) is value
