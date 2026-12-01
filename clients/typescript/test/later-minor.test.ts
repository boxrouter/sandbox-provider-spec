// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0

// A provider of a later 1.x minor may answer with words that this version does not define. The client
// passes them through, types every word list as open, and leaves out a class for another system.

import assert from "node:assert/strict";
import { test } from "node:test";

import type { Api, ErrorCode } from "../src/index.js";
import { SpsClient } from "../src/index.js";
import { fakeFetch, json } from "./fake-fetch.js";

function client(...answers: Parameters<typeof fakeFetch>) {
  const fake = fakeFetch(...answers);
  return new SpsClient({ baseUrl: "https://provider.example/sps", token: "sps1.token", fetch: fake.fetch });
}

/** True when `Word` accepts a string that the list does not name. */
type IsOpen<Word> = string extends Word ? true : false;

// These compile only while the generated lists are open. The error codes stay a closed list.
const open: [
  IsOpen<Api.PriceItem>,
  IsOpen<Api.PriceUnit>,
  IsOpen<Api.Sandbox["state"]>,
  IsOpen<NonNullable<Api.SandboxClass["lifetime_enforced_by"]>>,
  IsOpen<Api.DeclarationPolicyValue>, // a word list that is also one word or `unknown`
  IsOpen<ErrorCode>,
] = [true, true, true, true, true, false];

function enforcer(by: NonNullable<Api.SandboxClass["lifetime_enforced_by"]>): string {
  switch (by) {
    case "provider":
    case "router":
      return by;
    default: {
      // @ts-expect-error: a word of a later minor reaches this branch, so it is not `never`.
      const none: never = by;
      return `left out: ${String(none)}`;
    }
  }
}

test("a later minor's enum value, fact, section and price item reach the caller unchanged", async () => {
  const linux = {
    id: "default",
    lifetime_enforced_by: "quorum",
    resources: { cpu_kind: "shared", a_later_fact: ["x"] },
    gates: { a_later_section: [{ a_later_knob: "y" }] },
    operations: ["create", "a.later.operation"],
    prices: [{ item: "a_later_item", unit: "a_later_unit", usd: "1", a_later_rule: true }],
  };
  const sent = { spec_version: "1.9", classes: [linux], a_later_field: 1 };
  const discovery = await client(json(sent)).discovery();
  assert.deepEqual(discovery, sent);
  assert.equal(enforcer("quorum"), "left out: quorum");
  assert.equal(open.length, 6);
});

test("discovery leaves out a class for another system", async () => {
  const classes = [
    { id: "default" },
    { id: "stated", system: "linux" },
    { id: "mac", system: "macos", a_later_field: true },
    { id: "browser", system: "browser" },
    { id: "none", system: null },
  ];
  const discovery = await client(json({ classes })).discovery();
  assert.deepEqual(discovery.classes, [{ id: "default" }, { id: "stated", system: "linux" }]);
});

test("a later provider time kind and result field reach the caller unchanged", async () => {
  const sandbox = {
    id: "sbx-1",
    state: "running",
    times: [{ kind: "a_later_kind", at: "2026-11-29T00:00:00Z" }],
    a_later_field: "z",
  };
  assert.deepEqual(await client(json(sandbox)).get("sbx-1"), sandbox);
});
