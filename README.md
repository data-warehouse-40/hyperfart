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

The project records measured comparisons against the pinned reference for the
recorded host, binaries, build flags, commands, and conditions. Under the
recorded conditions on the recorded host, `bin/hyperfart` is smaller than the
reference binary and records lower parent user-space instruction counts on all
eleven scoreboard workloads and lower wall time on ten of the eleven; the
canonical `export_csv` wall mean is above reference at +10.76%, dominated by one
candidate sample. Repeat 4 records the `export_csv` wall mean below reference
without a single-sample outlier, and the architect decision dated 2026-12-30
accepts the canonical difference as not reproduced run-to-run variance under the
recorded conditions and closes F23. The record covers those
binaries, workloads, host, and conditions only and does not support a general
superiority claim across hosts, workloads, or platforms; the recorded results
and limits are in [Measured record](#measured-record) and
[Measurement](docs/measurement.md#current-tree-measurement-record).

## Measured record

The binary-size comparison covers `bin/hyperfart` alone: 398,416 bytes, sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`, stripped,
built with `make clean && make build` and flags `-std=f2023 -Wall -Wextra -I src
-Os`, versus the reference `/tmp/hf-ref-impl/target/release/hyperfine`
1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, hyperfine
2.0.0 at pin `c5161524980522320c7d3425e714cc0965a869a5` built with
`cargo +1.99.1 build --release --locked`. `bin/hyperfart` is 992,120 bytes
smaller (28.65% of the reference binary size, -71.35%). The whole shipped
binary set, `bin/hyperfart` plus `bin/hyperfart-plot` (253,784 bytes, sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`), is
652,200 bytes, 46.90% of the reference binary size; this second comparison sums
two candidate binaries against the reference binary alone.

The scoreboard artifact `bench/scoreboard-linux-x86_64.json` (2,686,532 bytes,
sha256 `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`,
`provenance.all_checks_passed: true`) records eleven workloads with n=10 samples
and 1 discarded warmup per workload and tool, alternating candidate-first on
even sample indexes and reference-first on odd sample indexes. The recorded
command is `python3 bench/scoreboard-linux-x86_64.py --output
bench/scoreboard-linux-x86_64.json`, which exited 0 in 101.97 s. The measurement
host is shared: Solus 4.9 / `Linux 7.3.8-378.current x86_64` / AMD Ryzen 9
9950X3D 16-Core with 32 logical CPUs / 195,455,324 kB RAM / glibc 2.44 /
`perf_event_paranoid=2`; load average was `1.24 1.19 1.10 2/4688 2557` before
and `1.51 1.29 1.15 2/4825 13374` after the run. Per-workload load averages and
workload commands are in the artifact and the [current-tree measurement
record](docs/measurement.md#current-tree-measurement-record).

| Workload | Parent instructions candidate ± SD | Parent instructions reference ± SD | Δ vs reference | Wall candidate ± SD (s) | Wall reference ± SD (s) | Δ vs reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 1,396,561.6 ± 30,450.8 | 4,916,213.2 ± 10,510.1 | -71.59% | 0.003960196 ± 0.000166503 | 0.004533928 ± 0.000332419 | -12.65% |
| `direct_sleep005_r10` | 1,022,488.7 ± 25,883.9 | 3,086,108.0 ± 6,861.5 | -66.87% | 0.556462416 ± 0.000646009 | 0.556657532 ± 0.000375809 | -0.04% |
| `shell_sleep005_r10` | 2,384,763.3 ± 39,860.9 | 13,464,278.0 ± 25,495.5 | -82.29% | 0.591181919 ± 0.000755480 | 0.592938433 ± 0.000809178 | -0.30% |
| `parameter_scan_r2` | 993,115.4 ± 13,748.9 | 1,773,123.1 ± 2,965.9 | -43.99% | 0.062372763 ± 0.000233325 | 0.063607547 ± 0.003506796 | -1.94% |
| `export_json` | 674,007.5 ± 7,342.7 | 762,787.9 ± 2,612.2 | -11.64% | 0.000676857 ± 0.000069971 | 0.000728065 ± 0.000085456 | -7.03% |
| `export_csv` | 540,093.0 ± 6,891.0 | 725,776.3 ± 2,301.4 | -25.58% | 0.000782518 ± 0.000242843 | 0.000706473 ± 0.000095822 | +10.76% |
| `export_markdown` | 503,756.7 ± 6,474.1 | 704,453.1 ± 2,321.8 | -28.49% | 0.000658711 ± 0.000040816 | 0.000681040 ± 0.000033470 | -3.28% |
| `export_asciidoc` | 503,959.4 ± 4,875.9 | 701,615.5 ± 3,202.6 | -28.17% | 0.000677373 ± 0.000097166 | 0.000727985 ± 0.000077764 | -6.95% |
| `export_orgmode` | 504,046.1 ± 9,261.3 | 702,495.9 ± 2,758.7 | -28.25% | 0.000680425 ± 0.000055355 | 0.000744618 ± 0.000078920 | -8.62% |
| `debug_report` | 964,364.3 ± 1.2 | 992,970.2 ± 494.3 | -2.88% | 0.000464399 ± 0.000083804 | 0.000531944 ± 0.000069949 | -12.70% |
| `full_report_two_commands_r10` | 1,709,712.2 ± 53,036.3 | 5,803,159.5 ± 10,476.2 | -70.54% | 0.041462079 ± 0.000913284 | 0.041987672 ± 0.000824312 | -1.25% |

SD is the sample standard deviation with divisor n - 1. Parent instructions come
from `perf stat -j --no-inherit -e task-clock:u,cycles:u,instructions:u` and
cover the parent tool process in user space only. Wall time is the external
Python spawn and wait plus the tool and includes Python overhead. Percentages
are candidate minus reference divided by the reference mean. In canonical artifact
`6a41187...`, candidate mean parent instructions are below reference on all
eleven workloads under the recorded conditions, ranging from -2.88% on
`debug_report` to -82.29% on `shell_sleep005_r10`. Candidate mean wall is below
reference on ten of the eleven workloads in that artifact, ranging from -0.04%
on `direct_sleep005_r10` to -12.70% on `debug_report`; `export_csv` is above
reference at +10.76% (candidate 0.000782518 ± 0.000242843 s, reference
0.000706473 ± 0.000095822 s), dominated by one candidate sample of 0.001414945 s
(median candidate 0.000689123 s versus reference 0.000673538 s, +2.31%;
excluding the maximum candidate sample the mean is 0.000712248 s, +0.82%).
That sign flip and outlier were tracked as open finding F23 until repeat 4
(`bench/scoreboard-repeat-4-linux-x86_64.json`, 2,685,395 bytes, sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`)
recorded the 11-workload set once under the recorded conditions: candidate
`export_csv` wall mean 0.000630716 ± 0.000044145 s versus reference
0.000672223 ± 0.000040734 s (-6.17%), with no single-sample outlier (candidate
maximum 0.000709417 s, 1.78 sample standard deviations above the mean;
candidate mean excluding the maximum 0.000621972 s, below reference). The
architect decision dated 2026-12-30 accepts the canonical `6a41187...`
`export_csv` wall difference as not reproduced run-to-run variance under the
recorded conditions and closes F23; the canonical artifact and its `export_csv`
row remain unchanged. The four 11-workload scoreboard runs are canonical
`6a41187...`, repeat 4 `823ac135...`, repeat 5 `b6b1cb20...`
(`bench/scoreboard-repeat-5-linux-x86_64.json`, 2,685,630 bytes), and repeat 6
`f9e3bf81...` (`bench/scoreboard-repeat-6-linux-x86_64.json`, 2,687,584 bytes),
recorded in the [Phase 1 increment 5
record](docs/measurement.md#phase-1-increment-5-record-repeatability-record-completion-and-f24-disposition).
Candidate mean parent instructions are below reference on all eleven workloads
in each of the four runs (44 of 44 workload-run pairs). Candidate mean wall is
below reference in all four runs on eight workloads; the remaining three rows
are mixed. `shell_sleep005_r10` is negative in canonical, repeat 4, and repeat
6 and positive in repeat 5 at +0.066% (candidate 0.593151391 s versus reference
0.592759512 s), resolved by the predeclared single-extreme rule with
candidate-max-excluded +0.000071% and reference-min-excluded +0.018674% both
keeping the positive sign. `export_csv` is positive in canonical at +10.764% and
negative in repeats 4, 5, and 6 (-6.175%, -7.387%, -9.739%); F23's existing
closure and 2026-12-30 architect decision are unchanged. `export_orgmode` has
observed wall signs `-`, `-`, `-`, `+` across canonical, repeat 4, repeat 5, and
repeat 6 and carries no per-run sign claim: repeat-6 candidate mean is
0.0006892452 s versus reference 0.0006836661 s (+0.816%), the four-run
candidate mean is 0.000675684 ± 0.0000215973 s versus reference 0.000704503 ±
0.0000353751 s (-4.09%), candidate range is 4.5356e-05 s and reference range
7.7368e-05 s, removing the candidate maximum changes the difference to -0.962%
and removing the reference minimum changes it to -0.030%, and both extreme
samples are below the 3 SD threshold (1.579 SD and 1.614 SD). The architect
decision accepts the mixed `export_orgmode` sign under the no-general-superiority
caveat and tracks F24; repeat 6 remains valid and is retained. The older
three-run ten-workload scoreboard repeat record
(`bench/scoreboard-repeat-2-linux-x86_64.json`,
`bench/scoreboard-repeat-3-linux-x86_64.json`) remains historical and scoped to
those unchanged artifacts. Wall differences on the fixed-duration sleep
(`direct_sleep005_r10`, `shell_sleep005_r10`) and parameter-scan
(`parameter_scan_r2`) workloads are small relative to the fixed workload
duration or within the recorded run-to-run wall variation; wall time includes
Python spawn and wait overhead. F10 and F24 are the open findings. These are
single-host, four-run 11-workload scoreboard and three-run accuracy records and
are not general speed claims.

The new workload `full_report_two_commands_r10` asks whether, on a non-debug
multi-command full-style console report with two benchmark blocks and the
comparison and effect-size path, the candidate parent user-space instruction
and external wall advantage hold under the recorded conditions. It runs
`--warmup 1 --runs 10 --style full 'sleep 0.001' 'sleep 0.002'` with n=10
scoreboard samples and 1 discarded external warmup per tool; host load was
`1.55 1.30 1.15 2/4823 11618` before and `1.51 1.29 1.15 3/4825 13374` after
the workload. Candidate parent instructions are 1,709,712.2 ± 53,036.3 versus
reference 5,803,159.5 ± 10,476.2 (-70.54%), and candidate wall is
0.041462079 ± 0.000913284 s versus reference 0.041987672 ± 0.000824312 s
(-1.25%). The falsifier is a rerun under the recorded conditions with candidate
parent instructions at or above reference or candidate wall at or above
reference on this workload. The workload covers the non-debug two-command
console report path that `debug_report` (debug mode, one command) and the
five `--style none` export rows do not cover; the record remains single-host,
Linux x86_64, and ten-sample, and wall includes Python spawn and wait overhead.

The five export workloads record parent instruction reductions from -11.64%
(`export_json`) to -28.49% (`export_markdown`) and wall reductions from -3.28%
(`export_markdown`) to -8.62% (`export_orgmode`) on four of the five; `export_csv`
wall is +10.76% in canonical artifact `6a41187...` and is closed as F23 by the
2026-12-30 architect decision after repeat 4 recorded candidate `export_csv`
wall at or below reference without a single-sample outlier. `debug_report`
records -2.88% parent instructions and -12.70% wall. These rows are from
artifact `6a41187...`. The
F12 and F13 closure evidence is in
[Findings](docs/FINDINGS.md), the [F12 closure
record](docs/measurement.md#decimal-formatting-redesign-and-scoreboard-refresh),
the [F13 closure
record](docs/measurement.md#debug-report-iteration-environment-skip-and-artifact-refresh),
and the [current-tree measurement
record](docs/measurement.md#current-tree-measurement-record); the historical
F12 and F13 records remain in [Measurement](docs/measurement.md).

The current-tree accuracy suite artifact `bench/accuracy-linux-x86_64.json`
(760,789 bytes, sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`) matches
candidate `395e9f09...` and scoreboard `6a41187...` in its provenance, with
`host_baseline_status.satisfies_phase_2_host_baseline_refresh: true`; its
conditions, cases, and instrument limits are in [Accuracy
suite](docs/measurement.md#accuracy-suite), and no accuracy superiority claim
beyond that record is made. Accuracy repeatability covers three full runs bound
to scoreboard hash `6a41187...`: canonical accuracy `9aaf1c7e...`, repeat 4
`1c14937f...` (`bench/accuracy-repeat-4-linux-x86_64.json`, 760,846 bytes), and
repeat 5 `d4429d5b...` (`bench/accuracy-repeat-5-linux-x86_64.json`, 760,760
bytes), recorded in the [Phase 1 increment 5
record](docs/measurement.md#phase-1-increment-5-record-repeatability-record-completion-and-f24-disposition).
The older accuracy repeat-2 and repeat-3 artifacts remain historical
ten-workload/old-hash records and are not mixed into the current-hash tables.
Across the three current-hash runs, signed error against `sleep_only_true` is
positive in all eight sleep case and tool rows, CPU-burn signed error is
positive in all four user and total rows, and allocation excess is below N
(negative signed error) in all rows for both tools and both allocation sizes.
End-to-end sleep signed-error directions are mixed: `direct 0.01` is `+++` for
both tools, `direct 0.05` is `+-+` for both tools, `direct 0.25` is `+++` for
candidate and `-+-` for reference, and `shell 0.05` is `--+` for candidate and
`+-+` for reference, in canonical, repeat 4, repeat 5 order; no end-to-end
repeat claim is made. The current differential report
`bench/differential-linux-x86_64.json` (942,299 bytes, sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`) records
319 probes: 233 match, 83 diverge, 3 unavailable, and 0 nondeterministic.

The current-tree baseline artifact
`bench/baseline-phase-2-current-tree-linux-x86_64.json` (173,644 bytes, sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`) records
candidate `395e9f09...` and reference `81e263a2...` on the same host with
default sampling of 15 timed invocations and 2 discarded warmup invocations per
workload and tool; its conditions and limits are in the [current-tree
measurement record](docs/measurement.md#current-tree-measurement-record).
`bench/baseline-final-tree-linux-x86_64.json`,
`bench/baseline-current-tree-linux-x86_64.json`, and
`bench/baseline-linux-x86_64.json` are historical artifacts for their recorded
commits.

Limits recorded in the artifacts and retained in this record:

- Peak RSS: GNU time tool-process peak RSS does not resolve tool-specific RSS
  near the inherited-parent floor; candidate mean is below reference on seven
  workloads, equal on `direct_sleep005_r10` and `full_report_two_commands_r10`
  at 4,374,118.4 B each, and above by 1,228.8 B on `parameter_scan_r2` and
  5,734.4 B on `shell_sleep005_r10` on two near-equal rows within about one
  sample standard deviation (F17).
- Startup: `--version` and `--help` are loader-dominated (`_dl_start` 81.45%
  and 77.69% inclusive in
  `bench/performance-profile-report-startup-linux-x86_64.json`, sha256
  `4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`), and no
  source-level startup claim is made (F2/F16).
- Export syscalls: candidate parent syscall counts are above reference on all
  five export workloads (`export_json` 126 versus 120; `export_csv`,
  `export_markdown`, `export_asciidoc`, and `export_orgmode` 125 versus 118
  each); this is an accepted limit and valgrind lackey distorts syscall cost
  (F15).
- Scope: the records cover Linux x86_64 on a shared host only; no macOS or
  Windows result is claimed.
- Instruments: wall time includes Python spawn and wait overhead, perf counters
  cover the parent user-space process only, GNU time peak RSS has the
  inherited-parent floor, and valgrind lackey syscall counts are static counts
  with translation and cost distortion.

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
- `$(PREFIX)/share/man/man1/hyperfart-plot.1`, mode 0644
- `$(PREFIX)/share/bash-completion/completions/hyperfart`, mode 0644
- `$(PREFIX)/share/bash-completion/completions/hyperfart-plot`, mode 0644
- `$(PREFIX)/share/zsh/site-functions/_hyperfart`, mode 0644
- `$(PREFIX)/share/zsh/site-functions/_hyperfart-plot`, mode 0644
- `$(PREFIX)/share/fish/vendor_completions.d/hyperfart.fish`, mode 0644
- `$(PREFIX)/share/fish/vendor_completions.d/hyperfart-plot.fish`, mode 0644

The [man page](doc/hyperfart.1) is installed with the prefix; view it with
`man hyperfart` after installation or `man -l doc/hyperfart.1` from the source
tree. The [hyperfart-plot man page](doc/hyperfart-plot.1) is installed beside
it; view it with `man hyperfart-plot` after installation or
`man -l doc/hyperfart-plot.1` from the source tree. Bash, zsh, and fish
completions for both binaries are installed in the prefix completion
directories. The install commands write only under the staged or target root,
and staging under `DESTDIR` does not require root.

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
./bin/hyperfart-plot --reference-metrics --metric memory_peak_resident results.json
./bin/hyperfart-plot --reference-metrics --histogram --svg memory.svg results.json
./bin/hyperfart-plot --time-unit millisecond results.json
./bin/hyperfart-plot --percentiles results.json
./bin/hyperfart-plot --histogram --bins 20 results.json
./bin/hyperfart-plot --histogram --min 0.05 results.json
./bin/hyperfart-plot --histogram --max 0.10 results.json
./bin/hyperfart-plot --histogram --min 0.05 --max 0.10 results.json
./bin/hyperfart-plot --histogram --log-count results.json
./bin/hyperfart-plot --histogram --labels A,B results.json
./bin/hyperfart-plot --progression results.json
./bin/hyperfart-plot --progression --moving-average-width 5 results.json
./bin/hyperfart-plot --progression -w 5 results.json
./bin/hyperfart-plot --whisker results.json
./bin/hyperfart-plot --whisker --sort-by median results.json
./bin/hyperfart-plot --comparison results-a.json results-b.json
./bin/hyperfart-plot --comparison --benchmark-names baseline,candidate results-a.json results-b.json
./bin/hyperfart-plot --parametrized results-a.json results-b.json
./bin/hyperfart-plot --parametrized --titles baseline,candidate results-a.json results-b.json
./bin/hyperfart-plot --svg histogram.svg results.json
./bin/hyperfart-plot --progression --svg progression.svg results.json
./bin/hyperfart-plot --whisker --svg whisker.svg results.json
./bin/hyperfart-plot --comparison --svg comparison.svg results-a.json results-b.json
./bin/hyperfart-plot --comparison --svg comparison.svg --benchmark-names baseline,candidate results-a.json results-b.json
./bin/hyperfart-plot --parametrized --svg parametrized.svg results-a.json results-b.json
./bin/hyperfart-plot --parametrized --svg parametrized.svg --titles baseline,candidate results-a.json results-b.json
./bin/hyperfart-plot --parametrized --log-x --svg parametrized-log.svg results-a.json results-b.json
./bin/hyperfart-plot --parametrized --log-y --svg parametrized-log-y.svg results-a.json results-b.json
./bin/hyperfart-plot --html histogram.html results.json
./bin/hyperfart-plot --whisker --labels A,B --svg whisker.svg results.json
./bin/hyperfart-plot --whisker --svg whisker.svg --title "baseline vs candidate" results.json
./bin/hyperfart-plot --html histogram.html --title "Baseline" results.json
./bin/hyperfart -n 'named task' --runs 5 --export-json=named.json 'sleep 0.05'
./bin/hyperfart-plot named.json
```

`hyperfart-plot` prints per-command summary statistics and two-sided Welch
t-tests and Cohen's d against the first command in each file, and optional
type-7 percentile fields `P_05`, `P_25`, `P_75`, `P_95`, and `IQR` with
`--percentiles`. With `--time-unit second|millisecond`, per-file terminal
summary time fields for `time_*` metrics append ` s` or ` ms` (millisecond values
are multiplied by 1000) while keeping 17-significant-digit scientific notation;
a non-time selected metric exits 2, and charts, comparison, parametrized, SVG,
and HTML output remain unchanged. An exported result's optional string `name` is used as its
display name in terminal summary, comparison, and parametrized headings, SVG
and HTML chart labels, and comparison matching; when `name` is absent the
display name is `command`, and a non-string `name` exits 1 with an `Error:`
diagnostic. `--labels TEXT` and `--labels=TEXT` override only histogram and
whisker panel labels with comma-separated labels in input result order: comma
splitting preserves surrounding whitespace, empty elements, duplicate option
occurrences, duplicate identical label strings, count mismatches against the
single input file's results, multiple input files, and use without histogram or
whisker output exit 2 with empty stdout and no chart file, count validation
runs after parsing and before output, terminal headers print
`  Histogram for Command N: <label> (bins=..., samples=...):` or
`  Whisker for Command N: <label> (samples=...):` with raw label text, SVG and
HTML panels print `Command N: <escaped label>`, and labels follow their commands
under `--whisker --sort-by median`; labels combine with `--log-count`,
`--title`, `--bins`, `--min`, and `--max` without changing bars, titles, or
ranges, and summary headings, comparison, parametrized, progression output, and
all default bytes and result `name` fallback behavior when `--labels` is absent
stay unchanged. `--benchmark-names TEXT` and `--benchmark-names=TEXT` override
only comparison file labels with comma-separated labels in input file order:
the reference uses space-separated `nargs="+"` tokens and asserts the count,
while hyperfart uses one comma-separated value sharing `--labels` parsing,
preserves whitespace, rejects missing, empty, empty-element, duplicate-option,
duplicate-label, count-mismatch, and non-comparison uses with exit 2 before
inputs are read or charts are written, prints raw terminal comparison row
labels and XML-escaped SVG/HTML comparison file lines, and leaves per-file
`File:` paths, command/legend display names, comparison matching, titles,
metrics, subtitles, bar labels, geometry, and default input-path labels
unchanged; `--benchmark-names` and `--labels` are independent. `--titles TEXT`
and `--titles=TEXT` supply comma-separated parametrized file titles in input
file order through the shared `split_label_list` parser: comma splitting
preserves surrounding whitespace, and missing, empty, empty-element,
duplicate-option, duplicate-identical-title, count-mismatch, zero-file, and
non-parametrized uses exit 2 before inputs are read or charts are written.
When set, titles replace only parametrized terminal `File:` lines with raw
titles and SVG/HTML parametrized panel headers `File: <title>` with XML
escaping and control-byte filtering; per-file summary `File:` paths, command
and point display names, comparison matching, parameter/mean/stddev and
subtitle text, SVG titles, metrics, geometry, and default input-path labels
stay unchanged, and `--titles` combines with `--parametrized`, `--log-x`,
`--log-y`/`--log-time`, `--benchmark-names`, `--labels`, and `--progression`
without enabling `--parametrized` or `--comparison`. Opt-in
`--reference-metrics` (exact flag only; duplicates and `--reference-metrics=1`
exit 2) applies the pinned reference 10-entry metric label, unit, and scale
table: `time_wall_clock` (`Wall-clock time [s]`), `time_cpu` (`Total CPU time
[s]`), `time_user` (`User CPU time [s]`), `time_system` (`System CPU time [s]`),
`memory_peak_resident` (`Peak resident memory [MiB]`, values divided by
`1024**2` = `1048576`), and unitless unscaled counters `cpu_cycles` (`CPU
cycles`), `instructions` (`Completed CPU instructions`), `cache_references`
(`Cache references`), `cache_misses` (`Cache misses`), and `branch_misses`
(`Mispredicted branches`). Under the flag, selected metric names are restricted
case-sensitively to those 10 exact names: an unknown explicit `--metric` exits
2 before inputs are read, an omitted-metric unknown `primary_metric` exits 2
after that file parses and before stdout or chart files, extra unselected
metrics stay ignored, missing table metric measurements remain exit 1 `Error:`,
and comparison/parametrized shared-metric rules stay unchanged. All displayed
values (summary fields, histogram ranges and counts, progression, whisker
statistics and fliers, comparison means, parametrized means/stddev/y bounds, and
`--min`/`--max` display-unit bounds) use display-unit values, all human-readable
metric labels and default SVG/HTML titles use the table axis labels, `--title`
still overrides titles, raw metric names remain in diagnostics, and
`--time-unit millisecond` on a time metric prints `<label> [ms]` on the terminal
summary `Metric:` line while chart/SVG/HTML labels keep `<label> [s]`. Value
formatting stays 17-significant-digit scientific notation; HTML embeds the same
SVG as `--svg`; repeated runs are byte-identical. Without `--reference-metrics`,
all default terminal, SVG, and HTML bytes, arbitrary metric names, raw metric
labels, and base-unit values remain unchanged. It prints
deterministic ASCII histograms with `--histogram`
(accepting `--min VALUE`/`--t-min VALUE` as a finite decimal lower bound and
`--max VALUE`/`--t-max VALUE` as a finite decimal upper bound, binning each
command over the effective `[lower, upper]` range with the data minimum or
maximum used for any omitted bound, excluding out-of-range samples, including
endpoints, and leaving default histogram bytes unchanged; `--log-count` scales
terminal, SVG, and HTML histogram bars from each command's own maximum bin count
by `min(extent, max(1, floor(log(count + 1) / log(max_count + 1) * extent)))`
with extent 40 for terminal `#` bars and 100 for SVG `<rect>` heights, count 0
empty or 0 height, unchanged headers, labels, counts, and geometry, duplicate
or histogram-less use exits 2, and default bytes stay unchanged),
deterministic ASCII
progression charts with `--progression` (accepting `-w N`, `-wN`, and `-w=N` as
aliases for `--moving-average-width N`), deterministic ASCII box-and-whisker
charts with `--whisker` (optionally median-ordered across panels with
`--sort-by median`), a deterministic ASCII comparison of each command's
selected metric mean across input files with `--comparison`, and a
deterministic ASCII parametrized errorbar chart with `--parametrized`. With
`--log-x`, parametrized SVG and HTML output maps positive parameter values to
the shared global `x_min`/`x_max` scale by
`x = 40 + clamp(floor((log(p) - log(x_min)) / (log(x_max) - log(x_min)) * 720), 0, 720)`
when `x_max > x_min`, changing only circle, errorbar, and cap x coordinates
while keeping the y mapping, subtitle, labels, title, geometry, default bytes,
and terminal parametrized output unchanged; `--log-x` requires `--parametrized`,
rejects duplicates and `--log-x=1`, and exits 1 with `Error:` for zero or
negative parameter values because log is undefined. With `--log-y` or its alias
`--log-time`, parametrized terminal, SVG, and HTML output map each finite
positive value `v` to the shared global `y_min`/`y_max` scale by
`clamp(floor((log(v) - log(y_min)) / (log(y_max) - log(y_min)) * 31), 0, 31)` for
32 terminal columns and by
`baseline - clamp(floor((log(v) - log(y_min)) / (log(y_max) - log(y_min)) * 100), 0, 100)`
for SVG and HTML y coordinates when `y_max > y_min`, changing only terminal plot
`-`/`*` columns and errorbar `y1`/`y2`, cap `y1`/`y2`, and circle `cy` positions
while keeping x mapping, subtitle, labels, title, geometry, metric labels and
units, and default bytes unchanged; the two aliases share one boolean,
`--log-y`/`--log-time` requires `--parametrized`, reject duplicates and mixed
aliases, keep `--log-y=1` and `--log-time=1` unknown, combine independently with
`--log-x`, and exit 1 with `Error:` for non-positive or non-finite y bounds
`mean - stddev` or `mean + stddev`. It writes
a self-contained, deterministic SVG or HTML histogram, progression, or whisker
chart with `--svg FILE` or `--html FILE` for one input file, or a comparison or
parametrized errorbar chart for one or more input files. `--title TEXT` and
`--title=TEXT` replace the fixed SVG and HTML `<title>` with the XML-escaped
title for histogram (including the default chart), progression, whisker, and
comparison output; terminal output and default SVG/HTML bytes stay unchanged,
and `--title` requires `--svg` or `--html`, rejects missing, empty, or duplicate
values with exit 2, and rejects parametrized output; see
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
