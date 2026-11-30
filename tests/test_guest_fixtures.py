# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The fixtures a guest runs promise no minimum Python version beyond the baseline's `python3`.

This guards one API: `zip(..., strict=True)`, which only Python 3.10 and later accept. A fixture
that needs the length check compares the lengths itself.
"""

from __future__ import annotations

import ast
from pathlib import Path

from sandbox_provider_spec.suite import suite_path


def _strict_zip_lines(path: Path) -> list[int]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "zip"
        and any(keyword.arg == "strict" for keyword in node.keywords)
    ]


def test_guest_fixtures_call_no_strict_zip() -> None:
    fixtures = sorted((suite_path().parent / "fixtures").glob("*.py"))
    assert fixtures, "no guest fixtures found"
    found = {path.name: lines for path in fixtures if (lines := _strict_zip_lines(path))}
    assert found == {}, f"zip(strict=True) needs Python 3.10: {found}"
