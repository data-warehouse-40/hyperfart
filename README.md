# hyperfart

hyperfart is a command-line benchmarking tool written in Fortran 2023. It
measures commands in direct mode or through a shell and reports wall-clock
time, CPU time, peak resident memory, and optional hardware counters, with
confidence intervals, Cohen's d, and outlier counts. It is a compatible
reimplementation of [hyperfine](https://github.com/sharkdp/hyperfine) 2.0.0 and
ships three small binaries with no runtime dependency beyond glibc, libgcc,
libgfortran, and libm.

```console
$ hyperfart --runs 5 'sleep 0.05' 'sleep 0.10'
Benchmark 1: sleep 0.05 (5 runs)
                mean     ±       σ          min     …     max
  Wall Time     53.2 ms  ±     5.9 ms      50.5 ms  …    63.9 ms
  Memory         4.1 MiB ±     0.1 MiB      3.9 MiB …     4.2 MiB
Outliers: Wall Time 1, Memory 2
95% CI [ms]: 45.844493 .. 60.609917

Benchmark 2: sleep 0.10 (5 runs)
                mean     ±       σ          min     …     max
  Wall Time    100.6 ms  ±     0.1 ms     100.4 ms  …   100.8 ms   +89.0% (1.9x slower)
  Memory         4.2 MiB ±     0.0 MiB      4.1 MiB …     4.2 MiB   +1.0%
Outliers: Wall Time 0, Memory 1
95% CI [ms]: 100.454730 .. 100.788167
Effect size vs first (Cohen's d): +11.27
```

*(Timings depend on the host.)*

## Features

- Direct execution by default, `-S` for shell syntax; warmup,
  prepare/setup/conclude/cleanup, parameter scans and lists, failure handling.
- Report table with outlier counts, 95% confidence interval, Cohen's d, and
  selectable styles.
- Exports to JSON, CSV, Markdown, AsciiDoc, and org mode.
- `hyperfart-plot`: summary statistics, Welch t-test, percentiles, and
  terminal, SVG, and HTML charts; reads hyperfine 2.0 and hyperfart JSON
  exports without external runtime tools.
- `hyperfart-mcp`: a stateless MCP `2026-07-28` stdio server for AI agents.
- Man pages, bash/zsh/fish completions, and `make install`.

## Quick start

Requires Make, a C compiler, and GNU Fortran with Fortran 2023 support.

```sh
make build
./bin/hyperfart 'sleep 0.05'
./bin/hyperfart --warmup 2 --runs 20 'sleep 0.05' 'sleep 0.10'
./bin/hyperfart -S --runs 10 'printf hello | wc -c'
./bin/hyperfart -L delay 0.05,0.10 'sleep {delay}'
./bin/hyperfart --export-json=results.json 'sleep 0.05'
```

By default hyperfart chooses the run count automatically (minimum 10 runs,
3.0 s minimum benchmarking time, no warmup); `--runs N` sets an exact count.
Child output is suppressed unless `--show-output` is passed. See the
[usage guide](docs/usage.md) for all options, lifecycle commands, parameters,
and failure handling.

Summarize and plot an export with no external runtime tools:

```sh
./bin/hyperfart-plot results.json
./bin/hyperfart-plot --reference-metrics --histogram --svg memory.svg results.json
./bin/hyperfart-plot --percentiles --summary-json summary.json results.json
```

## Charts

These SVG charts are generated from the committed
[plot-demo.json](docs/examples/plot-demo.json) export with the commands shown;
timings depend on the host.

![Wall time histogram](docs/images/plot-histogram.svg)

```sh
./bin/hyperfart-plot --histogram --bins 5 --title "Wall time histogram: sh 80 forks / sh 120 forks" --svg docs/images/plot-histogram.svg docs/examples/plot-demo.json
```

![Wall time whisker](docs/images/plot-whisker.svg)

```sh
./bin/hyperfart-plot --whisker --sort-by median --labels "sh 80 forks,sh 120 forks" --title "Wall time whisker: sh 80 forks / sh 120 forks" --svg docs/images/plot-whisker.svg docs/examples/plot-demo.json
```

![Wall time progression](docs/images/plot-progression.svg)

```sh
./bin/hyperfart-plot --progression --title "Wall time progression: sh 80 forks / sh 120 forks" --svg docs/images/plot-progression.svg docs/examples/plot-demo.json
```

For agents, `bin/hyperfart-mcp` exposes `list_metrics`, `summarize`,
`compare`, and `benchmark`; see the [MCP server](docs/mcp.md) and the
[hyperfart skill](skills/hyperfart/SKILL.md).

## Install

```sh
make install                    # /usr/local
make install PREFIX=/opt/hyperfart
make install DESTDIR=/tmp/stage PREFIX=/usr/local
```

`make install` builds and installs `hyperfart`, `hyperfart-plot`, and
`hyperfart-mcp`, their man pages (`man hyperfart`, `man hyperfart-plot`,
`man hyperfart-mcp`), and bash, zsh, and fish completions under `PREFIX`.
Staging under `DESTDIR` does not require root. Details are in the
[usage guide](docs/usage.md).

## Documentation

- [Usage](docs/usage.md): options, modes, lifecycle commands, parameters, failures.
- [Output](docs/output.md): report, units, export formats, agent contract.
- [MCP server](docs/mcp.md): tools, resources, limits, non-goals.
- [Measurement](docs/measurement.md): methodology, records, and caveats.
- [Compatibility](docs/compatibility.md): hyperfine 2.0.0 compatibility and exceptions.
- [Findings](docs/FINDINGS.md): decisions, non-goals, closure evidence.
- Man pages: [hyperfart](doc/hyperfart.1), [hyperfart-plot](doc/hyperfart-plot.1), [hyperfart-mcp](doc/hyperfart-mcp.1).

## Supported platform

Linux with glibc on x86-64 or AArch64. macOS support code is retained and
measured in `bench/differential-macos-arm64.json`, but macOS is not supported
in required CI. Windows is out of scope.

`make build` compiles with `-std=f2023 -Wall -Wextra -I src`; `make test` runs
the full gate (tests also require Python 3).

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
commands, and conditions and do not support a general superiority claim across
hosts, workloads, or platforms. The recorded results and limits are in
[Measurement](docs/measurement.md#current-tree-measurement-record) and
[Compatibility](docs/compatibility.md).

## Measured record

Under the recorded conditions, `bin/hyperfart` is 398,416 bytes, 28.65% of the
1,390,536-byte reference binary, and the canonical 12-workload scoreboard
records lower parent user-space instruction counts and lower wall time than
hyperfine 2.0.0 in that run; repeated runs and limits are recorded in the
docs. The shipped set of three binaries is 1,025,472 bytes, 73.75% of the
reference binary. Full tables, artifact hashes, variance, and instrument
limits are in
[Measurement](docs/measurement.md#current-tree-measurement-record) and
[Findings](docs/FINDINGS.md).

## License

hyperfart is dual-licensed under the MIT License or the Apache License 2.0, at
your option (SPDX: `MIT OR Apache-2.0`), the same choice as hyperfine. The
license texts are in [LICENSE-MIT](LICENSE-MIT) and
[LICENSE-APACHE](LICENSE-APACHE). The source repository is
https://github.com/data-warehouse-40/hyperfart.
