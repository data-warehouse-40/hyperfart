---
name: hyperfart
description: |
  Use when benchmarking commands with hyperfart, designing benchmark runs,
  or interpreting hyperfart console reports, JSON exports, and
  hyperfart-plot summaries. Covers execution modes, lifecycle commands,
  environment overrides, parameters, metrics, host conditions, statistical
  outputs, and reporting rules for hyperfart 0.1.0. hyperfine 2.0.0 at
  commit c5161524980522320c7d3425e714cc0965a869a5 is the compatibility
  reference.
---

# hyperfart

Behavior summarized here is documented in `docs/usage.md`, `docs/output.md`,
`docs/measurement.md`, and `docs/mcp.md` for hyperfart 0.1.0. hyperfine 2.0.0
at commit `c5161524980522320c7d3425e714cc0965a869a5` is the compatibility
reference.

## Benchmarking method

### Execution modes

- Direct mode is the default (`--shell=none` or `-N`). When no shell selector
  was given, the direct-mode guard checks each expanded command and rejects a
  first token that starts with a variable assignment (`NAME=...`) and unquoted
  standalone operators `&&`, `||`, `|`, `;`, `>`, `>>`, and `<`, exiting 1 with
  a diagnostic before calibration, export creation, or any run. Quoted, escaped,
  and attached operators such as `"&&"`, `\&\&`, and `hello>out` pass the
  guard. Explicit `-N` or `--shell=none` bypasses the guard and passes the text
  as literal argv.
- Shell mode uses `-S` or `--shell=default` (runs `sh` resolved through
  `PATH`), or `--shell=<value>` where `<value>` is a shell name, a path, or a
  command line such as `bash --norc`, split with the same quoting as direct
  commands. `--shell=default` selects `sh`, `--shell=none` selects direct
  execution, and repeating `--shell` uses the last value. Each positional
  argument is one command, and `--` ends option parsing.
- Lifecycle commands always use a shell: the selected shell in shell mode, or
  `sh` in direct mode.

### Lifecycle and environment

- Order per expanded benchmark: apply `--env`, run `--setup` once before
  warmup and prepare, then run `--prepare` before and `--conclude` after each
  warmup and recorded run, then run `--cleanup` once after recorded runs and
  restore the environment. Setup, prepare, conclude, cleanup, and shell
  calibration are outside the recorded timer bracket. Warmup runs are excluded
  from recorded counts, statistics, and automatic run selection.
- Lifecycle failures exit 1 with a `The <kind> command failed: ...` diagnostic.
  `--ignore-failure` does not apply to lifecycle commands.
- `--env` assignments are space-separated and support shell-style quoting with
  no shell expansion. Each word splits at its first `=` into `NAME=VALUE`;
  `NAME` must match `[A-Za-z_][A-Za-z0-9_]*`, `VALUE` may be empty and contain
  `=`, and duplicate names within one value keep the last assignment. Supply
  one occurrence for all expanded benchmarks or one per expanded benchmark.
  `--env ''` and `--env=` apply no overrides. Parameter placeholders in values
  are substituted without rescanning; a placeholder in any raw `--env` value
  marks that parameter as used. Substituted assignments prefix the display name
  when no explicit `--command-name` is given, with values shell-quoted (`''`
  for empty values, single quotes around values containing spaces or
  shell-special characters, and embedded single quotes written as `'\''`).
- Parameters: `-P VAR MIN MAX` scans the inclusive range and `-D DELTA` sets a
  positive step; only one scan is allowed, `-D` requires `-P` and conflicts
  with `-L`, integer scan applies when `MIN`, `MAX`, and step parse as base-10
  integers, an otherwise decimal scan requires `-D`, output values preserve
  the input decimal scale, and ranges above 100,000 values exit 1. `-L VAR
  VALUES` takes comma-separated values and repeats for a Cartesian product;
  `\,` becomes a comma, `\\` becomes a backslash, and other backslash pairs keep
  both characters. Positional commands are innermost in input order, parameter
  lists follow in CLI order with the last list outermost, and `-P` values
  ascend. `{name}` placeholders are substituted in command text, `--env`
  values, explicit names, and lifecycle text. An unused parameter appends
  ` (name = value, ...)` in definition order to the console and markup display
  names; an empty parameter name produces ` ( = value)`. CSV uses the base name
  without the unused suffix; JSON emits `name` only when the base name differs
  from `command` and includes sorted `parameters` and `environment` objects.
