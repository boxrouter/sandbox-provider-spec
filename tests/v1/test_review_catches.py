# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The contract rows added from outside-adapter review findings: each failing a provider that
shows the reviewed violation, each passing one that keeps the contract."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_tester import ContractProvider, LocalProvider, example, with_gates

from sandbox_provider_spec import check_digests
from sandbox_provider_spec.v1 import (
    Cost,
    CreateRequest,
    DestroyResult,
    Discovery,
    PreviewLink,
    Sandbox,
    SpsError,
    suite_driver_consistent,
)
from sandbox_provider_spec.v1.suite_driver_stated_values import stated_value_asks
from sandbox_provider_spec.v1.tester import TestOptions, run_tests, shared_suite


def rows(provider: LocalProvider, tests: tuple[str, ...]) -> dict[str, Any]:
    report = run_tests(provider, TestOptions(tests=tests))
    return {str(row["id"]): row for row in report["tests"]}


# --- contract.idempotent_create_after_destroy -------------------------------------------

IDEMPOTENT = "contract.idempotent_create_after_destroy"


def test_a_replay_after_destroy_returns_the_first_sandbox() -> None:
    found = rows(ContractProvider(), (IDEMPOTENT,))
    assert found[IDEMPOTENT]["result"] == "passed", found[IDEMPOTENT]


def test_a_replay_that_makes_a_second_sandbox_is_caught() -> None:
    provider = ContractProvider()
    provider.replay_creates = False
    found = rows(provider, (IDEMPOTENT,))
    assert found[IDEMPOTENT]["result"] == "differs"


# --- contract.create_meets_stated_values ------------------------------------------------

STATED_VALUES = "contract.create_meets_stated_values"


class Stating(ContractProvider, manifest=False):
    """States non-boolean resource facts and keeps the `resources` of every create; `refuses`
    names a fact its create refuses anyway, as a reviewed adapter did."""

    def __init__(self, credentials: Mapping[str, str] | None = None) -> None:
        super().__init__(credentials)
        self.asked: list[dict[str, object]] = []
        self.refuses: set[str] = set()

    async def discovery(self) -> Discovery:
        return with_gates(
            {},
            {
                "kernel": "dedicated",
                "compliance": ["soc2_type2"],
                "data_retention": "none",
                "on_memory_exhausted": "process_killed",
                "egress_ips": ["published_ranges"],
            },
        )

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        self.asked.append(dict(request.resources))
        refused = self.refuses & set(request.resources)
        if refused:
            raise SpsError("unsupported", f"cannot meet resources.{min(refused)}")
        return await super().create(request, idempotency_key=idempotency_key)


def test_the_value_asks_are_the_non_boolean_facts_the_class_states() -> None:
    stated = {
        "kernel": "dedicated",
        "libc": "glibc",
        "root": ["by_default", "sudo"],
        "max_run_seconds": {"at_least": 600},
        "max_gpus": "unlimited",
        "sizes": [{"cpu": 4, "memory_mib": 8192}, {"cpu": 2, "memory_mib": 2048}],
        "extendable_lifetime": True,
        "regions": ["us-east", "eu-west"],
        "file_stream_max_bytes": {"read": {"at_least": 1073741824}, "write": "unknown"},
        "compliance": [],
    }
    assert stated_value_asks(stated) == {
        "kernel": "dedicated",
        "libc": "glibc",
        "root": ["by_default", "sudo"],
        "run_seconds": 600,
        "gpu_count": 1,
        "cpu_min": 2,
        "memory_min_mib": 2048,
        "region": "us-east",
        "file_stream_bytes": {"read": 1073741824},
    }


def test_a_class_that_meets_the_values_it_states_passes() -> None:
    provider = Stating()
    found = rows(provider, (STATED_VALUES,))
    assert found[STATED_VALUES]["result"] == "passed", found[STATED_VALUES]
    asks = [ask for ask in provider.asked if "kernel" in ask]
    assert asks == [
        {
            "arch": ["amd64"],
            "cpu_min": 2,
            "memory_min_mib": 2048,
            "disk_min_mib": 20480,
            "region": "example:us-east",
            "kernel": "dedicated",
            "compliance": ["soc2_type2"],
            "data_retention": "none",
            "on_memory_exhausted": "process_killed",
            "egress_ips": ["published_ranges"],
        }
    ]


