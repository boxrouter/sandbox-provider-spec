# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The tester: run the shared tests against any 1.0 `Provider` and report what happened."""

from __future__ import annotations

import dataclasses
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, cast
from uuid import uuid4

from sandbox_provider_spec.conformance import run_suite
from sandbox_provider_spec.driver import NativeFailure, NotRun
from sandbox_provider_spec.proofs import proof_fixtures
from sandbox_provider_spec.report import DEVELOPMENT_REVISION, report, revision
from sandbox_provider_spec.run_id import run_id
from sandbox_provider_spec.runner import now
from sandbox_provider_spec.suite import Suite, Test, read_suite, suite_path
from sandbox_provider_spec.v1.provider import Provider
from sandbox_provider_spec.v1.suite_driver import NO_STATIC_DISCOVERY, ProviderDriver
from sandbox_provider_spec.v1.suite_driver_router import (
    GRANT_SECTIONS,
    IS_ROUTED,
    NO_GRANT_SECTION,
    NOT_DEFAULT,
    NOT_ROUTED,
    ROUTED_ONLY_TESTS,
    RouterDriver,
)
from sandbox_provider_spec.v1.suite_driver_stated_facts import NO_STATED_FACT
from sandbox_provider_spec.v1.suite_driver_stated_values import NO_STATED_VALUE
from sandbox_provider_spec.v1.suite_driver_unclaimed import (
    ALL_OPS_CLAIMED,
    ALL_SECTIONS_CLAIMED,
    ALL_USER_KNOBS_CLAIMED,
)
from sandbox_provider_spec.v1.two_instances import two_instances
from sandbox_provider_spec.v1.types import CreateRequest, Discovery, SandboxClass

# Worst first: a section or operation takes the worst status of its tests.
SEVERITY = ("error", "differs", "not_run", "unsupported", "passed")

# Tests that `--quick` leaves out because they are slow.
QUICK_SKIPS = frozenset(
    {
        "contract.files_1gib_roundtrip",
        "contract.cost_final",
        "contract.cost_batch",
        "contract.lifetime_ends",
        "snapshots.v1.cost",
        "terminal.v1.idle_kept",
    }
)

# The lifetime test is not claimed by a class that states `lifetime_enforced_by: router`: the
# router ends its sandboxes, so no timer of the provider's is there to check. It is `not_run`
# in the report schema, with this reason, and counts for neither its section nor the run.
LIFETIME_TEST = "contract.lifetime_ends"
LIFETIME_NOT_CLAIMED = (
    "not_claimed: the class states lifetime_enforced_by router, so the router ends its sandboxes"
)

# An optional operation or statement that a claim leaves out answers `unsupported` with one of
# these reasons (`unsupported_operations`, and the driver guards that look a value up in it):
# the provider was never asked, so a run reads the row as `not_run` for a reason it cannot be
# blamed for, never as the absence the provider answered for.
SECTION_NOT_CLAIMED = "discovery does not claim the section that needs this operation"
SNAPSHOT_COST_NOT_CLAIMED = "the class states snapshot_cost unavailable"

# `facts.inbound_from_sandboxes` checks a class that states `inbound_from_sandboxes: none`. A probe
# can show a path between sandboxes, never that none exists, so the row has nothing to check on a
# class that states another value or leaves the fact out (rule `facts/inbound-from-sandboxes`).
INBOUND_TEST = "facts.inbound_from_sandboxes"
INBOUND_NOT_STATED = "not_claimed: the class does not state inbound_from_sandboxes none"

#: The terminal-replay rows (rules `provider-api/terminal-replay`, `-input-count` and
#: `-close-codes`) need the class they run on to claim `terminal` with `replay: true`.
REPLAY_NOT_CLAIMED = "not_claimed: the class does not claim terminal replay"
REPLAY_TESTS = (
    "terminal.v1.replay_offset",
    "terminal.v1.replay_gap",
    "terminal.v1.input_bytes",
    "terminal.v1.displaced_close",
)

# A test that cannot apply to this form of the provider says so with one of these reasons, and
# then counts for neither its section nor the run: the Python form has no link to reuse.
DIRECT_OCI_NOT_CLAIMED = "direct_oci_uses_separate_check"
NOT_APPLICABLE = frozenset(
    {
        "the Python form has no link",
        LIFETIME_NOT_CLAIMED,
        INBOUND_NOT_STATED,
        DIRECT_OCI_NOT_CLAIMED,
        NO_STATED_FACT,
        NO_STATIC_DISCOVERY,
        # The provider does not claim, state or return what the test needs.
        SECTION_NOT_CLAIMED,
        SNAPSHOT_COST_NOT_CLAIMED,
        REPLAY_NOT_CLAIMED,
        "discovery does not claim the directory operations",
        "the provider reports no stored_artifacts",
        "the provider does not state cost_final_within_seconds",
        "the provider does not state cost_batch_max",
        # The cost's lines are not `calculated`, so no line can be checked against the
        # discovery prices (`cost.lines_priced`).
        "cost_source_reported",
        "cost_source_usage",
        # The class states or claims everything the step probes, so no unclaimed or
        # unstated form of the request exists to send.
        NO_STATED_VALUE,
        ALL_SECTIONS_CLAIMED,
        ALL_OPS_CLAIMED,
        ALL_USER_KNOBS_CLAIMED,
        # The class a router row ran on is not one the row applies to.
        NOT_ROUTED,
        IS_ROUTED,
        NO_GRANT_SECTION,
        NOT_DEFAULT,
        # The 1.0 driver cannot express the request to the provider.
        "SPS 1.0 has no user selection for file links",
        "a create input that SPS 1.0 does not define",
        "an image that SPS 1.0 cannot name",
        "an at_end that SPS 1.0 cannot name",
    }
)

# The tests that need an offered `cost` (contract section 10): a run of a 1.0 provider leaves them
# out, and the `cost` operation reports `unsupported`, when discovery states no
# `cost_final_within_seconds`. From 1.1 `cost` is required, so a run keeps them and they fail.
SNAPSHOT_COST_TEST = "snapshots.v1.cost"
COST_TESTS = ("contract.cost", SNAPSHOT_COST_TEST)

