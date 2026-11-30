# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The 1.0 driver with the steps that probe the router profile (Provider API section 27).

- `router.fields_refused_unrouted` creates with `preferences` on a class that is not routed:
  the create is refused (`unsupported`, or `invalid_request` from a provider written before
  `preferences` existed) and makes nothing (rule `provider-api/router-fields-refused`).
- `router.only_unknown_refused` creates with `only` naming a provider no route has:
  `unsupported`, and nothing is created (rule `provider-api/routed-claims-alone`).
- `router.combination` creates naming every section the routed class claims, each at its
  first claimed variant: `running`, or `unsupported` and nothing is created (same rule).
- `router.grant_unnamed_refused` creates without naming the first claimed of the grant
  sections and calls its operation: `unsupported` (rule `provider-api/routed-grant`).
- `router.match_lists_routes` calls `match` with an empty body: at least one route, and
  nothing created (rule `provider-api/match-creates-nothing`).
- `router.match_unmet_empty` calls `match` with `only` naming a provider no route has:
  a 200 with empty `routes` (same rule).
- `router.idempotent_run` sends two `run` calls under one `Idempotency-Key`: the second
  returns the first result and does not repeat the effect (rule
  `provider-api/routed-idempotent-mutations`).
- `router.default_linux` runs `uname -s` on a sandbox created with no class: `Linux`
  (rule `provider-api/routed-default-linux`).
- `router.batch2_fields_refused_unrouted` creates with each of `prepaid_hold`,
  `registry_credentials`, `build_context_id`, `env_from_secrets` and `router_volume` alone on
  a class that is not routed: refused (`unsupported`, or `invalid_request` from a provider
  written before the fields existed), nothing created; and on a provider with no routed class
  a `destroy` with `discard_unsaved=true` is refused (rule
  `provider-api/router-create-fields-refused`).
- `router.route_pin`, `router.route_pin_unknown`, `router.supply_filter` and
  `router.account_pin` check the `preferences` pins against `match` and a create (rules
  `provider-api/routed-pins`, `provider-api/match-route-detail` and
  `provider-api/routed-in-class`).
- `router.transient_accepted`, `router.prepaid_hold_renewed`, `router.ready_made_images`,
  `router.registry_credentials_pairing`, `router.build_context_unknown`,
  `router.env_secrets_unknown`, `router.volume_unknown` and `router.discard_unsaved_noop`
  check the rest of the batch-2 fields (rules `provider-api/routed-content-retention`,
  `provider-api/routed-prepaid-hold`, `provider-api/routed-ready-made-image`,
  `provider-api/routed-registry-credentials`, `provider-api/routed-build-context`,
  `provider-api/routed-env-secrets`, `provider-api/routed-volume` and
  `provider-api/routed-discard-unsaved`).
- `router.match_route_size`, `router.match_nearest_verified` and `router.unmet_details`
  check what `match` and a refused `create` report (rules `provider-api/match-route-detail`,
  `provider-api/match-nearest-verified`, `provider-api/routed-in-class` and
  `provider-api/routed-unmet-details`).
- `router.image_fields_refused_unrouted` runs `image_prepare` with `preferences` and with a
  `{reference}` source on a class that is not routed: `unsupported`, or `invalid_request`
  from a provider written before the fields existed, and nothing prepared (rules
  `provider-api/routed-image-preferences` and `provider-api/routed-image-reference`).
- `router.image_reference_resolved` and `router.image_ready_any_route` check that a routed
  `image_prepare` resolves a `{reference}` source and reports per-route state (rules
  `provider-api/routed-image-reference` and `provider-api/routed-image-ready`).
- `router.pins_stay_linux` creates with a route pin and no `sandbox_class`: `uname -s`
  prints `Linux` (rule `provider-api/routed-in-class`).

The steps are subclasses of their own, as `create.stated_facts` is: only the rows that use
them digest this module.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from datetime import timedelta
from functools import partial
from typing import Any, cast

from sandbox_provider_spec.driver import (
    Inputs,
    NativeFailure,
    NotRun,
    Observation,
    Unsupported,
)
from sandbox_provider_spec.v1.provider import _takes
from sandbox_provider_spec.v1.suite_driver import (
    RUN_LABEL,
    SandboxHandle,
    _env_from_secrets,
    _registry_credentials,
    _request_preferences,
    _router_volume,
)
from sandbox_provider_spec.v1.suite_driver_consistent import ConsistentDriver
from sandbox_provider_spec.v1.suite_driver_images import IMAGE_WAIT_SECONDS
from sandbox_provider_spec.v1.types import (
    CreateRequest,
    ExcludedRoute,
    Image,
    ImageRequest,
    NearestChange,
    Preferences,
    PreparedImage,
    ReferenceSource,
    RunRequest,
    SnapshotRequest,
    Supply,
)
from sandbox_provider_spec.v1.wire import WireError, from_json

