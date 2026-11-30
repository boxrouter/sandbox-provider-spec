# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The one way a provider package ends a command inside a sandbox, at its limit or on a cancel.

A provider's own deadline often ends only the process that it started, or leaves running whatever
ignores `TERM`. A package therefore does this:

1. It sends the provider `in_command_group(argv, run_id)`. In the sandbox, that command runs `argv`
   in a session and process group of its own, and nothing else: no timer runs beside it.
2. To end the command, it sends the provider a second command, `stop_command_group(run_id)`, which
   sends the group `TERM`, and `KILL` 5 seconds later, and answers at once. The first command ends
   at once too, with the status of a `TERM`, also when the program ignores `TERM`.
3. `run_to_limit` does both for a `run`: the caller's own clock decides when the limit has passed.

So the limit holds while the caller of the provider lives. If that caller dies while a command
runs, nothing ends the command before the sandbox ends.

A program that ends by itself keeps its background processes, and a later stop leaves them alone.
The sandbox needs `sh`, `setsid`, `grep`, `sleep` and `/proc`. GNU and BusyBox both serve. A
program that runs as another user is stopped through `sudo` without a password, where the sandbox
has it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine, Sequence
from typing import Any, TypeVar

from sandbox_provider_spec.v1.errors import SpsError

__all__ = ["in_command_group", "run_to_limit", "says_stopped", "stop_command_group"]

_Answer = TypeVar("_Answer")

#: How long a command may take to end after a stop that is sent at its limit.
_ENDS_WITHIN_S = 10.0

#: The process that the provider holds. Its one child is the program. It waits with its standard
#: error dropped, so that the shell's `Terminated` or `Killed` line about a program that a signal
#: ended does not reach the caller; the program writes to the caller's standard error, kept as
#: file 3.
_HELD = """exec 3>&2 2>/dev/null
(exec setsid "$@" 2>&3 3>&-)
exit "$?"
"""

#: Ends the command of the run id in `$1`. The held process is the one whose words hold
#: `sps-run:<id>`; the pattern's `[:]` keeps this shell and its `grep` from matching themselves.
#: The held process gets `TERM` first, so that the provider's call ends at once.
#:
#: Signals go through `sudo` first: a group can hold processes of several users, and a `kill` that
#: reaches only some of them still succeeds. The `kill` is the one of the shell that `sudo`
#: starts, because the `kill` program of some images refuses `-s <signal> -- -<group>`.
_STOP = """as_root() { sudo -n sh -c 'kill -s "$@"' kill "$@" 2>/dev/null; }
end() { as_root "$@" || kill -s "$@" 2>/dev/null; }
held= groups=
for found in $(grep -al "sps-run[:]$1" /proc/[0-9]*/cmdline 2>/dev/null); do
    found=${found#/proc/}
    found=${found%/cmdline}
    # The held shell's child is the program itself, with no shell around it: the subshell execs
    # `setsid`, which, as no group's leader, execs the program without forking. So the child's id
    # is also the id of the program's group.
    for child in $(grep -l "^PPid:[[:space:]]*$found\\$" /proc/[0-9]*/status 2>/dev/null); do
        child=${child#/proc/}
        held="$held $found" groups="$groups -${child%/status}"
    done
done
[ -n "$groups" ] || exit 0
end TERM $held
end TERM -- $groups
(sleep 5; end KILL -- $groups) </dev/null >/dev/null 2>&1 &
echo stopped
"""


def in_command_group(argv: Sequence[str], run_id: str) -> list[str]:
    """The `argv` that runs `argv` in a process group of its own, which `run_id` can stop.

    `run_id` names this one command: 32 hexadecimal digits that no other command has, such as
    `uuid.uuid4().hex`.
    """
    return ["sh", "-c", _HELD, f"sps-run:{run_id}", *argv]


def stop_command_group(run_id: str) -> list[str]:
    """The `argv` that ends the command of `run_id`: `TERM`, then `KILL` 5 seconds later.

    Run it in the same sandbox. It prints `stopped` when it found the program running, and nothing
    when no program of that id runs. It answers without waiting for the `KILL`.
    """
    return ["sh", "-c", _STOP, "sps-stop", run_id]


def says_stopped(stdout: str) -> bool:
    """Whether the output of `stop_command_group` says that it ended a running program."""
    return stdout.strip() == "stopped"


async def run_to_limit(
    command: Coroutine[Any, Any, _Answer],
    stop: Callable[[], Awaitable[bool]],
    timeout_ms: int,
) -> tuple[_Answer, bool]:
    """The answer of `command`, and whether its limit ended it.

    `command` sends `in_command_group` and returns when that has ended. `stop` sends
    `stop_command_group` and returns what `says_stopped` says of its output. `stop` is awaited
    only when `command` has not answered after `timeout_ms`. A command that does not end after it
    raises `timeout` with an unknown outcome.
    """
    task = asyncio.ensure_future(command)
    try:
        done, _ = await asyncio.wait({task}, timeout=timeout_ms / 1000)
        if done:
            return task.result(), False
        try:
            ended = await stop()
        except SpsError as error:
            raise SpsError(
                "timeout", "The command could not be stopped at its timeout", outcome="unknown"
            ) from error
        done, _ = await asyncio.wait({task}, timeout=_ENDS_WITHIN_S)
        if not done:
            raise SpsError("timeout", "The command outlived its timeout", outcome="unknown")
        return task.result(), ended
    finally:
        task.cancel()