# From 1.2 every Linux class offers prepared images (contract section 19, rule
# `provider-api/images-required`): the four operations of `IMAGE_OPERATIONS` (below), a
# `custom_images` variant that prepares from an OCI source, and `limits.image_context_bytes`. These
# rows prove it: prepare from an OCI source with its config, read the state, create from the image,
# delete it, list, and a repeated prepare.
IMAGE_FLOOR_TESTS = (
    "images.v1.prepare_oci",
    "images.v1.idempotent_prepare",
    "images.v1.get_and_list",
)

# `contract.cost_batch` needs an offered `cost.batch`: a provider that states no
# `limits.cost_batch_max` has the operation `unsupported` and a run leaves the test out.
COST_BATCH_TEST = "contract.cost_batch"

# `contract.cost_final` reads a destroyed sandbox's cost, which a class that lists `cost.capture` is
# exempt from keeping (contract section 10), so a run leaves it out for such a provider.
CAPTURE_EXEMPT = ("contract.cost_final",)

# The required operations (contract section 1) and the steps of a test that exercise each.
OPERATIONS = (
    "discovery",
    "create",
    "get",
    "list",
    "destroy",
    "run",
    "files.read",
    "files.write",
    "process.start",
    "process.output",
    "cost",
)  # `cost` is required of a provider that offers it or states 1.1 or later
STEP_OPERATION = {
    "create": "create",
    "get": "get",
    "list": "list",
    "destroy": "destroy",
    "run": "run",
    "files.read_bytes": "files.read",
    "files.write": "files.write",
    "process.start": "process.start",
    "process.output": "process.output",
}

# What each optional operation needs discovery to claim. Without the claim the driver reports
# the operation as unsupported, which is how the suite tests a variant that a provider lacks.
OPERATION_CLAIMS = {
    "files.link": ("gate", "file_links"),
    "pause": ("gate", "pause_resume"),
    "resume": ("gate", "pause_resume"),
    # `resume` with `lifetime_seconds`, armed in that call (rule `provider-api/resume-lifetime`).
    "resume.lifetime": ("operations", "resume.lifetime"),
    "preview.link": ("gate", "previews"),
    "preview.revoke": ("knob", ("previews", "revocable")),
    "tcp.link": ("gate", "tcp_ports"),
    "terminal.open": ("gate", "terminal"),
    "terminal.disconnect": ("knob", ("terminal", "reattach")),
    "terminal.reattach": ("knob", ("terminal", "reattach")),
    "terminal.end": ("knob", ("terminal", "reattach")),
    # Either knob claims it: a variant that can switch or change its policy.
    "network.update": ("knobs", ("network_lockdown", ("switchable", "changeable"))),
    "lifetime.extend": ("fact", "extendable_lifetime"),
    "process.write_stdin": ("knob", ("processes", "input")),
    "process.close_stdin": ("knob", ("processes", "input")),
    "process.cancel": ("knob", ("processes", "cancel")),
    "files.list": ("operations", "files.list"),
    "files.mkdir": ("operations", "files.mkdir"),
    "files.remove": ("operations", "files.remove"),
    "files.exists": ("operations", "files.exists"),
    "run.user": ("knob", ("user_selection", "commands")),
    "files.write.user": ("knob", ("user_selection", "files_write")),
    "process.start.user": ("knob", ("user_selection", "process_start")),
    "run.base64": ("operations", "run.base64"),
    "image.prepare": ("operations", "image.prepare"),
    "image.get": ("operations", "image.get"),
    "image.list": ("operations", "image.list"),
    "image.delete": ("operations", "image.delete"),
    "labels.update": ("operations", "labels.update"),
    "image.cost": ("operations", "image.cost"),
    "snapshot.create": ("gate", "snapshots"),
    "snapshot.get": ("gate", "snapshots"),
    "snapshot.list": ("gate", "snapshots"),
    "snapshot.delete": ("gate", "snapshots"),
    "snapshot.cost": ("gate", "snapshots"),
}

# Operations that a driver can do with commands where discovery does not claim them. They are
# not marked unsupported; the driver falls back to the command.
COMMAND_FALLBACK = frozenset({"files.exists"})

# Not marked unsupported where discovery does not claim it, because one of its forms calls no
# provider operation: the prepare of a `provider_artifact` borrows an image that the account
# already has. The tester's driver refuses every other source (`SetupRetryDriver.image_prepare`).
BORROWED_PREPARE = "image.prepare"

# Tests whose ids do not start with their section name, but whose results count in its summary.
SECTION_TESTS = {
    "user_selection": ("run.user", "files.write.user", "process.start.user"),
    "custom_images": ("coverage.custom_images.direct.oci",),
}
TEST_SECTION = {test: section for section, tests in SECTION_TESTS.items() for test in tests}

# The sections of tests that discovery's `classes[].operations` turns on, in place of a gate: a
# section runs when some class lists every operation of its group.
DIRECTORIES = "directories"
DIRECTORY_OPERATIONS = ("files.list", "files.mkdir", "files.remove", "files.exists")
IMAGES = "images"
IMAGE_OPERATIONS = ("image.prepare", "image.get", "image.list", "image.delete")
LABELS = "labels"
LABEL_OPERATIONS = ("labels.update",)
OPERATION_GROUPS = {
    DIRECTORIES: DIRECTORY_OPERATIONS,
    IMAGES: IMAGE_OPERATIONS,
    LABELS: LABEL_OPERATIONS,
}
# Claims that change how the `images` tests run, or that add one test to the section.
OCI_LAYOUT = "image.prepare.oci_layout"
# A test of a claimed section that runs only when the class also lists this operation.
CLAIMED_TESTS = {"images.v1.cost": "image.cost"}