- `--ignore-failure` with no value, an empty value, or `all-non-zero` ignores
  non-zero exit codes and signal terminations. A comma-separated list of
  decimal exit codes ignores exactly those codes; whitespace around each code
  is trimmed and codes outside 0..255 are parsed as 32-bit signed integers.
  Signals count as `128 + signal`, so a listed `137` accepts SIGKILL. Only the
  equals form carries a mode, and the option may appear once. Spawn and wait
  errors and lifecycle failures are not affected. Accepted failures remain in
  measurements with the actual exit code (or `128 + signal`) and produce the
  stderr warning `  Warning: Ignoring non-zero exit code.` once per command
  when at least one recorded failure was ignored; ignored warmup failures
  alone do not print it. Warnings do not change exit status.
- `--command-name NAME` is repeatable. With parameter options one name applies
  to every expanded benchmark (otherwise the name count must equal the expanded
  count); without parameter options names apply to positional commands in
  order. Placeholders are substituted. An explicit name is the base display
  name with no environment prefix; console and markup exports append the
  unused-parameter suffix, and JSON emits `name` when the base name differs
  from `command`.

### Run counts and auto-selection

- `--runs N` (`-r`) records exactly `N` runs and is the choice for reproducible
  comparisons; it conflicts with `--min-runs` and `--max-runs` at parse time
  with exit 2.
- Without `--runs`, automatic selection runs an initial recorded run at
  iteration `0` (with its preparation and conclusion), then computes
  `floor(min_benchmarking_time / (initial_wall + executor_overhead +
  preparation_overhead + conclusion_overhead))`, where executor overhead is
  the calibrated shell startup in shell mode and zero in direct mode. The
  selected count is `clamp(max(ratio, min), max)` with `--min-runs` default 10,
  `--max-runs` default unbounded, and hidden `--min-benchmarking-time` default
  3.0 s. The remaining `count - 1` recorded runs use iterations `1..count-1`.
  No low-run warning is printed for explicit, automatic, or bounded
  selections. Prefer explicit `--runs` and `--warmup` when comparing conditions
  so the run count and wall time are predictable.

### Metrics and exports

- `--metrics` accepts one preset or a comma-separated list of `metric` or
  `metric:unit` elements. Presets are `default` (wall clock and peak memory),
  `time` (wall clock, CPU, user, and system time), and `all` (available metrics
  for the selected execution mode and platform). Metric names are
  `time_wall_clock`, `time_cpu`, `time_user`, `time_system`,
  `memory_peak_resident`, `cpu_cycles`, `instructions`, `cache_references`,
  `cache_misses`, and `branch_misses`. Time units are `ns`, `us`/`µs`, `ms`,
  `s`, `min`, `h`; memory units are `B`, `kB`, `MB`, `GB`, `TB`, `KiB`, `MiB`,
  `GiB`, `TiB`; counter units are `count`, `k`, `M`, `B`. Order is preserved
  and the first selected metric is primary. JSON includes all collected metrics
  in base units (seconds, bytes, counts) and uses the first selected metric as
  `primary_metric`; CSV exports all selected metrics; markup exports use the
  first selected metric.
- Hardware counters (`cpu_cycles`, `instructions`, `cache_references`,
  `cache_misses`, `branch_misses`) are collected only for recorded direct-mode
  benchmark runs on Linux x86_64 and AArch64; warmup runs, lifecycle commands,
  shell calibration, and shell-mode benchmarks do not collect counters. Before
  any guard, export, or calibration action, an explicit counter selection that
  is unavailable for the selected mode or platform exits 1 with one of these
  pre-run diagnostics: `Metric '<name>' is unavailable when a shell is
  enabled` with a shell, `Metric '<name>' is unavailable on this platform` on
  an unsupported platform, or `Metric '<name>' is unavailable on macOS` for
  `cache_references`, `cache_misses`, and `branch_misses` on macOS. When
  collection fails during an otherwise supported direct-mode run because of
  hardware permissions or support, an explicit counter selection exits 1
  immediately after the first recorded run with `Metric '<name>' is
  unavailable for '<command line>'. Check platform support and
  hardware-counter permissions.` Under `--metrics all`, an unavailable metric
  is marked incomplete and omitted from the report, from CSV columns when
  unavailable across all results, from markup primary selection (wall clock
  remains primary), and from JSON measurements and summary entries.
  Permission-denied collection was measured on Linux x86_64 under a seccomp
  filter returning `EACCES` from `perf_event_open` with `perf_event_paranoid`
  at 2; the filter does not exercise kernel-side capability, cgroup, or
  paranoid checks.
