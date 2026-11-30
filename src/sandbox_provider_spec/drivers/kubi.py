# SPDX-FileCopyrightText: Kubi
# SPDX-License-Identifier: Apache-2.0
"""Direct Kubi API calls. A sandbox is a disposable Kubi screen: a Linux desktop with a native
X11 display.

No guest daemon, emulation or byte capture: every operation is one call to Kubi's public API
(https://docs.trykubi.com), whose screen actions drive the desktop's own input.
"""

from __future__ import annotations

import base64
import math
import os
import time
from collections.abc import Mapping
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
    strings,
    text,
)
from sandbox_provider_spec.run_id import native_name, stale

API = "https://api.trykubi.com/v1"  # the key and the run go to Kubi only
ENDED = {"exited", "killed", "timed_out", "lost"}
APPLIED = {"requirements", "lifetime_seconds", "labels", "at_end"}  # create's inputs it applies
STATES = {
    "deleting": "destroyed",
    "deleted": "destroyed",
    "stopping": "paused",
    "stopped": "paused",
    "failed": "stopped",
}
KEYS = {"enter": "enter", "return": "enter", "esc": "escape", "escape": "escape", "tab": "tab"}
WAIT_S = 25  # Kubi's longest long poll on exec
ATTEMPTS = 4


class KubiScreen:
    """One disposable Kubi screen, as the native handle the ledger owns."""

    def __init__(self, screen_id: str, name: str) -> None:
        self.screen_id = screen_id
        self.name = name
        self.size: tuple[int, int] | None = None


def screen(target: object) -> KubiScreen:
    return cast(KubiScreen, resource(target).native)


def _body(r: httpx.Response) -> Mapping[str, object]:
    """A reply's JSON object, or an empty one for anything else."""
    try:
        found = r.json()
    except ValueError:
        return {}
    return cast(Mapping[str, object], found) if isinstance(found, dict) else {}


def _error(r: httpx.Response) -> Mapping[str, object]:
    found = _body(r).get("error")
    return cast(Mapping[str, object], found) if isinstance(found, dict) else {}


def _seconds(ms: float) -> int:
    return max(1, math.ceil(ms / 1000))