# What a run says when discovery cannot be read for one of these reasons: nothing else could run.
CANNOT_RUN = {
    "unavailable": "the provider could not be reached (unavailable): check its base URL or "
    "endpoint, and that the service is running",
    "timeout": "the provider did not answer in time (timeout): check its base URL or endpoint",
    "unauthenticated": "the provider refused the credential (unauthenticated): check the value "
    "that each --credential names",
    "forbidden": "the provider refused the credential (forbidden): check the value that each "
    "--credential names, and what its account may do",
}


class CannotRun(ValueError):
    """The run cannot start; the message is one plain line for a person."""


@dataclass
class TestOptions:
    """What a run may be told. `tests` are test ids or prefixes; empty selects the default set."""

    __test__ = False  # not a pytest class, despite the name

    reachable_url: str = "https://example.com"
    tests: Sequence[str] = ()
    quick: bool = False
    fixtures: Mapping[str, object] = field(default_factory=dict)
    new_client: Callable[[], Provider] | None = None
    """Makes a fresh client of the same provider, which `processes.reattach` reads through."""
    two_instances: bool = False
    """Answer the run's calls from two provider objects in turn (needs `new_client`), so an adapter
    that keeps per-sandbox state in its object fails: a later call lands on another object in
    production."""
    sandbox_class: str | None = None
    """Pins every test to this class (and to what it claims); None runs each test on a class that
    claims what the test proves."""


class Report(dict[str, Any]):
    """The report document, plus what a command prints about the run."""

    lines: list[str]
    """`<test id> <status>`, then `operation <name> <status>` and `section <name> <status>`."""
    all_passed: bool
    """Whether every selected test passed."""


def _variants(gates: Mapping[str, object] | None, gate: str) -> list[Mapping[str, object]]:
    value = (gates or {}).get(gate)
    if value is None:
        return []
    items = value if isinstance(value, list) else [value]
    return [item for item in items if isinstance(item, Mapping)]


def claimed_gates(discovery: Discovery) -> dict[str, list[Mapping[str, object]]]:
    """Each optional section that some class of the discovery document claims, with its variants."""
    found: dict[str, list[Mapping[str, object]]] = {}
    for item in discovery.classes:
        for gate in item.gates or {}:
            found.setdefault(gate, []).extend(_variants(item.gates, gate))
    return found


def claimed_operations(discovery: Discovery) -> set[str]:
    """The operations that some class lists in `operations`."""
    return {name for item in discovery.classes for name in item.operations}


def claimed_sections(discovery: Discovery | None) -> list[str]:
    """The sections whose tests a run includes: the claimed gates, and `directories`, `images` and
    `labels` when some class lists all the operations of that group."""
    if discovery is None:
        return []
    found = list(claimed_gates(discovery))
    listed = claimed_operations(discovery)
    found += [section for section, names in OPERATION_GROUPS.items() if set(names) <= listed]
    return found


def unsupported_operations(discovery: Discovery) -> dict[str, str]:
    """The optional operations that discovery does not claim, each with a fixed reason."""
    gates = claimed_gates(discovery)
    facts = {
        key for item in discovery.classes for key, value in item.resources.items() if value is True
    }
    listed = claimed_operations(discovery)
    missing: dict[str, str] = {}
    for operation, (kind, key) in OPERATION_CLAIMS.items():
        if kind == "gate":
            claimed = key in gates
        elif kind == "fact":
            claimed = key in facts
        elif kind == "operations":
            claimed = key in listed
        elif kind == "knobs":
            gate, knobs = cast("tuple[str, tuple[str, ...]]", key)
            claimed = any(
                variant.get(knob) is True for variant in gates.get(gate, []) for knob in knobs
            )
        else:
            gate, knob = cast("tuple[str, str]", key)
            claimed = any(variant.get(knob) is True for variant in gates.get(gate, []))
        if not claimed:
            missing[operation] = SECTION_NOT_CLAIMED
    if snapshot_cost_unavailable(discovery):
        missing["snapshot.cost"] = SNAPSHOT_COST_NOT_CLAIMED
    return missing


def not_claimed_tests(discovery: Discovery | None, class_name: str | None = None) -> dict[str, str]:
    """The tests that a claim leaves out, each with its reason. A test runs in the class that
    `class_for_test` names (the baseline's class, `default` else the first, for a test that claims
    nothing), so `contract.lifetime_ends` is left out when that class states `router`."""
    if discovery is None:
        return {}
    name = class_name or default_class(discovery)
    chosen = next((item for item in discovery.classes if item.id == name), None)
    omitted: dict[str, str] = {}
    if chosen is not None:
        if chosen.lifetime_enforced_by == "router":
            omitted[LIFETIME_TEST] = LIFETIME_NOT_CLAIMED
        if chosen.resources.get("inbound_from_sandboxes") != "none":
            omitted[INBOUND_TEST] = INBOUND_NOT_STATED
        # The router rows (Provider API section 27) apply to a routed class; on one that is
        # not routed every one of them but `router.fields_refused_unrouted` is left out,
        # as that row is the refusal the unrouted class itself owes. On a routed class that
        # refusal is the row left out, the grant row goes when no grant section is claimed,
        # and the `default` rule needs the class under test to be `default`.
        if not chosen.routed:
            for test_id in ROUTED_ONLY_TESTS:
                omitted[test_id] = NOT_ROUTED
        else:
            omitted["router.fields_refused_unrouted"] = IS_ROUTED
            omitted["router.batch2_fields_refused_unrouted"] = IS_ROUTED
            omitted["router.image_fields_refused_unrouted"] = IS_ROUTED
            if not any(section in (chosen.gates or {}) for section in GRANT_SECTIONS):
                omitted["router.grant_unnamed_refused"] = NO_GRANT_SECTION
            if chosen.id != "default":
                omitted["router.default_linux"] = NOT_DEFAULT
        # The terminal-replay rows need the class they run on to claim `terminal` with
        # `replay: true` (a replay claim needs `reattach`, so `terminal.reattach` exists too).
        if not any(
            variant.get("replay") is True for variant in _variants(chosen.gates, "terminal")
        ):
            for test_id in REPLAY_TESTS:
                omitted[test_id] = REPLAY_NOT_CLAIMED
        variants = _variants(chosen.gates, "custom_images")

        def offers_oci(variant: Mapping[str, object]) -> bool:
            source = variant.get("source")
            return source == "oci" or (isinstance(source, list) and "oci" in source)

        direct = any(offers_oci(item) and item.get("prepared", False) is False for item in variants)
        prepared = any(offers_oci(item) and item.get("prepared") is True for item in variants)
        if direct and not prepared:
            # The core OCI check calls image.prepare. A direct-only class is exercised by
            # coverage.custom_images.direct.oci, which sends the reference straight to create.
            omitted["custom_images.oci"] = DIRECT_OCI_NOT_CLAIMED
    return omitted