- `--export-json FILE` writes schema version 2 with top-level keys
  `schema_version`, `metadata`, `primary_metric`, and `results`. Metadata holds
  `hyperfart_version` (`0.1.0`), `start_time` (UTC RFC 3339 with seconds), and
  `platform` (`os`, `architecture`). Each result holds `command`, optional
  `name`, `measurements`, optional `parameters`, optional `environment`, and
  `summary`; measurement metric order is fixed and counters are omitted when
  absent for a run. Summary keys are sorted alphabetically and a metric appears
  only when complete across every recorded run.
- `--summary-json FILE` on `hyperfart-plot` writes schema
  `hyperfart-plot-summary/v1` with top-level keys `schema`, `tool`,
  `tool_version`, `files`, and optional `comparison` or `parametrized` blocks.
  A file entry records `path`, `schema_version`, `version_provider`, `version`,
  `metric`, `metric_label`, and `commands`; a command entry records `index`,
  `display_name`, `count`, `mean`, `stddev`, `median`, `min`, `max`,
  `ci95_lower`, `ci95_upper`, `outliers`, `percentiles`, `welch`, and
  `cohens_d`. The first command has `welch` and `cohens_d` `null`; non-finite
  optional values emit `null`. A `comparison` block has `metric`,
  `metric_label`, `commands`, and `files` with `path`, `label`, and `means` per
  file; a `parametrized` block has `metric`, `metric_label`, `parameter_name`,
  and `files` with `path`, `label`, and `points` (`display_name`, `parameter`,
  `mean`, `stddev`) per file. Repeated `--metric` values produce file-major,
  metric-major file entries and reject comparison and parametrized blocks.
  Summary JSON contains no timestamps, host metadata, or random data; repeated
  runs on the same inputs are byte-identical.
- Use `--style none` for machine-readable runs. It suppresses the console
  report on stdout while warnings remain on stderr and stdout exporters still
  emit.

## Load avoidance and host conditions

- Run benchmarks on a quiet host and avoid concurrent CPU, I/O, or network
  work and concurrent benchmarks. Shared-host load and scheduling noise affect
  recorded times, resource use, and dispersion.
- Record host and kernel version, CPU model, logical CPUs, memory, readable
  CPU frequency and governor if available, load averages, and container limits
  when present. The repository's measurement procedure records host, kernel,
  CPU model, logical CPUs, `MemTotal`, readable `scaling_cur_freq`, and
  per-block load averages, and leaves CPU governor, frequency, affinity, cache
  state, and `perf_event_paranoid` unchanged and does not drop caches.
- `hyperfart-mcp` `benchmark` serializes calls through a host mutex at
  `<base>/hyperfart-mcp-<uid>-benchmark.lock`, where `<base>` is `TMPDIR` when
  non-empty and otherwise `/tmp`, and `<uid>` is the decimal real user id from
  `getuid()`. The server opens the path with
  `O_CREAT|O_RDWR|O_CLOEXEC|O_NOFOLLOW` and mode `0600` and takes a nonblocking
  `flock(LOCK_EX|LOCK_NB)` before host-load capture and spawn, holding the
  descriptor for the whole benchmark and releasing it on every path.
  Contention (`EWOULDBLOCK` or `EAGAIN`) returns `benchmark_busy` naming the
  lock path and does no host-load capture or spawn. The mutex coordinates only
  `hyperfart-mcp` benchmark calls that share the same user and `TMPDIR`; it does
  not coordinate with the `bin/hyperfart` CLI or external tools, and a different
  `TMPDIR` or uid uses a different lock. The kernel owns the `flock`, so a
  stale 0-byte lock file is reused and not treated as held.
- `hyperfart-mcp` `benchmark` reports `hostLoad.source` as `/proc/loadavg` when
  at least one sample parsed and `null` otherwise. `before` is captured after
  acquiring the mutex and before spawning hyperfart; `after` is captured after
  hyperfart and its process group are cleaned up or reaped and before releasing
  the mutex. Each sample is either the six-field object (`load1`, `load5`,
  `load15` numbers; `running`, `total`, `lastPid` integers) or `null` when
  `/proc/loadavg` cannot be read or parsed. Host load is reported only on
  successful results.
