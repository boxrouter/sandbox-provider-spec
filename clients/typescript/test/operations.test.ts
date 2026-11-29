// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

import assert from "node:assert/strict";
import { test } from "node:test";

import { SpsClient } from "../src/index.js";
import { decode, fakeFetch, json, text } from "./fake-fetch.js";

const TOKEN = "sps1.secret-token-value";
const BASE = "https://provider.example/sps";

function client(...answers: Parameters<typeof fakeFetch>) {
  const fake = fakeFetch(...answers);
  return { sps: new SpsClient({ baseUrl: BASE, token: TOKEN, fetch: fake.fetch }), calls: fake.calls };
}

function only<T>(items: T[]): T {
  assert.equal(items.length, 1);
  return items[0] as T;
}

const SANDBOX = { id: "sbx-1", state: "running" };

test("every request carries the bearer token, identity encoding and manual redirects", async () => {
  const { sps, calls } = client(json({}));
  await sps.discovery();
  const call = only(calls);
  assert.equal(call.headers.get("authorization"), `Bearer ${TOKEN}`);
  assert.equal(call.headers.get("accept-encoding"), "identity");
  assert.equal(call.redirect, "manual");
});

test("discovery: GET /v1/discovery with no body", async () => {
  const { sps, calls } = client(json({ provider: { id: "example" } }));
  const result = await sps.discovery();
  const call = only(calls);
  assert.equal(call.method, "GET");
  assert.equal(call.url.href, `${BASE}/v1/discovery`);
  assert.equal(call.body.byteLength, 0);
  assert.deepEqual(result, { provider: { id: "example" } });
});

test("create: POST /v1/sandboxes with a JSON body and an Idempotency-Key", async () => {
  const { sps, calls } = client(json(SANDBOX, 201), json(SANDBOX, 200));
  const request = { lifetime_seconds: 60, labels: { run: "a" } };
  await sps.create(request);
  await sps.create(request, { idempotencyKey: "retry-key-0001" });
  const [generated, given] = calls;
  assert.ok(generated && given);
  assert.equal(generated.method, "POST");
  assert.equal(generated.url.pathname, "/sps/v1/sandboxes");
  assert.equal(generated.headers.get("content-type"), "application/json");
  assert.deepEqual(JSON.parse(decode(generated.body)), request);
  assert.match(generated.headers.get("idempotency-key") ?? "", /^[a-z0-9][a-z0-9-]{7,62}$/);
  assert.equal(given.headers.get("idempotency-key"), "retry-key-0001");
});

test("create refuses an invalid Idempotency-Key before sending", async () => {
  const { sps, calls } = client();
  await assert.rejects(sps.create({}, { idempotencyKey: "Short" }), { code: "invalid_request" });
  assert.equal(calls.length, 0);
});

test("get: GET /v1/sandboxes/{id}", async () => {
  const { sps, calls } = client(json(SANDBOX));
  assert.deepEqual(await sps.get("sbx-1"), SANDBOX);
  const call = only(calls);
  assert.equal(call.method, "GET");
  assert.equal(call.url.pathname, "/sps/v1/sandboxes/sbx-1");
});

test("list: one label parameter per filter, then cursor and limit", async () => {
  const { sps, calls } = client(json({ sandboxes: [] }));
  await sps.list({ labels: { run: "a", team: "x=y" }, cursor: "c1", limit: 5 });
  const call = only(calls);
  assert.equal(call.method, "GET");
  assert.equal(call.url.pathname, "/sps/v1/sandboxes");
  assert.deepEqual(call.url.searchParams.getAll("label"), ["run=a", "team=x=y"]);
  assert.equal(call.url.searchParams.get("cursor"), "c1");
  assert.equal(call.url.searchParams.get("limit"), "5");
});

