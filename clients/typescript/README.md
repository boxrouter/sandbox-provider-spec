<!-- SPDX-FileCopyrightText: BoxRouter, Inc. -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# TypeScript client for SPS servers

`SpsClient` calls any server that implements the [Sandbox Provider API](../../docs/implement.md)
from TypeScript. It has no runtime dependency: it uses the global `fetch` (Node 22 or later).
Its types are generated from the package's one OpenAPI file, `spec/provider-api-1.0.openapi.yaml`.

This client is not published to a package registry.

## Install from a checkout

```console
cd clients/typescript
npm ci && npm run build
```

`dist/` then holds the compiled client. Import it by path, or link it into your project with
`npm link`.

## Example

```ts
import { SpsClient, SpsError } from "./dist/index.js";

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

## Develop

| Command | What it does |
| --- | --- |
| `npm run generate` | Rewrites `src/generated/openapi.ts` from the OpenAPI file. |
| `npm run check-generated` | Fails when that file differs from a fresh generation. |
| `npm run build` | Compiles `src` to `dist`. |
| `npm test` | Compiles the tests and runs them with `node --test`. |
| `npm run served-template` | Serves the template adapter and runs a round trip against it. It needs Docker and `uv`. |

`make check-typescript` in the package folder runs the first four after `npm ci`. It is not part of
`make check`, because it needs the npm registry.