# The steps that read a label back, by the kind of record whose labels they read. A provider whose
# class states `*_labels_kept_by: router` keeps no labels on that kind (rules
# `provider-api/image-labels-router-kept` and `provider-api/snapshot-labels-router-kept`), so the
# tester leaves out the label assertions and checks everything else.
LABEL_READS = {"image.state": "image", "snapshot.get": "snapshot"}
LABEL_LISTS = {"snapshot.list": "snapshot"}


def labels_kept(discovery: Discovery | None) -> dict[str, bool]:
    """Whether the provider keeps the labels of `image`s and `snapshot`s: false when any class
    states `router` for the kind (the field means the same for every class of a provider)."""
    classes = discovery.classes if discovery is not None else ()
    return {
        "image": not any(item.image_labels_kept_by == "router" for item in classes),
        "snapshot": not any(item.snapshot_labels_kept_by == "router" for item in classes),
    }


def _without_label_assertions(test: Test, kept: Mapping[str, bool]) -> Test:
    """`test` without what it asserts about labels of a kind the provider does not keep: the
    `labels` that a read expects back, and a snapshot list by labels alone (a list by
    `sandbox_id` stays, as does an image list, which the driver makes without the filter)."""
    steps: list[dict[str, Any]] = []
    for step in test.steps:
        operation = str(step.get("op"))
        kind = LABEL_READS.get(operation)
        if kind is not None and not kept[kind]:
            equals = dict(step.get("expect", {}).get("equals", {}))
            if "labels" in equals:
                del equals["labels"]
                expect = {**step["expect"], "equals": equals}
                if not equals:
                    del expect["equals"]
                step = {**step, "expect": expect}
        kind = LABEL_LISTS.get(operation)
        if kind is not None and not kept[kind]:
            given = step.get("in", {})
            if "labels" in given and "sandbox_id" not in given:
                continue
        steps.append(step)
    return dataclasses.replace(test, steps=tuple(steps))


def snapshot_cost_unavailable(discovery: Discovery | None) -> bool:
    """Whether some class states `snapshot_cost: unavailable`: the provider cannot report what a
    snapshot costs, so `snapshot.cost` answers `unsupported` and its test is left out."""
    return discovery is not None and any(
        item.snapshot_cost == "unavailable" for item in discovery.classes
    )


def image_delete_blocked(discovery: Discovery | None) -> bool:
    """Whether some class states `image_delete_in_use: conflict`: a delete of an image waits for
    the sandboxes made from it."""
    return discovery is not None and any(
        item.image_delete_in_use == "conflict" for item in discovery.classes
    )


def _destroy_before_image_delete(test: Test) -> Test:
    """`test` with each sandbox that it created destroyed before its image is deleted: the
    provider cannot delete an image that a sandbox still runs from (rule
    `provider-api/image-delete-in-use`). A sandbox is destroyed once."""
    steps: list[dict[str, Any]] = []
    boxes: list[str] = []
    for step in test.steps:
        if step.get("op") == "create" and "as" in step:
            boxes.append(str(step["as"]))
        if step.get("op") == "image.delete":
            steps.extend({"op": "destroy", "target": box} for box in boxes)
            boxes = []
        steps.append(step)
    return dataclasses.replace(test, steps=tuple(steps))


def cost_offered(discovery: Discovery | None) -> bool:
    """Whether discovery states `cost_final_within_seconds`, which is how a provider offers cost."""
    return discovery is not None and discovery.limits.cost_final_within_seconds is not None


def cost_batch_offered(discovery: Discovery | None) -> bool:
    """Whether discovery states `cost_batch_max`, which is how a provider offers `cost.batch`."""
    return discovery is not None and discovery.limits.cost_batch_max is not None


def cost_required(discovery: Discovery | None) -> bool:
    """Whether discovery states a `spec_version` of 1.1 or later, which requires `cost` (contract
    sections 10 and 13). A version that does not parse is held to the newest rules."""
    if discovery is None:
        return False
    try:
        return int(discovery.spec_version.split(".", 1)[1]) >= 1
    except (IndexError, ValueError):
        return True


def images_required(discovery: Discovery | None) -> bool:
    """Whether discovery states a `spec_version` of 1.2 or later, which requires prepared images on
    every Linux class (contract sections 13 and 19). A version that does not parse is held to the
    newest rules."""
    if discovery is None:
        return False
    try:
        return int(discovery.spec_version.split(".", 1)[1]) >= 2
    except (IndexError, ValueError):
        return True


def images_missing(discovery: Discovery | None) -> tuple[str, ...]:
    """What each Linux class of a provider that must offer prepared images lacks, one entry per
    class: `<class>: <what>`. Empty when nothing is required or nothing is missing."""
    if discovery is None or not images_required(discovery):
        return ()
    missing: list[str] = []
    for item in discovery.classes:
        if getattr(item, "os", None) not in (None, "linux"):
            continue
        lacks = [name for name in IMAGE_OPERATIONS if name not in item.operations]
        variants = (item.gates or {}).get("custom_images")
        if not any(
            isinstance(variant, Mapping)
            and variant.get("source") == "oci"
            and variant.get("prepared") is True
            for variant in (variants if isinstance(variants, list) else ())
        ):
            lacks.append("custom_images {source: oci, prepared: true}")
        if discovery.limits.image_context_bytes is None:
            lacks.append("limits.image_context_bytes")
        if lacks:
            missing.append(f"{item.id}: {', '.join(lacks)}")
    return tuple(missing)


