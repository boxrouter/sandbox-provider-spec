# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The steps that probe the `terminal` gate's `replay` knob (Provider API section 16).

- `terminal.replay_offset` reattaches with `output_offset`: output from that byte arrives, and
  an offset past the bytes the terminal has produced is `invalid_request` (rule
  `provider-api/terminal-replay`).
- `terminal.replay_gap` produces more than 1 MiB of output and reattaches at `0`: the provider
  either replays from the start (it holds more than it must) or first sends `gap` naming the
  oldest byte it holds, then carries output from it; it holds at least the last 1 MiB (rule
  `provider-api/terminal-replay`).
- `terminal.input_bytes` reattaches and reads the input count the link states (rule
  `provider-api/terminal-input-count`).
- `terminal.displaced_close` reattaches while a connection is attached: the displaced
  connection closes with code 4000 (rule `provider-api/terminal-close-codes`).
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, TypeVar

from sandbox_provider_spec.driver import (
    Inputs,
    NativeFailure,
    Observation,
    Resource,
    Unsupported,
)
from sandbox_provider_spec.v1.provider import Provider
from sandbox_provider_spec.v1.types import Terminal

if TYPE_CHECKING:
    from sandbox_provider_spec.v1.suite_driver import TerminalHandle

T = TypeVar("T")

#: The output a `replay` class keeps at least the last of, in bytes (1 MiB).
REPLAY_HELD_BYTES = 1 << 20


