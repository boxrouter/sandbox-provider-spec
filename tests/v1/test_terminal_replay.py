# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The terminal-replay rows (Provider API section 16's `replay` knob): a provider that claims
`terminal` with `reattach` and `replay` passes them in process and through the served app, and
one whose reattach never ends the displaced connection fails `terminal.v1.displaced_close`."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import socket
import threading
import time
from collections.abc import AsyncIterable, AsyncIterator, Iterator, Mapping
from pathlib import Path
from typing import Any, ClassVar

import pytest

from sandbox_provider_spec.v1 import (
    CreateRequest,
    CredentialField,
    DestroyResult,
    Discovery,
    ImageRequest,
    MatchResult,
    PreparedImage,
    Provider,
    RunRequest,
    Sandbox,
    SandboxPage,
    SpsError,
    Terminal,
    TerminalRequest,
    from_json,
)
from sandbox_provider_spec.v1.http_client import HttpProvider
from sandbox_provider_spec.v1.server import create_app
from sandbox_provider_spec.v1.tester import TestOptions, run_tests

EXAMPLES = Path(__file__).resolve().parents[2] / "spec" / "provider-api-1.0-examples"
TOKEN = "tok-replay-0123"

REPLAY_ROWS = {
    "terminal.v1.replay_offset": "passed",
    "terminal.v1.replay_gap": "passed",
    "terminal.v1.input_bytes": "passed",
    "terminal.v1.displaced_close": "passed",
}
REPLAY_TESTS = tuple(REPLAY_ROWS)

#: The output a `replay` class keeps at least the last of (provider-api/terminal-replay).
RETAINED_BYTES = 1 << 20


def example(cls: type[Any]) -> Any:
    return from_json(cls, json.loads((EXAMPLES / f"{cls.__name__}.json").read_text("utf-8")))


class _Program:
    """The shell behind every view of one named terminal: all output it ever produced, the
    input bytes it accepted, and the one connection that is attached to it."""

    def __init__(self, request: TerminalRequest, retained: int = RETAINED_BYTES) -> None:
        self.request = request
        self.retained = retained
        self.log = bytearray()
        self.input_bytes = 0
        self.view: _View | None = None
        self.ended = False

    def emit(self, data: bytes) -> None:
        self.log += data
        if self.view is not None:
            self.view._wake.put_nowait(True)

    def write(self, data: bytes) -> None:
        """The program accepts `data` as input and echoes it; a `head -c` line is the driver
        op's way to ask for more than 1 MiB of output."""
        self.input_bytes += len(data)
        self.emit(data)
        if data.startswith(b"head -c"):
            want = int(data.split()[2])
            self.emit(bytes(want))
            self.emit(b"$ ")
        if data.startswith(b"exit "):
            if self.view is not None:
                self.view.exit_code = int(data.split()[1])
                self.view._wake.put_nowait(None)

    def attach(self, offset: int | None) -> _View:
        """A new view over the program: the connection it displaces closes with 4000, and an
        `offset` below the oldest byte held answers `gap` and starts at it."""
        if self.ended:
            raise SpsError("not_found", "No such terminal")
        old = self.view
        if old is not None:
            old.displace()
        start = 0 if offset is None else offset
        if start > len(self.log):
            raise SpsError("invalid_request", "output_offset is past the output produced")
        gap = None
        floor = max(0, len(self.log) - self.retained)
        if start < floor:
            gap = (start, floor)
            start = floor
        view = _View(self, start, gap)
        self.view = view
        return view


class _View(Terminal):
    """One attachment to a `_Program`: output from `position` onward, then what it produces."""

    def __init__(self, program: _Program, position: int, gap: tuple[int, int] | None) -> None:
        self._program = program
        self._position = position
        self._wake: asyncio.Queue[bool | None] = asyncio.Queue()
        self.gap = gap
        self.input_bytes = program.input_bytes
        self.exit_code: int | None = None
        self.close_code: int | None = None
        self.closed = False

    def displace(self) -> None:
        """Another attachment took over: this view ends with close code 4000."""
        self.close_code = 4000
        self._wake.put_nowait(None)

    async def write(self, data: bytes) -> None:
        self._program.write(data)

    async def resize(self, columns: int, rows: int) -> None:
        del columns, rows

    async def output(self) -> AsyncIterator[bytes]:
        while True:
            while self._position < len(self._program.log):
                chunk = bytes(self._program.log[self._position :])
                self._position = len(self._program.log)
                yield chunk
            if await self._wake.get() is None:
                return

    async def close(self) -> None:
        self.closed = True
        self._wake.put_nowait(None)