def test_a_create_that_refuses_a_stated_value_fails_the_row() -> None:
    provider = Stating()
    provider.refuses = {"kernel"}
    found = rows(provider, (STATED_VALUES,))
    assert (found[STATED_VALUES]["result"], found[STATED_VALUES]["reason"]) == (
        "error",
        "stated_value_refused",
    )


# --- contract.unclaimed_sections_refused ------------------------------------------------

UNCLAIMED_SECTIONS = "contract.unclaimed_sections_refused"
UNCLAIMED_OPS = "contract.unclaimed_operations_refused"
UNCLAIMED_USER = "contract.user_selection_unclaimed"


class Refusing(ContractProvider, manifest=False):
    """Answers `unsupported` to every requirement section and `user` knob its classes do not
    claim, and serves no optional operation it does not claim."""


def test_a_provider_that_refuses_unclaimed_sections_passes() -> None:
    found = rows(Refusing(), (UNCLAIMED_SECTIONS,))
    assert found[UNCLAIMED_SECTIONS]["result"] == "passed", found[UNCLAIMED_SECTIONS]


def test_a_provider_that_creates_from_an_unclaimed_section_is_listed() -> None:
    """A create with a section the class does not claim makes nothing; one that is accepted
    is `error` with the served section named."""
    found = rows(LocalProvider(), (UNCLAIMED_SECTIONS,))
    assert found[UNCLAIMED_SECTIONS]["result"] == "error"
    assert "unclaimed_section_served" in str(found[UNCLAIMED_SECTIONS]["reason"])
    assert "fuse_mount" in str(found[UNCLAIMED_SECTIONS]["reason"])


def test_a_provider_serving_no_unclaimed_operation_passes() -> None:
    """`LocalProvider` serves no operation beyond the ones its example classes claim."""
    found = rows(LocalProvider(), (UNCLAIMED_OPS,))
    assert found[UNCLAIMED_OPS]["result"] == "passed", found[UNCLAIMED_OPS]


class Serving(LocalProvider, manifest=False):
    """Accepts a `preview.link` although no class claims `previews`."""

    async def preview_link(
        self,
        sandbox_id: str,
        port: int,
        *,
        access: Any = "public",
        lifetime_seconds: int | None = None,
    ) -> PreviewLink:
        return example(PreviewLink)


def test_an_unclaimed_operation_that_is_served_is_listed() -> None:
    found = rows(Serving(), (UNCLAIMED_OPS,))
    assert (found[UNCLAIMED_OPS]["result"], found[UNCLAIMED_OPS]["reason"]) == (
        "error",
        "unclaimed_op_served:preview.link",
    )


class UserRefusing(Refusing, manifest=False):
    """Refuses a `user` on every operation, as a class without `user_selection` claims must."""

    async def run(self, sandbox_id: str, request: Any) -> Any:  # type: ignore[override]  # an older provider: no idempotency_key
        if request.user is not None:
            raise SpsError("unsupported", "user_selection is not claimed")
        return await super().run(sandbox_id, request)

    async def files_write(self, sandbox_id: str, path: str, data: Any, **kwargs: Any) -> Any:
        if kwargs.get("user") is not None:
            raise SpsError("unsupported", "user_selection is not claimed")
        return await super().files_write(sandbox_id, path, data, **kwargs)

    async def process_start(self, sandbox_id: str, request: Any) -> Any:
        if request.user is not None:
            raise SpsError("unsupported", "user_selection is not claimed")
        return await super().process_start(sandbox_id, request)


def test_a_provider_refusing_an_unclaimed_user_passes() -> None:
    found = rows(UserRefusing(), (UNCLAIMED_USER,))
    assert found[UNCLAIMED_USER]["result"] == "passed", found[UNCLAIMED_USER]