class KubiDriver(Driver):
    provider = "kubi"
    unsupported = {
        "tcp.link": "Kubi exposes HTTP port links, not raw TCP endpoints",
        "resize": "Kubi screens have one size",
        "ssh.access": "Kubi has no SSH access to a screen",
    }
    unobservable = UNOBSERVABLE_METADATA

    def __init__(
        self,
        fixtures: Mapping[str, object] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        super().__init__()
        self.fixtures = dict(fixtures or {})
        key = os.environ.get("KUBI_API_KEY", "")
        if not key:
            raise ValueError("KUBI_API_KEY is required")
        self.http = httpx.Client(
            base_url=API,
            headers={"Authorization": f"Bearer {key}"},
            timeout=httpx.Timeout(WAIT_S + 35, connect=10),
            transport=transport,
        )

    def _call(self, method: str, path: str, **kw: object) -> httpx.Response:
        """One call, sent again (with its Idempotency-Key) only on a 429 or a reply Kubi marks
        retryable, after the wait Kubi asks for."""
        headers = dict(cast(Mapping[str, str], kw.pop("headers", {})))
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            headers.setdefault("Idempotency-Key", uuid4().hex)
        for attempt in range(ATTEMPTS):
            last = attempt == ATTEMPTS - 1
            try:
                r = self.http.request(method, path, headers=headers, **kw)  # type: ignore[arg-type]
            except httpx.TransportError:
                # Safe to resend: a read changes nothing and a change carries its key.
                if last:
                    raise NativeFailure("unavailable") from None
                time.sleep(min(2**attempt, 8))
                continue
            if r.status_code < 500 and r.status_code != 429:
                return r
            err = _error(r)
            if last or not err.get("retryable", r.status_code == 429):
                return r
            after = err.get("retry_after")
            header = r.headers.get("retry-after", "")
            wait = (
                float(after)
                if isinstance(after, (int, float))
                else float(header)
                if header.isdigit()
                else min(2**attempt, 8)
            )
            time.sleep(min(wait, 30))
        raise NativeFailure("unavailable")

    def _ok(self, r: httpx.Response) -> httpx.Response:
        if r.status_code >= 400:
            code = str(_error(r).get("code", ""))
            retry = _error(r).get("retry_after")
            raise NativeFailure(
                code.lower() or f"http_{r.status_code}",
                retry_after_seconds=int(retry) if isinstance(retry, (int, float)) else None,
            )
        return r

    def _exec(self, s: KubiScreen, command: str, timeout_ms: float = 15000) -> Mapping[str, object]:
        timeout_s = _seconds(timeout_ms)
        body = {"command": command, "timeout_s": timeout_s, "wait_s": WAIT_S}
        ex = _body(self._ok(self._call("POST", f"/screens/{s.screen_id}/exec", json=body)))
        deadline = time.monotonic() + timeout_s + 60
        while ex.get("status") not in ENDED:
            if time.monotonic() > deadline:
                raise NativeFailure("timeout")
            ex = _body(
                self._ok(
                    self._call(
                        "GET",
                        f"/screens/{s.screen_id}/exec/{ex.get('id')}",
                        params={"wait_s": WAIT_S, "until": "exit"},
                    )
                )
            )
        return ex

    def _find(self, name: str) -> str | None:
        """The id of the screen with this native name, for a create whose reply never came."""
        after: str | None = None
        while True:
            params = {"kind": "disposable", "limit": 100, **({"after": after} if after else {})}
            page = _body(self._ok(self._call("GET", "/screens", params=params)))
            for row in cast(list[Mapping[str, object]], page.get("data") or []):
                if row.get("name") == name and isinstance(row.get("id"), str):
                    return str(row["id"])
            nxt = page.get("next")
            if not isinstance(nxt, str) or not nxt:
                return None
            after = nxt

    def _delete(self, s: KubiScreen) -> Observation:
        if not s.screen_id:
            found = self._find(s.name)
            if found is None:
                return {"result": "already_released"}
            s.screen_id = found
        r = self._call("DELETE", f"/screens/{s.screen_id}")
        if r.status_code == 404:
            return {"result": "already_released"}
        self._ok(r)
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            g = self._call("GET", f"/screens/{s.screen_id}")
            if g.status_code == 404 or _body(g).get("state") == "deleted":
                return {"result": "deleted"}
            time.sleep(2)
        raise NativeFailure("delete_not_confirmed")

    @staticmethod
    def _create_body(inputs: Inputs) -> dict[str, object]:
        """Every input create gets is applied or refused: a test never runs on a screen
        without what it asked for."""
        unapplied = sorted(k for k, v in inputs.items() if k not in APPLIED and v)
        if unapplied:
            raise Unsupported(f"the Kubi driver does not apply {', '.join(unapplied)}")
        requirements = cast(Mapping[str, object], inputs.get("requirements", {}) or {})
        for need, settings in requirements.items():
            if need != "desktop":
                raise Unsupported(
                    f"the Kubi driver covers the desktop tests; {need} is not offered here"
                )
            for knob, value in dict(cast(Mapping[str, object], settings or {})).items():
                if knob != "live_view" or value is not True:
                    raise Unsupported(f"a Kubi desktop has no desktop.{knob}={value!r}")
        if inputs.get("at_end", "destroyed") != "destroyed":
            raise Unsupported("a disposable Kubi screen is deleted at its end")
        lifetime = (
            3600
            if inputs.get("lifetime_seconds") is None
            else number(inputs, "lifetime_seconds", 0)
        )
        if not 60 <= lifetime <= 2_592_000:
            raise Unsupported("a disposable Kubi screen lives 60 s to 30 days")
        labels = {**(strings(inputs, "labels") if inputs.get("labels") else {}), "sps": "1"}
        return {"kind": "disposable", "ends_in_s": lifetime, "labels": labels}

    def create(self, target: object, inputs: Inputs) -> Observation:
        del target
        body = self._create_body(inputs)
        name = native_name(16)
        body["name"] = name
        # Owned by its unique name before the create call: a lost reply strands nothing.
        native = KubiScreen("", name)
        owned = self.own("sandbox", native, lambda: self._delete(native))
        made = _body(self._ok(self._call("POST", "/screens", json=body)))
        if not isinstance(made.get("screen_id"), str):
            raise NativeFailure("create_named_no_screen")
        native.screen_id = str(made["screen_id"])
        deadline = time.monotonic() + 300
        while True:
            row = _body(self._ok(self._call("GET", f"/screens/{native.screen_id}")))
            if row.get("state") == "running":
                break
            if row.get("state") in {"failed", "deleting", "deleted"}:
                raise NativeFailure("create_failed")
            if time.monotonic() >= deadline:
                raise NativeFailure("create_not_running")
            time.sleep(1)
        desktop = row.get("desktop")
        if isinstance(desktop, dict):
            w, h = desktop.get("width"), desktop.get("height")
            if isinstance(w, int) and isinstance(h, int):
                native.size = (w, h)
        return {"resource": owned, "identity": native.screen_id}

    def get(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        r = self._call("GET", f"/screens/{screen(target).screen_id}")
        if r.status_code == 404:
            return {"state": "destroyed"}
        state = str(_body(self._ok(r)).get("state", ""))
        # Only the named states have ended or stopped; any other, a new one too, is still live.
        return {"state": STATES.get(state, "running")}

    def destroy(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        return self.release(resource(target))

    def sweep_stale(self, ttl_seconds: float) -> list[str]:
        gone: list[str] = []
        after: str | None = None
        while True:
            params = {"kind": "disposable", "limit": 100, **({"after": after} if after else {})}
            page = _body(self._ok(self._call("GET", "/screens", params=params)))
            for row in cast(list[Mapping[str, object]], page.get("data") or []):
                name = str(row.get("name", ""))
                if row.get("state") != "deleted" and stale(name, ttl_seconds):
                    self._delete(KubiScreen(str(row["id"]), name))
                    gone.append(f"sandbox:{name}")
            nxt = page.get("next")
            if not isinstance(nxt, str) or not nxt:
                return gone
            after = nxt

    def run(self, target: object, inputs: Inputs) -> Observation:
        ex = self._exec(
            screen(target), text(inputs, "bash_script"), number(inputs, "timeout_ms", 15000)
        )
        if ex.get("status") == "timed_out":
            raise NativeFailure("timeout")
        if ex.get("status") == "lost":
            # The screen restarted mid-run, so the command's end is unknown: never a result.
            raise NativeFailure("lost")
        return {
            "stdout": ex.get("stdout", ""),
            "stderr": ex.get("stderr", ""),
            "exit_code": ex.get("exit_code"),
        }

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
        r = self._ok(
            self._call(
                "GET", f"/screens/{s.screen_id}/files", params={"path": text(inputs, "path")}
            )
        )
        return {"data": r.content}

    def files_exists(self, target: object, inputs: Inputs) -> Observation:
        path = text(inputs, "path").replace("'", "'\\''")
        ex = self._exec(screen(target), f"test -e '{path}' || test -L '{path}'")
        status = str(ex.get("status"))
        if status == "timed_out":
            raise NativeFailure("timeout")
        if status != "exited":
            raise NativeFailure(status)
        # `test` answers with 0 or 1; any other exit code says nothing about the path.
        if ex.get("exit_code") not in (0, 1):
            raise NativeFailure("path_check_failed")
        return {"exists": ex.get("exit_code") == 0}

    def process_start(self, target: object, inputs: Inputs) -> Observation:
        s = screen(target)
        body = {
            "command": text(inputs, "bash_script"),
            "timeout_s": _seconds(number(inputs, "timeout_ms", 120000)),
            "wait_s": 0,
        }
        ex = _body(self._ok(self._call("POST", f"/screens/{s.screen_id}/exec", json=body)))
        if not isinstance(ex.get("id"), str):
            raise NativeFailure("exec_named_no_process")
        exec_id = str(ex["id"])
        owned = self.own("process", exec_id, lambda: self._kill(s, exec_id))
        return {"resource": owned, "identity": exec_id}

    def _kill(self, s: KubiScreen, exec_id: str) -> Observation:
        """Kill the process and confirm it ended; anything unconfirmed is `unknown`."""
        path = f"/screens/{s.screen_id}/exec/{exec_id}"
        r = self._call("POST", f"{path}/kill", json={"signal": "KILL"})
        if r.status_code == 404:
            return {"result": "already_released"}
        if r.status_code >= 400 and r.status_code != 409:
            return {"result": "unknown"}
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            g = self._call("GET", path, params={"wait_s": 5, "until": "exit"})
            if g.status_code == 404 or _body(g).get("status") in ENDED:
                return {"result": "deleted"}
            if g.status_code >= 400:
                return {"result": "unknown"}
        return {"result": "unknown"}

    def _size(self, s: KubiScreen) -> tuple[int, int]:
        if s.size is None:
            row = _body(self._ok(self._call("GET", f"/screens/{s.screen_id}")))
            desktop = row.get("desktop")
            if not isinstance(desktop, dict):
                raise NativeFailure("no_desktop")
            s.size = (int(desktop["width"]), int(desktop["height"]))
        return s.size

    def _act(self, target: object, action: Mapping[str, object]) -> Observation:
        s = screen(target)
        body = {"actions": [dict(action)], "space": list(self._size(s))}
        r = _body(self._ok(self._call("POST", f"/screens/{s.screen_id}/actions", json=body)))
        results = cast(list[Mapping[str, object]], r.get("results") or [])
        failed = [x for x in results if x.get("status") != "ok"]
        if failed:
            err = cast(Mapping[str, object], failed[0].get("error") or {})
            raise NativeFailure(str(err.get("code", "action_failed")).lower())
        return {}

    def desktop_start(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        self._size(screen(target))
        return {}

    def desktop_screenshot(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        s = screen(target)
        r = self._ok(
            self._call(
                "GET",
                f"/screens/{s.screen_id}/screenshot/image",
                params={"size": "full", "format": "png"},
            )
        )
        return {"png": r.content}

    def desktop_click(self, target: object, inputs: Inputs) -> Observation:
        x, y = number(inputs, "x", 80), number(inputs, "y", 80)
        return self._act(target, {"type": "click", "x": x, "y": y})

    def desktop_type(self, target: object, inputs: Inputs) -> Observation:
        return self._act(target, {"type": "type", "text": text(inputs, "text")})

    def desktop_key(self, target: object, inputs: Inputs) -> Observation:
        key = text(inputs, "key")
        return self._act(target, {"type": "key", "keys": KEYS.get(key.lower(), key)})

    def desktop_live_link(self, target: object, inputs: Inputs) -> Observation:
        del inputs
        s = screen(target)
        r = _body(
            self._ok(self._call("POST", f"/screens/{s.screen_id}/viewer", json={"mode": "view"}))
        )
        if not isinstance(r.get("url"), str):
            raise NativeFailure("viewer_named_no_url")
        return {"url": r["url"]}


def make_driver(*, execution_class: str, fixtures: Mapping[str, object]) -> Driver:
    if execution_class != "default":
        raise ValueError("Kubi has one execution class, default")
    return KubiDriver(fixtures)