- `timeoutSeconds` bounds the single hyperfart invocation from before spawn
  through reap (1 to 60 seconds, default 30). The server retains at most
  4,194,304 bytes (4 MiB) of stdout and 65,536 bytes (64 KiB) of stderr;
  exceeding either limit terminates the process group and returns
  `benchmark_failed`. Error diagnostics use at most the first 2,048 bytes of
  stderr with trailing whitespace trimmed. Descendants that call `setsid()` or
  `setpgid()` escape the process group.
- Warnings on stderr are preceded by a line containing one space, and each
  warning line starts with two spaces and `Warning: `:
  - Fast-shell warning when the wall-clock metric is selected in shell mode
    outside debug mode and the minimum wall time is below 5 ms. The warning
    states that shell startup calibration cannot be more precise than that
    limit; use `-N`/`--shell=none` or direct mode for short commands.
  - Initial-run outlier warning when the first recorded sample is a positive
    outlier for the primary metric. Filesystem caches or first-run effects can
    cause it; warmup runs or `--prepare` can fill caches before recording.
  - Ignored-failure warning once per command with at least one ignored recorded
    failure.
- Warmup runs and page cache state affect results. `--show-output` inherits
  child stdout and stderr and increases benchmark time, so use it for debugging
  or when benchmarking output speed. `--output null` is the default, `pipe`
  drains child stdout through a pipe, `inherit` leaves streams inherited, and a
  file path truncates and rewrites the file on each child launch; the policy
  changes the work the child performs and therefore the timing.
- Hardware-counter measurements depend on platform support and permission
  checks (`perf_event_open`), cover only recorded direct-mode runs, are not
  collected for lifecycle or shell calibration commands, and can be absent per
  run. The repository's counter probe covers x86_64 and AArch64 seccomp denial
  only and does not test kernel capability or cgroup controls.

## Interpreting statistics and failures

### Summary statistics and confidence intervals

- Mean is the sum of samples divided by n; median sorts a copy and averages the
  two middle values when n is even; sample standard deviation uses divisor
  n - 1 in two passes around the mean; min and max are the sample extremes.
  For one sample the internal standard deviation is 0, JSON `stddev` is `null`,
  and CSV and markup exports omit the standard deviation.
- The console report and `hyperfart-plot` print the two-sided 95% Student t
  confidence interval on the mean as
  `mean +/- t_critical_95(n - 1) * sample_stddev / sqrt(n)`. The
  `t_critical_95` factor uses a standard two-sided 95% Student t table for df 1
  through 30 and the Cornish-Fisher expansion above 30: with
  `z = 1.959963984540054`,
  `t = z + (z^3 + z)/(4*df) + (5*z^5 + 16*z^3 + 3*z)/(96*df^2)`. The interval
  prints `N/A` when n < 2 and is not clamped to zero.
- The median resists skew and heavy tails because it depends on the middle of
  the sorted samples rather than extreme magnitudes; report it with dispersion
  when samples are skewed.
- The console report prints `Outliers: <label> <count>[, ...]` with one count
  per complete selected metric, the primary metric `95% CI [<unit>]: <lower> ..
  <upper>`, and for commands after the first `Effect size vs first (Cohen's d):
  [+-]<value>` or `N/A`.

### Outliers

- A sample is an outlier when its modified z-score has absolute value
  `|x - median| / MAD > 1.4826 * 10.0`, where `MAD` is the median of
  `|x - median|` and is replaced by `epsilon(1.0_real64)` when zero. Outliers
  are counted and retained in statistics and samples; they are not dropped.
- The initial-run outlier warning fires when the first recorded sample's
  modified z-score is positive and above the threshold. For the wall-clock
  primary metric the message names file caches as a possible cause; for another
  primary metric it names the primary metric and its value.

### Comparison statistics

- For commands after the first, `hyperfart-plot` and the summary JSON report
  the two-sided Welch t-test with Welch-Satterthwaite degrees of freedom and a
  p-value from a regularized incomplete beta continued fraction bounded at 400
  iterations. Positive Welch `t` means the later command has a larger primary
  metric value than the first command. Welch `t`, `df`, and `p` print `N/A`
  (and emit `null` in summary JSON) when either sample has fewer than 2 values
  or the standard-error or degrees-of-freedom denominator is zero.
- Cohen's d is `(mean_current - mean_first) / sqrt(pooled_variance)`, where
  `pooled_variance = ((n1 - 1)*s1^2 + (n2 - 1)*s2^2)/(n1 + n2 - 2)` uses
  sample standard deviations. Positive d means the later command has a larger
  primary metric value: slower for time and more memory for
  `memory_peak_resident`. Cohen's d is `N/A` (and `null` in summary JSON) when
  either sample has fewer than 2 runs or pooled variance is zero. The first
  command has no effect value and emits `null` for `welch` and `cohens_d`.