#: Why a router test does not run on a class that is not routed: the router profile does
#: not apply to it, so the run does not count the row.
NOT_ROUTED = "not_claimed: the class is not routed"
#: Why `router.fields_refused_unrouted` does not run on a routed class: the refusal it
#: checks applies only to a class that is not routed.
IS_ROUTED = "not_claimed: the class is routed"
#: Why `router.grant_unnamed_refused` does not run on a routed class that claims none of
#: the grant sections it probes.
NO_GRANT_SECTION = "not_claimed: the routed class claims none of the sections the step probes"
#: Why `router.default_linux` does not run when the class under test is not `default`.
NOT_DEFAULT = "not_claimed: the class under test is not `default`"
#: Why `router.route_pin` and `router.pins_stay_linux` do not run when no route `match`
#: returns carries a `route` id.
NO_ROUTE_ID = "not_claimed: the routes carry no `route`"
#: Why `router.supply_filter` does not run when no `match` route states a `supply`.
NO_SUPPLY = "not_claimed: no route states `supply`"
#: Why `router.account_pin` does not run when no `match` route has an `account`.
NO_ACCOUNT = "not_claimed: no route has an `account`"
#: Why `router.ready_made_images` does not run when the class lists only its default image.
ONLY_DEFAULT_IMAGE = "not_claimed: the class lists only its default image"
#: Why `router.registry_credentials_pairing` does not run when the class claims no
#: `custom_images` `source: private_oci` variant.
NO_PRIVATE_OCI = "not_claimed: the class does not claim `custom_images` `source: private_oci`"
#: Why `router.build_context_unknown` does not run when the class claims no `custom_images`
#: `build_context` variant.
NO_BUILD_CONTEXT = "not_claimed: the class does not claim `custom_images` `build_context`"
#: Why `router.match_route_size` does not run when no `match` route states a `size`.
NO_SIZE = "not_claimed: no route states `size`"
#: Why `router.match_nearest_verified` does not run when the `match` answer has no `nearest`.
NO_NEAREST = "not_claimed: the answer has no `nearest`"

#: The ids of the tests the tester leaves out when the class they run on is not routed:
#: every `router.` row but `router.fields_refused_unrouted` and
#: `router.batch2_fields_refused_unrouted` (which test the refusals an unrouted class owes)
#: and `router.default_linux` (which needs `default` routed).
ROUTED_ONLY_TESTS = (
    "router.preferences_accepted",
    "router.only_unknown_refused",
    "router.combination",
    "router.grant_unnamed_refused",
    "router.match_lists_routes",
    "router.match_unmet_empty",
    "router.idempotent_run",
    "router.default_linux",
    "router.route_pin",
    "router.route_pin_unknown",
    "router.supply_filter",
    "router.account_pin",
    "router.transient_accepted",
    "router.prepaid_hold_renewed",
    "router.ready_made_images",
    "router.registry_credentials_pairing",
    "router.build_context_unknown",
    "router.env_secrets_unknown",
    "router.volume_unknown",
    "router.discard_unsaved_noop",
    "router.match_route_size",
    "router.match_nearest_verified",
    "router.unmet_details",
    "router.pins_stay_linux",
    "router.image_reference_resolved",
    "router.image_ready_any_route",
)

#: The grant sections the `router.grant_unnamed_refused` step probes, in probe order, and
#: the unnamed operation of each.
GRANT_SECTIONS = ("pause_resume", "snapshots", "previews", "network_lockdown")


def _claimed(gates: Mapping[str, object] | None, section: str) -> bool:
    return section in (gates or {})


def _first_variant(gates: Mapping[str, object], section: str) -> Mapping[str, object] | None:
    value = gates.get(section)
    variants = value if isinstance(value, list) else [value]
    for variant in variants:
        if isinstance(variant, Mapping):
            return variant
    return None


def _request_from_body(body: Mapping[str, object]) -> CreateRequest:
    """A `CreateRequest` from a match body that a `nearest` change produced."""
    return CreateRequest(
        sandbox_class=cast("str | None", body.get("sandbox_class")),
        resources=cast(Mapping[str, object], body.get("resources", {})),
        requirements=cast(Mapping[str, object], body.get("requirements", {})),
        image=cast("str | Mapping[str, str] | None", body.get("image")),
        lifetime_seconds=cast("int | None", body.get("lifetime_seconds", 300)),
        at_end=cast(Any, body.get("at_end", "destroyed")),
        env=cast(Mapping[str, str], body.get("env", {})),
        labels=cast(Mapping[str, str], body.get("labels", {})),
        snapshot=cast("str | None", body.get("snapshot")),
        preferences=_request_preferences(body.get("preferences")),
        prepaid_hold=cast(Any, body.get("prepaid_hold")),
        registry_credentials=_registry_credentials(body.get("registry_credentials")),
        build_context_id=cast("str | None", body.get("build_context_id")),
        env_from_secrets=_env_from_secrets(body.get("env_from_secrets")),
        router_volume=_router_volume(body.get("router_volume")),
    )


