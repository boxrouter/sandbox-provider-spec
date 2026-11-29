# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The 1.0 driver with the `create.stated_values` step.

`create.stated_facts` covers the yes-or-no resource facts, but a router's create also names the
non-boolean asks a match produced: the `kernel`, `package_manager` and `libc` of a no-image
create, `outbound_traffic` kinds, `arch`, a `region`, the `run_seconds` and `process_seconds` a
workload needs and the `sizes` it pays for. A class whose discovery states one of these meets
the ask (the "It fits when" column of `vocabulary.md`), so a create that asks it is not refused.

The step is a subclass of its own, as `create.stated_facts` is: only the
`contract.create_meets_stated_values` row digests this module.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sandbox_provider_spec.driver import Inputs, NativeFailure, NotRun, Observation, Unsupported
from sandbox_provider_spec.v1.suite_driver_allocation import AllocationDriver

#: Why the step does not run for a class that states none of the facts it asks (the tester does
#: not count it).
NO_STATED_VALUE = "the class states no non-boolean resource fact a create can ask"

#: `resources` fields whose ask is the value or list the class's `resources` declares, under the
#: "one or a list" and "every kind it needs" asks of `vocabulary.md`.
_LISTED = frozenset(
    {
        "kernel",
        "arch",
        "root",
        "kernel_features",
        "outbound_traffic",
        "outbound_ip_families",
        "compliance",
        "egress_ips",
        "on_memory_exhausted",
        "data_retention",
        "inbound_from_sandboxes",
        "package_manager",
        "libc",
    }
)

#: `resources` fields whose ask is a bound the class's `resources` declares, under the
#: "the maximum is at least that" and "the declared value is at least that" asks.
_BOUNDED = {
    "run_seconds": "max_run_seconds",
    "process_seconds": "max_process_seconds",
    "paused_retention_seconds": "paused_retention_seconds",
    "disk_min_mib": "disk_mib",
}

#: Facts named for a declared bound that no request asks.
_UNLIMITED_ASK = 86400


def _bound(value: object) -> int | float | None:
    """The ask a declared bound makes: the number itself, `at_least`'s number, or any number for
    `unlimited`. `unknown` and other shapes ask nothing."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, Mapping):
        bound = value.get("at_least")
        return bound if isinstance(bound, (int, float)) and not isinstance(bound, bool) else None
    if value == "unlimited":
        return _UNLIMITED_ASK
    return None


def _smallest_size(sizes: object) -> Mapping[str, object] | None:
    """The smallest declared `{cpu, memory_mib}` size: a create that asks its shape fits it."""
    if not isinstance(sizes, (list, tuple)) or not sizes:
        return None
    shapes = [
        entry
        for entry in sizes
        if isinstance(entry, Mapping)
        and isinstance(entry.get("cpu"), (int, float))
        and not isinstance(entry.get("cpu"), bool)
        and isinstance(entry.get("memory_mib"), (int, float))
        and not isinstance(entry.get("memory_mib"), bool)
    ]
    if not shapes:
        return None
    return min(shapes, key=lambda entry: (entry["cpu"], entry["memory_mib"]))


def stated_value_asks(resources: Mapping[str, object]) -> dict[str, Any]:
    """The non-boolean `resources` asks of a create that a class meets by its own statement, in
    the request's own names (the "A request asks" column of `vocabulary.md`)."""
    asks: dict[str, Any] = {}
    for field in sorted(_LISTED):
        stated = resources.get(field)
        if stated is not None and stated != "unknown" and stated != []:
            asks[field] = stated
    for field, fact in _BOUNDED.items():
        bound = _bound(resources.get(fact))
        if bound is not None:
            asks[field] = bound
    size = _smallest_size(resources.get("sizes"))
    if size is not None:
        asks["cpu_min"], asks["memory_min_mib"] = size["cpu"], size["memory_mib"]
    regions = resources.get("regions")
    if isinstance(regions, (list, tuple)) and regions and isinstance(regions[0], str):
        asks["region"] = regions[0]
    gpus, max_gpus = resources.get("gpus"), _bound(resources.get("max_gpus"))
    if isinstance(gpus, (list, tuple)) and gpus:
        asks["gpu_model"] = gpus[0]
    if max_gpus is not None and max_gpus >= 1:
        asks["gpu_count"] = 1
    stream = resources.get("file_stream_max_bytes")
    if isinstance(stream, Mapping):
        named = {
            direction: bound
            for direction in ("read", "write")
            if (bound := _bound(stream.get(direction))) is not None
        }
        if named:
            asks["file_stream_bytes"] = named
    return asks


class StatedValuesDriver(AllocationDriver):
    """The tester's driver plus the `create.stated_values` step."""

    def create_stated_values(self, target: object, inputs: Inputs) -> Observation:
        """Create once with every non-boolean resource ask the class's own statement meets. A
        refusal as `unsupported` is the failure `stated_value_refused`: the class stated that it
        meets the ask."""
        del target, inputs
        if self.class_resources is None:
            raise NotRun("discovery_not_read")
        asks = stated_value_asks(self.class_resources)
        if not asks:
            raise NotRun(NO_STATED_VALUE)
        body: dict[str, Any] = {"resources": asks}
        timer = self.class_resources.get("lifetime_timer")
        if isinstance(timer, Mapping):
            minimum = _bound(timer.get("min_seconds"))
            if minimum is not None:
                body["lifetime_seconds"] = int(max(minimum, 300))
        try:
            return self.create(None, body)
        except Unsupported:
            raise NativeFailure("stated_value_refused") from None
