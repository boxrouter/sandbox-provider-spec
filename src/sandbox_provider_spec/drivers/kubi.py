# SPDX-FileCopyrightText: Kubi
# SPDX-License-Identifier: Apache-2.0
"""Direct Kubi API calls. A sandbox is a disposable Kubi screen: a Linux desktop with a native X11 display.

No guest daemon, emulation or byte capture: every operation is one call to Kubi's public API
(https://docs.trykubi.com), whose screen actions drive the desktop's own input.
"""

from __future__ import annotations

import base64
import os
import time
from collections.abc import Mapping
from importlib.metadata import version
from typing import cast
from uuid import uuid4

import httpx

from sandbox_provider_spec.driver import (
    UNOBSERVABLE_METADATA,
    Driver,
    Inputs,
    NativeFailure,
    Observation,
    Unsupported,
    number,
    resource,
    text,
)
from sandbox_provider_spec.run_id import native_name, stale

API = os.environ.get("KUBI_API_URL", "https://api.trykubi.com/v1")
ENDED = {"exited", "killed", "timed_out", "lost"}
KEYS = {"enter": "enter", "return": "enter", "esc": "escape", "escape": "escape", "tab": "tab"}


class KubiScreen:
    """One disposable Kubi screen, as the native handle the ledger owns."""

    def __init__(self, screen_id: str, name: str) -> None:
        self.screen_id = screen_id
        self.name = name
        self.size: tuple[int, int] | None = None


def screen(target: object) -> KubiScreen:
    return cast(KubiScreen, resource(target).native)