class ReplayProvider(Provider, manifest=False):
    """A provider whose `default` class claims `terminal` with `reattach` and `replay`: named
    terminals keep their whole output and replay it from `output_offset`, displaced
    connections close with 4000, and the reattach link states `input_bytes`."""

    provider_id = "replay"
    name = "Replay"
    spec_version = "1.0"
    credential_fields: ClassVar[tuple[CredentialField, ...]] = (CredentialField("token"),)

    def __init__(self, credentials: Mapping[str, str] | None = None) -> None:
        super().__init__(credentials or {"token": "k"})
        self.boxes: dict[str, Sandbox] = {}
        self.programs: dict[str, _Program] = {}
        self.count = 0

    async def discovery(self) -> Discovery:
        found: Discovery = example(Discovery)
        return dataclasses.replace(
            found,
            classes=[
                dataclasses.replace(
                    item,
                    gates={
                        **(item.gates or {}),
                        "terminal": [{"reattach": True, "replay": True}],
                    },
                )
                for item in found.classes
            ],
        )

    async def create(self, request: CreateRequest, *, idempotency_key: str) -> Sandbox:
        del request, idempotency_key
        self.count += 1
        box: Sandbox = dataclasses.replace(
            example(Sandbox), id=f"box-{self.count}", state="running", sandbox_class="default"
        )
        self.boxes[box.id] = box
        return box

    async def get(self, sandbox_id: str) -> Sandbox:
        if sandbox_id not in self.boxes:
            raise SpsError("not_found", "No such sandbox")
        return self.boxes[sandbox_id]

    async def list(
        self,
        *,
        labels: Mapping[str, str] | None = None,
        cursor: str | None = None,
        limit: int = 100,
    ) -> SandboxPage:
        del labels, cursor, limit
        return SandboxPage(sandboxes=list(self.boxes.values()), next_cursor=None)

    async def destroy(self, sandbox_id: str, *, discard_unsaved: bool = False) -> DestroyResult:
        del discard_unsaved
        self.boxes.pop(sandbox_id, None)
        return DestroyResult(sandbox_id=sandbox_id, state="destroyed")

    async def run(
        self, sandbox_id: str, request: RunRequest, *, idempotency_key: str | None = None
    ) -> Any:
        raise SpsError("unsupported", "the replay rows never run a command")

    async def files_read(self, sandbox_id: str, path: str) -> Any:
        raise SpsError("unsupported", "the replay rows never read files")

    async def files_write(self, *args: Any, **kwargs: Any) -> Any:
        raise SpsError("unsupported", "the replay rows never write files")

    async def process_start(self, sandbox_id: str, request: Any) -> Any:
        raise SpsError("unsupported", "the replay rows never start a process")

    async def process_output(self, *args: Any, **kwargs: Any) -> Any:
        raise SpsError("unsupported", "the replay rows never read a process")

    async def image_prepare(
        self,
        request: ImageRequest,
        *,
        context: AsyncIterable[bytes] | None = None,
        context_size: int | None = None,
        idempotency_key: str,
    ) -> PreparedImage:
        raise SpsError("unsupported", "the replay rows never prepare an image")

    async def image_get(self, image_id: str) -> PreparedImage:
        raise SpsError("unsupported", "the replay rows never read an image")

    async def image_delete(self, image_id: str) -> Any:
        raise SpsError("unsupported", "the replay rows never delete an image")

    async def match(self, request: CreateRequest) -> MatchResult:
        raise SpsError("unsupported", "the replay provider is not routed")

    async def terminal_open(self, sandbox_id: str, request: TerminalRequest) -> Terminal:
        await self.get(sandbox_id)
        program = _Program(request)
        view = program.attach(None)
        if request.id is not None:
            self.programs[request.id] = program
        return view

    async def terminal_reattach(
        self, sandbox_id: str, terminal_id: str, *, output_offset: int | None = None
    ) -> Terminal:
        del sandbox_id
        program = self.programs.get(terminal_id)
        if program is None:
            raise SpsError("not_found", "No such terminal")
        return program.attach(output_offset)

    def terminal_input_bytes(self, sandbox_id: str, terminal_id: str) -> int | None:
        del sandbox_id
        program = self.programs.get(terminal_id)
        if program is None:
            raise SpsError("not_found", "No such terminal")
        return program.input_bytes

    async def terminal_end(self, sandbox_id: str, terminal_id: str) -> None:
        del sandbox_id
        program = self.programs.pop(terminal_id, None)
        if program is not None:
            program.ended = True
            if program.view is not None:
                program.view.exit_code = 130
                program.view._wake.put_nowait(None)


