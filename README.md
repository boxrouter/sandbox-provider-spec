# Sandbox Provider Spec

An open HTTP API for sandbox compute: create a sandbox, run commands, move files, run background processes and read what each sandbox cost, the same way on every provider. A public tester checks whether an implementation follows the rules.

[openapi.yaml](openapi.yaml) · [Rules](spec/provider-api.md) · [Implement it](docs/implement.md) · [What SPS is](docs/overview.md) · [Changelog](CHANGELOG.md) · [Report a problem](#report-a-problem)

**Status:** the HTTP API keeps its promise of [compatibility](#compatibility) within `/v1`; the capability, declaration, request, and matching formats are a working draft.

## Get the specification

[`openapi.yaml`](openapi.yaml) and [`openapi.json`](openapi.json) describe every operation of the Sandbox Provider Spec in one OpenAPI 3.1 document with no outside references. Download the YAML, or replace `main` with a [release tag](https://github.com/boxrouter/sandbox-provider-spec/releases) to pin one:

```sh
curl -L https://raw.githubusercontent.com/boxrouter/sandbox-provider-spec/main/openapi.yaml -o sps-openapi.yaml
```

Generate a client with any OpenAPI 3.1 generator, or use one of the clients below. The rules that span several operations (idempotency, lifetime, cost, errors, versioning) are in [`spec/provider-api.md`](spec/provider-api.md).

## Make a call

A tool needs only a server's base URL and an account's API token, sent as a bearer token:

```sh
curl -H "Authorization: Bearer $SPS_TOKEN" "$SPS_BASE_URL/v1/discovery"
```

Discovery lists the sandbox classes, sizes, regions, and prices that the account can use. `POST /v1/sandboxes` creates a sandbox, and `POST /v1/sandboxes/{id}/run` runs a command in it. From code, use the Python or TypeScript [client](#clients).

## Implement it

Serve the eleven required operations at an HTTPS base URL that you choose, or write a small Python adapter over your existing API and serve it with `sandbox-provider-spec serve`. Then run the conformance tester against your base URL. [Implement SPS](docs/implement.md) is the one-page guide: the operations, discovery and prices, the `cost` operation, the twelve error codes, the optional sections, the [template adapter](template/), and the tester.

The tester prints one result line for each required operation and for each optional section that your discovery claims, writes a JSON report, and exits 0 only when every test that it ran passes and its cleanup is confirmed. It needs no account other than yours.

## Report a problem

Found a rule that you cannot implement or test, a wrong schema, or a missing field? [Search the issues](https://github.com/boxrouter/sandbox-provider-spec/issues) and, if nobody has reported it, [open one](https://github.com/boxrouter/sandbox-provider-spec/issues/new). Include the release tag, the operation and HTTP method or the schema, the behavior you expected, and a minimal example with made-up data. Remove tokens, account ids, and private URLs.

Report a vulnerability privately as [SECURITY.md](SECURITY.md) describes, not in an issue. To propose a change or add a provider, read [CONTRIBUTING.md](CONTRIBUTING.md).

## Compatibility

SPS avoids breaking changes. The URL path carries the major version (`/v1`), and a new major version would be a new path (`/v2`), served beside `/v1` for a transition period. [Versioning in the rules](spec/provider-api.md#13-versioning) is the normative text; this is a summary.

A minor release only adds: nothing that a provider does becomes wrong in a later minor of the same major version. A consumer reads a result from a provider of a later minor by leaving out what its own version does not define, in the narrowest unit that keeps the rest true: a field, one resource fact, one section or variant of a section, one optional operation, one price, one provider time, one discovery class, the lines of one cost, or one terminal message (rule `provider-api/unknown-words-left-out`). So a minor may add, without breaking any consumer:

- Optional operations.
- Optional request fields, which a consumer sends only to a provider that states that minor.
- Result fields. A provider adds result fields of its own only with the prefix `x-<provider_id>-`.
- Resource facts, sections, knobs, and new values in existing word lists.
- Price items, units, and price rules.
- Kinds of provider time and types of terminal message.
- A class for another operating system or another kind of agent machine, which is never `default`.

A minor may also require an operation that an earlier minor left optional, only of a provider whose discovery states that minor or a later one: `spec_version` `1.1` requires `cost`.

An unknown word never satisfies a requirement, and it is never priced. Requests stay strict: a provider refuses a request field that it does not define, so a requirement is never dropped silently. The conformance tester reads strictly, so a misspelled word fails conformance.

These changes need a new major version:

- A new error code or error outcome.
- A new value of a record's state (sandbox, snapshot, prepared image, destroy or delete result, process output), of a sandbox's `at_end`, of a snapshot's `keeps`, or of a cost's `status` or `source`; or a new output stream, directory entry type, or preview access or credential.
- A request field that every provider must accept.
- A new meaning for an existing word, or a word that narrows what a consumer concluded from the words it knows.

Release tags such as `v0.5.205` count the tools and the files that this repository carries, not the API. Public releases come weekly, except a release that changes what implementers build against, which publishes as soon as it is tagged ([versioning](GOVERNANCE.md#versioning)). The capability, declaration, request, and matching formats are a working draft (`sandbox-provider-spec/0.1`): until they reach a major version, a minor release of a format may change what a file means ([versioning](GOVERNANCE.md#versioning)). The [changelog](CHANGELOG.md) lists every change.

## Clients

The Python package ships `HttpProvider`, a client for any SPS server; install it with the `http` extra (`python -m pip install "sandbox-provider-spec[http] @ git+https://github.com/boxrouter/sandbox-provider-spec@$SPS_VERSION"`, where `SPS_VERSION` is a [release tag](https://github.com/boxrouter/sandbox-provider-spec/releases)). It sends the token only in the `Authorization` header and accepts plain `http://` only for a loopback host. Every operation is an `async` method named after the operation (`files.read` is `files_read`), and an error response raises `SpsError` with its `code`:

<!-- sps:client-example -->

```python
import asyncio
import os
import uuid

from sandbox_provider_spec.v1 import CreateRequest, RunRequest
from sandbox_provider_spec.v1.http_client import HttpProvider


async def main() -> None:
    sps = HttpProvider(os.environ["SPS_BASE_URL"], os.environ["SPS_TOKEN"])
    try:
        discovery = await sps.discovery()
        print("classes:", [sandbox_class.id for sandbox_class in discovery.classes])
        sandbox = await sps.create(
            CreateRequest(lifetime_seconds=300), idempotency_key=str(uuid.uuid4())
        )
        try:
            result = await sps.run(sandbox.id, RunRequest(argv=["echo", "hello from SPS"]))
            print("exit", result.exit_code, result.stdout.strip())
        finally:
            await sps.destroy(sandbox.id)
    finally:
        await sps.aclose()


asyncio.run(main())
```

To try it without a provider account, serve the template over its stand-in cloud as the guide's [Get Started](docs/implement.md#get-started) shows, set `SPS_BASE_URL` to the served URL and `SPS_TOKEN` to the template's `sps1.` token, and run the file.

From TypeScript, use the client in [`clients/typescript/`](clients/typescript/). It is not on npm yet, so build it from a release tag, `v0.7.6` or later:

```sh
git clone --depth 1 --branch v0.7.6 https://github.com/boxrouter/sandbox-provider-spec
cd sandbox-provider-spec/clients/typescript
npm ci && npm run build
```

Then add that folder to your project with `npm install <path to the folder>`. Its `SpsClient` takes the same base URL and token, has no runtime dependency, and its types are generated from `openapi.yaml`. It passes a later minor's words through, with every word list typed open; [its README](clients/typescript/README.md#words-from-a-later-minor) says what your code leaves out.

## What is in this repository

| Part | Where |
| --- | --- |
| The API, as one file | [`openapi.yaml`](openapi.yaml), [`openapi.json`](openapi.json), generated from [`spec/provider-api-1.0.openapi.yaml`](spec/provider-api-1.0.openapi.yaml) by `make write` |
| The rules that span operations | [`spec/provider-api.md`](spec/provider-api.md) |
| Capability vocabulary, requests, declarations, and matching | [`spec/`](spec/README.md), explained in [What SPS is](docs/overview.md) |
| Python interface, tester, reference server, and `HttpProvider` | [`src/sandbox_provider_spec/`](src/sandbox_provider_spec/) |
| TypeScript client | [`clients/typescript/`](clients/typescript/) |
| Template adapter and its stand-in cloud | [`template/`](template/) |
| Conformance suite and run reports | [`conformance/`](conformance/), [`spec/conformance.md`](spec/conformance.md) |
| Provider declarations | [`providers/`](providers/) |
| Guides, tutorial, and examples | [`docs/`](docs/README.md) |

Changes are reviewed and versioned as [GOVERNANCE.md](GOVERNANCE.md) describes, and everyone taking part follows the [Code of Conduct](docs/CODE_OF_CONDUCT.md).

## Development

Python 3.11 or newer with `venv` and `pip` is required. To install the `sandbox-provider-spec` command from source, start in a [checkout](docs/getting-started.md#install):

<!-- The tutorial links here so there is one installation entry point. -->
<!-- sps:install -->

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
```

To work on the specification or the Python package, install [uv](https://docs.astral.sh/uv/) and run `make check` as [CONTRIBUTING.md](CONTRIBUTING.md#setting-up) describes. `make check` runs formatting, linting, type checks, unit tests, declaration validation, link and anchor checks, the offline transcripts, and the check that `openapi.yaml` and `openapi.json` match their source, without needing a provider account.

## License

Licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for ownership and copyright.