class KubiDriver(Driver):
    provider = "kubi"
    sdk_versions = {"httpx": version("httpx")}
    unsupported = {
        "tcp.link": "Kubi exposes HTTP port links, not raw TCP endpoints",
        "resize": "Kubi screens have one size",
        "ssh.access": "Kubi has no SSH access to a screen",
        "preview.revoke": "a Kubi port link lasts until the port is closed",
    }
    unobservable = UNOBSERVABLE_METADATA

    def __init__(self, fixtures: Mapping[str, object] | None = None) -> None:
        super().__init__()
        self.fixtures = dict(fixtures or {})
        key = os.environ.get("KUBI_API_KEY", "")
        if not key:
            raise ValueError("KUBI_API_KEY is required")
        self.http = httpx.Client(
            base_url=API, headers={"Authorization": f"Bearer {key}"}, timeout=60
        )

    def _call(self, method: str, path: str, **kw: object) -> httpx.Response:
        headers = dict(cast(Mapping[str, str], kw.pop("headers", {})))
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            headers.setdefault("Idempotency-Key", uuid4().hex)
        for attempt in range(4):
            r = self.http.request(method, path, headers=headers, **kw)  # type: ignore[arg-type]
            if r.status_code < 500 and r.status_code != 429:
                return r
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if not cast(Mapping[str, object], body.get("error", {})).get("retryable", r.status_code == 429):
                return r
            time.sleep(min(2**attempt, 8))
        return r

    def _ok(self, r: httpx.Response) -> httpx.Response:
        if r.status_code >= 400:
            code = ""
            try:
                code = str(r.json().get("error", {}).get("code", ""))
            except ValueError:
                pass
            raise NativeFailure(code.lower() or f"http_{r.status_code}")
        return r

    def _exec(self, s: KubiScreen, command: str, timeout_ms: float = 15000) -> Mapping[str, object]:
        body = {"command": command, "timeout_s": max(1, int(timeout_ms / 1000)), "wait_s": 25}
        ex = self._ok(self._call("POST", f"/screens/{s.screen_id}/exec", json=body)).json()
        while ex.get("status") not in ENDED:
            time.sleep(0.5)
            ex = self._ok(self._call("GET", f"/screens/{s.screen_id}/exec/{ex['id']}")).json()
        return cast(Mapping[str, object], ex)

    def _delete(self, s: KubiScreen) -> Observation:
        r = self._call("DELETE", f"/screens/{s.screen_id}")
        if r.status_code == 404:
            return {"result": "already_released"}
        self._ok(r)
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            g = self._call("GET", f"/screens/{s.screen_id}")
            if g.status_code == 404 or g.json().get("state") == "deleted":
                return {"result": "deleted"}
            time.sleep(2)
        raise NativeFailure("delete_not_confirmed")

    def create(self, target: object, inputs: Inputs) -> Observation:
        del target
        requirements = cast(Mapping[str, object], inputs.get("requirements", {}) or {})
        for need in requirements:
            if need != "desktop":
                raise Unsupported(f"the Kubi driver covers the desktop tests; {need} is not offered here")
        name = native_name(16)
        body = {"name": name, "kind": "disposable", "ends_in_s": 3600, "labels": {"sps": "1"}}
        made = self._ok(self._call("POST", "/screens", json=body)).json()
        native = KubiScreen(str(made["screen_id"]), name)
        owned = self.own("sandbox", native, lambda: self._delete(native))
        deadline = time.monotonic() + 300
        while self._ok(self._call("GET", f"/screens/{native.screen_id}")).json().get("state") != "running":
            if time.monotonic() >= deadline:
                raise NativeFailure("create_not_running")
            time.sleep(1)
        return {"resource": owned, "identity": native.screen_id}

    def destroy(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        return self.release(resource(target))

    def sweep_stale(self, ttl_seconds: float) -> list[str]:
        gone: list[str] = []
        r = self._ok(self._call("GET", "/screens", params={"limit": 100}))
        for row in r.json().get("data", []):
            name = str(row.get("name", ""))
            if row.get("state") != "deleted" and stale(name, ttl_seconds):
                self._delete(KubiScreen(str(row["id"]), name))
                gone.append(f"sandbox:{name}")
        return gone

    def run(self, target: object, inputs: Inputs) -> Observation:
        ex = self._exec(screen(target), text(inputs, "bash_script"), number(inputs, "timeout_ms", 15000))
        if ex.get("status") == "timed_out":
            raise NativeFailure("timeout")
        return {"stdout": ex.get("stdout", ""), "stderr": ex.get("stderr", ""), "exit_code": ex.get("exit_code")}

    def files_write(self, target: object, inputs: Inputs) -> Observation:
        data = base64.b64decode(text(inputs, "data"), validate=True)
        s = screen(target)
        self._ok(
            self._call(
                "PUT",
                f"/screens/{s.screen_id}/files",
                params={"path": text(inputs, "path")},
                content=data,
                headers={"Content-Type": "application/octet-stream"},
            )
        )
        return {}

    def files_read_bytes(self, target: object, inputs: Inputs) -> Observation:
        s = screen(target)
        r = self._ok(self._call("GET", f"/screens/{s.screen_id}/files", params={"path": text(inputs, "path")}))
        return {"data": r.content}

    def files_exists(self, target: object, inputs: Inputs) -> Observation:
        path = text(inputs, "path").replace("'", "'\\''")
        ex = self._exec(screen(target), f"test -e '{path}' || test -L '{path}'")
        return {"exists": ex.get("exit_code") == 0}

    def process_start(self, target: object, inputs: Inputs) -> Observation:
        s = screen(target)
        body = {
            "command": text(inputs, "bash_script"),
            "timeout_s": max(1, int(number(inputs, "timeout_ms", 120000) / 1000)),
            "wait_s": 0,
        }
        ex = self._ok(self._call("POST", f"/screens/{s.screen_id}/exec", json=body)).json()
        exec_id = str(ex["id"])

        def kill() -> Observation:
            r = self._call("POST", f"/screens/{s.screen_id}/exec/{exec_id}/kill", json={"signal": "KILL"})
            return {"result": "deleted" if r.status_code < 500 else "unknown"}

        owned = self.own("process", exec_id, kill)
        return {"resource": owned, "identity": exec_id}

    def _size(self, s: KubiScreen) -> tuple[int, int]:
        if s.size is None:
            ex = self._exec(s, "xdotool getdisplaygeometry")
            w, h = str(ex.get("stdout", "")).split()
            s.size = (int(w), int(h))
        return s.size

    def _act(self, target: object, action: Mapping[str, object]) -> Observation:
        s = screen(target)
        body = {"actions": [dict(action)], "space": list(self._size(s))}
        r = self._ok(self._call("POST", f"/screens/{s.screen_id}/actions", json=body)).json()
        failed = [x for x in r.get("results", []) if x.get("status") != "ok"]
        if failed:
            raise NativeFailure(str(failed[0].get("error", {}).get("code", "action_failed")).lower())
        return {}

    def desktop_start(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        self._size(screen(target))
        return {}

    def desktop_screenshot(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        s = screen(target)
        r = self._ok(self._call("GET", f"/screens/{s.screen_id}/screenshot/image", params={"size": "full", "format": "png"}))
        return {"png": r.content}

    def desktop_click(self, target: object, inputs: Inputs) -> Observation:
        return self._act(target, {"type": "click", "x": number(inputs, "x", 80), "y": number(inputs, "y", 80)})

    def desktop_type(self, target: object, inputs: Inputs) -> Observation:
        return self._act(target, {"type": "type", "text": text(inputs, "text")})

    def desktop_key(self, target: object, inputs: Inputs) -> Observation:
        key = text(inputs, "key")
        return self._act(target, {"type": "key", "keys": KEYS.get(key.lower(), key)})

    def desktop_live_link(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        s = screen(target)
        r = self._ok(self._call("POST", f"/screens/{s.screen_id}/viewer", json={"mode": "view"})).json()
        return {"url": r["url"]}


def make_driver(*, execution_class: str, fixtures: Mapping[str, object]) -> Driver:
    if execution_class != "default":
        raise ValueError("Kubi declaration has no execution class")
    return KubiDriver(fixtures)
