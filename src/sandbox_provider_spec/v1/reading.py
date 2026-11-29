# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""How a reader of this version reads a result that a later 1.x minor may have written (rule
`provider-api/unknown-words-left-out`): which units a word it does not define leaves out, and the
cuts. `wire.from_json` reads every result through `known_only`; requests never come here."""

from __future__ import annotations

import copy
import re
from collections.abc import Mapping, Sequence
from typing import Any

from jsonschema.exceptions import ValidationError

from sandbox_provider_spec.v1._spec_files import validator

JsonPath = tuple[str | int, ...]

#: The units of rule `provider-api/unknown-words-left-out`, by schema: the parts of a result that
#: a reader leaves out whole when they hold a word that this version does not define, as paths in
#: the document (`*` is any key or index). A word that no unit holds refuses the document.
_CLASS_UNITS: tuple[JsonPath, ...] = (
    ("resources", "*"),  # one resource fact
    ("gates", "*"),  # one section
    ("gates", "*", "*"),  # one variant of a section
    ("operations", "*"),  # one optional operation
    ("prices", "*"),  # one price
)
#: A cost's line breakdown, emptied whole: a consumer that sums lines would count too little
#: without one line, so it takes the provider's `total_usd` instead, or has no figure.
_COST_UNITS: tuple[JsonPath, ...] = (("lines",),)
_TIME_UNITS: tuple[JsonPath, ...] = (("times", "*"),)  # one time that the provider reports
_UNITS: dict[str, tuple[JsonPath, ...]] = {
    "Sandbox": _TIME_UNITS,
    "SandboxPage": tuple(("sandboxes", "*", *unit) for unit in _TIME_UNITS),
    "SandboxClass": _CLASS_UNITS,
    "Discovery": (("classes", "*"), *(("classes", "*", *unit) for unit in _CLASS_UNITS)),
    "Cost": _COST_UNITS,
    "AccountCost": _COST_UNITS,
    "CostBatch": tuple(("costs", "*", *unit) for unit in _COST_UNITS),
}

#: Units that are emptied rather than removed, because their field is required.
_EMPTIED: frozenset[JsonPath] = frozenset({("lines",), ("costs", "*", "lines")})

#: Units that a field this version does not define leaves out whole, because the field may change
#: what the rest of the unit means: a fact is one value, and a price is never applied without
#: every rule that it states.
_WHOLE: frozenset[JsonPath] = frozenset(
    (*prefix, *unit)
    for unit in (("resources", "*"), ("prices", "*"))
    for prefix in ((), ("classes", "*"))
)

#: The resource facts whose entries name another fact. A fact that this version does not define
#: takes its entries here with it, so its account conditions never leave out the class. A fact
#: that this version defines keeps its entries when a word leaves it out: its conditions still
#: limit what an account is offered.
_NAMING_A_FACT: tuple[str, ...] = ("needs", "unmet_limits")


def _matches(pattern: JsonPath, path: JsonPath) -> bool:
    return len(pattern) <= len(path) and all(
        p in ("*", q) for p, q in zip(pattern, path[: len(pattern)], strict=True)
    )


def _unit(units: Sequence[JsonPath], path: JsonPath) -> JsonPath | None:
    """The deepest unit that holds `path` (it may be `path` itself), as a path in the document."""
    found = [len(unit) for unit in units if _matches(unit, path)]
    return path[: max(found)] if found else None


def _unknown(error: ValidationError) -> list[tuple[JsonPath, bool]] | None:
    """Where the unknown fields (True) and words (False) that cause `error` sit, or None when
    the error is not one that only an unknown field or word causes, such as a wrong type."""
    if error.validator == "additionalProperties":
        assert isinstance(error.schema, Mapping) and isinstance(error.instance, dict)
        known = error.schema.get("properties", {})
        patterns = error.schema.get("patternProperties", {})
        return [
            ((*error.absolute_path, key), True)
            for key in error.instance
            if key not in known and not any(re.search(p, key) for p in patterns)
        ]
    if error.validator in ("enum", "const"):
        return [(tuple(error.absolute_path), False)] if isinstance(error.instance, str) else None
    if error.validator in ("oneOf", "anyOf") and error.context:
        branches: dict[object, list[ValidationError]] = {}
        for sub in error.context:
            branches.setdefault(sub.relative_schema_path[0], []).append(sub)
        for subs in branches.values():
            found = [_unknown(sub) for sub in subs]
            if all(item is not None for item in found):
                return [cut for item in found if item is not None for cut in item]
    return None


def _cuts(schema: str, errors: Sequence[ValidationError], first: bool) -> set[JsonPath] | None:
    """The parts to leave out for `errors`, or None when one cannot be left out.

    In the first pass every error must come from an unknown field or word; a later pass also
    leaves out the unit of an error that a cut caused, such as a section with no variant left."""
    units = _UNITS.get(schema, ())
    cuts: set[JsonPath] = set()
    for error in errors:
        found = _unknown(error)
        if found is None and first:
            return None
        for path, field in found or [(tuple(error.absolute_path), False)]:
            unit = _unit(units, path)
            whole = unit is not None and any(
                len(item) == len(unit) and _matches(item, unit) for item in _WHOLE
            )
            if field and not whole:
                cuts.add(path)  # an unknown field alone
            elif unit is None:
                return None
            else:
                cuts.add(unit)
                if field and unit == path and path[-2:-1] == ("resources",):
                    cuts.update((*path[:-1], key, path[-1]) for key in _NAMING_A_FACT)
    return cuts


def _cut(data: Any, path: JsonPath) -> None:
    *parents, last = path
    for step in parents:
        data = data.get(step, {}) if isinstance(data, dict) else data[step]
    if any(len(unit) == len(path) and _matches(unit, path) for unit in _EMPTIED):
        data[last] = []
    elif isinstance(data, dict):
        data.pop(last, None)  # an entry that names a fact is cut with the fact, if there is one
    else:
        del data[last]


def known_only(schema: str, data: object) -> tuple[object, bool]:
    """`data` as a reader of this version reads a result of `schema` (rule
    `provider-api/unknown-words-left-out`), and whether it now fits the schema: a field that this
    version does not define is left out, and a word that it does not define is left out with the
    narrowest unit that holds it. When anything else is wrong with the document, or no unit can
    hold an unknown word, `data` comes back unchanged with False, and the caller refuses it."""
    check = validator(schema)
    read: Any = data
    errors = list(check.iter_errors(read))
    done: set[JsonPath] = set()
    while errors:
        cuts = _cuts(schema, errors, read is data)
        if not cuts or cuts <= done:
            return data, False
        if read is data:
            read = copy.deepcopy(data)
        done |= cuts
        kept = [path for path in cuts if not any(path[: len(o)] == o for o in cuts if o != path)]
        # In reverse document order, so that no cut moves an item that a later cut names.
        for path in sorted(kept, key=lambda p: [(isinstance(s, str), s) for s in p], reverse=True):
            _cut(read, path)
        errors = list(check.iter_errors(read))
    return read, True