def test_a_provider_serving_an_unclaimed_user_is_listed() -> None:
    found = rows(LocalProvider(), (UNCLAIMED_USER,))
    assert found[UNCLAIMED_USER]["result"] == "error"
    assert "unclaimed_user_served" in str(found[UNCLAIMED_USER]["reason"])
    assert "run.user" in str(found[UNCLAIMED_USER]["reason"])


# --- contract.destroy_consistent --------------------------------------------------------

DESTROY_CONSISTENT = "contract.destroy_consistent"


def test_an_accepted_destroy_that_ends_the_sandbox_passes() -> None:
    found = rows(ContractProvider(), (DESTROY_CONSISTENT,))
    assert found[DESTROY_CONSISTENT]["result"] == "passed", found[DESTROY_CONSISTENT]


class RefuseDestroy(ContractProvider, manifest=False):
    """Refuses `destroy` while the sandbox still runs: the report is `refused`, honestly."""

    async def destroy(self, sandbox_id: str) -> DestroyResult:  # type: ignore[override]  # pylint: disable=arguments-differ
        raise SpsError("conflict", "still shutting down")


def test_a_refused_destroy_that_leaves_the_sandbox_passes() -> None:
    found = rows(RefuseDestroy(), (DESTROY_CONSISTENT,))
    assert found[DESTROY_CONSISTENT]["result"] == "passed", found[DESTROY_CONSISTENT]


class ZombieDestroy(ContractProvider, manifest=False):
    """Reports `destroyed` but the sandbox still runs commands."""

    async def destroy(self, sandbox_id: str) -> DestroyResult:  # type: ignore[override]  # pylint: disable=arguments-differ
        await self.get(sandbox_id)
        return DestroyResult(sandbox_id=sandbox_id, state="destroyed")