- `hyperfart-plot --percentiles` prints type-7 quantiles (Hyndman-Fan linear
  interpolation with `h = 1 + (n - 1) * p`, `k = floor(h)`) as `P_05`, `P_25`,
  `P_75`, `P_95`, and `IQR = P_75 - P_25`; summary JSON always carries the same
  percentiles under `p05`, `p25`, `p75`, `p95`, and `iqr`.

### Exit statuses and warnings

- Exit status 0 is success, `--help`, and `--version`; exit status 1 is
  post-parse validation, guard, runtime, lifecycle, command, export, plot, and
  output failure; exit status 2 is parse, syntax, missing-value,
  repeated-option, conflict, and invalid-option error. Exit-1 diagnostics use
  `Error:` and exit-2 diagnostics use lowercase `error:`.
- Warnings on stderr do not change exit status. `--style none` suppresses the
  console report while warnings remain on stderr.

## Reporting rules

- Report the command or commands, `warmup` and `runs` (or that automatic
  selection chose the count), mode and shell, environment overrides,
  parameters, selected metrics, binary names, versions, sizes and sha256
  digests, build flags, host, kernel, CPU model, memory, load, and benchmark
  conditions. Include the sample count, dispersion or confidence interval, and
  the limits of the instruments used.
- Separate wall time, child CPU time, and peak RSS in any comparison. State
  what the instrument cannot see: Linux peak RSS includes an inherited-parent
  floor for small commands and is not calibrated in shell mode; shell mode
  subtracts 50-launch calibration means clamped at zero and does not calibrate
  memory; shared-host load and scheduling noise remain in the samples; hardware
  counters depend on permissions and platform support.
- Do not make unmeasured performance, size, memory, accuracy, or superiority
  claims. A measured statement applies only to the recorded host, binaries,
  build flags, commands, and conditions and does not support a general
  superiority claim across hosts, workloads, or platforms. Report null and
  negative results and state uncertainty and falsifiers.
- State that hyperfart is not anti-Rust and not anti-hyperfine, and that
  hyperfine 2.0.0 at commit `c5161524980522320c7d3425e714cc0965a869a5` is the
  compatibility reference.
- When citing repository records, cite the artifact hashes and provenance in
  the record. Do not compare means without dispersion or a confidence interval,
  do not drop outliers silently, do not treat statistical significance as
  practical significance, and report run-to-run repeatability when drawing
  conclusions.

## Drift pins and commands

Binary version, schema, and command pins are checked by
`test/test_hyperfart_skill.py` and apply on every toolchain. Size and sha256
byte pins are scoped to the recorded `byte_pins.toolchain`, so a different
compiler does not fail the gate; on a different or undetected toolchain the
check reports the scoped byte-pin message and still validates versions,
commands, and schemas. Any binary or schema pin change requires updating this
file in the same change.

<!-- hyperfart-drift-contract -->
```json
{
  "export_schema_version": 2,
  "plot_summary_schema": "hyperfart-plot-summary/v1",
  "byte_pins": {
    "toolchain": "GNU Fortran (Solus) 15.2.1 20260604",
    "scope": "recorded-toolchain-only"
  },
  "binaries": {
    "hyperfart": {
      "version": "hyperfart 0.1.0",
      "size": 398416,
      "sha256": "395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f"
    },
    "hyperfart-plot": {
      "version": "hyperfart-plot 0.1.0",
      "size": 298872,
      "sha256": "436257fb11066b48d7fc4d5560f4673b7e905f6a6970f9bb0993af6c3486a2c6"
    },
    "hyperfart-mcp": {
      "version": "hyperfart-mcp 0.1.0",
      "size": 287128,
      "sha256": "fecf71bcae4e0963fbc20872121408215aa73e65524b3ff0f58b713316d2f35c"
    }
  }
}
```

Drift-check commands:

<!-- hyperfart-drift-commands -->
```sh
./bin/hyperfart --style none --warmup 1 --runs 5 --export-json "$tmp/export.json" true
./bin/hyperfart --style none --warmup 1 --runs 5 --export-json "$tmp/compare.json" true
./bin/hyperfart-plot --summary-json "$tmp/summary.json" "$tmp/export.json"
./bin/hyperfart-plot --summary-json "$tmp/comparison.json" --comparison "$tmp/export.json" "$tmp/compare.json"
```
