# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The router profile rows (Provider API section 27): a routed in-memory provider passes
them in process and through the served app, a provider that serves an unnamed section's
operation fails `router.grant_unnamed_refused`, and a non-Linux `default` cannot reach a
sandbox."""

from __future__ import annotations

import asyncio
import dataclasses
import itertools
import json
from collections.abc import AsyncIterable, Mapping
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar, TypeVar

import httpx
import pytest

from sandbox_provider_spec.v1 import (
    CreateRequest,
    CredentialField,
    DestroyResult,
    Discovery,
    ExcludedRoute,
    FileInfo,
    FileStream,
    ImageDeleteResult,
    ImagePage,
    ImageRequest,
    ImageRoute,
    MatchedRoute,
    MatchResult,
    NearestChange,
    OutputPage,
    PreparedImage,
    Process,
    ProcessStartRequest,
    Provider,
    ReferenceSource,
    RouteName,
    RunRequest,
    RunResult,
    Sandbox,
    SandboxPage,
    Size,
    SpsError,
    WireError,
    from_json,
    to_json,
)
from sandbox_provider_spec.v1.http_client import HttpProvider
from sandbox_provider_spec.v1.server import create_app
from sandbox_provider_spec.v1.tester import TestOptions, run_tests

EXAMPLES = Path(__file__).resolve().parents[2] / "spec" / "provider-api-1.0-examples"
T = TypeVar("T")
IDEM_FILE = Path("/tmp/sps-idem")

ROUTED_ROWS = {
    "router.preferences_accepted": "passed",
    "router.only_unknown_refused": "passed",
    "router.combination": "passed",
    "router.grant_unnamed_refused": "passed",
    "router.match_lists_routes": "passed",
    "router.match_unmet_empty": "passed",
    "router.idempotent_run": "passed",
    "router.default_linux": "passed",
    "router.fields_refused_unrouted": "not_run",
    "router.batch2_fields_refused_unrouted": "not_run",
    "router.route_pin": "passed",
    "router.route_pin_unknown": "passed",
    "router.supply_filter": "passed",
    "router.account_pin": "passed",
    "router.transient_accepted": "passed",
    "router.prepaid_hold_renewed": "passed",
    "router.ready_made_images": "passed",
    "router.registry_credentials_pairing": "passed",
    "router.build_context_unknown": "passed",
    "router.env_secrets_unknown": "passed",
    "router.volume_unknown": "passed",
    "router.discard_unsaved_noop": "passed",
    "router.match_route_size": "passed",
    "router.match_nearest_verified": "passed",
    "router.unmet_details": "passed",
    "router.pins_stay_linux": "passed",
    "router.image_fields_refused_unrouted": "not_run",
    "router.image_reference_resolved": "passed",
    "router.image_ready_any_route": "passed",
}


def example(cls: type[T]) -> T:
    return from_json(cls, json.loads((EXAMPLES / f"{cls.__name__}.json").read_text("utf-8")))


class RoutedProvider(Provider, manifest=False):
    """A routed in-memory provider: `default` states `routed`, every other class does not,
    and a grant section's operation serves only on a sandbox whose `create` named the
    section in `requirements`. `run` replays a repeated `Idempotency-Key`. It serves one
    route, `route-1`, with the batch-2 fields wired: the `preferences` pins filter `match`,
    the field checks answer the codes the rules name, and a `create` nothing meets is
    `unsupported` with `excluded` and `nearest` details."""

    provider_id = "routed"
    name = "Routed"
    spec_version = "1.0"
    credential_fields: ClassVar[tuple[CredentialField, ...]] = (CredentialField("api_key"),)

    ROUTES: ClassVar[tuple[MatchedRoute, ...]] = (
        MatchedRoute(
            provider="routed",
            sandbox_class="default",
            region="example:us-east",
            route="route-1",
            account="acct-1",
            supply="router_account",
            size=Size(cpu=2, memory_mib=2048, disk_mib=20480),
            lifetime_seconds=600,
            max_lifetime_seconds=3600,
            reason="lowest_price",
            hourly_price_usd=Decimal("0.05"),
            price_basis="metered",
        ),
    )
    #: The `custom_images` claims the routed `default` class gains: `private_oci` for the
    #: `registry_credentials` pairing rows, `build_context` for the unknown-context row.
    ROUTER_IMAGE_GATES: ClassVar[tuple[dict[str, object], ...]] = (
        {"source": "private_oci"},
        {"source": "dockerfile", "build_context": True},
    )

    def __init__(self, credentials: Mapping[str, str] | None = None) -> None:
        super().__init__(credentials or {"api_key": "k"})
        self.boxes: dict[str, Sandbox] = {}
        self.named: dict[str, set[str]] = {}
        self.counter = itertools.count(1)
        self.replays: dict[str, RunResult] = {}
        self.images: dict[str, PreparedImage] = {}

    async def discovery(self) -> Discovery:
        found = example(Discovery)
        return dataclasses.replace(
            found,
            classes=[
                dataclasses.replace(
                    item,
                    routed=True,
                    gates={
                        **(item.gates or {}),
                        "custom_images": [dict(variant) for variant in self.ROUTER_IMAGE_GATES],
                    },
                )
                if item.id == "default"
                else item
                for item in found.classes
            ],
        )

    def _routes(self, request: CreateRequest) -> tuple[MatchedRoute, ...]:
        """The routes a `match`/`create` with `request` could use: the memory floor and the
        `preferences` pins each keep only what fits."""
        floor = request.resources.get("memory_min_mib", 0)
        floor = floor if isinstance(floor, int) else 0
        routes = [
            route for route in self.ROUTES if route.size is None or route.size.memory_mib >= floor
        ]
        prefs = request.preferences
        if prefs is not None:
            if prefs.route is not None:
                routes = [route for route in routes if route.route == prefs.route]
            if prefs.account is not None:
                routes = [route for route in routes if route.account == prefs.account]
            if prefs.supply is not None:
                routes = [route for route in routes if route.supply == prefs.supply]
            if prefs.only:
                routes = [route for route in routes if route.provider in prefs.only]
        return tuple(routes)

    @staticmethod
    def _over_floor(request: CreateRequest) -> bool:
        """Whether the request's memory floor is over every route's size."""
        floor = request.resources.get("memory_min_mib", 0)
        return isinstance(floor, int) and floor > 2048

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        only = request.preferences.only if request.preferences else ()
        if "sps-no-such-provider" in only:
            raise SpsError("unsupported", "no route can serve the request")
        image = request.image
        private = isinstance(image, Mapping) and "private_oci" in image
        if private != (request.registry_credentials is not None):
            raise SpsError(
                "invalid_request",
                "registry_credentials pairs with an image that names private_oci",
            )
        if request.build_context_id is not None:
            raise SpsError("not_found", "the router keeps no such build context")
        overlap = sorted(set(request.env) & set(request.env_from_secrets))
        if overlap:
            raise SpsError(
                "invalid_request", f"env and env_from_secrets repeat {','.join(overlap)}"
            )
        if request.env_from_secrets:
            raise SpsError("not_found", "the router keeps no such saved secret")
        if request.router_volume is not None:
            raise SpsError("not_found", "the router keeps no such volume")
        if self._over_floor(request):
            raise SpsError(
                "unsupported",
                "no route can serve the request",
                details={
                    "excluded": [
                        {
                            "provider": "routed",
                            "class": "default",
                            "reasons": ["memory_min_mib over what the route offers"],
                        }
                    ],
                    "nearest": [
                        {
                            "change": {"resources.memory_min_mib": 2048},
                            "routes": [{"provider": "routed", "class": "default"}],
                        }
                    ],
                },
            )
        if request.preferences is not None and not self._routes(request):
            raise SpsError("unsupported", "no route meets the preferences")
        box = dataclasses.replace(
            example(Sandbox),
            id=f"box-{next(self.counter)}",
            state="running",
            image=image if isinstance(image, str) else "base",
            labels=dict(request.labels),
            ends_at=(
                None
                if request.lifetime_seconds is None
                else example(Sandbox).created_at + timedelta(seconds=request.lifetime_seconds)
            ),
        )
        self.boxes[box.id] = box
        self.named[box.id] = set(request.requirements)
        return box

    async def get(self, sandbox_id: str) -> Sandbox:
        if sandbox_id not in self.boxes:
            raise SpsError("not_found", "no such sandbox")
        return self.boxes[sandbox_id]

    async def list(
        self,
        *,
        labels: Mapping[str, str] | None = None,
        cursor: str | None = None,
        limit: int = 100,
    ) -> SandboxPage:
        found = [
            box
            for box in self.boxes.values()
            if box.state == "running"
            and all(box.labels.get(key) == value for key, value in (labels or {}).items())
        ]
        return SandboxPage(sandboxes=found, next_cursor=None)

    async def destroy(self, sandbox_id: str, *, discard_unsaved: bool = False) -> DestroyResult:
        del discard_unsaved  # the fake keeps no volume, so the flag changes nothing
        box = await self.get(sandbox_id)
        self.boxes[sandbox_id] = dataclasses.replace(box, state="destroyed")
        return DestroyResult(sandbox_id=sandbox_id, state="destroyed")

    async def pause(self, sandbox_id: str) -> Sandbox:
        box = await self.get(sandbox_id)
        if "pause_resume" not in self.named[sandbox_id]:
            raise SpsError("unsupported", "create did not name pause_resume")
        self.boxes[sandbox_id] = dataclasses.replace(box, state="paused")
        return self.boxes[sandbox_id]

    async def resume(self, sandbox_id: str, *, lifetime_seconds: int | None = None) -> Sandbox:
        box = await self.get(sandbox_id)
        if "pause_resume" not in self.named[sandbox_id]:
            raise SpsError("unsupported", "create did not name pause_resume")
        self.boxes[sandbox_id] = dataclasses.replace(box, state="running")
        return self.boxes[sandbox_id]

    async def match(self, request: CreateRequest) -> MatchResult:
        routes = self._routes(request)
        excluded: tuple[ExcludedRoute, ...] = ()
        nearest: tuple[NearestChange, ...] = ()
        if not routes and self._over_floor(request):
            excluded = (
                ExcludedRoute(
                    provider="routed",
                    sandbox_class="default",
                    reasons=("memory_min_mib over what the route offers",),
                    route="route-1",
                ),
            )
            nearest = (
                NearestChange(
                    change={"resources.memory_min_mib": 2048},
                    routes=(RouteName(provider="routed", sandbox_class="default"),),
                ),
            )
        return MatchResult(routes=routes, excluded=excluded, nearest=nearest)

    async def image_prepare(
        self,
        request: ImageRequest,
        *,
        context: AsyncIterable[bytes] | None = None,
        context_size: int | None = None,
        idempotency_key: str,
    ) -> PreparedImage:
        """The router resolves a `reference` itself and prepares on every selected route: the
        `preferences` pins pick the routes as they do for `create`."""
        del context, context_size, idempotency_key
        if not isinstance(request.source, ReferenceSource):
            raise SpsError("invalid_request", "the routed fake prepares only a reference source")
        routes = self.ROUTES
        prefs = request.preferences
        if prefs is not None and prefs.only:
            routes = tuple(route for route in routes if route.provider in prefs.only)
            if not routes:
                raise SpsError("unsupported", "no route meets the preferences")
        image = PreparedImage(
            id=f"img-{next(self.counter)}",
            state="ready",
            error=None,
            resources=request.resources,
            stored_bytes=1024,
            labels=dict(request.labels),
            created_at=example(Sandbox).created_at,
            routes=tuple(
                ImageRoute(
                    provider=route.provider,
                    sandbox_class=route.sandbox_class,
                    region=route.region,
                    state="ready",
                )
                for route in routes
            ),
        )
        self.images[image.id] = image
        return image

    async def image_get(self, image_id: str) -> PreparedImage:
        if image_id not in self.images:
            raise SpsError("not_found", "no such image")
        return self.images[image_id]

    async def image_list(
        self,
        *,
        labels: Mapping[str, str] | None = None,
        cursor: str | None = None,
        limit: int = 100,
    ) -> ImagePage:
        del cursor, limit
        found = [
            image
            for image in self.images.values()
            if all(image.labels.get(key) == value for key, value in (labels or {}).items())
        ]
        return ImagePage(images=found, next_cursor=None)

    async def image_delete(self, image_id: str) -> ImageDeleteResult:
        self.images.pop(image_id, None)
        return ImageDeleteResult(id=image_id, state="deleted")

    async def run(
        self, sandbox_id: str, request: RunRequest, *, idempotency_key: str | None = None
    ) -> RunResult:
        await self.get(sandbox_id)
        if idempotency_key is not None and idempotency_key in self.replays:
            return self.replays[idempotency_key]
        process = await asyncio.create_subprocess_exec(
            *request.argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await process.communicate()
        result = RunResult(exit_code=process.returncode, stdout=out.decode(), stderr=err.decode())
        if idempotency_key is not None:
            self.replays[idempotency_key] = result
        return result

    async def files_read(self, sandbox_id: str, path: str) -> FileStream:
        raise SpsError("unsupported", "the router rows never read files")

    async def files_write(
        self,
        sandbox_id: str,
        path: str,
        data: AsyncIterable[bytes],
        *,
        size: int,
        user: str | None = None,
    ) -> FileInfo:
        raise SpsError("unsupported", "the router rows never write files")

    async def process_start(self, sandbox_id: str, request: ProcessStartRequest) -> Process:
        raise SpsError("unsupported", "the router rows never start a process")

    async def process_output(
        self, sandbox_id: str, process_id: str, *, cursor: str | None = None, wait_ms: int = 0
    ) -> OutputPage:
        raise SpsError("unsupported", "the router rows never read a process")


class UnroutedProvider(RoutedProvider, manifest=False):
    """The same provider, but no class is routed: `preferences` on a create is refused."""

    async def discovery(self) -> Discovery:
        return example(Discovery)


class NamedGrantProvider(RoutedProvider, manifest=False):
    """A broken routed provider: `pause` serves even when `create` never named
    `pause_resume`."""

    async def pause(self, sandbox_id: str) -> Sandbox:
        box = await self.get(sandbox_id)
        self.boxes[sandbox_id] = dataclasses.replace(box, state="paused")
        return self.boxes[sandbox_id]


def router_results(provider: Provider) -> dict[str, str]:
    IDEM_FILE.unlink(missing_ok=True)
    report = run_tests(provider, TestOptions(tests=("router.",)))
    try:
        return {str(row["id"]): str(row["result"]) for row in report["tests"]}
    finally:
        IDEM_FILE.unlink(missing_ok=True)


def test_a_routed_provider_passes_every_router_row() -> None:
    assert router_results(RoutedProvider()) == ROUTED_ROWS


def test_an_unrouted_provider_is_refused_preferences_and_claims_no_routed_row() -> None:
    results = router_results(UnroutedProvider())
    refused_rows = {
        "router.fields_refused_unrouted",
        "router.batch2_fields_refused_unrouted",
        "router.image_fields_refused_unrouted",
    }
    for row_id in refused_rows:
        assert results[row_id] == "passed", results
    assert all(
        result == "not_run" for row_id, result in results.items() if row_id not in refused_rows
    ), results


def test_a_served_unnamed_section_fails_the_grant_row() -> None:
    results = router_results(NamedGrantProvider())
    assert results["router.grant_unnamed_refused"] in ("failed", "error"), results


def test_the_rows_pass_through_the_served_app() -> None:
    client = HttpProvider(
        "http://sps.test",
        "tok-abcdef",
        transport=httpx.ASGITransport(app=create_app(RoutedProvider)),
        allow_plain_http=True,
    )
    assert router_results(client) == ROUTED_ROWS


def test_a_non_linux_default_never_reaches_a_sandbox() -> None:
    """The schema's `default`+`system` guard fails a `default` class that names another system."""
    data = json.loads((EXAMPLES / "Discovery.json").read_text("utf-8"))
    data["classes"][0]["system"] = "macos"
    with pytest.raises(WireError):
        from_json(Discovery, data)


def test_a_non_linux_routed_class_is_left_out_unread() -> None:
    """A class that names another `system` is dropped at the wire, so it can carry no `routed`
    a reader would honor."""
    data = json.loads((EXAMPLES / "Discovery.json").read_text("utf-8"))
    mac = dict(data["classes"][0])
    mac["id"] = "mac"
    mac["system"] = "macos"
    mac["routed"] = True
    data["classes"].append(mac)
    found = from_json(Discovery, data)
    assert [item.id for item in found.classes] == ["default"]


def test_a_matched_size_with_an_unknown_disk_encodes_it_as_null() -> None:
    route = dataclasses.replace(RoutedProvider.ROUTES[0], size=Size(cpu=2, memory_mib=2048))
    wire = to_json(MatchResult(routes=(route,), excluded=()))
    assert wire["routes"][0]["size"] == {"cpu": 2, "memory_mib": 2048, "disk_mib": None}
