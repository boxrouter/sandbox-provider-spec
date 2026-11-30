# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""`command_deadline` in real sandboxes: what the limit ends, what it leaves, and what says so.

The same cases run on this host and, where a Docker daemon answers, in one container at a time:
GNU, BusyBox and uutils, and a user with `sudo`. A case watches the process ids that its program
prints.
"""

from __future__ import annotations

import shutil
import subprocess
import time
import uuid
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

from sandbox_provider_spec.v1.command_deadline import DeadlineLine, with_deadline

pytestmark = pytest.mark.skipif(not Path("/proc/self/stat").exists(), reason="needs Linux")

#: Every limit here, and the times after the program's first line at which a case looks again: a
#: process that ignores `TERM` is still there before the `KILL`, and nothing is after it.
LIMIT_MS = 2000  # long enough for a program to set itself up on a loaded host
BEFORE_KILL_S, AFTER_KILL_S = 4.0, 11.0

#: A child that ignores `TERM`, a child that does not, and a program that ignores it.
IGNORERS = """(trap '' TERM; exec sleep 30) & echo $!
(exec sleep 31) & echo $!
trap '' TERM; echo $$; exec sleep 32"""


@dataclass
class Sandbox:
    #: The words before an `argv` that run it in the sandbox.
    enter: list[str]

    def alive(self, pid: str) -> bool:
        stat = subprocess.run(
            [*self.enter, "cat", f"/proc/{pid}/stat"], capture_output=True, text=True, timeout=60
        )
        return stat.returncode == 0 and stat.stdout.rsplit(")", 1)[1].split()[0] != "Z"

    def kill(self, pid: str) -> None:
        subprocess.run([*self.enter, "sh", "-c", f"kill -s KILL {pid}"], check=True, timeout=60)


@dataclass
class Ran:
    status: int
    out: list[str]
    err: bytes
    fired: bool
    took: float


def run(
    sandbox: Sandbox,
    script: str,
    *,
    limit_ms: int = LIMIT_MS,
    around: str | None = None,
    pids: int = 0,
    meanwhile: Callable[[list[str]], None] | None = None,
) -> Ran:
    """One command under `with_deadline`. `meanwhile` gets the first `pids` lines as they come.
    `around` is a shell script that runs the wrapped command as `"$@"`."""
    run_id = uuid.uuid4().hex
    argv = with_deadline(["sh", "-c", script], run_id, limit_ms)
    if around is not None:
        argv = ["sh", "-c", around, "around", *argv]
    began = time.monotonic()
    with subprocess.Popen(
        [*sandbox.enter, *argv],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,  # on this host, the command's own process group
    ) as held:
        assert held.stdin is not None and held.stdout is not None
        held.stdin.write(b"not for the program\n")
        held.stdin.close()
        held.stdin = None
        first = [held.stdout.readline().decode().strip() for _ in range(pids)]
        if meanwhile is not None:
            meanwhile(first)
        out, errors = held.communicate(timeout=30)
    line = DeadlineLine(run_id)
    err = line.feed(errors) + line.flush()
    lines = [*first, *out.decode().splitlines()]
    return Ran(held.returncode, lines, err, line.fired, time.monotonic() - began)


def ended_in_two_steps(sandbox: Sandbox, stays: list[int]) -> Callable[[list[str]], None]:
    """Looks at the printed ids before the `KILL`, when those at `stays` must be there, and after
    it, when none must."""

    def look(pids: list[str]) -> None:
        started = time.monotonic()
        assert all(pid.isdigit() for pid in pids), pids
        time.sleep(BEFORE_KILL_S)
        assert [index for index, pid in enumerate(pids) if sandbox.alive(pid)] == stays
        time.sleep(max(0.0, started + AFTER_KILL_S - time.monotonic()))
        assert not [pid for pid in pids if sandbox.alive(pid)]

    return look


def the_limit_ends_the_group(sandbox: Sandbox) -> None:
    ran = run(sandbox, IGNORERS, pids=3, meanwhile=ended_in_two_steps(sandbox, stays=[0, 2]))
    assert (ran.status, ran.fired, ran.err) == (124, True, b"")


def the_program_handles_its_term(sandbox: Sandbox) -> None:
    ran = run(sandbox, "trap 'echo handled >&2; exit 7' TERM; (exec sleep 30) & wait")
    assert (ran.status, ran.fired, ran.err) == (124, True, b"handled\n")


def a_limit_shorter_than_the_start_still_holds(sandbox: Sandbox) -> None:
    ran = run(sandbox, "exec sleep 30", limit_ms=1)
    assert (ran.status, ran.fired) == (124, True)
    assert ran.took < AFTER_KILL_S + 5  # the call answers when the program has ended


def a_commands_own_status_is_not_a_timeout(sandbox: Sandbox) -> None:
    for script, status in (
        ("echo err >&2; exit 124", 124),
        ("echo err >&2; kill -s KILL $$", 137),
        ("echo err >&2; kill -s TERM $$", 143),
        ("echo err >&2; kill -s INT $$; exit 0", 130),  # `INT` is the program's to take
    ):
        ran = run(sandbox, script, limit_ms=20_000)
        assert (ran.status, ran.fired, ran.err) == (status, False, b"err\n"), script


def a_normal_end_keeps_its_streams_and_background(sandbox: Sandbox) -> None:
    ran = run(
        sandbox,
        'read -r line || echo "no input"; (exec sleep 30) >/dev/null 2>&1 & echo $!; exit 3',
    )
    assert (ran.status, ran.fired, ran.err, ran.out[0]) == (3, False, b"", "no input")
    time.sleep(LIMIT_MS / 1000 + 2)
    assert sandbox.alive(ran.out[1])  # the clock ended with the program
    sandbox.kill(ran.out[1])


def a_caller_that_no_longer_reads_does_not_hold_the_limit_off(sandbox: Sandbox) -> None:
    closed = '"$@" 2>&1 | true'  # both streams of the command have no reader
    ids = f"/tmp/sps-{uuid.uuid4().hex}"
    run(sandbox, f"exec >{ids}\n{IGNORERS}", around=closed)
    printed = subprocess.run(
        [*sandbox.enter, "cat", ids], capture_output=True, text=True, timeout=60
    )
    pids = printed.stdout.split()
    assert len(pids) == 3, printed
    time.sleep(1)
    assert not [pid for pid in pids if sandbox.alive(pid)]


def a_clock_that_fails_ends_the_command_and_is_not_a_timeout(sandbox: Sandbox) -> None:
    ran = run(sandbox, "exec sleep 30", limit_ms=-1)  # a limit that no `sleep` takes
    assert ran.status not in (0, 124) and not ran.fired, ran
    assert ran.err and ran.took < 20, ran  # the clock's own message


def a_term_to_the_callers_group_does_not_hold_the_limit_off(sandbox: Sandbox) -> None:
    """A provider that loses its caller may send `TERM` to the process group that it started. The
    program runs in a group of its own, and prints the caller's group, which is its parent's."""
    script = f'read -r _ _ _ parent _ </proc/$$/stat; cut -d" " -f5 /proc/$parent/stat\n{IGNORERS}'

    def term_then_look(printed: list[str]) -> None:
        group, *pids = printed
        time.sleep(0.5)  # a caller is lost while the command runs, not as it starts
        # BusyBox's `kill` signals the group, and then ends with 1 for the `--`.
        subprocess.run([*sandbox.enter, "sh", "-c", f"kill -s TERM -- -{group}"], timeout=60)
        time.sleep(AFTER_KILL_S)
        assert not [pid for pid in pids if sandbox.alive(pid)]

    run(sandbox, script, pids=4, meanwhile=term_then_look)


def the_limit_ends_another_users_process(sandbox: Sandbox) -> None:
    """The program starts `sudo`, which the clock's user may signal, and root's shell below it,
    which it may not."""
    script = """sudo -n sh -c "trap '' TERM; echo \\$\\$; exec sleep 30" & wait"""
    ran = run(sandbox, script, pids=1, meanwhile=ended_in_two_steps(sandbox, stays=[0]))
    assert (ran.status, ran.fired) == (124, True)


def a_slow_sudo_does_not_delay_the_users_own_kill(sandbox: Sandbox) -> None:
    slow = (
        "d=$(mktemp -d); printf '#!/bin/sh\\nsleep 15\\n' >$d/sudo; chmod +x $d/sudo; "
        'PATH=$d:$PATH "$@"; s=$?; rm -r $d; exit $s'
    )
    look = ended_in_two_steps(sandbox, stays=[0, 2])
    ran = run(sandbox, IGNORERS, around=slow, pids=3, meanwhile=look)
    assert (ran.status, ran.fired) == (124, True)


EVERY_USER = (
    the_limit_ends_the_group,
    the_program_handles_its_term,
    a_limit_shorter_than_the_start_still_holds,
    a_commands_own_status_is_not_a_timeout,
    a_normal_end_keeps_its_streams_and_background,
    a_caller_that_no_longer_reads_does_not_hold_the_limit_off,
    a_term_to_the_callers_group_does_not_hold_the_limit_off,
    a_clock_that_fails_ends_the_command_and_is_not_a_timeout,
    a_slow_sudo_does_not_delay_the_users_own_kill,
)


@pytest.mark.parametrize("size", (1, 3, 7, 1000))
def test_the_clocks_line_is_found_across_chunks(size: int) -> None:
    run_id = uuid.uuid4().hex
    own = b"before\x01sps-deadline:another\n\x01"
    line = f"\x01sps-deadline:{run_id}\n".encode()
    for sent, fired in ((own + line + b"after\n\x01sps", True), (own, False)):
        found = DeadlineLine(run_id)
        chunks = (sent[at : at + size] for at in range(0, len(sent), size))
        got = b"".join(map(found.feed, chunks)) + found.flush()
        assert (got, found.fired) == (sent.replace(line, b""), fired)


def check(sandbox: Sandbox, cases: tuple[Callable[[Sandbox], None], ...]) -> None:
    """All the cases at once: most of each is the wait for a limit."""
    with ThreadPoolExecutor(len(cases)) as pool:
        running = {case.__name__: pool.submit(case, sandbox) for case in cases}
    failed = {name: found.exception() for name, found in running.items() if found.exception()}
    assert not failed, failed


def test_on_this_host() -> None:
    check(Sandbox([]), EVERY_USER)


# -- containers ---------------------------------------------------------------------------------

DEBIAN = "docker.io/library/debian:stable-slim"
ALPINE = "docker.io/library/alpine:3"
IMAGES = (
    DEBIAN,
    ALPINE,
    "docker.io/library/busybox:stable-musl",
    "docker.io/library/busybox:stable-glibc",
    "gcr.io/distroless/static-debian12:debug",
    "docker.io/library/ubuntu:25.10",  # its coreutils are uutils', in an old release
)
#: A user, `u`, who may use `sudo` without a password.
WITH_SUDO = {
    "gnu": f"""FROM {DEBIAN}