class RouterDriver(ConsistentDriver):  # pylint: disable=too-many-public-methods
    """The tester's driver plus the `router.*` steps."""

    def _labelled_ids(self) -> set[str]:
        """The ids of the sandboxes this run made, by the run label."""
        found: set[str] = set()
        cursor: str | None = None
        while True:
            page = self.read(
                partial(self.api.list, labels={"sps.test.run": self.run_id}, cursor=cursor)
            )
            found.update(item.id for item in page.sandboxes)
            cursor = page.next_cursor
            if cursor is None:
                return found

    def router_fields_refused_unrouted(self, target: object, inputs: Inputs) -> Observation:
        """`create` with `preferences` on an unrouted class is refused, `unsupported` or
        `invalid_request`, and makes nothing."""
        del target, inputs
        before = self._labelled_ids()
        refused: str | None = None
        try:
            self.create(None, {"preferences": {"allow_fallbacks": True}})
        except Unsupported:
            refused = "unsupported"
        except NativeFailure as error:
            if error.code != "invalid_request":
                raise
            refused = "invalid_request"
        if refused is None:
            raise NativeFailure("router_fields_served") from None
        made = self._labelled_ids() - before
        if made:
            raise NativeFailure(f"router_fields_created:{','.join(sorted(made))}")
        return {"refused": refused}

    def router_only_unknown_refused(self, target: object, inputs: Inputs) -> Observation:
        """`create` with `only` naming a provider no route has is `unsupported`, and makes
        nothing."""
        del target, inputs
        before = self._labelled_ids()
        try:
            self.create(None, {"preferences": {"only": ["sps-no-such-provider"]}})
        except Unsupported:
            pass
        else:
            raise NativeFailure("unmet_only_served") from None
        made = self._labelled_ids() - before
        if made:
            raise NativeFailure(f"unmet_only_created:{','.join(sorted(made))}")
        return {"refused": "unsupported"}

    def router_combination(self, target: object, inputs: Inputs) -> Observation:
        """A create naming every section the routed class claims, each at its first
        claimed variant, runs or is refused `unsupported` and makes nothing."""
        del target, inputs
        gates = self.class_gates or {}
        if self.class_gates is None:
            raise NotRun("discovery_not_read")
        requirements = {
            section: dict(variant)
            for section in gates
            if (variant := _first_variant(gates, section)) is not None
        }
        before = self._labelled_ids()
        try:
            self.create(None, {"requirements": requirements})
        except Unsupported:
            refused = True
        else:
            refused = False
        made = self._labelled_ids() - before
        if refused and made:
            raise NativeFailure(f"refused_combination_created:{','.join(sorted(made))}")
        return {"refused": refused, "sections": sorted(requirements)}

    def router_grant_unnamed_refused(self, target: object, inputs: Inputs) -> Observation:
        """The first claimed grant section's operation, on a sandbox whose create did not
        name the section, answers `unsupported`."""
        del inputs
        gates = self.class_gates
        if gates is None:
            raise NotRun("discovery_not_read")
        section = next((s for s in GRANT_SECTIONS if _claimed(gates, s)), None)
        if section is None:
            raise NotRun(NO_GRANT_SECTION)
        sandbox_id = self._sandbox(target)
        probes: dict[str, Callable[[], object]] = {
            "pause_resume": lambda: self.wait(self.api.pause(sandbox_id)),
            "snapshots": lambda: self.wait(
                self.api.snapshot_create(
                    sandbox_id, SnapshotRequest(), idempotency_key=self._key({})
                )
            ),
            "previews": lambda: self.wait(self.api.preview_link(sandbox_id, 8080)),
            "network_lockdown": lambda: self.wait(self.api.network_update(sandbox_id, "open")),
        }
        try:
            made = probes[section]()
        except Unsupported:
            return {"refused": section}
        snapshot_id = getattr(made, "id", None)
        if section == "snapshots" and isinstance(snapshot_id, str):
            try:
                self.wait(self.api.snapshot_delete(snapshot_id))
            except Exception:  # pylint: disable=broad-exception-caught
                pass
        raise NativeFailure(f"unnamed_section_served:{section}")

    def router_match_lists_routes(self, target: object, inputs: Inputs) -> Observation:
        """`match` with an empty body lists at least one route and makes nothing."""
        del target, inputs
        before = self._labelled_ids()
        result = self.wait(self.api.match(CreateRequest()))
        if not result.routes:
            raise NativeFailure("match_listed_no_route")
        made = self._labelled_ids() - before
        if made:
            raise NativeFailure(f"match_created:{','.join(sorted(made))}")
        return {"routes": len(result.routes)}

    def router_match_unmet_empty(self, target: object, inputs: Inputs) -> Observation:
        """`match` with `only` naming a provider no route has is a 200 with empty
        `routes`."""
        del target, inputs
        result = self.wait(
            self.api.match(CreateRequest(preferences=Preferences(only=("sps-no-such-provider",))))
        )
        if result.routes:
            raise NativeFailure("match_unmet_listed_route")
        return {"routes": 0}

    def router_idempotent_run(self, target: object, inputs: Inputs) -> Observation:
        """Two `run` calls under one `Idempotency-Key` repeat no effect: the file the
        script appends to holds one line."""
        script = inputs.get("bash_script", "echo x >> /tmp/sps-idem")
        if not isinstance(script, str):
            raise ValueError("bash_script must be text")
        if not _takes(self.api.run, "idempotency_key"):
            raise NativeFailure("run_takes_no_idempotency_key")
        sandbox_id = self._sandbox(target)
        key = self._key({})
        request = RunRequest(argv=["bash", "-c", script])
        self.wait(self.api.run(sandbox_id, request, idempotency_key=key))
        self.wait(self.api.run(sandbox_id, request, idempotency_key=key))
        shown = self.wait(self.api.run(sandbox_id, RunRequest(argv=["cat", "/tmp/sps-idem"])))
        if shown.stdout != "x\n":
            raise NativeFailure(f"run_repeated:{shown.stdout!r}")
        return {"lines": len(shown.stdout.splitlines())}

    def router_default_linux(self, target: object, inputs: Inputs) -> Observation:
        """A sandbox created with no class is a Linux one: `uname -s` prints `Linux`."""
        del inputs
        result = self.wait(self.api.run(self._sandbox(target), RunRequest(argv=["uname", "-s"])))
        if result.stdout.strip() != "Linux":
            raise NativeFailure(f"not_linux:{result.stdout.strip()!r}")
        return {"uname": result.stdout.strip()}

    #: The images of the class a test runs on (the tester sets it beside `class_gates`),
    #: or None when discovery was not read.
    class_images: Sequence[Image] | None = None

    @staticmethod
    def _gate_variants(
        gates: Mapping[str, object], section: str
    ) -> tuple[Mapping[str, object], ...]:
        """Every mapping `section` claims in `gates` (one mapping or a list of them)."""
        value = gates.get(section)
        items = value if isinstance(value, list) else ([value] if value is not None else [])
        return tuple(item for item in items if isinstance(item, Mapping))

    @classmethod
    def _claims_source(cls, gates: Mapping[str, object], source: str) -> bool:
        """Whether a `custom_images` variant of `gates` offers `source`."""
        for variant in cls._gate_variants(gates, "custom_images"):
            offered = variant.get("source")
            if source in (offered if isinstance(offered, list) else [offered]):
                return True
        return False

    def _refusal(self, inputs: Inputs, *codes: str) -> str:
        """`create` with `inputs` is refused with one of `codes`; the code it got."""
        try:
            self.create(None, inputs)
        except Unsupported:
            if "unsupported" in codes:
                return "unsupported"
            raise NativeFailure("refused_with:unsupported") from None
        except NativeFailure as error:
            if error.code in codes:
                return error.code
            raise NativeFailure(f"refused_with:{error.code}") from None
        raise NativeFailure("router_field_served") from None

    def _nothing_made(self, before: set[str]) -> None:
        made = self._labelled_ids() - before
        if made:
            raise NativeFailure(f"refused_create_created:{','.join(sorted(made))}")

    def _uname_linux(self, sandbox_id: str) -> str:
        uname = self.wait(self.api.run(sandbox_id, RunRequest(argv=["uname", "-s"])))
        if uname.stdout.strip() != "Linux":
            raise NativeFailure(f"not_linux:{uname.stdout.strip()!r}")
        return uname.stdout.strip()

    def router_batch2_fields_refused_unrouted(self, target: object, inputs: Inputs) -> Observation:
        """Each batch-2 field alone in a `create` is refused `unsupported` or
        `invalid_request` and makes nothing; and on a provider with no routed class a
        `destroy` carrying `discard_unsaved=true` is refused and the sandbox stays listed."""
        del target, inputs
        before = self._labelled_ids()
        for name, extra in (
            ("prepaid_hold", {"prepaid_hold": "renewed"}),
            (
                "registry_credentials",
                {
                    "image": {"private_oci": "sps.invalid/x:1"},
                    "registry_credentials": {"username": "sps", "password": "sps"},
                },
            ),
            (
                "build_context_id",
                {
                    "image": {"dockerfile": "FROM scratch"},
                    "build_context_id": "sps-test-context",
                },
            ),
            ("env_from_secrets", {"env_from_secrets": {"SPS_X": {"secret_name": "SPS_X"}}}),
            ("router_volume", {"router_volume": {"id": "sps-test-volume"}}),
        ):
            try:
                self._refusal(extra, "unsupported", "invalid_request")
            except NativeFailure as error:
                raise NativeFailure(f"{name}:{error.code}") from None
        self._nothing_made(before)
        routed = any(item.routed for item in self.wait(self.api.discovery()).classes)
        made = self.create(None, {})
        sandbox_id = self._sandbox(made)
        try:
            self.wait(self.api.destroy(sandbox_id, discard_unsaved=True))
        except Unsupported:
            if routed:
                raise NativeFailure("discard_unsaved_refused_on_routed") from None
        except NativeFailure as error:
            if error.code != "invalid_request" or routed:
                raise NativeFailure(f"discard_unsaved_refused_with:{error.code}") from None
        else:
            if not routed:
                raise NativeFailure("discard_unsaved_served") from None
            return {"refused": False}
        if sandbox_id not in self._labelled_ids():
            raise NativeFailure("discard_unsaved_refused_but_unlisted")
        return {"refused": True}

    def router_route_pin(self, target: object, inputs: Inputs) -> Observation:
        """`match` with `preferences.route` set to `routes[0].route` lists only that route;
        a create with the pin runs `uname -s` and prints `Linux`."""
        del target, inputs
        result = self.wait(self.api.match(CreateRequest()))
        if not result.routes:
            raise NativeFailure("match_listed_no_route")
        route = result.routes[0].route
        if route is None:
            raise NotRun(NO_ROUTE_ID)
        pinned = self.wait(self.api.match(CreateRequest(preferences=Preferences(route=route))))
        if not pinned.routes or any(item.route != route for item in pinned.routes):
            raise NativeFailure("route_pin_not_kept")
        made = self.create(None, {"preferences": {"route": route}})
        sandbox_id = self._sandbox(made)
        shown = self.wait(self.api.get(sandbox_id))
        if shown.state != "running":
            raise NativeFailure(f"route_pin_not_running:{shown.state}")
        return {"route": "kept", "uname": self._uname_linux(sandbox_id)}

    def router_route_pin_unknown(self, target: object, inputs: Inputs) -> Observation:
        """`preferences.route` naming a route none has: `match` is a 200 with empty `routes`,
        `create` is `unsupported` and makes nothing."""
        del target, inputs
        result = self.wait(
            self.api.match(CreateRequest(preferences=Preferences(route="sps-no-such-route")))
        )
        if result.routes:
            raise NativeFailure("unknown_route_listed")
        before = self._labelled_ids()
        self._refusal({"preferences": {"route": "sps-no-such-route"}}, "unsupported")
        self._nothing_made(before)
        return {"routes": 0}

    def router_supply_filter(self, target: object, inputs: Inputs) -> Observation:
        """For each `supply` among `match {}`'s routes, `match` with `preferences.supply`
        lists only routes with that value."""
        del target, inputs
        result = self.wait(self.api.match(CreateRequest()))
        supplies = sorted({item.supply for item in result.routes if item.supply is not None})
        if not supplies:
            raise NotRun(NO_SUPPLY)
        for supply in supplies:
            filtered = self.wait(
                self.api.match(CreateRequest(preferences=Preferences(supply=cast(Supply, supply))))
            )
            if not filtered.routes or any(item.supply != supply for item in filtered.routes):
                raise NativeFailure(f"supply_not_kept:{supply}")
        return {"supplies": supplies}

    def router_account_pin(self, target: object, inputs: Inputs) -> Observation:
        """`match` with `preferences.account` set to the first route's `account` lists only
        routes with that account."""
        del target, inputs
        result = self.wait(self.api.match(CreateRequest()))
        account = next((item.account for item in result.routes if item.account), None)
        if account is None:
            raise NotRun(NO_ACCOUNT)
        filtered = self.wait(
            self.api.match(CreateRequest(preferences=Preferences(account=account)))
        )
        if not filtered.routes or any(item.account != account for item in filtered.routes):
            raise NativeFailure("account_pin_not_kept")
        return {"routes": len(filtered.routes)}

    def router_transient_accepted(self, target: object, inputs: Inputs) -> Observation:
        """A create with `preferences.router_content_retention: transient` runs, or is
        `unsupported` and makes nothing."""
        del target, inputs
        before = self._labelled_ids()
        try:
            self.create(None, {"preferences": {"router_content_retention": "transient"}})
        except Unsupported:
            refused = True
        else:
            refused = False
        made = self._labelled_ids() - before
        if refused and made:
            raise NativeFailure(f"transient_refused_created:{','.join(sorted(made))}")
        return {"refused": refused}

    def router_prepaid_hold_renewed(self, target: object, inputs: Inputs) -> Observation:
        """A create with `prepaid_hold: renewed` and a 600 s lifetime runs with an `ends_at`
        inside that lifetime, or is `unsupported` and makes nothing."""
        del target, inputs
        before = self._labelled_ids()
        try:
            made = self.create(None, {"prepaid_hold": "renewed", "lifetime_seconds": 600})
        except Unsupported:
            self._nothing_made(before)
            return {"refused": True}
        shown = self.wait(self.api.get(self._sandbox(made)))
        if shown.state != "running":
            raise NativeFailure(f"prepaid_not_running:{shown.state}")
        if shown.ends_at is None:
            raise NativeFailure("prepaid_hold_no_ends_at")
        if shown.ends_at > shown.created_at + timedelta(seconds=600 + 60):
            raise NativeFailure("prepaid_hold_lifetime_not_armed")
        return {"refused": False}

    def router_ready_made_images(self, target: object, inputs: Inputs) -> Observation:
        """Each non-default image of the routed class creates a running sandbox whose `get`
        reports that image and whose `uname -s` prints `Linux`."""
        del target, inputs
        if self.class_images is None:
            raise NotRun("discovery_not_read")
        extra = [item.id for item in self.class_images or () if not item.default]
        if not extra:
            raise NotRun(ONLY_DEFAULT_IMAGE)
        for image_id in extra:
            made = self.create(None, {"image": image_id})
            sandbox_id = self._sandbox(made)
            shown = self.wait(self.api.get(sandbox_id))
            if shown.state != "running":
                raise NativeFailure(f"image_not_running:{image_id}:{shown.state}")
            if shown.image != image_id:
                raise NativeFailure(f"image_mismatch:{image_id}:{shown.image!r}")
            self._uname_linux(sandbox_id)
        return {"images": len(extra)}

    def router_registry_credentials_pairing(self, target: object, inputs: Inputs) -> Observation:
        """`registry_credentials` needs an `image` `{private_oci}`, which needs it: either
        alone is `invalid_request` and makes nothing."""
        del target, inputs
        if self.class_gates is None:
            raise NotRun("discovery_not_read")
        if not self._claims_source(self.class_gates, "private_oci"):
            raise NotRun(NO_PRIVATE_OCI)
        before = self._labelled_ids()
        self._refusal({"image": {"private_oci": "sps.invalid/x:1"}}, "invalid_request")
        try:
            self._refusal(
                {"registry_credentials": {"username": "sps", "password": "sps"}},
                "invalid_request",
            )
        except WireError:
            pass  # the schema refuses the unpaired body before it can leave the client
        self._nothing_made(before)
        return {"refused": "invalid_request"}

    def router_build_context_unknown(self, target: object, inputs: Inputs) -> Observation:
        """`build_context_id` naming no stored context is `not_found` and makes nothing."""
        del target, inputs
        if self.class_gates is None:
            raise NotRun("discovery_not_read")
        if not any(
            variant.get("build_context")
            for variant in self._gate_variants(self.class_gates, "custom_images")
        ):
            raise NotRun(NO_BUILD_CONTEXT)
        before = self._labelled_ids()
        self._refusal(
            {
                "image": {"dockerfile": "FROM scratch"},
                "build_context_id": "sps-no-such-context",
            },
            "not_found",
        )
        self._nothing_made(before)
        return {"refused": "not_found"}

    def router_env_secrets_unknown(self, target: object, inputs: Inputs) -> Observation:
        """`env_from_secrets` naming no saved secret is `not_found`; a variable in both
        `env` and `env_from_secrets` is `invalid_request`; nothing is created."""
        del target, inputs
        before = self._labelled_ids()
        self._refusal(
            {"env_from_secrets": {"SPS_X": {"secret_name": "SPS_NO_SUCH_SECRET"}}}, "not_found"
        )
        self._refusal(
            {
                "environment": {"SPS_X": "1"},
                "env_from_secrets": {"SPS_X": {"secret_name": "SPS_X"}},
            },
            "invalid_request",
        )
        self._nothing_made(before)
        return {"refused": "not_found"}

    def router_volume_unknown(self, target: object, inputs: Inputs) -> Observation:
        """`router_volume` naming no volume the router keeps is `not_found` and makes
        nothing."""
        del target, inputs
        before = self._labelled_ids()
        self._refusal({"router_volume": {"id": "sps-no-such-volume"}}, "not_found")
        self._nothing_made(before)
        return {"refused": "not_found"}

    def router_discard_unsaved_noop(self, target: object, inputs: Inputs) -> Observation:
        """A sandbox without a volume destroyed with `discard_unsaved=true` answers
        `destroying` or `destroyed`, and `get` then reports `destroyed` or `not_found`."""
        del target, inputs
        made = self.create(None, {})
        sandbox_id = self._sandbox(made)
        result = self.wait(self.api.destroy(sandbox_id, discard_unsaved=True))
        if result.state not in ("destroying", "destroyed"):
            raise NativeFailure(f"discard_unsaved:{result.state}")
        try:
            shown = self.wait(self.api.get(sandbox_id))
        except NativeFailure as error:
            if error.code == "not_found":
                return {"state": "not_found"}
            raise
        if shown.state != "destroyed":
            raise NativeFailure(f"after_discard:{shown.state}")
        return {"state": shown.state}

    def router_match_route_size(self, target: object, inputs: Inputs) -> Observation:
        """`match` with a memory floor: every route that states `size` has that much
        `memory_mib`, and no route states a lifetime over its maximum."""
        del target, inputs
        result = self.wait(self.api.match(CreateRequest(resources={"memory_min_mib": 1024})))
        if not any(item.size is not None for item in result.routes):
            raise NotRun(NO_SIZE)
        for item in result.routes:
            if item.size is not None and item.size.memory_mib < 1024:
                raise NativeFailure(f"route_too_small:{item.provider}")
            if (
                item.lifetime_seconds is not None
                and item.max_lifetime_seconds is not None
                and item.lifetime_seconds > item.max_lifetime_seconds
            ):
                raise NativeFailure(f"route_lifetime_over:{item.provider}")
        return {"routes": len(result.routes)}

    def router_match_nearest_verified(self, target: object, inputs: Inputs) -> Observation:
        """A `match` nothing meets lists no routes; each `nearest` change, applied, lists at
        least the routes it names, and no change names `sandbox_class`."""
        del target, inputs
        ask: dict[str, object] = {"memory_min_mib": 1 << 30}
        result = self.wait(self.api.match(CreateRequest(resources=ask)))
        if result.routes:
            raise NativeFailure("unmet_resources_listed")
        if not result.nearest:
            raise NotRun(NO_NEAREST)
        for entry in result.nearest:
            if any(path.split(".")[0] == "sandbox_class" for path in entry.change):
                raise NativeFailure("nearest_names_class")
            body: dict[str, object] = {"resources": dict(ask)}
            for path, value in entry.change.items():
                parts = path.split(".")
                node = body
                for part in parts[:-1]:
                    inner = node.setdefault(part, {})
                    if not isinstance(inner, dict):
                        raise NativeFailure(f"nearest_not_mappable:{path}")
                    node = inner
                if value is None:
                    node.pop(parts[-1], None)
                else:
                    node[parts[-1]] = value
            matched = self.wait(self.api.match(_request_from_body(body)))
            for name in entry.routes:
                if not any(
                    item.provider == name.provider and item.sandbox_class == name.sandbox_class
                    for item in matched.routes
                ):
                    raise NativeFailure("nearest_not_met")
        return {"nearest": len(result.nearest)}

    def router_unmet_details(self, target: object, inputs: Inputs) -> Observation:
        """The `create` of `router.match_nearest_verified`'s request is `unsupported`; when
        its error carries `details.excluded` or `details.nearest` they decode as
        `ExcludedRoute[]` and `NearestChange[]`."""
        del target, inputs
        before = self._labelled_ids()
        try:
            self.create(None, {"resources": {"memory_min_mib": 1 << 30}})
        except Unsupported as error:
            details = error.details or {}
            for key, kind in (("excluded", ExcludedRoute), ("nearest", NearestChange)):
                items = details.get(key)
                if items is None:
                    continue
                if not isinstance(items, list) or not all(
                    isinstance(item, Mapping) for item in items
                ):
                    raise NativeFailure(f"details_{key}_invalid") from None
                for item in items:
                    try:
                        from_json(kind, item)
                    except Exception as bad:
                        raise NativeFailure(f"details_{key}_invalid") from bad
        else:
            raise NativeFailure("unmet_resources_served") from None
        self._nothing_made(before)
        return {"refused": "unsupported"}

    def router_pins_stay_linux(self, target: object, inputs: Inputs) -> Observation:
        """For up to three routes of `match {}`, a create with the route's pin and no
        `sandbox_class` runs `uname -s` and prints `Linux`."""
        del target, inputs
        result = self.wait(self.api.match(CreateRequest()))
        pins = [item.route for item in result.routes if item.route is not None][:3]
        if not pins:
            raise NotRun(NO_ROUTE_ID)
        for route in pins:
            request = CreateRequest(
                sandbox_class=None,
                labels={RUN_LABEL: self.run_id},
                preferences=Preferences(route=route),
            )
            key = self._key({})
            with self._sending(key):
                created = self.wait(self.api.create(request, idempotency_key=key))
            self.own(
                "sandbox",
                SandboxHandle(created.id, created.created_at),
                partial(self._destroy, created.id),
            )
            self._uname_linux(created.id)
        return {"pins": len(pins)}

    def _image_prepare_refusal(self, request: ImageRequest, *codes: str) -> str:
        """`image_prepare` with `request` is refused with one of `codes`; the code it got."""
        try:
            image = self.wait(self.api.image_prepare(request, idempotency_key=self._key({})))
        except Unsupported:
            if "unsupported" in codes:
                return "unsupported"
            raise NativeFailure("refused_with:unsupported") from None
        except NativeFailure as error:
            if error.code in codes:
                return error.code
            raise NativeFailure(f"refused_with:{error.code}") from None
        self._own_image(image)
        raise NativeFailure("router_field_served") from None

    def _image_ids(self) -> set[str] | None:
        """The ids of this run's images the provider lists; None when it has no `image.list`."""
        ids: set[str] = set()
        cursor: str | None = None
        try:
            while True:
                page = self.read(
                    partial(
                        self.api.image_list, labels={"sps.test.run": self.run_id}, cursor=cursor
                    )
                )
                ids.update(item.id for item in page.images)
                cursor = page.next_cursor
                if cursor is None:
                    return ids
        except (Unsupported, NativeFailure):
            return None

    def _ready_image(self, image_id: str) -> PreparedImage:
        """The image once it is `ready` (or `failed`), before `IMAGE_WAIT_SECONDS`."""
        deadline = time.monotonic() + IMAGE_WAIT_SECONDS
        while True:
            image = self.wait(self.api.image_get(image_id))
            if image.state == "ready":
                return image
            if image.state == "failed":
                raise NativeFailure("image_failed")
            if time.monotonic() >= deadline:
                raise NativeFailure("image_waited_out")
            time.sleep(1)

    def router_image_fields_refused_unrouted(self, target: object, inputs: Inputs) -> Observation:
        """An `image_prepare` that carries `preferences`, and one whose source is
        `{reference}`, is refused on a class that is not routed (`unsupported`, or
        `invalid_request` from a provider written before the fields existed) and nothing is
        prepared."""
        del target, inputs
        before = self._image_ids()
        for name, request in (
            (
                "preferences",
                ImageRequest(
                    source=ReferenceSource("sps.invalid/x:1"),
                    preferences=Preferences(only=("sps-no-such-provider",)),
                    labels={"sps.test.run": self.run_id},
                ),
            ),
            (
                "reference",
                ImageRequest(
                    source=ReferenceSource("sps.invalid/x:1"),
                    labels={"sps.test.run": self.run_id},
                ),
            ),
        ):
            try:
                self._image_prepare_refusal(request, "unsupported", "invalid_request")
            except NativeFailure as error:
                raise NativeFailure(f"{name}:{error.code}") from None
        after = self._image_ids()
        if before is not None and after is not None:
            made = after - before
            if made:
                raise NativeFailure(f"refused_prepare_prepared:{','.join(sorted(made))}")
        return {"refused": True}

    def router_image_reference_resolved(self, target: object, inputs: Inputs) -> Observation:
        """A `reference` source prepares to `ready` on a routed class: the router resolves it."""
        del target, inputs
        created = self.wait(
            self.api.image_prepare(
                ImageRequest(
                    source=ReferenceSource("sps.invalid/reference:1"),
                    labels={"sps.test.run": self.run_id},
                ),
                idempotency_key=self._key({}),
            )
        )
        self._own_image(created)
        image = self._ready_image(created.id)
        return {"state": image.state}

    def router_image_ready_any_route(self, target: object, inputs: Inputs) -> Observation:
        """A routed `image_prepare` reports `routes`, one entry per selected route, and a
        `ready` image has at least one `ready` route."""
        del target, inputs
        matched = self.wait(self.api.match(CreateRequest()))
        wanted = Preferences(
            only=(matched.routes[0].provider,) if matched.routes else ("sps-no-such-provider",)
        )
        created = self.wait(
            self.api.image_prepare(
                ImageRequest(
                    source=ReferenceSource("sps.invalid/ready:1"),
                    preferences=wanted,
                    labels={"sps.test.run": self.run_id},
                ),
                idempotency_key=self._key({}),
            )
        )
        self._own_image(created)
        image = self._ready_image(created.id)
        routes = image.routes
        if not routes:
            raise NativeFailure("routes_absent")
        for entry in routes:
            if not entry.provider or entry.state not in ("preparing", "ready", "failed"):
                raise NativeFailure(f"route_entry_invalid:{entry.provider!r}:{entry.state!r}")
        if not any(entry.state == "ready" for entry in routes):
            raise NativeFailure("no_ready_route")
        return {"routes": len(routes)}