def images_status(discovery: Discovery | None, results: Sequence[Mapping[str, Any]]) -> str | None:
    """The `operation images` verdict of a provider that must offer prepared images: `differs`
    when a Linux class does not claim them, else the worst of the rows that prove them (`not_run`
    when none ran). None for a provider of an earlier minor, which may leave them out."""
    if not images_required(discovery):
        return None
    if images_missing(discovery):
        return "differs"
    rows = [
        str(row["result"])
        for row in results
        if str(row["id"]) in IMAGE_FLOOR_TESTS and _applies(row)
    ]
    return _worst(rows) if rows else "not_run"


_UNRESOLVED = object()


def _resolved(test: Test, value: object, fixtures: Mapping[str, object]) -> object:
    """A proof's value with its `$runner.<name>` parts read from the run's fixtures and the values
    the run derives from them; `_UNRESOLVED` when one cannot be read (the claim is then not met)."""
    if isinstance(value, str) and value.startswith("$runner."):
        try:
            known = {**fixtures, **proof_fixtures(test, fixtures)}
        except NotRun:
            return _UNRESOLVED
        return known.get(value.removeprefix("$runner."), _UNRESOLVED)
    if isinstance(value, dict):
        parts = {key: _resolved(test, item, fixtures) for key, item in value.items()}
        return _UNRESOLVED if _UNRESOLVED in parts.values() else parts
    return value


def _implied(test: Test, knob: str, allowed: tuple[str, ...]) -> str | None:
    """The preview `knob` value that the test's own create step asks for, when it names one."""
    for step in test.steps:
        if step.get("op") != "create":
            continue
        requirements = (step.get("in") or {}).get("requirements")
        previews = requirements.get("previews") if isinstance(requirements, dict) else None
        value = previews.get(knob) if isinstance(previews, dict) else None
        if value in allowed:
            return str(value)
    return None


def _floor(value: object) -> int | float | None:
    """The number a count claim promises: itself, or the `at_least` of `{at_least: N}`."""
    if isinstance(value, dict) and set(value) == {"at_least"}:
        value = value["at_least"]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def _reaches(claimed: object, wanted: object) -> bool:
    """Whether a claimed count meets a test's `{at_least: N}`: a number or `{at_least: M}` with
    M of N or more (a provider that claims four ports meets a test that needs two)."""
    if not (isinstance(wanted, dict) and set(wanted) == {"at_least"}):
        return False
    have, need = _floor(claimed), _floor(wanted)
    return have is not None and need is not None and have >= need


def _consistent(
    test: Test,
    gates: Mapping[str, list[Mapping[str, object]]],
    fixtures: Mapping[str, object] | None = None,
) -> bool:
    """A test of a section variant runs only when one claimed variant has every knob value that the
    test proves for that section (and, for previews, the access its sandbox asks for)."""
    known = fixtures or {}
    knobs: dict[str, list[tuple[str, object, bool]]] = {}
    for proof in test.proves:
        if "gate" not in proof:
            continue
        gate = str(proof["gate"])
        if gate not in gates:
            return False
        if "knob" in proof:
            # A count that the test names itself (`{at_least: 2}`) is a floor that a larger claim
            # meets; one that its fixtures set (`{at_least: $runner.max_allow_count}`) is what the
            # fixtures prove, so the claim must equal it.
            fixed = "$runner" not in repr(proof["value"])
            knobs.setdefault(gate, []).append(
                (str(proof["knob"]), _resolved(test, proof["value"], known), fixed)
            )
    access = _implied(test, "access", ("public", "private"))
    credential = _implied(test, "credential", ("link", "header"))

    def holds(
        gate: str, variant: Mapping[str, object], knob: str, value: object, fixed: bool
    ) -> bool:
        default = False if gate == "custom_images" and knob == "prepared" else None
        claimed = variant.get(knob, default)
        if value is _UNRESOLVED:
            return False
        return (
            claimed == value
            or (isinstance(claimed, list) and value in claimed)
            or (fixed and _reaches(claimed, value))
        )

    def listed_or_open(variant: Mapping[str, object], knob: str, wanted: str | None) -> bool:
        listed = variant.get(knob)
        return (
            wanted is None
            or listed is None
            or listed == wanted
            or (isinstance(listed, list) and wanted in listed)
        )

    def offers(variant: Mapping[str, object]) -> bool:
        return listed_or_open(variant, "access", access) and listed_or_open(
            variant, "credential", credential
        )

    if (access or credential) and "previews" in gates and "previews" not in knobs:
        # A test that proves no preview knob still needs a variant for the link it asks for.
        knobs["previews"] = []
    return all(
        any(
            all(holds(gate, variant, knob, value, fixed) for knob, value, fixed in wanted)
            and (gate != "previews" or offers(variant))
            for variant in gates[gate]
        )
        for gate, wanted in knobs.items()
    )


def _alone(discovery: Discovery, item: SandboxClass) -> Discovery:
    return dataclasses.replace(discovery, classes=[item])


def _gates_needed(test: Test, discovery: Discovery) -> set[str]:
    """The gates a test needs its class to claim: those it proves, and its own section's."""
    head = test.id.split(".", 1)[0]
    needed = {str(proof["gate"]) for proof in test.proves if "gate" in proof}
    if head in claimed_gates(discovery):
        needed.add(head)
    return needed


def _claims(
    discovery: Discovery,
    item: SandboxClass,
    test: Test,
    fixtures: Mapping[str, object] | None = None,
) -> bool:
    """Whether this one class claims what the test needs: its gates and knob values, the
    operations (or group of operations) that turn its section on."""
    own = _alone(discovery, item)
    gates = claimed_gates(own)
    if not _gates_needed(test, discovery) <= set(gates) or not _consistent(test, gates, fixtures):
        return False
    group = OPERATION_GROUPS.get(test.id.split(".", 1)[0])
    if group is not None and not set(group) <= set(item.operations):
        return False
    return test.id not in OPERATION_CLAIMS or test.id not in unsupported_operations(own)


