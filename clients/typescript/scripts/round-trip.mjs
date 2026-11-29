// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

// A round trip through `SpsClient` against a running SPS server: discovery, create, run `echo hello`,
// write then read a small file, destroy. It reads SPS_BASE_URL and SPS_TOKEN from the environment
// (the token never goes on a command line) and exits 0 on success. It imports the package by name: in
// the checkout that is `dist/` (build first), and in another directory the installed package.
import assert from "node:assert/strict";

import { SpsClient } from "@boxrouter/sandbox-provider-spec-client";

const baseUrl = process.env.SPS_BASE_URL;
const token = process.env.SPS_TOKEN;
assert.ok(baseUrl && token, "set SPS_BASE_URL and SPS_TOKEN");

const client = new SpsClient({ baseUrl, token });
let sandboxId;
try {
  const discovery = await client.discovery();
  console.log(`discovery: provider ${discovery.provider?.id}, ${discovery.classes?.length ?? 0} class(es)`);

  const sandbox = await client.create({ lifetime_seconds: 120, labels: { source: "sps-ts-client" } });
  sandboxId = sandbox.id;
  console.log(`create: ${sandbox.id} (${sandbox.state})`);
  assert.equal(sandbox.state, "running");

  const result = await client.run(sandbox.id, { argv: ["echo", "hello"] });
  console.log(`run: exit ${result.exit_code}, stdout ${JSON.stringify(result.stdout)}`);
  assert.equal(result.exit_code, 0);
  assert.equal(result.stdout.trim(), "hello");

  const content = new TextEncoder().encode("hello from the TypeScript client\n");
  const written = await client.filesWrite(sandbox.id, "/tmp/sps-ts-client.txt", content);
  console.log(`files write: ${written.size} bytes`);
  const read = new Uint8Array(await new Response(await client.filesRead(sandbox.id, "/tmp/sps-ts-client.txt")).arrayBuffer());
  console.log(`files read: ${read.byteLength} bytes`);
  assert.deepEqual(read, content);
} finally {
  if (sandboxId !== undefined) {
    await client.destroy(sandboxId);
    console.log(`destroy: ${sandboxId}`);
  }
}
console.log("round trip ok");
