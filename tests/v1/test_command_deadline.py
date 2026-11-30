# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""`command_deadline` in real sandboxes: what the limit ends, what it leaves, and what says so.

The same cases run on this host and, where a Docker daemon answers, in one container at a time:
GNU, BusyBox and uutils, and a user with `sudo`. A case watches the process ids that its program
prints.

No case depends on how fast the host looks, because the post-merge verifier runs these on a loaded
host: what must be gone is waited for, far longer than the `KILL` takes and far shorter than a
survivor would stay, and the grace before the `KILL` is read from what the program itself did.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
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

LIMIT_MS = 5000  # long enough for a program to set itself up on a loaded host
#: How long a case waits for what the limit must end. A process that survives would stay 300 s.
GONE_WITHIN_S = 60.0

#: A child that ignores `TERM`, a child that does not, and a program that ignores it.
IGNORERS = """(trap '' TERM; exec sleep 300) & echo $!
(exec sleep 301) & echo $!
trap '' TERM; echo $$; exec sleep 302"""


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
    # Bytes that the program must not see, from a file: a write into a pipe would fail whenever
    # the command has ended before it.
    with tempfile.TemporaryFile() as given:
        given.write(b"not for the program\n")
        given.seek(0)
        began = time.monotonic()
        held = subprocess.Popen(
            [*sandbox.enter, *argv],
            stdin=given,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,  # on this host, the command's own process group
        )
    with held:
        assert held.stdout is not None
        first = [held.stdout.readline().decode().strip() for _ in range(pids)]
        if meanwhile is not None:
            meanwhile(first)
        out, errors = held.communicate(timeout=2 * GONE_WITHIN_S)
    line = DeadlineLine(run_id)
    err = line.feed(errors) + line.flush()
    lines = [*first, *out.decode().splitlines()]
    return Ran(held.returncode, lines, err, line.fired, time.monotonic() - began)


def all_gone(sandbox: Sandbox, pids: list[str]) -> None:
    assert pids and all(pid.isdigit() for pid in pids), pids
    until = time.monotonic() + GONE_WITHIN_S
    while left := [pid for pid in pids if sandbox.alive(pid)]:
        assert time.monotonic() < until, left
        time.sleep(0.5)


def the_limit_ends_the_group(sandbox: Sandbox) -> None:
    ran = run(sandbox, IGNORERS)
    assert (ran.status, ran.fired, ran.err) == (124, True, b""), ran
    all_gone(sandbox, ran.out)


def the_kill_comes_a_grace_after_the_term(sandbox: Sandbox) -> None:
    ran = run(sandbox, "trap 'echo term' TERM; while :; do sleep 0.2; echo tick; done")
    assert ran.fired and "term" in ran.out, ran
    assert len(ran.out) - ran.out.index("term") > 3, ran  # it ran on after `TERM`, until `KILL`


def the_program_handles_its_term(sandbox: Sandbox) -> None:
    ran = run(sandbox, "trap 'echo handled >&2; exit 7' TERM; (exec sleep 300) & wait")
    assert (ran.status, ran.fired, ran.err) == (124, True, b"handled\n"), ran


def a_child_that_outlives_the_program_still_gets_the_kill(sandbox: Sandbox) -> None:
    """The program ends on `TERM`, so the call answers during the grace, and the provider then ends
    the call's process group, as some do."""
    then_the_callers_group_ends = (
        '"$@"; s=$?; read -r _ _ _ _ group _ </proc/$$/stat; kill -s KILL -- "-$group"; exit "$s"'
    )
    ran = run(
        sandbox,
        "(trap '' TERM; exec sleep 300) >/dev/null 2>&1 & echo $!; sleep 301",
        around=then_the_callers_group_ends,
    )
    all_gone(sandbox, ran.out)


def a_limit_shorter_than_the_start_still_holds(sandbox: Sandbox) -> None:
    ran = run(sandbox, "exec sleep 300", limit_ms=1)  # the call answers when the program has ended
    assert (ran.status, ran.fired) == (124, True), ran