def _needs_a_claim(test: Test, discovery: Discovery) -> bool:
    head = test.id.split(".", 1)[0]
    return bool(
        _gates_needed(test, discovery) or head in OPERATION_GROUPS or test.id in OPERATION_CLAIMS
    )


def snapshot_keeps(item: SandboxClass) -> str | None:
    """What a snapshot of this class keeps, for the tests that take one without naming a variant:
    `files_only` when the class's `snapshots` variants list it, else the first value they list."""
    listed: list[str] = []
    for variant in _variants(item.gates, "snapshots"):
        value = variant.get("keeps")
        listed += (
            [str(v) for v in value] if isinstance(value, list) else [str(value)] if value else []
        )
    if "files_only" in listed or not listed:
        return None  # the test's own default is files_only
    return listed[0]


def default_class(discovery: Discovery) -> str:
    """The class that the baseline runs on: `default`, else the first class."""
    names = [item.id for item in discovery.classes]
    return "default" if "default" in names else names[0]


def class_for_test(
    test: Test, discovery: Discovery, fixtures: Mapping[str, object] | None = None
) -> str:
    """The class that runs a test: the default class when the test claims nothing, else the first
    class in discovery order that claims what it needs (the default class when none does alone).

    A `router.` row runs on the class kind it checks: `router.fields_refused_unrouted` on the
    first class that is not routed, `router.default_linux` on the baseline's class, and every
    other router row on the first routed class. When no class of that kind exists the row lands
    on the baseline's class, where `not_claimed` leaves it out."""
    if test.id in ("router.fields_refused_unrouted", "router.image_fields_refused_unrouted"):
        unrouted = next((item.id for item in discovery.classes if not item.routed), None)
        return unrouted or default_class(discovery)
    if test.id.startswith("router.") and test.id != "router.default_linux":
        routed = next((item.id for item in discovery.classes if item.routed), None)
        return routed or default_class(discovery)
    if _needs_a_claim(test, discovery):
        for item in discovery.classes:
            if _claims(discovery, item, test, fixtures):
                return item.id
    return default_class(discovery)


def _pinned(discovery: Discovery, name: str) -> Discovery:
    for item in discovery.classes:
        if item.id == name:
            return _alone(discovery, item)
    known = ", ".join(item.id for item in discovery.classes)
    raise CannotRun(f"the provider has no class {name!r} (its classes: {known})")


def shared_suite() -> Suite:
    """Every shared test: `suite.yaml` and `coverage.yaml`, under the digest that covers both."""
    core = read_suite()
    coverage = read_suite(suite_path().with_name("coverage.yaml"))
    known = {test.id for test in core.tests}
    extra = tuple(test for test in coverage.tests if test.id not in known)
    return Suite(coverage.digest, core.tests + extra, coverage.baseline_ids)


def _section(test: Test) -> str:
    """The section a test belongs to: `coverage.<section>.<name>` rows belong to their section, so a
    row for a knob value that the class does not claim stays out of an explicit selection."""
    head, _, rest = test.id.partition(".")
    return rest.partition(".")[0] if head == "coverage" else head


def _claimed_section(test: Test, gates: Mapping[str, object]) -> bool:
    """Whether the class claims the section of `test` or a gate that it proves, so that an explicit
    selection leaves the test out when the claim lacks a knob value that it proves."""
    return _section(test) in gates or any(proof.get("gate") in gates for proof in test.proves)


def _coverage_only(test: Test, sections: set[str], heads: set[str]) -> bool:
    """Whether `test` is a `coverage.<section>.` row of a claimed section that no other test
    covers: a gate with only coverage rows (`tcp_ports`, `desktop`, `docker`) would otherwise
    report its section `not_run` with no test selected."""
    section = _section(test)
    return test.id.startswith("coverage.") and section in sections and section not in heads


def select_tests(suite: Suite, discovery: Discovery | None, options: TestOptions) -> Suite:
    """The baseline tests, every `contract.` test, and the tests of each claimed section."""
    gates = claimed_gates(discovery) if discovery is not None else {}
    sections = set(claimed_sections(discovery))
    unsupported = unsupported_operations(discovery) if discovery is not None else {}
    chosen: list[Test] = []
    heads = {test.id.split(".", 1)[0] for test in suite.tests}
    for test in suite.tests:
        head = test.id.split(".", 1)[0]
        if options.tests:
            wanted = any(test.id.startswith(prefix) for prefix in options.tests) and (
                not _claimed_section(test, gates) or _consistent(test, gates, options.fixtures)
            )
        elif test.id in OPERATION_CLAIMS:
            # A test named for an operation that a claim turns on runs only when it is claimed.
            wanted = discovery is not None and test.id not in unsupported
        elif test.id == INBOUND_TEST:
            # No section claims this fact; the row runs whenever a class states `none`.
            wanted = discovery is not None and any(
                item.resources.get("inbound_from_sandboxes") == "none" for item in discovery.classes
            )
        elif head in {"baseline", "contract", "router"}:
            wanted = True
        else:
            # A direct OCI variant needs its own check even though custom_images also has
            # a core check, which exercises an image prepared before create.
            eligible = (
                head in sections
                or _coverage_only(test, sections, heads)
                or test.id == "coverage.custom_images.direct.oci"
            )
            wanted = eligible and _consistent(test, gates, options.fixtures)
        if wanted and test.id in CLAIMED_TESTS and discovery is not None:
            # Left out unless the class lists its operation; a test named by its whole id stays.
            wanted = CLAIMED_TESTS[test.id] not in unsupported or test.id in options.tests
        if (
            wanted
            and not options.tests
            and discovery is not None
            and not cost_offered(discovery)
            and not cost_required(discovery)
        ):
            wanted = not test.id.startswith(COST_TESTS)
        if (
            wanted
            and not options.tests
            and test.id == COST_BATCH_TEST
            and discovery is not None
            and not cost_batch_offered(discovery)
        ):
            wanted = False
        if wanted and not options.tests and snapshot_cost_unavailable(discovery):
            wanted = test.id != SNAPSHOT_COST_TEST
        if wanted and not options.tests and discovery is not None:
            if "cost.capture" in claimed_operations(discovery):
                wanted = test.id not in CAPTURE_EXEMPT
        if wanted and not (options.quick and test.id in QUICK_SKIPS):
            chosen.append(test)
    if not chosen:
        raise ValueError("no shared tests match the selection")
    return Suite(suite.digest, rows_as_run(chosen, discovery), suite.baseline_ids)


