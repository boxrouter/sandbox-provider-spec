# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The one way a provider package ends a command at its limit from inside the sandbox.

A provider whose own deadline ends a command together with every process that it started needs
nothing from here. For any other provider, a package does this:

1. It sends the provider `with_deadline(argv, run_id, timeout_ms)`. In the sandbox, `argv` runs
   in a session and process group of its own. `sleep` is the clock. When the limit passes, the
   sandbox sends that group `TERM`, and `KILL` 5 seconds later.
2. It reads the command's standard error through a `DeadlineLine`, which says whether the clock
   fired and removes the line that said so. An exit status alone never says it.

The limit holds without the caller, because nothing outside the sandbox takes part. `TERM` goes as
the command's own user only: `sudo` relays it to the program that it runs, and any other process of
another user gets only the `KILL`. The `KILL` goes as the command's own user and, at the same time,
through `sudo` without a password, which reaches a group's processes of other users. `sudo` starts
only when the clock fires, and a slow `sudo` does not delay the signals of the command's own user.

The call that holds the command answers when the program has ended, so a program that ignores `TERM`
answers after the `KILL`, at the latest `KILL_AFTER_S` seconds after the limit. A deadline of the
provider's own must therefore be later than that.

The program's standard input is empty: a `run` has none. A program that ends by itself keeps its
background processes. The sandbox needs `sh`, `setsid`,
`/proc` and a `sleep` that takes a time with a fraction: GNU's, BusyBox's or uutils' all do.
"""

from __future__ import annotations

from collections.abc import Sequence

__all__ = ["KILL_AFTER_S", "DeadlineLine", "with_deadline"]

#: The seconds between the `TERM` that the limit sends and the `KILL`.
KILL_AFTER_S = 5

#: The process that the provider holds: `$0` is the run's mark, `$1` the limit and `$2` the
#: grace before the `KILL`, both in seconds, and the rest is the program.
#:
#: The left side of the pipe runs the program in the foreground, so that it keeps the `INT` and
#: `QUIT` that a shell takes from a background program. It writes the program's id, which is also
#: its group's, before the program starts, and, when the program has ended, the line `ended` and
#: the status.
#:
#: The right side holds the clock, a `sleep`. A reader beside it waits for the line `ended` and
#: kills the clock. So the clock fired when, and only when, the `sleep` ends by itself. Nothing
#: traps a signal. This side ignores `TERM`, which a provider may send to its own process group when
#: it loses its caller. Any other end of the clock, such as a sandbox whose `sleep` takes no
#: fraction, ends the program at once with the clock's status and message, because no limit would
#: hold.
#:
#: The signals start first and the clock's line is written last, so that a caller that no longer
#: reads cannot delay or stop them. They are sent from a session of their own: the command may be
#: answered as soon as its first process ends on `TERM`, and a provider that then ends the call's
#: process group must not end the `KILL` that other processes still wait for. That session starts
#: before it sends `TERM`, so before anything can be answered. `sudo` reads from the same grace
#: that its `KILL` waits for.
#: File 3 is the caller's standard error: the shells' own is dropped, so that their line about a
#: process that a signal ended does not reach the caller.
_HELD = r"""exec 3>&2 4>&1 2>/dev/null
limit=$1 grace=$2
shift 2
(
    (
        read -r program _ </proc/self/stat
        echo "$program"
        exec setsid "$@" </dev/null >&4 2>&3 3>&- 4>&-
    )
    status=$?
    echo ended
    echo "$status"
) | {
    trap '' HUP INT TERM PIPE
    exec 4>&- 5<&0
    read -r program
    sleep "$limit" >/dev/null 2>&3 3>&- 5<&- &
    clock=$!
    { read -r _ <&5 && kill -s KILL "$clock"; } >/dev/null 3>&- &
    reader=$!
    wait "$clock"
    clock=$?
    if [ "$clock" = 137 ]; then
        read -r status
        exit "$status"
    fi
    kill -s KILL "$reader"
    if [ "$clock" != 0 ]; then
        kill -s KILL -- "-$program" || kill -s KILL "$program"
        exit "$clock"
    fi
    setsid sh -c '
        (sleep "$2" | sudo -n sh -c "read -r _; kill -s KILL -- \"\$1\"" sh "-$1") &
        kill -s TERM -- "-$1"
        sleep "$2"
        kill -s KILL -- "-$1"' sps-grace "$program" "$grace" >/dev/null 3>&- 5<&- &
    printf '\001%s\n' "$0" >&3
    exit 124
}
"""


def _mark(run_id: str) -> str:
    return f"sps-deadline:{run_id}"


def with_deadline(argv: Sequence[str], run_id: str, timeout_ms: int) -> list[str]:
    """The `argv` that runs `argv` for at most `timeout_ms`, ended inside the sandbox.

    `run_id` names this one command: 32 hexadecimal digits that no other command has, such as
    `uuid.uuid4().hex`.
    """
    limit = f"{timeout_ms / 1000:.3f}"
    return ["sh", "-c", _HELD, _mark(run_id), limit, str(KILL_AFTER_S), *argv]


class DeadlineLine:
    """Takes the clock's line out of the standard error of a `with_deadline` command, which comes
    whole or in chunks. `fired` says whether the line was there, so whether the limit passed.

    Feed it every byte, also those past an output limit: the line is written when the limit
    passes, and the program may write more after it, while it handles its `TERM`.
    """

    def __init__(self, run_id: str) -> None:
        self._line = f"\x01{_mark(run_id)}\n".encode()
        self._held = b""
        self.fired = False

    def feed(self, chunk: bytes) -> bytes:
        """The program's bytes in `chunk`. An end that may begin the line waits for the next."""
        data = self._held + chunk
        if self._line in data:
            self.fired = True
            data = data.replace(self._line, b"")
        sizes = range(min(len(data), len(self._line) - 1), 0, -1)
        kept = next((size for size in sizes if self._line.startswith(data[-size:])), 0)
        self._held = data[len(data) - kept :]
        return data[: len(data) - kept]

    def flush(self) -> bytes:
        """At the end of the stream: the bytes that waited, which were the program's."""
        held, self._held = self._held, b""
        return held