class BrokenReplayProvider(ReplayProvider, manifest=False):
    """A provider whose reattach never ends the displaced connection: it returns a fresh view
    but leaves the old one attached and running."""

    async def terminal_reattach(
        self, sandbox_id: str, terminal_id: str, *, output_offset: int | None = None
    ) -> Terminal:
        del sandbox_id
        program = self.programs.get(terminal_id)
        if program is None:
            raise SpsError("not_found", "No such terminal")
        view = _View(program, 0, None)
        program.view = view
        return view  # the displaced view is never told: the bug under test


def replay_results(provider: Provider) -> dict[str, str]:
    report = run_tests(provider, TestOptions(tests=REPLAY_TESTS))
    return {str(row["id"]): str(row["result"]) for row in report["tests"]}


def test_the_replay_rows_pass_in_process() -> None:
    assert replay_results(ReplayProvider()) == REPLAY_ROWS


def test_the_replay_rows_pass_through_the_served_app(served: int) -> None:
    client = HttpProvider(f"http://127.0.0.1:{served}", TOKEN, allow_plain_http=True)
    assert replay_results(client) == REPLAY_ROWS


def test_a_provider_that_never_displaces_fails_displaced_close() -> None:
    results = replay_results(BrokenReplayProvider())
    assert results["terminal.v1.displaced_close"] in ("failed", "error"), results


# --- the served form ---------------------------------------------------------------------------


class _Clock:
    def __call__(self) -> float:
        return 1000.0


@pytest.fixture()
def served() -> Iterator[int]:
    import uvicorn  # noqa: PLC0415 - the `http` extra

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(ReplayProvider, clock=_Clock()),
            host="127.0.0.1",
            port=port,
            log_level="error",
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline, "the server did not start"
        time.sleep(0.02)
    try:
        yield port
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def test_the_link_states_input_bytes_and_the_wire_carries_gap_and_4000(served: int) -> None:
    """Over HTTP the link's `input_bytes` reaches the client, a `gap` message lands on the
    terminal, and a displaced connection's close code is 4000."""

    async def main() -> None:
        async def drain(terminal: Terminal) -> None:
            try:
                async for _ in terminal.output():
                    pass
            except SpsError:
                pass  # a displaced connection ends with a provider_error and code 4000

        provider = HttpProvider(f"http://127.0.0.1:{served}", TOKEN, allow_plain_http=True)
        try:
            box = await provider.create(CreateRequest(), idempotency_key="k1-abcdef")
            first = await provider.terminal_open(box.id, TerminalRequest(id="t-01234567"))
            pumping = asyncio.create_task(drain(first))
            await first.write(b"echo hi\n")
            second = await provider.terminal_reattach(box.id, "t-01234567")
            assert second.input_bytes == len(b"echo hi\n")
            await asyncio.wait_for(pumping, 10)
            assert first.close_code == 4000
            await second.write(b"head -c 1258291 /dev/zero\n")
            third = await provider.terminal_reattach(box.id, "t-01234567", output_offset=0)
            # The `gap` text frame arrives before the first output byte.
            await third.output().__aiter__().__anext__()
            assert third.gap is not None
            start, to = third.gap
            assert start == 0 and to > 0
            await second.close()
            await third.close()
        finally:
            await provider.aclose()

    asyncio.run(asyncio.wait_for(main(), 60))
