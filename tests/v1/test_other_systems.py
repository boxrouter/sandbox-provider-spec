# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""A discovery class that names a system other than Linux is left out by every reader
of this package (Provider API section 13), so a later minor can add one without a consumer of
this version routing to it, testing it or refusing the document."""

from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from sandbox_provider_spec.v1 import Discovery, SandboxClass, WireError, from_json
from sandbox_provider_spec.v1.http_client import HttpProvider
from sandbox_provider_spec.v1.tester import (
    claimed_sections,
    class_for_test,
    default_class,
    shared_suite,
)

EXAMPLES = Path(__file__).resolve().parents[2] / "spec" / "provider-api-1.0-examples"


def _example_discovery() -> dict[str, Any]:
    document: dict[str, Any] = json.loads((EXAMPLES / "Discovery.json").read_text(encoding="utf-8"))
    return document


def _other_system_class() -> dict[str, Any]:
    """A class for another system, as a later minor might state it: first in the list, with a
    larger size, a section the Linux classes do not claim, a resource fact and a class field that
    this version does not define."""
    other: dict[str, Any] = copy.deepcopy(_example_discovery()["classes"][0])
    other.update(id="mac", name="macOS machine", system="macos", future_field={"any": "value"})
    other["resources"] = {**other["resources"], "sizes": [{"cpu": 12, "memory_mib": 65536}]}
    other["resources"]["default_size"] = {"cpu": 12, "memory_mib": 65536}
    other["resources"]["xcode_versions"] = ["16.4"]
    other["gates"] = {**other["gates"], "desktop": [{"live_view": True}]}
    return other


def discovery_document() -> dict[str, Any]:
    """A valid 1.1 discovery whose `default` names no system, a class that names `linux`, and the
    other-system class first."""
    document = _example_discovery()
    explicit = {**copy.deepcopy(document["classes"][0]), "id": "linux-vm", "system": "linux"}
    document["classes"] = [_other_system_class(), document["classes"][0], explicit]
    return document


@pytest.mark.rule("provider-api/other-systems-left-out")
@pytest.mark.rule("scope/linux-is-the-default")
def test_the_codec_reads_only_the_linux_classes_of_a_discovery() -> None:
    found = from_json(Discovery, discovery_document())

    assert [item.id for item in found.classes] == ["default", "linux-vm"]


@pytest.mark.rule("provider-api/other-systems-left-out")
def test_a_class_that_names_another_system_is_left_out() -> None:
    """`system` names an operating system or another kind of agent machine: a class that names
    `browser` is left out exactly as one that names `macos`."""
    document = discovery_document()
    document["classes"][1] = {
        **copy.deepcopy(document["classes"][1]),
        "id": "browser-session",
        "system": "browser",
    }

    found = from_json(Discovery, document)

    assert [item.id for item in found.classes] == ["linux-vm"]


@pytest.mark.rule("provider-api/other-systems-left-out")
def test_a_default_class_for_another_system_is_refused() -> None:
    """`default` names the Linux class a request with no class gets, so it never names another
    system."""
    document = discovery_document()
    document["classes"][1]["system"] = "macos"

    with pytest.raises(WireError) as raised:
        from_json(Discovery, document)

    assert "`default`" in str(raised.value)


@pytest.mark.rule("provider-api/other-systems-left-out")
def test_a_discovery_with_no_linux_class_is_refused_with_the_reason() -> None:
    document = discovery_document()
    document["classes"] = [_other_system_class()]

    with pytest.raises(WireError) as raised:
        from_json(Discovery, document)

    assert str(raised.value) == (
        "not a valid Discovery: classes: every class names a system other than "
        "Linux, and this version reads only Linux classes"
    )


def test_a_single_other_system_class_is_refused() -> None:
    with pytest.raises(WireError) as raised:
        from_json(SandboxClass, _other_system_class())

    assert str(raised.value) == (
        "not a valid SandboxClass: system: 'macos' is not a system this version defines"
    )


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_linux_class_with_a_new_resource_fact_keeps_the_class_without_the_fact() -> None:
    """A Linux class is read whole except the words this version does not define."""
    document = discovery_document()
    document["classes"][1]["resources"]["xcode_versions"] = ["16.4"]

    found = from_json(Discovery, document)

    assert [item.id for item in found.classes] == ["default", "linux-vm"]
    assert "xcode_versions" not in found.classes[0].resources
    with pytest.raises(WireError):
        from_json(Discovery, document, strict=True)


def test_the_http_client_reads_only_the_linux_classes() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/discovery"
        return httpx.Response(200, json=discovery_document())

    async def read() -> Discovery:
        provider = HttpProvider(
            "https://provider.example", "token-0123", transport=httpx.MockTransport(answer)
        )
        try:
            return await provider.discovery()
        finally:
            await provider.aclose()

    found = asyncio.run(read())

    assert [item.id for item in found.classes] == ["default", "linux-vm"]


def test_the_tester_never_plans_a_test_on_the_other_system_class() -> None:
    """The tester runs the baseline on `default` and a claimed section in the first class that
    claims it; the other-system class's `desktop` claim is not one of the provider's sections."""
    found = from_json(Discovery, discovery_document())

    assert default_class(found) == "default"
    assert "desktop" not in claimed_sections(found)
    assert {class_for_test(test, found) for test in shared_suite().tests} <= {
        "default",
        "linux-vm",
    }
