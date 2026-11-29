# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The 1.0 driver with the steps that probe what a class does not claim.

Three refusals keep a caller's contract with a class honest:

- `create.unclaimed_sections` creates with a `requirements` section the class's gates do not
  claim: the create is refused with `unsupported` and makes nothing (rule
  `provider-api/unmet-request-refused`).
- `native.unclaimed_ops` calls the optional operations the class does not claim, directly on the
  provider, where the runner's own `unsupported` filter would never send them: every one answers
  `unsupported` (rule `provider-api/unclaimed-operations`).
- `user.unclaimed` names `user` on `run`, `files.write` and `process.start` where the
  `user_selection` knob for the operation is not claimed: `unsupported`, not a user lookup (rule
  `provider-api/user-selection-unclaimed`).

The steps are subclasses of their own, as `create.stated_facts` is: only the rows that use them
digest this module.
"""

from __future__ import annotations

import inspect
from collections.abc import AsyncIterator, Callable, Mapping
from typing import Any

from sandbox_provider_spec.driver import (
    Inputs,
    NativeFailure,
    NotRun,
    Observation,
    Unsupported,
)
from sandbox_provider_spec.v1.suite_driver_stated_values import StatedValuesDriver
from sandbox_provider_spec.v1.types import (
    FileLinkRequest,
    ProcessStartRequest,
    RunRequest,
    SnapshotRequest,
    TerminalRequest,
)

#: Why the section step does not run for a class that claims every probed section.
ALL_SECTIONS_CLAIMED = "the class claims every requirement section the step probes"
#: Why the operation step does not run for a class that claims every probed operation.
ALL_OPS_CLAIMED = "the class claims every operation the step probes"
#: Why the user step does not run for a class that claims all three `user_selection` knobs.
ALL_USER_KNOBS_CLAIMED = "the class claims the user_selection of every operation the step probes"


def _takes(method: Callable[..., Any], name: str) -> bool:
    """True when the bound method's signature can express a `name` argument."""
    try:
        params = inspect.signature(method).parameters.values()
    except (TypeError, ValueError):
        return True
    return any(p.name == name or p.kind == p.VAR_KEYWORD for p in params)


#: The smallest valid `requirements` body for each section the step probes.
SECTION_PROBES: Mapping[str, Mapping[str, object]] = {
    "fuse_mount": {},
    "idle_shutdown": {"on_idle": "paused"},
    "pause_resume": {"keeps": "files_only"},
    "previews": {"access": "public", "ports": [8080]},
    "network_lockdown": {"policy": "deny_all"},
    "hidden_secrets": {"inject_into": ["sps-probe.invalid"]},
    "snapshots": {"original_after": "continues"},
    "custom_images": {},
    "user_selection": {"commands": True},
    "processes": {"input": True},
    "terminal": {"reattach": True},
    "docker": {},
    "tcp_ports": {"tls": "none", "ports": [8443]},
    "desktop": {"live_view": True},
    "file_links": {"operations": ["read"]},
}

#: The `user_selection` knob an operation's `user` needs, and the call that names `root`
#: (a user every sandbox has, so an accepted ask is the operation serving an unclaimed knob).
USER_PROBES = ("run.user", "files.write.user", "process.start.user")