def rows_as_run(tests: Sequence[Test], discovery: Discovery | None) -> tuple[Test, ...]:
    """The rows as the tester runs them against a provider that states `discovery`.

    This is the ONE place a row is rewritten for a provider before it runs and is digested: a
    provider whose images cannot be deleted while a sandbox runs from them has each sandbox of a
    row destroyed before its image delete, and one whose router keeps labels has the label
    assertions of that kind left out. The report records the digest of THESE rows, so whoever
    judges a report (Cloud's facts, the adapter kit) must digest these rows too, never the plain
    suite's, or every rewritten row reads stale on every rerun. A provider that states nothing
    that rewrites gets its rows back unchanged."""
    rows = tuple(tests)
    if image_delete_blocked(discovery):
        rows = tuple(_destroy_before_image_delete(test) for test in rows)
    kept = labels_kept(discovery)
    if not all(kept.values()):
        rows = tuple(_without_label_assertions(test, kept) for test in rows)
    return rows


def run_discovery(discovery: Discovery, sandbox_class: str | None) -> Discovery:
    """The discovery the tester runs against: one class's when a run is pinned to it (the report
    then names its `class`), else the whole provider's. A class the provider lacks is the whole."""
    if sandbox_class is None:
        return discovery
    for item in discovery.classes:
        if item.id == sandbox_class:
            return _alone(discovery, item)
    return discovery


def _applies(row: Mapping[str, Any]) -> bool:
    """Whether a test result counts: a `not_run` with a reason from `NOT_APPLICABLE` does not."""
    return not (row["result"] == "not_run" and row.get("reason") in NOT_APPLICABLE)


def _shown(row: Mapping[str, Any]) -> str:
    """The status a summary line prints: a test that a claim leaves out reads `not_claimed`."""
    return (
        "not_claimed"
        if row.get("reason")
        in {
            LIFETIME_NOT_CLAIMED,
            DIRECT_OCI_NOT_CLAIMED,
            SECTION_NOT_CLAIMED,
            SNAPSHOT_COST_NOT_CLAIMED,
            "discovery does not claim the directory operations",
            REPLAY_NOT_CLAIMED,
            NOT_ROUTED,
            IS_ROUTED,
            NO_GRANT_SECTION,
            NOT_DEFAULT,
        }
        else str(row["result"])
    )


def _worst(statuses: Sequence[str]) -> str:
    return next((status for status in SEVERITY if status in statuses), "not_run")


def _source_revision() -> str:
    """The commit of a clean spec checkout, or the development marker when there is none."""
    try:
        return revision(suite_path().parents[1])
    except (ValueError, subprocess.CalledProcessError, OSError):
        return DEVELOPMENT_REVISION


def _subject_discovery(provider: Provider, live: Discovery | None) -> Discovery | None:
    """The discovery a report is bound to: the provider's static discovery where it states one,
    else the live document."""
    try:
        return type(provider).static_discovery()
    except NotImplementedError:
        return live


def _probe_cost(driver: ProviderDriver, discovery: Discovery | None) -> str:
    """Create a sandbox, read its cost, destroy it: the one operation no baseline test uses. A
    1.0 provider that does not offer cost has `unsupported`; one that states 1.1 or later
    `differs`, because 1.1 requires it."""
    if discovery is not None and not cost_offered(discovery):
        return "differs" if cost_required(discovery) else "unsupported"
    created = None
    try:
        created = driver.wait(
            driver.api.create(
                CreateRequest(
                    sandbox_class=driver.sandbox_class, labels={"sps.test.run": driver.run_id}
                ),
                idempotency_key=str(uuid4()),
            )
        )
        driver.wait(driver.api.cost(created.id))
        return "passed"
    except Exception:  # pylint: disable=broad-exception-caught
        return "error"
    finally:
        if created is not None:
            driver.sweep_run()


def _summary(
    results: Sequence[Mapping[str, Any]],
    discovery_status: str,
    cost_status: str,
    gates: Mapping[str, object],
    images: str | None = None,
) -> list[str]:
    lines = [f"{row['id']} {_shown(row)}" for row in results]
    by_operation: dict[str, list[str]] = {name: [] for name in OPERATIONS}
    by_section: dict[str, list[str]] = {name: [] for name in sorted(gates)}
    for row in results:
        head = TEST_SECTION.get(str(row["id"])) or str(row["id"]).split(".", 1)[0]
        if head in by_section and _applies(row):
            by_section[head].append(str(row["result"]))
        if head != "baseline":
            continue
        for step in row["steps"]:
            operation = STEP_OPERATION.get(str(step.get("operation")))
            if operation is not None:
                by_operation[operation].append(str(row["result"]))
    by_operation["discovery"].append(discovery_status)
    by_operation["cost"].append(cost_status)
    by_operation["cost"] += [
        str(row["result"]) for row in results if str(row["id"]).startswith("contract.cost")
    ]
    lines += [f"operation {name} {_worst(by_operation[name])}" for name in OPERATIONS]
    if images is not None:
        lines.append(f"operation images {images}")
    lines += [f"section {name} {_worst(by_section[name])}" for name in by_section]
    return lines


def _class_line(name: str, results: Sequence[Mapping[str, Any]]) -> str:
    own = [str(row["result"]) for row in results if row["class"] == name and _applies(row)]
    return f"class {name} {_worst(own)}"


