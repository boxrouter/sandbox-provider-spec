# GravixLayer declaration evidence

The declaration records only what a granular proof in a committed tester report establishes. Every
other value is `unknown` or absent. The reports were run live with the official spec tester from a
clean git checkout of the spec repository at tag v0.11.0 (commit `3708f30935b961f6fe778fbb636e73b44f91d6ea` —
the revision every report records), through the HTTP consumer runner against the provider's native SPS
surface at `https://api.gravixlayer.ai/sps`, on 2026-12-06 and 2026-12-07, from a neutral test host
with no privileged network position. No provider SDK exists beyond the HTTP surface itself; the runner
identity in the reports is `RouterDriver` 0.11.0, and the run history is committed in full.

- `tester-default-core.json` — the core selection (no `--test` filter), run id
  `run-20261207T124206Z-614e`: the baseline passed, every applicable contract row passed, nothing
  failed or differed, `clean: true`, exit 0. Rows for capabilities the provider does not claim read
  `not_claimed` by design. The core selection carries no granular fact proofs, so the declaration
  cites no value from it; it stands in the history as the conformance evidence.
- `tester-default-coverage.json` — the coverage selection (`--test coverage.`) with the runner
  fixture file supplied, run id `run-20261207T153415Z-fef4`: the in-guest probes passed for the
  seven facts the declaration states. The same run reads `differs` on the variants that do not hold
  for this provider (`arch.arm64`, `libc.musl`, `package_manager.apk/dnf/pacman/none`,
  `root.by_default`, `disk_in_memory.true`) — the honest negative results the variant probes are
  designed to produce — and `error` on `on_memory_exhausted.process_killed` and
  `on_memory_exhausted.sandbox_ended`: the probes create with a 512 MiB memory minimum and cap
  their allocation at twice that ask, while the sandbox the create delivers exceeds the cap, so
  the allocator finishes before guest memory ever exhausts and no kill can be observed. A minimum
  is a floor — delivering more is spec-legal — so the rows are unprovable for any provider whose
  delivery outlasts the probe's hardcoded calibration, regardless of how memory exhaustion actually
  behaves. Neither value is claimed anywhere in the declaration, and the report is committed
  unmodified as the honesty model requires.

## What the reports cover

- `resources.arch: [amd64]`: `coverage.facts.arch.amd64` passed — the guest probe reports an amd64
  machine.
- `resources.root: [sudo]`: `coverage.facts.root.sudo` passed — root is available through sudo,
  not by default.
- `resources.package_manager: apt`: `coverage.facts.package_manager.apt` passed.
- `resources.libc: glibc`: `coverage.facts.libc.glibc` passed.
- `resources.disk_in_memory: false`: `coverage.facts.disk_in_memory.false` passed.
- `resources.max_run_seconds` at least 600: `coverage.facts.max_run` passed — a foreground `run`
  with a maximum timeout ran its full 600 seconds and returned its output and exit status.
- `resources.max_process_seconds` at least 600: `coverage.facts.max_process` passed — a process
  still ran at the probe's 600-second horizon.

## The committed run history

`reports/` holds every completed run, newest evidence canonical:

- `tester-default-core-20261206T1731Z.json`, `tester-default-coverage-20261206T1735Z.json` — the
  first-day runs. The coverage run read `error` on `max_run`: the provider then rejected probe
  timeouts above 600000 ms, so the 660000 ms probe never started. The provider ceiling has since
  been verified at exactly 1800000 ms (accepted) against 1800001 ms (refused), and the two
  2026-12-07 coverage reruns pass `max_run`.
- `tester-default-coverage-20261207T1211Z.json` — first `max_run` pass.
- `tester-default-coverage-20261207T1247Z.json`, `tester-default-coverage-20261207T1315Z.json` —
  runs in which `max_run` errored mid-probe. Investigation traced this to the measurement host's
  network position, not the provider: its egress path silently expires TCP connections idle for
  roughly 300 seconds, and the probe holds one silent connection for 600. Reproduced directly —
  the identical probe completed exactly on time from a second network position, and from the same
  host once TCP keepalive was enabled — while the provider logged the command completing correctly
  in every case. Consumers behind aggressive NATs or firewalls should note the same applies to any
  long synchronous `run`: the provider honors it, the path must let it through.
- `tester-default-core-20261207T1242Z.json`, `tester-default-coverage-20261207T1534Z.json` — the
  canonical conformance and coverage evidence.

## What is left out, and why

- `sizes`, `regions`, `default_size` and the remaining resource facts are `unknown`: the catalog
  facts need the per-size evidence runs (`facts.sizes` at each catalog size, the pattern other
  providers' declarations cite), which do not yet exist. Stating them from discovery alone is not
  evidence the checker accepts, so they are honestly unestablished rather than asserted.
- `lifetime_timer` is absent: the provider ends sandboxes at their lifetime (`contract.lifetime_ends`
  passed in the core report), but the timer knobs carry no granular proofs in either run, so no
  timer fact is stated yet.
- Every gate is absent (`gates: {}`): the provider's discovery claims no optional operations, and the
  tester confirmed the refusal behavior (`contract.unsupported_unclaimed` passed in the core run).
  Gates are added one at a time with passing evidence, not before.
- Cost behavior is not a declaration value, but note for reviewers: the core report carries
  `contract.cost_final` passing — final cost within the declared `cost_final_within_seconds` of
  300 — with the cost source `usage` (quantities only, null amounts), which is why
  `cost_priced_from_discovery` correctly reads `not_run`.
