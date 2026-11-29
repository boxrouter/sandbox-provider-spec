# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""The twelve error codes of the 1.0 provider API and the exception that carries them."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Literal, get_args

ErrorCode = Literal[
    "invalid_request",
    "unauthenticated",
    "forbidden",
    "not_found",
    "conflict",
    "too_large",
    "unsupported",
    "quota_exceeded",
    "rate_limited",
    "unavailable",
    "timeout",
    "provider_error",
]
Outcome = Literal["failed", "unknown"]
Fault = Literal["caller", "provider"]

# Each code with the HTTP status that mirrors it and the party at fault. The code is
# authoritative; the status only mirrors it.
ERROR_TABLE: dict[ErrorCode, tuple[int, Fault]] = {
    "invalid_request": (400, "caller"),
    "unauthenticated": (401, "caller"),
    "forbidden": (403, "caller"),
    "not_found": (404, "caller"),
    "conflict": (409, "caller"),
    "too_large": (413, "caller"),
    "unsupported": (422, "caller"),
    "quota_exceeded": (402, "caller"),
    "rate_limited": (429, "caller"),
    "unavailable": (503, "provider"),
    "timeout": (504, "provider"),
    "provider_error": (500, "provider"),
}
PROVIDER_FAULT: frozenset[ErrorCode] = frozenset(
    code for code, (_, fault) in ERROR_TABLE.items() if fault == "provider"
)

assert set(ERROR_TABLE) == set(get_args(ErrorCode))


_DETAIL_CODE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class SpsError(Exception):  # pylint: disable=too-many-instance-attributes
    """An operation failed. `str()` is `<code>: <message>`.

    `outcome` says whether the operation had any effect: "failed" means none, "unknown" means
    that it may have taken effect. Caller-fault codes have outcome "failed", except
    `invalid_request`, which may be "unknown" when a streamed file upload's size differs
    from the declared size.

    `failed_step` is the 1-based Dockerfile instruction whose own command failed (on
    `image_prepare` and in `PreparedImage.error`). `field` is the request field at fault; on a
    `create` `provider_error`, `image` means the prepared image never booted.

    The five optional fields of the error body: `detail_code`, a finer reason under `code` that
    never changes what `code`, `outcome` or the HTTP status mean; `request_id`, the provider's id
    for the request; `fix`, what the caller can change (for people; no credential and no response
    body of another system); `doc_url`, a link to the document that explains the failure; and
    `operation_id`, the router's record of the operation, for reconciling an `unknown` outcome.

    `details` holds facts for programs about the failure, keyed as the provider documents them
    for its `detail_code`; it never changes what `code`, `outcome` or the HTTP status mean.
    """

    code: ErrorCode
    message: str
    outcome: Outcome
    retry_after_seconds: int | None
    failed_step: int | None
    field: str | None
    detail_code: str | None
    request_id: str | None
    fix: str | None
    doc_url: str | None
    operation_id: str | None
    details: Mapping[str, object] | None

    def __init__(  # pylint: disable=too-many-arguments
        self,
        code: ErrorCode,
        message: str,
        *,
        outcome: Outcome = "failed",
        retry_after_seconds: int | None = None,
        failed_step: int | None = None,
        field: str | None = None,
        detail_code: str | None = None,
        request_id: str | None = None,
        fix: str | None = None,
        doc_url: str | None = None,
        operation_id: str | None = None,
        details: Mapping[str, object] | None = None,
    ) -> None:
        if code not in ERROR_TABLE:
            raise ValueError(f"unknown error code: {code!r}")
        if outcome not in ("failed", "unknown"):
            raise ValueError(f"unknown outcome: {outcome!r}")
        if outcome == "unknown" and ERROR_TABLE[code][1] == "caller" and code != "invalid_request":
            raise ValueError(f"{code} is a caller fault, so its outcome is always 'failed'")
        if retry_after_seconds is not None and retry_after_seconds < 0:
            raise ValueError("retry_after_seconds cannot be negative")
        if failed_step is not None and failed_step < 1:
            raise ValueError("failed_step is 1-based")
        if field is not None and not field:
            raise ValueError("field cannot be empty")
        if detail_code is not None and not _DETAIL_CODE.fullmatch(detail_code):
            raise ValueError("detail_code is not a valid detail code")
        if fix is not None and len(fix) > 1024:
            raise ValueError("fix is over 1024 characters")
        for name, value in (("request_id", request_id), ("operation_id", operation_id)):
            if value is not None and not 1 <= len(value) <= 128:
                raise ValueError(f"{name} must be 1 to 128 characters")
        super().__init__(code, message)
        self.code = code
        self.message = message
        self.outcome = outcome
        self.retry_after_seconds = retry_after_seconds
        self.failed_step = failed_step
        self.field = field
        self.detail_code = detail_code
        self.request_id = request_id
        self.fix = fix
        self.doc_url = doc_url
        self.operation_id = operation_id
        self.details = details

    @property
    def http_status(self) -> int:
        return ERROR_TABLE[self.code][0]

    @property
    def fault(self) -> Fault:
        return ERROR_TABLE[self.code][1]

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"
