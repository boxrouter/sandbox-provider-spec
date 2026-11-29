// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

import assert from "node:assert/strict";
import { inspect } from "node:util";
import { test } from "node:test";

import { ERRORS, SpsClient, SpsError, type ErrorCode } from "../src/index.js";
import { errorBody, fakeFetch, json, text } from "./fake-fetch.js";

const TOKEN = "sps1.secret-token-value";
const BASE = "https://provider.example";

function client(...answers: Parameters<typeof fakeFetch>) {
  const fake = fakeFetch(...answers);
  return new SpsClient({ baseUrl: BASE, token: TOKEN, fetch: fake.fetch });
}

const CODES = Object.keys(ERRORS) as ErrorCode[];

test("the twelve codes, their statuses and faults are those of section 11", () => {
  assert.deepEqual(
    Object.fromEntries(CODES.map((code) => [code, [ERRORS[code].status, ERRORS[code].fault]])),
    {
      invalid_request: [400, "caller"],
      unauthenticated: [401, "caller"],
      forbidden: [403, "caller"],
      not_found: [404, "caller"],
      conflict: [409, "caller"],
      too_large: [413, "caller"],
      unsupported: [422, "caller"],
      quota_exceeded: [402, "caller"],
      rate_limited: [429, "caller"],
      unavailable: [503, "provider"],
      timeout: [504, "provider"],
      provider_error: [500, "provider"],
    },
  );
});

for (const code of CODES) {
  test(`error mapping: ${code}`, async () => {
    const { status, fault } = ERRORS[code];
    const sps = client(errorBody(code, `message for ${code}`, status));
    await assert.rejects(sps.get("sbx-1"), (error: unknown) => {
      assert.ok(error instanceof SpsError);
      assert.equal(error.code, code);
      assert.equal(error.message, `message for ${code}`);
      assert.equal(error.status, status);
      assert.equal(error.fault, fault);
      assert.equal(error.outcome, "failed");
      return true;
    });
  });
}

test("the code is authoritative: the status only mirrors it", async () => {
  const sps = client(errorBody("not_found", "gone", 500));
  await assert.rejects(sps.get("sbx-1"), { code: "not_found", status: 500 });
});

test("outcome, retry_after_seconds, failed_step and field are kept", async () => {
  const sps = client(
    errorBody("provider_error", "boom", 500, { outcome: "unknown", failed_step: 3, field: "image" }),
    errorBody("rate_limited", "slow down", 429, { retry_after_seconds: 7 }),
    errorBody("unavailable", "later", 503, {}, { "Retry-After": "12" }),
  );
  await assert.rejects(sps.get("a"), { outcome: "unknown", failedStep: 3, field: "image" });
  await assert.rejects(sps.get("a"), { code: "rate_limited", retryAfterSeconds: 7 });
  await assert.rejects(sps.get("a"), { code: "unavailable", retryAfterSeconds: 12 });
});

test("a caller-fault code cannot carry an unknown outcome, except invalid_request", async () => {
  const sps = client(
    errorBody("not_found", "x", 404, { outcome: "unknown" }),
    errorBody("invalid_request", "size differs", 400, { outcome: "unknown" }),
  );
  await assert.rejects(sps.get("a"), { code: "not_found", outcome: "failed" });
  await assert.rejects(sps.get("a"), { code: "invalid_request", outcome: "unknown" });
});

test("a response without a valid error body is provider_error with an unknown outcome", async () => {
  const sps = client(
    text("<html>bad gateway</html>", 502),
    json({ error: { code: "no_such_code", message: "x", outcome: "failed" } }, 400),
    json({ message: "no error key" }, 500),
    text("", 500),
  );
  for (let attempt = 0; attempt < 4; attempt += 1) {
    await assert.rejects(sps.get("a"), { code: "provider_error", outcome: "unknown" });
  }
});

test("a redirect is provider_error and is never followed", async () => {
  const sps = client(new Response(null, { status: 302, headers: { Location: "https://elsewhere.example/" } }));
  await assert.rejects(sps.get("a"), { code: "provider_error", status: 302, outcome: "unknown" });
});

