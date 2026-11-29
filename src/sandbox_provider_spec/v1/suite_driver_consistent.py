# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The 1.0 driver with the steps that probe whether results tell the truth.

- `destroy.consistent`: a `destroy` that returns an accepted state ends the sandbox inside the
  usual deadline; a `destroy` that is refused leaves it serving commands
  (`provider-api/destroy-state-honest`).
- `cost.lines_priced`: every `calculated` line of a cost names an `item` and `unit` that the
  class's discovery prices, and its `amount_usd` is the `quantity` times that price
  (`provider-api/cost-priced-from-discovery`).

The steps are subclasses of their own, as `create.stated_facts` is: only the rows that use them
digest this module.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sandbox_provider_spec.driver import (
    Inputs,
    NativeFailure,
    NotRun,
    Observation,
    resource,
)
from sandbox_provider_spec.v1.suite_driver import SandboxHandle
from sandbox_provider_spec.v1.suite_driver_limits import LimitsDriver
from sandbox_provider_spec.v1.types import Price, RunRequest

#: How long an accepted `destroy` may take to end the sandbox before the row fails it.
DESTROY_SETTLE_SECONDS = 30


def _price_key(price: Price) -> tuple[str, str]:
    """The `(item, unit)` a `calculated` cost line matches, both as text."""
    item: Any = price.item
    name = item.value if hasattr(item, "value") else str(item)
    return name, price.unit


def priced_lines(lines: Sequence[Any], prices: Sequence[Price]) -> list[str]:
    """The line problems of a `calculated` cost: `unpriced` for an (item, unit) discovery does
    not price, `mispriced` for an amount that is not quantity times any of its prices."""
    by_key: dict[tuple[str, str], list[Decimal]] = {}
    for price in prices:
        by_key.setdefault(_price_key(price), []).append(price.price_usd)
    problems: list[str] = []
    for line in lines:
        candidates = by_key.get((line.item, line.unit or ""))
        if not candidates:
            problems.append(f"unpriced:{line.item}:{line.unit}")
            continue
        if line.quantity is None or line.amount_usd is None:
            problems.append(f"incomplete:{line.item}")
            continue
        tolerance = Decimal("0.5").scaleb(line.amount_usd.as_tuple().exponent)
        if not any(
            abs(line.amount_usd - line.quantity * price) <= tolerance for price in candidates
        ):
            problems.append(f"mispriced:{line.item}:{line.unit}")
    return problems


class ConsistentDriver(LimitsDriver):
    """The tester's driver plus the `destroy.consistent` and `cost.lines_priced` steps."""

    #: The prices the class a test runs on states (the tester sets it beside `class_resources`),
    #: or None when discovery was not read.
    class_prices: Sequence[Price] | None = None

    def destroy_consistent(self, target: object, inputs: Inputs) -> Observation:
        """One `destroy` attempt on a busy sandbox. A refusal (`conflict` or another code) leaves
        the sandbox serving; an acceptance ends it. Both ways the report is what happened."""
        del inputs
        sandbox_id = self._sandbox(target)
        try:
            self.wait(self.api.destroy(sandbox_id))
        except NativeFailure:
            try:
                got = self.read(lambda: self.api.get(sandbox_id))
                if got.state == "destroyed":
                    raise NativeFailure("destroy_refused_but_ended") from None
                check = self.wait(self.api.run(sandbox_id, RunRequest(argv=["true"])))
            except NativeFailure as error:
                raise NativeFailure(f"destroy_refused_but_ended:{error.code}") from None
            if check.exit_code != 0:
                raise NativeFailure("destroy_refused_but_unusable") from None
            return {"refused": True, "state": got.state}
        deadline = self.clock() + DESTROY_SETTLE_SECONDS
        while self.clock() < deadline:
            try:
                got = self.read(lambda: self.api.get(sandbox_id))
            except NativeFailure as error:
                if error.code == "not_found":
                    return {"refused": False, "state": "not_found"}
                raise
            if got.state == "destroyed":
                return {"refused": False, "state": "destroyed"}
            self.sleep(1)
        raise NativeFailure("destroy_accepted_but_alive") from None

    def cost_lines_priced(self, target: object, inputs: Inputs) -> Observation:
        """Check every `calculated` line of the sandbox's cost against the prices its class
        states; `problems` lists each `unpriced`, `incomplete` or `mispriced` line."""
        del inputs
        if self.class_prices is None:
            raise NotRun("discovery_not_read")
        native = resource(target).native
        created_at = native.created_at if isinstance(native, SandboxHandle) else None
        try:
            cost = self.read(lambda: self.api.cost(self._sandbox(target), created_at=created_at))
        except NativeFailure as error:
            if error.code == "not_found":
                raise NotRun("the cost of the sandbox is gone") from None
            raise
        if cost.source != "calculated":
            raise NotRun(f"cost_source_{cost.source}")
        problems = priced_lines(cost.lines, self.class_prices)
        if problems:
            raise NativeFailure(f"cost_line:{','.join(sorted(problems))}")
        return {"problems": problems}