def a_commands_own_status_is_not_a_timeout(sandbox: Sandbox) -> None:
    for script, status in (
        ("echo err >&2; exit 124", 124),
        ("echo err >&2; kill -s KILL $$", 137),
        ("echo err >&2; kill -s TERM $$", 143),
        ("echo err >&2; kill -s INT $$; exit 0", 130),  # `INT` is the program's to take
    ):
        ran = run(sandbox, script, limit_ms=120_000)
        assert (ran.status, ran.fired, ran.err) == (status, False, b"err\n"), script


def a_normal_end_keeps_its_streams_and_background(sandbox: Sandbox) -> None:
    ran = run(
        sandbox,
        'read -r line || echo "no input"; (exec sleep 300) >/dev/null 2>&1 & echo $!; exit 3',
    )
    assert (ran.status, ran.fired, ran.err, ran.out[0]) == (3, False, b"", "no input"), ran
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
    all_gone(sandbox, printed.stdout.split())


def a_term_to_the_callers_group_does_not_hold_the_limit_off(sandbox: Sandbox) -> None:
    """A provider that loses its caller may send `TERM` to the process group that it started. The
    program runs in a group of its own, and prints the caller's group, which is its parent's, once
    it has run for a while."""
    parents = 'read -r _ _ _ parent _ </proc/$$/stat; cut -d" " -f5 /proc/$parent/stat'

    def term(printed: list[str]) -> None:
        # BusyBox's `kill` signals the group, and then ends with 1 for the `--`.
        group = printed[0]
        subprocess.run([*sandbox.enter, "sh", "-c", f"kill -s TERM -- -{group}"], timeout=60)

    ran = run(sandbox, f"sleep 2\n{parents}\n{IGNORERS}", pids=4, meanwhile=term)
    all_gone(sandbox, ran.out[1:])


def a_clock_that_fails_ends_the_command_and_is_not_a_timeout(sandbox: Sandbox) -> None:
    ran = run(sandbox, "exec sleep 300", limit_ms=-1)  # a limit that no `sleep` takes
    assert ran.status not in (0, 124) and not ran.fired, ran
    assert ran.err and ran.took < GONE_WITHIN_S, ran  # the clock's own message


def the_limit_ends_another_users_process(sandbox: Sandbox) -> None:
    """The program starts `sudo`, which the clock's user may signal, and root's shell below it,
    which it may not."""
    ran = run(sandbox, """sudo -n sh -c "trap '' TERM; echo \\$\\$; exec sleep 300" & wait""")
    assert (ran.status, ran.fired) == (124, True), ran
    all_gone(sandbox, ran.out)


def a_slow_sudo_does_not_delay_the_users_own_kill(sandbox: Sandbox) -> None:
    slow = (  # this `sudo` is still stalled after the case has stopped waiting
        "d=$(mktemp -d); printf '#!/bin/sh\\nsleep 100\\n' >$d/sudo; chmod +x $d/sudo; "
        'PATH=$d:$PATH "$@"; s=$?; rm -r $d; exit $s'
    )
    ran = run(sandbox, IGNORERS, around=slow)
    assert (ran.status, ran.fired) == (124, True), ran
    assert ran.took < 100, ran
    all_gone(sandbox, ran.out)


EVERY_USER = (
    the_limit_ends_the_group,
    the_kill_comes_a_grace_after_the_term,
    the_program_handles_its_term,
    a_child_that_outlives_the_program_still_gets_the_kill,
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


def fetched(*words: str, stdin: str | None = None) -> str:
    """A Docker command that downloads. A registry or a package mirror that does not answer skips
    the test: it says nothing about this module."""
    done = subprocess.run(
        ["docker", *words], input=stdin, capture_output=True, text=True, timeout=600
    )
    if done.returncode != 0:
        pytest.skip(f"the image could not be fetched: {done.stderr[-300:]}")
    return done.stdout.strip()


def docker_answers() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True, timeout=60).returncode == 0


needs_docker = pytest.mark.skipif(not docker_answers(), reason="needs a Docker daemon")


@contextmanager
def container(image: str, *options: str, user: str = "root") -> Iterator[tuple[str, Sandbox]]:
    name = f"sps-deadline-test-{uuid.uuid4().hex[:12]}"
    if not image.startswith("sha256:"):  # a built image is already here
        if subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode:
            fetched("pull", "-q", image)
    try:
        keep = ["--entrypoint", "sh", image, "-c", "sleep 900"]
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
    return fetched("build", "-q", "-", stdin=WITH_SUDO[system])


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
