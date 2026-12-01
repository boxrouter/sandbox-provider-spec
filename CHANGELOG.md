# Changelog

Notable changes to the specification and its tools. [GOVERNANCE.md](GOVERNANCE.md#versioning)
says what each kind of release may change.

## 0.11.0 — 2026-12-01

- The discovery class field `os` is now `system`; a class that leaves it out runs Linux, and
  section 13 of the specification states the obligations a version owes before it may offer a
  class of another system.

## 0.10.27 — 2026-11-30

- Refreshed provider reports from the prober.

## 0.10.26 — 2026-11-30

- A request refused for a half-stated switchable `network_lockdown` now says how to correct it in one
  step. The fix for `open` without `switchable: true` names `switchable` and `switches_to`.
  `switchable` without `switches_to`, and `switches_to` without `switchable`, are now two refusals,
  each with its own path and fix.

## 0.10.25 — 2026-11-30

- Two shared conformance steps no longer ask more of the guest than the baseline's `bash` and `python3`: `run.utf8_output` sends the literal `€` rather than a `printf` `\u` escape, and the cloud-metadata fixture checks zipped lengths itself rather than calling `zip(..., strict=True)`, which needs Python 3.10.

## 0.10.24 — 2026-11-30

- runcloud's local acceptance report and overhead report refreshed on the 0.2.5 adapter (verdict `ready`).

## 0.10.23 — 2026-11-30

- Refreshed provider reports from the prober.

## 0.10.22 — 2026-11-30

- runcloud's provider reports now carry its first production acceptance result (`accept-production.json`).

## 0.10.21 — 2026-11-30

- A burstable sandbox reserves less than its size, and the provider chooses how much: the `burstable` description and
  rule `tools/configure-gates-at-creation` no longer say that only the smallest allocation of the class is reserved.

## 0.10.20 — 2026-11-30

- Refreshed provider reports from the prober.

## 0.10.19 — 2026-11-30

- `command_deadline` sends its `TERM` and its delayed `KILL` from a session of their own. Before, a
  command whose first process ended on `TERM` was answered during the grace, and a provider that then
  ended the call's process group also ended the `KILL`, so a child that ignored `TERM` kept running.
- The test `contract.run_timeout_ends_command` has a second case: the command's shell ends on `TERM`
  and a child ignores it. The rules are unchanged. Earlier reports no longer stand for this test.

## 0.10.18 — 2026-11-30

- GOVERNANCE.md and README.md now state the rule: a release that changes what implementers build against publishes as soon as it is tagged, never at the next weekly train.

## 0.10.17 — 2026-11-30

- `providers/runcloud` carries its go-live evidence: the prober baseline, core and coverage
  reports against the contributed 0.2.2 wheel (baseline and core pass), and the local accept
  report with verdict `ready`.

## 0.10.16 — 2026-11-30

- Archil's declaration claims `processes.cancel`, with the live report as its evidence.

## 0.10.15 — 2026-11-30

- A client that `connections.provider_client` builds on httpx's own transport dials public
  addresses only: a host with any other address is refused with a `ConnectError`, and the call is
  not sent again. A package whose destination its caller configured passes `public_only=False`. A
  transport that the caller supplies, and a connection through an environment proxy, are as before.
- `public_transport.PublicNetworkBackend` starts the next address 250 ms after the one before, or
  at once when an attempt fails, so that an address that never answers holds up no other.
- `public_transport` imports `websockets` only when a WebSocket is opened.

## 0.10.14 — 2026-11-30

- `oci_layout.build_layout` reads the registry through one client, which decides what may be
  dialed: the caller's, or by default one that dials public addresses only. A redirect is followed
  to an `https` URL only, and each hop is a request of that client.
- `public_transport.public_sync_client` builds that default for a caller with no event loop, and
  `public_network.public_addresses_sync` is the address check in that form.

## 0.10.13 — 2026-11-30

- `connect_websocket` always connects directly, never through an environment proxy: the address
  that is checked is the one that is dialed.
- The template adapter opens its terminal with `connect_websocket`, which follows no redirect.

## 0.10.12 — 2026-11-30

- `sandbox_provider_spec.v1.public_network.public_addresses` resolves a host and refuses it unless
  every answer is a public address. `sandbox_provider_spec.v1.public_transport` applies it to an
  `httpcore` connection pool (`PublicNetworkBackend`) and to a WebSocket (`connect_websocket`,
  which follows no redirect). The addresses are tried in order within the one connect timeout.
- `HttpProvider`'s optional `terminal_address` is now `terminal_addresses`, which answers every
  address to dial, in order.
- The `http` extra names `httpcore`, which it already installed.

## 0.10.11 — 2026-11-30

- Refreshed provider reports from the prober.

## 0.10.10 — 2026-11-30

- Added `command_deadline`: the one way a provider package ends a command at its limit from inside the
  sandbox, together with every process of its group, also on BusyBox images and when the caller is gone.

## 0.10.9 — 2026-11-30

- `v1.testing.assert_claimed_asks_are_accepted`: a provider package checks, over its own fake,
  that it refuses no `create` that asks a value its class claims, as a one-value list, or `any`
  for a knob that must be named. `claimed_ask_classes` lists the classes to check.

## 0.10.8 — 2026-11-30

- `HttpProvider` holds a terminal link's connection to the rules of its requests. It follows no
  redirect, and it takes a `ws://` link only with `allow_plain_http`, or on loopback for a provider
  that is itself on loopback. A new optional `terminal_address` is asked for the address to dial, so
  that a caller applies its own address check to the link.

## 0.10.7 — 2026-11-30

- `HttpProvider` takes an optional `terminal_ssl_context`, which verifies a terminal link's
  `wss://` connection. `transport` does not carry that connection, so a caller whose transport
  trusts another certificate authority passes the same context here. Without it the link is
  verified against the system's trust store, as before.

## 0.10.6 — 2026-11-30

- The tests `contract.run_timeout_ends_command` and `processes.cancel.true` now have the process and
  its child ignore `TERM`, so that they also show that a provider ends a process that ignores it, at
  a timeout and at `process.cancel`. They look for the child 8 seconds after the answer, which allows
  a `KILL` sent 5 seconds after `TERM`. The rules are unchanged. Earlier reports no longer stand for
  these two tests.

## 0.10.5 — 2026-11-30

- `provider-api/snapshot-delete` now states how long the answer to a repeated delete holds: within
  24 hours of the delete it succeeds with state `deleted`, the same window as a repeated `create`.
  An id that the provider has no record of is still `not_found`.

## 0.10.4 — 2026-11-30

- `sandbox_provider_spec.v1.idempotency.IDEMPOTENCY_WINDOW_SECONDS` (86400): how long after a keyed call a repeat of its key must answer from the first one, as the rules `provider-api/idempotent-create`, `snapshot-idempotent` and `image-idempotent` state. A provider package that keeps data to answer a repeat reads it from here.

## 0.10.3 — 2026-11-30

- `command_group`: the stop sends its signals through `sudo` first, with the `kill` of a shell. Before, a stop that did
  not run as root left a process of another user running when that process ignored `TERM`.

## 0.10.2 — 2026-11-30

- `sandbox_provider_spec.v1.command_group` is the one way a provider package ends a command inside a sandbox: the
  command runs in a process group of its own, with nothing beside it, and a second command ends that group (`TERM`,
  then `KILL` 5 seconds later) when the caller's clock passes the limit, or on a cancel.

## 0.10.1 — 2026-11-30

- Provider API `run`: `output_limit_bytes` states what an absent field means — the schema's
  `default: 16777216` becomes prose: a provider SHOULD keep up to 16 MiB per stream and MAY keep
  less, never under 524288 bytes or under `limits.output_bytes` when that is smaller, and a
  stream it cut short carries its `truncated` flag true (new rule
  `provider-api/output-absent-limit`, listed in `untested.yaml`). A provider that already keeps
  the full 16 MiB is unchanged.
- Section 13 of the specification now names macOS, Windows, Android, iOS and other kinds of
  agent machine as additions a later version may make, and says this version does not describe
  runtimes that grant capabilities per interface (WebAssembly components and JavaScript
  isolates) or an agent harness's own process controls — which a later version may describe
  under the same additive rules — instead of calling them a different kind of sandbox. The
  rules `scope/linux-is-the-default` and `scope/other-systems-are-additive` now cover another
  kind of machine, not only another operating system; the README, CONTRIBUTING, the overview,
  the implementation guide, the provider template and Provider API section 13 say the same.
  No vocabulary, schema or behaviour change.

## 0.10.0 — 2026-11-30

- The `hidden_secrets` section is removed. A credential that a program uses without reading it is no
longer a gate of the specification: the gate, its knobs (`rotates`, `scrubs_responses`, `injection`,
`header_templates`, `transparent`, `intercepts`), its settings (`inject_into`, `headers`), its limits
(`max_inject_into`, `inject_wildcards`) and its rules (`hidden_secrets/*`) are gone from the
vocabulary, the catalog, the request, declaration and HTTP-binding schemas, the matcher and the
checker. A request or declaration that names `hidden_secrets` is now refused as an unknown section.
A tool that sends a credential to a sandbox without exposing it needs no provider feature for it.
- The 1.0 provider API's `create` no longer takes `secrets`, and the `Secret` schema and its Python
types (`Secret`, `SecretHeader`, `CreateRequest.secrets`) are removed. A `create` that carries
`secrets` is refused as `invalid_request`, like any field the contract does not define.
- Conformance: the eleven `coverage.hidden_secrets.*` tests and the three `hidden_secrets.*` tests,
the operations `secret.create`, `secret.rotate`, `fixture.secret_receiver` and
`fixture.coverage_secret*`, the fixtures `max_inject_into_*` and `hidden_secret_wildcard_*`, and the
guest scripts they used are removed. The outgoing suites stay recognized, so a committed run report
of either suite keeps its meaning (`conformance/historical-suite-rules.json`), and its check digests
stand under the previous shared digest (`conformance/historical-shared-digests.json`).
- Declarations of E2B, Vercel and Blaxel no longer state `hidden_secrets` or its evidence, the
example request `agent-with-api-key` is removed, and the drivers drop their secret operations.
- `connections.provider_client` refuses `http2=True` with no read timeout (`ValueError`). httpcore sends no RST_STREAM for a response that is closed early and drops that stream's later data without acknowledging it, so on a shared HTTP/2 connection a few large responses that a caller dropped fill the connection's window and every later call waits for data that cannot arrive; a cancelled call does not mark the connection failed, and only a read timeout does. E2B's envd client and Luxor's data client both had `read=None` (both now bounded). The module docstring states the rule: a shared HTTP/2 client has a finite read bound, and a stream that may be dropped takes a client of its own or HTTP/1.1. Tests: `None`, `Timeout(None)`, `Timeout(None, connect=…)` and `Timeout(30, read=None)` are refused with HTTP/2; a read bound is accepted; HTTP/1.1 may have none.
- The Agent37 vm declaration lists the 8 vCPU / 64 GiB shape (VM instances page, read 2026-11-27).
- Boat's declaration offers all four documented sizes: `large` (8 vCPU, 16 GB, 111 GB disk) and `xlarge` (16 vCPU, 32 GB, 251 GB disk) beside `small` and `default`, each with its own disk ([size table](https://docs.boat.dev/machines), read 2026-11-27); the class-level `disk_mib` goes, since the sizes no longer share one disk. The sizes need `paid_plan`, and `unmet_limits.sizes.paid_plan` gives the free trial `default` (4 vCPU, 8192 MiB) as its ceiling.
- The Vercel declaration lists the Pro size of 8 vCPUs and 16384 MiB, conditioned on
  `pro_plan`, with `unmet_limits.sizes` at 4 vCPUs and 8192 MiB for other accounts.
- Agent37's vm declaration claims `pause_resume` (`keeps: files_only`), proven by the vm tester core report on SPS 0.5.137, and its evidence notes why the default class cannot (`/tmp` is a tmpfs a stop empties).

## 0.9.14 — 2026-11-30

- When a command of `run` or `process.start` ends by itself, a process that it left running in the
  background, with its standard output and standard error redirected elsewhere, MUST keep running
  until it exits, something in the sandbox ends it, or the sandbox stops running (new rule
  `provider-api/run-background-survives`). The timeout rule is unchanged. The new test
  `contract.run_background_survives` checks both operations. Earlier reports keep standing for the
  tests they ran.

## 0.9.13 — 2026-11-30

- Refreshed provider reports from the prober.

## 0.9.12 — 2026-11-30

- Kubi driver: `files.exists` is a native failure when its `test` command ends `lost`, killed or timed out, or exits with a code other than 0 or 1. Before, each of these read as a missing path.

## 0.9.11 — 2026-11-30

- Adds the native Kubi driver (`drivers/kubi.py`), its optional `kubi` extra (`httpx`), the `kubi:eu-1` region and Kubi's declaration with the run reports it cites. `conformance/historical-suite-rules.json` records the three earlier suite digests those runs used (`sha256:b328a663…`, `sha256:39b29feb…`, `sha256:b4965868…`), so every committed report stays recognized.

## 0.9.10 — 2026-11-30

- New module `sandbox_provider_spec.v1.testing`: checks that a provider package runs in its own tests, over its own fake of the platform. `assert_stated_asks_change_no_call` fails a package whose `create` makes other calls, when it asks the yes-or-no resource facts that its class states `true`, than a plain `create` makes.

## 0.9.9 — 2026-11-30

- The implementer guide no longer states which asks a router sends. Its "Stated facts" paragraph links to Provider API section 4, which holds that rule, and still says that a package must not attach extra provider work to a fact being asked.

## 0.9.8 — 2026-11-30

- The tester's `snapshot.list` and `image.list` steps, its end-of-run sweeps of snapshots and images, and the lists
  `account.stored_artifacts` reads now wait out `rate_limited` for the `retry_after_seconds` the provider states,
  within the run's rate-limit budget, as the sandbox list already did. One limited list no longer leaves a report
  unclean.

## 0.9.7 — 2026-11-30

- A `files.read` whose `path` is a directory MUST answer `invalid_request` (new rule
  `provider-api/files-read-directory`, as the operation's description already said). The new test
  `contract.files_read_directory` checks it. Earlier reports keep standing for the tests they ran.

## 0.9.6 — 2026-11-30

- Bump: patch
A discovery size with an unknown disk size encodes without `disk_mib` again; only a sandbox size states it as null.

## 0.9.5 — 2026-11-30

- The implementer guide says that a package must not attach extra work to a yes-or-no fact that its class states `true`, because a router's `create` asks for every such fact.

## 0.9.4 — 2026-11-30

- Bump: patch
A `match` answer whose route states a size with an unknown disk size now encodes `size.disk_mib: null`, as `SandboxSize` requires; encoding such an answer failed before.

## 0.9.3 — 2026-11-29

- Refreshed provider reports from the prober.

## 0.9.2 — 2026-11-29

- The check-digest functions read each history file next to the suite (`historical-suite-rules.json`, `historical-create-lifetimes.json` and `historical-shared-digests.json`) once, instead of reading and parsing it again for every report row. Loading the roster of a large report set took about 45 seconds and now takes about 4. A history file that is rewritten is read again, and no digest or decision changes.

## 0.9.1 — 2026-11-29

- Refreshed provider reports from the prober.

## 0.9.0 — 2026-11-29

- Prepared images are an optional section again. Provider API 1.2, whose one rule
(`provider-api/images-required`) required them on every Linux class, is withdrawn, and `1.1` is the
newest Provider API minor. A provider whose sandboxes run only its own images conforms. The tester no
longer prints `operation images` or `images missing` lines, and the Python functions
`images_required`, `images_missing` and `images_status` are gone. A section that works only on a
provider's own image says so with `custom_images` in its `conflicts`
([matching](spec/matching.md)). The template adapter states `1.1` and still offers prepared images.

## 0.8.0 — 2026-11-29

- The 1.x API gains terminal replay and routed image fields, all optional and claim-gated. A class that claims `terminal` with `replay: true` (which needs `reattach: true`) replays a reattached terminal's output from an `output_offset` in the new `TerminalReattachRequest` body, first sending a `gap` text frame when the oldest byte it holds is newer (it keeps at least the last 1 MiB); its `terminal.reattach` link states `input_bytes`, a displaced connection closes with 4000, and a provider-ended one with 1012. On a routed class, `image_prepare` takes `preferences` and a `{reference, credentials?}` source the router resolves, and a `PreparedImage` reports `routes`; a class that is not routed refuses each with `unsupported`. Four `terminal.v1.*` rows and three `router.image_*` rows check the rules, and the Python API gains `TerminalReattachRequest`'s offset, `TerminalLink.input_bytes`, `Terminal.gap`/`close_code`, `ReferenceSource`, `ImageRequest.preferences`, `ImageRoute` and `PreparedImage.routes`.

## 0.7.13 — 2026-11-29

- Refreshed provider reports from the prober.

## 0.7.12 — 2026-11-29

- The template's README, size comment and size test describe the 2 vCPU, 4 GiB size and the prepared-image rule in the specification's own terms (a router, rule `provider-api/images-required`) instead of one product's, so the published distribution passes its neutrality check again. Nothing the template does changes.

## 0.7.11 — 2026-11-29

- The tester runs `facts.inbound_from_sandboxes` in a default run whenever a class states
`inbound_from_sandboxes: none` (no section claims the fact, so before it ran only when selected by
name). The `contract.create_meets_stated_values` test now also asks `inbound_from_sandboxes` when a
class states it, so a create that asks the value a class states is not refused.

## 0.7.10 — 2026-11-29

- The template adapter adds a 2 vCPU, 4 GiB size, and a test that a create asking for it is served. A create on BoxRouter that names no size asks for that much, and Cloud prepares its standard image at that size, so a provider copied from the template with only 2 GiB could not serve either.

The template's Example Cloud runs any image. Its exec helper, directory calls, terminal wrapper and machine process ran the image's own `python3`, `sh` and `sleep`, so a prepared Alpine image (the tester's default) failed `images.v1.prepare_oci` on `run`, and the template suite exited 1 on both transports. Example Cloud now copies its own tools (a Python runtime and `sleep`, with their C libraries) from its machine image into a Docker volume and runs them, read-only, in every machine, as section 19 asks of a provider. The implement guide says a prepared image may have no `bash` and no `python3`.

The tester runs `custom_images.oci` on its pinned Alpine image when a run names no image, as the prepared-image tests do. Every Linux class claims `custom_images` `source: oci` from Provider API 1.2, so until now a full run of any 1.2 provider without `--fixture oci_image` ended with that test `not_run` (`fixture_missing`), and exited 1. A run that names an image, its marker or a provider artifact keeps every rule it had.

## 0.7.9 — 2026-11-29

- A reader leaves out a later minor's resource fact together with its `resources.needs` and `resources.unmet_limits` entries (rule `provider-api/unknown-words-left-out`), so a condition on a new fact no longer makes the whole class unusable to the matcher. A fact that this version defines keeps its entries when an unknown value leaves it out, and a condition on a fact that the class does not state is still kept.

## 0.7.8 — 2026-11-29

- The READMEs say that the TypeScript client is not on npm yet, and how to build it from a release tag. A release of the client can be packed only when its README gives the npm install command.

## 0.7.7 — 2026-11-29

- The router profile gains its second batch of fields and rules. A `create` on a routed class
takes `prepaid_hold`, `registry_credentials` (paired with a `private_oci` image),
`build_context_id`, `env_from_secrets` and `router_volume`, and its `preferences` take
`route`, `account`, `supply` and `router_content_retention` pins; a class that is not routed
refuses every one of them, and a provider with no routed class refuses `discard_unsaved` on
`destroy`. A `match` route reports the detail a pin names (`route`, `account`, `supply`,
size, lifetimes, rank reason and hourly price), an excluded route reports the checks that
ruled it out, and an empty answer names the `nearest` changes that would admit routes; a
refused `create` may carry the same lists in the error's `details`. Every way to select a
route stays behind the class the request names, so `sandbox_class` remains the only way to
name another system. Seventeen shared conformance tests check the batch: the refusals, the
pins and filters, the pairing and unknown-name codes, the no-op `discard_unsaved`, the
`match` detail, the verified `nearest` changes, the `details` shapes and Linux behind every
route selector.
- The router profile is now testable. A discovery class may state `routed: true`: on such a class,
`create` takes an optional `preferences` object (route ordering, `only`/`ignore`, ranking and
data-retention asks), a `match` operation lists the routes a `create` would try without creating
anything, every mutation honours an optional `Idempotency-Key` header, and a section's operation
serves only on a sandbox whose `create` named the section. Errors may carry `detail_code`,
`request_id`, `operation_id`, `fix` and `doc_url`. Nine shared conformance tests check the profile:
the refusal of `preferences` on a class that is not routed, the `only`-names-nothing refusal, a
create that names every claimed section, the unnamed-section refusal, both `match` shapes, the
idempotent `run`, and Linux on a `default` routed class. `provider-api/routed-cost` and
`provider-api/routed-cost-final` get waivers in `untested.yaml`: what a router charges and when it
closes a cost are figures of the router's own records that no run can set.

## 0.7.6 — 2026-11-29

- The tester defines `IMAGE_OPERATIONS` once (it was assigned twice), and the template README states no version in its lead: either stopped the standalone check of the SPS sync.

## 0.7.5 — 2026-11-29

- Tooling: the development dependency pylint moves from 4.0.8 to 4.1.4 (current stable), which fixes GHSA-22qq-2fwx-7p67 (arbitrary code execution through the pickled stats cache in `PYLINT_HOME`, fixed in 4.0.9). `HttpProvider` states why pylint's new abstract-method finding does not apply: `static_discovery` is optional.

## 0.7.4 — 2026-11-29

- Spec: every object of a discovery (`Discovery`, `ProviderInfo`, `Limits`, `SandboxClass`, `Image`, `Size` and a price's `allowance`) now refuses a field that the contract does not define unless the field has the provider's `x-<provider_id>-` prefix. A strict reader, such as the tester, therefore fails a misspelled class field such as `lifetime_enforcd_by` that a reader would otherwise read as its default, and a consumer still leaves out such a field of a later minor (rule `provider-api/unknown-words-left-out`). New `as_this_version(value)` reads a typed value, made in the consumer's process by a package that may be built against a later minor, as `from_json` reads a document.

## 0.7.3 — 2026-11-29

- The adapter template states `spec_version` `1.2` and offers prepared images on its Linux class: `image.prepare`, `image.get`, `image.list` and `image.delete` from a public OCI image at a digest, with the caller's environment, directory and user applied, `custom_images` `{source: oci, prepared: true}` and `limits.image_context_bytes`. A `create` that names `{"provider_artifact": "<id>"}` starts from a ready image. Example Cloud gains `POST /images`, which builds an image from a registry image, and its exec, jobs and terminals use the machine's own working directory when a call names none.

## 0.7.2 — 2026-11-29

- Sandbox isolation from neighbours. A new baseline rule, `baseline/loopback-private`, says that a
server listening only on a loopback address in a sandbox never accepts a connection from another
sandbox, except through a section the request named (such as a preview with `loopback: true`). A new
resource fact, `inbound_from_sandboxes`, says which other sandboxes can reach a server listening on
any other address: `none`, `same_account` or `any_account` (which includes a sandbox reachable from
the internet). A request lists the values it accepts, a fact left out is unknown and fits no such
request, and a declaration states it from a dated documentation quote (rule
`facts/inbound-from-sandboxes`). Two conformance tests check them with a new step,
`fixture.sandbox_reach`: `baseline.loopback_private`, and `facts.inbound_from_sandboxes`, which runs
only on a class that states `none`. Each creates two sandboxes in one account, listens in one on the
loopback, wildcard and interface addresses it finds, and tries every listener from the other at every
address it can discover in either sandbox; an answer proves a path, and no answer proves nothing, so
`none` also needs the documentation quote. A reader of an earlier version leaves the fact out
(`provider-api/unknown-words-left-out`).

## 0.7.1 — 2026-11-29

- `make check-static` runs every check of `make check` except the full test suite and the build: ruff, mypy, pyright, pylint, the catalog, the OpenAPI bundle, the declarations, the rule accounting, the provider assets and the docs.

## 0.7.0 — 2026-11-29

- Provider API 1.2: prepared images become part of the baseline of every Linux class. A provider whose
discovery states `spec_version` 1.2 or later lists `image.prepare`, `image.get`, `image.list` and
`image.delete` on every Linux class, claims a `custom_images` variant with `source: oci` and
`prepared: true`, states `limits.image_context_bytes`, prepares from an OCI source (an image at a
digest in a public registry, or the OCI image layout), and starts a sandbox from the prepared image
(rule `provider-api/images-required`). `image.cost` is required only of a provider that charges for
images. 1.0 and 1.1 providers are unaffected, and a class of another operating system is left out.
The Discovery schema refuses a 1.2 document whose Linux class lacks the four operations or the
context limit; the tester prints `operation images` for a 1.2 provider, `differs` (and `images
missing <class>: <what>`) when a Linux class lacks them, and fails the run. The guide moves Prepared
Images out of the optional sections.

## 0.6.10 — 2026-11-29

- The reading of a later minor's result (rule `provider-api/unknown-words-left-out`) moved from `v1/wire.py` to its own module, `v1/reading.py`, and passes the package's own type and lint checks; `from_json` behaves as before.

## 0.6.9 — 2026-11-29

- The TypeScript client is prepared for npm as `@boxrouter/sandbox-provider-spec-client` (alpha), with a workflow that publishes the client of a release tag. Every word list in its generated types is now open (`(string & {})`), so a word of a later minor reaches a `switch` that handles it, and `discovery()` leaves out a class for an operating system other than Linux.

## 0.6.8 — 2026-11-29

- Repository front page: `openapi.yaml` and `openapi.json` at the root hold the whole provider API
in one OpenAPI 3.1 file with no outside references, so any OpenAPI generator can read it. They are
generated from `spec/provider-api-1.0.openapi.yaml` by `make write`, `make check` fails when they
are out of date, and the TypeScript client's types are generated from `openapi.yaml`. The README is
now a short front page (get the specification, make a call, implement it, report a problem, and the
compatibility promise); the longer explanation of the vocabulary and matching moved to
`docs/overview.md`. Request examples moved to `docs/examples/requests/`, the Code of Conduct to
`docs/`, the documentation scripts from `tools/` to `scripts/`, and the Markdown lint settings into
`pyproject.toml`. A new documentation check fails on a version number in a heading or in the lead of
a page; headings and leads say SPS. No rule, schema or declaration changed.

## 0.6.7 — 2026-11-29

- Docs: the implementation guide tells providers that words of a later minor are safe to state, because a client of an older minor leaves out each one it does not define (rule `provider-api/unknown-words-left-out`).

## 0.6.6 — 2026-11-29

- Spec: new rule `provider-api/unknown-words-left-out` says how a consumer reads a result from a provider of a later 1.x minor. It leaves out a field that its version does not define, and the narrowest unit that holds a word its version does not define: one resource fact, one section, one variant of a section, one optional operation, one price, one provider time, one discovery class, the lines of one cost, or one terminal message. A result with an unknown word in no unit, such as a new sandbox `state`, is refused. Provider API section 13 now lists what needs a 2.0: an error code or outcome, a new value of a record's state and the other fields that no unit holds, a request field every provider must accept, and a new meaning for an existing word. `from_json` reads results this way; `from_json(..., strict=True)` and `HttpProvider(..., strict=True)` keep the strict reading, which `sandbox-provider-spec test` uses, so a provider that misspells a word still fails. Requests stay strict. A `Price` now refuses a field that the contract does not define unless the field has the provider's `x-` prefix, and a consumer leaves such a price out. A `limits` or `run` result field of a later minor no longer makes `from_json` raise `TypeError`, an acknowledgement with an added field is accepted, and the HTTP client skips a terminal message of a type it does not define.

## 0.6.5 — 2026-11-29

- Docs: a sandbox is defined without an operating system. The README, the implementation guide, spec.md section 13 and Provider API section 13 now say that every sandbox in the specification is Linux today and that the specification is built so other operating systems can be added without changing anything a Linux provider or client relies on. The Linux-only baseline (a POSIX system with `bash` and `python3`) and the rules `scope/linux-is-the-default`, `scope/other-systems-are-additive` and `provider-api/other-systems-left-out` are unchanged.

## 0.6.4 — 2026-11-29

- The region registry lists Archil's three public regions: `archil:aws-us-east-1` and `archil:aws-us-west-2` (US), and `archil:aws-eu-west-1` (IE). A request that names one of them in `resources.region` now matches a class that lists it, where a tool that lacked the registry entries read the identifier as `unknown`.

## 0.6.3 — 2026-11-29

- Tester: a provider fault during the end-of-run cleanup sweep no longer crashes the run before
its report is written. A `list`, `snapshot.list` or `image.list` that fails while the sweep
looks for the run's leftovers is recorded as a cleanup failure of that kind — what the run
left behind is then unknown — and the other kinds are still swept. A run whose cleanup is not
confirmed does not pass: the report is written and the exit status is non-zero, as the README
and implement guide now say. The `finish` a native driver reports for `conformance run` is
recorded the same way instead of ending the run without a report.

## 0.6.2 — 2026-11-29

- The template's README says that the template is Apache-2.0 here and in `providers/example/` of sandbox-provider-adapters, and points to that repository's CONTRIBUTING.md for the licence of a contributed adapter.

## 0.6.1 — 2026-11-29

- Add thirteen shared conformance tests that catch the contract violations outside-adapter review found by hand, with the matching rule ids in the spec: a create that refuses a non-boolean resource ask the class states or accepts a `requirements` section it does not claim (`contract.create_meets_stated_values`, `contract.unclaimed_sections_refused`); an optional operation or a `user` knob served although unclaimed (`contract.unclaimed_operations_refused`, `contract.user_selection_unclaimed`); a `destroy` whose reported state is not what the sandbox does (`contract.destroy_consistent`); a replayed create after a destroy that makes a second sandbox (`contract.idempotent_create_after_destroy`); the label, `argv`-element and environment floors (`contract.labels_max`, `contract.argv_element_limit`, `contract.environment_limit`); output over `output_limit_bytes` answered with the caller's fault or text that is not the UTF-8 decoding of the bytes written (`contract.run_output_limit`, `contract.output_utf8`); a `files.write` onto a directory answered other than `invalid_request` (`contract.files_write_directory`); and a `calculated` cost line whose item and unit discovery does not price or whose amount is not quantity times price (`contract.cost_priced_from_discovery`). `provider-api/state-known` gets a waiver in `untested.yaml`: no shared test can make a provider invent a state to translate.

This landing also fixes what the first attempt exposed in the template provider and its fake clouds: a create accepts the `root` and `outbound_traffic` asks the class states; `run`, `files.write` and `process.start` refuse the `user` knob and non-text output they do not claim; a replayed create returns the first sandbox after it ends, from the adapter's own replay record; a write onto a directory answers `invalid_request` (Docker's `get_archive` stat carries a Go FileMode, not a POSIX mode); and a job-log page holds back the bytes of a UTF-8 character cut at the page edge.

## 0.6.0 — 2026-11-29

- A new resource ask and fact, `burstable`: the sandbox may use up to its declared size, while only
the class's smallest allocation is reserved for it (rule `facts/burstable`).

## 0.5.205 — 2026-11-29

- Tooling: the TypeScript client generator's embedded header lines are marked for the license
scanner, so the source distribution reports the file's own license header correctly.

## 0.5.204 — 2026-11-29

- Tester: a test row that meets a declared absence now reports `not_run` for a reason the run does not count, instead of `unsupported`, so a run no longer fails over an optional thing the provider never claimed or cannot apply. This covers the operations `discovery` does not list (the `unsupported` the tester itself answers for the provider), `account.stored_artifacts` where `account.capacity` reports no `stored_artifacts`, `cost.final` and `cost.batch` without their `limits` statements, a request the 1.0 driver cannot express (an undefined create input, an unnameable `image` or `at_end`, a `user` file link, a `native` `files.exists` where the directory operations are not claimed) and `discovery_within_static` over HTTP (the served process's own word cannot set its ceiling). An operation that IS claimed and still answers `unsupported` keeps its row `unsupported` and fails the run, as does a provider stating 1.1 or later without the required `cost`.

## 0.5.203 — 2026-11-29

- Removes the thirteen conformance tests the previous entry announced. On the specification's own template provider — in process and over HTTP — six of the rows failed for reasons in the tests rather than in the provider: a label the runner adds pushed the 32-label row to 33, probes for operations and a `user` no class claims could not run over every transport, and a replayed create met the template's own `conflict` refusal. The new rule ids and the `provider-api/state-known` waiver go with the rows; each row returns once it passes on the template and on the served providers.

## 0.5.202 — 2026-11-29

- The `modal` extra requires `modal==1.6.4`.

## 0.5.201 — 2026-11-29

- Add thirteen shared conformance tests that catch the contract violations outside-adapter review found by hand, with the matching rule ids in the spec: a create that refuses a non-boolean resource ask the class states or accepts a `requirements` section it does not claim (`contract.create_meets_stated_values`, `contract.unclaimed_sections_refused`); an optional operation or a `user` knob served although unclaimed (`contract.unclaimed_operations_refused`, `contract.user_selection_unclaimed`); a `destroy` whose reported state is not what the sandbox does (`contract.destroy_consistent`); a replayed create after a destroy that makes a second sandbox (`contract.idempotent_create_after_destroy`); the label, `argv`-element and environment floors (`contract.labels_max`, `contract.argv_element_limit`, `contract.environment_limit`); output over `output_limit_bytes` answered with the caller's fault or text that is not the UTF-8 decoding of the bytes written (`contract.run_output_limit`, `contract.output_utf8`); a `files.write` onto a directory answered other than `invalid_request` (`contract.files_write_directory`); and a `calculated` cost line whose item and unit discovery does not price or whose amount is not quantity times price (`contract.cost_priced_from_discovery`). `provider-api/state-known` gets a waiver in `untested.yaml`: no shared test can make a provider invent a state to translate.

## 0.5.200 — 2026-11-29

- Documentation: the native HTTP API is the first way to conform in the README and the implement guide; the README's new "Call Any SPS Server" section shows `HttpProvider` calling any SPS server by base URL and token (a test runs that example as printed); every tester command in the guide pins one release through `SPS_VERSION`, set from the newest release tag.

## 0.5.199 — 2026-11-29

- Add a TypeScript client for any server that implements the Provider API, in `clients/typescript`: `SpsClient`, with one method for each required operation, types generated from the OpenAPI file, and a round trip against the served template. It is built from a checkout and is not published to a package registry; `make check-typescript` builds and tests it, and the wheel and the source archive do not carry it.

## 0.5.198 — 2026-11-29

- GOVERNANCE: public releases come as weekly trains (the first release of each week, UTC, plus early releases for urgent fixes); `main` follows every change, so pin a published release.

## 0.5.197 — 2026-11-28

- Spec: a discovery class states its operating system in `os` (1.x defines only `linux`, also what a class without `os` runs), and new rule `provider-api/other-systems-left-out` says a consumer leaves out every class that names a value it does not define, before it checks anything else in the class. This replaces Provider API section 13's claim that such a class is reached only by naming its id, which did not hold for a consumer that chooses classes by their facts. The Discovery schema accepts such a class unchecked; `from_json` leaves it out (a discovery with no other class, and a lone `SandboxClass` that names another system, are refused), so the HTTP client, the tester, `within` and the report digest never see it. Rule `scope/linux-is-the-default` is now tested instead of waived.

## 0.5.196 — 2026-11-28

- Documentation: the README names Provider API 1.1 as current and says that release numbers such as `v0.5.195` count the tools, not the API; GOVERNANCE's tag example matches real release numbers; the implement guide says eleven required operations for a native API, as its table does; CONTRIBUTING says how an accepted pull request lands (its patch is applied to the source, published with the contributor's authorship and sign-off, and the pull request is closed with a `Landed in <commit>` comment).

## 0.5.195 — 2026-11-28

- Correct the documented conformance-suite count after adding engine-native handover checks.
- Document the engine-native read, shared, and branch handover rules exercised by coverage tests.

## 0.5.194 — 2026-11-28

- Add separate engine-native provider-terminal handover checks for read, shared, and branch attachments while retaining the historical mode checks.

## 0.5.193 — 2026-11-28

- Add a separate write-only provider-terminal FUSE handover check for route-scoped engine identities, without changing historical public Core binding checks.

## 0.5.192 — 2026-11-27

- Spec: a variable a create is given overrides the image's environment (a Dockerfile's ENV), and a variable a command is given overrides both, as in Docker (baseline/lifecycle and baseline/run).

## 0.5.191 — 2026-11-27

- Maritime's declaration claims Dockerfile prepared images again (#10700, reverted by #10718); its `image.prepare` also takes the standard image's OCI source.

## 0.5.190 — 2026-11-27

- Maritime's declaration no longer claims Dockerfile prepared images (revert of #10700).

## 0.5.189 — 2026-11-27

- Add tested Freestyle `disk_in_memory: false` facts for default and small VM classes.

## 0.5.188 — 2026-11-27

- Say in Maritime's declaration that image_defaults and image_config are not claimed and runs_entrypoint is unknown (comment only).

## 0.5.187 — 2026-11-27

- Maritime's declaration claims prepared Dockerfile images with a build context (`custom_images` source `dockerfile`, `prepared`, `build_context`), proved by `coverage.custom_images.prepare.dockerfile_distro_context` on the Maritime INTERNAL account.

## 0.5.186 — 2026-11-27

- The Archil declaration states the root disk it was measured with, 1,031,019 MiB on every size (2026-11-27), where it said `unknown`.

## 0.5.185 — 2026-11-27

- `v1/oci_layout.py`: `build_layout(reference, digest, *, limit)` writes the OCI image layout to an anonymous temporary file and returns a `Layout` (`size`, `read()`, async `chunks()`, `close()`), instead of holding every blob in memory and returning one `bytes` tar. Blobs stream from the registry into the tar, hashed as they pass. The caller bounds the archive with `limit`, which is the provider's `limits.image_layout_bytes`: the manifests name each blob's size, so an image over it raises the new `LayoutTooLarge` (a `LayoutError` with `size` and `limit`) before any blob is downloaded. The fixed 256 MiB `MAX_LAYOUT_BYTES` is gone; the tester keeps its own `TEST_LAYOUT_BYTES` of 256 MiB for its small test images and reads the file into memory. A manifest is bounded at 4 MiB. No declaration, vocabulary or catalog change.

## 0.5.184 — 2026-11-27

- Remove orphaned SPS report source manifests

Drop three source manifests whose sibling reports were replaced by the live size-ceiling reports. The Blaxel, Boat and Boxd declarations already cite the replacement reports.

## 0.5.183 — 2026-11-27

- Sail's four `coverage.facts.size_is_ceiling.true` reports are rerun against the adapter's restore fix; all pass.

## 0.5.182 — 2026-11-27

- Sail's declaration states `size_is_ceiling: true` again, proven by `coverage.facts.size_is_ceiling.true` at 1, 2, 4
  and 8 vCPU (16, 16, 32 and 64 GiB) against the adapter that holds every sandbox to its size.

## 0.5.181 — 2026-11-27

- A declaration states `size_is_ceiling: true` only with a passing `coverage.facts.size_is_ceiling.true` report whose CPU burn used independent processes or exact cgroup bounds (rule `facts/size-is-ceiling`); a report that burned threads is refused.
- Vercel's declaration records the passing `coverage.facts.size_is_ceiling.true` report that proves its `size_is_ceiling: true` (the earlier report burned threads and could not fail).

## 0.5.180 — 2026-11-27

- The Provider API states a guarantee for `argv`: an element whose POSIX shell quoting is at most 32768
  bytes reaches the program unchanged. `sandbox_provider_spec.argv.ARGV_ELEMENT_QUOTED_BYTES` holds the number.

## 0.5.179 — 2026-11-27

- Every `size_is_ceiling: true` declaration records a passing `coverage.facts.size_is_ceiling.true` report run with the corrected CPU burn (independent processes): Archil, Luxor and Maritime (2, 4 and 8 vCPU) now state and prove it, Agent37 vm, Blaxel, Boat, Boxd, E2B, Modal vm and Superserve replace reports whose threads could not exceed one CPU.

## 0.5.178 — 2026-11-27

- The Daytona container declaration declares `resources.long_running: true`, evidenced by a committed `facts.long_running` native report: the create sent `auto_stop_interval: 0` and `auto_pause_interval: 0`, both read back as 0, and the sandbox stayed `active` through the bounded wait.

## 0.5.177 — 2026-11-27

- A cited report may come from a newer `sandbox-provider-spec` tester than the declaration's `verified.sdks` names, or from any tester when it names none; an older tester and any other SDK version still have to match exactly.

## 0.5.176 — 2026-11-27

- The declaration of a provider that sells a larger machine on a higher plan states the larger sizes behind a `team_plan` condition (`resources.needs.sizes`) and the other plans' ceiling in `resources.unmet_limits.sizes`, with the pricing page's machine-size row as evidence.

## 0.5.175 — 2026-11-27

- `resources.unmet_limits.sizes` states the largest size, `{cpu, memory_mib}`, of an account
  that does not meet a `resources.needs.sizes` condition, so a declaration can list the sizes
  of the best plan without refusing every other account. The matcher offers such an account the
  declared sizes under that ceiling, and the checker refuses a ceiling that leaves no declared
  size or does not hold `default_size`. A condition without a ceiling still refuses a request
  that asks a size.

## 0.5.174 — 2026-11-27

- The Beam declaration lists five more sizes (2 vCPU / 4 GiB, 4 / 8 GiB, 8 / 16 GiB, 16 / 32 GiB and 32 / 64 GiB) with
  their `facts.sizes` and `coverage.facts.size_is_ceiling.true` reports, and `verified.date` is 2026-11-27.

## 0.5.173 — 2026-11-27

- The Sail declaration lists two more sizes, 16 vCPU / 128 GiB / 256 GiB and 32 vCPU / 256 GiB / 512 GiB, and its
  `resources.sizes` evidence names the live creates at both.

## 0.5.172 — 2026-11-27

- The Archil declaration lists two larger sizes, 16 vCPU / 32768 MiB and 32 vCPU / 65536 MiB, and cites
  Archil's documented range of 1 to 32 vCPU and 0.25 to 64 GiB for its sizes.

## 0.5.171 — 2026-11-27

- The Maritime declaration's size range takes a disk up to 500 GiB (`disk_mib: [12288, 512000]`), up from
  100 GiB: a create at `diskGib` 500 reached running on the account on 2026-11-27, and the 100 GiB
  `maxDiskGb` is the size ceiling for one agent, not for a virtual machine.
- The Sail declaration's `resources.max_lifetime_seconds` is 2147483647 (68 years), up from 604800 (7 days),
  with its evidence quote updated: Sail accepts up to 4294967295 and Cloud's 32-bit lifetime columns hold up to 2147483647.

## 0.5.170 — 2026-11-27

- `sps-provider.yaml` takes an optional `discovery_confirms`: the `needs` conditions that the
  package's `discovery()` reads for each account. `Provider.confirmed_conditions(discovery)`
  returns those that an account's discovery shows are met.

## 0.5.169 — 2026-11-27

- `coverage.facts.max_run` runs its 600 s command with `timeout_ms: 660000`. It sent 0, which API
  1.0 refuses or reads as an immediate timeout, so no provider could prove `max_run_seconds`.

## 0.5.168 — 2026-11-27

- `sandbox_provider_spec.environment` owns the `Env` size limit (`ENVIRONMENT_MAX_BYTES`, `environment_bytes`): names and values together are at most 65536 bytes of UTF-8, with no per-variable overhead.

## 0.5.167 — 2026-11-26

- Record Maritime's tested native provider-artifact restore capability.

## 0.5.166 — 2026-11-26

- Record the verified 2-vCPU Freestyle Ubuntu class and its conformance evidence.

## 0.5.165 — 2026-11-26

- Declare Maritime selected-user commands, file writes, and processes with live conformance evidence.

## 0.5.164 — 2026-11-26

- Recover size ceiling evidence when an allocator exit is unknown and a matching kernel OOM record confirms the kill.

## 0.5.163 — 2026-11-26

- Declare Archil selected-user commands, file writes, and processes with live conformance evidence.

## 0.5.162 — 2026-11-26

- Update the README to report the conformance suite's current count of 293 tests.

## 0.5.161 — 2026-11-26

- Record Archil direct OCI image and process reattachment conformance evidence.

## 0.5.160 — 2026-11-26

- Test direct public OCI images without requiring provider-side image preparation, and select the correct check when preparation is not claimed.

## 0.5.159 — 2026-11-26

- Keep OOM evidence validation clear while preserving its existing PID, timestamp, and RSS checks.

## 0.5.158 — 2026-11-26

- Withdraw the Sail resource ceiling claim after a corrected CPU test exceeded its requested size.

## 0.5.157 — 2026-11-26

- Declare the fixed Freestyle VM size as a CPU and memory ceiling.

## 0.5.156 — 2026-11-26

- Measure CPU ceilings with independent processes, and recover memory-ceiling evidence only from a matching, fresh kernel OOM record after a disconnected allocator.

## 0.5.155 — 2026-11-26

- Record verified Freestyle named-user selection for commands, files, and processes.

## 0.5.154 — 2026-11-26

- Record Freestyle process reattachment evidence and declare the verified capability.

## 0.5.153 — 2026-11-26

- Record verified process reattachment for Archil and Sail in their provider declarations.

## 0.5.152 — 2026-11-26

- Serialize the pause/resume fixture that uses fixed `/tmp` paths so concurrent CI jobs cannot overwrite its test state.

## 0.5.151 — 2026-11-25

- The HTTP reference test for a locked identity store now tolerates host scheduling delay while still proving that a timed-out request does not dispatch later.

## 0.5.150 — 2026-11-25

- the implement guide is "Implement SPS", with no version in its title or prose: `cost` is one of the eleven required operations (in the table), and Versioning says to state the newest minor, `1.1`. The README, `docs/README.md` and the template README drop "1.0" from their titles and links. No rule, schema or tester change.

## 0.5.149 — 2026-11-25

- `PreparedImage` has an optional `last_used_at`: when a sandbox last started from the image, for a provider that reports it (absent or null otherwise). A caller that retires images nobody uses reads it, and never reads a missing value as unused. The wire form, the OpenAPI schema and the examples carry it; a response without it decodes to `None`, so older providers and servers still work.

## 0.5.148 — 2026-11-25

- Beam's declaration states its four sizes (1, 2, 4 and 8 vCPUs with 1024, 2048, 4096 and 8192 MiB of memory; were `unknown`), each proved by the tester's `facts.sizes` row run live at that size (the guest shows exactly the CPUs and memory asked) and cited from `tester-default-size-1.json` to `-8.json`, which are rerun on spec 0.5.147 and also cite `size_is_ceiling`.

## 0.5.147 — 2026-11-25

- The tester proves a provider's size list. `facts.sizes` was `not_run` (`driver_unimplemented`) for every 1.0 provider, so a provider whose documentation names no size range (Beam) could not declare `resources.sizes`. The 1.0 driver now implements `allocation.observe` by measuring the guest with the probe of `coverage.facts.sizes.delivered` and returns the CPU and memory it sees under the request's own keys; the row passes only when they equal the size asked, so a virtual machine whose kernel keeps some memory does not prove a size, and a provider's own record of a size (which can repeat the request) proves nothing. One report proves one size, and the evidence check already asks a proof for every entry of a declared list, so a list cites one `facts.sizes` run per size. The step is a driver subclass of its own (`v1/suite_driver_allocation.py`), as `create.stated_facts` is, and `allocation.observe` is a shared operation, so no row's check digest moves (measured on the shared suite); the snapshot resize rows, which use the same step, now run for a 1.0 provider that declares `resizes_on_restore` and a size fixture.

## 0.5.146 — 2026-11-25

- Beam's declaration is re-verified on spec 0.5.145 (it was 0.5.84): every report it cites is rerun live from a clean tree.

## 0.5.145 — 2026-11-25

- The Maritime and Superserve declarations state `resources.sizes` as Cloud serves it, each cited by a dated quote of the provider's documentation: Maritime one range (1 to 16 vCPU, 1024 to 65536 MiB memory, 12288 to 102400 MiB disk; was `unknown`) and Superserve one range (1 to 16 vCPU, 2048 to 65536 MiB memory, 8192 to 51200 MiB disk; was two fixed shapes). `size_is_ceiling` stays `unknown` for Maritime and Beam: no committed report proves it, and a new report would need a full re-verification at the current tester version.

## 0.5.144 — 2026-11-25

- Maritime's brand mark is a one-colour SVG (`brand/mark.svg`, traced from Maritime's own black sail; `mark.png` is removed), so the benchmarks pages draw the sail instead of Maritime's initial tile. The logo is the same file. No declaration or catalog change.

## 0.5.143 — 2026-11-25

- Sail's declaration is re-verified on spec 0.5.142 (it was 0.5.84): every report it cites is rerun live from a clean tree (baseline, select, user-selection, pause-resume, snapshots, previews, network-lockdown, custom-images, coverage, core and core with two instances), `verified.date` is 2026-11-25, and `size_is_ceiling: true` is stated from `coverage.facts.size_is_ceiling.true`.

## 0.5.142 — 2026-11-25

- New rule `provider-api/create-meets-stated-facts` (`provider-api.md` section 4): a provider does not refuse a `create` for an ask in its `resources` that the class's discovery states it meets. A router sends a class the asks it matched the class on, such as `extendable_lifetime: true` for a lifetime it renews, while the tester's rows ask only floors and the facts of their own claim, so a provider could pass every row and refuse every routed create. The new test `contract.create_meets_stated_facts` creates once with every yes-or-no resource fact (a boolean `resources` field of the request schema: `extendable_lifetime`, `long_running`, `size_is_ceiling`) that the class states `true`; a refusal as `unsupported` is the failure `stated_fact_refused`, and a class that states none of them reads `not_run` and does not count. Its step `create.stated_facts` is a driver subclass of its own (`v1/suite_driver_stated_facts.py`), so no existing row's check digest moves (0 of 291; 1 row added). The suite digest changes with the new row: `conformance/historical-suite-rules.json` keeps the prior shared suite (`sha256:d86dc50e…`, 291 tests) so every committed report stays recognized.

## 0.5.141 — 2026-11-25

- The tester runs `custom_images.provider_artifact` for a class that lists no image operation. The row's `image.prepare` of a `provider_artifact` borrows an image that the account already has and calls no provider operation, but the tester marked `image.prepare` unsupported wherever discovery did not claim it, so a provider that can create from its own artifacts but prepares no image could not prove `custom_images` `source: provider_artifact`. The tester's driver (`SetupRetryDriver.image_prepare`) now refuses every other source in that case, so every other row reads `unsupported` as before. No row's check digest moves (measured: 0 of 291).

## 0.5.140 — 2026-11-25

- Sail's declaration states its four sizes (1, 2, 4 and 8 vCPUs with 16, 16, 32 and 64 GiB of memory and 32, 32, 64 and 128 GiB of state disk) and a `default_size` of 1 vCPU, 16 GiB of memory and 32 GiB of disk, each with a quote of Sail's documented limits. They were `unknown`, so a credit check that asks for no size could not quote a hold. The default size's one-hour hold quote is bounded at 0.1754 USD, and each of the four sizes quotes bounded. The tester's `coverage.facts.size_is_ceiling.true` passed at each size; `coverage.facts.sizes.delivered` passes at 16 GiB and differs above it, because the guest starts with 16 GiB visible and grows toward the limit as the workload uses memory (the declaration comment records the measurement).

## 0.5.139 — 2026-11-25

- Beam's declaration states `custom_images` (`provider_artifact` and a prepared `oci` source), proven by a live tester run of package 0.1.8 (`providers/beam/reports/tester-default-custom-images.json`).

## 0.5.138 — 2026-11-25

- The tester's `files.regular_write.usability.v1.authority` row accepts `forbidden`, the SPS 1.0 code for a refused call, as a refused write. The SPS 1.0 provider driver passes a provider's error code on unchanged, so before this the row read `error: authorization` for every in-process provider that refused the write correctly. The check digests of the nine `files.regular_write.usability.v1.*` rows move (their module changed); no committed report cites them.

## 0.5.137 — 2026-11-24

- Agent37's default class declares kernel `unknown` again, as before cloud#10100 (discovery must match the declaration): `filtered` made Cloud withhold the standard image from the class, which Agent37's gVisor boots. The evidence note keeps the gVisor fact.

## 0.5.136 — 2026-11-24

- `tester.rows_as_run(tests, discovery)` and `tester.run_discovery(discovery, sandbox_class)`: the ONE place a row is rewritten for a provider before it runs and is digested (label assertions left out for a router that keeps labels; each sandbox destroyed before its image is deleted when an image delete conflicts). `select_tests` now calls it. The report records the digest of the rows as run, so whoever judges a report must digest the same rows: Cloud's facts reader and the adapter kit's `suite_findings` did digest the plain suite row, which read 11 passing rows of four providers stale on every rerun (t5nf's reproduction). No row's check digest moves: the rewrites and what they produce are unchanged.

## 0.5.135 — 2026-11-24

- The tester's snapshot delete (the cleanup of a snapshot a row took, and the `snapshot.delete` step) asks again while the provider answers `unavailable` (cloud#10080): waiting what `retry_after_seconds` says, under the cleanup phase's shared budget, then the failure stands. A provider that is still capturing a snapshot does not delete it (one may undo a delete by finishing the capture as a new snapshot of the same name), so it answers `unavailable` with a wait, and a slow capture no longer leaves a report `clean: false`. The helper `suite_driver_cleanup.destroy_when_free` is now the generic `ask_until_free`, and `SetupRetryDriver` overrides `_delete_snapshot`; no row's check digest moves (measured: 0 of 148), the suite and its digest are unchanged.

## 0.5.134 — 2026-11-24

- Publishes Beam (`providers/beam/publication.yaml`: the provider and its `default` class, `default_class: default`) under the founder records `founder-2026-11-24-beam-publish` and `founder-2026-11-24-beam-default-publish` (merged first in cloud#10058): "my goal is to have all the benchmarks on the page in 6 hours". Receipts come from `provider_assets.publication_receipt`. Publication files only; no declaration, vocabulary or catalog change.

## 0.5.133 — 2026-11-24

- Agent37's default class declares `kernel: filtered` (was `unknown`): a live read on 2026-11-24 found gVisor (`4.19.0-gvisor`, no `/dev/kvm`); evidence in `providers/agent37/evidence.md`.

## 0.5.132 — 2026-11-24

- Luxor's mark says `mark_colours: own`: the file is already the brand's yellow (`#FFC547`) and passes the coloured-mark test, so every page draws it as an image in that colour, not as a one-colour mask in the page's text colour. No vocabulary, schema or conformance-suite change.

## 0.5.131 — 2026-11-24

- the README `sps:counts` line moves to 291 conformance tests, tracking the
suite row the cost batch driver added; the private mirror's standalone
`check-docs` compares the marker to the generated catalog and failed with
`recipe=docs-links` until the count caught up.

## 0.5.130 — 2026-11-24

- `sps-provider.yaml` takes an optional `forgets_ended_sandboxes` (default false) and `Provider.forgets_ended_sandboxes` reads it: true for a provider whose `list` stops showing a sandbox as soon as it is destroyed. A consumer that must prove a sandbox never existed then knows an older ended sandbox cannot show the listing is complete. No vocabulary or conformance-suite change.

## 0.5.129 — 2026-11-24

- `suite_driver_cost_batch` casts `inputs["with"]` unquoted: the quoted
`cast("Sequence[object]", …)` left pylint counting the `Sequence` import unused
(W0611; the private SPS mirror's standalone `make check` runs `pylint src`).

## 0.5.128 — 2026-11-24

- adds the optional operation `cost.batch` (`GET /v1/costs?sandbox_id=`, `CostBatch`, `Provider.cost_batch`): the costs of up to `limits.cost_batch_max` sandboxes in one call, for a provider whose cost source is one report of the account that a read of one sandbox filters; each is the `Cost` that `cost` states for that sandbox, a sandbox not found is absent (read with `cost`), and a provider that states the limit also states `limits.cost_final_within_seconds`. Rules `provider-api/cost-batch-same` and `provider-api/cost-batch-complete`; conformance test `contract.cost_batch`, run by a driver subclass of its own (`v1/suite_driver_cost_batch.py`, `cost_batch_checks.py`) so that no existing row's check digest moves (0 of 147 rows move, 1 is added). The suite digest changes with the new row: `conformance/historical-suite-rules.json` keeps the prior suite (the 290 tests of `suite.yaml` and `coverage.yaml`) so every committed report stays recognized.

## 0.5.127 — 2026-11-24

- the cached environment scans keep `packages_distributions`' `Mapping` return and the
`EntryPoints` type: the wave-20 annotations named `dict` and a bare `tuple`, which strict
mypy (and the private SPS mirror's standalone check) reject.

## 0.5.126 — 2026-11-24

- `credential_fields[].account_identity: false` (optional, default `true`) and `CredentialField.account_identity`: a field that only tunes how the provider is served (a mode or a default), not which account it is. A host that fingerprints an account by its credential fields (a route id, a document it vouches for the account) leaves such a field out, so adding or setting it does not make the account a new one. A field without it is unchanged. No vocabulary, declaration or conformance-suite change.

## 0.5.125 — 2026-11-24

- the environment's distribution and entry-point scans (`packages_distributions`, the spec-provider
`entry_points`) are read once per process, not once per `report_subject`: a roster build asked the
filesystem for the same answer per provider, and a cold `providers()` could cost seconds per
package it read. No report, digest or subject changes.

## Unreleased

- 0.5.124: a row's `create` that the provider answers `unavailable` is asked again, then not run, never an `error` (cloud#10041: a boxd run recorded `resume.lifetime` as `error: unavailable` because the setup create was refused for 36 s, a verdict on nothing that would have replaced a passing row). The create is asked again with the SAME idempotency key (the first answer's outcome may be `unknown` and the first call may have made a sandbox), waiting `retry_after_seconds` (1 to 30 s) for up to 180 s in all; if it is still refused the row is `not_run` with reason `provider_unavailable` and the step's `detail` holds `code`, `outcome` and `retry_after_seconds` (no provider text, no id). The code is `SetupRetryDriver` in the new `v1/suite_driver_setup.py`, which the tester installs in place of `ProviderDriver`; it is in no row's check dependencies, so `runner.py`, `driver.py` and `suite_driver.py` are not edited: the check digests of all 290 rows and the suite digest (`sha256:b0c201cc…`) are byte-identical before and after (canonical JSON of `check_digests(shared_suite().tests)` compared; `tests/test_setup_create_unavailable.py` also asserts no row depends on the new module or `v1/tester.py`). Only a `create` step is retried; a restore's create and every other failure are unchanged. No claim, vocabulary or suite-row change.
- 0.5.123: `tests/test_destroy_busy_wait.py` patches the `time` module it imports instead of reaching it as `cleanup.time` (strict mypy: `suite_driver_cleanup` does not export `time`); the standalone check's mypy failed on it, which stopped the public mirror export and the next release.
- 0.5.122: the tester's cleanup asks again for a busy destroy under ONE budget for the whole cleanup phase, 600 s (`CLEANUP_BUDGET_SECONDS`), where each sandbox had 180 s of its own (a provider that refused every destroy cost 180 s times the sandboxes: 909 s of one spec test; a live Daytona refusal lasted 6 min 20 s over ten answers and the old wait gave up at 195 s). A destroy a step makes (`destroy.again`) keeps 180 s of its own. What is still refused at the end is reported unclean with its code, outcome and retry hint, its id on stderr, as before. The cleanup code (`destroy_when_free`, `cleanup_failure`, the budget) moves to `v1/suite_driver_cleanup.py`, outside every row's check dependencies: editing it moves no row's check digest (cloud#9877), as an edit of `suite_driver.py` does. This move itself edits `suite_driver.py` once: 17 rows' digests move (the `snapshots.v1.*` rows, `contract.cost_final`, `contract.destroy_repeat`, `contract.discovery_valid`, `contract.discovery_within_static`, `contract.files_write_missing_parent`, `contract.not_found_codes`, the five `directories.*` rows, `labels.update`), and `resume.lifetime` is not among them; a later cleanup edit moves none. No claim, vocabulary or suite-row change.
- 0.5.121: the Agent37 `vm` declaration (`providers/agent37/declaration-vm.yaml`) adds the `terminal` (reattach) and `custom_images` (oci, prepared; provider_artifact) gates that the class already offers in discovery, cites the new vm tester reports (`tester-vm-core.json`, `tester-vm-coverage.json`), and is re-dated 2026-11-24. No vocabulary, catalog or conformance-suite change.
- 0.5.120: Archil names its symbol as its logo too (`logo: brand/mark.svg`, as Superserve and Maritime do), so `provider_assets.build()` gives every shipped brand a logo and a mark; `tests/test_provider_assets.py` lists Archil and Luxor among the not-yet-launched brands. Both failed the standalone suite and so every private SPS mirror sync. No vocabulary, schema or conformance-suite change.
- 0.5.119: the Luxor declaration states the facts its documentation settles, each as a dated quote: `kernel: dedicated` (a full Linux VM), the sizes every self-serve account gets (1 to 4 vCPU, 512 to 8192 MiB, 5 to 100 GiB of disk; a Team workspace takes 16 cores and 64 GB), the default size (2 vCPU, 4096 MB, 5 GiB) and `idle_shutdown: unsupported` ("Sandboxes are not paused for inactivity"); it also states the gates `snapshots`, `previews`, `network_lockdown` (three variants, not changeable) and `processes.input`, each citing the committed core or coverage report of a clean checkout (the reports are rerun on the adapter's final code). No vocabulary or conformance-suite change.
- 0.5.118: `conformance/historical-suite-rules.json` keeps the rules of the shared suite `sha256:e1c57e01…` (the suite before 0.5.113's timeout-probe change). 0.5.113 moved the suite digest to `b0c201cc…` but recorded another digest in the history, so every report made on the prior suite read "report suite digest is not recognized by this package" and the declaration check failed on main for each declaration citing one (maritime). The entry is the 290 tests of `suite.yaml` and `coverage.yaml` at that suite, digest verified; their rules equal the current suite's (only a bash script changed). The repository's declaration check now also runs when the conformance suite or its history changes. No suite row, vocabulary or claim change.
- 0.5.117: the cleanup entry of a failed release is built as a plain `dict` before it is returned as an `Observation`, so the package type-checks standalone (mypy flagged three indexed assignments on a `Mapping`); this held every private SPS mirror sync since 05:21Z. No behaviour, vocabulary, schema or conformance-suite change.
- 0.5.119: publishes Maritime (`providers/maritime/publication.yaml`: the provider and its `default` class, `default_class: default`) under the founder records `founder-2026-11-24-maritime-publish` and `founder-2026-11-24-maritime-default-publish` (merged first in cloud#10005): "we will want to get the benchmarks for maritime up on the website fully published". Receipts come from `provider_assets.publication_receipt`. Publication files only; no declaration, vocabulary or catalog change.
- 0.5.116: adds the official Archil symbol as a one-colour provider mark, with source and size metadata; no vocabulary or conformance-suite change.
- 0.5.115: documents Archil's supported pause and delete timeout actions from the pinned Python SDK; no vocabulary or conformance-suite change.
- 0.5.113: adds the Archil sandbox declaration (`providers/archil/`) with its documented regions, sizes and timeout actions. Declaration files only; no vocabulary or conformance-suite change.
- 0.5.114: adds the Archil sandbox declaration (`providers/archil/`) with its documented regions, sizes and timeout actions. Declaration files only; no vocabulary or conformance-suite change.
- 0.5.113: the timeout contract probe stores and checks its child PID under the run's `TMPDIR` instead of a host-wide `/tmp` name, so concurrent local suite runs cannot overwrite or kill each other's child process. The local contract provider gives each instance a unique temporary root.
- 0.5.113: the named-terminal disconnect test now waits for the server to finish closing its terminal before checking that the still-running terminal can be reattached; this removes a race between the test loop and server loop.
- 0.5.112: a cleanup that fails says why in the report and names the resource in the run's own output. The cleanup entry of a failed release keeps `reason` (the exception type) and gains `code` (the spec code of the provider's refusal, or the tester's own reason such as `cleanup_not_confirmed`), `outcome` (`failed` or `unknown`) and `retry_after_seconds` when the provider gave one, never a provider message and never an id (reports are committed and mirrored); one line on stderr per failed cleanup gives kind, id, reason, code and outcome. `NativeFailure` raised by the tester's provider calls is now a `ProviderFailure` that keeps the outcome; steps that release (`destroy`, `snapshot.delete`, `image.delete`) still raise. No claim, vocabulary or suite change: the suite digest is unchanged, and the check digests of the rows that depend on `v1/suite_driver.py` move. Found by a `NativeFailure` in a cleanup that could not be followed up (cloud#9862).
- 0.5.111: the tester labels every sandbox and image it makes with the run id its report records and every cleanup sweep lists by (`run_id()`: `SPS_RUN_ID` when set), not a random id of its own. `run_tests` built its driver with no run id, so `ProviderDriver` picked `uuid4().hex`, and a sweep by `SPS_RUN_ID` (the prober's `spec-cleanup`, a lane's own) could never find a sandbox the tester failed to delete: its `exit 0` counted nothing. Found when a Daytona sandbox whose destroys answered 409 outlived its run (cloud#9887, cloud#9848). Affected since the tester command (0.3.206, 2026-11-13). A named idempotency key now carries a digest of the run id (the wire takes only lowercase `[a-z0-9-]`, and a run id can be any text). No suite row changes.
- 0.5.110: adds Luxor (hidden): its brand mark, and its declaration for the default class, stating only what its committed tester reports prove. No vocabulary, schema or conformance-suite change.
- 0.5.109: the Sail declaration states `snapshots` (`keeps: files_only`, `deletable`, `retention_seconds`), cited to a committed tester report from a clean checkout and a dated quote of Sail's documentation for the retention; no vocabulary or conformance-suite change.
- 0.5.108: the Maritime declaration (`providers/maritime/declaration.yaml`) lands with its committed evidence reports (coverage, select); declared values cite the reports or dated documentation quotes, unproven values stay `unknown`. Declaration files only; no vocabulary or conformance-suite change.
- 0.5.107: publishes Sail (`providers/sail/publication.yaml`: the provider and its `default` class, `default_class: default`) under the founder records `founder-2026-11-24-sail-publish` and `founder-2026-11-24-sail-default-publish` (merged first): "quick fill run on the existing benchmarks to add sail". Receipts come from `provider_assets.publication_receipt`. Publication files only; no declaration, vocabulary or catalog change.
- 0.5.106: Provider API 1.1 requires `cost`. A provider whose discovery states `spec_version` 1.1 or later must offer it (`limits.cost_final_within_seconds`); a consumer that bills from these figures cannot bill, or accept credits for, a sandbox with no cost. New rule `provider-api/cost-required`; section 13 now says a minor may require an operation an earlier minor left optional, only of a provider that states that minor, so a 1.0 provider without cost still conforms to 1.0 and consumers still handle `unsupported`. The OpenAPI file is 1.1.0 and its `Discovery` schema refuses a 1.1 discovery without the limit. The tester keeps the cost tests of a 1.1 provider that offers no cost, prints `operation cost differs` and exits non-zero; a 1.0 provider still gets `unsupported`. The template, its manifest and the Discovery example state 1.1; `docs/implement.md` and `CONTRIBUTING.md` say that a `usage` cost (the quantities from the provider's own records, no prices) is the least a provider needs.
- 0.5.105: the tester's destroys (cleanup, `destroy`, `destroy_again`) ask again while the provider answers `unavailable`, waiting what its `retry_after_seconds` says (1 to 30 s) for up to 180 s, then fail as before: a provider that is busy in a state change of its own (Daytona refuses a destroy while a snapshot capture runs) no longer leaves a sandbox behind or a report unclean. `docs/implement.md` names that case under `unavailable`. No claim, vocabulary or suite-row change.
- 0.5.104: the Maritime provider tree lands (`providers/maritime`: brand, notes, `publication` hidden) with the `sps-provider-maritime` package that serves it in process; its `declaration.yaml` follows with the committed evidence reports. Declaration files only; no vocabulary or conformance-suite change.
- 0.5.103: type-only fix, no behaviour change: `ProviderDriver.list` passes its page read to `read` with `functools.partial` instead of a lambda with a default argument that mypy cannot infer, so the standalone `make check` (mypy) passes again; the tester's cost-hint test types the wrapped read.
- 0.5.102: the tester waits out a provider's rate limit on a read instead of failing on it. `NativeFailure` carries the provider's `retry_after_seconds`; `ProviderDriver.read` (used by `get` and `list`), the cleanup sweep (`leftovers`) and the cost reads (`cost.final`, `cost.*` waiting for `final`) pause what it says (at least 1 s, at most 30 s) and read again for up to 180 s, then fail as before. No other failure is retried, and a provider that never rate-limits sees no change. Found by a provider whose organization-wide fleet reads answer 429 with `Retry-After` (a burst of ten, then about one a second) while other runs shared its account.
- 0.5.101: the tester's `contract.cost_final` reads the destroyed sandbox's cost with the sandbox's creation time as the `created_at` hint, as Cloud's cost pass does for a sandbox that has ended (`SandboxHandle` keeps `created_at`; `cost_checks.final` and `_read_final` pass it on both reads). A provider that drops a destroyed sandbox's record within seconds, before it shows a usage row (Daytona: record gone after about 2 s, first row 8 to 30 s after), has nothing but the hint to tell an ended sandbox from one that never was; without it the row read `not_found` in that gap (cloud#9848). No suite row changes; a provider that ignores the hint is unaffected.
- 0.5.100: the tester waits out a provider's rate limit on a read instead of failing on it. `NativeFailure` carries the provider's `retry_after_seconds`; the cleanup sweep (`leftovers`) and the cost reads (`cost.final`, `cost.*` waiting for `final`) pause what it says (at least 1 s, at most 30 s) and read again for up to 180 s, then fail as before. No other failure is retried, and a provider that never rate-limits sees no change. Found by a provider whose organization-wide fleet reads answer 429 with `Retry-After` (a burst of ten, then about one a second) while other runs shared its account.
- 0.5.99: two facts for what a provider promises about the data its sandboxes hold, each resting on a dated quote of the provider's own documentation and never verified by a run. `data_retention` says whether the provider routinely keeps a sandbox's content once it is destroyed: `none` (zero data retention), `safety` (only to detect and investigate abuse or security incidents, never for training) or `retained` (also for debugging, support, product improvement or training); a request lists the values it accepts (`data_retention: none`, or `[none, safety]`), `unknown` fits none of them, and a value that holds only under a plan, an agreement or an account setting names it under `resources.needs.data_retention`. `compliance` lists the independent audits the provider's documentation states it currently holds for the class: `soc2`, `soc2_type2` (also listed as `soc2`, new checker rule `facts/compliance-type-2-is-soc2`) and `iso27001`; a request names every audit it needs. SOC 1, HIPAA business associate agreements and ISO/IEC 27701 are listed as known differences until a declared provider states one. Declarations, read 2026-11-23: SOC 2 Type 2 for E2B, Daytona (all three classes), Modal (both classes), Vercel, Blaxel, Beam and Agent37 (both classes); SOC 2 Type 1 for Sail; ISO/IEC 27001 for Vercel and Blaxel; `data_retention: retained` for Modal (sandbox logs kept per plan), Beam (workload logs 30 days to 1 year) and Agent37 (backups 7 days after deletion). Every other provider's retention stays unknown: its documentation does not settle it. Vocabulary, catalog, schema and declaration change; no conformance-suite change.
- 0.5.97: states how another operating system (macOS, Windows, Android, iOS or any other machine) can be added later without changing any file written today: section 13 gains rules `scope/linux-is-the-default` (a class, declaration or request that names none means Linux) and `scope/other-systems-are-additive` (a later version adds it as an optional word whose absence means Linux), and Provider API section 13 says a class for another operating system is never `default` and is reached only by naming its id, so a consumer written before it never meets one unasked. Both rules are listed in `untested.yaml`: nothing names an operating system yet. No vocabulary, schema, declaration or conformance-suite change.
- 0.5.96: the contributor documentation (`CONTRIBUTING.md`, `docs/implement.md`, the template README) now says what section 13 already did: a declaration or adapter lists only a provider's Linux sandboxes, and a class for macOS, Windows, Android or iOS waits for the specification to define how a class names its operating system. Documentation only: no vocabulary, declaration, schema or conformance-suite change.
- 0.5.95: the boxd declaration states `snapshots.original_after: briefly_paused` and its three custom-image sources (dockerfile, oci, provider_artifact), as its discovery does and its committed clean tester reports prove. Its previews stay unstated: the committed coverage run answered `unsupported` on those rows. No vocabulary or conformance-suite change.

- 0.5.94: the Agent37 default class's declaration states its one region (`agent37:us`), its reattaching terminal and its two custom-image sources (prepared oci, provider artifact), as its discovery does and its committed clean tester reports prove. The vm class declaration is unchanged: no committed report pinned to that class proves them yet. No vocabulary or conformance-suite change.

- 0.5.93: every suite `create` step now has an offline test that it encodes on the wire (`tests/v1/test_suite_requests_encode.py`; a step with a `$runner`/`$receiver` value, or one the driver answers `unsupported`, is left out), after 0.5.91's row found by a live run an hour in. It found four more rows that could never be sent over HTTP: `lifetime_timer.counts_paused_time.true`, `.false` and `network_lockdown.after_resume` asked `pause_resume.keeps: any` (now `pause_resume: {}`), and `lifetime_timer.at_end.stopped` asked `at_end: stopped`, which 1.0 cannot name (the driver now answers `unsupported`). Those rows are re-run by the next prober pass.

- 0.5.92: `v1.connections.provider_client` no longer sends a `ConnectError` again when the caller supplied the transport: such a transport (an address-checking one) raises it for a destination it refuses by policy, and a refusal is never tried again (a second resolution of a name that resolved to a forbidden address is what a rebinding attacker wants). The library's own transport still sends a refused connect once more. A request with no body counts as framed for the HTTP/1.1 write-failure rule (its resend was missed for a GET). No vocabulary, declaration or conformance-suite change.
- 0.5.91: the `resume.lifetime` suite row asks for `pause_resume: {}` in its create step, not `keeps: any`: `keeps` takes `files_only` or `files_and_memory` on the wire, so the row's create failed with a `WireError` before any provider call, on every package that lists `resume.lifetime` (found by the first prober run, 2026-11-23). No other change.

- 0.5.90: the Sail declaration states `custom_images` (`provider_artifact` and a prepared `oci`), cited to a committed tester report from a clean checkout; no vocabulary or conformance-suite change.
- 0.5.89: `v1.timing.resend()` / `in_resend()`, the marker the shared client puts around a request it sends again (a host counts it and says how many were resends). `v1.connections.provider_client` returns a client that sends a call once more on a fresh connection when that cannot repeat an effect (a connect that failed; a write that failed on HTTP/1.1 with a stated length; on HTTP/2 a stream the peer reset with REFUSED_STREAM; any other failure before the answer for an idempotent method; never a stream body, never a non-idempotent request that may have been written whole), and `v1.connections.observe_failures(observer)`, with which a host hears each such failed exchange as payload-free facts (class, method, last two host labels, HTTP/2 frame kind and error code, resent, ms). With no observer nothing is reported. No vocabulary, declaration or conformance-suite change.
- 0.5.88: `resume` takes an optional `lifetime_seconds`, the lifetime the sandbox has left, as an input of the operation (Provider API section 26, new rule `provider-api/resume-lifetime`): a class that lists `resume.lifetime` in `classes[].operations` arms its timer in the same call so it ends the sandbox that many seconds after the resume, and a class that does not answers `unsupported` and changes nothing (its consumer resumes, then extends the lifetime). In process it is `Provider.resume(sandbox_id, *, lifetime_seconds=None)`; over HTTP the `resume` body is the new `ResumeRequest` (`{}` stays valid), the client sends the field only when set, and the server passes it only when set and answers `unsupported` before any call when the provider's `resume` does not take it (a provider written before it keeps the shorter signature). `tester.OPERATION_CLAIMS` gains `resume.lifetime`; the new suite test `resume.lifetime` (run only when a class lists it) resumes a 300 s sandbox with 420 s, checks the step's `armed` observation, and runs a command after the original end; `ProviderDriver.resume_lifetime` is its step. The outgoing suite digest is recorded in `historical-suite-rules.json`. No vocabulary, declaration, catalog or `spec_version` change.
- 0.5.87: the Sail declaration states its tested values (platform facts, lifetime timer) and four gates (user selection, pause and resume, previews, network lockdown), each cited to a committed tester report from a clean checkout; no vocabulary or conformance-suite change.
- 0.5.86: the launch-state test lists Sail with the other unlaunched providers (Sail's brand, added in 0.5.85, has no `launched` until launch); the package's own test had been red since 0.5.85.
- 0.5.85: adds the hidden Sail provider (`providers/sail/`: declaration for the `default` class, brand, notes, publication `state: hidden`, and its committed tester reports); no vocabulary or conformance-suite change.
- 0.5.84: states Beam's declaration from its tester reports (`providers/beam`: processes, previews, network lockdown and the facts the reports prove). No API, vocabulary or conformance-suite change.
- 0.5.83: adds the Freestyle provider folder (`providers/freestyle`: declaration, brand, notes, hidden publication, evidence and tester reports). No API, vocabulary or conformance-suite change.
- 0.5.82: adds Beam's first declaration (`providers/beam/declaration.yaml`): it states no value (every fact `unknown`) so Cloud's go-live checks have a declaration to compare Beam's discovery with; no publication or conformance change.
- 0.5.81: keeps the traces and sample logs behind the Blaxel pause finding (`providers/blaxel/pause-20261123/`) and says in the Blaxel evidence why `pause_resume` stays unclaimed. No declaration, vocabulary or conformance-suite change.
- 0.5.80: `Provider.image_recipe_revision()`, an optional class method that returns the empty string by default: what a package adds to an image it prepares, as `[0-9a-f]{12}` derived from it, so a caller can carry it in the identity of a prepared copy (a copy made by an older recipe is another copy). A provider that does not state it behaves as before. No vocabulary or conformance-suite change.
- 0.5.79: adds the Beam brand (`providers/beam/brand.yaml` and `brand/`: one-colour mark from the site's own favicon glyph, chart colour `#3B3C41`); no declaration, publication or conformance change.
- 0.5.77: the Blaxel declaration no longer claims `pause_resume`: the calls are in the sandbox's `sandbox-api` from 0.2.78 on and the images the adapter prepares carried 0.2.74. The evidence says why and when it returns. No API, vocabulary or conformance-suite change.
- 0.5.76: publishes Boat (`providers/boat/publication.yaml`: the provider and its `default` class, `default_class: default`) under the founder records `founder-2026-11-23-boat-publish` and `founder-2026-11-23-boat-default-publish` ("also pls add boat now"), each with a content-bound receipt. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.75: the Blaxel declaration claims `pause_resume` (`keeps: files_and_memory`) on the conformance report `reports/tester-pause-resume-20261123.json`, and its evidence says that Blaxel's sandbox API has the standby and resume calls. No API, vocabulary or conformance-suite change.
- 0.5.74: `v1.waiting` renames its pause-observer module global to upper-case, keeping module-scope naming consistent. No API, vocabulary, declaration or conformance-suite change.
- 0.5.73: `v1.suite_driver` carries a module-level `too-many-lines` exemption so the single-file conformance driver keeps its one pass. No API, vocabulary, declaration or conformance-suite change.
- 0.5.72: `Provider.pause`, `Provider.resume` and `Provider.lifetime_extend` may return `None` instead of the sandbox (Provider API section 26). A provider returns nothing when it would read its record only to fill the result, so the operation costs its own call and nothing more; `get` is where a consumer reads the record. The HTTP server answers a `None` with one `get`, so the wire answer (a `Sandbox`) and the OpenAPI schema are unchanged, and a provider that returns the sandbox is unchanged. The OpenAPI description of `Sandbox.ends_at` now reads: null is not stated by this answer, read it with `get`; in `get`'s own answer null still means no lifetime. The tester observes no state from a `None`, binds a resumed sandbox by the id it named, and reads an extended deadline with `get`. No vocabulary, declaration or conformance-suite change.
- 0.5.71: the `v1.waiting` module docstring names the measuring host instead of a product, so the wheel's distributable prose stays implementation-neutral. No API, vocabulary, declaration or conformance-suite change.
- 0.5.70: `v1.idempotency`, with which a host tells a provider package that a keyed call is the key's first send (BoxRouter's Core vouches `create` and `snapshot.create`; nothing vouches `image.prepare` yet): `fresh_key(key)` (the key's owner vouches that it was never sent and is sent one at a time with one body) and `attempt(key, n)` (the resend loop numbers each send). `first_send(key)` is true only when both hold for that key and the attempt is 1; the package may then skip the requests and waits that only find or deduplicate an earlier call of the key (a listing, a lookup, a conflict scan), still writing the key on what it makes. With no host, another key or a later attempt it is false and the package keeps its safe path; `resend(key)` says the host numbered the send 2 or more. Neither crosses HTTP. The tester vouches a key's first use in a run and sends a repeat with no hint, so a package that reads it is tested on both paths. No vocabulary, declaration or conformance-suite change.
- 0.5.69: `sandbox-provider-spec test --class NAME` writes `class` into its report, as a native driver's report always did: a declaration that names its class (`class: vm`) accepts only a report of that class as evidence, so a tester report of one class could not back it. A run that pins no class writes none. No suite, declaration or vocabulary change.
- 0.5.68: the tester leaves the knobs that a test names for what it proves (`requirements.custom_images.source`, `requirements.network_lockdown.cuts_open_connections`) out of the `CreateRequest` it sends, because the request schema does not carry them. Sent as they were, over the HTTP form (the prober's route) the client's own encoding raised `WireError` for 20 shared rows. No vocabulary, declaration or conformance-suite change.
- 0.5.67: the tester's create from a prepared image names its provider (`image: {provider_artifact, provider}`), as the request schema requires. It sent the id alone, so over the HTTP form (the prober's route) every create from a prepared image failed in the client with `WireError`; in-process runs never encode the request. No vocabulary, declaration or conformance-suite change.
- 0.5.66: `v1.timing.lookup()` and `v1.timing.in_lookup()`, with which a provider package marks the requests that only find a sandbox's handle or record (the record read for an access token, a name-to-id lookup, `from_id`). A host that measures the provider's time reports them apart from the operation's own requests and still counts them; with no such host `lookup()` does nothing. No vocabulary, declaration or conformance-suite change.
- 0.5.65: `v1.connections.provider_client(...)`, the one way a provider package builds its `httpx.AsyncClient`: idle connections kept 300 s (below the 350 s at which a typical NAT drops an idle flow; the former hosted adapters' value), up to 500 idle and 1,000 open, against httpx's 5 s and 20. The package's own `base_url`, `headers`, `params`, `auth`, `timeout`, redirect and environment settings pass through, a `transport=` is used as given, and `http2=` stays off unless a package asks. `HttpProvider` uses it. No vocabulary, declaration or conformance-suite change.
- 0.5.64: `v1.waiting.pause(seconds)`, the one way a provider package waits inside a call, and `v1.waiting.observe_pauses(observer)`, with which a host wraps each pause (BoxRouter's engine records it as provider time). With no observer a pause is a plain `asyncio.sleep`. No vocabulary, declaration or conformance-suite change.
- 0.5.64: Superserve's declaration states `processes.reattach: true` and `network_lockdown.changeable: true`, proved by clean live runs of the tester on 2026-11-22 (`reports/tester-select-20261122.json`; the full baseline, core and coverage runs sit beside the package). Its 2026-11-21 tester reports are replaced by those. No claim of another provider, vocabulary or conformance-suite change.
- 0.5.64: no spec change. The E2B declaration states what a clean live run of `sps-provider-e2b` proves (name and wildcard allowlists, `open`, `switchable`, `changeable`, `hidden_secrets`, `file_links`, four `custom_images` variants, the size's disk), cites the run's reports, and drops `desktop`, root `per_command` and an unproven snapshot knob (FA-14).
- 0.5.63: `credential_fields[].required_for_managed: true` (optional, default `false`) and `CredentialField.required_for_managed`: a field that is not `required` but that a deployment running the provider on its own account must supply, such as Boat's `billing_wallet`. A consumer with its own account still leaves it out. It carries the Core adapter's `required_managed_credentials`, which a package moving in process had lost. No vocabulary, declaration or conformance-suite change.
- 0.5.62: the tester can run every call of a run through two provider objects of one account in turn (`sandbox-provider-spec test --two-instances`, `TestOptions(two_instances=True)`, `v1.two_instances.TwoInstances`). A consumer runs several API tasks and workers, so a later call on a sandbox can land on another `Provider` object than the one that made it; an adapter that keeps a per-sandbox fact in its object (a stdin offset, a token issued at create, a set of what it destroyed) passes a one-object run and fails here. A handle a call returns (a file stream, a terminal) stays with its object. Off by default; a URL target and an installed package both make the second object. No suite, declaration, vocabulary or catalog change.
- 0.5.61: `classes[].memory_totals_untrusted: true`, a second optional discovery fact (absent means what every adapter did before): the memory total a sandbox of the class reports about itself is not the memory it can use, so the caller takes no total from the sandbox (default `false`). `SandboxClass.memory_totals_untrusted`, the wire codec, the OpenAPI file and `provider-api.md` carry it. It carries the trait Cloud read by provider name from the Modal adapter's VM class. No declaration, vocabulary, catalog or conformance-suite change, and the tester does not check it. Also `CredentialField.public_prefix` and the manifest's `credential_fields[].public_prefix` (optional, a secret field only: 2 to 8 lowercase letters or digits and `_` or `-`, such as `dtn_`), how a secret's values start. A consumer checks a pasted key against it before any call and redacts what starts with it; a package that moved in process from a Core adapter had lost it. Eight packages declare theirs (modal `ak-`/`as-`, e2b `e2b_`, daytona `dtn_`, vercel `vcp_`, boxd `bxd_`, blaxel `bl_`, boat `boat_`, superserve `ss_`). No vocabulary, declaration or conformance-suite change.
- 0.5.60: fixes 0.5.58's count rule: a class that claims `{at_least: M}` meets a test's `{at_least: N}` only when N is written in the test itself (`coverage.tcp_ports.none` needs two ports); when a fixture sets N (`network_lockdown.max_allow`, `{at_least: $runner.max_allow_count}`) the claim must equal it, as before, since five entries prove only at_least 5. `tests/test_suite_rules_cache.py` expects every core test, not only the baseline ones, under a digest that covers `suite.yaml` and `coverage.yaml` together (the code changed in oi-p-superserve's evidence change).
- 0.5.59: a report written under the shared suite's digest (`suite.yaml` and `coverage.yaml` together, which is what `sandbox-provider-spec test` uses) may now hold any test of either file when `check-declarations` reads it: `evidence._source_suite_rules` took that digest to cover only the baseline rows and `coverage.yaml`, so a report that held a core test (`run.user`, `directories.list`, `previews.access.private`) failed with "absent from its source suite" and a declaration could cite no core test from a report of the current tester. A report that held only baseline and coverage rows is a subset, so reports already cited stay valid. No suite, declaration or vocabulary change.

- 0.5.58: the tester runs the coverage rows of a claimed section that no other test covers (`tcp_ports`, `desktop`, `docker`), so such a section is no longer `not_run` with an empty test list (`coverage.tcp_ports.none` runs for a class that claims TLS `none` and at least two ports). A count claim meets a test's `{at_least: N}` when it is a number or `{at_least: M}` with M of N or more (a class that claims four ports meets a test that needs two). No suite, declaration, vocabulary or catalog change.
- 0.5.57: no spec change. `test_report_subject_binds_a_report_to_the_package_and_its_discovery` skips when no provider package is installed: in the standalone checkout that the private sync tests (the package alone, no workspace providers) it raised `StopIteration`, which stopped the 0.5.56 release.
- 0.5.56: no spec change. The package's own `make check` passes again after the 0.5.48 to 0.5.55 additions: test providers are typed (mypy), `StoredArtifacts` is a nested example, the stale `NOT_IN_1_0` terminal test is gone (both operations are implemented), `runner-images.yaml` is a non-executed fixture, and the shared digests before 0.5.52 and 0.5.54 are registered in `historical-shared-digests.json`.
- 0.5.55: no spec change. `tests/test_oi_s_j.py` builds its fake link credential from parts: the private SPS sync's candidate-tree secret scan (gitleaks `generic-api-key`) refused the whole literal, which stopped the 0.5.53 release.
- 0.5.54: `custom_images.dockerfile` builds on the run's image too (the step input `dockerfile_from: $runner.prepared_oci_image`, which the runner turns into `FROM <image>` before every driver, native ones included), so a provider that builds only on its own system (Boat, Boxd: Ubuntu) runs it; it was `FROM python:3.12-slim`. Without `oci_image` the base is the pinned Alpine image. The outgoing suite digest is recorded in `historical-suite-rules.json`.
- 0.5.53: no spec change. Fixes what the package's own `make check` refused after the 0.5.34 to 0.5.52 additions: the tests' `Provider` subclasses take the `user` keyword and the `Cost` and `CostLine` replaces are typed; pylint's module-length limit is raised to 1200 for the server and wire codecs and one lambda assignment is allowed; a code fence in `spec/conformance.md` names its language; the shared digest from before 0.5.41 (SPS 0.5.41's `runner.py` skips a test the driver lists in `not_claimed`, which changes no result of a driver without it) is listed in `historical-shared-digests.json` and the SPS123 check digest test records the digest before it; and `v1/oci_layout.py` imports `httpx` only when it builds a layout, because the base install, without the `http` extra, failed on `sandbox-provider-spec installed-declaration` with `ModuleNotFoundError: httpx`. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.52: ten tester fixes and one optional fact from the L1 lanes (no `spec_version` change, no declaration, vocabulary or catalog change). (1) `ProviderDriver` implements `secret.create`, so `hidden_secrets.injected`, `hidden_secrets.header_templates` and `hidden_secrets.unreadable` run instead of stopping at `driver_unimplemented`: SPS 1.0 has no secret object, so the step keeps the value (and the hosts and header templates it was made with) in memory, and the `create` that names it as `secret` sends it as a write-only `secrets` entry whose hosts and header templates are the request's `hidden_secrets` ones, else the secret's own; the sandbox gets the placeholder in `SPS_SECRET_PLACEHOLDER`. Nothing is created at the provider by the step, so it has nothing to delete. (2) The prepared-image tests (`images.v1.prepare_oci`, `idempotent_prepare`, `get_and_list`, `cost`) prepare the run's `oci_image` and look for its `image_marker` when both are given, as the `custom_images` rows do, and otherwise the pinned Alpine image as before (new derived names `prepared_oci_image` and `prepared_oci_marker`; an `oci_image` without its `image_marker` leaves `images.v1.prepare_oci` `not_run` with `fixture_missing` instead of checking the wrong marker). `images.v1.prepare_dockerfile_context` builds `FROM` that same image (new step input `dockerfile_from`, which the 1.0 driver puts before the test's lines). `custom_images.dockerfile`, which native drivers share, still builds on `python:3.12-slim`. (3) New `conformance/fixtures/runner-images.yaml`: one public, digest-pinned Ubuntu image (`oci_image`, `image_marker`) that every run may pass with `--fixtures`, so a provider whose machines are Ubuntu-only proves prepared images and `custom_images.oci`, and every lane prepares the same image. (4) `v1/wire.py` decodes `outcome` for `invalid_request` as it does for a provider fault: a streamed upload whose size differs from the declared one answers `invalid_request` with outcome `unknown`, and `HttpProvider` turned it into `failed`, so a caller took a write that may have landed as not landed. (5) `contract.lifetime_ends` asks for the new fixture `lifetime_ends_seconds` (default 60, so nothing changes) and waits that long (derived `lifetime_ends_wait_ms`), so a provider whose shortest lifetime is above 60 seconds (Blaxel: 300) runs it instead of reporting `unsupported`. (6) `custom_images.oci` runs its two commands with `sh_script` as well as `bash_script` (the 1.0 driver prefers `sh_script`; a native driver keeps `bash_script`), so a plain Alpine OCI image without bash passes. (7) `coverage.custom_images.prepare.size` compares a prepared image's `resources` (`cpu`, `memory_mib`, `disk_mib`) with the new derived value `larger_size_value` (the `larger_size` fixture under those names) instead of with `larger_size` itself, whose `cpu_min` and `memory_min_mib` could never equal it, so only `null` matched. (8) An explicit `--test` selection treats a `coverage.<section>.<name>` row as a row of its section, so `coverage.custom_images.runs_entrypoint.false` stays out when every variant claims `runs_entrypoint: true` (it ran and reported `differs`, as `previews.revocable.false` once did). (9) New optional resource fact `default_region` (declaration schema, catalog, vocabulary, so also `classes[].resources.default_region` in discovery): the region a create that pins none lands in. It is one of `regions`: the declaration check refuses one that is not, and `contract.discovery_valid` is false for a class whose discovery lists regions without it. It can differ per account (an account's own discovery states its own; a static declaration states a new account's), a caller checks only that it is one of that discovery's regions, and a placement the caller configured for its route wins when set. No request matching reads it. (10) `images.v1.prepare_dockerfile_context` proves `custom_images.source: dockerfile`, so it runs only for a class that claims a dockerfile source (it reported `unsupported` for one that lists `image.prepare` but builds no Dockerfile), and an explicit `--test` selection now honours the gate that a test proves even when the test's own section (`images`) is not a gate. (11) `within` judges `default_region`, `default_size`, `default_user` and `default_cwd` against their own discovery instead of the static one: `default_region` must be one of that discovery's `regions` and `default_size` one of its `sizes` (a listed `[low, high]` range holds it), so an account whose default differs from the static discovery's is still within it. The endpoint inventory (`fixtures/endpoints/inventory.md`) no longer lists `deny_wins_*`, `http_rules_*` and `egress_harness*` as runner fixtures: the tester does not accept them and neither suite reads them (they are inputs of coverage requests), and says so. The outgoing suite digest is recorded in `historical-suite-rules.json`.
- 0.5.51: a provider may state no prices, and an account cost may state usage. `contract.discovery_valid` no longer requires every class to state prices (its title no longer says "prices every class"; no spec rule backed that check, and the schema never set a minimum): an empty `prices` list states no prices, which is not a price of zero, and `provider-api/cost-priced-from-discovery` applies only where discovery states prices. `AccountCost.source` gains `usage`, with the line shape that a sandbox `Cost` has had since 0.5.38 (an `item`, a `quantity` and a `unit` from the provider's own records, a null `amount_usd` and a null `total_usd`), so a provider whose account usage is quantities keeps no copy of its prices. `provider-api.md`, the OpenAPI schema (`AccountCost`, `SandboxClass.prices`) and the implementer guide follow. `reported` and `calculated` account costs stay valid. The core suite changes by one check, so the outgoing core and coverage suite digests are recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.50: adds two optional parts to SPS 1.0 itself (no `spec_version` change), claimed by gate knobs that discovery already carries, so every existing adapter is unchanged. `network.update` (`PUT /v1/sandboxes/{sandbox_id}/network`, body `{policy, allow, deny}` as in the `network_lockdown` requirement of `create`; `Provider.network_update`) replaces a running sandbox's policy; a class whose `network_lockdown` variant states `switchable: true` or `changeable: true` implements it (rule `provider-api/network-update`, section 25). Terminal reattach: `terminal.open` takes an optional caller-chosen `id` (`TerminalRequest.id`, `a-z 0-9 -`, 8 to 63 characters) that only a class claiming `terminal` with `reattach: true` accepts; such a terminal keeps running when its connection closes (`provider-api/terminal-close-ends` now speaks of a terminal opened without an `id`), `terminal.reattach` (`POST .../terminals/{id}/link`, `Provider.terminal_reattach`) returns a link to it (rule `provider-api/terminal-reattach`) and `terminal.end` (`DELETE .../terminals/{id}`, `Provider.terminal_end`) ends it (rule `provider-api/terminal-end`). The tester claims both by the knobs (`OPERATION_CLAIMS` gains `network.update`, `terminal.disconnect`, `terminal.reattach` and `terminal.end`), the 1.0 driver implements them, so `coverage.network_lockdown.switchable.true`, `coverage.network_lockdown.changeable.true` and `coverage.terminal.reattach` (and the new `coverage.terminal.end`) run on 1.0 and prove the knobs `switchable`, `changeable` and `reattach`. The OpenAPI file and its examples, the Python types, wire, `HttpProvider` and reference server, `provider-api.md` sections 16 and 25 and the implementer guide follow. The outgoing suite digest is recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.49: the account's stored-artifacts quota gets its place in SPS 1.0 (no `spec_version` change; FA-3). A quota is an account's, so it is not a discovery limit: `account.capacity` gains the optional `stored_artifacts` (`StoredArtifacts`: `used` and `limit`, the prepared images and snapshots, counted together, that the account holds and may hold; each null when not reported; absent reads as unreported, so an adapter written before it keeps working), and discovery's `limits` gains the display-only `stored_artifacts_documented`, the figure that the provider documents for its default plan, which a consumer never enforces, never evicts on and never treats as a ceiling. The new rule `provider-api/stored-artifacts` (`provider-api.md` section 23) says that a provider states it only from its own API's answer for the account, that `used` is at least the count that `image.list` and `snapshot.list` return and at most `limit`; the new test `contract.stored_artifacts` checks it and is `unsupported` where `account.capacity` reports none. The OpenAPI file (`StoredArtifacts`, the two properties), the Python types and wire codecs follow. The outgoing suite digest is recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.43: adds three optional parts around discovery to SPS 1.0 itself (no `spec_version` change), so that Cloud reads a package's facts from its code and a report is bound to what it tested. (1) Class views (FA-1): `SandboxClass.claims(gate)` (the variants a class claims for a gate, empty when unclaimed), `.lists(*operations)` and `.timer()` (a `LifetimeTimerView`: `enforced_by`, `counts_paused_time`, `at_end` as a tuple; None for a value the spec does not define), pure and without I/O, so that every reader of a class's plain-mapping fields reads them one way. (2) Static discovery (FA-2): the optional classmethod `Provider.static_discovery()` returns a `Discovery` with no I/O and no credentials, the ceiling that every account's `discovery()` stays within (rule `provider-api/discovery-within-static`, `provider-api.md` section 24); `within(discovery, ceiling)` returns the paths that step outside it and is the one narrowing rule; `installed()` is the one resolver of the `sandbox_provider_spec.providers` entry-point group; the new test `contract.discovery_within_static` runs for a provider that states the classmethod and is `unsupported` for one that does not. (3) Report subject (FA-8): every report records `subject` (`package` and `version` of the distribution that holds the provider, `package_digest`, a digest of that package's files, and `discovery_digest` of the static discovery where the classmethod exists, else of the live one; `v1.package_digest`, `v1.discovery_digest` and `v1.report_subject` compute them), and `sandbox-provider-spec test --reports-dir DIR` also writes the report as `DIR/tester-<class>-<suite>.json` (`baseline` for `--test baseline.`, `coverage` for `--test coverage.`, `core` for no `--test`; one class, never `--quick`). The outgoing suite digest is recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.48: two tester fixes found by the Daytona port (no `spec_version` change, no declaration, vocabulary or catalog change). (1) A private link whose `link` credential travels in the host or the path (Daytona's signed URL is `https://3000-<token>.<proxy>`) has no query or fragment to strip, so the control `unauthorized_url` equalled the link and was served; the 1.0 driver now spoils the longest run of 16 or more letters and digits in the host or path, and a provider that refuses the spoiled URL passes `previews.access.private` and `previews.credential.link`. (2) A preview test that proves no knob (`previews.credential_scope`) is selected only when a claimed variant offers the `access` and `credential` that its own create step asks for, so a class that claims only the `link` credential no longer gets that header-credential test reported `unsupported`, which turned its `previews` section line `unsupported`.
- 0.5.47: adds three optional parts around discovery to SPS 1.0 itself (no `spec_version` change), so that Cloud reads a package's facts from its code and a report is bound to what it tested. (1) Class views (FA-1): `SandboxClass.claims(gate)` (the variants a class claims for a gate, empty when unclaimed), `.lists(*operations)`, `.labels_kept_by("image" | "snapshot")` and `.timer()` (a `LifetimeTimerView`: `enforced_by`, `counts_paused_time`, `at_end` as a tuple; None for a value the spec does not define), pure and without I/O, so that every reader of a class's plain-mapping fields reads them one way. (2) Static discovery (FA-2): the optional classmethod `Provider.static_discovery()` returns a `Discovery` with no I/O and no credentials, the ceiling that every account's `discovery()` stays within (rule `provider-api/discovery-within-static`, `provider-api.md` section 24); `within(discovery, ceiling)` returns the paths that step outside it and is the one narrowing rule; `installed()` is the one resolver of the `sandbox_provider_spec.providers` entry-point group; the new test `contract.discovery_within_static` runs for a provider that states the classmethod and is `unsupported` for one that does not. (3) Report subject (FA-8): every report records `subject` (`package` and `version` of the distribution that holds the provider, `package_digest`, a digest of that package's files, and `discovery_digest` of the static discovery where the classmethod exists, else of the live one; `v1.package_digest`, `v1.discovery_digest` and `v1.report_subject` compute them), and `sandbox-provider-spec test --reports-dir DIR` also writes the report as `DIR/tester-<class>-<suite>.json` (`baseline` for `--test baseline.`, `coverage` for `--test coverage.`, `core` for no `--test`; one class, never `--quick`). The outgoing suite digest is recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.46: adds three optional parts around discovery to SPS 1.0 itself (no `spec_version` change), so that Cloud reads a package's facts from its code and a report is bound to what it tested. (1) Class views (FA-1): `SandboxClass.claims(gate)` (the variants a class claims for a gate, empty when unclaimed), `.lists(*operations)` and `.timer()` (a `LifetimeTimerView`: `enforced_by`, `counts_paused_time`, `at_end` as a tuple; None for a value the spec does not define), pure and without I/O, so that every reader of a class's plain-mapping fields reads them one way. (2) Static discovery (FA-2): the optional classmethod `Provider.static_discovery()` returns a `Discovery` with no I/O and no credentials, the ceiling that every account's `discovery()` stays within (rule `provider-api/discovery-within-static`, `provider-api.md` section 24); `within(discovery, ceiling)` returns the paths that step outside it and is the one narrowing rule; `installed()` is the one resolver of the `sandbox_provider_spec.providers` entry-point group; the new test `contract.discovery_within_static` runs for a provider that states the classmethod and is `unsupported` for one that does not. (3) Report subject (FA-8): every report records `subject` (`package` and `version` of the distribution that holds the provider, `package_digest`, a digest of that package's files, and `discovery_digest` of the static discovery where the classmethod exists, else of the live one; `v1.package_digest`, `v1.discovery_digest` and `v1.report_subject` compute them), and `sandbox-provider-spec test --reports-dir DIR` also writes the report as `DIR/tester-<class>-<suite>.json` (`baseline` for `--test baseline.`, `coverage` for `--test coverage.`, `core` for no `--test`; one class, never `--quick`). The outgoing suite digest is recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.46: adds one optional per-class part to SPS 1.0 itself (no `spec_version` change): a class may state `image_delete_in_use: "accepted" | "conflict"` (default `accepted`, so every existing adapter is unchanged). `conflict` says that the provider cannot remove an image that a sandbox still runs from: `image.delete` **MAY** answer `conflict` while a sandbox made from the image is running or paused, **MUST** then change nothing, and **MUST** accept the delete once no such sandbox remains (the new rule `provider-api/image-delete-in-use`; the statement is the same on every class that lists `image.prepare`). Tester: for such a provider each test destroys the sandboxes it made before it deletes the image, and checks everything else. `SandboxClass.image_delete_in_use`, the wire, the OpenAPI file and `ImageDeleteInUse` carry it. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.45: adds three optional per-class parts to SPS 1.0 itself (no `spec_version` change): a class may state `image_labels_kept_by` and `snapshot_labels_kept_by`, each `"provider" | "router"` (default `provider`, so every existing adapter is unchanged), in discovery. `router` says that the provider has nowhere to keep the labels of its prepared images (or snapshots), so the caller, the router, keeps them and its own idempotency records; the provider **MUST** still accept `labels` and count them in the request for the idempotency rules, **MAY** return `{}` as the labels of `get` and `list`, **MAY** ignore the `label` filter, and for snapshots **MAY** answer `snapshot.list` only with a `sandbox_id` (the new rules `provider-api/image-labels-router-kept` and `provider-api/snapshot-labels-router-kept`, section 19 and the snapshot section). The statement is the same on every class of the provider and a caller treats the provider as router-keeping when any class states it. Tester: for a router-kept kind it leaves out the label assertions (`labels` expected back from `image.state` and `snapshot.get`, a snapshot list by labels alone) and checks everything else; the driver lists a kind's run records without the label filter, among the ids it made, and its leftover sweep of that kind is left to each record's own release. A class may also state `snapshot_cost: "offered" | "unavailable"` (default `offered`): `unavailable` says that the provider has no record from which to state a snapshot's cost, so `snapshot.cost` answers `unsupported` while `cost` for sandboxes stays offered (the new rule `provider-api/snapshot-cost-unavailable`); the tester leaves out `snapshots.v1.cost` for it and `snapshot.cost` reports `unsupported`. `SandboxClass.image_labels_kept_by`, `SandboxClass.snapshot_labels_kept_by`, `SandboxClass.snapshot_cost`, the wire, the OpenAPI file, `LabelKeeper` and `SnapshotCostMode` carry them. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.44: adds one optional discovery fact to SPS 1.0 itself (no `spec_version` change; absent it means what every adapter did before): `classes[].ordered_sessions: true` says that a command and a `pause`, `resume` or `stop` on one sandbox of the class must not overlap, so the caller orders them (default `false`). `SandboxClass.ordered_sessions`, the wire codec, the OpenAPI file, `provider-api.md` and the template README carry it. It carries the session fence that Cloud read by provider name from the Vercel adapter. No declaration, vocabulary, catalog or conformance-suite change, and the tester does not check it.
- 0.5.43: ten tester follow-ups from the port lanes (no `spec_version` change, no declaration, vocabulary or catalog change). (1) The `section user_selection` summary line counts `run.user`, `files.write.user` and `process.start.user` (it read `not_run` although all three passed, because it only counted tests named `user_selection.`). (2) The user setup of those tests, of `coverage.guest_user.selectable` and of the file-link user check uses `adduser` where the image has no `useradd` (Alpine). (3) The 1.0 driver's `preview.link` returns `unauthorized_url` for a private link (the URL for a `header` credential; the URL without its query and fragment for a `link` credential), so the private-preview tests can probe it. (4) `probe.http` follows a credential link's cookie bootstrap (a cookie-setting redirect within the same origin, up to three times, only when the request carries headers or a query). (5) `network_lockdown.deny_all` and `network_lockdown.root_cannot_lift` need `allowed_ip_url` to be plain HTTP on a literal IPv4 address that answers 2xx without a redirect, and refuse anything else with `proof_fixture_invalid`; `spec/conformance.md` says so. (6) `snapshots.v1.get_and_list` asks for, and compares, the `keeps` that the class's `snapshots` variants declare (`$runner.snapshot_keeps`, set per class; `files_only` unless the class lists only another value), so a provider that keeps memory is not asked for `files_only`. (7) A guest TLS handshake that the peer ends before any certificate (EOF) is a refused connection, a block, not `network_tls_observation_ambiguous`; a certificate that fails to verify stays ambiguous. (8) `contract.lifetime_ends` is left out per class: the class that runs the test is the one whose `lifetime_enforced_by` is read (it was only ever the class named `default`, so `--class vm` ran it for a `router` class). (9) A claim with a count, such as `max_allow: {at_least: 32}`, now meets the test's `{at_least: $runner.max_allow_count}`: the tester reads `$runner.*` in a test's proves from the run's fixtures (and the values it derives) before it compares, so `network_lockdown.max_allow` is selected once its fixtures name the count. (10) A test that proves several knobs of one section needs one claimed variant that has all of them, and a preview test also needs the access level its sandbox asks for, so `previews.revocable.false` (a private link) no longer runs for a class that claims revocable `false` on public and `true` on private. The new optional fixture `snapshot_keeps` pins what (6) uses. The outgoing suite digest is recorded in `historical-suite-rules.json`, and four adapter reports' `network_lockdown` check digests (boxd, e2b, modal, superserve), which the guest-probe change (7) moved without changing a result, are quarantined in `tests/test_active_report_check_digests.py` until those adapters are deleted.
- 0.5.42: five tester gaps that stopped port lanes from claiming sections (no `spec_version` change, no declaration, vocabulary or catalog change). (1) `images.v1.prepare_oci` checks the prepared image with `sh -c` (new step input `sh_script`; `bash_script` stays for every other test), so a plain OCI image without `bash` passes. (2) `sandbox-provider-spec test` takes runner fixtures: `--fixture NAME=VALUE` (repeatable; a JSON value or text; `env:VAR` reads an environment variable, so a secret is never printed) and `--fixtures FILE` (a YAML or JSON map, `env:VAR` at any depth); a test whose fixture is supplied runs, one whose fixture is missing stays `not_run` (`fixture_missing`). `test --help` and `spec/conformance.md` list every fixture name with one sentence (the new `fixtures.py`, with a test that the page and the suites agree); an unknown name, `reachable_url`, `run_nonce` and a name the run derives are refused before anything runs. (3) `resume` returns the sandbox resource, as `create` does, so `pause_resume.files_and_memory` can bind it with `as:` and use it (it failed with "operation requires a resource binding"). (4) `processes.reattach.true` runs: SPS 1.0 has no disconnect, so `process.disconnect` is a no-op and `process.reattach` opens a fresh client to the same provider (`TestOptions.new_client`; the `test` command passes one) and reads `process.output` of the existing process from the start. (5) The tester creates each test's sandboxes in a class that claims what the test proves, not always `default`: the first class in discovery order whose gates, knob values or operations the test needs (a test that claims nothing, such as the baseline, runs on `default`, else the first class); `--class NAME` pins every test to one class and to what that class claims, and an unknown name is refused with the class names. The report labels each test with its `class` (new optional property of a test in `report-schema.json`) and the summary prints `class <name> <status>` when more than one class ran or one was pinned. `provider-api/error-failed-step` leaves `untested.yaml` (`check-rules` flagged it as both tested and waived: `tests/v1/test_image_facts.py` tests it). The process steps move to `v1/suite_driver_processes.py` to keep `v1/suite_driver.py` under the module-length limit. The outgoing suite digest is recorded in `historical-suite-rules.json`.
- 0.5.41: adds one optional part to SPS 1.0 itself (no `spec_version` change): a class may state `lifetime_enforced_by: "provider" | "router"` in discovery (default `provider`, so every existing adapter is unchanged). `provider` keeps the rule `provider-api/lifetime-enforced`. `router` says that the caller (the router) ends the class's sandboxes through its bounded lease and sweeper, as the `lifetime_timer` declaration's `enforced_by: router` already says; the provider **MUST** still honour `destroy` (the new rule `provider-api/lifetime-router-enforced`). The tester runs `contract.lifetime_ends` only for a `provider` class and reports it as `not_claimed` (in the JSON report a `not_run` with a reason that begins `not_claimed:`, which counts for neither a section nor the run) for a `router` class. `SandboxClass.lifetime_enforced_by`, the wire, the OpenAPI file and the template README carry it. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.40: adds two optional operations to the 1.0 provider API, still 1.0 and still optional, each claimed on its own in `classes[].operations`. `cost.capture` (`POST /v1/sandboxes/{sandbox_id}/cost/capture`, with an `Idempotency-Key`; `Provider.cost_capture`) fixes a sandbox's cost before it is destroyed and returns a `Cost`, for a provider whose usage records go with the sandbox; after it the sandbox allows only `get`, a repeated capture (the same figures) and `destroy`, and a class that lists it is exempt from `provider-api/cost-retained`. `account.capacity` (`GET /v1/account/capacity`; `Provider.account_capacity`) returns `AccountCapacity`: `as_of`, `starts` (a list of `StartWindow`: `window_seconds`, `used`, `limit`, `remaining`), `can_start`, `paid_overage_enabled`, `concurrency` (`active`, `limit`) and `prepaid` (`balance_usd`, `past_due`); a null field means unknown. The OpenAPI file (the `operations` list takes the two alone and the four directory operations together) and its examples, the Python types and wire codecs, the reference server and `HttpProvider`, `provider-api.md` sections 10 and 23 (`provider-api/cost-capture` and `provider-api/account-capacity`, both waived in `untested.yaml`) and the implementer guide follow. A run of the tester leaves `contract.cost_final` out for a provider whose class lists `cost.capture`. Lifecycle webhooks (S20) are not part of this change. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.39: adds five optional parts around prepared images to SPS 1.0 itself (no `spec_version` change). Image facts (S13): an OCI source's `config` gains `init`, `user_name` and `home`, and a Dockerfile source gains `base` (`{oci, digest, config}` of its single `FROM`), so a provider reaches no registry to read them. OCI layout (S14): a class that lists `image.prepare.oci_layout` receives every OCI source as an OCI image-layout tar in the part `context` (an OCI source without one is `invalid_request` with `field` `context`), bounded by the new `limits.image_layout_bytes`, which a provider that lists it must state; the tester builds the layout from the image's registry and sends it. Image bindings (S15): `classes[].image_binds`, a list of `cpu_min`, `memory_min_mib`, `disk_min_mib`, `region` and `kernel`, present only with `image.prepare`; `ImageResources` gains `region` and `kernel`. Image cost (S16): `GET /v1/images/{image_id}/cost` (`image_cost`, with the optional `created_at` hint), claimed by listing `image.cost` and needing `limits.cost_final_within_seconds`; `Cost.sandbox_id` is absent and `Cost.image_id` set for an image, and the new test `images.v1.cost` runs only for a class that lists it. Error fields (S17): `Error` gains optional `failed_step` (1-based Dockerfile instruction whose own command failed) and `field` (the request field at fault); `SpsError` carries both and they travel in `PreparedImage.error`. The new rules are `provider-api/image-facts`, `image-oci-layout`, `image-cost`, `error-failed-step` and `error-field`. The outgoing suite digest is recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.38: a cost may state usage instead of money. `Cost.source` gains `usage`: each line has an `item`, a `quantity` and a `unit` from the provider's own records and a null `amount_usd`, and `total_usd` is null; whoever bills from the cost prices the quantities, so a provider keeps no copy of its prices in its adapter (discovery's `prices` stay the published list prices). `calculated` and `reported` are unchanged and stay valid. `CostLine.amount_usd` may be `None` (the OpenAPI `CostLine.amount_usd` and the wire codecs follow), `provider-api/cost-lines` says what a `usage` line and cost hold, and `contract.cost_final` accepts a `usage` cost (null total, null amounts, a quantity and unit on every line) and refuses one with an amount or a total. The template adapter's `cost` and `snapshot_cost` report `usage`, and `PRICE_CPU`, `PRICE_MEM` and `PRICE_SNAPSHOT` are gone from it: discovery states the list prices as data. The `image.prepare` rule (`provider-api/image-prepare`) also says that any OCI image or Dockerfile is made runnable and none is treated differently by its name, so BoxRouter's own standard image is an ordinary request. No suite, declaration, vocabulary or catalog change.
- 0.5.37: adds four optional parts to the 1.0 provider API, with no `spec_version` change: write-only `secrets` on `create` (`Secret`: `placeholder`, `value`, `hosts`, `headers`; accepted only when the request names `hidden_secrets`; the reference server and client cut every secret value out of validation errors, and the value is left out of `repr`); `times` on `Sandbox` (`ProviderTime`: `kind`, `at`, `source`; `get` returns them, `list` may omit them); the operation `account.cost` (`GET /v1/cost?start=&end=`, operation id `account_cost`, `Provider.account_cost(start, end)`, result `AccountCost`), which a provider offers by stating `limits.account_cost_window_seconds`; and the query parameter `created_at` on `cost` (`Provider.cost(sandbox_id, *, created_at=None)`), a lookup hint that the reference server passes to the provider only when the caller sent it, so an adapter written before it keeps working. The template adapter's `cost` takes and ignores the hint. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.36: adds preview access and revocation and label updates to 1.0 as optional parts. `preview.link` takes an optional `access` (`public` or `private`) and `lifetime_seconds` and its result gains `id`, `access` and `credential` (`link` or `header`); the new `preview.revoke` (`DELETE /v1/sandboxes/{sandbox_id}/previews/{preview_id}`, operation id `preview_revoke`) is claimed by the existing `previews` knob `revocable` and treats an id that is already gone as success; the new `labels.update` (`PATCH /v1/sandboxes/{sandbox_id}/labels`, operation id `labels_update`) sets the labels it is given, removes those given as `""`, and is listed in `classes[].operations` apart from the four directory operations (`provider-api.md` sections 20 and 21, rules `provider-api/preview-*` and `provider-api/labels-update*`). The Python `Provider` gains `preview_revoke` and `labels_update` and `preview_link(..., access=, lifetime_seconds=)`; the served route passes the two new arguments only when a caller sets them, so a provider with the short signature keeps working; the reference server and `HttpProvider` follow. Tester: the driver now sends `access` and `lifetime_seconds` and implements `preview.revoke` (the `previews.revocable.*` tests that were `unsupported` on 1.0 run for a class that claims `revocable`), and the new `labels.update` test runs for a class that lists the operation. The outgoing suite digest is recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.35: adds prepared images to SPS 1.0 itself as an optional section (no `spec_version` change). A provider lists `image.prepare`, `image.get`, `image.list` and `image.delete` in `classes[].operations` (all four or none, as for the directory operations) and claims `custom_images` knob `prepared`: `POST /v1/images` (`Idempotency-Key`, `multipart/form-data`: the JSON part `request`, then for a Dockerfile source the optional tar part `context`, which the reference server reads as a stream and never holds in memory), `GET /v1/images`, `GET` and `DELETE /v1/images/{image_id}`. The `request` has a `source` (`{oci, digest, config}`, `{private_oci, digest, config, credentials}` with write-only credentials, or `{dockerfile}`), optional `resources` and `labels`; the caller resolves `digest` and `config`, so the provider reaches no registry. The result is a `PreparedImage` (`id`, `state` `preparing`, `ready` or `failed`, `error`, `resources`, `stored_bytes`, `labels`, `created_at`; named so that it does not clash with discovery's `Image`), and `create` with `image: {"provider_artifact": "<id>"}` starts from a ready one. `limits.image_context_bytes` (at least 512 MiB) is the largest context. Python: `Provider.image_prepare(request, *, context=None, context_size=None, idempotency_key)`, `image_get`, `image_list` and `image_delete`, the types `ImageRequest`, `ImageConfig`, `ImageResources`, `OciSource`, `PrivateOciSource`, `DockerfileSource`, `RegistryCredentials`, `PreparedImage`, `ImagePage` and `ImageDeleteResult`, `HttpProvider` (which streams the context) and the reference server (the new `v1/multipart.py` and `v1/image_upload.py`). `provider-api.md` section 19 states six rules (`provider-api/image-prepare`, `image-context`, `image-idempotent`, `image-list`, `image-create` and `image-delete`). The `operations` list now holds two groups, each whole or not at all. The shared suite gains four `images.v1.` tests (prepare an OCI image, prepare a Dockerfile with a context file, idempotent prepare, get and list), run through the new `image.list`, `image.delete_again` and the `image.prepare`, `image.state` and `image.delete` steps of `ProviderDriver`, which now also serve the existing `custom_images` coverage rows; the tester's new `images` section runs when the four operations are claimed, and a run deletes the images it made. The outgoing suite digest is recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.34: adds two optional parts to SPS 1.0 itself (no `spec_version` change), for providers that can run commands as a named user and return exact output bytes. Run as a named user: `RunRequest.user` and `ProcessStartRequest.user` (a string or null; null is the class's default user), and a `user` query parameter on `files.write` (`files_write(..., user=None)`), claimed with `user_selection` knobs `commands`, `process_start` and `files_write`; a user the sandbox does not have is `not_found`, an unclaimed knob is `unsupported`, a written file is owned by that user. Exact output bytes: `RunRequest.output` (`text` default, or `base64`); with `base64` the `RunResult` carries `stdout_base64` and `stderr_base64` (and `stdout` and `stderr` are empty), claimed by listing `run.base64` in `classes[].operations`, which now also accepts it beside the four directory operations (those stay all four or none; the new rule `provider-api/run-base64`). The OpenAPI file, Python types, wire codecs, `Provider`, the HTTP client and server and the implementer docs follow; the server passes `user` to `files_write` only when the caller named one, so an existing adapter keeps working. Tester: the new tests `run.user`, `files.write.user`, `process.start.user` and `run.base64` run only when the claim is made (the driver now sends the user and the output form instead of refusing them). The outgoing suite digests are recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.33: records the suite digest the Blaxel `idle_shutdown.on_idle.paused` report (`providers/blaxel/reports/native-idle-standby-20261120.json`) ran under. The 0.5.32 suite change did not record that outgoing digest, so the installed-support check stopped recognizing the committed report. The entry carries the verified suite bytes' test ids and rules. No declaration, vocabulary, catalog or suite change.
- 0.5.32: fixes what four provider personas found. Guide and template: every command of Get Started runs word for word from a fresh public clone (start the template's Example Cloud, pass the `endpoint` credential, run the tester; the native path shows the `sps1.` token for several credential fields), the template README names no private path and no `--locked`, one sentence says that the contract is SPS 1.0 and the package version numbers the tools, the guide says that a full run waits up to `cost_final_within_seconds`, and a `calculated` fee line's quantity and unit have an example (`"1"`, `"each"`). Tester: an operation that no selected test exercised prints `not_run`, not `passed` (`--quick`, `--test`); an unreachable provider or a refused credential is one plain line, not a traceback; a failed reachability probe suggests `--reachable-url`; a failed `run` step's report holds its command and the first 1 KiB of its stderr; `contract.cost_final` checks that a `calculated` line's amount is its quantity times the discovery price for its item and unit, to the decimal places that the amount states (the new rule `provider-api/cost-priced-from-discovery`; `cost-list-price` stays waived for what no test can see); the new `contract.lifetime_ends` creates a sandbox with a 60-second lifetime and checks that it is destroyed within 30 seconds after, in the default full run and not under `--quick`. Spec wording only: `as_of` is the time up to which the figures count usage and may be earlier than the read; discovery prices are list prices that a plan or discount never changes; a line's `start` and `end` may be a billing period that contains the usage. The README's `match` example names no provider company. `publication-approvals.json` (BoxRouter's dated publication decisions) is no longer published in the public repository. No declaration, vocabulary or catalog change; the outgoing suite digest is recorded in `historical-suite-rules.json`.
- 0.5.31: publishes Boxd (`providers/boxd/publication.yaml`: the provider and its `default` class, `default_class: default`) under the founder records `founder-2026-11-20-boxd-publish` and `founder-2026-11-20-boxd-default-publish` ("Make Boxd public"), each with a content-bound receipt. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.30: wires the two advertised coverage rows that had no dispatch — `fixture.address_families` and `fixture.guest_reserved_tcp_ports` — into the shared conformance runner, so a coverage run executes them instead of reporting `not_run`. No declaration, vocabulary, catalog or conformance-suite change, and no check digest moves.
- 0.5.29: publishes Modal's `vm` class (`providers/modal/publication.yaml`, `classes.vm.state: published`) under the founder record `founder-2026-11-20-modal-vm-publish`, with a content-bound receipt: benchmarks run and publish Modal on its VM class, labelled Modal VM. The provider state, its `default` class and their receipts are unchanged. No declaration, vocabulary, catalog or conformance-suite change.
- 0.5.28: shares the v1 request validator and exact image/provider encoders, folds duplicate coverage-probe checks, and removes redundant tester exception branches. No declaration, vocabulary, catalog, or conformance-suite change; request and response behavior and operation digests are unchanged.
- 0.5.27: removes four definitions that nothing calls: `http_binding_validation.key_disposition`, `GateAsk.names_a_value`, `drivers/vercel._cidrs` (its bare-IPv4 test now goes through `_policy`) and `BlaxelDriver.image_create` with Vercel's unused `image.create` unsupported entry; no suite step issues `image.create`. No declaration, vocabulary, catalog or conformance-suite change, and no check digest moves.
- 0.5.25: `spec/README.md` no longer says that no public release has been cut; it links the releases page. No declaration, vocabulary, catalog or suite change.
- 0.5.23: Blaxel declares `idle_shutdown` with `on_idle: paused` again: its sandbox stands by on its own after about 15 s without a connection, keeping memory, and the next request wakes it. The claim was withdrawn on 2026-10-21 for lack of current evidence; it now cites a fresh native report (`providers/blaxel/reports/native-idle-standby-20261120.json`), and the declaration is re-dated to 2026-11-20. No vocabulary, catalog or conformance-suite change.
- 0.5.22: rewrites the README so that it says plainly what SPS is and what it gives providers and tools, defines baseline, gate, knob, declaration, request and matching where they first appear, and adds a banner that invites issues, capability proposals and new providers. The checked examples and transcripts are unchanged. No declaration, vocabulary, catalog or suite change.
- 0.5.21: fixes the `cost` example in `docs/implement.md` and `examples/Cost.json` (one final cost whose quantities and amounts agree with the discovery prices), and a free sandbox now returns one line with the amount `"0"`, as a free snapshot does (the OpenAPI `Cost.lines` no longer allows a final cost with no lines). The guide says that the tester waits at most 7 days for `final` and says it once that stating `cost_final_within_seconds` offers `cost`, and links the rendered cost page. No declaration, vocabulary, catalog or suite change.
- 0.5.20: makes the 1.0 `cost` contract descriptive and minimal. `cost` is offered, not required: a provider offers it by stating `limits.cost_final_within_seconds` in discovery, and without that value `cost` answers `unsupported`, the tester leaves the cost tests out and prints `operation cost unsupported`, and the exit status no longer depends on cost (ten required operations; `provider-api/cost-offered`). `cost_final_within_seconds` is the provider's own statement with no ceiling; the tester waits that long (plus 30 seconds) for `final`, up to its own limit of 7 days, and reports `not_run` beyond it. `final` means that the figures will not change, so `Cost.revision`, its rule (`cost-revision`) and `contract.cost_revision` are gone, and so is "a correction can follow `final`". `as_of` is when the provider stated the figures (`cost-stated-at`); the 60-second bound, "everything before it is included", the closed-lines rule (`cost-closed-lines`) and `contract.cost_as_of` and `contract.cost_closed_lines` are gone. A line has an `item` and an `amount_usd`; `quantity` and `unit` are required when `source` is `calculated` and optional when `reported`; `start` and `end` both null is a line with no period, `start` set with `end` null is open and allowed only while `accruing`, a `final` cost has no open line, and `total_usd` is the sum of the lines (`cost-lines`; the tester now sums `reported` costs too). While `accruing` and nothing is metered yet, `total_usd` may be null and `lines` empty, and the unmetered-charge rule is gone. Amounts are the published list price before any discount; a `reported` source states those amounts and a source that states net amounts becomes `calculated`. A cost stays readable after the sandbox ends at least until it is `final` (`cost-retained`, now tested by `contract.cost_final`); the 90-day rule and the read-rate rule (`cost-read-rate`) are gone. "The sandbox ends" is defined once: `get` reports it `destroyed`, or it is gone. `DestroyResult.cost` is removed. A sandbox's cost may carry any line that the provider bills to it, including storage that outlives it, and is then `final` when that storage ends; `snapshot.cost` stays in the optional `snapshots` section (it answers `unsupported` when `cost` is not offered), and a free snapshot returns one `snapshot` line with the amount `"0"`. Tester: `stable` compares status, total and lines as a set, in any order, and a second read that finds nothing counts as stable; `final` has no open line and calculated lines have a quantity and unit; `operation cost` is `passed` only when the cost probe and the cost contract tests passed; `snapshots.v1.cost` `only_snapshot_lines` fails on no lines once the cost is `final`. The OpenAPI file and examples, the Python types (`CostLine` takes `item`, `amount_usd`, then `quantity` and `unit`; `Cost.total_usd` and `Limits.cost_final_within_seconds` may be `None`) and wire codecs, `Provider.cost` (now optional, default `unsupported`), the tester, the template adapter and Example Cloud, the adapter kit's bridges and `docs/implement.md` follow. The outgoing suite digests are recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.19: makes the 1.0 `cost` carry what a prepaid-credit system needs, and states it on one short docs page (`docs/implement.md` section "Cost", anchor `#cost`). `as_of` is the time the figures run through: everything before it is included, a line that is still open counts up to it, and while the status is `accruing` it is at most 60 seconds old (`provider-api/cost-through-time`). A line that ended by `as_of` changes only through a correction (`cost-closed-lines`). `Cost.revision` is a new required integer that starts at 1 and goes up on every correction, also after `final` (`cost-revision`). `limits.cost_final_within_seconds` is a new required discovery value, at most 604800, and the cost is `final` that many seconds after the sandbox ends (`cost-final-within`, which replaces `cost-final-retained`); the cost stays readable for 90 days instead of 7 more (`cost-retained`). Amounts are the published list price when the usage happened, before any plan, free tier, trial, credit or discount, and a charge that is not metered yet is left out, never zero (`cost-list-price`). A provider allows one read per running sandbox every 60 seconds without `rate_limited` (`cost-read-rate`). `cost-list-price`, `cost-retained` and `cost-read-rate` are waived in `untested.yaml`; the other new rules are named by `contract.cost_revision`, `contract.cost_as_of` and `contract.cost_closed_lines`, and `contract.cost_final` now waits `cost_final_within_seconds` (plus 30 seconds) instead of 120 seconds; the tester skips `contract.cost_closed_lines` under `--quick`. `snapshot.cost` follows: final within `cost_final_within_seconds` of the delete, readable 90 days. The OpenAPI file and examples, the Python types and wire codecs, the new `cost_checks.py`, the template adapter and Example Cloud (its usage answer carries `as_of` and `revision`, records are kept 90 days), the adapter kit's bridge and the implementer docs follow. The outgoing suite digests are recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.18: moves the reference server's single-use terminal-link tickets into `v1/terminal_tickets.py` and shortens docstrings in `v1/server.py` and `v1/suite_driver.py`, so those modules stay under pylint's 1000-line limit; the 15 check digests that read `v1/suite_driver.py` are the ones the 0.5.17 release already moved. The `template/README.md` count follows. No declaration, vocabulary or conformance-suite change.
- 0.5.17: adds the `terminal` section to the 1.0 provider API: the optional `terminal` section (`terminal.open`, `POST /v1/sandboxes/{id}/terminals`, then one WebSocket whose messages are in `spec/provider-api.md` section 16) joins the OpenAPI file, the `Provider` interface (`TerminalRequest`, `Terminal`, `terminal_open`), the reference server and `HttpProvider` (the `http` extra adds `websockets`), the tester and the template adapter (Example Cloud gets a terminal of its own shape). The shared suite gains eight `terminal.v1.*` tests (resize, exit status, start options, missing `cwd`, close ends the program, ordered output, single-use link, idle); the tester skips `terminal.v1.idle_kept` under `--quick`, and a `terminal.link_reuse` that has no link (the Python form) counts for neither its section nor the run. The suites before this change are recorded in `conformance/historical-suite-rules.json`, so their reports stay recognized; no existing check digest, vocabulary entry or declaration changes. `docs/implement.md` no longer defers terminals to a later release..
- 0.5.16: adds the `snapshots` section to the 1.0 provider API as an optional section: `snapshot.create`, `snapshot.get`, `snapshot.list`, `snapshot.delete` and `snapshot.cost`, and `create` with `snapshot` for a restore (`provider-api.md` section 17 with its seven `provider-api/snapshot-*` rules, `contract-1.0.md` section 10.2). It uses the existing `snapshots` gate and its knobs; the vocabulary and catalog do not change. Seven `snapshots.v1.` tests (the source outlived, completed writes, get and list, idempotent create, restore rules, deletion, cost) run for a provider that claims the gate, and the ten existing `snapshots.` tests now run through the 1.0 tester because `ProviderDriver` implements `snapshot.take`, `snapshot.restore`, `snapshot.delete`, `snapshot.delete_again`, `snapshot.retention`, `snapshot.get`, `snapshot.list`, `snapshot.create_keyed` and `snapshot.cost` (a restore has no progress handle, so `snapshot.restore_begin` and `snapshot.restore_wait` are `not_run`). An explicit `--test` selection drops the tests of a knob value that discovery does not claim. The OpenAPI file, the Python interface, the reference server and client, the tester, the template adapter over Example Cloud images and the implementer docs follow. The outgoing suite digests are recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.15: Boat's SPS reports (adapter processes, size-ceiling and user-selection, prober core and coverage) rerun live on adapter-boat 0.3.99, whose latency control creates from the standard snapshot and waits for hydrated. No claim, vocabulary or conformance-suite change.
- 0.5.14: adds the four directory operations of the 1.0 provider API (`files.list`, `files.mkdir`, `files.remove`, `files.exists`) as a provider-side fast path with no SPS gate: a provider lists all four in `classes[].operations` and they turn on when the tester passes the six `directories.` tests (`provider-api.md` section 18, `contract-1.0.md` section 10.3). `files.write` under a missing parent either creates the parents or refuses with `not_found` and creates nothing (`provider-api/files-write-parents`, tested by `contract.files_write_missing_parent`, which every provider runs). The OpenAPI file, the Python interface, the reference server and client, the tester, the template adapter and its fake backend follow. The outgoing suite digests are recorded in `historical-suite-rules.json`. No declaration, vocabulary or catalog change.
- 0.5.13: Boat's declaration is re-dated to 2026-11-19 for the rerun of all nine of its reports on adapter-boat 0.3.97 (the six that waited on Boat's `default` capacity now pass). No claim, vocabulary or conformance-suite change.
- 0.5.12: Boat's declaration is re-dated to 2026-11-18 for the rerun of its adapter-processes and prober-coverage reports on adapter-boat 0.3.96; the size-ceiling, user-selection and prober-core reruns failed on Boat's `default` capacity and keep their earlier reports. No claim, vocabulary or conformance-suite change in the declaration.
- 0.5.11: The shared-digest record for 0.5.10 names its pull request (#7983). No claim, vocabulary or conformance-suite change.
- 0.5.10: `load` parses YAML with libyaml's parser when PyYAML has it (the duplicate-key refusal is unchanged), so reading the two Core suites on a process's first create drops from about 0.8 s to 0.15 s. No claim, vocabulary or conformance-suite change.
- 0.5.9: Agent37's SPS reports (adapter defaults, network lockdown, processes and prober coverage, for the default and vm classes) rerun live on adapter-agent37 0.1.57. No claim, vocabulary or conformance-suite change.
- 0.5.8: Boxd's SPS reports (prober core, coverage, user-selection, disk-in-memory, snapshot, default and the size-ceiling copy) rerun live on adapter-boxd 0.1.123. No claim, vocabulary or conformance-suite change.
- 0.5.7: Modal's two declarations (default and vm) are re-dated to 2026-11-18 for the rerun of its reports on adapter-modal 0.4.280, which claims `custom_images` `image_defaults` in its own adds. No claim, vocabulary or conformance-suite change in the declarations.
- 0.5.6: E2B's declaration claims `custom_images` `image_defaults` on its Dockerfile variant and on its provider-artifact variant (a prepared image reaches create as an artifact), proved by `coverage.custom_images.defaults.dockerfile` in a clean live run on adapter-e2b 0.4.312, and is re-dated to 2026-11-18. No vocabulary or conformance-suite change.
- 0.5.4: Vercel's declaration is re-dated to 2026-11-18 for the rerun of its prober reports on adapter-vercel 0.5.269. No claim, vocabulary or conformance-suite change.
- 0.5.2: Daytona's container class declares `custom_images` `image_defaults` on its Dockerfile variant and on its provider-artifact variant (a prepared image reaches create as an artifact) and its prepared OCI variant, proved by `coverage.custom_images.defaults.dockerfile` and `coverage.custom_images.defaults.registry` in a clean live run on adapter-daytona 0.5.331. No vocabulary or conformance-suite change.
- 0.5.1: Rename the three image-defaults coverage rows to `coverage.custom_images.defaults.dockerfile`, `coverage.custom_images.defaults.distro_dockerfile` and `coverage.custom_images.defaults.registry`, so that no row id is a prefix of another (a `--test` names a prefix, and `prepare.registry` also ran `prepare.registry_defaults`). The coverage suite changes; the 0.5.0 suite is recorded in `conformance/historical-suite-rules.json` so its reports remain recognized. No vocabulary or rule changed.
- 0.5.58: Add the `custom_images` knob `image_defaults` (yes/no) and the rule `custom_images/image-defaults`: an ordinary image, whatever its source, runs commands and processes that name no directory or user with its own environment variables, in its working directory and as its user, with no `image_config` in the request; a provider that cannot apply one of them for an image refuses it before creating anything. Add three additive coverage rows that check it without the explicit knob: `coverage.custom_images.prepare.dockerfile_defaults` (a prepared Dockerfile on `python:3.12-slim` with `ENV`, `WORKDIR` and `USER 1001`), `coverage.custom_images.prepare.dockerfile_distro_defaults` (the same on `ubuntu:24.04`, for routes that only take the system they run) and `coverage.custom_images.prepare.registry_defaults` (the grafana image: `GF_PATHS_HOME`, `/usr/share/grafana`, uid 472). No existing check digest changes; the previous coverage suite (`sha256:4eca18f6...`) is recorded in `conformance/historical-suite-rules.json` so its reports stay recognized. No declaration changes: a provider claims `image_defaults` in its own `adds` when a clean run of these rows passes. Motivation: `image_config` is explicit-only and the hosted request cannot name it, so E2B Dockerfile ENV, Boat WORKDIR and USER, Modal USER and Boxd numeric USER were silently dropped until the 2026-11-18 image audit; no row would have caught it.
- 0.4.77: Daytona's container class declares `custom_images` `image_config` (env, workdir, user) on its prepared OCI image variant, proved by `coverage.custom_images.prepare.image_config.{env,workdir,user}` in a clean live run on adapter-daytona 0.5.325. No vocabulary or conformance-suite change.
- 0.4.64: Enforce only explicit `date` and `date-time` formats through the same stable checker in
  declaration and HTTP binding validation. Optional URI validators no longer affect SPS results.
  No vocabulary or conformance-suite change.
- 0.4.63: Agent37's VM declares `disk_in_memory: false` from its existing passing
  `coverage.facts.disk_in_memory.false` row. No vocabulary or conformance-suite change.
- 0.4.60: Boxd publication back to hidden until tonight's full run ends (founder 2026-11-16, approvals founder-2026-11-16-boxd-hide-until-run and founder-2026-11-16-boxd-default-hide-until-run); it is republished with graduation receipts from that run. No vocabulary or conformance-suite change.
- 0.4.59: Daytona's `adapter-container-user-selection.json` rerun live on adapter-daytona 0.5.317. No vocabulary or conformance-suite change.
- 0.4.57: Refresh Blaxel's size-ceiling, default coverage, disk-in-memory, and user-selection reports from the clean spec runs in certification run 43820005571. The default-core report was not adopted because its terminal cleanup failed. No vocabulary or conformance-suite change.
- 0.4.56: Boxd declares `resources.disk_in_memory: false` and named runner-user capabilities with cited evidence. No vocabulary or conformance-suite change.
- 0.4.55: Superserve's SPS reports (adapter copies of the packaged runs, adapter-defaults, size ceiling, prober core and coverage) rerun live on adapter-superserve 0.1.17; the prober core report now passes `idle_shutdown.on_idle.destroyed`. No vocabulary or conformance-suite change.
- 0.4.53: Boxd's default benchmark class is published under the 2026-11-16 founder approval. No vocabulary or conformance-suite change.
- 0.4.51: Boxd's SPS reports (default, size ceiling, prober core and coverage, snapshot) rerun live on adapter-boxd 0.1.107. No vocabulary or conformance-suite change.
- 0.4.48: Boat's five SPS reports (processes, size ceiling, user selection, prober core and coverage) rerun live on adapter-boat 0.3.87. No vocabulary or conformance-suite change.
- 0.4.40: Agent37 declares `processes` (input, cancel, reattach) from same-change core reports; its VM class declares `user_selection` (commands, files_write, process_start) from `coverage.guest_user.selectable`. No vocabulary or conformance-suite change.
- 0.4.37: Boat declares `processes` (input false, cancel, reattach) and `user_selection` (commands, files_write, process_start) with same-PR reports that certify the adapter behavior; the adapter no longer adds `processes` on its own. No vocabulary or conformance-suite change.
- 0.4.52: Modal declares certified process reattachment for its default and VM classes, and the VM class declares named-user command, file-write, and process-start support using `coverage.guest_user.selectable`. No vocabulary or conformance-suite change.
- 0.4.33: Blaxel declares `user_selection` for commands, file writes and process starts, with a clean same-PR report. No vocabulary or conformance-suite change.
- 0.4.32: Vercel declares `user_selection` (commands, files_write, process_start) with a same-PR report that certifies the adapter behavior. No vocabulary or conformance-suite change.
- 0.4.31: E2B declares `user_selection` (commands, files_write, process_start) with a same-PR report that certifies the adapter behavior. No vocabulary or conformance-suite change.
- 0.4.30: Blaxel declares `disk_in_memory: true`, proved by a clean same-change
  `coverage.facts.disk_in_memory.true` report (writing 256 MiB to the root filesystem
  raised cgroup shmem by the written amount). Blaxel's documentation states sandbox
  filesystem storage is in memory by default, sized at about half the memory
  allocation. A request naming memory and disk is matched against memory covering
  both: an Actions runner ask for 8,192 MiB of memory and 8,192 MiB of disk now
  fits the declared 6-CPU/16,384-MiB size instead of refusing `resource_mismatch`.
  No vocabulary or conformance-suite change.
- 0.4.29: Preserve a requested `size_is_ceiling` fact in the matcher output so adapter planners can honor the validated size ceiling. No vocabulary or conformance-suite change.
- 0.4.28: Preserve a requested `size_is_ceiling` fact in the matcher output so adapter planners can honor the validated size ceiling. No vocabulary or conformance-suite change.
- 0.4.26: Daytona's container class declares `user_selection` (commands, files_write, process_start), proved by `coverage.guest_user.selectable` in a same-change report. No vocabulary or conformance-suite change.
- 0.4.21: `coverage.guest_user.selectable` reads the two files it made back by running `cat` as the named user, where it read them through the file API as the default user. The file is private to the named user (mode 0600) and a provider whose file API runs as a non-root default user cannot read it; the check proves the bytes written, not that the file API is root. The knobs and rules are unchanged. The check's digest changes, so earlier reports of it need a rerun; the coverage suite this replaces is recorded in `conformance/historical-suite-rules.json`.
- 0.4.20: Prefix `guest_user.selectable` as `coverage.guest_user.selectable` so adapter evidence
  planning selects the coverage suite. Record the previous suite digest in
  `conformance/historical-suite-rules.json` so its existing reports remain recognized. No rule
  or catalog changed.
- 0.4.18: the specification is distributed from its GitHub repository only. The unused package-index
  publishing workflow, its test and the README build hook for it are removed; every install command in
  the README, the guides and the `serve` and `test` hints is `uvx --from git+https://github.com/boxrouter/sandbox-provider-spec`
  (or `pip install` of the same address), and a test refuses any other install form. No rule, declaration,
  catalog or suite change.
- 0.4.13: the network checks' runner-side requests to the receivers (the control request and the
  recorder read in `coverage_network_probe.py`) are tried up to three times, pausing 1 s and then
  3 s, after a timeout, a TLS handshake failure, a connection reset or a 5xx. A 4xx, a certificate
  that does not verify and any other failure end at once. Each control try sends its own token. The
  sandbox's own reach probes are never retried, because there a timeout is the result. After the
  last try the row is still `not_run` with the same reason (`network_control_unavailable` or
  `network_receiver_observer_unavailable`), and its detail names the call, the number of tries and
  the cause, for example `runner observer request (3 tries): TimeoutError: ...`. No declaration,
  catalog or suite change.
- 0.4.12: `guest_user.selectable` starts from the provider's default image and creates its user there (`useradd`, under `sudo -n` when the guest user is not root), instead of building a `python:3.12-slim` Dockerfile. A provider that takes no Dockerfile, or only its own base image, can now reach the user-selection checks; the three knobs and their rules are unchanged. The check's digest changes, so earlier reports of it no longer count for it; the coverage suite that this replaces is recorded in `conformance/historical-suite-rules.json` so reports of every other coverage test stay recognized.
- 0.4.11: a gate the declaration does not list is refused with 'previews: this route does not list it, so it is not offered' instead of 'not declared; nobody has looked'. Wording only; no rule, declaration, schema or catalog change.
- 0.4.10: test-only. The locked-create store test no longer depends on a 50 ms scheduling window: a worker thread that a starved host schedules after its request's deadline frees its slot without touching the store, so `pending` fell below 8 (seen as 7, 5 and 4 on a one-core starvation repro, and in the SPS mirror export's standalone check). It uses a 1 s deadline and keeps its blocked store calls blocked for the nine seconds that takes (a 300 s sqlite busy timeout for that endpoint instead of 10 s). No rule, declaration, schema or catalog change.
- 0.4.9: every refusal fix the matcher's request check gives is now an instruction with a verb ('Set requirements.tcp_ports.tls to "any".'), where it was a JSON fragment (a quoted key and value) or a bare 'leave it out'. Wording only; no rule, declaration, schema or catalog change.
- 0.4.8: a request with no lifetime (lifetime_seconds: null) that a route cannot honor says what the route does instead ('this route ends every sandbox after at most 86,400 s') in place of the 'lifetime_timer declared, max_lifetime_seconds unlimited' sentence. Wording only; no rule, declaration, schema or catalog change.
- 0.4.7: a size refusal reads 'The request needs 1,000 CPU; the largest size offers 8.', and a lifetime refusal states the most (or least) a route allows in seconds instead of 'declared max_lifetime_seconds' and 'lifetime_timer min_seconds'. Wording only; no rule, declaration, schema or catalog change.
- 0.4.6: a refused account limit says what the account allows ('this account allows at most 3,600 s') and no longer names the declaration's condition. Wording only; no rule, declaration, schema or catalog change.
- 0.4.5: the matcher's size refusal names the ask no size can hold and the most a size offers ("needs 1,000 CPU; the largest size offers 8."), or says that no single size holds all asks, instead of printing the asks as a Python dict. Wording only; no rule, declaration, schema or catalog change.
- 0.4.4: Boat’s verification date advances to 2026-11-15 for the committed local prober reports; declared capability values are unchanged.

- 0.4.3: Boxd declares native deny-all egress (`none`) after a Cloud API probe through the
  adapter blocked direct-IP HTTPS and an unlisted host and confirmed deletion. No catalog or
  suite change.
- 0.4.1: the `lifetime_timer` row of `spec/declarations.md` and the matcher's no-lifetime message
  say "the router" instead of the product name, which the public-neutrality test refuses in
  distributed prose. Wording only; no rule, declaration, schema or catalog change.
- 0.3.234: the report tests' `document` helper takes a `Sequence` of results, which is what
  `report` accepts, so the package's mypy passes again. Test typing only; no rule, test,
  declaration or catalog change.
- 0.3.233: Boxd declares native snapshots and queries the adapter-declared regions for account
  inventory. Snapshots retain files and memory, can be deleted, and leave the source's post-capture
  state unknown. No catalog or conformance change.
- 0.3.226: adds `docs/implement.md`, "Implement SPS 1.0", the one page that takes a provider from nothing to a passing tester: the two ways to conform (an adapter or a native API), the eleven required operations, discovery and prices, cost, errors, the template adapter, the manifest, the tester, the optional sections and versioning. The README is rewritten to lead with it and is 150 lines. No rule, test, declaration or catalog change.
- 0.3.210: deletes what the 1.0 provider API supersedes: the HTTP binding 0.1 to 0.3 text (`spec/binding-http.md`), its OpenAPI file, the installed Docker backends and starter of `http_reference`, the binding's type module, generator and example files, and the guides `docs/http-binding-reference.md` and `docs/how-to/run-http-conformance.md`, with the tests that covered only those. `http_binding_validation`, `spec/http-binding.schema.json` and the in-memory `http_reference.Endpoint` stay until Cloud's own HTTP tests move to 1.0. No declaration or catalog change.
- 0.3.208: adds the ten `contract.` tests of the 1.0 provider API to `conformance/suite.yaml` (discovery, idempotent create with the same and another body, the label filter, `not_found` codes, `unsupported` requests, the command timeout, a 1 GiB round trip, repeated destroy, final cost), and the driver steps they use. The tester selects every one of them for every provider; `--quick` leaves out the 1 GiB round trip and the final-cost wait. `baseline.process_eof_is_not_exit` and `lifetime_timer.at_end.destroyed` also name `provider-api/process-eof-not-exit` and `provider-api/lifetime-enforced`, and the reference server's tests name the four rules about credentials and unknown fields, so the 18 waivers of the `provider-api` rules in `untested.yaml` are removed. The outgoing suite digests are recorded in `historical-suite-rules.json`. No declaration or catalog change.
- 0.4.0 adds `router` as a `lifetime_timer.enforced_by` value. Router timers must count paused
  time and destroy at expiry; the matcher only accepts finite create requests whose requested end
  is destruction.
- Blaxel's brand files record where they came from (`providers/blaxel/brand/sources.yaml`: the live site's X symbol, the archived brand-page terms). Provenance only; no mark, declaration or catalog change.
- 0.3.209: the `file_links.v1.*` and `files.stream.v1.*` checks (file links and streamed transfer, including the 64 MiB, 1 GiB and 5 GiB rows) are opt-in. A run executes them only with `--opt-in streamed_transfer`; `--suite coverage` and `--test` leave them out, and naming one in `--test` without the option is refused. `file_links` and `file_stream_max_bytes` stay optional declarations. No check, rule, declaration or catalog change, so no digest moves.
- 0.3.201 carries the prober's first live report `prober-default-core` under `providers/e2b/reports/`. No declaration or catalog change.
- 0.3.200: `spec/provider-api.md` holds the normative rules of the provider API 1.0 (18 rules under the `provider-api` topic), and `check-rules` reads it. `spec.md` now says that prices and per-sandbox cost belong to the provider API; speed and reliability stay undeclared. The 18 rules are waived in `untested.yaml` until the 1.0 contract tests name them. No declaration or catalog change.
- 0.3.199: adds `spec/provider-api-1.0.openapi.yaml`, the OpenAPI 3.1 file for the 1.0 provider API (20 operations, the twelve error codes with their fault), with one example per schema under `spec/provider-api-1.0-examples/`. No declaration or catalog change.
- 0.3.198: `brand.yaml` takes an optional `attribution` (a statement of at most 1000 characters that a brand's rules require wherever its mark is shown), carried in `brand.json`. Vercel declares its statement. Additive; no declaration or catalog change.
- 0.3.197: Daytona's and Vercel's brand marks are the providers' official SVG symbols (`brand/mark.svg`; `mark.png` is removed), so every provider's mark is a vector file that web can flatten to its one-colour benchmark mark. Both stay one-colour (no `mark_colours`) and draw at the sizes their PNGs did. No declaration or catalog change.
- 0.3.196 carries adapter-modal 0.4.247's recertified reports `adapter-default-core`, `adapter-default-size-ceiling` and
  `adapter-vm-size-ceiling` under `providers/modal/reports/`. No declaration or catalog change.
- 0.3.195 republishes 0.3.194's contents with adapter-superserve 0.1.7's recertified reports under
  `providers/superserve/reports/`. Those reports changed under 0.3.194 after it was published (cloud#6090), so one
  version had two contents. No declaration or catalog change.
- Superserve declares what its adapter's committed reports prove: `processes` (`input: true`, `cancel: true`,
  `reattach: false`), `network_lockdown` (an allowlist of names and addresses with wildcards, and a switch between
  an allowlist and open), `custom_images` (`oci` prepared, `provider_artifact`, neither running an image's
  entrypoint) and a provider-enforced `lifetime_timer` that destroys at its end. Each value cites the adapter's
  report, committed beside the declaration. No catalog change.

- Add one coverage row, `coverage.custom_images.prepare.dockerfile_standard_base_context`: a prepared Dockerfile whose base is the provider's own standard image (the runner fixture `standard_base_dockerfile` holds its `FROM` and four `COPY`/`ADD` lines) copies a text file and a byte-exact binary, adds a plain file and unpacks a compressed local tar carried under a non-tar name, and every marker is read back byte-exact. It proves `source: dockerfile`, `prepared: true` and `build_context: true` only. A provider that accepts a Dockerfile only on its standard image (Boxd) has no other way to prove build context; `coverage.custom_images.prepare.dockerfile_distro_context` is unchanged and still runs on providers that accept a named distribution base. The row is additive: no existing check digest changes. The coverage suite it replaces (`sha256:3756d977…`, 154 ids) is recorded in `conformance/historical-suite-rules.json`, so reports of it stay recognized. No declaration or catalog change.

- Boat declares its disk: `disk_mib: 48637` on each size and provider-wide, and `disk_in_memory: false`. The
  documentation's machine table gives every offered size 51 GB of disk in its own column, read as decimal
  gigabytes (the lower reading); a live stock machine (2026-11-11) showed a 78 GiB root with 54 GiB free. A
  request that names memory and disk is now matched against each separately, so a 4 vCPU, 8192 MiB machine
  with an 8192 MiB disk floor fits Boat's `default` size. `disk_in_memory: false` cites a certifying
  `coverage.facts.disk_in_memory.false` report from the Boat adapter.

- Agent37 gains `declaration-vm.yaml`, its `vm` class (a dedicated kernel; the same four shapes; regions
  `agent37:us`, `agent37:eu` and `agent37:ap-south`; the default class's `network_lockdown`),
  with five reports on that class. The region registry lists the three Agent37 regions with their countries.
- Brand files: Agent37 has `providers/agent37/brand.yaml` and `brand/` (the symbol from agent37.com, `order: 7`, no `launched`
  until it is offered in the legal roster), so `brand.json` carries its logo and mark. `brand.yaml` accepts an optional
  `mark_colours: own`, shipped in `brand.json`, which says the mark file is drawn in the brand's own colours; without it a
  mark is one colour. Boat (blue `#5B74E0`), E2B (Fire Orange `#FF3001`, now `brand/mark.svg`; `mark.png` is removed) and
  Modal (its green 3D logo, now both `logo` and `mark`; `brand/mark.svg` is removed) set it. Each provider's
  `brand/sizes.yaml` records its mark's drawn size in a 16 px box. `tests/test_provider_brand.py` fails when a provider
  Cloud serves has no mark, when a coloured mark holds an `<image>`, a rect over the viewBox, a white fill or a filter, or
  when a mark draws more than 1 px from its recorded size. No declaration or catalog change.

- `coverage.network_lockdown.switchable.true` and `coverage.network_lockdown.policy_transition.denylist` no longer
  fail at random. Each `fixture.coverage_policy_change` call starts its own idle-activity heartbeat, and the first call's
  heartbeat kept running and rewrote the shared `/tmp/sps-idle-activity.json` under its own pid, so the second call
  compared two pids about half the time. Each call's heartbeat now writes its own file (`idle_activity.py` takes the
  path as its argument). The check digests of every check that runs `coverage_network.py` change.

- E2B and Agent37 declarations: `verified.date` 2026-11-12 (E2B) and 2026-11-13 (Agent37), so their SHA-256 changes. The
  cited network-lockdown reports were re-run live because the heartbeat change above changes their check digests: E2B
  `native-default-core` (17 passed) and Agent37 `network-lockdown`, `network-lockdown-addresses` and
  `network-lockdown-coverage` (7 passed, including `coverage.network_lockdown.switchable.true`).

- Modal and Blaxel declarations: `verified.date` 2026-11-12 (modal `declaration.yaml` and
  `declaration-vm.yaml`, blaxel `declaration.yaml`), so their SHA-256 changes. The #5148 evidence
  lane refreshed the cited live reports on that date: `native-default-core` (ModalDriver 0.3.189
  for modal, BlaxelDriver 0.3.189 for blaxel) and the adapter-side certify reports
  (`adapter-default-core`, size-ceiling, provider-artifact) under `providers/modal/reports/` and
  `providers/blaxel/reports/`.
- Daytona container declaration: `verified.date` 2026-11-12. Kit #5312 refreshed the Daytona reports on that date; the date moves with them so the reports are not newer than the declaration they cite. No behaviour change.
- Agent37's declaration states its four shapes in `resources.sizes` (2 vCPU / 4096 MiB, 4 / 8192,
  4 / 16384 and 4 / 32768, each with the disk a create that names none gets), `default_size`
  2 / 4096 / 4096 and `size_is_ceiling: true`, so its SHA-256 changes. A live probe showed Agent37's
  "GB" is a GiB; `size_is_ceiling` rests on the new report `adapter-default-size-ceiling.json`.

- A run on a provider with no lifetime timer may set `file_transfer_lifetime_seconds` to null: the
  file-link and 1 GiB/5 GiB stream checks that request that lifetime then send creates that name no
  lifetime, so they run instead of ending `not_run`. coverage.yaml is unchanged, and a run that sets
  a number (or leaves the default 600) sends the same creates as before. The check digests of the
  file-link and stream checks change, because `coverage_file_transfer.py` changed.

- Agent37's declaration moves `verified.date` to 2026-11-12, so its SHA-256 changes. Its cited report
  `adapter-defaults.json` is re-certified live against boxrouter-agent37 0.1.3, whose `provider.py` changed
  (`facts.default_cwd`, `facts.default_user`). It is re-certified again against 0.1.4, whose `guest.py`
  changed for streamed transfers, and against 0.1.5, whose `provider.py` prepares the standard image.

- A report run before 0.3.182 stopped naming `lifetime_seconds` in 76 coverage creates still stands
  for those checks where a run now sends the same create. New `src/sandbox_provider_spec/lifetime.py`
  owns `DEFAULT_LIFETIME_SECONDS` (300): the lifetime a create that names none asks for on a provider
  with a lifetime timer. Every native driver now sends it (E2B, Modal, Vercel and Daytona sent 120 s, so
  0.3.182 had shortened their runs of these tests from 300 s), and an adapter's own default can read it.
  `conformance/historical-create-lifetimes.json` records the number each of those creates named, and
  `check_digests.historical_check_digest` (formerly `historical_rule_digest`, which restored only rule
  labels) restores it when it equals the `create_lifetime` the caller's driver sends for a create that
  names none. The 64 checks that named 300 s qualify on providers with a timer; the 12 network-lockdown
  checks that named 600 s never do. Check digests are unchanged.

- `providers/boxd/publication.yaml` holds Boxd hidden again (founder reversal 2026-11-12, "not put boxd for now"): it
  withdraws the 0.3.184 decision to publish Boxd's default route, so `publication.json` keeps Boxd out of every benchmark
  page build. Adopt 0.3.185, not 0.3.184.

- `conformance/historical-suite-rules.json` records the coverage suite that 0.3.182 replaced
  (`sha256:f79f539d…`), as the conformance rules require for any suite change. Without it, reports of
  that suite read "report suite digest is not recognized", including Boat, Daytona, E2B and Vercel
  baseline reports whose checks did not change. A new test refuses an active hosted report whose suite
  this package does not recognize.

- Coverage tests no longer name an incidental `lifetime_seconds` in their create steps: 76 tests
  (the facts, previews, desktop, terminal, network-lockdown, hidden-secrets, custom-image and
  regular-write tests, and the 64 MiB streams) create with the lifetime the run gives its fixtures.
  A provider with no lifetime timer can now run them; before, its create was refused. A coverage create
  names a lifetime only when its test proves a lifetime fact, or when its own work outlasts the default
  (the two 5 GiB streams); `tests/test_create_lifetime.py` enforces this. The changed tests have new
  check digests. The cited reports that ran them are re-certified live: Boxd `adapter-terminal-coverage` and
  `adapter-default-size-ceiling`, Daytona `adapter-container-custom-images-oci` and
  `adapter-container-size-ceiling`, and Modal `adapter-default-size-ceiling` and `adapter-vm-size-ceiling`, all
  passing. Modal's two declarations move `verified.date` to 2026-11-11, so their SHA-256 changes.

- Agent37 declares its default class (`providers/agent37`): no lifetime timer and
  `max_lifetime_seconds: unlimited` (it serves only `lifetime_seconds: null`), `located_in: [US]`, and its
  default image's user `node` and directory `/home/node`, each cited from Agent37's documentation or a
  committed adapter report. Everything else is `unknown`.

- A request may set `lifetime_seconds: null`: a sandbox with no lifetime, which runs until the caller
  destroys it. New rule `matching/no-lifetime`: such a request fits only a declaration with no
  `lifetime_timer` block and `resources.max_lifetime_seconds: unlimited`, and is refused before
  matching (`setting`) when it also names `at_end`; `sandbox-provider-spec check` reports that as
  `at_end with a null lifetime_seconds`. A request with a number is matched as before.

- The catalog, check-digest and evidence readers share one strict parse per file content, using libyaml
  when it is installed. `sandbox-provider-spec check` on one declaration parses `suite.yaml` and
  `coverage.yaml` once instead of about ten times. Evidence now reads the packaged suites with the strict
  loader too, so a duplicate key there is reported as an invalid suite. Check digests are unchanged.

- Boat declares `located_in: [DE, FI, FR]`, cited from its compliance page (read 2026-11-10): sandboxes run on
  machines in Germany, Finland and France. Snapshot copies the page says can be stored outside the EU are
  storage, not where a sandbox runs.

- Boxd declares `gates.terminal` with `reattach: true`, with certifying `terminal.interactive` and `coverage.terminal.reattach` reports from the Boxd adapter against release 0.3.177 (`verified.date` 2026-11-09). This is the terminal declaration deferred from 0.3.177.

- Rebuilt 0.3.177 without the Boxd terminal declaration and supersede 0.3.176. Cloud #4630 (`47d6d712d`) declared `gates.terminal` before its certifying reports existed, so the standalone check failed. The declaration, its evidence and the reports are deferred to 0.3.178.

- Boat's `lifetime-at-end.json` report is rerun on the current adapter (0.3.48) and spec suite (0.3.174); `lifetime_timer.at_end.destroyed` passed again. The declaration is unchanged.

- `brand.yaml` accepts `launched: true`, shipped in `brand.json`, for a provider BoxRouter offers in production. A provider without it is not launched, so a consumer that names only launched providers (a legal roster) leaves it out. Every provider except Boat declares it.

- Remove a stray `# in-tree edit` comment that a test run had left at the end of every provider declaration (it changed each declaration's digest). Declarations are otherwise unchanged from 0.3.174. The 0.3.175 release carried the stray comments and is superseded by this one.

- Add `matcher.coverage(catalog, declarations, reports, *, require_baseline=True)`: the `gate`, `gate.knob` and `resources.<ask>` entries at least one provider declares and, by default, proves with the matcher's baseline rule (`require_baseline=False` reads declarations only, as `declared_fit` does). `setting_backers(catalog)` maps each request setting to the entry it follows through its `only_with` rule. A consumer that exposes part of the vocabulary uses them to check that what it exposes is backed.

- Boat's `max_lifetime_seconds` moves from the free-trial ceiling (7200) to the
  documented paid-plan maximum (2592000, 30 days). The trial limit is now an
  unmet account condition: `resources.needs.max_lifetime_seconds` names
  `paid_plan`, and `resources.unmet_limits.max_lifetime_seconds.paid_plan`
  keeps 7200 as the ceiling a trial account publishes. Both values cite Boat's
  auto-stop documentation.

- E2B declares `lifetime_timer.after_resume: pauses` again, restoring the
  2026-10-28 live-check observation through the provider's own `evidence.md`
  inside this package; the earlier citation pointed into a private repository
  and was scrubbed.

- Boat and boxd declare `extendable_lifetime: true` and a `lifetime_timer` (`enforced_by: provider`, `at_end: [destroyed]`, `counts_paused_time: unknown`), cited to fresh adapter-identity runs of `facts.extendable_lifetime` and `lifetime_timer.at_end.destroyed`. boxd's other evidence was rerun on the current adapter and Boxd SDK 0.3.0 (`verified.sdks` moves from 0.2.22), and its `processes` variant now declares `reattach: true` (`processes.reattach.true` passed; the previous false-reattach evidence no longer holds on the current adapter).

- State the lifetime-extension contract. After a successful extension (`resources.extendable_lifetime: true`) the provider ends the sandbox no later than the new end, and with `lifetime_timer.adjustable: true` a set of any length is refused or does the same; the vocabulary says a client that only renews a lifetime needs `extendable_lifetime` alone, and one that sets an exact or shorter lifetime needs `adjustable` as well. Add the optional, never-compared `lifetime_timer.clearable` (`true`, `false` or `unknown`: a timer that was set can be removed from a sandbox that exists), with its rule `facts/lifetime-timer-clearable`. Vercel's `adjustable` becomes `false`: its SDK only lengthens a running sandbox's deadline (the same dated quote), so it declares `extendable_lifetime: true` alone; the new digest needs the paired adapter-pin adoption before Cloud serves it. Blaxel, Daytona (`default`) and E2B already declare `extendable_lifetime: true` and `adjustable: true` from passing reports and dated quotes; every other provider and class leaves them unknown until a report or quote shows them, and none declares `clearable`.

- Modal's `default` and `vm` classes declare `sizes` as ranges, so a fitting request is provisioned at the size it asked for rather than the next listed point, and declare `size_is_ceiling: true`, cited to fresh adapter runs. The upper bounds are unchanged: Modal documents no number, so each stays the largest size a run has created.

- The file-link cases that previously requested a 600-second sandbox lifetime (all `file_links.v1.*` except the two `link_lifetime` cases) and the two 1 GiB stream checks now request it through the optional `file_transfer_lifetime_seconds` fixture, which defaults to 600 and is forwarded unchanged to `create`; a value that is not a positive integer refuses the run before any provider call. The 17 tests whose create operand changed get new check digests, as do the other six transfer checks because a check digest also binds its check module's source; the previous coverage suite digest is preserved in the historical rule registry so committed reports stay evidence. Assertions, waits, proofs and every other requested bound are unchanged.

- Refresh Boat's `size_is_ceiling` report and its sources from the accepted native run; declared values and shapes are unchanged.

- Blaxel's `adapter-default-core` sources file records the shipped report's digest; the export had rewritten the report bytes after the sources were generated, so the pair failed Adapter Kit's trace binding. A regression test now checks every shipped report/sources pair.

- Boat's `default` class declares `small` (2 vCPU / 4 GiB) beside `default` (4 vCPU / 8 GiB) from the current public machine table; `large` and `xlarge` stay out. Disk remains unknown.

- Native gates proven by committed adapter runs and the providers' documentation: Blaxel and Vercel declare `terminal`; Modal declares `network_lockdown` (domain-name allowlist with wildcards and at least 32 entries, and an address allowlist); E2B declares `file_links` (read and write).

- Blaxel's and Vercel's `custom_images.provider_artifact` evidence is a fresh adapter run on the current adapters (boxrouter-blaxel 0.5.246, boxrouter-vercel 0.5.229; Core 0.13.366, Adapter Kit 0.24.306), so Adapter Kit's support check binds it to the released code.

- Add one coverage row, `coverage.custom_images.prepare.dockerfile_distro_context`: a Dockerfile built on the named distribution base `ubuntu:24.04` copies a text file and a byte-exact binary through `COPY`, adds a plain context file through `ADD`, and unpacks a compressed local tar carried under a non-tar name, the image is prepared and started, and every copied, added and unpacked marker is read back byte-exact. It proves `source: dockerfile`, `prepared: true` and `build_context: true` only — no `image_config` or environment claim — exercising `ADD` and archive unpacking where the existing prepared context row uses `COPY` alone. The row is additive: no existing check digest changes, and the previous coverage suite digest is preserved in the historical rule registry so committed reports stay evidence. No declaration or catalog change.

- Add one coverage row, `coverage.custom_images.prepare.dockerfile_distro`: a Dockerfile built on the named distribution base `ubuntu:24.04` writes a fixed marker through `RUN`, the image is prepared and started, and the marker is read back byte-exact. It proves `source: dockerfile` and `prepared: true` only — no `build_context`, `image_config` or context claim — giving providers that prepare distribution-base Dockerfiles a canonical `prepared` row where the existing `prepared` rows require OCI or the Python base. The row is additive: no existing check digest changes, and the previous coverage suite digest is preserved in the historical rule registry so committed reports stay evidence. No declaration or catalog change.

- Blaxel and Vercel declare `custom_images` with `source: provider_artifact` (a sandbox starts from an image already in the provider's registry), cited by passing adapter reports of `custom_images.provider_artifact`. Other sources stay undeclared.

- boxd declares Frankfurt and New York placements from SDK 0.3.0 regional discovery and labelled native create/run/delete checks. Existing gate reports remain historical; no snapshot or prepared-image capability is added.

- boxd's `default` class cites gate evidence from boxrouter-boxd 0.1.18 (native file listing); its declaration is unchanged.

- The evidence check leaves a report's own implementation stack (its adapter and the shared Core and Kit distributions) out of the `verified.sdks` comparison; provider SDKs still match exactly. boxd's declaration lists only the boxd SDK, so its digest no longer depends on BoxRouter's builds.

- boxd's `default` class cites gate evidence from boxrouter-boxd 0.1.16 (pause_resume, processes, network_lockdown, size_is_ceiling), and its declaration records the verified SDK versions.

- `resources.size_is_ceiling` can be proven on a dedicated-VM guest by a measured use test (a CPU burn at least twice the request and a
  memory hog above the allocation) when cgroup bounds are unproven. A gate's presence can be cited by a passing enum-knob row. The published
  0.3.155 coverage suite stays recognizable, so reports that cite it keep their identity. boxd's `default` class adds processes (input, cancel; no
  reattach), `pause_resume`, its allocation ceiling and its disk size, and no longer offers snapshots.

- boxd's `default` class declares all four machine sizes and `network_lockdown` (allowlist of names and
  wildcards, at least 32 entries) from a committed adapter run; `deny_all` and address entries stay out.

- Reword the in-development notes (`in_development.*`) as ranking-reason fragments: no provider name,
  no final period, and the test's ranking unit instead of "run". The meaning is unchanged; the one
  upstream source link moves from the sentence to a comment above it.

- Add a declaration for a new provider's `default` class: kernel, one machine size, lifetime ceiling and
  no gates. Its lifetime timer is left out until a Kit-bound report proves its ending; the evidence
  note says what a live smoke showed.

- Declare one provider's `network_lockdown` policy `deny_all`, cited from a clean native run of
  `network_lockdown.deny_all` (passed 2026-11-01) whose literal-IP control was a plain-HTTP endpoint.
  The existing address allowlist variant is unchanged.

- Let the environment write handover fact (`fuse_mount.provider_terminal_handover_env_132`) describe why each holder was revoked. A delegation may carry `revoke_basis`: `orphaned` (literally `is_orphaned: true`) or `owner_client` (`is_orphaned: false`, the holder belongs to the terminated owner's recorded client, and it was revoked). A non-orphaned holder that was revoked without the `owner_client` basis, and a basis that contradicts the flag, are refused. Facts without `revoke_basis` keep the previous shape. The check digests of the four `*_env_132` rows change with the module; reports that cite the old digests are stale and need a fresh run. No declaration, catalog or suite change.

- Correct one provider's terminal-bench FreeCAD note: the template builder's working-directory probe
  treats the image's micromamba login-hook stderr as fatal; cite the upstream `saveWorkdirMeta`
  source.

- Bound the fixture lifetime of the streamed-transfer and link-lifetime coverage rows to what each needs, not an hour. `files.stream.v1.*.64mib` ask for 300 seconds, `*.1gib` for 600 and `*.5gib` for 900; `file_links.v1.link_lifetime.read` and `.write` ask for 900 (they observe a link for the runner's `link_lifetime_wait_seconds`, normally 300). Committed reports show the longest complete row (create, 1 GiB or 5 GiB fixture and transfer) at 199 s for 1 GiB and 491 s for 5 GiB on the slowest of five providers, so each bound leaves at least a 1.8x margin; a provider slower than that fails the row instead of leaving a paid box running for an hour. Only these eight check digests change; the previous coverage suite digest stays recognized through the historical rule registry. No declaration, rule or catalog change, and no declaration cites these rows.

- Add the optional `resources.unmet_limits` declaration member: a ceiling (a positive integer, or `unknown`) for `max_lifetime_seconds` or `disk_mib` while one of that fact's `resources.needs` conditions is not met. The reference matcher offers the fact to an account that has not met the condition only up to the smallest such ceiling, and still refuses it when any unmet condition has no finite ceiling. The checker requires each ceiling to name a condition of the same fact and cite documentation. Three bundled declarations state their lower-plan ceilings.

- Remove `stopped` from the HTTP binding's sandbox state (`get`, `list` and allocation results, the schema, the TypedDicts and the binding reference). A sandbox that can resume is `paused`; one that cannot is `destroyed`. The reference Docker backend now reports an exited container as `destroyed`. This narrows what an endpoint may return: an endpoint that answered `stopped` must answer `paused` or `destroyed`. The `http.*` check digests change with the modules; no declaration or cited report uses them.

- Re-point seven declarations' evidence at native reports run 2026-10-29 on current SDKs, on this suite or on the previous suite digests the historical registry recognizes, and delete the superseded reports nothing cites. The declarations' digests change, so each adapter support file that pins one moves to this release.
- Build three coverage Dockerfiles (`guest_user.selectable`, `coverage.custom_images.build_context`, `coverage.custom_images.prepare.dockerfile_context`) from an Amazon ECR Public mirror of `python:3.12-slim` with the same image digest, so a builder that cannot pull anonymously from the default registry still proves Dockerfile support. `custom_images.dockerfile` keeps its default-registry `FROM`, so a provider with that limit still shows it. Give `idle_shutdown.custom_idle_time.true` a 600-second lifetime, well past its two-minute observation, so a lifetime timer cannot end the sandbox before the idle timer is observed. Only those four check digests change; the previous core and coverage suite digests stay recognized through the historical rule registry.

- Fail a live run that leaves one of its own snapshots behind. After the suite the driver of the provider with an organization-wide snapshot limit reads the snapshot inventory for names carrying this run's token, deletes each by exact id, and reports every one as `run_snapshot_left_behind` (or `run_snapshot_not_removed` when the provider has not removed it within two minutes; `run_snapshots_unverified` when the inventory cannot be read), so the report is not `clean` even though the account is. An interrupted run (Ctrl-C, or SIGTERM, which now unwinds like an interrupt) releases everything it still owns and runs the same check before it exits. Other runs' snapshots are never read as ours. No declaration, catalog or suite change.
- Compare the `http.buffered` timing limits on whole microseconds, not binary floats. `judge_kill_gap(4.88)` returned `early` because `4.88 + 0.02 + 0.1` is `4.999999999999999` in floating point, so a gap that is ambiguous on paper (the whole interval reaches the five-second grace) could be reported as a defect, and the same pattern sat in the TERM host-interval and handler-margin comparisons, the bracket width and the foreground result-time limits. No limit, margin or resolution changes; a value exactly on a boundary is judged as on the boundary. The `http.buffered` check digests change with the module; no declaration, report or suite digest cites them.
- Add optional `providers/<id>/brand.yaml` (chart colour, logo, one-colour mark) and `providers/<id>/publication.yaml` (state `hidden`, `candidate` or `published` per provider and class; no file means hidden). Stable releases ship them as `brand.json` (assets embedded) and `publication.json`, plus optional `providers/<id>/notes.yaml` (the provider's published sentences, shipped as `notes.json`), so a consumer reads a new provider's presentation and publication state from its own folder. `make check` validates both; no declaration or catalog change.

- Package every provider directory under `providers/` into the wheel with one `force-include` entry, and list provider files in the distribution manifest by pattern (`data/providers/*/declaration*.yaml`, `evidence.md`, `README.md`, `drivers/*.py`), so a new provider adds no packaging line. The wheel's contents are unchanged. The catalog description check now reads provider names from `providers/`.

- Add the optional `lifetime_timer.after_resume` fact (`same`, `pauses` or `unknown`; default `same`) and
  rule `facts/lifetime-timer-after-resume`: where a provider's timer pauses a sandbox that has been
  paused and resumed although it ends one that was not, a tool knows the resumed sandbox outlives its
  lifetime until something destroys it. No request compares it. E2B declares `pauses`.
- Remove `gates.processes[0].input` and its evidence from the Daytona container declaration. Daytona's native API cannot send end-of-input to a process, so the declaration no longer offers process input; an omitted gate knob never satisfies a request for it. Process cancel and reattach are unchanged.

- Change the HTTP binding's `buffered_commands_v1` output limit from an error to a marked prefix, matching BoxRouter's operation contract (`commands.output_limit`). A command whose stream exceeds `output_limit_bytes` (`L`) now returns a success with its exit status and, for that stream, exactly its first `L` bytes with `stdout_truncated` / `stderr_truncated` set; a stream of `L` bytes or fewer is whole and unflagged. Both booleans are required in every buffered result (and rejected in baseline results), and a truncated stream must be exactly `L` bytes. The endpoint still must not replace the result with `limit_exceeded`, terminate the command at `L`, replay it, or report completion before it ends. The reference runner's frame (now `SPSB2`) carries the flags and no longer has an `overflow` state; `BufferedRunnerResult` gains `stdout_truncated` and `stderr_truncated`, and the `http.buffered_run` hook returns both flags. The diagnostic `http.buffered.overflow` is replaced by `http.buffered.output_limit` (exit status, exact prefixes, flags, no replay, no early completion). This changes what a buffered result means and requires the new fields: a consumer must read the flags. The previous coverage suite digest stays recognized through the historical rule registry.

- Add the `file_links` gate: a link the provider issues for one file path, which a client holding only the link uses to read or write that file over HTTPS. Knobs `operations` (`read`, `write`), `user_selection`, `link_lifetime_seconds` and `revocable`; twelve `file-links/*` rules (one path, one operation, expiry, requested lifetime, own credential, exact bytes both ways, missing parents, default-user usability, named user, revocation, interrupted write). Add the declaration fact `resources.file_stream_max_bytes` (`{read, write}`, each a byte count or `{at_least: N}`, never unlimited) and the request resource `file_stream_bytes`, which the matcher compares per direction; evidence cites each direction separately (`resources.file_stream_max_bytes.read`). Add the `file_links.v1.*` and `files.stream.v1.*` coverage tests (64 MiB always; 1 GiB and 5 GiB with `file_stream_large: true`) through the new driver operations `files.link`, `files.revoke_links`, `files.write_stream` and `files.read_stream`, which no shipped driver implements yet, so those tests report `not_run`. The HTTP binding notes that HTTP-5's whole-body rule covers only `files.write` and `files.read_bytes`. No declaration changes; existing check identities are unchanged, and the previous coverage suite digest stays recognized through the historical rule registry.

- Add isolated `files.regular_write.usability.v1` coverage checks (`exact_bytes`, `create_parents`, `create_access`, `overwrite_access`, `authority`, `executable_effect`, `byte_bound`, `outcome`, `staging_cleanup`) and the optional declaration fact `resources.files_write_executable_effect` (`preserved`, `may_clear`, `unverified`). Existing check identities are unchanged. Writing a file does not guarantee it remains executable.

- Add three tagged Daytona 0.3.128 native reports for `resources.disk_in_memory: false`, with cgroup shmem observations and supplementary 10 GiB overlay evidence.

- Fix the HTTP conformance runbook release-tag jq escaping and setup guidance; document the installed buffered helpers, backend request conventions, and common not-run reasons. Give the 0.3 admission starter a direct error when its required backend methods are missing.

- Measure `disk_in_memory` with cgroup v2 `shmem` (or guest `/proc/meminfo` `Shmem`) so ordinary disk page cache and host-wide `MemAvailable` noise do not flip the fact. Keep `MemAvailable` only as a recorded fallback, and include the source and raw samples in coverage reports.

- Make a correct buffered helper provable. `buffered_runner_argv` started `E` before the child existed, so `http.buffered.execution_term`, `group_kill` and `observation_versus_execution` could not prove an exact-`E` TERM. The timer now starts once the child is spawned and TERM follows `E` by `BUFFERED_RUNNER_TERM_ALLOWANCE_S` (0.25 s). The check's judgments are unchanged, and the Docker reference backend uses the same helper.

- Bound the host-metadata probe. Its requests ran one after another, each waiting out a two-second timeout, so unroutable link-local addresses outlasted a five-second observation window and the row showed only a failed exchange. The same paths are now asked concurrently in at most three short waves within a 3.5-second budget; detection is unchanged.

- Refuse a report with the null source revision (`DEVELOPMENT_REVISION`) as evidence. A consumer records it for a local development run whose SPS source it could not verify, so such a report is never cited or promoted.

- Add the guide "Run the HTTP conformance suites" (`docs/how-to/run-http-conformance.md`, since removed): where to get `boxrouter-http`, the in-process `boxrouter-http-suite` command, certifying and development provenance, the guest, network and cap expectations, and result reading. Document the starter variables, the `run_buffered` result mapping and the file and state failure codes in the HTTP reference.
- The catalog describes each capability gate, displayed setting and the region resource.

- Publish the reusable inline HTTP buffered command runner (TERM, five-second grace, original process-group KILL) and have the Docker reference backend use the same helper.

- Correct the `http.buffered.*` TERM-time proof: the host's send time only bounds native dispatch from below, so it can show a TERM early but never on time. A TERM is now proven not early only against the workload's own start stamp plus the handler margin; everything between is unproven. SPS 0.3.119 could pass a TERM up to the start-to-send delay early.

- Add six focused `http.buffered.*` diagnostics to the coverage suite for the HTTP binding's `buffered_commands_v1` semantics: exact bytes and ordinary exit codes, execution-limit TERM, the original group's KILL after the leader exits, observation expiry versus the execution limit, background survival with final foreground output, and overflow without replay or early termination. They use the existing client through one new `http.buffered_run` driver hook, public command witnesses and bracketed guest timing; a driver without the hook reports `not_run`. They add no baseline requirement, capability or report format. The previous coverage suite digest stays recognized through the historical rule registry.

- Clarify that Vercel custom image support remains unproven and undeclared until a matching conformance report establishes it.

- Resolve known unsupported operations and fast conformance checks before elapsed-time waits. Independent lifetime control and extension observations share a wait when the configured sandbox capacity allows it; the default capacity keeps waits serial. Historical reports remain stale evidence when check digests change.

- Include the authoring guides in wheels under `spec_dir() / "docs"`, so an installed provider kit does not require a source checkout to read its instructions.
- Do not require a native per-command execution limit for the host-metadata baseline; keep its probe, isolation assertion and bounded HTTP requests unchanged.
- Ship the HTTP reference starter factory in the installed package as `sandbox_provider_spec.http_reference.starter:create_application`; importing it reads no configuration. `examples/http-binding/starter.py` stays as a thin wrapper that builds `application` from the same factory.
- Set the generated HTTP 0.3 reference starter's observation limit to 60 seconds so its discovery matches the documented Core envelope; 0.1 and 0.2 starters keep five seconds.
- Resolve omitted declaration classes to `default` in route results while preserving raw
  report identity and restore ownership.
- Define HTTP binding 0.3 admission and recovery shapes, add a pure declared-fit API without claiming conformance proof, and validate retained recovery boundaries.
- Implement the explicit HTTP 0.3 reference control plane with requestful backend admission, durable replay/recovery, and bounded fake-native WSGI coverage; native fulfillment remains separate.
- Align HTTP 0.3 public labels with 32-entry and UTF-8 byte bounds, reject NUL, and keep backend-internal metadata outside public label observations.
- Add the HTTP 0.3 Docker source backend with an engine-owned finite lifetime, retained `StartedAt` recovery, explicit cached image/network configuration, and full-size bounded default-principal `cat`/`tee` transfers; only SDK-fake coverage is included.
- Remove test-account plan metadata from run reports and committed evidence. Reports now
  reject the obsolete field instead of accepting it as legacy metadata.

The first public draft, format version 0.1 (`spec: sandbox-provider-spec/0.1`):

- The specification: a baseline every provider passes, 14 gates with 43 knobs, and facts
  about compute, time, place, network, hardware and environment.
- The declaration, request and run report formats, with JSON Schemas, the vocabulary as a
  catalog, and registries of region and GPU model identifiers.
- Deterministic matching rules, a reference matcher, and test vectors for independent
  implementations.
- A conformance suite of 181 tests, a runner with drivers for six providers, and the
  Docker Engine reference declaration with its run reports.
- The `sandbox-provider-spec` command: `check` validates requests, declarations and reports;
  `match` says which declarations satisfy a request and why the others do not; `run` produces
  evidence against a provider.
- Example requests for common workloads.

Public release notes will start with the first published tag. This unreleased entry describes
the working draft.