class TerminalReplaySteps:
    """The `terminal.replay_*` steps. The rows that use them digest this module."""

    if TYPE_CHECKING:
        # pylint: disable=duplicate-code  # the protocol stubs repeat ProcessSteps'
        api: Provider
        _terminals: list[TerminalHandle]

        def wait(self, call: Awaitable[T]) -> T:
            raise NotImplementedError

        def own(self, kind: str, native: object, cleanup: Callable[[], Observation]) -> Resource:
            raise NotImplementedError

        @staticmethod
        def _terminal(target: object) -> TerminalHandle:
            raise NotImplementedError

        def _attach(self, handle: TerminalHandle, opening: Awaitable[Terminal]) -> None:
            raise NotImplementedError

        def _close_terminal(self, handle: TerminalHandle) -> Observation:
            raise NotImplementedError

    def _replay_handle(self, target: object) -> TerminalHandle:
        handle = self._terminal(target)
        if handle.id is None or handle.terminal is None:
            raise Unsupported("the terminal has no id")
        return handle

    def _replay_attach(self, handle: TerminalHandle, offset: int | None) -> TerminalHandle:
        """Attach again, asking for output from `offset` when one is given."""
        from sandbox_provider_spec.v1.suite_driver import (  # noqa: PLC0415  # pylint: disable=import-outside-toplevel
            TerminalHandle,
        )

        assert handle.id is not None
        attached = TerminalHandle(handle.sandbox_id, None, id=handle.id)
        opening = (
            self.api.terminal_reattach(handle.sandbox_id, handle.id, output_offset=offset)
            if offset is not None
            else self.api.terminal_reattach(handle.sandbox_id, handle.id)
        )
        self._attach(attached, opening)
        if attached.terminal is not None:
            self.own("terminal", attached, lambda: self._close_terminal(attached))
        return attached

    def _until_contains(self, handle: TerminalHandle, needle: bytes, seconds: float) -> bytes:
        """The collected output once it holds `needle`; the row's assertion then reads it."""
        deadline = time.monotonic() + seconds
        while needle not in handle.output:
            if handle.error is not None:
                raise NativeFailure(handle.error.code)
            if handle.ended or time.monotonic() >= deadline:
                raise NativeFailure(f"no_marker:{needle!r}")
            time.sleep(0.02)
        return bytes(handle.output)

    def _collect(self, handle: TerminalHandle, want: int, seconds: float) -> bytes:
        """The first `want` bytes of the collected output, once that many arrived."""
        deadline = time.monotonic() + seconds
        while len(handle.output) < want:
            if handle.error is not None:
                raise NativeFailure(handle.error.code)
            if handle.ended or time.monotonic() >= deadline:
                raise NativeFailure(f"short_output:{len(handle.output)}")
            time.sleep(0.02)
        return bytes(handle.output[:want])

    def terminal_replay_offset(self, target: object, inputs: Inputs) -> Observation:
        """Reattach carries output from the byte `output_offset` names, and an offset past the
        bytes the terminal has produced is `invalid_request`."""
        del inputs
        handle = self._replay_handle(target)
        assert handle.terminal is not None
        self.wait(handle.terminal.write(b"printf 'SPS_MARK_A\\n'\n"))
        first = self._until_contains(handle, b"SPS_MARK_A", 30)
        base = len(first)
        # From 0: the connection replays every byte the terminal has produced so far.
        zero = self._replay_attach(handle, 0)
        if self._collect(zero, base, 30) != first:
            raise NativeFailure("replay_from_zero")
        # From `base`: only bytes produced later arrive.
        after = self._replay_attach(handle, base)
        assert after.terminal is not None
        self.wait(after.terminal.write(b"printf 'SPS_MARK_B\\n'\n"))
        later = self._until_contains(after, b"SPS_MARK_B", 30)
        if b"SPS_MARK_A" in later:
            raise NativeFailure("offset_replayed_past")
        # An offset past the bytes produced is `invalid_request` on the connection.
        from sandbox_provider_spec.v1.suite_driver import (  # noqa: PLC0415  # pylint: disable=import-outside-toplevel
            TerminalHandle,
        )

        assert handle.id is not None
        bad = TerminalHandle(handle.sandbox_id, None, id=handle.id)
        self._attach(
            bad,
            self.api.terminal_reattach(
                handle.sandbox_id, handle.id, output_offset=len(later) + base + 65536
            ),
        )
        deadline = time.monotonic() + 15
        while bad.error is None and not bad.ended:
            if time.monotonic() >= deadline:
                raise NativeFailure("past_offset_hung")
            time.sleep(0.02)
        if bad.error is None or bad.error.code != "invalid_request":
            raise NativeFailure(f"past_offset:{None if bad.error is None else bad.error.code}")
        return {"replayed": True}

    def terminal_replay_gap(self, target: object, inputs: Inputs) -> Observation:
        """After more than the promised 1 MiB of output, a reattach at `0` either replays from
        the start or first sends `gap` naming the oldest held byte, then carries output from
        it; the bytes the provider still holds number at least 1 MiB."""
        del inputs
        handle = self._replay_handle(target)
        assert handle.terminal is not None
        self.wait(handle.terminal.write(b"head -c 1258291 /dev/zero\n"))
        self._collect(handle, 1258291, 180)
        produced = bytes(handle.output)
        gapped = self._replay_attach(handle, 0)
        terminal = gapped.terminal
        assert terminal is not None
        # A `gap` message arrives ahead of the first byte, so once output has started the
        # terminal's `gap` is settled: over the wire it lands only when the frame is read.
        first = self._collect(gapped, 64, 60)
        if terminal.gap is None:
            # It still holds every byte: replaying from the start is allowed.
            if first != produced[:64]:
                raise NativeFailure("replay_from_zero")
            return {"gap": False, "held": len(produced)}
        start, to = terminal.gap
        if start != 0 or not 0 < to <= len(produced) - REPLAY_HELD_BYTES:
            raise NativeFailure(f"gap:{start}:{to}")
        if first != produced[to : to + 64]:
            raise NativeFailure("gap_output_wrong")
        return {"gap": True, "to": to}

    def terminal_input_bytes(self, target: object, inputs: Inputs) -> Observation:
        """The `terminal.reattach` link states the input bytes the terminal has accepted over
        its life, so a client settles what it sent before a drop."""
        del inputs
        handle = self._replay_handle(target)
        assert handle.terminal is not None
        data = b"echo sps-input-count\n"
        self.wait(handle.terminal.write(data))
        self._until_contains(handle, b"sps-input-count", 30)
        attached = self._replay_attach(handle, None)
        count = attached.terminal.input_bytes if attached.terminal is not None else None
        if count is None:
            raise NativeFailure("input_bytes_absent")
        if count != len(data):
            raise NativeFailure(f"input_bytes:{count}")
        return {"input_bytes": count}

    def terminal_displaced_close(self, target: object, inputs: Inputs) -> Observation:
        """A reattach while a connection is attached displaces it: the displaced connection
        closes with code 4000."""
        del inputs
        handle = self._replay_handle(target)
        old = handle.terminal
        assert old is not None
        attached = self._replay_attach(handle, None)
        if attached.terminal is None:
            raise NativeFailure(
                f"reattach_refused:{None if attached.error is None else attached.error.code}"
            )
        deadline = time.monotonic() + 15
        while not handle.ended:
            if time.monotonic() >= deadline:
                raise NativeFailure("old_connection_alive")
            time.sleep(0.02)
        if old.close_code != 4000:
            raise NativeFailure(f"close_code:{old.close_code}")
        return {"close_code": old.close_code}
