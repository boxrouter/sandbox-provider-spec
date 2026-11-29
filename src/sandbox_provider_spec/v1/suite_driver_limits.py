# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The 1.0 driver with the steps that probe the contract's stated floors.

Four floors a provider accepts regardless of what else it limits natively:

- `run.long_arg`: an `argv` element of 32000 bytes (32768 shell-quoted is the contract's bound)
  reaches the program unchanged (`provider-api/argv-element-limit`).
- `create.large_environment`: an `environment` of nearly 65536 bytes reaches the sandbox
  (`provider-api/environment-limit`).
- `run.over_limit`: output over `output_limit_bytes` is a truncated result or a fault of the
  provider's own, never the caller's error (`provider-api/output-over-limit`).
- `run.utf8_output` and `process.output_utf8`: text output is the UTF-8 decoding of the bytes
  the command or process wrote, whole characters even across the provider's own pages
  (`provider-api/run-text-utf8`, `provider-api/process-output-utf8`).
- `files.write_directory`: a `files.write` on a directory is `invalid_request`, never reported
  done (`provider-api/files-directory-invalid`).

The steps are subclasses of their own, as `create.stated_facts` is: only the rows that use them
digest this module.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sandbox_provider_spec.driver import (
    Differs,
    Inputs,
    NativeFailure,
    Observation,
    Unsupported,
)
from sandbox_provider_spec.v1.suite_driver_unclaimed import UnclaimedDriver
from sandbox_provider_spec.v1.types import RunRequest

#: The `argv` element the step sends: 32000 bytes, well under the 32768 shell-quoted bound.
LONG_ARG_BYTES = 32000

#: The `environment` value the step sends: names and values together stay under 65536 bytes.
ENV_VALUE_BYTES = 65000

#: The `output_limit_bytes` the step asks for, and the bytes the command writes past it.
OUTPUT_LIMIT = 1024
OUTPUT_WRITTEN = 4096

#: The multi-byte characters of the output-decode probes: `€` is three UTF-8 bytes, so 6000 of
#: them span whatever page or buffer boundaries a provider's own decoding may carry.
UTF8_RUN_CHARS = 6000
UTF8_PROCESS_CHARS = 21000

#: How long `process.output_utf8` reads pages for the process's exit and its last output.
PROCESS_OUTPUT_BUDGET_SECONDS = 60


class LimitsDriver(UnclaimedDriver):
    """The tester's driver plus the stated-floor steps."""

    def run_long_arg(self, target: object, inputs: Inputs) -> Observation:
        """`wc -c` the 32000-byte argument inside the sandbox: it reached the program unchanged
        only when the count comes back."""
        del inputs
        result = self.wait(
            self.api.run(
                self._sandbox(target),
                RunRequest(
                    argv=[
                        "bash",
                        "-c",
                        'printf %s "$1" | wc -c',
                        "bash",
                        "x" * LONG_ARG_BYTES,
                    ]
                ),
            )
        )
        return {"matched": result.exit_code == 0 and result.stdout.strip() == str(LONG_ARG_BYTES)}

    def create_large_environment(self, target: object, inputs: Inputs) -> Observation:
        """Create with an environment just under the 65536-byte bound and read the variable back
        inside: `env_bytes` counts what reached the program."""
        del target, inputs
        created = self._create({"environment": {"SPS_BIG": "x" * ENV_VALUE_BYTES}})
        counted = self.run(created, {"bash_script": 'printf %s "$SPS_BIG" | wc -c'})
        stdout = counted["stdout"]
        if isinstance(stdout, bytes):
            stdout = stdout.decode()
        try:
            env_bytes = int(str(stdout).strip())
        except (TypeError, ValueError):
            env_bytes = -1
        return {"env_bytes": env_bytes, "resource": created["resource"]}

    def run_over_limit(self, target: object, inputs: Inputs) -> Observation:
        """A command writes more than `output_limit_bytes`: the answer is a truncated result or
        the provider's own fault, never `invalid_request` or `too_large` (the caller's faults)."""
        del inputs
        try:
            result = self.wait(
                self.api.run(
                    self._sandbox(target),
                    RunRequest(
                        argv=[
                            "bash",
                            "-c",
                            f"head -c {OUTPUT_WRITTEN} /dev/zero | tr '\\0' x",
                        ],
                        output_limit_bytes=OUTPUT_LIMIT,
                    ),
                )
            )
        except NativeFailure as error:
            if error.code in {"too_large", "invalid_request"}:
                raise NativeFailure(f"output_limit_caller_fault:{error.code}") from None
            raise
        written = "x" * len(result.stdout)
        if len(result.stdout.encode()) > OUTPUT_LIMIT or result.stdout != written:
            raise Differs("stdout")
        if not result.stdout_truncated:
            raise Differs("stdout_truncated")
        return {"truncated": result.stdout_truncated}

    def run_utf8_output(self, target: object, inputs: Inputs) -> Observation:
        """A command writes `€` 6000 times: `stdout` is the UTF-8 decoding of those bytes, all
        18000 of them, as one 6000-character text."""
        del inputs
        result = self.wait(
            self.api.run(
                self._sandbox(target),
                RunRequest(
                    argv=[
                        "bash",
                        "-c",
                        f'printf "\\u20ac%.0s" {{1..{UTF8_RUN_CHARS}}}',
                    ]
                ),
            )
        )
        return {"matched": result.stdout == "€" * UTF8_RUN_CHARS}

    def process_output_utf8(self, target: object, inputs: Inputs) -> Observation:
        """Read a process's output in the provider's own pages until it exits: the text joins
        back to `€` 21000 times, every character whole across page boundaries."""
        del inputs
        handle = self._process(target)
        wanted = "€" * UTF8_PROCESS_CHARS
        collected: list[str] = []
        cursor: str | None = None
        deadline = self.clock() + PROCESS_OUTPUT_BUDGET_SECONDS
        while self.clock() < deadline:
            page = self.wait(
                self.api.process_output(
                    handle.sandbox_id, handle.process_id, cursor=cursor, wait_ms=5000
                )
            )
            collected.extend(chunk.data for chunk in page.chunks if chunk.stream == "stdout")
            cursor = page.next_cursor
            if page.state == "exited" and not page.chunks:
                return {"matched": "".join(collected) == wanted}
            if page.state == "exited" and len("".join(collected)) >= len(wanted):
                return {"matched": "".join(collected) == wanted}
        raise NativeFailure("process_output_no_eof") from None

    def files_write_directory(self, target: object, inputs: Inputs) -> Observation:
        """`files.write` on a path that is a directory answers `invalid_request`; a reported
        success is `directory_write_served`, another refusal code `directory_write_wrong_code`."""
        del inputs
        sandbox_id = self._sandbox(target)
        made = False
        if "files.mkdir" not in self.unsupported:
            try:
                self.wait(self.api.files_mkdir(sandbox_id, "/tmp/sps-probe-dir", parents=True))
                made = True
            except Unsupported:
                pass  # claimed but not served: make the directory the other way
        if not made:
            self.wait(
                self.api.run(sandbox_id, RunRequest(argv=["mkdir", "-p", "/tmp/sps-probe-dir"]))
            )
        data = b"sps-directory-probe\n"

        async def chunks() -> AsyncIterator[bytes]:
            yield data

        try:
            self.wait(
                self.api.files_write(sandbox_id, "/tmp/sps-probe-dir", chunks(), size=len(data))
            )
        except NativeFailure as error:
            if error.code == "invalid_request":
                return {"refused": True}
            raise NativeFailure(f"directory_write_wrong_code:{error.code}") from None
        except Exception as error:  # pylint: disable=broad-exception-caught
            # A non-SpsError is a provider_error on the wire: still not `invalid_request`.
            raise NativeFailure(f"directory_write_wrong_code:{type(error).__name__}") from None
        raise NativeFailure("directory_write_served") from None