class UnclaimedDriver(StatedValuesDriver):
    """The tester's driver plus the `create.unclaimed_sections`, `native.unclaimed_ops` and
    `user.unclaimed` steps."""

    #: The gates the class a test runs on claims (the tester sets it beside `class_resources`),
    #: or None when discovery was not read.
    class_gates: Mapping[str, object] | None = None

    def create_unclaimed_sections(self, target: object, inputs: Inputs) -> Observation:
        """Create once per requirement section the class does not claim. `unsupported` is the
        right refusal; another refusal code still refuses but misses the code, and an accepted
        create is reported as `served`."""
        del target, inputs
        gates = self.class_gates or {}
        if self.class_gates is None:
            raise NotRun("discovery_not_read")
        probes = {section: body for section, body in SECTION_PROBES.items() if section not in gates}
        if not probes and not self._unclaimed_access():
            raise NotRun(ALL_SECTIONS_CLAIMED)
        served: list[str] = []
        for section, body in probes.items():
            try:
                self.create(None, {"requirements": {section: dict(body)}})
            except Unsupported:
                continue
            except NativeFailure as error:
                served.append(f"{section}:{error.code}")
            else:
                served.append(f"{section}:created")
        if self._unclaimed_access():
            try:
                self.create(
                    None, {"requirements": {"previews": {"access": "private", "ports": [8080]}}}
                )
            except Unsupported:
                pass
            except NativeFailure as error:
                served.append(f"previews.access:{error.code}")
            else:
                served.append("previews.access:created")
        if served:
            raise NativeFailure(f"unclaimed_section_served:{','.join(sorted(served))}")
        return {"served": served}

    def _unclaimed_access(self) -> bool:
        """`private` preview access is a claim no variant makes: a `previews` section is claimed
        but every variant's `access` leaves `private` out."""
        previews = (self.class_gates or {}).get("previews")
        if previews is None:
            return False
        variants = previews if isinstance(previews, (list, tuple)) else (previews,)
        offered = {
            access
            for variant in variants
            if isinstance(variant, Mapping)
            for access in cast_list(variant.get("access"))
        }
        return "private" not in offered

    def _native_probes(self, sandbox_id: str) -> Mapping[str, Callable[[], Any]]:
        """One call per optional operation, made on the provider, never through `self.call`
        (which refuses the operation as unclaimed before the provider sees it). The probes that
        mutate the sandbox come last, so a wrongly-served call disturbs as little as possible."""
        api = self.api
        return {
            "preview.link": lambda: self.wait(api.preview_link(sandbox_id, 8080)),
            "preview.revoke": lambda: self.wait(
                api.preview_revoke(sandbox_id, "sps-no-such-preview")
            ),
            "tcp.link": lambda: self.wait(api.tcp_link(sandbox_id, 8080)),
            "files.link": lambda: self.wait(
                api.files_link(
                    sandbox_id,
                    FileLinkRequest(path="/etc/hostname", operation="read", lifetime_seconds=60),
                )
            ),
            "files.list": lambda: self.wait(api.files_list(sandbox_id, "/tmp")),
            "files.mkdir": lambda: self.wait(api.files_mkdir(sandbox_id, "/tmp/sps-probe-dir")),
            "files.remove": lambda: self.wait(api.files_remove(sandbox_id, "/tmp/sps-probe-dir")),
            "files.exists": lambda: self.wait(api.files_exists(sandbox_id, "/tmp/sps-probe")),
            "labels.update": lambda: self.wait(
                api.labels_update(sandbox_id, {"sps.probe": "unclaimed"})
            ),
            "run.base64": lambda: self.wait(
                api.run(sandbox_id, RunRequest(argv=["true"], output="base64"))
            ),
            "snapshot.get": lambda: self.wait(api.snapshot_get("sps-no-such-snapshot")),
            "snapshot.list": lambda: self.wait(api.snapshot_list(sandbox_id=sandbox_id)),
            "snapshot.delete": lambda: self.wait(api.snapshot_delete("sps-no-such-snapshot")),
            "snapshot.cost": lambda: self.wait(api.snapshot_cost("sps-no-such-snapshot")),
            "image.get": lambda: self.wait(api.image_get("sps-no-such-image")),
            "image.list": lambda: self.wait(api.image_list()),
            "image.delete": lambda: self.wait(api.image_delete("sps-no-such-image")),
            "image.cost": lambda: self.wait(api.image_cost("sps-no-such-image")),
            "terminal.open": lambda: self.wait(
                api.terminal_open(sandbox_id, TerminalRequest(argv=["/bin/true"]))
            ),
            "terminal.reattach": lambda: self.wait(
                api.terminal_reattach(sandbox_id, "sps-no-such-terminal")
            ),
            "terminal.end": lambda: self.wait(api.terminal_end(sandbox_id, "sps-no-such-terminal")),
            "process.write_stdin": lambda: self.wait(
                api.process_write_stdin(sandbox_id, "sps-no-such-process", b"x")
            ),
            "process.close_stdin": lambda: self.wait(
                api.process_close_stdin(sandbox_id, "sps-no-such-process")
            ),
            "process.cancel": lambda: self.wait(
                api.process_cancel(sandbox_id, "sps-no-such-process")
            ),
            "lifetime.extend": lambda: self.wait(api.lifetime_extend(sandbox_id, 60)),
            # `resume` with a lifetime only where the method takes one: a signature without it
            # can never serve `resume.lifetime`, so the claim is unmet by construction.
            "resume.lifetime": lambda: self.wait(api.resume(sandbox_id, lifetime_seconds=300)),
            # Mutating probes last: a wrongly-served pause or network change touches the sandbox
            # the row cleans up next.
            "pause": lambda: self.wait(api.pause(sandbox_id)),
            "resume": lambda: self.wait(api.resume(sandbox_id)),
            "network.update": lambda: self.wait(api.network_update(sandbox_id, "open")),
            "snapshot.create": lambda: self.wait(
                api.snapshot_create(sandbox_id, SnapshotRequest(), idempotency_key=self._key({}))
            ),
        }

    def native_unclaimed_ops(self, target: object, inputs: Inputs) -> Observation:
        """Call each optional operation the class does not claim. `unsupported` is the answer
        the contract gives an unclaimed operation; anything else is reported as `served`."""
        del inputs
        if self.class_gates is None:
            raise NotRun("discovery_not_read")
        sandbox_id = self._sandbox(target)
        probes = self._native_probes(sandbox_id)
        unclaimed = set(self.unsupported)
        # `files.exists` keeps a command fallback, so the runner never marks it unsupported; a
        # class that does not claim it must still answer the native operation `unsupported`.
        if "files.exists" in self.command_fallback:
            unclaimed.add("files.exists")
        # `resume.lifetime` only exists where `resume` takes `lifetime_seconds` (an adapter may
        # keep the older signature): a call it cannot express can never be served.
        if not _takes(self.api.resume, "lifetime_seconds"):
            probes = {name: probe for name, probe in probes.items() if name != "resume.lifetime"}
        todo = [name for name in probes if name in unclaimed]
        if not todo:
            raise NotRun(ALL_OPS_CLAIMED)
        served: list[str] = []
        for name in todo:
            try:
                made = probes[name]()
            except Unsupported:
                continue
            except NativeFailure:
                served.append(name)
            else:
                served.append(name)
                if name == "snapshot.create":
                    self._delete_probe_snapshot(made)
        if served:
            raise NativeFailure(f"unclaimed_op_served:{','.join(sorted(served))}")
        return {"served": served}

    def _delete_probe_snapshot(self, made: object) -> None:
        """Remove a snapshot an unclaimed `snapshot.create` wrongly made."""
        snapshot_id = getattr(made, "id", None)
        if not isinstance(snapshot_id, str):
            return
        try:
            self.wait(self.api.snapshot_delete(snapshot_id))
        except Exception:  # pylint: disable=broad-exception-caught
            pass

    def user_unclaimed(self, target: object, inputs: Inputs) -> Observation:
        """Name `user` where the `user_selection` knob is unclaimed: `unsupported`, never a run
        or write as that user."""
        del inputs
        if self.class_gates is None:
            raise NotRun("discovery_not_read")
        sandbox_id = self._sandbox(target)

        async def one_chunk() -> AsyncIterator[bytes]:
            yield b"x"

        probes: Mapping[str, Callable[[], Any]] = {
            "run.user": lambda: self.wait(
                self.api.run(sandbox_id, RunRequest(argv=["true"], user="root"))
            ),
            "files.write.user": lambda: self.wait(
                self.api.files_write(
                    sandbox_id, "/tmp/sps-user-probe", one_chunk(), size=1, user="root"
                )
            ),
            "process.start.user": lambda: self.wait(
                self.api.process_start(
                    sandbox_id, ProcessStartRequest(argv=["sleep", "1"], user="root")
                )
            ),
        }
        todo = [name for name in USER_PROBES if name in self.unsupported]
        # `files.write.user` only exists where `files_write` takes `user`: a call it cannot
        # express can never serve the knob.
        if not _takes(self.api.files_write, "user"):
            todo = [name for name in todo if name != "files.write.user"]
        if not todo:
            raise NotRun(ALL_USER_KNOBS_CLAIMED)
        served: list[str] = []
        for name in todo:
            try:
                probes[name]()
            except Unsupported:
                continue
            except NativeFailure:
                served.append(name)
            else:
                served.append(name)
        if served:
            raise NativeFailure(f"unclaimed_user_served:{','.join(sorted(served))}")
        return {"served": served}


def cast_list(value: object) -> tuple[object, ...]:
    """A claim field that is one value or a list of them, as a tuple."""
    if isinstance(value, (list, tuple)):
        return tuple(value)
    return () if value is None else (value,)
