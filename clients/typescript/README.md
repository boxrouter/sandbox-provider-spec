<!-- SPDX-FileCopyrightText: BoxRouter, Inc. -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# TypeScript client for SPS servers

> **Alpha.** This package is at version `0.x`: any release may change what it exports.

`SpsClient` calls any server that implements the
[Sandbox Provider API](https://github.com/boxrouter/sandbox-provider-spec/blob/main/docs/implement.md)
from TypeScript. It has no runtime dependency: it uses the global `fetch` (Node 22 or later).
Its types are generated from the specification's single-file OpenAPI document,
[`openapi.yaml`](https://github.com/boxrouter/sandbox-provider-spec/blob/main/openapi.yaml).

## Install

This package is not on npm yet. Build it from a release tag of the
[specification repository](https://github.com/boxrouter/sandbox-provider-spec), `v0.7.6` or later:

```console
git clone --depth 1 --branch v0.7.6 https://github.com/boxrouter/sandbox-provider-spec
cd sandbox-provider-spec/clients/typescript
npm ci && npm run build
```

Then add that folder to your project with `npm install <path to the folder>`.

## Example

```ts
import { SpsClient, SpsError } from "@boxrouter/sandbox-provider-spec-client";

const client = new SpsClient({ baseUrl: "https://api.example.com/sps", token: process.env.SPS_TOKEN! });
const sandbox = await client.create({ lifetime_seconds: 120 });
try {
  const result = await client.run(sandbox.id, { argv: ["echo", "hello"] });
  console.log(result.exit_code, result.stdout);
} catch (error) {
  if (error instanceof SpsError) console.error(error.code, error.status, error.message);
  else throw error;
} finally {
  await client.destroy(sandbox.id);
}
```

## What it does

One method for each required operation: `discovery`, `create`, `get`, `list`, `destroy`, `run`,
`filesRead`, `filesWrite`, `processStart`, `processOutput` and `cost`. `request()` calls an optional
operation and returns its JSON result; name the result type from `Api`, the generated types, which the
package also exports.

- `create` sends an `Idempotency-Key`, generated unless you pass one. Pass your own to retry after an
  `unknown` outcome.
- `filesRead` returns the response body as a stream, and `filesWrite` takes a `Uint8Array` or a
  `ReadableStream` with its `size`.
- An error response raises `SpsError` with the spec's `code`, `message`, HTTP `status` and `outcome`.
- The client refuses a base URL with credentials, a query or a fragment, and plain `http://` for a host
  that is not loopback. The token goes only in the `Authorization` header and never in an error message.
- It checks what it sends, not what it receives: a response is typed from the generated file, not
  validated against the schema.

## Words from a later minor

A provider of a later 1.x minor may answer with a field, a fact, a section or a word that this version
does not define
([Compatibility](https://github.com/boxrouter/sandbox-provider-spec#compatibility)).

- The client passes them through unchanged. The one exception: `discovery()` leaves out a class for
  an operating system other than Linux.
- Every word list in the generated types is open (`'a' | 'b' | (string & {})`), so a `switch` over
  one needs a `default` branch. `ErrorCode` and `Outcome` stay closed: 1.x never adds to them, and an
  `SpsError` holds only those words.
- Your code does what the specification asks of a consumer (rule
  `provider-api/unknown-words-left-out`): leave out what holds the unknown word, such as that one fact,
  section, operation or price. Never let it satisfy a requirement, and never price it.

## Develop

| Command | What it does |
| --- | --- |
| `npm run generate` | Rewrites `src/generated/openapi.ts` from the OpenAPI file, then opens its word lists. |
| `npm run check-generated` | Fails when that file differs from a fresh generation. |
| `npm run build` | Compiles `src` to `dist`. |
| `npm test` | Compiles the tests and runs them with `node --test`. |
| `npm run served-template` | Serves the template adapter and runs a round trip against it. It needs Docker and `uv`. Add `-- <tarball or name@version>` to run an installed release. |
| `npm run pack-release -- <dir>` | Builds the release tarball into `<dir>` and checks its version, alpha label, registry install command and files. |

`make check-typescript` in the package folder runs the first four after `npm ci`. It is not part of
`make check`, because it needs the npm registry.

## Release

The workflow `publish-npm.yml` publishes the client of one release tag, with npm trusted publishing
and provenance, when a maintainer runs it on that tag:

```console
gh workflow run publish-npm.yml -R boxrouter/sandbox-provider-spec --ref v0.6.9
```

Before the publish it runs the tests, packs the tarball, installs it into a clean directory and runs
the round trip with it. Afterwards it installs the published version from npm and runs the round trip
again.
