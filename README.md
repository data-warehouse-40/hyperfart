# hyperfart

hyperfart benchmarks commands by direct execution or through a shell. It records
wall-clock time, child CPU time, and peak resident memory, then reports summary
statistics. The default report shows wall time and peak resident memory.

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

The project makes no measured size, speed, or memory superiority claim over
hyperfine. Size, speed, and memory comparisons are goals or hypotheses to be
measured against the pinned reference with recorded binary hashes, build
flags, host, load, commands, sample counts, and variance.

## Build and test

The supported platform is Linux with glibc on x86-64 or AArch64. macOS support
code is retained in the tree while macOS is deferred: macOS is not supported,
not built in CI, and not verified against the reference. Building requires Make,
a C compiler, and GNU Fortran with Fortran 2023 support; tests also require
Python 3. The build was tested with GNU Fortran (Solus) 15.2.1 20260604 on Linux.

```sh
make build
make test
```

The executable is `bin/hyperfart`; `make build` also builds the companion
`bin/hyperfart-plot`. Both are built with
`-std=f2023 -Wall -Wextra -I src`. `hyperfart-plot` reads hyperfine 2.0 and
hyperfart schema-version-2 JSON exports, computes summary statistics and
Welch t-tests against the first command in each file, prints a deterministic
terminal summary, and can print ASCII terminal histograms, progression charts,
box-and-whisker charts, cross-file comparison charts, and parametrized errorbar
charts or write a self-contained SVG or HTML histogram, progression, whisker,
comparison, or parametrized errorbar chart; see
[usage](docs/usage.md#hyperfart-plot). Tests include unit and integration
checks; the Fortran test modules and programs are compiled with `-fcheck=all`.
Two development-only gates verify that product sources are only C and Fortran
files, that both binaries are ELF executables linking only glibc, the GNU
Fortran runtime, and the loader, that both start with `PATH=/nonexistent`, and
that Python scripts under `test/` and `bench/` import only standard-library or
repository-local modules.

## Install

```sh
make install
```

`make install` installs under `/usr/local` by default. Set `PREFIX` to choose
another prefix, such as `make install PREFIX=/opt/hyperfart`, and set `DESTDIR`
to stage the installation into a target root, such as
`make install DESTDIR=/tmp/stage PREFIX=/usr/local`. The target builds the
binary when needed and installs:

- `$(PREFIX)/bin/hyperfart`, mode 0755
- `$(PREFIX)/bin/hyperfart-plot`, mode 0755
- `$(PREFIX)/share/man/man1/hyperfart.1`, mode 0644
- `$(PREFIX)/share/bash-completion/completions/hyperfart`, mode 0644
- `$(PREFIX)/share/zsh/site-functions/_hyperfart`, mode 0644
- `$(PREFIX)/share/fish/vendor_completions.d/hyperfart.fish`, mode 0644

The [man page](doc/hyperfart.1) is installed with the prefix; view it with
`man hyperfart` after installation or `man -l doc/hyperfart.1` from the source
tree. The install commands write only under the staged or target root, and
staging under `DESTDIR` does not require root.

## Usage

Pass each command as one argument. By default, hyperfart selects the recorded
run count automatically with a minimum of 10 runs, an unbounded maximum, and a
3.0 s minimum benchmarking time; it uses no warmup and direct execution without
a shell. Use `--runs N` to request an exact count:

```sh
./bin/hyperfart 'sleep 0.05'
./bin/hyperfart --warmup 2 --runs 20 'sleep 0.05' 'sleep 0.10'
```

Select shell mode for pipes and other shell syntax. Export results to a file or
expand a parameter across several benchmark commands:

```sh
./bin/hyperfart -S --runs 10 'printf hello | wc -c'
./bin/hyperfart --export-json=results.json 'sleep 0.05'
./bin/hyperfart -L delay 0.05,0.10 'sleep {delay}'
```

Child output is suppressed by default; use `--show-output` to inherit it. The
console report uses the hyperfine table layout and retains labeled outlier
counts, a 95% confidence interval on the primary metric, and a Cohen's d
effect-size line after the first command; `--style` selects the output style
(`auto`, `basic`, `full`, `nocolor`, `color`, or `none`). Use
`./bin/hyperfart --help` for the CLI synopsis.

Summarize exported JSON with the companion binary, which needs no external
runtime tools:

```sh
./bin/hyperfart --runs 5 --export-json=results.json 'sleep 0.05'
./bin/hyperfart-plot results.json
./bin/hyperfart-plot --metric memory_peak_resident results.json
./bin/hyperfart-plot --histogram --bins 20 results.json
./bin/hyperfart-plot --progression results.json
./bin/hyperfart-plot --progression --moving-average-width 5 results.json
./bin/hyperfart-plot --whisker results.json
./bin/hyperfart-plot --comparison results-a.json results-b.json
./bin/hyperfart-plot --parametrized results-a.json results-b.json
./bin/hyperfart-plot --svg histogram.svg results.json
./bin/hyperfart-plot --progression --svg progression.svg results.json
./bin/hyperfart-plot --whisker --svg whisker.svg results.json
./bin/hyperfart-plot --comparison --svg comparison.svg results-a.json results-b.json
./bin/hyperfart-plot --parametrized --svg parametrized.svg results-a.json results-b.json
./bin/hyperfart-plot --html histogram.html results.json
```

`hyperfart-plot` prints per-command summary statistics and two-sided Welch
t-tests and Cohen's d against the first command in each file. It prints
deterministic ASCII histograms with `--histogram`, deterministic ASCII
progression charts with `--progression`, deterministic ASCII box-and-whisker
charts with `--whisker`, a deterministic ASCII comparison of each command's
selected metric mean across input files with `--comparison`, and a
deterministic ASCII parametrized errorbar chart with `--parametrized`. It writes
a self-contained, deterministic SVG or HTML histogram, progression, or whisker
chart with `--svg FILE` or `--html FILE` for one input file, or a comparison or
parametrized errorbar chart for one or more input files; see
[usage](docs/usage.md#hyperfart-plot) for binning, progression, whisker,
comparison, and parametrized semantics, output limits, and exit statuses.

## Reference

Hyperfine is the compatibility reference and an excellent tool.

- <a id="direct-mode-shell-syntax-guard"></a><a id="parameters-and-preparation"></a><a id="shell-mode"></a>
  [Usage](docs/usage.md): options, execution modes, lifecycle commands,
  parameters, and failures.
- <a id="report"></a><a id="export"></a>[Output](docs/output.md): console
  report, units, and JSON, CSV, Markdown, AsciiDoc, and org-mode exports.
- [Measurement](docs/measurement.md): timing, calibration, resource usage,
  statistics, and platform caveats.
- <a id="divergences-from-hyperfine"></a>[Compatibility](docs/compatibility.md):
  hyperfine compatibility and divergences.
- [Findings](docs/FINDINGS.md): tracked deferrals, compatibility exceptions, the
  `STATE.md` ledger gap, and closed findings with recorded evidence.

## License

hyperfart is dual-licensed under the MIT License or the Apache License 2.0,
at your option (SPDX: `MIT OR Apache-2.0`). This is the same dual-license
choice as hyperfine. The license texts are in [LICENSE-MIT](LICENSE-MIT) and
[LICENSE-APACHE](LICENSE-APACHE). The source repository is
https://github.com/data-warehouse-40/hyperfart.
