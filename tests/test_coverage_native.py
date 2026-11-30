# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""Native coverage resource bindings survive reconnect and creation failures."""

from __future__ import annotations

from types import SimpleNamespace
from typing import cast

from e2b.sandbox_sync.commands.command_handle import CommandHandle

from sandbox_provider_spec.drivers import e2b


def test_e2b_terminal_reconnect_uses_pty_identity_and_preserves_cleanup_parent() -> None:
    calls: list[int] = []

    class PTY:
        def connect(self, identity: int, *, timeout: int) -> CommandHandle:
            assert timeout == 15
            calls.append(identity)
            return cast(CommandHandle, SimpleNamespace(pid=identity, disconnect=lambda: None))

    driver = e2b.E2BDriver()
    original = driver.own("terminal", SimpleNamespace(pid=134), lambda: {"result": "deleted"})
    parent = SimpleNamespace(pty=PTY())
    attached = driver.terminal_reattach({"resource": original, "sandbox": parent}, {})
    assert attached["sandbox"] is parent
    assert calls == [134]
    assert not original.released
    assert driver.resources[-1].kind == "observer"
    assert driver.release(driver.resources[-1]) == {"kind": "observer", "result": "deleted"}
    assert not original.released
