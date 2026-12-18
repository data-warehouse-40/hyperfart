# Hyperfine compatibility plan

## Target and baseline

The target is behavioral compatibility on Linux and macOS with hyperfine 2.0.0
at commit `c5161524980522320c7d3425e714cc0965a869a5`, except for differences
explicitly agreed upon. Hyperfart currently implements part of that behavior;
the evidence below is a preliminary audit, not a complete compatibility audit.

The direction is to match parity, then add scientifically grounded
capabilities. Retain hyperfart's confidence intervals and Cohen's d. Their
exact presentation, including how they coexist with parity output, is open for
the presentation increment. This plan does not make them opt-in or remove them.

The hyperfart baseline is commit `0ae0658842a75b84a4623d012d1e9d909a5e4902`.
[Its post-merge CI run](https://github.com/data-warehouse-40/hyperfart/actions/runs/50192301868)
passed on Ubuntu and macOS; this documentation increment does not independently
rerun that CI. The separate
`docs/split-readme` branch was not merged into this baseline.

## Reference and evidence

The reference is the [pinned hyperfine commit](https://github.com/sharkdp/hyperfine/tree/c5161524980522320c7d3425e714cc0965a869a5).
The installed Homebrew binary at `/opt/homebrew/bin/hyperfine` reported
`hyperfine 2.0.0`. Its exact source provenance was not verified. The upstream
[comparison](https://github.com/sharkdp/hyperfine/compare/v2.0.0...c5161524980522320c7d3425e714cc0965a869a5)
shows that the pin is one commit after the `v2.0.0` release tag and differs
only in `tests/common.rs`, where the test helper removes `CLICOLOR_FORCE`.
The binary observations below are useful preliminary evidence, not a substitute
for running a binary built from the pin.

### Source-verified gaps

- [Hyperfart's CLI](../src/cli.f90) defaults to 10 recorded runs and accepts a
  fixed `--runs` count. The [pinned CLI](https://github.com/sharkdp/hyperfine/blob/c5161524980522320c7d3425e714cc0965a869a5/src/cli.rs)
  describes automatic selection when `--runs` is absent, plus `--min-runs`
  and `--max-runs` bounds.
- [Hyperfart's metrics](../src/metrics.f90) define five time and memory
  metrics. The pinned CLI also lists hardware counters. The platforms and
  permissions under which the pinned implementation supplies them need
  comparison.
- The pinned CLI defines `--input`, `--output`, `--style`, AsciiDoc and
  org-mode exports. Hyperfart's CLI does not implement these options. The
  [README](../README.md) describes the present export subset and other known
  limitations; its compatibility claims still need differential verification.

### Observed macOS differences

On Darwin arm64, hyperfart was built at the baseline with `make build` and
Homebrew GNU Fortran 16.2.0. Comparisons used the installed Homebrew hyperfine
2.0.0 binary, one command at a time, with captured parent stdout and stderr.
`HYPERFINE_ITERATION` was removed from the parent environment for the probes.

| Probe | Hyperfine | Hyperfart |
| --- | --- | --- |
| `-r 1`, child reads piped stdin and writes markers to stdout and stderr | Child markers were suppressed. | Child read the piped input and both markers appeared. |
| Same command with `--show-output` | Child read EOF and both markers appeared. | Child read the piped input and both markers appeared. |
| `--show-output -w 1 -r 2`, child prints `HYPERFINE_ITERATION` | Values were `warmup-0`, `0`, `1`. | The variable was unset in all three children. |
| `-r 1 -- true` | Accepted, exit 0. | Rejected `--`, exit 2. |
| `-h` and `-V` | Help and version respectively, exit 0. | Each was an unknown option, exit 2. |
| `--style none -r 1 true` | Exit 0 with no output. | Unknown option, exit 2. |

For reproduction, use a command that prints to both streams and reads stdin;
pipe a known string to each program with and without `--show-output`. For the
iteration probe, run `env -u HYPERFINE_ITERATION PROGRAM --show-output -w 1 -r 2
'sh -c '\''printf "%s\n" "${HYPERFINE_ITERATION-<unset>}"'\'''`. Substitute
the path to each binary for `PROGRAM`. Run the other argument lists from the
table against each binary. These observations do not establish lifecycle-hook
behavior, inherited-variable precedence, or behavior on Linux.

### Still to compare

Complete the audit against a binary built from the pinned commit before treating
the list of gaps as exhaustive. Compare child stream modes and lifecycle hooks,
iteration numbering and environment precedence, run-count selection and bounds,
CLI edge cases, export formats, metrics availability, output, and diagnostics.
Check standalone `--unit` against the pinned CLI before making any claim about
it. Scientific additions and their presentation also need an explicit comparison
and decision.

## Proposed increments

This order is provisional. Revise it if the complete audit finds a dependency
that requires a different sequence. Before implementing an increment, compare
its behavior with the pinned reference and settle the decisions listed below.

### 1. Child I/O and iteration environment

Outcome: match reference child stdin, stdout, stderr, output modes, and iteration
environment for benchmarks and relevant lifecycle commands.

Dependencies: pinned-reference probes covering warmup and recorded runs;
the tests must distinguish inherited, absent, and overridden environment values.

Decide before implementation: stream routing for each child and mode, iteration
values for each phase, and precedence when the parent or `--env` supplies the
iteration variable. Agree explicitly on any exception.

### 2. Automatic run-count selection and bounds

Outcome: match reference automatic selection, minimum and maximum bounds, and
their interactions with explicit runs and warmups.

Dependencies: reference scheduler audit and child lifecycle semantics from
increment 1; reliable tests must observe the number and phase of child runs.

Decide before implementation: how to make adaptive timing tests reproducible,
how bounds and conflicts are validated, and whether any sampling behavior needs
an explicitly approved scientific exception.

### 3. CLI parsing and exports

Outcome: match reference option parsing, validation, exit behavior, and export
formats, including the observed short options and `--` behavior.

Dependencies: the completed CLI and export audit; run-count and child I/O
semantics where they affect exported measurements or stdout.

Decide before implementation: the required degree of textual and schema
compatibility, including program-specific metadata, export destinations, and
error wording. Decide separately on any explicit exceptions.

### 4. Metrics and platform-specific availability

Outcome: match reference metric selection, units, collection, and availability
on supported Linux and macOS configurations, including unavailable and
permission-restricted counters.

Dependencies: a platform-by-platform reference audit and the export contracts
from increment 3. Platform access may constrain what can be tested locally.

Decide before implementation: expected behavior when a metric is unavailable or
access is denied, acceptable measurement bounds, and how to exercise restricted
paths without assuming hardware-counter access.

### 5. Presentation, diagnostics, and scientific additions

Outcome: match agreed reference presentation and diagnostics while retaining
confidence intervals and Cohen's d, and establish a path for further
scientifically grounded capabilities.

Dependencies: the preceding behavior, metrics, and export decisions, plus a
comparison of terminal and non-terminal output.

Decide before implementation: presentation and availability of the retained
statistics, their relationship to reference-compatible output and exports,
and the wording and scope of any scientific differences. Document and test
each agreed difference; do not assume the additions are opt-in.

## Verification requirements

- Build hyperfine from the pinned commit and run a reproducible differential
  suite against it alongside hyperfart's existing `make test` suite. Record
  source URL, commit, build commands, compiler versions, and binary provenance.
- Exercise Linux and macOS, terminal and non-terminal cases where relevant,
  and available, unavailable, and permission-restricted metrics. Record OS,
  architecture, test commands, configuration, results, and gates not run.
- Compare deterministic behavior such as argument handling, exits, child
  observations, and export structure directly. Compare timing and resource
  measurements by their semantics and appropriate bounds; separate executions
  do not need identical measured values.
- Make scientifically motivated behavioral differences explicit decisions with
  tests and documentation. Record any other approved compatibility exceptions
  with their scope and evidence.

For this documentation increment, `make build` and the macOS probes above were
run. The application test suite, Linux differential checks, and a build of the
pinned reference were not run.
