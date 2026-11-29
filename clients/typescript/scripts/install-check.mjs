// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

// What an installed package must do without a server: import, accept loopback `http://`, and refuse
// plain `http://` to any other host. Run it with `in-clean-directory.sh`.
import assert from "node:assert/strict";

import { SpsClient, SpsError } from "@boxrouter/sandbox-provider-spec-client";

assert.throws(
  () => new SpsClient({ baseUrl: "http://sps.example.com", token: "token" }),
  (error) => error instanceof SpsError && error.code === "invalid_request",
);
new SpsClient({ baseUrl: "http://127.0.0.1:1", token: "token" });
new SpsClient({ baseUrl: "https://sps.example.com", token: "token" });
console.log("install check ok: imports, and refuses plain http:// to a host that is not loopback");
