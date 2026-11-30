# What SPS Is

A **sandbox** is an isolated machine that an agent or a program controls through an API to run commands, read and write files, and run background processes. Every sandbox in the specification is Linux today, and the specification is built so that other operating systems and other kinds of agent machine can be added without changing anything a Linux provider or client relies on.

Many cloud providers offer sandboxes. At the surface, their interfaces look similar: you create a machine, run a command, copy files in and out, and stop or destroy the machine. Underneath, providers differ in the guarantees that code relies on. On one provider, pausing a sandbox keeps running processes in memory; on another, pausing keeps only the files on disk. One provider's outbound network allowlist accepts domain names; another accepts only IPv4 addresses.

Without a common standard, every tool that supports more than one sandbox provider must maintain a separate integration for each provider and guess which features work from documentation and pricing pages.

The **Sandbox Provider Spec (SPS)** replaces private integrations and guesswork with an open standard that has two parts:

1. **[The provider API](../spec/provider-api.md):** one interface for driving sandboxes, coupled with a conformance tester (`sandbox-provider-spec test`) that checks whether an implementation follows the rules.
2. **[Capability vocabulary and matching](../spec/spec.md):** a shared language for stating what a sandbox provider actually guarantees, backed by test reports, so that a tool can check offline whether a provider fits a workload before creating a sandbox.

## What It Gets You

- **For tools and developers** (agent frameworks, SDKs, evaluation harnesses, and routers): You write against one interface instead of maintaining one integration per provider. You describe what your workload needs in a short file, and you choose or switch providers based on tested guarantees rather than marketing copy.
- **For sandbox providers:** You implement the interface once, either in your own HTTP server or through a small Python adapter over your existing API, and your service works with every tool that speaks SPS. You prove how your runtime behaves with the public tester and describe your real features with evidence.

## SPS at a Glance

Every provider that implements the Provider API supports eleven required operations (`discovery`, `create`, `get`, `list`, `destroy`, `run`, `files.read`, `files.write`, `process.start`, `process.output`, and `cost`), plus any optional operations that it claims for file links, pause and resume, lifetime extension, process input and cancellation, HTTP previews, TCP ports, interactive terminals, snapshots, directories, and prepared images.

When a program needs specific runtime guarantees, it writes a short request in YAML or JSON:

```yaml
lifetime_seconds: 3600
requirements:
  pause_resume: {keeps: files_and_memory}
  network_lockdown: {policy: allowlist, allow: [api.github.com]}
resources:
  memory_min_mib: 4096
```

SPS checks that request offline against each provider's published capability file and tells you which providers qualify and which exact line fails on the providers that do not.

## Choose A Sandbox For A Workload

Even when two providers share the same API, their runtimes differ in details that code depends on. SPS defines a vocabulary in [`spec/vocabulary.md`](../spec/vocabulary.md) to describe those details without ambiguity:

- A **baseline** is the set of behaviors that every provider must support in the same way, such as running commands with separated standard output and standard error, reading and writing files, starting background processes, providing `bash` and `python3`, allowing outbound HTTPS by default, and blocking access to host cloud metadata.
- A **gate** is an optional feature that a provider either offers or does not offer, such as `pause_resume`, `previews`, `network_lockdown`, `snapshots`, or `terminal`.
- A **knob** is a specific detail of a gate where providers differ and where code depends on the behavior. For example, on `pause_resume`, the `keeps` knob says whether resuming a paused sandbox restores running processes (`files_and_memory`) or only the filesystem (`files_only`). On `network_lockdown`, the `entry_kinds` limit says whether an allowlist accepts host names (`names`), IPv4 addresses (`addresses`), or both.
- A **declaration** ([`spec/declarations.md`](../spec/declarations.md)) is a YAML file for a provider class that states which gates, knob values, limits, and resource facts the provider offers. Every declared value other than `unknown` cites evidence: either a passing conformance test in a committed run report or, for a fact that no test can observe from inside a sandbox, a dated quote from the provider's documentation.
- A **request** ([`spec/spec.md`](../spec/spec.md)) is a YAML or JSON file that states the gates, knob values, resource minimums, and lifetime that a workload relies on.
- **Matching** ([`spec/matching.md`](../spec/matching.md)) compares a request against one or more declarations and decides, with exact reasons, whether each declaration satisfies the request.

The request below describes a coding agent that keeps its sandbox for a day, pauses between sessions with its running processes intact, exposes a development server on port 3000, needs at least 4 GiB of memory, and may connect out only to `api.github.com`:

<!-- sps:example file=coding-agent.yaml -->

```yaml
lifetime_seconds: 86400
at_end: paused
requirements:
  pause_resume: {keeps: files_and_memory}
  previews: {access: public, ports: [3000]}
  network_lockdown: {policy: allowlist, allow: [api.github.com]}
resources:
  memory_min_mib: 4096
```

The `check` command validates a request or declaration against the specification rules offline. An `ok` result means that the file is well formed; it does not prove that any provider satisfies the request:

<!-- sps:example exit=0 stream=stdout -->

```console
$ sandbox-provider-spec check coding-agent.yaml
coding-agent.yaml: ok
```

The `match` command compares the request against provider declarations that ship in the package. When a declaration does not qualify, each refusal line names the requirement that failed and why. In this example, the declaration for a local container engine offers no previews or network lockdown, and it does not state how long a sandbox may live, what an ended sandbox does, or its sizes:

<!-- sps:example exit=1 stream=stdout -->

```console
$ sandbox-provider-spec match coding-agent.yaml --met-need pro_plan "$(sandbox-provider-spec installed-declaration docker-engine)"
docker-engine: not eligible
  - baseline_failed: no newest clean baseline-passing report for this provider, class and SDK set
  - gate_not_listed: previews: this route does not list it, so it is not offered
  - gate_not_listed: network_lockdown: this route does not list it, so it is not offered
  - resource_unknown: lifetime_seconds 86,400: the most a route allows is unknown
  - resource_unknown: at_end: asked paused, declared ['unknown']
  - resource_unknown: sizes: declared unknown, asked {'memory_min_mib': 4096}
```

Matching runs offline without provider credentials and without creating a sandbox. Exit code 0 means that at least one declaration qualifies; exit code 1 means that no declaration qualifies or that an input file is invalid. A `baseline_failed` refusal means that the declaration's cited reports do not establish a clean pass across every baseline test that all providers must pass. The [tutorial](getting-started.md) walks through checking requests and reading refusal reasons in detail.

<!-- sps:counts -->
The vocabulary has 15 gates and 43 knobs; the conformance suite has 333 tests.

## Principles

- **Only what code relies on enters the vocabulary.** A gate, knob, or resource fact is added only when leaving it out would allow a program to be matched to a provider that breaks it. Edge cases are covered by conformance tests and rules rather than extra vocabulary words.
- **When in doubt, the answer is no.** `unknown` is a value of its own that means nobody has established the answer yet. Except where a request explicitly says `"any"`, `unknown` never satisfies a requirement.
- **Every claim rests on verifiable evidence.** Every value in a declaration other than `unknown` must cite either a conformance test result in a committed report that anyone can rerun, or a dated quote from the provider's own documentation for facts that no test can reach.
- **Matching is shared, while choosing is not.** Matching is deterministic: any compliant matcher produces the same eligibility answer and refusal reasons for a given request and declaration. How a tool chooses among several eligible providers—for example by price, latency, or live availability—is outside the specification.