def _run_by_class(
    driver: RouterDriver,
    suite: Suite,
    discovery: Discovery | None,
    fixtures: dict[str, object],
) -> tuple[list[dict[str, object]], list[str]]:
    """Run each test on its class, one run of the runner per class, and label every result with
    the class that ran it. Results come back in the suite's order, the classes in order of use."""
    if discovery is None:
        results = run_suite(driver, suite, fixtures)
        for row in results:
            row["class"] = driver.sandbox_class
        return results, [driver.sandbox_class]
    groups: dict[str, list[Test]] = {}
    for test in suite.tests:
        groups.setdefault(class_for_test(test, discovery, fixtures), []).append(test)
    by_id: dict[str, dict[str, object]] = {}
    for name, tests in groups.items():
        driver.sandbox_class = name
        driver.not_claimed = not_claimed_tests(discovery, name)
        item = next(item for item in discovery.classes if item.id == name)
        driver.class_resources = item.resources
        driver.class_gates = item.gates or {}
        driver.class_prices = item.prices
        driver.class_images = item.images
        keeps = snapshot_keeps(item)
        own = {**fixtures, "snapshot_keeps": keeps} if keeps else fixtures
        for row in run_suite(driver, Suite(suite.digest, tuple(tests), suite.baseline_ids), own):
            row["class"] = name
            by_id[str(row["id"])] = row
    return [by_id[test.id] for test in suite.tests], list(groups)


def run_tests(provider: Provider, options: TestOptions | None = None) -> Report:
    """Run the tests against `provider` and return the report. The sandboxes it creates are
    labelled `sps.test.run=<run id>`, and every one is deleted before this returns."""
    options = options or TestOptions()
    subject = provider
    if options.two_instances:
        if options.new_client is None:
            raise CannotRun("two provider objects need a way to make a second one (new_client)")
        provider = two_instances(provider, options.new_client())
    # The run id the report records and every cleanup sweep lists by (`SPS_RUN_ID` when set): a
    # driver left to pick its own labelled each sandbox with a random id no sweep could find.
    driver = RouterDriver(provider, new_client=options.new_client, run=run_id())
    started = now()
    try:
        discovery: Discovery | None
        try:
            discovery = driver.wait(provider.discovery())
            discovery_status = "passed"
        except NativeFailure as error:
            if error.code in CANNOT_RUN:
                raise CannotRun(CANNOT_RUN[error.code]) from None
            discovery, discovery_status = None, "error"
        except Exception:  # pylint: disable=broad-exception-caught
            discovery, discovery_status = None, "error"
        if discovery is not None and options.sandbox_class is not None:
            discovery = _pinned(discovery, options.sandbox_class)
        if discovery is not None:
            driver.provider = discovery.provider.id
            driver.sandbox_class = default_class(discovery)
            missing = unsupported_operations(discovery)
            driver.unsupported = {
                **driver.unsupported,
                **{
                    name: why
                    for name, why in missing.items()
                    if name not in COMMAND_FALLBACK and name != BORROWED_PREPARE
                },
            }
            driver.command_fallback = set(COMMAND_FALLBACK) & set(missing)
            driver.prepare_unclaimed = missing.get(BORROWED_PREPARE)
            driver.oci_layout = OCI_LAYOUT in claimed_operations(discovery)
            driver.not_claimed = not_claimed_tests(discovery)
            kept = labels_kept(discovery)
            driver.image_labels_kept = kept["image"]
            driver.snapshot_labels_kept = kept["snapshot"]
        suite = select_tests(shared_suite(), discovery, options)
        # The 1 GiB transfer of `contract.files_1gib_roundtrip` is a requirement of the contract,
        # so a run allows it unless the caller says otherwise.
        fixtures = {
            "file_stream_large": True,
            **options.fixtures,
            "reachable_url": options.reachable_url,
        }
        results, used = _run_by_class(driver, suite, discovery, fixtures)
        # A row that met a declared absence — an optional operation or statement discovery does
        # not make — reads `not_run`, not `unsupported`: the provider was never asked, so the row
        # cannot apply to it and cannot fail it. An operation that IS claimed and still answers
        # `unsupported` keeps its row `unsupported`, which fails the run.
        absent = {SECTION_NOT_CLAIMED, SNAPSHOT_COST_NOT_CLAIMED} | set(driver.unsupported.values())
        for row in results:
            if row["result"] == "unsupported" and row.get("reason") in absent:
                row["result"] = "not_run"
                for step in cast("list[dict[str, object]]", row["steps"]):
                    if step.get("result") == "unsupported" and step.get("reason") in absent:
                        step["result"] = "not_run"
        if discovery is not None:
            driver.sandbox_class = default_class(discovery)
        cost_status = _probe_cost(driver, discovery)
        if cost_status == "passed" and not any(
            str(row["id"]).startswith("contract.cost") for row in results
        ):
            cost_status = "not_run"  # the read worked, but no test checked the cost
        leftovers = driver.sweep_run()
        if leftovers and results:
            cast("list[Any]", results[-1].setdefault("cleanup", [])).extend(leftovers)
        document = Report(
            report(
                driver,
                suite,
                results,
                spec_revision=_source_revision(),
                started_at=started,
                discovery=_subject_discovery(subject, discovery),
            )
        )
        if options.sandbox_class is not None:
            # A run pinned to one class says so, as a report of a native driver does: a declaration
            # that names its class accepts only a report of that class as evidence.
            document["class"] = options.sandbox_class
        sections: dict[str, list[str]] = {name: [] for name in claimed_sections(discovery)}
        images = images_status(discovery, results)
        document.lines = _summary(results, discovery_status, cost_status, sections, images)
        document.lines += [f"images missing {entry}" for entry in images_missing(discovery)]
        if len(used) > 1 or options.sandbox_class is not None:
            document.lines += [_class_line(name, results) for name in used]
        document.all_passed = (
            discovery_status == "passed"
            and cost_status in ("passed", "unsupported", "not_run")
            and images in (None, "passed", "not_run")
            and document["clean"] is True
            and all(row["result"] == "passed" for row in results if _applies(row))
        )
        return document
    finally:
        driver.close()
