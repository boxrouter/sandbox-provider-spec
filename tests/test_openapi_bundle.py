# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""`openapi.yaml` and `openapi.json` are the OpenAPI source bundled into one file, and stay so."""

from __future__ import annotations

import json
import runpy
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / "scripts" / "bundle_openapi.py"))


def _references(node: Any) -> list[str]:
    if isinstance(node, list):
        return [found for item in node for found in _references(item)]
    if not isinstance(node, dict):
        return []
    own = [node["$ref"]] if isinstance(node.get("$ref"), str) else []
    return own + [found for value in node.values() for found in _references(value)]


def test_the_committed_files_are_a_fresh_bundle() -> None:
    as_yaml, as_json = TOOL["rendered"](TOOL["bundle"]())
    assert (ROOT / "openapi.yaml").read_text(encoding="utf-8") == as_yaml, "run make write"
    assert (ROOT / "openapi.json").read_text(encoding="utf-8") == as_json, "run make write"


def test_the_bundle_is_self_contained_and_every_reference_resolves() -> None:
    document = json.loads((ROOT / "openapi.json").read_text(encoding="utf-8"))
    assert yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8")) == document
    references = _references(document)
    assert references and all(reference.startswith("#/") for reference in references)
    for reference in set(references):
        node = document
        for token in reference.removeprefix("#/").split("/"):
            node = node[token.replace("~1", "/").replace("~0", "~")]


def test_a_reference_to_an_unknown_file_is_refused(tmp_path: Path) -> None:
    source = tmp_path / "api.openapi.yaml"
    source.write_text(
        "openapi: 3.1.0\ncomponents:\n  schemas:\n    A: {$ref: 'other.json#/x'}\n",
        encoding="utf-8",
    )
    with pytest.raises(TOOL["BundleError"], match="not a schema in spec/"):
        TOOL["bundle"](source)


def test_a_copied_part_never_replaces_a_source_schema(tmp_path: Path) -> None:
    (tmp_path / "request-schema.json").write_text(
        json.dumps({"$defs": {"image": {"type": "string"}}}), encoding="utf-8"
    )
    source = tmp_path / "api.openapi.yaml"
    source.write_text(
        "openapi: 3.1.0\ncomponents:\n  schemas:\n    RequestImage: {type: object}\n"
        "    B: {$ref: 'request-schema.json#/$defs/image'}\n",
        encoding="utf-8",
    )
    with pytest.raises(TOOL["BundleError"], match="already a schema"):
        TOOL["bundle"](source)


def test_nested_references_inside_a_copied_part_follow_it(tmp_path: Path) -> None:
    (tmp_path / "declaration-schema.json").write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "properties": {"gates": {"items": {"$ref": "#/$defs/gate"}}},
                "$defs": {"gate": {"type": "string"}},
            }
        ),
        encoding="utf-8",
    )
    source = tmp_path / "api.openapi.yaml"
    source.write_text(
        "openapi: 3.1.0\ncomponents:\n  schemas:\n"
        "    C: {$ref: 'declaration-schema.json#/properties/gates'}\n",
        encoding="utf-8",
    )
    schemas = TOOL["bundle"](source)["components"]["schemas"]
    assert schemas["C"] == {"$ref": "#/components/schemas/DeclarationGates"}
    assert schemas["DeclarationGates"] == {
        "items": {"$ref": "#/components/schemas/DeclarationGate"}
    }
    assert schemas["DeclarationGate"] == {"type": "string"}