test("list without options sends no query, and refuses a label key with =", async () => {
  const { sps, calls } = client(json({ sandboxes: [] }));
  await sps.list();
  assert.equal(only(calls).url.search, "");
  await assert.rejects(sps.list({ labels: { "a=b": "c" } }), { code: "invalid_request" });
});

test("destroy: DELETE /v1/sandboxes/{id}", async () => {
  const { sps, calls } = client(json({ id: "sbx-1" }));
  await sps.destroy("sbx-1");
  const call = only(calls);
  assert.equal(call.method, "DELETE");
  assert.equal(call.url.pathname, "/sps/v1/sandboxes/sbx-1");
});

test("run: POST /v1/sandboxes/{id}/run with the request as the body", async () => {
  const result = { exit_code: 0, stdout: "hello\n", stderr: "", stdout_truncated: false, stderr_truncated: false, timed_out: false };
  const { sps, calls } = client(json(result));
  const out = await sps.run("sbx-1", { argv: ["echo", "hello"], timeout_ms: 5000 });
  const call = only(calls);
  assert.equal(call.method, "POST");
  assert.equal(call.url.pathname, "/sps/v1/sandboxes/sbx-1/run");
  assert.deepEqual(JSON.parse(decode(call.body)), { argv: ["echo", "hello"], timeout_ms: 5000 });
  assert.equal(out.stdout, "hello\n");
});

test("filesRead: GET /files?path= returns the body stream", async () => {
  const { sps, calls } = client(text("file bytes", 200, { "Content-Type": "application/octet-stream" }));
  const stream = await sps.filesRead("sbx-1", "/tmp/a b.txt");
  const call = only(calls);
  assert.equal(call.method, "GET");
  assert.equal(call.url.pathname, "/sps/v1/sandboxes/sbx-1/files");
  assert.equal(call.url.searchParams.get("path"), "/tmp/a b.txt");
  assert.equal(await new Response(stream).text(), "file bytes");
});

test("filesWrite: PUT /files?path= with a Uint8Array and its Content-Length", async () => {
  const { sps, calls } = client(json({ path: "/tmp/a", size: 3 }));
  const info = await sps.filesWrite("sbx-1", "/tmp/a", new Uint8Array([1, 2, 3]), { user: "dev" });
  const call = only(calls);
  assert.equal(call.method, "PUT");
  assert.equal(call.url.pathname, "/sps/v1/sandboxes/sbx-1/files");
  assert.equal(call.url.searchParams.get("path"), "/tmp/a");
  assert.equal(call.url.searchParams.get("user"), "dev");
  assert.equal(call.headers.get("content-type"), "application/octet-stream");
  assert.equal(call.headers.get("content-length"), "3");
  assert.deepEqual([...call.body], [1, 2, 3]);
  assert.deepEqual(info, { path: "/tmp/a", size: 3 });
});

function streamOf(...pieces: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const piece of pieces) controller.enqueue(encoder.encode(piece));
      controller.close();
    },
  });
}

test("filesWrite: a stream needs its size and arrives whole", async () => {
  const { sps, calls } = client(json({ path: "/tmp/a", size: 6 }));
  await assert.rejects(sps.filesWrite("sbx-1", "/tmp/a", streamOf("abc")), { code: "invalid_request" });
  assert.equal(calls.length, 0);
  await sps.filesWrite("sbx-1", "/tmp/a", streamOf("abc", "def"), { size: 6 });
  const call = only(calls);
  assert.equal(call.headers.get("content-length"), "6");
  assert.equal(decode(call.body), "abcdef");
});

test("filesWrite: a stream longer or shorter than size fails and is not reported as written", async () => {
  for (const [pieces, size] of [[["abcdef"], 3], [["abc"], 6]] as const) {
    const { sps } = client(async (request) => {
      await request.body;
      return json({ path: "/tmp/a", size });
    });
    await assert.rejects(sps.filesWrite("sbx-1", "/tmp/a", streamOf(...pieces), { size }), {
      code: "invalid_request",
    });
  }
});

