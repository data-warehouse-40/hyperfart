# hyperfart

hyperfart benchmarks commands by direct execution or through a shell. It records
wall-clock time, child CPU time, and peak resident memory, then reports summary
statistics. The default report shows wall time and peak resident memory.

## Quick start

Build both binaries and run a basic benchmark:

```sh
make build
./bin/hyperfart 'sleep 0.05'
```

Pass each command as one argument. By default, hyperfart selects the recorded
run count automatically with a minimum of 10 runs, an unbounded maximum, and a
3.0 s minimum benchmarking time; it uses no warmup and direct execution without
a shell. Use `--runs N` to request an exact count. See
[usage](docs/usage.md) for the full option list, execution modes, lifecycle
commands, parameters, and failure behavior.

Shell mode, parameter expansion, and export:

```sh
./bin/hyperfart --warmup 2 --runs 20 'sleep 0.05' 'sleep 0.10'
./bin/hyperfart -S --runs 10 'printf hello | wc -c'
./bin/hyperfart -L delay 0.05,0.10 'sleep {delay}'
./bin/hyperfart --export-json=results.json 'sleep 0.05'
```

Child output is suppressed by default; use `--show-output` to inherit it. The
console report uses the hyperfine table layout and retains labeled outlier
counts, a 95% confidence interval on the primary metric, and a Cohen's d
effect-size line after the first command. `--style` selects the output style
(`auto`, `basic`, `full`, `nocolor`, `color`, or `none`). Use
`./bin/hyperfart --help` for the CLI synopsis.

Summarize exported JSON with the companion binary, which needs no external
runtime tools:

```sh
./bin/hyperfart --runs 5 --export-json=results.json 'sleep 0.05'
./bin/hyperfart-plot results.json
./bin/hyperfart-plot --metric memory_peak_resident results.json
./bin/hyperfart-plot --reference-metrics --histogram --svg memory.svg results.json
./bin/hyperfart-plot --percentiles --summary-json summary.json results.json
```

