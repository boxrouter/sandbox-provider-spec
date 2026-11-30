# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""Boat's offered sizes are the four documented machines; the adapter narrows them per account."""

from __future__ import annotations

from pathlib import Path

import sandbox_provider_spec
from sandbox_provider_spec.load import load

ROOT = Path(__file__).resolve().parents[1]


def test_boat_offers_its_four_documented_sizes() -> None:
    native = load(ROOT / "providers" / "boat" / "declaration.yaml")
    resources = native["resources"]
    assert resources["sizes"] == [
        {"cpu": 2, "memory_mib": 4096, "disk_mib": 48637},
        {"cpu": 4, "memory_mib": 8192, "disk_mib": 48637},
        {"cpu": 8, "memory_mib": 16384, "disk_mib": 105858},
        {"cpu": 16, "memory_mib": 32768, "disk_mib": 239372},
    ]
    assert resources["default_size"] == {"cpu": 4, "memory_mib": 8192, "disk_mib": 48637}
    assert resources["disk_in_memory"] is False
    assert resources["size_is_ceiling"] is True
    assert native["gates"] == {
        "processes": [{"input": False, "cancel": True, "reattach": True}],
        "user_selection": [{"commands": True, "files_write": True, "process_start": True}],
    }
    assert sandbox_provider_spec.schema_errors(native, "declaration-schema.json") == []
    assert sandbox_provider_spec.check_declaration(native).errors == []
