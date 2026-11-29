# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""`fixture.sandbox_reach`: does a server in one sandbox answer a connection from another?

The fixture starts listeners in `target` and tries them from `neighbour`, a second sandbox of the
same account. `listen_on` chooses the listeners: `loopback` binds `127.0.0.1` and `::1` (rule
`baseline/loopback-private`); `other` binds the wildcard addresses `0.0.0.0` and `::` and every
other address the target finds about itself (rule `facts/inbound-from-sandboxes`). Each listener
answers with this run's nonce, so an answer proves that the neighbour reached that listener of that
sandbox and nothing else.

The neighbour tries every listener port at every address it can discover in either sandbox: the
loopback addresses and `localhost`, both sandboxes' own addresses and gateways, the target's link-
local addresses on each of the neighbour's interfaces, and the target's host name. This finds a
shared network namespace, a shared host address and a flat network between sandboxes.

An answer proves a path; no answer proves nothing, so the observation never claims more than it
saw. Before the neighbour tries, the target confirms that its own listeners answer; when none of
them does, the step is `not_run`. The guest script is `conformance/fixtures/sandbox_reach.py`.

Observation: `answered` (a listener answered the neighbour), `listeners` (how many answered inside
the target) and `attempts` (how many address and port pairs the neighbour tried). No address
reaches the report.
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Mapping
from typing import Any, cast

from sandbox_provider_spec.driver import Driver, NotRun
from sandbox_provider_spec.suite import suite_path

#: The guest script's source, read once.
GUEST_FILE = "fixtures/sandbox_reach.py"

#: The listener kinds of each `listen_on`, and the address each binds (`None`: every address the
#: target finds about itself).
LISTENERS: Mapping[str, tuple[tuple[str, str | None], ...]] = {
    "loopback": (("loopback4", "127.0.0.1"), ("loopback6", "::1")),
    "other": (("wildcard4", "0.0.0.0"), ("wildcard6", "::"), ("interface", None)),  # noqa: S104
}
#: The address inside the target that reaches a wildcard listener of each family.
WILDCARD_INSIDE: Mapping[str, str] = {"0.0.0.0": "127.0.0.1", "::": "::1"}  # noqa: S104
#: The most addresses the neighbour tries, so that a host with many interfaces keeps the step
#: short; a sandbox finds a handful.
MAX_HOSTS = 64
#: How long the listeners serve: longer than every step that follows needs.
SERVE_SECONDS = 300


def _guest() -> str:
    return (suite_path().parent / GUEST_FILE).read_text(encoding="utf-8")


def _run(driver: Driver, sandbox: object, mode: str, config: Mapping[str, object]) -> Any:
    """One guest mode in `sandbox`, its JSON line. A failure of the probe's own machinery is
    `not_run`: it says nothing about the provider."""
    result = driver.call(
        "run",
        sandbox,
        {
            "bash_script": f'python3 -c "$SPS_REACH_GUEST" {mode}',
            "environment": {"SPS_REACH_GUEST": _guest(), "SPS_REACH": json.dumps(dict(config))},
            "timeout_ms": 120_000,
        },
    )
    stdout = result.get("stdout")
    if result.get("exit_code") != 0 or not isinstance(stdout, (str, bytes)):
        raise NotRun(f"sandbox_reach_{mode}_failed")
    lines = (stdout.decode() if isinstance(stdout, bytes) else stdout).strip().splitlines()
    try:
        value = json.loads(lines[-1])
    except (IndexError, json.JSONDecodeError):
        raise NotRun(f"sandbox_reach_{mode}_invalid") from None
    if not isinstance(value, dict):
        raise NotRun(f"sandbox_reach_{mode}_invalid")
    return value


def _strings(value: object) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _hosts(target: Mapping[str, Any], neighbour: Mapping[str, Any]) -> list[str]:
    """Every address the neighbour tries, once each, in a fixed order."""
    hosts = ["127.0.0.1", "::1", "localhost"]
    hosts += _strings(target.get("addresses")) + _strings(target.get("gateways"))
    if isinstance(target.get("hostname"), str) and target["hostname"]:
        hosts.append(target["hostname"])
    hosts += _strings(neighbour.get("addresses")) + _strings(neighbour.get("gateways"))
    interfaces = [name for name in _strings(neighbour.get("interfaces")) if name != "lo"]
    for address in _strings(target.get("addresses")):
        bare, _, scope = address.partition("%")
        if scope:
            hosts += [f"{bare}%{name}" for name in interfaces]
    return list(dict.fromkeys(hosts))[:MAX_HOSTS]


def sandbox_reach(
    driver: Driver, target: object, inputs: Mapping[str, object]
) -> Mapping[str, object]:
    """Start the listeners in `target`, confirm them there and try them from `neighbour`."""
    listen_on = inputs.get("listen_on")
    if listen_on not in LISTENERS:
        raise ValueError("listen_on must be loopback or other")
    neighbour = inputs.get("neighbour")
    if neighbour is None:
        raise ValueError("neighbour must be a sandbox binding")
    nonce = "sps-reach-" + secrets.token_hex(8)
    found = _run(driver, target, "addresses", {})
    ports = secrets.SystemRandom().sample(range(20000, 60000), len(LISTENERS[str(listen_on)]))
    listeners: list[list[object]] = []
    for (kind, address), port in zip(LISTENERS[str(listen_on)], ports, strict=True):
        addresses = [address] if address is not None else _strings(found.get("addresses"))
        listeners += [[kind, item, port] for item in addresses]
    config = {"nonce": nonce, "listeners": listeners, "serve_seconds": SERVE_SECONDS}
    driver.call(
        "process.start",
        target,
        {
            "bash_script": 'exec python3 -c "$SPS_REACH_GUEST" listen',
            "environment": {"SPS_REACH_GUEST": _guest(), "SPS_REACH": json.dumps(config)},
        },
    )
    started = _run(driver, target, "status", {"nonce": nonce})
    bound = [
        (str(entry[1]), entry[2])
        for entry in started.get("listeners") or []
        if isinstance(entry, list) and len(entry) == 4 and entry[3] is True
    ]
    # A wildcard listener is confirmed through the loopback address of its family.
    inside = [[WILDCARD_INSIDE.get(address, address), port] for address, port in bound]
    confirmed = _run(driver, target, "connect", {"nonce": nonce, "targets": inside})
    answered_inside = [item for item in confirmed.get("answers") or [] if isinstance(item, str)]
    if not answered_inside:
        raise NotRun("sandbox_reach_listeners_unconfirmed")
    bound_ports = sorted({cast(int, port) for _, port in bound})
    seen = _run(driver, neighbour, "addresses", {})
    targets = [[host, port] for host in _hosts(found, seen) for port in bound_ports]
    reached = _run(driver, neighbour, "connect", {"nonce": nonce, "targets": targets})
    return {
        "answered": any(isinstance(answer, str) for answer in reached.get("answers") or []),
        "listeners": len(answered_inside),
        "attempts": len(targets),
    }
