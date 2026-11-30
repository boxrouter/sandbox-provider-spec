# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""`command_group` on this host's `sh` and `setsid`: what a stop ends, and what stays."""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import time
import uuid
from pathlib import Path

import pytest

from sandbox_provider_spec.v1 import SpsError
from sandbox_provider_spec.v1.command_group import (
    in_command_group,
    run_to_limit,
    says_stopped,
    stop_command_group,
)

pytestmark = pytest.mark.skipif(not Path("/proc/self/cmdline").exists(), reason="needs Linux")


def alive(pid: int) -> bool:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


def gone(pid: int, within_s: float) -> bool:
    until = time.monotonic() + within_s
    while alive(pid) and time.monotonic() < until:
        time.sleep(0.05)
    return not alive(pid)


def start(script: str, run_id: str) -> subprocess.Popen[str]:
    argv = in_command_group(["sh", "-c", script], run_id)
    return subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def child_of(held: subprocess.Popen[str]) -> int:
    assert held.stdout is not None
    return int(held.stdout.readline())


def stop(run_id: str) -> bool:
    done = subprocess.run(
        stop_command_group(run_id), capture_output=True, text=True, timeout=4, check=True
    )
    return says_stopped(done.stdout)


@pytest.mark.parametrize(
    "script",
    [
        # Everything ignores TERM.
        "trap '' TERM; sleep 30 & echo $!; sleep 30",
        # The program ends on TERM, and the process that it started ignores it.
        "(trap '' TERM; exec sleep 30) & echo $!; wait",
    ],
)
def test_a_stop_ends_the_call_at_once_and_the_group_a_grace_later(script: str) -> None:
    run_id = uuid.uuid4().hex
    held = start(script, run_id)
    child = child_of(held)
    assert stop(run_id)
    assert held.wait(timeout=2) == -signal.SIGTERM
    assert alive(child)  # TERM came first
    assert gone(child, within_s=7)  # KILL 5 s after it
    assert held.communicate()[1] == ""  # no line of the shells' own


def test_a_command_that_ends_by_itself_keeps_its_status_streams_and_background() -> None:
    run_id = uuid.uuid4().hex
    held = start("sleep 30 >/dev/null 2>&1 & echo $!; echo err >&2; exit 124", run_id)
    child = child_of(held)
    _, err = held.communicate(timeout=4)
    try:
        assert (held.returncode, err) == (124, "err\n")
        assert not stop(run_id)  # nothing of this id runs, and a later stop leaves the rest
        assert alive(child)
    finally:
        os.kill(child, signal.SIGKILL)


def test_a_signal_that_ends_the_program_adds_nothing_to_its_standard_error() -> None:
    held = start("kill -s KILL $$", uuid.uuid4().hex)
    out, err = held.communicate(timeout=4)
    assert (held.returncode, out, err) == (128 + signal.SIGKILL, "", "")


def test_a_stop_signals_the_group_through_sudo_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A group can hold another user's processes, and a plain `kill` that reaches only some of a
    group still succeeds. So each signal goes through `sudo`, with the `kill` of the shell that
    `sudo` starts. The `sudo` here records its call and runs it as this test's user."""
    log = tmp_path / "sudo.log"
    sudo = tmp_path / "sudo"
    sudo.write_text(f'#!/bin/sh\nshift\necho "$*" >>{log}\nexec "$@"\n')
    sudo.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    run_id = uuid.uuid4().hex
    held = start("trap '' TERM; echo $$; exec sleep 30", run_id)
    program = child_of(held)
    assert stop(run_id)
    assert held.wait(timeout=2) == -signal.SIGTERM
    assert gone(program, within_s=7)  # it ignores TERM, so the KILL through `sudo` ended it
    for sent in ("TERM", "KILL"):
        assert f'sh -c kill -s "$@" kill {sent} -- -{program}' in log.read_text().splitlines()


def test_run_to_limit_stops_only_a_command_that_has_not_answered() -> None:
    async def check() -> None:
        stops: list[str] = []
        ended = asyncio.Event()

        async def quick() -> str:
            return "done"

        async def slow() -> str:
            await ended.wait()
            return "partial"

        async def end() -> bool:
            stops.append("stop")
            ended.set()
            return True

        async def broken() -> bool:
            raise SpsError("unavailable", "no answer")

        assert await run_to_limit(quick(), end, 10_000) == ("done", False)
        assert not stops
        assert await run_to_limit(slow(), end, 10) == ("partial", True)
        assert stops == ["stop"]
        ended.clear()
        with pytest.raises(SpsError) as raised:
            await run_to_limit(slow(), broken, 10)
        assert (raised.value.code, raised.value.outcome) == ("timeout", "unknown")

    asyncio.run(check())