RUN apt-get update -qq && apt-get install -y -qq sudo >/dev/null && useradd -m u \\
 && echo 'u ALL=(ALL) NOPASSWD: ALL' >/etc/sudoers.d/u
""",
    "busybox": f"""FROM {ALPINE}
RUN apk add -q sudo && adduser -D u && echo 'u ALL=(ALL) NOPASSWD: ALL' >/etc/sudoers.d/u
""",
}


def docker(*words: str, stdin: str | None = None) -> str:
    done = subprocess.run(
        ["docker", *words], input=stdin, capture_output=True, text=True, timeout=600
    )
    assert done.returncode == 0, (words, done.stderr[-2000:])
    return done.stdout.strip()


def docker_answers() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True, timeout=60).returncode == 0


needs_docker = pytest.mark.skipif(not docker_answers(), reason="needs a Docker daemon")


@contextmanager
def container(image: str, *options: str, user: str = "root") -> Iterator[tuple[str, Sandbox]]:
    name = f"sps-deadline-test-{uuid.uuid4().hex[:12]}"
    try:
        keep = ["--entrypoint", "sh", image, "-c", "sleep 600"]
        docker("run", "-d", "--rm", "--init", "--name", name, *options, *keep)
        yield name, Sandbox(["docker", "exec", "-i", "-u", user, name])
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=120)


@needs_docker
@pytest.mark.parametrize("image", IMAGES, ids=lambda image: image.rsplit("/", 1)[1])
def test_in_a_container(image: str) -> None:
    with container(image) as (_, sandbox):
        check(sandbox, EVERY_USER)


def with_sudo(system: str) -> str:
    return docker("build", "-q", "-", stdin=WITH_SUDO[system])


@needs_docker
@pytest.mark.parametrize("system", WITH_SUDO)
def test_as_a_user_with_sudo(system: str) -> None:
    with container(with_sudo(system), user="u") as (_, sandbox):
        check(sandbox, (*EVERY_USER, the_limit_ends_another_users_process))


@needs_docker
def test_a_hostname_that_does_not_resolve_does_not_delay_the_kill() -> None:
    options = ("--network", "none", "--hostname", "nowhere-57c14bd3")
    with container(with_sudo("gnu"), *options, user="u") as (name, sandbox):
        docker("exec", "-u", "root", name, "sh", "-c", "echo 127.0.0.1 localhost >/etc/hosts")
        check(sandbox, (the_limit_ends_another_users_process,))
