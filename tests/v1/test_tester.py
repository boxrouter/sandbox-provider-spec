# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The tester: the Driver over a `Provider`, test selection, the report and the `test` command.

These tests run the shared suite's own baseline tests against a provider that executes commands
in a local subprocess, so they need no Docker and no network.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import contextlib
import dataclasses
import fcntl
import itertools
import json
import os
import re
import shutil
import stat
import tempfile
from collections.abc import AsyncIterable, AsyncIterator, Awaitable, Callable, Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, ClassVar, TypeVar

import httpx
import jsonschema
import pytest

from sandbox_provider_spec import cli, cost_checks
from sandbox_provider_spec import run_id as run_id_module
from sandbox_provider_spec.cli import main
from sandbox_provider_spec.driver import NativeFailure, NotRun, Unsupported, resource
from sandbox_provider_spec.v1 import (
    Cost,
    CostLine,
    CreateRequest,
    CredentialField,
    DestroyResult,
    DirectoryEntry,
    DirectoryPage,
    Discovery,
    FileInfo,
    FileStream,
    OutputChunk,
    OutputPage,
    PathInfo,
    Process,
    ProcessStartRequest,
    Provider,
    RunRequest,
    RunResult,
    Sandbox,
    SandboxPage,
    Snapshot,
    SnapshotDeleteResult,
    SnapshotPage,
    SnapshotRequest,
    SpsError,
    from_json,
    to_json,
)
from sandbox_provider_spec.v1 import suite_driver_cleanup as suite_driver_cleanup_module
from sandbox_provider_spec.v1 import tester as tester_module
from sandbox_provider_spec.v1.http_client import HttpProvider
from sandbox_provider_spec.v1.server import create_app
from sandbox_provider_spec.v1.suite_driver import (
    NO_STATIC_DISCOVERY,
    RUN_LABEL,
    ProviderDriver,
)
from sandbox_provider_spec.v1.tester import (
    COST_TESTS,
    QUICK_SKIPS,
    Report,
    TestOptions,
    claimed_gates,
    cost_required,
    run_tests,
    select_tests,
    shared_suite,
    unsupported_operations,
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "spec" / "provider-api-1.0-examples"
T = TypeVar("T")
MIB = 1024 * 1024

# Baseline tests that need only commands: no files outside the test's own directory, no network.
COMMAND_TESTS = (
    "baseline.create_env",
    "baseline.get",
    "baseline.list",
    "baseline.destroy",
    "baseline.run_output",
    "baseline.run_exit_code",
    "baseline.run_separate_streams",
    "baseline.run_env",
)


def example(cls: type[T]) -> T:
    return from_json(cls, json.loads((EXAMPLES / f"{cls.__name__}.json").read_text("utf-8")))


class LocalProvider(Provider, manifest=False):
    """Runs each command as a local subprocess. A sandbox is only a record."""

    provider_id = "local"
    name = "Local"
    spec_version = "1.0"
    credential_fields: ClassVar[tuple[CredentialField, ...]] = (CredentialField("api_key"),)

    def __init__(self, credentials: Mapping[str, str] | None = None) -> None:
        super().__init__(credentials or {"api_key": "k"})
        self.boxes: dict[str, Sandbox] = {}
        self.counter = itertools.count(1)
        self.created_labels: list[Mapping[str, str]] = []
        self.environment: dict[str, str] = {}
        self.processes: dict[str, Any] = {}
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True

    async def discovery(self) -> Discovery:
        return example(Discovery)

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        self.created_labels.append(dict(request.labels))
        box = dataclasses.replace(
            example(Sandbox),
            id=f"box-{next(self.counter)}",
            state="running",
            labels=dict(request.labels),
        )
        self.boxes[box.id] = box
        self.environment = dict(request.env)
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

    async def destroy(self, sandbox_id: str) -> DestroyResult:  # type: ignore[override]  # pylint: disable=arguments-differ
        box = await self.get(sandbox_id)
        self.boxes[sandbox_id] = dataclasses.replace(box, state="destroyed")
        return DestroyResult(sandbox_id=sandbox_id, state="destroyed")

    async def run(self, sandbox_id: str, request: RunRequest) -> RunResult:  # type: ignore[override]  # an older provider: no idempotency_key
        await self.get(sandbox_id)
        if request.output == "base64":
            # No example class lists `run.base64`; the operation answers `unsupported`.
            raise SpsError("unsupported", "base64 output is not claimed")
        process = await asyncio.create_subprocess_exec(
            *request.argv,
            cwd=request.cwd,
            env={**os.environ, **self.environment, **request.env},
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await process.communicate()
        return RunResult(exit_code=process.returncode, stdout=out.decode(), stderr=err.decode())

    async def files_read(self, sandbox_id: str, path: str) -> FileStream:
        await self.get(sandbox_id)
        try:
            data = Path(path).read_bytes()
        except FileNotFoundError:
            raise SpsError("not_found", "no such file") from None

        async def chunks() -> AsyncIterator[bytes]:
            for start in range(0, len(data), MIB):
                yield data[start : start + MIB]

        return FileStream(size=len(data), chunks=chunks())

    async def files_write(
        self,
        sandbox_id: str,
        path: str,
        data: AsyncIterable[bytes],
        *,
        size: int,
        user: str | None = None,
    ) -> FileInfo:
        await self.get(sandbox_id)
        written = 0
        with Path(path).open("wb") as handle:
            async for chunk in data:
                written += handle.write(chunk)
        return FileInfo(path=path, size=written)

    async def process_start(self, sandbox_id: str, request: ProcessStartRequest) -> Process:
        await self.get(sandbox_id)
        process = await asyncio.create_subprocess_exec(
            *request.argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        process_id = f"proc-{next(self.counter)}"
        self.processes[process_id] = process
        return Process(id=process_id, sandbox_id=sandbox_id, started_at=datetime.now(UTC))

    async def process_output(
        self, sandbox_id: str, process_id: str, *, cursor: str | None = None, wait_ms: int = 0
    ) -> OutputPage:
        """Output arrives once, when the process has exited; a later read finds it empty."""
        process = self.processes[process_id]
        try:
            out, err = await asyncio.wait_for(process.communicate(), max(wait_ms, 1) / 1000)
        except TimeoutError:
            return OutputPage([], "c", False, False, False, "running", None)
        chunks = [OutputChunk("stdout", out.decode()), OutputChunk("stderr", err.decode())]
        return OutputPage(
            [chunk for chunk in chunks if chunk.data],
            "c",
            False,
            True,
            True,
            "exited",
            process.returncode,
        )

    async def cost(self, sandbox_id: str, *, created_at: datetime | None = None) -> Cost:
        box = await self.get(sandbox_id)
        return dataclasses.replace(
            example(Cost),
            sandbox_id=sandbox_id,
            status="final" if box.state == "destroyed" else "accruing",
            as_of=datetime.now(UTC),
        )


class SnapshotProvider(LocalProvider, manifest=False):
    """Keeps snapshots as records; a restore is a create that names one."""

    def __init__(self) -> None:
        super().__init__()
        self.snapshots: dict[str, Snapshot] = {}
        self.deleted: set[str] = set()
        self.keys: dict[str, str] = {}
        self.restored_from: list[str | None] = []
        self.states: list[str] = ["saving", "ready"]
        self.expires_at: datetime | None = None

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        if request.snapshot is not None and request.snapshot not in self.snapshots:
            raise SpsError("not_found", "no such snapshot")
        self.restored_from.append(request.snapshot)
        return await super().create(request, idempotency_key=idempotency_key)

    async def snapshot_create(
        self, sandbox_id: str, request: SnapshotRequest, *, idempotency_key: str
    ) -> Snapshot:
        box = await self.get(sandbox_id)
        if idempotency_key in self.keys:
            return self.snapshots[self.keys[idempotency_key]]
        snapshot = dataclasses.replace(
            example(Snapshot),
            id=f"snap-{next(self.counter)}",
            sandbox_id=sandbox_id,
            sandbox_class=box.sandbox_class,
            state="saving",
            labels=dict(request.labels),
            expires_at=self.expires_at,
        )
        self.snapshots[snapshot.id] = snapshot
        self.keys[idempotency_key] = snapshot.id
        return snapshot

    async def snapshot_get(self, snapshot_id: str) -> Snapshot:
        if snapshot_id not in self.snapshots:
            raise SpsError("not_found", "no such snapshot")
        snapshot = self.snapshots[snapshot_id]
        if self.states:
            snapshot = dataclasses.replace(snapshot, state=self.states.pop(0))  # type: ignore[arg-type]
        return snapshot

    async def snapshot_list(
        self,
        *,
        labels: Mapping[str, str] | None = None,
        sandbox_id: str | None = None,
        cursor: str | None = None,
        limit: int = 100,
    ) -> SnapshotPage:
        found = [
            item
            for item in self.snapshots.values()
            if item.id not in self.deleted
            and (sandbox_id is None or item.sandbox_id == sandbox_id)
            and all(item.labels.get(key) == value for key, value in (labels or {}).items())
        ]
        return SnapshotPage(snapshots=found, next_cursor=None)

    async def snapshot_delete(self, snapshot_id: str) -> SnapshotDeleteResult:
        if snapshot_id not in self.snapshots:
            raise SpsError("not_found", "no such snapshot")
        self.deleted.add(snapshot_id)
        return SnapshotDeleteResult(snapshot_id, "deleted")

    async def snapshot_cost(self, snapshot_id: str) -> Cost:
        snapshot = await self.snapshot_get(snapshot_id)
        return dataclasses.replace(
            example(Cost),
            sandbox_id=snapshot.sandbox_id,
            snapshot_id=snapshot_id,
            lines=[CostLine("snapshot", Decimal("0.00390"), Decimal("1"), "gib_month")],
            as_of=datetime.now(UTC),
        )


@pytest.fixture(name="snapshot_driver")
def snapshot_driver_fixture() -> Any:
    driver = ProviderDriver(SnapshotProvider(), run="run-1")
    yield driver
    driver.close()


def test_snapshot_take_waits_for_ready_and_labels_the_snapshot(
    snapshot_driver: ProviderDriver,
) -> None:
    box = snapshot_driver.call("create", None, {})
    snap = snapshot_driver.call("snapshot.take", box, {"keeps": "files_only"})
    provider: Any = snapshot_driver.api
    assert provider.states == []  # it read the snapshot until it was ready
    stored = provider.snapshots[str(snap["identity"])]
    assert dict(stored.labels) == {RUN_LABEL: "run-1"}
    info = snapshot_driver.call("snapshot.get", snap, {})
    assert (info["labels"], info["sandbox_id"]) == ({}, box["identity"])


def test_snapshot_take_of_a_failed_snapshot_is_a_failure_and_is_cleaned_up(
    snapshot_driver: ProviderDriver,
) -> None:
    provider: Any = snapshot_driver.api
    provider.states = ["failed"]
    box = snapshot_driver.call("create", None, {})
    with pytest.raises(NativeFailure) as failure:
        snapshot_driver.call("snapshot.take", box, {})
    assert failure.value.code == "snapshot_failed"
    assert provider.deleted == set()
    snapshot_driver.sweep_run()
    assert len(provider.deleted) == 1


def test_snapshot_restore_creates_from_the_snapshot_in_its_class(
    snapshot_driver: ProviderDriver,
) -> None:
    box = snapshot_driver.call("create", None, {})
    snap = snapshot_driver.call("snapshot.take", box, {})
    again = snapshot_driver.call("snapshot.restore", snap, {"labels": {"k": "v"}})
    provider: Any = snapshot_driver.api
    assert provider.restored_from == [None, snap["identity"]]
    assert snapshot_driver.call("get", again, {"size": True})["size"] == {
        "cpu": 2,
        "memory_mib": 2048,
        "disk_mib": 20480,
    }
    assert snapshot_driver.call("get", again, {})["labels"] == {"k": "v"}
    for progress in ("snapshot.restore_begin", "snapshot.restore_wait"):
        with pytest.raises(NotRun, match="no progress handle"):
            snapshot_driver.call(progress, snap, {})
    snapshot_driver.release(resource(again))


def test_snapshot_delete_twice_and_unknown_ids(snapshot_driver: ProviderDriver) -> None:
    box = snapshot_driver.call("create", None, {})
    snap = snapshot_driver.call("snapshot.take", box, {})
    assert snapshot_driver.call("snapshot.delete", snap, {})["result"] == "deleted"
    assert snapshot_driver.call("snapshot.delete_again", snap, {}) == {
        "native_delete_attempted": True,
        "state": "deleted",
    }
    with pytest.raises(NativeFailure) as failure:
        snapshot_driver.call("snapshot.get", None, {"unknown": True})
    assert failure.value.code == "not_found"


def test_snapshot_create_keyed_owns_one_snapshot_however_often_a_key_returns_it(
    snapshot_driver: ProviderDriver,
) -> None:
    box = snapshot_driver.call("create", None, {})
    first = snapshot_driver.call("snapshot.create_keyed", box, {"idempotency_key": "k1"})
    second = snapshot_driver.call("snapshot.create_keyed", box, {"idempotency_key": "k1"})
    assert first == second
    other = snapshot_driver.call("snapshot.create_keyed", box, {"idempotency_key": "k2"})
    assert other != first
    assert len([r for r in snapshot_driver.resources if r.kind == "snapshot"]) == 2
    listed = snapshot_driver.call("snapshot.list", None, {"sandbox_id": box["identity"]})
    assert listed["count"] == 2


def test_snapshot_retention_is_not_run_without_an_expiry(snapshot_driver: ProviderDriver) -> None:
    provider: Any = snapshot_driver.api
    box = snapshot_driver.call("create", None, {})
    snap = snapshot_driver.call("snapshot.take", box, {})
    with pytest.raises(NotRun):
        snapshot_driver.call("snapshot.retention", snap, {})
    provider.snapshots[str(snap["identity"])] = dataclasses.replace(
        provider.snapshots[str(snap["identity"])],
        expires_at=provider.snapshots[str(snap["identity"])].created_at + timedelta(days=7),
    )
    assert snapshot_driver.call("snapshot.retention", snap, {}) == {"retention_seconds": 604800}


def test_snapshot_cost_checks_identities_and_items(snapshot_driver: ProviderDriver) -> None:
    box = snapshot_driver.call("create", None, {})
    snap = snapshot_driver.call("snapshot.take", box, {})
    assert snapshot_driver.call("snapshot.cost", snap, {}) == {
        "status": "final",
        "snapshot_matches": True,
        "sandbox_matches": True,
        "only_snapshot_lines": True,
    }


def test_the_sweep_deletes_the_runs_snapshots_and_a_provider_without_them_has_none(
    snapshot_driver: ProviderDriver, driver: ProviderDriver
) -> None:
    box = snapshot_driver.call("create", None, {})
    snapshot_driver.call("snapshot.take", box, {})
    results = snapshot_driver.sweep_run()
    assert {row["kind"] for row in results} == {"sandbox", "snapshot"}
    assert snapshot_driver.snapshot_leftovers() == []
    assert driver.snapshot_leftovers() == []  # LocalProvider has no snapshots: nothing to sweep


def test_every_snapshot_operation_needs_the_snapshots_gate() -> None:
    missing = unsupported_operations(example(Discovery))
    wanted = {
        "snapshot.create",
        "snapshot.get",
        "snapshot.list",
        "snapshot.delete",
        "snapshot.cost",
    }
    assert wanted <= set(missing)
    claimed = unsupported_operations(with_gates({"snapshots": {"keeps": "files_only"}}))
    assert not wanted & set(claimed)


def test_an_explicit_selection_still_drops_the_tests_of_a_knob_value_not_claimed() -> None:
    claimed = with_gates(
        {
            "snapshots": {
                "keeps": "files_only",
                "original_after": "briefly_paused",
                "deletable": True,
            }
        }
    )
    chosen = {
        test.id
        for test in select_tests(
            shared_suite(), claimed, TestOptions(tests=["snapshots."], quick=True)
        ).tests
    }
    assert "snapshots.keeps.files_only" in chosen
    assert "snapshots.original_after.briefly_paused" in chosen
    assert "snapshots.keeps.files_and_memory" not in chosen
    assert "snapshots.original_after.terminated" not in chosen
    assert "snapshots.deletable.false" not in chosen
    assert {test_id for test_id in chosen if test_id.startswith("snapshots.v1.")} == {
        "snapshots.v1.outlives_source",
        "snapshots.v1.completed_writes",
        "snapshots.v1.get_and_list",
        "snapshots.v1.idempotent_create",
        "snapshots.v1.restore_rules",
        "snapshots.v1.deleted_not_found",
    }  # `snapshots.v1.cost` waits for a final cost, which --quick leaves out


def test_cost_final_gives_the_created_sandbox_creation_time_as_the_hint(
    driver: ProviderDriver,
) -> None:
    """A provider that drops the record soon after a destroy needs the hint to tell an ended
    sandbox from one that never was (cloud#9848); the tester has the creation time to give."""
    seen: list[datetime | None] = []
    provider: Any = driver.api
    read: Callable[..., Awaitable[Cost]] = provider.cost

    async def cost(sandbox_id: str, *, created_at: datetime | None = None) -> Cost:
        seen.append(created_at)
        return await read(sandbox_id, created_at=created_at)

    provider.cost = cost
    made = driver.call("create", None, {})
    created = provider.boxes[str(made["identity"])].created_at
    driver.call("destroy", made, {})
    driver.call("cost.final", made, {"timeout_ms": 5000})
    assert seen and all(hint == created for hint in seen)
    assert len(seen) == 2  # the read until final, and the read again


@pytest.fixture(name="driver")
def driver_fixture() -> Any:
    driver = ProviderDriver(LocalProvider(), run="run-1")
    yield driver
    driver.close()


def with_gates(
    gates: Mapping[str, object], resources: Mapping[str, object] | None = None
) -> Discovery:
    discovery = example(Discovery)
    first = dataclasses.replace(
        discovery.classes[0],
        gates=dict(gates),
        resources={**discovery.classes[0].resources, **(resources or {})},
        operations=(),
    )
    return dataclasses.replace(discovery, classes=[first, *discovery.classes[1:]])


def test_driver_creates_labelled_sandboxes_and_destroys_them(driver: ProviderDriver) -> None:
    made = driver.call("create", None, {"environment": {"A": "b"}})
    assert driver.api.created_labels == [{RUN_LABEL: "run-1"}]  # type: ignore[attr-defined]
    assert driver.call("get", made, {}) == {"state": "active", "labels": {}}
    assert driver.call("list", None, {}) == {
        "sandboxes": [{"identity": made["identity"]}],
        "count": 1,
    }
    driver.call("destroy", made, {})
    assert driver.call("get", made, {})["state"] == "destroyed"
    assert driver.leftovers() == []
    driver.release(resource(made))  # already released: nothing is destroyed twice


class _Pausing(LocalProvider, manifest=False):
    """Pauses and resumes; `answers` says whether each returns the sandbox or nothing."""

    answers = True
    armed_short = 0

    async def pause(self, sandbox_id: str) -> Sandbox | None:
        box = dataclasses.replace(await self.get(sandbox_id), state="paused")
        self.boxes[sandbox_id] = box
        return box if self.answers else None

    async def resume(
        self, sandbox_id: str, *, lifetime_seconds: int | None = None
    ) -> Sandbox | None:
        box = dataclasses.replace(await self.get(sandbox_id), state="running")
        if lifetime_seconds is not None:
            # `armed_short` stands for a provider that arms less than it was asked for.
            seconds = lifetime_seconds - self.armed_short
            box = dataclasses.replace(box, ends_at=datetime.now(UTC) + timedelta(seconds=seconds))
        self.boxes[sandbox_id] = box
        return box if self.answers else None

    async def lifetime_extend(self, sandbox_id: str, seconds: int) -> Sandbox | None:
        ends = datetime(2026, 11, 22, 12, tzinfo=UTC) + timedelta(seconds=seconds)
        box = dataclasses.replace(await self.get(sandbox_id), ends_at=ends)
        self.boxes[sandbox_id] = box
        return box if self.answers else None


@pytest.mark.parametrize("answers", [True, False])
def test_pause_and_resume_may_return_nothing(answers: bool) -> None:
    provider = _Pausing()
    provider.answers = answers
    driver = ProviderDriver(provider, run="run-1")
    try:
        made = driver.call("create", None, {})
        paused = driver.call("pause", made, {})
        again = driver.call("resume", made, {})
        # Nothing returned observes no state; the resumed sandbox is still the one named.
        assert paused == ({"state": "paused"} if answers else {})
        assert again["identity"] == made["identity"]
        assert again.get("state") == ("active" if answers else None)
        assert driver.call("get", made, {})["state"] == "active"
        # An extension that returns nothing is read back with `get`: the same deadline either way.
        extended = driver.call("lifetime.extend", made, {"lifetime_seconds": 60})
        assert extended == {"ends_at": "2026-11-22T12:01:00Z"}
    finally:
        driver.close()


@pytest.mark.parametrize(
    ("answers", "short", "armed"), [(True, 0, True), (False, 0, True), (True, 30, False)]
)
def test_a_resume_with_a_lifetime_observes_whether_the_timer_was_armed(
    answers: bool, short: int, armed: bool
) -> None:
    """`resume.lifetime`: armed is the sandbox's end `lifetime_seconds` after the resume; a
    provider that returned nothing is read once."""
    provider = _Pausing()
    provider.answers, provider.armed_short = answers, short
    driver = ProviderDriver(provider, run="run-1")
    try:
        made = driver.call("create", None, {})
        driver.call("pause", made, {})
        again = driver.call("resume.lifetime", made, {"lifetime_seconds": 420})
        assert again["identity"] == made["identity"]
        assert (again["state"], again["armed"]) == ("active", armed)
    finally:
        driver.close()


def test_resume_lifetime_runs_only_where_a_class_lists_it() -> None:
    suite = shared_suite()
    assert "resume.lifetime" in unsupported_operations(with_gates({"pause_resume": {}}))
    plain = {
        test.id
        for test in select_tests(suite, with_gates({"pause_resume": {}}), TestOptions()).tests
    }
    assert "resume.lifetime" not in plain
    discovery = with_gates({"pause_resume": {}})
    first = dataclasses.replace(discovery.classes[0], operations=("resume.lifetime",))
    listed = dataclasses.replace(discovery, classes=[first, *discovery.classes[1:]])
    assert "resume.lifetime" not in unsupported_operations(listed)
    assert "resume.lifetime" in {
        test.id for test in select_tests(suite, listed, TestOptions()).tests
    }


def test_driver_runs_a_bash_script_as_argv(driver: ProviderDriver) -> None:
    made = driver.call("create", None, {})
    result = driver.call("run", made, {"bash_script": "printf out; printf err >&2; exit 3"})
    assert result == {"stdout": b"out", "stderr": b"err", "exit_code": 3, "timed_out": False}


def test_driver_maps_unsupported_and_other_errors(driver: ProviderDriver) -> None:
    made = driver.call("create", None, {})
    with pytest.raises(Unsupported):
        driver.call("pause", made, {})
    with pytest.raises(NotRun):
        driver.call("create", None, {"volumes": []})
    with pytest.raises(NativeFailure) as failure:
        driver.call("files.read_bytes", {"resource": made["resource"]}, {"path": "/nonexistent/x"})
    assert failure.value.code != "unsupported"  # a plain error is not an absence
    driver.call("destroy", made, {})
    assert driver.call("get", made, {})["state"] == "destroyed"


def test_driver_reports_an_sps_error_code(driver: ProviderDriver) -> None:
    async def refuse(*args: Any, **kwargs: Any) -> Any:
        raise SpsError("quota_exceeded", "account is full")

    driver.api.create = refuse  # type: ignore[method-assign]
    with pytest.raises(NativeFailure) as failure:
        driver.call("create", None, {})
    assert failure.value.code == "quota_exceeded"
    assert "account is full" not in str(failure.value)


def test_driver_streams_files_in_both_directions(driver: ProviderDriver, tmp_path: Path) -> None:
    made = driver.call("create", None, {})
    path = str(tmp_path / "big")
    chunks = (bytes([index]) * MIB for index in range(3))
    written = driver.call(
        "files.write_stream", made, {"path": path, "size": 3 * MIB, "chunks": chunks}
    )
    assert written == {"written_bytes": 3 * MIB}
    received = driver.call("files.read_stream", made, {"path": path})
    sizes = [len(chunk) for chunk in received["chunks"]]  # type: ignore[attr-defined]
    assert sum(sizes) == 3 * MIB
    assert max(sizes) <= MIB
    assert driver.call("files.exists", made, {"path": path}) == {"exists": True}
    assert driver.call("files.exists", made, {"path": path + "-no"}) == {"exists": False}


def test_driver_runs_a_background_process_to_its_exit(driver: ProviderDriver) -> None:
    made = driver.call("create", None, {})
    started = driver.call("process.start", made, {"bash_script": "printf hi; exit 5"})
    assert driver.call("process.wait", started, {"timeout_ms": 10000}) == {"exit_code": 5}
    assert driver.call("process.status", started, {}) == {"state": "exited", "exit_code": 5}
    assert driver.call("process.output", started, {}) == {"stdout": b"hi", "stderr": b""}
    again = driver.call("process.reattach", made, {"identity": started["identity"]})
    assert again["identity"] == started["identity"]  # reattach reads the same process anew


def test_unsupported_operations_follow_the_claims() -> None:
    assert set(unsupported_operations(with_gates({}))) >= {
        "files.link",
        "pause",
        "resume",
        "preview.link",
        "tcp.link",
        "lifetime.extend",
        "process.write_stdin",
        "process.cancel",
    }
    claimed = unsupported_operations(
        with_gates(
            {
                "pause_resume": [{"keeps": "files_only"}],
                "processes": [{"input": True, "cancel": False}],
                "file_links": [{"operations": ["read"]}],
            },
            {"extendable_lifetime": True},
        )
    )
    assert "pause" not in claimed
    assert "files.link" not in claimed
    assert "lifetime.extend" not in claimed
    assert "process.write_stdin" not in claimed
    assert "process.close_stdin" not in claimed
    assert "process.cancel" in claimed
    assert "preview.link" in claimed


def test_selection_is_the_baseline_plus_claimed_sections() -> None:
    suite = shared_suite()
    plain = {test.id for test in select_tests(suite, with_gates({}), TestOptions()).tests}
    assert plain
    assert all(test_id.startswith(("baseline.", "contract.", "router.")) for test_id in plain)
    assert "baseline.destroy" in plain

    claimed = with_gates({"processes": [{"input": True, "cancel": False}]})
    chosen = {test.id for test in select_tests(suite, claimed, TestOptions()).tests}
    assert "processes.input.true" in chosen
    assert "processes.cancel.false" in chosen
    assert "processes.input.false" not in chosen  # that variant is not the one claimed
    assert "processes.cancel.true" not in chosen
    assert not any(test_id.startswith("snapshots.") for test_id in chosen)
    assert set(claimed_gates(claimed)) == {"processes"}


def test_a_selection_names_tests_by_prefix_and_quick_skips_the_slow_ones() -> None:
    suite = shared_suite()
    one = select_tests(suite, None, TestOptions(tests=["baseline.run_"]))
    assert {test.id for test in one.tests} >= {"baseline.run_output", "baseline.run_cwd"}
    with pytest.raises(ValueError, match="no shared tests"):
        select_tests(suite, None, TestOptions(tests=["nothing."]))
    assert QUICK_SKIPS == {
        "contract.files_1gib_roundtrip",
        "contract.cost_final",
        "contract.cost_batch",
        "contract.lifetime_ends",
        "snapshots.v1.cost",
        "terminal.v1.idle_kept",
    }


def test_run_tests_passes_reports_and_cleans_up() -> None:
    provider = LocalProvider()
    report = run_tests(provider, TestOptions(tests=COMMAND_TESTS))
    jsonschema.validate(
        json.loads(json.dumps(report)),
        json.loads((ROOT / "spec" / "report-schema.json").read_text()),
    )
    assert report.all_passed
    assert [row["result"] for row in report["tests"]] == ["passed"] * len(COMMAND_TESTS)
    assert report["provider"] == "example"  # the id that the provider's own discovery names
    assert report["clean"] is True
    assert provider.closed
    assert len({labels[RUN_LABEL] for labels in provider.created_labels}) == 1
    assert all(box.state == "destroyed" for box in provider.boxes.values())
    lines = report.lines
    assert lines[0] == "baseline.create_env passed"
    assert "operation create passed" in lines
    assert "operation cost not_run" in lines  # the cost read worked, but no selected test checks it
    assert "operation files.read not_run" in lines  # no selected test reads a file
    sections = [line for line in lines if line.startswith("section ")]
    assert sections  # the example discovery claims some
    assert all(line.endswith(" not_run") for line in sections)  # and no selected test covers them


def test_a_failing_test_fails_the_run() -> None:
    class Wrong(LocalProvider, manifest=False):
        async def run(self, sandbox_id: str, request: RunRequest) -> RunResult:  # type: ignore[override]  # an older provider: no idempotency_key
            return RunResult(exit_code=0, stdout="", stderr="")

    report = run_tests(Wrong(), TestOptions(tests=["baseline.run_output"]))
    assert not report.all_passed
    assert report["tests"][0]["result"] == "differs"
    assert report.lines[0] == "baseline.run_output differs"


def test_run_tests_deletes_what_a_failed_test_left_behind() -> None:
    class Stubborn(LocalProvider, manifest=False):
        """Its destroy fails once, so the runner's cleanup cannot end the first sandbox."""

        refused = False

        async def destroy(self, sandbox_id: str) -> DestroyResult:  # type: ignore[override]  # pylint: disable=arguments-differ
            if not self.refused:
                type(self).refused = True
                raise SpsError("unavailable", "try again")
            return await super().destroy(sandbox_id)

    provider = Stubborn()
    run_tests(provider, TestOptions(tests=["baseline.get"]))
    assert all(box.state == "destroyed" for box in provider.boxes.values())


def test_the_tester_labels_its_sandboxes_with_the_run_id_a_sweep_lists_by(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A sandbox the tester could not delete is found by a sweep by the run's id (cloud#9887)."""
    monkeypatch.setattr(run_id_module, "_RUN", None)
    monkeypatch.setenv(run_id_module.ENVIRONMENT, "sweep-check-1")
    # Its destroys answer `unavailable`, which the cleanup asks again for up to
    # `CLEANUP_BUDGET_SECONDS` of real time (one budget for the whole phase): 909 s of this test in
    # the pre-push unit step (2026-11-24) when it was per sandbox. The wait is
    # test_destroy_busy_wait's; here the destroy only has to fail.
    monkeypatch.setattr(suite_driver_cleanup_module, "CLEANUP_BUDGET_SECONDS", 0)

    class Undeletable(LocalProvider, manifest=False):
        async def destroy(self, sandbox_id: str) -> DestroyResult:  # type: ignore[override]  # pylint: disable=arguments-differ
            raise SpsError("unavailable", "refused")

    provider = Undeletable()
    run_tests(provider, TestOptions(tests=["baseline.get"]))
    assert {labels[RUN_LABEL] for labels in provider.created_labels} == {"sweep-check-1"}
    left = asyncio.run(provider.list(labels={RUN_LABEL: run_id_module.run_id()}))
    assert [box.id for box in left.sandboxes] == list(provider.boxes)


class Unlisted(LocalProvider, manifest=False):
    """Its `list` always fails: the sweep cannot learn what the run left behind."""

    async def list(self, **_kwargs: object) -> SandboxPage:
        raise SpsError("provider_error", "the listing failed", outcome="unknown")


def test_a_sweep_listing_failure_is_a_cleanup_failure_not_a_crash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A provider whose `list` fails at the end-of-run sweep used to crash `run_tests` before
    the report existed: the listing failure is a cleanup failure of the run — the leftovers
    are unknown — and the run fails, reported like every other cleanup failure."""
    monkeypatch.setattr(suite_driver_cleanup_module, "LEFTOVER_LIST_SECONDS", 0)

    report = run_tests(Unlisted(), TestOptions(tests=["baseline.create_env"]))

    assert not report.all_passed
    assert report["clean"] is False
    assert {
        "kind": "sandbox",
        "result": "error",
        "reason": "NativeFailure",
        "code": "provider_error",
        "outcome": "unknown",
    } in report["tests"][-1]["cleanup"]


def test_a_provider_whose_list_fails_still_writes_its_report(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The `test` command over such a provider exits non-zero and still writes the report."""
    monkeypatch.setattr(suite_driver_cleanup_module, "LEFTOVER_LIST_SECONDS", 0)
    monkeypatch.setattr(
        "sandbox_provider_spec.cli._load_provider_class",
        lambda _provider_id, _command: Unlisted,
    )
    monkeypatch.setenv("SPS_TEST_TOKEN", "test-token")
    output = tmp_path / "report.json"

    result = main(
        [
            "test",
            "local",
            "--credential",
            "api_key=SPS_TEST_TOKEN",
            "--test",
            "baseline.create_env",
            "--output",
            str(output),
        ]
    )

    assert result == 1
    document = json.loads(output.read_text("utf-8"))
    assert document["clean"] is False
    assert {
        "kind": "sandbox",
        "result": "error",
        "reason": "NativeFailure",
        "code": "provider_error",
        "outcome": "unknown",
    } in document["tests"][-1]["cleanup"]
    assert "cleanup failed: kind=sandbox id=unknown" in capsys.readouterr().err


def test_a_named_key_stays_a_wire_key_for_any_run_id() -> None:
    """The run id is free text (`SPS_RUN_ID`, or `<lane>-<UTC time>-<hex>` with capitals), and a
    named idempotency key built from it must still be lowercase `[a-z0-9-]` for the wire."""
    for run in ("t5nf-boxd-20261124T032430Z-core", "run-20261124T034512Z-ab12", "x"):
        driver = ProviderDriver(LocalProvider(), run=run)
        key = driver._key({"idempotency_key": "image-same"})  # pylint: disable=protected-access
        assert re.fullmatch(r"[a-z0-9][a-z0-9-]{7,62}", key), key
        assert key == driver._key({"idempotency_key": "image-same"})  # pylint: disable=protected-access


def fake_report(passed: bool) -> Report:
    report = Report()
    report["tests"] = []
    report.lines, report.all_passed = ["baseline.get passed"], passed
    return report


@pytest.mark.parametrize(
    ("cost_fails", "cost_status", "code"),
    [(False, "not_run", 0), (True, "error", 1)],
)
def test_the_command_exit_code_includes_the_cost_probe(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    cost_fails: bool,
    cost_status: str,
    code: int,
) -> None:
    class CostFailure(LocalProvider, manifest=False):
        async def cost(self, sandbox_id: str, *, created_at: datetime | None = None) -> Cost:
            raise SpsError("unavailable", "cost is unavailable")

    provider_class = CostFailure if cost_fails else LocalProvider
    monkeypatch.setattr(
        "sandbox_provider_spec.cli._load_provider_class",
        lambda _provider_id, _command: provider_class,
    )
    monkeypatch.setenv("SPS_TEST_TOKEN", "test-token")
    output = tmp_path / "report.json"

    result = main(
        [
            "test",
            "local",
            "--credential",
            "api_key=SPS_TEST_TOKEN",
            "--test",
            "baseline.create_env",
            "--output",
            str(output),
        ]
    )

    assert result == code
    assert f"operation cost {cost_status}" in capsys.readouterr().out


def test_an_operation_that_no_selected_test_exercised_is_not_run_not_passed() -> None:
    report = run_tests(
        ContractProvider(), TestOptions(tests=("contract.not_found_codes",), quick=True)
    )
    assert "operation cost not_run" in report.lines
    assert "operation create not_run" in report.lines
    assert report.all_passed


def test_a_run_whose_cost_test_ran_reports_the_cost_operation_by_that_test() -> None:
    report = run_tests(ContractProvider(), TestOptions(tests=("contract.cost_final",)))
    assert "operation cost passed" in report.lines


@pytest.mark.parametrize(
    ("code", "words"),
    [
        ("unavailable", "could not be reached"),
        ("timeout", "did not answer in time"),
        ("unauthenticated", "refused the credential"),
        ("forbidden", "refused the credential"),
    ],
)
def test_a_provider_that_cannot_be_asked_gives_one_plain_line(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    code: str,
    words: str,
) -> None:
    class Down(LocalProvider, manifest=False):
        async def discovery(self) -> Discovery:
            raise SpsError(code, "no")  # type: ignore[arg-type]

    monkeypatch.setattr(
        "sandbox_provider_spec.cli._load_provider_class", lambda _provider_id, _command: Down
    )
    monkeypatch.setenv("SPS_TEST_TOKEN", "test-token")
    result = main(
        ["test", "local", "--credential", "api_key=SPS_TEST_TOKEN", "--output", str(tmp_path / "r")]
    )
    streams = capsys.readouterr()
    assert result == 1 and streams.out == ""
    assert streams.err.count("\n") == 1 and words in streams.err
    assert "Traceback" not in streams.err and "test-token" not in streams.err


def test_a_failed_command_step_reports_its_command_and_the_first_kib_of_stderr(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    class Failing(LocalProvider, manifest=False):
        async def run(self, sandbox_id: str, request: RunRequest) -> RunResult:  # type: ignore[override]  # an older provider: no idempotency_key
            return RunResult(exit_code=6, stdout="", stderr="e" * 3000)

    report = run_tests(Failing(), TestOptions(tests=("baseline.run_exit_code",)))
    row = report["tests"][0]
    step = next(item for item in row["steps"] if item["result"] == "differs")
    assert "exit" in step["command"]
    assert step["stderr"] == "e" * 1024

    monkeypatch.setattr(tester_module, "run_tests", lambda provider, options: report)
    monkeypatch.setattr(
        "sandbox_provider_spec.cli._load_provider_class", lambda _provider_id, _command: Failing
    )
    monkeypatch.setenv("SPS_TEST_TOKEN", "x")
    main(
        ["test", "local", "--credential", "api_key=SPS_TEST_TOKEN", "--output", str(tmp_path / "r")]
    )
    err = capsys.readouterr().err
    assert "  command: " in err and "  stderr: " + "e" * 1024 in err


def test_a_failed_reachability_probe_suggests_the_reachable_url(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def fake_run(provider: Provider, options: TestOptions) -> Report:
        report = fake_report(False)
        report["tests"] = [
            {
                "id": "baseline.outbound_network",
                "result": "error",
                "reason": "probe_connection_failed",
                "steps": [],
            }
        ]
        return report

    monkeypatch.setattr(tester_module, "run_tests", fake_run)
    monkeypatch.setenv("SPS_TEST_TOKEN", "x")
    main(
        [
            "test",
            "http://127.0.0.1:9",
            "--credential",
            "token=SPS_TEST_TOKEN",
            "--output",
            str(tmp_path / "r"),
        ]
    )
    err = capsys.readouterr().err
    assert "--reachable-url" in err and "https://example.com" in err


@pytest.mark.parametrize(
    ("passed", "extra", "code"),
    [(True, [], 0), (True, ["--quick"], 3), (False, [], 1), (False, ["--quick"], 1)],
)
def test_the_command_exit_codes(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    passed: bool,
    extra: list[str],
    code: int,
) -> None:
    seen: list[TestOptions] = []

    def fake_run(provider: Provider, options: TestOptions) -> Report:
        seen.append(options)
        return fake_report(passed)

    monkeypatch.setattr(tester_module, "run_tests", fake_run)
    monkeypatch.setenv("SPS_TEST_TOKEN", "secret-token-value")
    output = tmp_path / "out" / "report.json"
    result = main(
        [
            "test",
            "http://127.0.0.1:9",
            "--credential",
            "token=SPS_TEST_TOKEN",
            "--test",
            "baseline.",
            "--output",
            str(output),
            *extra,
        ]
    )
    assert result == code
    assert json.loads(output.read_text()) == {"tests": []}
    assert seen[0].tests == ["baseline."]
    assert seen[0].reachable_url == "https://example.com"
    assert seen[0].quick == bool(extra)
    streams = capsys.readouterr()
    assert streams.out == "baseline.get passed\n"
    assert "secret-token-value" not in streams.out + streams.err


def test_the_command_refuses_bad_credentials_and_targets(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("SPS_NOT_SET", raising=False)
    assert main(["test", "http://127.0.0.1:9", "--credential", "token=SPS_NOT_SET"]) == 1
    assert "SPS_NOT_SET is not set" in capsys.readouterr().err
    assert main(["test", "http://127.0.0.1:9", "--credential", "token"]) == 1
    monkeypatch.setenv("SPS_SET", "x")
    assert main(["test", "http://127.0.0.1:9", "--credential", "key=SPS_SET"]) == 1
    assert "takes one credential" in capsys.readouterr().err
    assert main(["test", "no-such-provider", "--credential", "api_key=SPS_SET"]) == 1
    assert "no installed provider" in capsys.readouterr().err


# --- the contract tests ----------------------------------------------------------------------


class ContractProvider(LocalProvider, manifest=False):
    """A provider that keeps every promise of the contract that `contract.` tests check.

    Each flag turns one promise off, so a test can show that its `contract.` test notices.
    """

    #: The `requirements` sections the served class's gates claim; a create naming another
    #: section asks for a knob no class here has.
    claimed_sections: ClassVar[frozenset[str]] = frozenset(
        example(Discovery).classes[0].gates or {}
    )

    def __init__(self, credentials: Mapping[str, str] | None = None) -> None:
        super().__init__(credentials)
        self.keys: dict[str, tuple[str, str]] = {}
        self.replay_creates = True
        self.filter_labels = True
        self.repeat_destroy = True
        self.kill_group = True
        self._timeout_directory = tempfile.TemporaryDirectory(prefix="sps-contract-")
        self.timeout_child = Path(self._timeout_directory.name) / "sps-timeout-child"

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        if (
            set(request.requirements) - set(self.claimed_sections)
            or request.image not in (None, "base")
            or float(request.resources.get("cpu_min", 0)) > 4  # type: ignore[arg-type]
        ):
            raise SpsError("unsupported", "no class meets the request")
        body = json.dumps(
            [dict(request.env), dict(request.labels), request.image, dict(request.resources)],
            sort_keys=True,
        )
        known = self.keys.get(idempotency_key)
        if known is not None and self.replay_creates:
            if known[0] != body:
                raise SpsError("conflict", "the key was used with another body")
            return self.boxes[known[1]]
        box = await super().create(request, idempotency_key=idempotency_key)
        self.keys[idempotency_key] = (body, box.id)
        return box

    async def list(
        self,
        *,
        labels: Mapping[str, str] | None = None,
        cursor: str | None = None,
        limit: int = 100,
    ) -> SandboxPage:
        kept = labels if self.filter_labels else {RUN_LABEL: (labels or {})[RUN_LABEL]}
        return await super().list(labels=kept, cursor=cursor, limit=limit)

    async def destroy(self, sandbox_id: str) -> DestroyResult:  # type: ignore[override]  # pylint: disable=arguments-differ
        if not self.repeat_destroy and (await self.get(sandbox_id)).state == "destroyed":
            raise SpsError("conflict", "already destroyed")
        return await super().destroy(sandbox_id)

    async def run(self, sandbox_id: str, request: RunRequest) -> RunResult:  # type: ignore[override]  # an older provider: no idempotency_key
        await self.get(sandbox_id)
        if request.output == "base64":
            # No example class lists `run.base64`; the operation answers `unsupported`.
            raise SpsError("unsupported", "base64 output is not claimed")
        if request.user is not None:
            raise SpsError("unsupported", "user selection is not claimed")
        if request.cwd is not None and not Path(request.cwd).is_dir():
            raise SpsError("not_found", "no such directory")
        process = await asyncio.create_subprocess_exec(
            *request.argv,
            cwd=request.cwd,
            env={
                **os.environ,
                **self.environment,
                **request.env,
                "TMPDIR": self._timeout_directory.name,
            },
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
        out, err = bytearray(), bytearray()

        async def read(stream: asyncio.StreamReader | None, into: bytearray) -> None:
            while stream is not None and (chunk := await stream.read(4096)):
                into.extend(chunk)

        readers = [
            asyncio.ensure_future(read(process.stdout, out)),
            asyncio.ensure_future(read(process.stderr, err)),
        ]
        try:
            await asyncio.wait_for(process.wait(), request.timeout_ms / 1000)
            await asyncio.gather(*readers)
            timed_out = False
        except TimeoutError:
            if self.kill_group:
                os.killpg(process.pid, 9)
                await asyncio.gather(*readers)
                await process.wait()
            else:
                process.kill()  # the command's children keep running
                for reader in readers:
                    reader.cancel()
                # Python 3.11 resolves wait() only when the pipes close;
                # a left-behind child holds them.
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(process.wait(), 1)
            timed_out = True

        def decode(data: bytes, cut: bool) -> str:
            text = data.decode("utf-8", "replace")
            # The limit cut can split a character; its bytes decode to a trailing U+FFFD.
            return text.removesuffix("�") if cut else text

        limit = request.output_limit_bytes
        wrote, wrote_err = bytes(out), bytes(err)
        stdout_cut, stderr_cut = len(wrote) > limit, len(wrote_err) > limit
        return RunResult(
            exit_code=None if timed_out else process.returncode,
            stdout=decode(wrote[:limit], stdout_cut),
            stderr=decode(wrote_err[:limit], stderr_cut),
            stdout_truncated=stdout_cut,
            stderr_truncated=stderr_cut,
            timed_out=timed_out,
        )

    async def files_write(
        self,
        sandbox_id: str,
        path: str,
        data: AsyncIterable[bytes],
        *,
        size: int,
        user: str | None = None,
    ) -> FileInfo:
        if user is not None:
            raise SpsError("unsupported", "user selection is not claimed")
        if Path(path).is_dir():
            raise SpsError("invalid_request", "the path is a directory")
        return await super().files_write(sandbox_id, path, data, size=size, user=user)

    async def process_start(self, sandbox_id: str, request: ProcessStartRequest) -> Process:
        if request.user is not None:
            raise SpsError("unsupported", "user selection is not claimed")
        return await super().process_start(sandbox_id, request)


CONTRACT_TESTS = (
    "contract.discovery_valid",
    "contract.idempotent_create_same_body",
    "contract.idempotent_create_other_body",
    "contract.idempotent_create_after_destroy",
    "contract.list_label_filter",
    "contract.not_found_codes",
    "contract.unsupported_unclaimed",
    "contract.create_meets_stated_values",
    "contract.unclaimed_sections_refused",
    "contract.unclaimed_operations_refused",
    "contract.user_selection_unclaimed",
    "contract.destroy_consistent",
    "contract.labels_max",
    "contract.argv_element_limit",
    "contract.environment_limit",
    "contract.run_output_limit",
    "contract.output_utf8",
    "contract.files_write_directory",
    "contract.cost_priced_from_discovery",
    "contract.run_timeout_ends_command",
    "contract.destroy_repeat",
    "contract.cost_final",
)  # every contract test but the 1 GiB transfer, which a live run covers


def results(provider: Provider, tests: tuple[str, ...] = CONTRACT_TESTS) -> dict[str, str]:
    report = run_tests(provider, TestOptions(tests=tests))
    return {str(row["id"]): str(row["result"]) for row in report["tests"]}


def test_the_contract_tests_are_the_ones_the_tester_selects_by_default() -> None:
    suite = shared_suite()
    ids = {test.id for test in suite.tests if test.id.startswith("contract.")}
    assert ids == {
        *CONTRACT_TESTS,
        "contract.files_1gib_roundtrip",
        "contract.files_write_missing_parent",
        "contract.cost_batch",
        "contract.lifetime_ends",
        "contract.discovery_within_static",
        "contract.stored_artifacts",
        "contract.create_meets_stated_facts",
    }
    chosen = {test.id for test in select_tests(suite, None, TestOptions()).tests}
    assert ids <= chosen
    quick = {test.id for test in select_tests(suite, None, TestOptions(quick=True)).tests}
    assert ids - quick == {test_id for test_id in QUICK_SKIPS if test_id.startswith("contract.")}


def test_a_provider_that_keeps_the_contract_passes_every_contract_test() -> None:
    provider = ContractProvider()
    assert results(provider) == {test_id: "passed" for test_id in CONTRACT_TESTS}
    assert all(box.state == "destroyed" for box in provider.boxes.values())


def test_contract_providers_have_distinct_timeout_directories() -> None:
    first = ContractProvider()
    second = ContractProvider()
    assert first.timeout_child.parent != second.timeout_child.parent


@pytest.mark.parametrize(
    ("flag", "failing"),
    [
        (
            "replay_creates",
            [
                "contract.idempotent_create_same_body",
                "contract.idempotent_create_other_body",
                "contract.idempotent_create_after_destroy",
            ],
        ),
        ("filter_labels", ["contract.list_label_filter"]),
        ("repeat_destroy", ["contract.destroy_repeat"]),
    ],
)
def test_a_provider_that_breaks_a_promise_fails_its_contract_test(
    flag: str, failing: list[str]
) -> None:
    provider = ContractProvider()
    setattr(provider, flag, False)
    found = results(provider)
    assert sorted(test_id for test_id, result in found.items() if result != "passed") == sorted(
        failing
    )
    assert all(found[test_id] in {"differs", "error"} for test_id in failing)


def test_a_provider_that_leaves_the_commands_children_running_fails_the_timeout_test() -> None:
    provider = ContractProvider()
    provider.kill_group = False
    try:
        assert results(provider, ("contract.run_timeout_ends_command",)) == {
            "contract.run_timeout_ends_command": "differs"
        }
    finally:  # the children that the provider left behind
        child = provider.timeout_child
        if child.is_file():
            os.system(f"kill -9 {int(child.read_text())} 2>/dev/null")  # noqa: S605


def test_a_provider_that_creates_on_an_unsupported_request_fails_its_test() -> None:
    class Eager(ContractProvider, manifest=False):
        async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
            return await LocalProvider.create(self, request, idempotency_key=idempotency_key)

    assert results(Eager(), ("contract.unsupported_unclaimed",)) == {
        "contract.unsupported_unclaimed": "differs"
    }


def test_a_provider_that_answers_not_found_with_another_code_fails_its_test() -> None:
    class Wrong(ContractProvider, manifest=False):
        async def destroy(self, sandbox_id: str) -> DestroyResult:  # type: ignore[override]  # pylint: disable=arguments-differ
            try:
                return await super().destroy(sandbox_id)
            except SpsError:
                raise SpsError("conflict", "no such sandbox") from None

    found = results(Wrong(), ("contract.not_found_codes", "contract.destroy_repeat"))
    assert found["contract.not_found_codes"] == "error"
    assert found["contract.destroy_repeat"] == "error"


@pytest.mark.parametrize(
    "change",
    [
        {"status": "accruing"},  # never final inside the window
        {"total_usd": "9.99"},  # does not add up
    ],
)
def test_the_cost_test_needs_a_final_cost_that_adds_up(
    monkeypatch: pytest.MonkeyPatch, change: dict[str, str]
) -> None:
    class Costly(ContractProvider, manifest=False):
        async def cost(self, sandbox_id: str, *, created_at: datetime | None = None) -> Cost:
            base = await super().cost(sandbox_id)
            return dataclasses.replace(
                base,
                **{
                    key: (value if key == "status" else Decimal(value))
                    for key, value in change.items()
                },  # type: ignore[arg-type]
            )

    monkeypatch.setattr("sandbox_provider_spec.cost_checks.final_wait_seconds", lambda *_: 0.001)
    found = results(Costly(), ("contract.cost_final",))
    assert found == {"contract.cost_final": "not_run" if "status" in change else "differs"}


def test_the_cost_final_wait_is_what_discovery_promises_plus_a_grace() -> None:
    driver = ProviderDriver(ContractProvider(), run="run-1")
    promised = example(Discovery).limits.cost_final_within_seconds
    assert promised is not None and cost_checks.final_wait_seconds(driver, {}) == promised + 30
    assert cost_checks.final_wait_seconds(driver, {"timeout_ms": 5000}) == 5
    assert cost_checks.poll_seconds(10) == 2 and cost_checks.poll_seconds(604800) == 30
    driver.close()


class _Final(ContractProvider, manifest=False):
    """A provider whose final cost a test changes through `change`."""

    change: ClassVar[Callable[[Cost, int], Cost | None]] = staticmethod(lambda cost, _: cost)
    reads = 0

    async def cost(self, sandbox_id: str, *, created_at: datetime | None = None) -> Cost:
        base = await super().cost(sandbox_id)
        if base.status != "final":
            return base
        type(self).reads += 1
        changed = type(self).change(base, type(self).reads)
        if changed is None:
            raise SpsError("not_found", "the record is gone")
        return changed


def final_results(change: Callable[[Cost, int], Cost | None]) -> dict[str, str]:
    class Changed(_Final, manifest=False):
        pass

    Changed.change = staticmethod(change)
    Changed.reads = 0
    return results(Changed(), ("contract.cost_final",))


def test_a_final_cost_with_an_open_line_differs() -> None:
    def open_line(cost: Cost, _: int) -> Cost:
        return dataclasses.replace(cost, lines=[dataclasses.replace(cost.lines[0], end=None)])

    assert final_results(open_line) == {"contract.cost_final": "differs"}


def test_a_calculated_line_without_a_quantity_or_unit_differs() -> None:
    def bare(cost: Cost, _: int) -> Cost:
        return dataclasses.replace(
            cost, lines=[dataclasses.replace(cost.lines[0], quantity=None, unit=None)]
        )

    assert final_results(bare) == {"contract.cost_final": "differs"}


def _usage(cost: Cost, **changes: Any) -> Cost:
    lines = [dataclasses.replace(line, amount_usd=None) for line in cost.lines]
    return dataclasses.replace(cost, source="usage", total_usd=None, lines=lines, **changes)


def test_a_usage_cost_with_quantities_and_no_amounts_passes() -> None:
    assert final_results(lambda cost, _: _usage(cost)) == {"contract.cost_final": "passed"}


def test_a_usage_cost_with_an_amount_or_a_total_differs() -> None:
    def with_total(cost: Cost, _: int) -> Cost:
        return dataclasses.replace(_usage(cost), total_usd=Decimal("1"))

    def with_amount(cost: Cost, _: int) -> Cost:
        used = _usage(cost)
        line = dataclasses.replace(used.lines[0], amount_usd=Decimal("1"))
        return dataclasses.replace(used, lines=[line])

    assert final_results(with_total) == {"contract.cost_final": "differs"}
    assert final_results(with_amount) == {"contract.cost_final": "differs"}


def test_a_usage_line_without_a_quantity_or_unit_differs() -> None:
    def bare(cost: Cost, _: int) -> Cost:
        used = _usage(cost)
        line = dataclasses.replace(used.lines[0], quantity=None, unit=None)
        return dataclasses.replace(used, lines=[line])

    assert final_results(bare) == {"contract.cost_final": "differs"}


def test_a_reported_line_may_leave_out_its_quantity_and_unit() -> None:
    def reported(cost: Cost, _: int) -> Cost:
        line = dataclasses.replace(cost.lines[0], quantity=None, unit=None)
        sums = line.amount_usd
        return dataclasses.replace(cost, source="reported", lines=[line], total_usd=sums)

    assert final_results(reported) == {"contract.cost_final": "passed"}


def test_a_calculated_amount_must_be_its_quantity_times_the_discovery_price() -> None:
    def tenfold(cost: Cost, _: int) -> Cost:
        amount = cost.lines[0].amount_usd
        assert amount is not None
        line = dataclasses.replace(cost.lines[0], amount_usd=amount * 10)
        return dataclasses.replace(cost, lines=[line], total_usd=line.amount_usd)

    assert final_results(tenfold) == {"contract.cost_final": "differs"}


def test_a_calculated_amount_may_be_rounded_to_the_places_that_it_states() -> None:
    def rounded(cost: Cost, _: int) -> Cost:
        line = dataclasses.replace(cost.lines[0], amount_usd=Decimal("0.0034"))  # 0.00336
        return dataclasses.replace(cost, lines=[line], total_usd=line.amount_usd)

    assert final_results(rounded) == {"contract.cost_final": "passed"}


def test_a_line_that_discovery_does_not_price_is_not_checked() -> None:
    def unpriced(cost: Cost, _: int) -> Cost:
        line = dataclasses.replace(cost.lines[0], item="request", unit="each", quantity=Decimal(3))
        return dataclasses.replace(cost, lines=[line], total_usd=line.amount_usd)

    assert final_results(unpriced) == {"contract.cost_final": "passed"}


def test_a_final_cost_whose_lines_come_in_another_order_is_stable() -> None:
    def shuffled(cost: Cost, read: int) -> Cost:
        lines = list(cost.lines)
        return dataclasses.replace(cost, lines=lines if read % 2 else lines[::-1])

    assert final_results(shuffled) == {"contract.cost_final": "passed"}


@pytest.mark.parametrize("change", ["line", "status"])
def test_a_final_cost_that_changes_between_reads_differs(change: str) -> None:
    def moving(cost: Cost, read: int) -> Cost:
        if read == 1:
            return cost
        if change == "line":
            line = dataclasses.replace(cost.lines[0], unit="vcpu_hour")
            return dataclasses.replace(cost, lines=[line, *cost.lines[1:]])
        return dataclasses.replace(cost, status="accruing")

    assert final_results(moving) == {"contract.cost_final": "differs"}


def test_a_provider_may_stop_answering_once_the_cost_is_final() -> None:
    assert final_results(lambda cost, read: cost if read == 1 else None) == {
        "contract.cost_final": "passed"
    }


def test_a_provider_that_states_no_prices_passes_discovery_valid() -> None:
    class NoPrices(ContractProvider, manifest=False):
        async def discovery(self) -> Discovery:
            found = await super().discovery()
            return dataclasses.replace(
                found, classes=tuple(dataclasses.replace(c, prices=()) for c in found.classes)
            )

    report = run_tests(NoPrices(), TestOptions(tests=("contract.discovery_valid",)))
    assert "contract.discovery_valid passed" in report.lines
    assert report.all_passed


def test_a_1_0_provider_that_states_no_final_window_does_not_offer_cost() -> None:
    class NoCost(ContractProvider, manifest=False):
        async def discovery(self) -> Discovery:
            found = await super().discovery()
            return dataclasses.replace(
                found,
                spec_version="1.0",
                limits=dataclasses.replace(found.limits, cost_final_within_seconds=None),
            )

        async def cost(self, sandbox_id: str, *, created_at: datetime | None = None) -> Cost:
            raise SpsError("unsupported", "no cost")

    report = run_tests(NoCost(), TestOptions(tests=("contract.discovery_valid",)))
    assert "operation cost unsupported" in report.lines
    assert report.all_passed
    default = {
        test.id for test in select_tests(shared_suite(), example(Discovery), TestOptions()).tests
    }
    assert "contract.cost_final" in default
    silent = dataclasses.replace(
        example(Discovery),
        spec_version="1.0",
        limits=dataclasses.replace(example(Discovery).limits, cost_final_within_seconds=None),
    )
    left_out = {test.id for test in select_tests(shared_suite(), silent, TestOptions()).tests}
    assert not {
        test_id
        for test_id in left_out
        if test_id.startswith(("contract.cost", "snapshots.v1.cost"))
    }
    assert "contract.discovery_valid" in left_out
    explicit = run_tests(NoCost(), TestOptions(tests=("contract.cost_final",)))
    assert [line for line in explicit.lines if line.startswith("contract.cost")] == [
        "contract.cost_final not_run"
    ]
    assert explicit.all_passed


def test_a_stated_window_beyond_the_testers_limit_is_not_run() -> None:
    class Slow(ContractProvider, manifest=False):
        async def discovery(self) -> Discovery:
            found = await super().discovery()
            limits = dataclasses.replace(found.limits, cost_final_within_seconds=604800)
            return dataclasses.replace(found, limits=limits)

    assert results(Slow(), ("contract.cost_final",)) == {"contract.cost_final": "not_run"}


# --- directory operations ---------------------------------------------------------------------

FOUR_OPERATIONS = ("files.list", "files.mkdir", "files.remove", "files.exists")


def with_operations(operations: tuple[str, ...]) -> Discovery:
    discovery = example(Discovery)
    first = dataclasses.replace(discovery.classes[0], operations=operations)
    return dataclasses.replace(discovery, classes=[first, *discovery.classes[1:]])


class DirectoryProvider(ContractProvider, manifest=False):
    """Serves the four directory operations from the local file system, as commands would."""

    def __init__(self, credentials: Mapping[str, str] | None = None) -> None:
        super().__init__(credentials)
        self.follow_links_in_exists = False
        self.unsorted = False

    async def discovery(self) -> Discovery:
        return with_operations(FOUR_OPERATIONS)

    @staticmethod
    def _kind(mode: int) -> Any:
        if stat.S_ISREG(mode):
            return "file"
        if stat.S_ISDIR(mode):
            return "directory"
        return "symlink" if stat.S_ISLNK(mode) else "other"

    async def files_write(
        self,
        sandbox_id: str,
        path: str,
        data: AsyncIterable[bytes],
        *,
        size: int,
        user: str | None = None,
    ) -> FileInfo:
        if not Path(path).parent.is_dir():  # one of the two behaviors that the contract allows
            raise SpsError("not_found", "no parent directory")
        return await super().files_write(sandbox_id, path, data, size=size)

    async def files_list(
        self, sandbox_id: str, path: str, *, cursor: str | None = None, limit: int = 100
    ) -> Any:
        await self.get(sandbox_id)
        target = Path(path)
        if not target.exists():
            raise SpsError("not_found", "no such directory")
        if not target.is_dir():
            raise SpsError("invalid_request", "not a directory")
        names = sorted(item.name for item in target.iterdir())
        if self.unsorted:
            names.reverse()
        if cursor is not None:
            names = [name for name in names if name > cursor]
        page, more = names[:limit], len(names) > limit
        entries = []
        for name in page:
            info = (target / name).lstat()
            entries.append(DirectoryEntry(name, self._kind(info.st_mode), info.st_size))
        return DirectoryPage(entries, page[-1] if more else None)

    async def files_mkdir(self, sandbox_id: str, path: str, *, parents: bool = False) -> None:
        await self.get(sandbox_id)
        target = Path(path)
        for ancestor in [target, *target.parents]:
            if ancestor.is_symlink() or ancestor.exists():
                if not ancestor.is_dir():
                    raise SpsError("conflict", "an entry that is not a directory is in the way")
                break
            if ancestor == target and not parents and not target.parent.exists():
                raise SpsError("not_found", "no parent")
        if not parents and not target.parent.is_dir():
            raise SpsError("not_found", "no parent")
        target.mkdir(parents=parents, exist_ok=True)

    async def files_remove(self, sandbox_id: str, path: str, *, recursive: bool = False) -> None:
        await self.get(sandbox_id)
        if path == "/":
            raise SpsError("invalid_request", "never the root")
        target = Path(path)
        if not target.is_symlink() and not target.exists():
            raise SpsError("not_found", "no such entry")
        if target.is_dir() and not target.is_symlink():
            if any(target.iterdir()) and not recursive:
                raise SpsError("conflict", "the directory is not empty")
            shutil.rmtree(target)
        else:
            target.unlink()

    async def files_exists(self, sandbox_id: str, path: str) -> Any:
        await self.get(sandbox_id)
        target = Path(path)
        if self.follow_links_in_exists and not target.exists():
            return PathInfo(False, None)
        if not target.is_symlink() and not target.exists():
            return PathInfo(False, None)
        return PathInfo(True, self._kind(target.lstat().st_mode))


LOCAL_PATHS = tuple(
    Path("/tmp") / name
    for name in (
        "sps-d", "sps-p", "sps-m", "sps-r", "sps-e", "sps-np", "sps-list-file",
    )
)  # fmt: skip


@pytest.fixture(name="local_paths")
def local_paths_fixture() -> Any:
    """The directory tests run their commands on this machine, at fixed paths: one at a time,
    from a clean start, leaving nothing behind."""

    def clean() -> None:
        for path in LOCAL_PATHS:
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            elif path.is_symlink() or path.exists():
                path.unlink()

    with Path("/tmp/sps-directory-tests.lock").open("w", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        clean()
        try:
            yield
        finally:
            clean()


DIRECTORY_TESTS = (
    "directories.list",
    "directories.list_paging",
    "directories.list_errors",
    "directories.mkdir",
    "directories.remove",
    "directories.exists",
    "contract.files_write_missing_parent",
)


def test_the_four_operations_are_claimed_together_and_select_the_directories_section() -> None:
    suite = shared_suite()
    claimed = {
        test.id
        for test in select_tests(suite, with_operations(FOUR_OPERATIONS), TestOptions()).tests
    }
    assert {test.id for test in suite.tests if test.id.startswith("directories.")} <= claimed
    assert "contract.files_write_missing_parent" in claimed
    bare = {test.id for test in select_tests(suite, with_operations(()), TestOptions()).tests}
    assert not any(test_id.startswith("directories.") for test_id in bare)
    assert "contract.files_write_missing_parent" in bare  # a contract test: every provider runs it
    assert (
        unsupported_operations(with_operations(FOUR_OPERATIONS)).keys().isdisjoint(FOUR_OPERATIONS)
    )
    assert set(unsupported_operations(with_operations(()))) >= set(FOUR_OPERATIONS)


@pytest.mark.usefixtures("local_paths")
def test_a_provider_that_does_the_commands_work_passes_the_directories_section() -> None:
    provider = DirectoryProvider()
    report = run_tests(
        provider, TestOptions(tests=("directories.", "contract.files_write_missing"))
    )
    assert {str(row["id"]): str(row["result"]) for row in report["tests"]} == {
        test_id: "passed" for test_id in DIRECTORY_TESTS
    }
    assert "section directories passed" in report.lines
    assert all(box.state == "destroyed" for box in provider.boxes.values())


@pytest.mark.usefixtures("local_paths")
def test_a_provider_that_does_not_claim_the_operations_has_the_tests_not_run() -> None:
    class Unclaimed(ContractProvider, manifest=False):
        async def discovery(self) -> Discovery:
            return with_operations(())

    report = run_tests(Unclaimed(), TestOptions(tests=("directories.",)))
    assert {row["result"] for row in report["tests"]} == {"not_run"}
    assert report.all_passed
    assert not any(line.startswith("section directories") for line in report.lines)


def test_exists_runs_the_command_until_the_operation_is_claimed(driver: ProviderDriver) -> None:
    # No discovery yet: nothing is claimed, so `files.exists` is `test -e`.
    made = driver.call("create", None, {})
    assert driver.call("files.exists", made, {"path": "/tmp"}) == {"exists": True}
    with pytest.raises(NotRun):
        driver.call("files.exists", made, {"path": "/tmp", "native": True})


@pytest.mark.usefixtures("local_paths")
@pytest.mark.parametrize(
    ("flag", "failing"),
    [
        ("follow_links_in_exists", ["directories.exists"]),
        ("unsorted", ["directories.list", "directories.list_paging"]),
    ],
)
def test_a_provider_that_breaks_a_directory_rule_fails_its_test(
    flag: str, failing: list[str]
) -> None:
    provider = DirectoryProvider()
    setattr(provider, flag, True)
    found = results(provider, ("directories.",))
    assert sorted(test_id for test_id, result in found.items() if result != "passed") == sorted(
        failing
    )


@pytest.mark.usefixtures("local_paths")
def test_a_write_under_a_missing_parent_may_create_or_refuse_but_nothing_else() -> None:
    class Refuses(DirectoryProvider, manifest=False):
        async def files_write(
            self,
            sandbox_id: str,
            path: str,
            data: AsyncIterable[bytes],
            *,
            size: int,
            user: str | None = None,
        ) -> FileInfo:
            if not Path(path).parent.exists():
                raise SpsError("not_found", "no parent")
            return await super().files_write(sandbox_id, path, data, size=size)

    class Creates(DirectoryProvider, manifest=False):
        async def files_write(
            self,
            sandbox_id: str,
            path: str,
            data: AsyncIterable[bytes],
            *,
            size: int,
            user: str | None = None,
        ) -> FileInfo:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            return await super().files_write(sandbox_id, path, data, size=size)

    class Half(DirectoryProvider, manifest=False):
        async def files_write(
            self,
            sandbox_id: str,
            path: str,
            data: AsyncIterable[bytes],
            *,
            size: int,
            user: str | None = None,
        ) -> FileInfo:
            Path(path).parent.parent.mkdir(parents=True, exist_ok=True)
            raise SpsError("not_found", "no parent")

    test = ("contract.files_write_missing_parent",)
    for cls, expected, text in (
        (Refuses, "passed", "refused_not_found"),
        (Creates, "passed", "created_parents"),
        (Half, "differs", None),
    ):
        report = run_tests(cls(), TestOptions(tests=test))
        row = report["tests"][0]
        assert row["result"] == expected, cls.__name__
        if text is not None:
            assert text in json.dumps(row), cls.__name__
        shutil.rmtree("/tmp/sps-np", ignore_errors=True)


NAMED_USER_TESTS = ("run.user", "files.write.user", "process.start.user", "run.base64")


def with_claims(*, knobs: tuple[str, ...] = (), operations: tuple[str, ...] = ()) -> Discovery:
    discovery = with_operations(operations)
    first = discovery.classes[0]
    gates = dict(first.gates or {})
    if knobs:
        gates["user_selection"] = {knob: True for knob in knobs}
    first = dataclasses.replace(first, gates=gates)
    return dataclasses.replace(discovery, classes=[first, *discovery.classes[1:]])


def test_the_user_and_base64_tests_run_only_when_their_claim_is_made() -> None:
    suite = shared_suite()
    assert {test.id for test in suite.tests} >= set(NAMED_USER_TESTS)

    def chosen(discovery: Discovery) -> set[str]:
        return {test.id for test in select_tests(suite, discovery, TestOptions()).tests}

    assert chosen(with_claims()).isdisjoint(NAMED_USER_TESTS)
    assert chosen(with_claims(knobs=("commands",))) & set(NAMED_USER_TESTS) == {"run.user"}
    assert chosen(with_claims(knobs=("files_write", "process_start"))) & set(NAMED_USER_TESTS) == {
        "files.write.user",
        "process.start.user",
    }
    assert chosen(with_claims(operations=("run.base64",))) & set(NAMED_USER_TESTS) == {"run.base64"}
    # The directory operations and `run.base64` are claimed apart, and the four stay all or none.
    both = with_claims(operations=(*FOUR_OPERATIONS, "run.base64"))
    assert "run.base64" in chosen(both) and "directories.list" in chosen(both)
    assert "directories.list" not in chosen(with_claims(operations=("run.base64",)))
    unclaimed = unsupported_operations(with_claims())
    assert set(NAMED_USER_TESTS) <= set(unclaimed)
    assert set(NAMED_USER_TESTS).isdisjoint(
        unsupported_operations(
            with_claims(
                knobs=("commands", "files_write", "process_start"), operations=("run.base64",)
            )
        )
    )


class Base64Provider(ContractProvider, manifest=False):
    """Claims `run.base64` and answers it with the exact bytes of the local command."""

    async def discovery(self) -> Discovery:
        return with_claims(operations=("run.base64",))

    async def run(self, sandbox_id: str, request: RunRequest) -> RunResult:  # type: ignore[override]  # an older provider: no idempotency_key
        if request.output != "base64":
            return await super().run(sandbox_id, request)
        await self.get(sandbox_id)
        process = await asyncio.create_subprocess_exec(
            *request.argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await process.communicate()
        return RunResult(
            exit_code=process.returncode,
            stdout="",
            stderr="",
            stdout_base64=base64.b64encode(out).decode(),
            stderr_base64=base64.b64encode(err).decode(),
        )


def test_a_provider_that_claims_run_base64_passes_its_test_with_the_exact_bytes() -> None:
    found = results(Base64Provider(), ("run.base64",))
    assert found == {"run.base64": "passed"}


def test_a_provider_that_claims_run_base64_but_returns_text_fails_its_test() -> None:
    class Lossy(Base64Provider, manifest=False):
        async def run(self, sandbox_id: str, request: RunRequest) -> RunResult:  # type: ignore[override]  # an older provider: no idempotency_key
            out = await super().run(sandbox_id, request)
            text = base64.b64decode(out.stdout_base64 or "").decode(errors="replace")
            return dataclasses.replace(out, stdout_base64=base64.b64encode(text.encode()).decode())

    assert results(Lossy(), ("run.base64",)) == {"run.base64": "differs"}


def test_a_class_that_does_not_claim_run_base64_has_its_test_not_run() -> None:
    # `run.user` is not run here: its setup steps would add a user on this machine.
    report = run_tests(ContractProvider(), TestOptions(tests=("run.base64",)))
    assert {str(row["id"]): str(row["result"]) for row in report["tests"]} == {
        "run.base64": "not_run"
    }
    assert report.all_passed


class TimedProvider(ContractProvider, manifest=False):
    """A provider whose timer ends a sandbox created with a 60-second lifetime, at once."""

    enforced_by = "provider"

    async def discovery(self) -> Discovery:
        found = await super().discovery()
        first = dataclasses.replace(found.classes[0], lifetime_enforced_by=self.enforced_by)  # type: ignore[arg-type]
        return dataclasses.replace(found, classes=[first, *found.classes[1:]])

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        box = await super().create(request, idempotency_key=idempotency_key)
        if request.lifetime_seconds == 60:
            self.boxes[box.id] = dataclasses.replace(box, state="destroyed")
        return box


def without_the_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run `contract.lifetime_ends` without its 60-second wait."""
    suite = shared_suite()
    tests = tuple(
        dataclasses.replace(
            test, steps=tuple(step for step in test.steps if step.get("wait_ms") != 60000)
        )
        if test.id == "contract.lifetime_ends"
        else test
        for test in suite.tests
    )
    monkeypatch.setattr(
        tester_module, "shared_suite", lambda: dataclasses.replace(suite, tests=tests)
    )


@pytest.mark.rule("provider-api/lifetime-router-enforced")
def test_a_router_class_skips_the_lifetime_test_as_not_claimed_and_a_provider_class_runs_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    without_the_wait(monkeypatch)
    ran = run_tests(TimedProvider(), TestOptions(tests=("contract.lifetime_ends",)))
    assert [row["result"] for row in ran["tests"]] == ["passed"]
    assert ran.lines[0] == "contract.lifetime_ends passed"

    class Routed(TimedProvider, manifest=False):
        enforced_by = "router"

        async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
            assert request.lifetime_seconds != 60, (
                "the lifetime check is not run for a router class"
            )
            return await super().create(request, idempotency_key=idempotency_key)

    routed = Routed()
    skipped = run_tests(routed, TestOptions(tests=("contract.lifetime_ends",)))
    (row,) = skipped["tests"]
    assert row["result"] == "not_run" and row["reason"].startswith("not_claimed: ")
    assert skipped.lines[0] == "contract.lifetime_ends not_claimed"
    assert skipped.all_passed  # not claimed is neither a pass nor a failure
    jsonschema.validate(
        json.loads(json.dumps(skipped)),
        json.loads((ROOT / "spec" / "report-schema.json").read_text()),
    )


def test_the_lifetime_enforcer_round_trips_on_the_wire_and_defaults_to_the_provider() -> None:
    discovery = example(Discovery)
    assert discovery.classes[0].lifetime_enforced_by == "provider"
    assert "lifetime_enforced_by" not in to_json(discovery)["classes"][0]
    routed = dataclasses.replace(
        discovery,
        classes=[
            dataclasses.replace(discovery.classes[0], lifetime_enforced_by="router"),
            *discovery.classes[1:],
        ],
    )
    wire = to_json(routed)
    assert wire["classes"][0]["lifetime_enforced_by"] == "router"
    assert from_json(Discovery, wire).classes[0].lifetime_enforced_by == "router"


def test_ordered_sessions_round_trips_and_defaults_to_nothing() -> None:
    discovery = example(Discovery)
    assert discovery.classes[0].ordered_sessions is False
    assert "ordered_sessions" not in to_json(discovery)["classes"][0]
    stated = dataclasses.replace(
        discovery,
        classes=[
            dataclasses.replace(discovery.classes[0], ordered_sessions=True),
            *discovery.classes[1:],
        ],
    )
    wire = to_json(stated)
    assert wire["classes"][0]["ordered_sessions"] is True
    assert from_json(Discovery, wire).classes[0].ordered_sessions is True


def test_memory_totals_untrusted_round_trips_and_defaults_to_nothing() -> None:
    discovery = example(Discovery)
    assert discovery.classes[0].memory_totals_untrusted is False
    assert "memory_totals_untrusted" not in to_json(discovery)["classes"][0]
    stated = dataclasses.replace(
        discovery,
        classes=[
            dataclasses.replace(discovery.classes[0], memory_totals_untrusted=True),
            *discovery.classes[1:],
        ],
    )
    wire = to_json(stated)
    assert wire["classes"][0]["memory_totals_untrusted"] is True
    assert from_json(Discovery, wire).classes[0].memory_totals_untrusted is True


@pytest.mark.rule("provider-api/discovery-within-static")
def test_discovery_within_static_row_passes_fails_and_skips() -> None:
    row = ("contract.discovery_within_static",)
    absent = run_tests(ContractProvider(), TestOptions(tests=row))
    # No static discovery stated: the row cannot apply, so it is `not_run` and the run passes.
    assert [(r["result"], r.get("reason")) for r in absent["tests"]] == [
        ("not_run", NO_STATIC_DISCOVERY)
    ]
    assert absent.all_passed

    class Stated(ContractProvider, manifest=False):
        extra_region = False

        @classmethod
        def static_discovery(cls) -> Discovery:
            return asyncio.run(ContractProvider().discovery())

        async def discovery(self) -> Discovery:
            found = await super().discovery()
            if not self.extra_region:
                return found
            first = found.classes[0]
            wider = dataclasses.replace(first, resources={**first.resources, "regions": ["zz"]})
            return dataclasses.replace(found, classes=[wider, *found.classes[1:]])

    passed = run_tests(Stated(), TestOptions(tests=row))
    assert [r["result"] for r in passed["tests"]] == ["passed"]

    class Wider(Stated, manifest=False):
        extra_region = True

    failed = run_tests(Wider(), TestOptions(tests=row))
    assert [r["result"] for r in failed["tests"]] == ["differs"]


@pytest.mark.rule("provider-api/discovery-within-static")
def test_discovery_within_static_over_http_is_not_applicable_and_the_run_passes() -> None:
    """A URL target is the live suite's form: the served process's own word cannot set its
    ceiling, so the row is `not_run` with a reason the run does not count, and the `test`
    command's all-passed gate (its exit-0 condition) holds."""
    app = create_app(ContractProvider)
    provider = HttpProvider(
        "https://provider.test", "k", transport=httpx.ASGITransport(app), strict=True
    )
    report = run_tests(provider, TestOptions(tests=("contract.discovery_within_static",)))
    assert [(r["result"], r.get("reason")) for r in report["tests"]] == [
        ("not_run", NO_STATIC_DISCOVERY)
    ]
    assert report.all_passed


def test_reports_dir_names_one_class_and_one_selection(tmp_path: Path) -> None:
    suite_args = argparse.Namespace
    named = cli._report_name("baseline", {"tests": [{"class": "box"}, {"class": "box"}]})
    assert named == "tester-box-baseline.json"
    with pytest.raises(cli._InputError, match="one class per report"):
        cli._report_name("core", {"tests": [{"class": "a"}, {"class": "b"}]})
    assert cli._report_suite(suite_args(reports_dir=None, quick=False, test=[])) is None
    assert cli._report_suite(suite_args(reports_dir="d", quick=False, test=[])) == "core"
    assert cli._report_suite(suite_args(reports_dir="d", quick=False, test=["coverage."])) == (
        "coverage"
    )
    for quick, selection in ((True, []), (False, ["contract."]), (False, ["baseline.", "x"])):
        with pytest.raises(cli._InputError):
            cli._report_suite(suite_args(reports_dir="d", quick=quick, test=selection))
    out = tmp_path / "kept"
    assert (
        main(
            [
                "test",
                "http://127.0.0.1:9",
                "--credential",
                "token=SPS_SET",
                "--quick",
                "--reports-dir",
                str(out),
            ]
        )
        == 1
    )
    assert not out.exists()


def test_a_coverage_row_for_a_knob_value_not_claimed_stays_out_of_an_explicit_selection() -> None:
    """`coverage.<section>.` rows belong to their section: `runs_entrypoint.false` is not run
    for a class whose variants all claim `runs_entrypoint: true`."""
    claimed = with_gates(
        {"custom_images": {"source": "oci", "prepared": True, "runs_entrypoint": True}}
    )
    chosen = {
        test.id
        for test in select_tests(
            shared_suite(),
            claimed,
            TestOptions(
                tests=[
                    "coverage.custom_images.runs_entrypoint",
                    "coverage.custom_images.prepare.size",
                ]
            ),
        ).tests
    }
    assert chosen == {
        "coverage.custom_images.runs_entrypoint.true",
        "coverage.custom_images.prepare.size",
    }


def test_a_claimed_section_with_only_coverage_rows_runs_them_by_default() -> None:
    """`tcp_ports` has no `suite.yaml` test: its coverage row runs for a class that claims at
    least what it proves (two ports, TLS none), so the section is not `not_run` with no test."""

    def chosen(gates: dict[str, object]) -> set[str]:
        selected = select_tests(shared_suite(), with_gates(gates), TestOptions()).tests
        return {test.id for test in selected if test.id.startswith("coverage.")}

    ports = {"tls": "none", "max_tcp_ports": {"at_least": 4}}
    assert chosen({"tcp_ports": ports}) == {"coverage.tcp_ports.none"}
    assert chosen({"tcp_ports": {"tls": "none", "max_tcp_ports": 10}}) == {
        "coverage.tcp_ports.none"
    }
    assert chosen({"tcp_ports": {"tls": "none", "max_tcp_ports": 1}}) == set()  # fewer than two
    assert chosen({"tcp_ports": {"tls": "tls", "max_tcp_ports": 8}}) == set()  # not TLS none
    assert chosen({"snapshots": {"keeps": "files_only"}}) == set()  # sections with tests unchanged


def test_driver_cannot_run_an_end_state_1_0_cannot_name(
    driver: ProviderDriver,
) -> None:
    """`at_end: stopped` is not a 1.0 value (destroyed | paused): sent over HTTP it was a
    `WireError`, so the driver reads the request as not applicable and sends nothing."""
    with pytest.raises(NotRun):
        driver.call("create", None, {"at_end": "stopped"})


def _cost_discovery(spec_version: str, *, cost: bool) -> Discovery:
    discovery = example(Discovery)
    limits = (
        discovery.limits
        if cost
        else dataclasses.replace(discovery.limits, cost_final_within_seconds=None)
    )
    return dataclasses.replace(discovery, spec_version=spec_version, limits=limits)


@pytest.mark.rule("provider-api/cost-required")
@pytest.mark.parametrize(
    ("spec_version", "required"), [("1.0", False), ("1.1", True), ("1.12", True)]
)
def test_a_provider_that_states_1_1_or_later_must_offer_cost(
    spec_version: str, required: bool
) -> None:
    assert cost_required(_cost_discovery(spec_version, cost=False)) is required


@pytest.mark.rule("provider-api/cost-required")
def test_a_run_keeps_the_cost_tests_of_a_1_1_provider_that_offers_no_cost() -> None:
    def chosen(spec_version: str) -> set[str]:
        discovery = _cost_discovery(spec_version, cost=False)
        selection = select_tests(shared_suite(), discovery, TestOptions())
        return {test.id for test in selection.tests if test.id.startswith(COST_TESTS)}

    assert "contract.cost_final" in chosen("1.1")
    assert chosen("1.0") == set()


@pytest.mark.rule("provider-api/cost-required")
@pytest.mark.parametrize(
    ("spec_version", "status", "passes"), [("1.0", "unsupported", True), ("1.1", "differs", False)]
)
def test_a_1_1_provider_without_cost_fails_the_run(
    spec_version: str, status: str, passes: bool
) -> None:
    class Stated(LocalProvider, manifest=False):
        async def discovery(self) -> Discovery:
            return _cost_discovery(spec_version, cost=False)

    report = run_tests(Stated(), TestOptions(tests=COMMAND_TESTS))
    assert f"operation cost {status}" in report.lines
    assert report.all_passed is passes


def _images_discovery(spec_version: str, *, images: bool) -> Discovery:
    """The example discovery at `spec_version`; with `images` its class offers prepared images
    from an OCI source (contract section 19)."""
    discovery = example(Discovery)
    if not images:
        return dataclasses.replace(discovery, spec_version=spec_version)
    classes = tuple(
        dataclasses.replace(
            item,
            operations=(*item.operations, *tester_module.IMAGE_OPERATIONS),
            gates={**(item.gates or {}), "custom_images": [{"source": "oci", "prepared": True}]},
        )
        for item in discovery.classes
    )
    limits = dataclasses.replace(discovery.limits, image_context_bytes=512 * 1024 * 1024)
    return dataclasses.replace(discovery, spec_version=spec_version, classes=classes, limits=limits)


@pytest.mark.rule("provider-api/images-required")
@pytest.mark.parametrize(
    ("spec_version", "required"), [("1.0", False), ("1.1", False), ("1.2", True), ("1.12", True)]
)
def test_a_provider_that_states_1_2_or_later_must_offer_prepared_images(
    spec_version: str, required: bool
) -> None:
    discovery = _images_discovery(spec_version, images=False)
    assert tester_module.images_required(discovery) is required
    assert bool(tester_module.images_missing(discovery)) is required
    assert tester_module.images_missing(_images_discovery(spec_version, images=True)) == ()


@pytest.mark.rule("provider-api/images-required")
def test_what_a_1_2_class_lacks_is_named_one_class_at_a_time() -> None:
    discovery = _images_discovery("1.2", images=False)
    assert tester_module.images_missing(discovery) == (
        "default: image.prepare, image.get, image.list, image.delete, "
        "custom_images {source: oci, prepared: true}, limits.image_context_bytes",
    )
    # A class that prepares only from a Dockerfile does not prepare BoxRouter's kind of image.
    dockerfile = _images_discovery("1.2", images=True)
    dockerfile = dataclasses.replace(
        dockerfile,
        classes=tuple(
            dataclasses.replace(
                item,
                gates={
                    **(item.gates or {}),
                    "custom_images": [{"source": "dockerfile", "prepared": True}],
                },
            )
            for item in dockerfile.classes
        ),
    )
    assert tester_module.images_missing(dockerfile) == (
        "default: custom_images {source: oci, prepared: true}",
    )


@pytest.mark.rule("provider-api/images-required")
@pytest.mark.parametrize(
    ("spec_version", "line", "passes"),
    [("1.1", None, True), ("1.2", "operation images differs", False)],
)
def test_a_1_2_provider_without_prepared_images_fails_the_run(
    spec_version: str, line: str | None, passes: bool
) -> None:
    class Stated(LocalProvider, manifest=False):
        async def discovery(self) -> Discovery:
            return _images_discovery(spec_version, images=False)

    report = run_tests(Stated(), TestOptions(tests=COMMAND_TESTS))
    shown = [
        entry for entry in report.lines if entry.startswith(("operation images", "images missing"))
    ]
    if line is None:
        assert shown == []
    else:
        assert line in shown
        assert any(entry.startswith("images missing default: image.prepare") for entry in shown)
    assert report.all_passed is passes


@pytest.mark.rule("provider-api/images-required")
def test_the_images_verdict_of_a_1_2_provider_is_its_floor_rows() -> None:
    discovery = _images_discovery("1.2", images=True)
    row = {"id": "images.v1.prepare_oci", "result": "passed", "steps": []}
    assert tester_module.images_status(discovery, [row]) == "passed"
    assert tester_module.images_status(discovery, [{**row, "result": "differs"}]) == "differs"
    assert tester_module.images_status(discovery, []) == "not_run"
    assert tester_module.images_status(_images_discovery("1.1", images=False), [row]) is None
