# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The README's client example runs as printed: it calls discovery, create, run and destroy through
`HttpProvider` with the token only in the `Authorization` header, answered here by the
specification's own example bodies."""

from __future__ import annotations

import json
import re
import runpy
from pathlib import Path
from typing import Any

import httpx
import pytest

from sandbox_provider_spec.v1 import http_client

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "spec" / "provider-api-1.0-examples"
BLOCK = re.compile(r"<!-- sps:client-example -->\n\n```python\n(.*?)```", re.DOTALL)
BASE = "https://api.example.test/sps"
TOKEN = "tok-README-example"


def readme_example() -> str:
    found = BLOCK.findall((ROOT / "README.md").read_text(encoding="utf-8"))
    assert len(found) == 1, "README.md holds exactly one client example"
    return str(found[0])


def body(name: str) -> Any:
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def test_the_readme_client_example_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[str, str]] = []
    sandbox_id = body("Sandbox")["id"]

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        path = request.url.path.removeprefix("/sps")
        calls.append((request.method, path))
        if (request.method, path) == ("GET", "/v1/discovery"):
            return httpx.Response(200, json=body("Discovery"))
        if (request.method, path) == ("POST", "/v1/sandboxes"):
            assert request.headers["idempotency-key"]
            return httpx.Response(201, json=body("Sandbox"))
        if (request.method, path) == ("POST", f"/v1/sandboxes/{sandbox_id}/run"):
            assert json.loads(request.content)["argv"] == ["echo", "hello from SPS"]
            return httpx.Response(200, json=body("RunResult"))
        if (request.method, path) == ("DELETE", f"/v1/sandboxes/{sandbox_id}"):
            return httpx.Response(200, json=body("DestroyResult"))
        return httpx.Response(404, json=body("ErrorResponse"))

    original = http_client.HttpProvider.__init__

    def with_mock_transport(
        self: http_client.HttpProvider, base_url: str, token: str, **kwargs: Any
    ) -> None:
        original(self, base_url, token, transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(http_client.HttpProvider, "__init__", with_mock_transport)
    monkeypatch.setenv("SPS_BASE_URL", BASE)
    monkeypatch.setenv("SPS_TOKEN", TOKEN)
    script = tmp_path / "call_any_server.py"
    script.write_text(readme_example(), encoding="utf-8")

    runpy.run_path(str(script), run_name="__main__")

    assert calls == [
        ("GET", "/v1/discovery"),
        ("POST", "/v1/sandboxes"),
        ("POST", f"/v1/sandboxes/{sandbox_id}/run"),
        ("DELETE", f"/v1/sandboxes/{sandbox_id}"),
    ]
    printed = capsys.readouterr().out
    assert printed.startswith("classes: [") and "\nexit " in printed
    assert TOKEN not in printed