test("filesWrite refuses a Uint8Array that is not size bytes long", async () => {
  const { sps } = client();
  await assert.rejects(sps.filesWrite("sbx-1", "/tmp/a", new Uint8Array(2), { size: 3 }), {
    code: "invalid_request",
  });
});

test("processStart: POST /processes", async () => {
  const { sps, calls } = client(json({ id: "p1", sandbox_id: "sbx-1", started_at: "2026-01-01T00:00:00Z" }));
  const process = await sps.processStart("sbx-1", { argv: ["sleep", "1"] });
  const call = only(calls);
  assert.equal(call.method, "POST");
  assert.equal(call.url.pathname, "/sps/v1/sandboxes/sbx-1/processes");
  assert.deepEqual(JSON.parse(decode(call.body)), { argv: ["sleep", "1"] });
  assert.equal(process.id, "p1");
});

test("processOutput: GET /processes/{id}/output with wait_ms and cursor", async () => {
  const { sps, calls } = client(json({ chunks: [] }), json({ chunks: [] }));
  await sps.processOutput("sbx-1", "p1");
  await sps.processOutput("sbx-1", "p1", { cursor: "k", waitMs: 250 });
  const [first, second] = calls;
  assert.ok(first && second);
  assert.equal(first.method, "GET");
  assert.equal(first.url.pathname, "/sps/v1/sandboxes/sbx-1/processes/p1/output");
  assert.equal(first.url.searchParams.get("wait_ms"), "0");
  assert.equal(first.url.searchParams.get("cursor"), null);
  assert.equal(second.url.searchParams.get("wait_ms"), "250");
  assert.equal(second.url.searchParams.get("cursor"), "k");
});

test("cost: GET /cost with an optional created_at hint", async () => {
  const { sps, calls } = client(json({ status: "accruing" }), json({ status: "final" }));
  await sps.cost("sbx-1");
  await sps.cost("sbx-1", { createdAt: "2026-01-01T00:00:00Z" });
  const [plain, hinted] = calls;
  assert.ok(plain && hinted);
  assert.equal(plain.url.pathname, "/sps/v1/sandboxes/sbx-1/cost");
  assert.equal(plain.url.search, "");
  assert.equal(hinted.url.searchParams.get("created_at"), "2026-01-01T00:00:00Z");
});

test("request(): any JSON operation, for the optional ones", async () => {
  const { sps, calls } = client(json({ labels: { a: "b" } }));
  const result = await sps.request<{ labels: Record<string, string> }>(
    "PATCH",
    "/v1/sandboxes/sbx-1/labels",
    { body: { set: { a: "b" } }, query: [["x", 1]] },
  );
  const call = only(calls);
  assert.equal(call.method, "PATCH");
  assert.equal(call.url.pathname, "/sps/v1/sandboxes/sbx-1/labels");
  assert.equal(call.url.searchParams.get("x"), "1");
  assert.deepEqual(JSON.parse(decode(call.body)), { set: { a: "b" } });
  assert.deepEqual(result, { labels: { a: "b" } });
});

test("an id that could change the path is refused before sending", async () => {
  const { sps, calls } = client();
  for (const id of ["../other", "a/b", "", "..", "a?b", "x".repeat(129)]) {
    await assert.rejects(sps.get(id), { code: "invalid_request" });
  }
  await assert.rejects(sps.processOutput("sbx-1", "../p"), { code: "invalid_request" });
  assert.equal(calls.length, 0);
});

test("a base URL path and a trailing slash are kept and trimmed", async () => {
  const fake = fakeFetch(json({}));
  const sps = new SpsClient({ baseUrl: "https://provider.example/sps///", token: TOKEN, fetch: fake.fetch });
  assert.equal(sps.baseUrl, "https://provider.example/sps");
  await sps.discovery();
  assert.equal(only(fake.calls).url.href, "https://provider.example/sps/v1/discovery");
});
