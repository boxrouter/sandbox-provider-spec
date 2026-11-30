# SPDX-FileCopyrightText: Kubi
# SPDX-License-Identifier: Apache-2.0
"""Kubi driver mappings, against Kubi's HTTP API answered by httpx.MockTransport."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from sandbox_provider_spec import run_id
from sandbox_provider_spec.driver import NativeFailure, Resource, Unsupported
from sandbox_provider_spec.drivers import kubi as native

Handler = Callable[[httpx.Request], httpx.Response]


def _driver(monkeypatch: pytest.MonkeyPatch, handler: Handler) -> native.KubiDriver:
    monkeypatch.setenv("KUBI_API_KEY", "test-key")
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    driver = native.KubiDriver()
    driver.http = httpx.Client(base_url=native.API, transport=httpx.MockTransport(handler))
    return driver


def _target(screen_id: str = "scr_1", size: tuple[int, int] | None = (1280, 800)) -> object:
    s = native.KubiScreen(screen_id, "sps-x")
    s.size = size
    return {"resource": Resource("sandbox", s, lambda: {})}


def test_create_owns_the_named_screen_before_waiting_and_reads_its_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []
    states = iter(["provisioning", "running"])
    driver: native.KubiDriver

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            body = json.loads(request.content)
            seen.append(f"post {body['name'].startswith('sps-')} {body['kind']}")
            return httpx.Response(202, json={"id": "op_1", "screen_id": "scr_1"})
        seen.append(f"get owned={len(driver.resources)}")
        desktop = {"width": 1280, "height": 800}
        return httpx.Response(200, json={"state": next(states), "desktop": desktop})

    driver = _driver(monkeypatch, handler)
    made = driver.create(None, {})
    assert seen == ["post True disposable", "get owned=1", "get owned=1"]
    assert made["identity"] == "scr_1"
    assert native.screen(made).size == (1280, 800)


def test_create_refuses_other_sections(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = _driver(monkeypatch, lambda _r: pytest.fail("called Kubi"))
    with pytest.raises(Unsupported, match="desktop tests"):
        driver.create(None, {"requirements": {"snapshots": True}})


def test_a_rate_limit_is_waited_out_with_the_same_key(monkeypatch: pytest.MonkeyPatch) -> None:
    keys: list[str] = []
    waits: list[float] = []
    replies = iter(
        [
            httpx.Response(429, json={"error": {"code": "RATE_LIMITED", "retry_after": 3}}),
            httpx.Response(200, json={"id": "ex_1", "status": "exited", "exit_code": 0}),
        ]
    )

    def handler(request: httpx.Request) -> httpx.Response:
        keys.append(request.headers["idempotency-key"])
        return next(replies)

    driver = _driver(monkeypatch, handler)
    monkeypatch.setattr(time, "sleep", waits.append)
    out = driver.run(_target(), {"bash_script": "true"})
    assert out["exit_code"] == 0 and len(set(keys)) == 1 and waits == [3.0]


def test_the_last_attempt_does_not_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []
    body = {"error": {"code": "SCREEN_UNAVAILABLE", "retryable": True}}
    driver = _driver(monkeypatch, lambda _r: httpx.Response(503, json=body))
    monkeypatch.setattr(time, "sleep", waits.append)
    with pytest.raises(NativeFailure, match="screen_unavailable"):
        driver.run(_target(), {"bash_script": "true"})
    assert len(waits) == native.ATTEMPTS - 1


def test_a_dropped_connection_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(NativeFailure, match="unavailable"):
        _driver(monkeypatch, handler).run(_target(), {"bash_script": "true"})


def test_a_long_command_is_long_polled_until_it_exits(monkeypatch: pytest.MonkeyPatch) -> None:
    polls: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            assert json.loads(request.content)["timeout_s"] == 2  # 1,500 ms rounds up
            return httpx.Response(200, json={"id": "ex_1", "status": "running"})
        polls.append(dict(request.url.params))
        return httpx.Response(200, json={"id": "ex_1", "status": "exited", "exit_code": 3})

    out = _driver(monkeypatch, handler).run(_target(), {"bash_script": "x", "timeout_ms": 1500})
    assert out["exit_code"] == 3
    assert polls == [{"wait_s": "25", "until": "exit"}]


def test_a_command_past_its_deadline_is_a_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([0.0, 1000.0])
    driver = _driver(
        monkeypatch, lambda _r: httpx.Response(200, json={"id": "ex_1", "status": "running"})
    )
    monkeypatch.setattr(time, "monotonic", lambda: next(clock))
    with pytest.raises(NativeFailure, match="timeout"):
        driver.run(_target(), {"bash_script": "sleep 99", "timeout_ms": 1000})


def test_sweep_reads_every_page_and_deletes_only_old_run_screens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(run_id, "_RUN", "crashed")
    now = time.time()
    with monkeypatch.context() as past:
        past.setattr(time, "time", lambda: now - 10_000)
        old = run_id.native_name(16)
    monkeypatch.setattr(run_id, "_RUN", "live")
    young = run_id.native_name(16)
    pages = {
        None: {"data": [{"id": "scr_old", "name": old, "state": "running"}], "next": "p2"},
        "p2": {
            "data": [
                {"id": "scr_young", "name": young, "state": "running"},
                {"id": "scr_mine", "name": "my-screen", "state": "running"},
            ],
            "next": None,
        },
    }
    lists: list[dict[str, str]] = []
    deleted: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "DELETE":
            deleted.append(request.url.path)
            return httpx.Response(202, json={"id": "op_2"})
        if request.url.path.endswith("/screens"):
            lists.append(dict(request.url.params))
            return httpx.Response(200, json=pages[request.url.params.get("after")])
        return httpx.Response(404, json={"error": {"code": "SCREEN_NOT_FOUND"}})

    gone = _driver(monkeypatch, handler).sweep_stale(3600)
    assert gone == [f"sandbox:{old}"] and deleted == ["/v1/screens/scr_old"]
    assert [p.get("kind") for p in lists] == ["disposable", "disposable"]


@pytest.mark.parametrize(
    ("kill", "after", "result"),
    [
        pytest.param(202, {"status": "killed"}, "deleted", id="confirmed"),
        pytest.param(404, None, "already_released", id="gone"),
        pytest.param(403, None, "unknown", id="refused"),
    ],
)
def test_process_cleanup_confirms_the_kill(
    monkeypatch: pytest.MonkeyPatch, kill: int, after: dict[str, Any] | None, result: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/kill"):
            return httpx.Response(kill, json={"error": {"code": "X"}} if kill >= 400 else {})
        if request.method == "POST":
            return httpx.Response(200, json={"id": "ex_1", "status": "running"})
        return httpx.Response(200, json=after or {})

    driver = _driver(monkeypatch, handler)
    started = driver.process_start(_target(), {"bash_script": "sleep 99"})
    assert started["identity"] == "ex_1"
    assert driver.resources[-1].cleanup() == {"result": result}


def test_actions_use_the_desktop_pixel_space(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"results": [{"status": "ok"}]})

    driver = _driver(monkeypatch, handler)
    driver.desktop_click(_target(), {"x": 10, "y": 20})
    driver.desktop_key(_target(), {"key": "Return"})
    assert sent == [
        {"actions": [{"type": "click", "x": 10, "y": 20}], "space": [1280, 800]},
        {"actions": [{"type": "key", "keys": "enter"}], "space": [1280, 800]},
    ]


def test_a_failed_action_reports_kubi_s_code(monkeypatch: pytest.MonkeyPatch) -> None:
    reply = {"results": [{"status": "error", "error": {"code": "CONTROL_HELD"}}]}
    driver = _driver(monkeypatch, lambda _r: httpx.Response(200, json=reply))
    with pytest.raises(NativeFailure, match="control_held"):
        driver.desktop_type(_target(), {"text": "hi"})


def test_a_reply_that_is_not_json_is_a_classified_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    driver = _driver(monkeypatch, lambda _r: httpx.Response(200, text="<html>"))
    with pytest.raises(NativeFailure, match="create_named_no_screen"):
        driver.create(None, {})


def test_only_the_default_class_is_offered(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KUBI_API_KEY", "test-key")
    assert isinstance(native.make_driver(execution_class="default", fixtures={}), native.KubiDriver)
    with pytest.raises(ValueError, match="one execution class"):
        native.make_driver(execution_class="vm", fixtures={})


def test_the_api_url_is_fixed_and_tests_pass_a_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KUBI_API_KEY", "test-key")
    monkeypatch.setenv("KUBI_API_URL", "https://elsewhere.example/v1")
    hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        return httpx.Response(200, json={"id": "ex_1", "status": "exited", "exit_code": 0})

    driver = native.KubiDriver(transport=httpx.MockTransport(handler))
    driver.run(_target(), {"bash_script": "true"})
    assert hosts == ["api.trykubi.com"]


def test_create_applies_its_inputs_or_refuses_them(monkeypatch: pytest.MonkeyPatch) -> None:
    posted: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            posted.append(json.loads(request.content))
            return httpx.Response(202, json={"id": "op_1", "screen_id": "scr_1"})
        return httpx.Response(200, json={"state": "running", "desktop": {"width": 1, "height": 1}})

    driver = _driver(monkeypatch, handler)
    driver.create(
        None,
        {
            "requirements": {"desktop": {"live_view": True}},
            "lifetime_seconds": 300,
            "labels": {"team": "a"},
        },
    )
    assert posted[0]["ends_in_s"] == 300 and posted[0]["labels"] == {"team": "a", "sps": "1"}
    refused: list[dict[str, Any]] = [
        {"image": "ubuntu:24.04"},
        {"resources": {"cpu_min": 2}},
        {"environment": {"A": "1"}},
        {"at_end": "paused"},
        {"lifetime_seconds": 10},
        {"requirements": {"desktop": {"live_view": False}}},
        {"requirements": {"desktop": {"resolution": "4k"}}},
    ]
    for inputs in refused:
        with pytest.raises(Unsupported):
            driver.create(None, inputs)
    assert len(posted) == 1


def test_preview_revoke_is_left_out_not_unsupported() -> None:
    assert "preview.revoke" not in native.KubiDriver.unsupported


def test_a_lost_command_is_a_native_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    reply = {"id": "ex_1", "status": "lost", "stdout": "", "stderr": ""}
    driver = _driver(monkeypatch, lambda _r: httpx.Response(200, json=reply))
    with pytest.raises(NativeFailure, match="lost"):
        driver.run(_target(), {"bash_script": "sleep 5"})


@pytest.mark.parametrize(
    ("end", "exists"),
    [
        pytest.param({"status": "exited", "exit_code": 0}, True, id="there"),
        pytest.param({"status": "exited", "exit_code": 1}, False, id="missing"),
    ],
)
def test_files_exists_answers_from_the_exit_code(
    monkeypatch: pytest.MonkeyPatch, end: dict[str, Any], exists: bool
) -> None:
    driver = _driver(monkeypatch, lambda _r: httpx.Response(200, json={"id": "ex_1", **end}))
    assert driver.files_exists(_target(), {"path": "/tmp/a"}) == {"exists": exists}


@pytest.mark.parametrize(
    ("end", "code"),
    [
        pytest.param({"status": "lost"}, "lost", id="lost"),
        pytest.param({"status": "lost", "exit_code": 1}, "lost", id="lost-with-a-code"),
        pytest.param({"status": "killed", "exit_code": 137}, "killed", id="killed"),
        pytest.param({"status": "timed_out"}, "timeout", id="timed-out"),
        pytest.param({"status": "exited", "exit_code": 126}, "path_check_failed", id="other-code"),
        pytest.param({"status": "exited"}, "path_check_failed", id="no-code"),
    ],
)
def test_files_exists_never_reads_a_failed_exec_as_missing(
    monkeypatch: pytest.MonkeyPatch, end: dict[str, Any], code: str
) -> None:
    driver = _driver(monkeypatch, lambda _r: httpx.Response(200, json={"id": "ex_1", **end}))
    with pytest.raises(NativeFailure) as raised:
        driver.files_exists(_target(), {"path": "/tmp/a"})
    assert raised.value.code == code


def test_a_create_whose_reply_never_came_is_cleaned_up_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deleted: list[str] = []
    name: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            name["n"] = json.loads(request.content)["name"]
            raise httpx.ConnectError("dropped")
        if request.method == "DELETE":
            deleted.append(request.url.path)
            return httpx.Response(202, json={"id": "op_2"})
        if request.url.path.endswith("/screens"):
            row = {"id": "scr_9", "name": name["n"], "state": "provisioning"}
            return httpx.Response(200, json={"data": [row], "next": None})
        return httpx.Response(404)

    driver = _driver(monkeypatch, handler)
    with pytest.raises(NativeFailure):
        driver.create(None, {})
    assert len(driver.resources) == 1
    driver.release(driver.resources[0])
    assert deleted == ["/v1/screens/scr_9"]


@pytest.mark.parametrize(
    ("status", "state", "expected"),
    [
        (200, "running", "running"),
        (200, "waiting", "running"),
        (200, "stopped", "paused"),
        (200, "failed", "stopped"),
        (200, "deleting", "destroyed"),
        (404, None, "destroyed"),
    ],
)
def test_get_reads_the_screen_state(
    monkeypatch: pytest.MonkeyPatch, status: int, state: str | None, expected: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert (request.method, request.url.path) == ("GET", "/v1/screens/scr_1")
        if status == 404:
            return httpx.Response(404, json={"error": {"code": "SCREEN_NOT_FOUND"}})
        return httpx.Response(status, json={"state": state})

    assert _driver(monkeypatch, handler).get(_target(), {}) == {"state": expected}