`hyperfart-plot` reads hyperfine 2.0 and hyperfart schema-version-2 JSON exports
and computes summary statistics and Welch t-tests against the first command in
each file. It prints deterministic terminal summaries and charts and writes SVG,
HTML, and summary JSON output. See
[usage](docs/usage.md#hyperfart-plot) for chart, binning, progression, whisker,
comparison, parametrized, percentile, and exit-status details.

## Install

`make install` installs under `/usr/local` by default. Set `PREFIX` to choose
another prefix, such as `make install PREFIX=/opt/hyperfart`, and set `DESTDIR`
to stage the installation into a target root, such as
`make install DESTDIR=/tmp/stage PREFIX=/usr/local`. The target builds the
binaries when needed and installs:

- `$(PREFIX)/bin/hyperfart`, mode 0755
- `$(PREFIX)/bin/hyperfart-plot`, mode 0755
- `$(PREFIX)/bin/hyperfart-mcp`, mode 0755
- `$(PREFIX)/share/man/man1/hyperfart.1`, mode 0644
- `$(PREFIX)/share/man/man1/hyperfart-plot.1`, mode 0644
- `$(PREFIX)/share/man/man1/hyperfart-mcp.1`, mode 0644
- `$(PREFIX)/share/bash-completion/completions/hyperfart`, mode 0644
- `$(PREFIX)/share/bash-completion/completions/hyperfart-plot`, mode 0644
- `$(PREFIX)/share/bash-completion/completions/hyperfart-mcp`, mode 0644
- `$(PREFIX)/share/zsh/site-functions/_hyperfart`, mode 0644
- `$(PREFIX)/share/zsh/site-functions/_hyperfart-plot`, mode 0644
- `$(PREFIX)/share/zsh/site-functions/_hyperfart-mcp`, mode 0644
- `$(PREFIX)/share/fish/vendor_completions.d/hyperfart.fish`, mode 0644
- `$(PREFIX)/share/fish/vendor_completions.d/hyperfart-plot.fish`, mode 0644
- `$(PREFIX)/share/fish/vendor_completions.d/hyperfart-mcp.fish`, mode 0644

The [man page](doc/hyperfart.1), [hyperfart-plot man page](doc/hyperfart-plot.1),
and [hyperfart-mcp man page](doc/hyperfart-mcp.1) are installed with the prefix;
view them with `man hyperfart`, `man hyperfart-plot`, and `man hyperfart-mcp`
after installation, or with `man -l doc/hyperfart.1`,
`man -l doc/hyperfart-plot.1`, and `man -l doc/hyperfart-mcp.1` from the source
tree. Bash, zsh, and fish completions for all three binaries are installed in
the prefix completion
directories. Install commands write only under the staged or target root, and
staging under `DESTDIR` does not require root. See [usage](docs/usage.md) for
detailed binary and install behavior.

## Supported platform

The supported platform is Linux with glibc on x86-64 or AArch64. macOS support
code is retained in the tree; macOS is not supported and is not built in
required CI, and macOS behavior is measured by the committed attempt 2
differential report `bench/differential-macos-arm64.json`.

Building requires Make, a C compiler, and GNU Fortran with Fortran 2023 support;
tests also require Python 3. The build was tested with GNU Fortran (Solus)
15.2.1 20260604 on Linux.

```sh
make build
make test
```

`make build` produces `bin/hyperfart` and the companion `bin/hyperfart-plot`,
built with `-std=f2023 -Wall -Wextra -I src`. Tests include unit and integration
checks; the Fortran test modules and programs are compiled with `-fcheck=all`.
Two development-only gates verify that product sources are only C and Fortran
files, that both binaries are ELF executables linking only glibc, the GNU
Fortran runtime, and the loader, that both start with `PATH=/nonexistent`, and
that Python scripts under `test/` and `bench/` import only standard-library or
repository-local modules.

## Project statement

hyperfart is not anti-Rust and not anti-hyperfine. Hyperfine is the
compatibility reference and an excellent tool. The project measures
compatibility against hyperfine 2.0.0 at commit
`c5161524980522320c7d3425e714cc0965a869a5`; the differences found so far are
recorded in [docs/compatibility.md](docs/compatibility.md).

The choice to implement hyperfart in Fortran is a separate, good-humored
position. The project argues against the assumption that everything is better
in Rust, and that languages such as Fortran deserve much more attention for
what they are good at. This position is not an attack on Rust, hyperfine, or
their users.

Measured comparisons apply only to the recorded host, binaries, build flags,
commands, and conditions. The record covers those binaries, workloads, host, and
conditions only and does not support a general superiority claim across hosts,
workloads, or platforms. The recorded results and limits are in
[Measured record](#measured-record),
[Measurement](docs/measurement.md#current-tree-measurement-record), and
[Compatibility](docs/compatibility.md).

## Documentation and reading order

Read the user documentation in this order:

1. <a id="direct-mode-shell-syntax-guard"></a><a id="parameters-and-preparation"></a><a id="shell-mode"></a>[Usage](docs/usage.md): options, execution modes, lifecycle commands, parameters, and failures.
2. <a id="report"></a><a id="export"></a>[Output](docs/output.md): console report, units, and JSON, CSV, Markdown, AsciiDoc, and org-mode exports.
3. [Measurement](docs/measurement.md): timing, calibration, resource usage, statistics, current-tree records, accuracy records, and platform caveats.
4. <a id="divergences-from-hyperfine"></a>[Compatibility](docs/compatibility.md): hyperfine compatibility, divergences, and explicit exceptions.
5. [Findings](docs/FINDINGS.md): tracked deferrals, compatibility exceptions, the `STATE.md` ledger gap, and closed findings with recorded evidence.
6. [MCP server](docs/mcp.md): stateless `2026-07-28` stdio protocol, read-only metric and schema discovery, summarize and compare export artifacts, benchmark runs, and deferred increments.

For automation and agent contracts, see [Output for agents](docs/output.md#for-agents): non-interactive defaults, JSON schemas, exit codes, and verified error examples.

Reference pages and licenses:

- [hyperfart man page](doc/hyperfart.1)
- [hyperfart-plot man page](doc/hyperfart-plot.1)
- [hyperfart-mcp man page](doc/hyperfart-mcp.1)
- [MIT License](LICENSE-MIT)
- [Apache License 2.0](LICENSE-APACHE)

## Measured record

Under the recorded conditions, `bin/hyperfart` is 398,416 bytes, sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`, stripped,
built with `make clean && make build` and flags `-std=f2023 -Wall -Wextra -I src
-Os`. The pinned reference path is
`reference/hyperfine-2.0.0/target/release/hyperfine`; the reference binary is
1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, hyperfine
2.0.0 at pin `c5161524980522320c7d3425e714cc0965a869a5`, built with
`cargo +1.99.1 build --release --locked`. Recorded artifacts that pre-date the
stable path name `/tmp/hf-ref-impl/target/release/hyperfine` as recorded
historical provenance. `bin/hyperfart` is 992,120 bytes
smaller (28.65% of the reference binary size, -71.35%). `bin/hyperfart-plot` is
298,872 bytes, sha256
`436257fb11066b48d7fc4d5560f4673b7e905f6a6970f9bb0993af6c3486a2c6`. The shipped
set is 697,288 bytes, 50.15% of the reference binary size; this comparison sums
two candidate binaries against the reference binary alone.

Canonical artifacts:

- Scoreboard: `bench/scoreboard-linux-x86_64.json`, 2,962,565 bytes, sha256
  `bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`,
  `provenance.all_checks_passed: true`, twelve workloads with n=10 samples and 1
  discarded warmup per workload and tool. Under the recorded conditions on the
  recorded host, this single run records lower parent user-space instruction
  counts on all twelve workloads (-2.92% on `debug_report` to -82.09% on
  `shell_sleep005_r10`) and lower wall time on all twelve workloads (-0.06% on
  `direct_sleep005_r10` to -18.62% on `debug_report`). Conditions, workload
  commands, and the full 12-row table are in the [current-tree measurement
  record](docs/measurement.md#current-tree-measurement-record).
- Accuracy: `bench/accuracy-linux-x86_64.json`, 856,927 bytes, sha256
  `d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`,
  `host_baseline_status.satisfies_phase_2_host_baseline_refresh: true`, bound to
  scoreboard `bfb0e620...`. This is a single run; conditions, cases, and
  instrument limits are in [Accuracy suite](docs/measurement.md#accuracy-suite).
- Differential: `bench/differential-linux-x86_64.json`, 962,992 bytes, sha256
  `b2bfba4d2b4ebbeecd75789b753129217ca8409b1ebdc2ee7c8772f7fc36b25c`, 332 probes
  (236 match, 94 diverge, 2 unavailable, 0 nondeterministic). The committed
  macOS attempt 2 report is `bench/differential-macos-arm64.json`, 910,442
  bytes, sha256
  `2715e3037fc4ad3255ad02165c98223ff8da0a6838e2e02589d3dbd165867b33`, 333 probes
  as recorded before placeholder removal (228 match, 92 diverge, 7 unavailable,
  6 nondeterministic), with the 92 divergences mapped under the five existing
  classes and the 6 nondeterministic probes accepted as a single-run macOS
  timing-variance limit under the attempt 2 host conditions.
- Baseline: `bench/baseline-phase-2-current-tree-linux-x86_64.json`, 173,644
  bytes, sha256
  `80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`.
- F25 experiment: `bench/sleep002-f25-linux-x86_64.json`, 530,709 bytes, sha256
  `b0adb8540ee1dd2afcef3b1fafc5e17e745f70f235f1c0ca8a3b35ee060fc33b`, valid with
  closure-rule outcome `keep_open`.

Historical repeatability uses unchanged artifacts: four 11-workload scoreboard
runs (`6a41187...`, repeat 4 `823ac135...`, repeat 5 `b6b1cb20...`, repeat 6
`f9e3bf81...`) and three accuracy runs bound to `6a41187...` (`9aaf1c7e...`,
repeat 4 `1c14937f...`, repeat 5 `d4429d5b...`). Candidate parent instructions
are below reference on all eleven workloads in each of the four scoreboard runs
(44 of 44 workload-run pairs). Candidate wall is below reference in all four
runs on eight workloads; wall signs are mixed on `shell_sleep005_r10`,
`export_csv`, and `export_orgmode`, and no general speed claim follows. F23 and
F24 were closed on the recorded architect decisions; repeat 6 remains valid and
retained, and the historical four-run record and canonical artifacts are
unchanged. See the [historical repeat
record](docs/measurement.md#phase-1-increment-5-record-repeatability-record-completion-and-f24-disposition)
and the [F24 experiment
record](docs/measurement.md#phase-1-increment-22-record-export_orgmode-wall-experiment-and-f24-closure).
Older 10-workload scoreboard and accuracy records remain historical and are not
mixed into these tables. The F24 experiment artifact is
`bench/orgmode-wall-f24-linux-x86_64.json`, 283,829 bytes, sha256
`af9c396796b7e4eb1f9bec7f7e4facc5afc0f7f5897b64356b13a7d7cb37171b`.

The F12 and F13 closure evidence is in [Findings](docs/FINDINGS.md), the
[F12 closure
record](docs/measurement.md#decimal-formatting-redesign-and-scoreboard-refresh),
and the [F13 closure
record](docs/measurement.md#debug-report-iteration-environment-skip-and-artifact-refresh).

F10 and F25 are closed; F3 closed; F23, F24, F26, F27, F28, F29, and F30 closed. See
[Findings](docs/FINDINGS.md) for the register and evidence.

This record covers the recorded host, binaries, build flags, commands, and
conditions only and does not support a general superiority claim across hosts,
workloads, or platforms. Limits and scope caveats are recorded in the
[current-tree measurement
record](docs/measurement.md#current-tree-measurement-record) and
[Compatibility](docs/compatibility.md).

## License

hyperfart is dual-licensed under the MIT License or the Apache License 2.0, at
your option (SPDX: `MIT OR Apache-2.0`). This is the same dual-license choice as
hyperfine. The license texts are in [LICENSE-MIT](LICENSE-MIT) and
[LICENSE-APACHE](LICENSE-APACHE). The source repository is
https://github.com/data-warehouse-40/hyperfart.