def test_an_accepted_destroy_that_leaves_the_sandbox_running_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The settle window is faked so the row does not wait real seconds."""
    monkeypatch.setattr(suite_driver_consistent, "DESTROY_SETTLE_SECONDS", 2)
    found = rows(ZombieDestroy(), (DESTROY_CONSISTENT,))
    assert (found[DESTROY_CONSISTENT]["result"], found[DESTROY_CONSISTENT]["reason"]) == (
        "error",
        "destroy_accepted_but_alive",
    )


# --- contract.labels_max ----------------------------------------------------------------


def test_a_create_with_all_32_labels_is_kept_verbatim() -> None:
    found = rows(ContractProvider(), ("contract.labels_max",))
    assert found["contract.labels_max"]["result"] == "passed", found["contract.labels_max"]


class LabelDropping(ContractProvider, manifest=False):
    """Keeps only 30 labels of a create, as a provider with a native limit does."""

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        if len(request.labels) > 30:
            request = dataclasses.replace(request, labels=dict(list(request.labels.items())[:30]))
        return await super().create(request, idempotency_key=idempotency_key)


def test_a_provider_dropping_a_label_fails_labels_max() -> None:
    found = rows(LabelDropping(), ("contract.labels_max",))
    assert found["contract.labels_max"]["result"] == "differs"


# --- contract.argv_element_limit, contract.environment_limit ----------------------------


def test_a_32000_byte_argv_element_reaches_the_program() -> None:
    found = rows(LocalProvider(), ("contract.argv_element_limit",))
    assert found["contract.argv_element_limit"]["result"] == "passed", found[
        "contract.argv_element_limit"
    ]


class ArgvRefusing(LocalProvider, manifest=False):
    """Refuses an argv element over 4000 characters, as the reviewed adapter did."""

    async def run(self, sandbox_id: str, request: Any) -> Any:  # type: ignore[override]  # an older provider: no idempotency_key
        if any(len(arg) > 4000 for arg in request.argv):
            raise SpsError("invalid_request", "argument too long")
        return await super().run(sandbox_id, request)


def test_a_provider_capping_argv_below_the_floor_fails() -> None:
    found = rows(ArgvRefusing(), ("contract.argv_element_limit",))
    assert found["contract.argv_element_limit"]["result"] == "error"


def test_an_environment_at_the_floor_reaches_the_sandbox() -> None:
    found = rows(LocalProvider(), ("contract.environment_limit",))
    assert found["contract.environment_limit"]["result"] == "passed", found[
        "contract.environment_limit"
    ]


class EnvDropping(LocalProvider, manifest=False):
    """Drops the environment of a create."""

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        box = await super().create(request, idempotency_key=idempotency_key)
        self.environment = {}
        return box


def test_a_provider_dropping_environment_fails() -> None:
    found = rows(EnvDropping(), ("contract.environment_limit",))
    assert found["contract.environment_limit"]["result"] == "differs"


# --- contract.run_output_limit, contract.output_utf8 ------------------------------------

OUTPUT_LIMIT = "contract.run_output_limit"


class Honest(LocalProvider, manifest=False):
    """Bounds run output at `output_limit_bytes` and flags the truncation."""

    async def run(self, sandbox_id: str, request: Any) -> Any:  # type: ignore[override]  # an older provider: no idempotency_key
        result = await super().run(sandbox_id, request)
        limit = request.output_limit_bytes
        return dataclasses.replace(
            result,
            stdout=result.stdout.encode()[:limit].decode(),
            stderr=result.stderr.encode()[:limit].decode(),
            stdout_truncated=len(result.stdout.encode()) > limit,
            stderr_truncated=len(result.stderr.encode()) > limit,
        )


def test_output_past_the_limit_is_a_truncated_result() -> None:
    found = rows(Honest(), (OUTPUT_LIMIT,))
    assert found[OUTPUT_LIMIT]["result"] == "passed", found[OUTPUT_LIMIT]


def test_a_provider_ignoring_the_limit_is_caught() -> None:
    found = rows(LocalProvider(), (OUTPUT_LIMIT,))
    assert found[OUTPUT_LIMIT]["result"] == "differs"


class TooLarge(LocalProvider, manifest=False):
    """Answers `too_large` after the command ran, as the reviewed adapter did."""

    async def run(self, sandbox_id: str, request: Any) -> Any:  # type: ignore[override]  # an older provider: no idempotency_key
        result = await super().run(sandbox_id, request)
        if len(result.stdout.encode()) > request.output_limit_bytes:
            raise SpsError("too_large", "output exceeds the limit")
        return result


def test_a_caller_fault_code_for_provider_output_is_named() -> None:
    found = rows(TooLarge(), (OUTPUT_LIMIT,))
    assert (found[OUTPUT_LIMIT]["result"], found[OUTPUT_LIMIT]["reason"]) == (
        "error",
        "output_limit_caller_fault:too_large",
    )


def test_run_and_process_output_decode_utf8_wholesale() -> None:
    found = rows(LocalProvider(), ("contract.output_utf8",))
    assert found["contract.output_utf8"]["result"] == "passed", found["contract.output_utf8"]


class ArgvRecording(LocalProvider, manifest=False):
    """Records every `RunRequest.argv` the suite sends."""

    def __init__(self, credentials: Mapping[str, str] | None = None) -> None:
        super().__init__(credentials)
        self.argvs: list[list[str]] = []

    async def run(self, sandbox_id: str, request: Any) -> Any:  # type: ignore[override]  # an older provider: no idempotency_key
        self.argvs.append(list(request.argv))
        return await super().run(sandbox_id, request)


def test_the_utf8_command_asks_for_no_shell_escape() -> None:
    """`argv` carries the literal `€`: a guest `/bin/bash` without `\\u` escapes still runs it."""
    provider = ArgvRecording()
    found = rows(provider, ("contract.output_utf8",))
    assert found["contract.output_utf8"]["result"] == "passed", found["contract.output_utf8"]
    sent = [element for argv in provider.argvs for element in argv]
    assert sent, "run.utf8_output sent no argv"
    assert not any("\\u" in element for element in sent), sent


# --- contract.files_write_directory -----------------------------------------------------

WRITE_DIR = "contract.files_write_directory"


class DirRefusing(LocalProvider, manifest=False):
    """Answers `invalid_request` to a `files.write` on a directory."""

    async def files_write(self, sandbox_id: str, path: str, data: Any, **kwargs: Any) -> Any:
        if Path(path).is_dir():
            raise SpsError("invalid_request", "path is a directory")
        return await super().files_write(sandbox_id, path, data, **kwargs)


def test_a_write_onto_a_directory_is_refused() -> None:
    found = rows(DirRefusing(), (WRITE_DIR,))
    assert found[WRITE_DIR]["result"] == "passed", found[WRITE_DIR]


def test_a_write_onto_a_directory_with_a_wrong_code_fails() -> None:
    found = rows(LocalProvider(), (WRITE_DIR,))
    assert found[WRITE_DIR]["result"] == "error"
    assert "directory_write_wrong_code" in str(found[WRITE_DIR]["reason"])


# --- contract.files_read_directory ------------------------------------------------------

READ_DIR = "contract.files_read_directory"


class DirReadRefusing(LocalProvider, manifest=False):
    """Answers `invalid_request` to a `files.read` of a directory."""

    async def files_read(self, sandbox_id: str, path: str) -> Any:
        if Path(path).is_dir():
            raise SpsError("invalid_request", "path is a directory")
        return await super().files_read(sandbox_id, path)


def test_a_read_of_a_directory_is_refused() -> None:
    found = rows(DirReadRefusing(), (READ_DIR,))
    assert found[READ_DIR]["result"] == "passed", found[READ_DIR]


def test_a_read_of_a_directory_with_a_wrong_code_fails() -> None:
    found = rows(LocalProvider(), (READ_DIR,))
    assert found[READ_DIR]["result"] == "error"


# --- contract.cost_priced_from_discovery -------------------------------------------------

PRICED = "contract.cost_priced_from_discovery"


def test_cost_lines_that_discovery_prices_pass() -> None:
    """`LocalProvider`'s example cost is priced by its example class's prices."""
    found = rows(ContractProvider(), (PRICED,))
    assert found[PRICED]["result"] == "passed", found[PRICED]


class Unpriced(ContractProvider, manifest=False):
    """Reports a cost line in a unit discovery does not price, as the reviewed adapter did."""

    async def cost(self, sandbox_id: str, *, created_at: datetime | None = None) -> Cost:
        return dataclasses.replace(
            example(Cost),
            sandbox_id=sandbox_id,
            lines=(
                dataclasses.replace(
                    example(Cost).lines[0],
                    unit="gb_hour",
                    amount_usd=Decimal("0.00336"),
                ),
            ),
        )


def test_a_cost_line_in_an_unpriced_unit_is_listed() -> None:
    found = rows(Unpriced(), (PRICED,))
    assert (found[PRICED]["result"], found[PRICED]["reason"]) == (
        "error",
        "cost_line:unpriced:cpu:gb_hour",
    )


# --- digests ----------------------------------------------------------------------------

NEW_MODULES = (
    "v1/suite_driver_stated_values.py",
    "v1/suite_driver_unclaimed.py",
    "v1/suite_driver_limits.py",
    "v1/suite_driver_consistent.py",
)

NEW_ROWS = {
    IDEMPOTENT,
    STATED_VALUES,
    UNCLAIMED_SECTIONS,
    UNCLAIMED_OPS,
    UNCLAIMED_USER,
    DESTROY_CONSISTENT,
    "contract.labels_max",
    "contract.argv_element_limit",
    "contract.environment_limit",
    OUTPUT_LIMIT,
    "contract.output_utf8",
    WRITE_DIR,
    PRICED,
}


def test_only_the_new_rows_digest_the_new_modules() -> None:
    """Rows that digest a new module are the ones that name a new step; rows made only of the
    base driver's operations (`labels_max`, `idempotent_create_after_destroy`) digest nothing
    new, and no row outside this change's set digests a new module."""
    moved = {
        test.id
        for test in shared_suite().tests
        if set(NEW_MODULES) & set(check_digests.test_dependencies(test))
    }
    assert moved == NEW_ROWS - {IDEMPOTENT, "contract.labels_max"}