test("a success body that is not JSON is provider_error with an unknown outcome", async () => {
  const sps = client(text("not json", 200));
  await assert.rejects(sps.get("a"), { code: "provider_error", outcome: "unknown" });
});

test("a 2xx status that the operation does not list is an error", async () => {
  const sps = client(json({}, 202));
  await assert.rejects(sps.get("a"), { code: "provider_error" });
});

test("a failure of the connection is mapped, and its text never holds the token or the URL", async () => {
  const leak = new TypeError(`fetch failed: ${TOKEN} at ${BASE}/v1/discovery`);
  const abort = Object.assign(new Error(`timed out ${TOKEN}`), { name: "TimeoutError" });
  const sps = client(leak, abort);
  await assert.rejects(sps.discovery(), (error: unknown) => {
    assert.ok(error instanceof SpsError);
    assert.equal(error.code, "provider_error");
    assert.equal(error.outcome, "unknown");
    assert.ok(!error.message.includes(TOKEN) && !error.message.includes("provider.example"));
    return true;
  });
  await assert.rejects(sps.discovery(), (error: unknown) => {
    assert.ok(error instanceof SpsError);
    assert.equal(error.code, "timeout");
    assert.ok(!error.message.includes(TOKEN));
    return true;
  });
});

test("the token never appears in an error, a string form or an inspected client", async () => {
  const echoed = errorBody("unauthenticated", `bad token ${TOKEN}`, 401);
  const sps = client(echoed);
  await assert.rejects(sps.get("a"), (error: unknown) => {
    assert.ok(error instanceof SpsError);
    const everything = [error.message, error.stack ?? "", String(error), inspect(error), JSON.stringify(error)].join("\n");
    assert.ok(!everything.includes(TOKEN));
    assert.match(error.message, /bad token \[redacted\]/);
    return true;
  });
  const shown = [String(sps), inspect(sps), JSON.stringify(sps)].join("\n");
  assert.ok(!shown.includes(TOKEN));
});

test("a refused token or URL never echoes the token", () => {
  for (const make of [
    () => new SpsClient({ baseUrl: `https://user:${TOKEN}@provider.example`, token: TOKEN }),
    () => new SpsClient({ baseUrl: `https://provider.example/?key=${TOKEN}`, token: TOKEN }),
    () => new SpsClient({ baseUrl: BASE, token: `${TOKEN} with space` }),
  ]) {
    assert.throws(make, (error: unknown) => {
      assert.ok(error instanceof SpsError);
      assert.ok(!error.message.includes(TOKEN));
      return true;
    });
  }
});

test("base URL refusals", () => {
  const token = "t0ken";
  const refused: [string, string][] = [
    ["https://user@provider.example", "credentials"],
    ["https://user:pass@provider.example", "credentials"],
    ["https://@provider.example", "credentials"],
    ["https://provider.example?x=1", "query"],
    ["https://provider.example/?", "query"],
    ["https://provider.example/#frag", "fragment"],
    ["https://provider.example#", "fragment"],
    ["http://provider.example", "plain http"],
    ["http://10.0.0.5", "plain http"],
    ["http://localhost.example.com", "plain http"],
    ["ftp://provider.example", "scheme"],
    ["provider.example", "no scheme"],
    ["", "empty"],
  ];
  for (const [baseUrl, why] of refused) {
    assert.throws(() => new SpsClient({ baseUrl, token }), { code: "invalid_request" }, `${why}: ${baseUrl}`);
  }
  for (const baseUrl of ["http://localhost:8080", "http://127.0.0.1:18431", "http://127.1.2.3", "http://[::1]:9000", "https://provider.example/sps"]) {
    assert.doesNotThrow(() => new SpsClient({ baseUrl, token }), baseUrl);
  }
  assert.doesNotThrow(() => new SpsClient({ baseUrl: "http://provider.example", token, allowPlainHttp: true }));
});

test("an empty or malformed token is refused", () => {
  for (const token of ["", "has space", "tab\there", "naïve", "line\nbreak"]) {
    assert.throws(() => new SpsClient({ baseUrl: BASE, token }), { code: "unauthenticated" });
  }
});
