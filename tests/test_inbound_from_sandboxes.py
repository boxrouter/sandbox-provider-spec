# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The `inbound_from_sandboxes` fact, the `baseline/loopback-private` rule and the
`fixture.sandbox_reach` step that checks both."""

from __future__ import annotations

import copy
import json
import os
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

import sandbox_provider_spec
from sandbox_provider_spec import sandbox_reach
from sandbox_provider_spec.driver import Driver, Inputs, NotRun, Observation
from sandbox_provider_spec.matcher.declaration import build_declaration
from sandbox_provider_spec.matcher.matching import fit_resources
from sandbox_provider_spec.matcher.registry import Registry
from sandbox_provider_spec.matcher.request import Request
from sandbox_provider_spec.suite import read_suite
from sandbox_provider_spec.v1 import Discovery, _spec_files, from_json, to_json
from sandbox_provider_spec.v1.tester import (
    INBOUND_NOT_STATED,
    INBOUND_TEST,
    TestOptions,
    not_claimed_tests,
    select_tests,
)

QUOTE = {"source": "https://example.invalid/security", "read": "2026-11-29", "quote": "Stated."}


class LocalDriver(Driver):
    """Runs both "sandboxes" on this machine, so they share one network namespace, as sandboxes
    that are only processes on one host do. `isolated` makes the neighbour try ports nothing
    listens on, as a neighbour that cannot reach the target would see."""

    def __init__(self, *, isolated: bool = False, start: bool = True) -> None:
        super().__init__()
        self.isolated = isolated
        self.start = start
        self.processes: list[subprocess.Popen[bytes]] = []

    def _environment(self, inputs: Inputs) -> dict[str, str]:
        environment = os.environ.copy()
        environment.update(cast(dict[str, str], inputs["environment"]))
        return environment

    def run(self, target: object, inputs: Inputs) -> Observation:
        environment = self._environment(inputs)
        if str(inputs["bash_script"]).endswith(" addresses"):
            # This machine's own interfaces stand in for none: the loopback and wildcard
            # listeners are what the shared namespace exposes.
            found = {"addresses": [], "gateways": [], "hostname": "", "interfaces": ["lo"]}
            return {"exit_code": 0, "stdout": json.dumps(found).encode()}
        if self.isolated and target == "neighbour" and "connect" in str(inputs["bash_script"]):
            config = json.loads(environment["SPS_REACH"])
            config["targets"] = [[host, port + 1] for host, port in config["targets"]]
            environment["SPS_REACH"] = json.dumps(config)
        result = subprocess.run(
            ["bash", "-c", str(inputs["bash_script"])],
            capture_output=True,
            env=environment,
            timeout=cast(int, inputs["timeout_ms"]) / 1000,
            check=False,
        )
        return {"exit_code": result.returncode, "stdout": result.stdout}

    def process_start(self, target: object, inputs: Inputs) -> Observation:
        del target
        if self.start:
            self.processes.append(
                subprocess.Popen(
                    ["bash", "-c", str(inputs["bash_script"])],
                    env=self._environment(inputs),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            )
        return {"identity": "listener"}

    def stop(self) -> None:
        for process in self.processes:
            process.kill()
            process.wait(timeout=10)


@pytest.fixture
def local() -> Iterator[Any]:
    made: list[LocalDriver] = []

    def make(**options: Any) -> LocalDriver:
        made.append(LocalDriver(**options))
        return made[-1]

    yield make
    for driver in made:
        driver.stop()


@pytest.mark.rule("baseline/loopback-private")
@pytest.mark.parametrize("listen_on", ["loopback", "other"])
def test_a_neighbour_that_shares_the_network_reaches_every_listener(
    local: Any, listen_on: str
) -> None:
    result = sandbox_reach.sandbox_reach(
        local(), "box", {"listen_on": listen_on, "neighbour": "neighbour"}
    )
    assert result["answered"] is True
    assert cast(int, result["listeners"]) >= 1


@pytest.mark.rule("facts/inbound-from-sandboxes")
@pytest.mark.parametrize("listen_on", ["loopback", "other"])
def test_a_neighbour_that_reaches_no_listener_is_not_answered(local: Any, listen_on: str) -> None:
    result = sandbox_reach.sandbox_reach(
        local(isolated=True), "box", {"listen_on": listen_on, "neighbour": "neighbour"}
    )
    assert result["answered"] is False
    assert cast(int, result["attempts"]) >= 3


def test_listeners_that_never_answer_inside_the_target_say_nothing(local: Any) -> None:
    with pytest.raises(NotRun, match="sandbox_reach_listeners_unconfirmed"):
        sandbox_reach.sandbox_reach(
            local(start=False), "box", {"listen_on": "loopback", "neighbour": "neighbour"}
        )


def test_the_step_names_its_listeners_and_neighbour(local: Any) -> None:
    with pytest.raises(ValueError, match="listen_on"):
        sandbox_reach.sandbox_reach(local(), "box", {"listen_on": "all", "neighbour": "n"})
    with pytest.raises(ValueError, match="neighbour"):
        sandbox_reach.sandbox_reach(local(), "box", {"listen_on": "loopback"})


def test_the_rows_use_the_step_and_prove_only_none() -> None:
    tests = {test.id: test for test in read_suite().tests}
    assert "baseline.loopback_private" in read_suite().baseline_ids
    assert tests["baseline.loopback_private"].proves == ()
    assert list(tests[INBOUND_TEST].proves) == [
        {"fact": "resources.inbound_from_sandboxes", "value": "none"}
    ]


EXAMPLE = (
    Path(__file__).resolve().parents[1] / "spec" / "provider-api-1.0-examples" / "Discovery.json"
)


def _discovery(**facts: Any) -> Discovery:
    """The example discovery with these facts added to its first class."""
    document = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    document["classes"][0]["resources"].update(facts)
    return from_json(Discovery, document)


@pytest.mark.parametrize(
    ("stated", "left_out"),
    [
        (None, True),
        ("same_account", True),
        ("any_account", True),
        ("unknown", True),
        ("none", False),
    ],
)
def test_the_fact_row_runs_only_on_a_class_that_states_none(
    stated: str | None, left_out: bool
) -> None:
    discovery = _discovery() if stated is None else _discovery(inbound_from_sandboxes=stated)
    omitted = not_claimed_tests(discovery)
    assert (omitted.get(INBOUND_TEST) == INBOUND_NOT_STATED) is left_out


def _declaration(**resources: Any) -> Any:
    return build_declaration(
        {
            "spec": "sandbox-provider-spec/0.1",
            "provider": "fixture",
            "verified": {"sdks": {"test": "1"}},
            "resources": resources,
            "gates": {},
        }
    )


def _fit(declaration: Any, **asked: Any) -> list[str]:
    _, failed = fit_resources(declaration, Request(resources=asked), Registry(), ())
    return [failure["reason"] for _, failure in failed]


@pytest.mark.rule("facts/inbound-from-sandboxes")
@pytest.mark.parametrize(
    ("declared", "asked", "reasons"),
    [
        ("none", "none", []),
        ("none", ["none", "same_account"], []),
        ("same_account", ["none", "same_account"], []),
        ("same_account", "none", ["resource_mismatch"]),
        ("any_account", ["none", "same_account"], ["resource_mismatch"]),
        ("unknown", "none", ["resource_unknown"]),
        (None, "none", ["resource_unknown"]),
        (None, ["none", "same_account", "any_account"], ["resource_unknown"]),
    ],
)
def test_a_request_lists_the_reach_it_accepts(
    declared: str | None, asked: str | list[str], reasons: list[str]
) -> None:
    resources = {} if declared is None else {"inbound_from_sandboxes": declared}
    assert _fit(_declaration(**resources), inbound_from_sandboxes=asked) == reasons


def test_requests_name_catalog_values() -> None:
    for good in ("none", ["none", "same_account"], ["any_account"]):
        request = {"resources": {"inbound_from_sandboxes": good}}
        assert sandbox_provider_spec.check_request(request) == [], request
    for bad in ("unknown", "any", [], ["none", "none"], "isolated"):
        assert sandbox_provider_spec.check_request(
            {"resources": {"inbound_from_sandboxes": bad}}
        ), bad


def _checked(**resources: Any) -> list[str]:
    document = {
        "spec": "sandbox-provider-spec/0.1",
        "provider": "fixture",
        "verified": {"date": "2026-11-29", "sdks": {"test": "1"}},
        "resources": resources,
        "gates": {},
        "evidence": {
            f"resources.{name}": QUOTE for name, value in resources.items() if value != "unknown"
        },
    }
    return sandbox_provider_spec.check_declaration(document).errors


def test_a_declaration_states_a_catalog_value_from_a_dated_quote() -> None:
    for value in ("none", "same_account", "any_account", "unknown"):
        assert _checked(inbound_from_sandboxes=value) == [], value
    assert _checked(inbound_from_sandboxes="isolated")
    assert _checked(inbound_from_sandboxes=["none"])


@pytest.mark.rule("provider-api/unknown-words-left-out")
def test_a_reader_of_an_earlier_minor_leaves_the_fact_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """A reader whose schema does not define the fact keeps the class and every other fact."""
    document = to_json(_discovery(inbound_from_sandboxes="none"))
    current = _spec_files.document

    def earlier(name: str) -> Any:
        found = current(name)
        if name != "declaration-schema.json":
            return found
        found = copy.deepcopy(found)
        del found["properties"]["resources"]["properties"]["inbound_from_sandboxes"]
        return found

    caches = (_spec_files.registry, _spec_files.validator)
    for cached in caches:
        cached.cache_clear()
    monkeypatch.setattr(_spec_files, "document", earlier)
    try:
        read = from_json(Discovery, document)
    finally:
        monkeypatch.undo()
        for cached in caches:
            cached.cache_clear()
    resources = dict(read.classes[0].resources)
    assert "inbound_from_sandboxes" not in resources
    assert resources == {
        key: value
        for key, value in document["classes"][0]["resources"].items()
        if key != "inbound_from_sandboxes"
    }
    assert from_json(Discovery, document).classes[0].resources["inbound_from_sandboxes"] == "none"


def test_the_guest_finds_this_machines_addresses_with_only_python() -> None:
    guest = Path(__file__).resolve().parents[1] / "conformance" / sandbox_reach.GUEST_FILE
    result = subprocess.run(
        ["python3", str(guest), "addresses"], capture_output=True, text=True, timeout=60, check=True
    )
    found = json.loads(result.stdout)
    assert set(found) == {"addresses", "gateways", "hostname", "interfaces"}
    assert not any(address.startswith(("127.", "::1")) for address in found["addresses"])


@pytest.mark.parametrize(
    ("stated", "selected"), [(None, False), ("same_account", False), ("none", True)]
)
def test_a_default_run_selects_the_fact_row_when_a_class_states_none(
    stated: str | None, selected: bool
) -> None:
    discovery = _discovery() if stated is None else _discovery(inbound_from_sandboxes=stated)
    chosen = select_tests(read_suite(), discovery, TestOptions())
    assert (INBOUND_TEST in {test.id for test in chosen.tests}) is selected
