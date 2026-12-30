# Measurement

## Timing

Recorded wall time is elapsed `CLOCK_MONOTONIC` time in seconds, with clock
readings converted as `tv_sec + tv_nsec * 1e-9`. `src/main.f90` takes readings
around `run_prepared_command`. This bracket includes `posix_spawnp` and `wait4`,
as well as work in `src/posix.f90` such as stream flushes, resource conversion,
and wait-status decoding. Child command preparation occurs outside the bracket,
as do the prepare, setup, conclude, and cleanup lifecycle commands described in
[usage](usage.md#lifecycle-and-environment). On macOS `CLOCK_MONOTONIC`
includes time spent asleep; on Linux it excludes suspend time.

## Shell calibration

Before any warmup or benchmarked run, shell mode calibrates using 50 runs of
`<shell argv...> -c ""`. Clock readings bracket `run_prepared_command` as for
recorded runs. The mean wall, user, and system times are subtracted from the
corresponding recorded measurements and clamped at zero:
`adjusted = max(0, raw - calibration_mean)`. CPU total is then adjusted user
plus adjusted system. Peak resident memory is not calibrated. Samples, report,
statistics, outlier detection, and exports use adjusted values. Warmup runs are
not recorded or adjusted.

A calibration spawn failure or non-zero exit exits 1 with
`Error: Could not measure shell execution time. Make sure you can run '<shell argv...> -c ""'.`
on stderr, where shell argv tokens are shell-quoted, and prints no warning. The
count of 50 empty commands, mean subtraction, and zero clamp follow hyperfine
2.0.0 (commit `c5161524980522320c7d3425e714cc0965a869a5`,
`src/benchmark/executor.rs`).

## Resource usage

`wait4` fills a `struct rusage` for each reaped child. `ru_utime` and
`ru_stime` are converted as `tv_sec + tv_usec * 1e-6`, and `time_cpu` is
`time_user + time_system`. Linux `ru_maxrss` is in KiB and is multiplied by
1024 for bytes; macOS `ru_maxrss` is already in bytes. Resource usage
accumulated by descendants that the child waited for is included in the child's
`wait4` values.

On Linux peak resident memory also has an inherited-parent floor: pages
inherited from the hyperfart process at spawn count toward the child's peak
until `exec` replaces the address space, so small commands can report a peak
dominated by the parent's resident set. Memory is not calibrated in shell mode.

## Statistics

Mean, median, sample standard deviation, and outlier detection follow hyperfine
2.0.0 (commit `c5161524980522320c7d3425e714cc0965a869a5`,
`src/quantity/statistics.rs`, `src/outlier_detection.rs`). The timer and
resource conversions correspond to `src/timer/wall_clock_timer.rs:16-21`,
`src/timer/unix_timer.rs`, and `src/benchmark/measurement.rs` upstream.

- Mean is the sum of samples divided by n.
- Median sorts a copy and averages the two middle values when n is even.
- Standard deviation is the sample deviation with divisor n - 1, computed in
  two passes around the mean (`src/quantity/statistics.rs:104-116`). The
  internal sample standard deviation is 0 for one sample. The console
  single-run table uses the `Value` layout without a standard-deviation column;
  JSON summary `stddev` is `null`; the CSV `_stddev` field is empty; AsciiDoc,
  Markdown, and org-mode exports omit the standard deviation for one run.
- Outliers are points whose modified z-score `(x - median) / MAD` has absolute
  value greater than `1.4826 * 10.0`. MAD is the median of `abs(x - median)`
  and is replaced by `epsilon(1.0_real64)` when zero
  (`src/outlier_detection.rs:11,26`, `src/quantity/statistics.rs:130-147`).

The console report prints a reference-layout table and then retains these
lines after the table rows:

- `Outliers: <label> <count>[, <label> <count>...]` with one outlier count per
  complete selected metric in selection order, using the report labels such as
  `Wall Time` and `Memory`.

The console report adds these primary-metric statistics:

- The two-sided 95% Student t confidence interval on the mean is
  `mean +/- t_critical_95(n - 1) * sample_stddev / sqrt(n)`, computed from
  recorded samples, adjusted in shell mode. Quantiles use a standard two-sided
  95% Student t table for df 1 to 30 and the Cornish-Fisher expansion above 30:
  with `z = 1.959963984540054`,
  `t = z + (z^3 + z)/(4*df) + (5*z^5 + 16*z^3 + 3*z)/(96*df^2)`.
  The interval is `N/A` for fewer than 2 recorded runs and is not clamped to
  zero.
- For commands after the first, Cohen's d is `(mean_current - mean_first) /
  sqrt(pooled_variance)`, where `pooled_variance = ((n1 - 1)*s1^2 + (n2 -
  1)*s2^2)/(n1 + n2 - 2)` uses sample standard deviations. Positive d means the
  current command has a higher primary metric value: slower for time, more
  memory for `memory_peak_resident`. It is `N/A` when either sample has fewer
  than 2 runs or pooled variance is zero. The first command has no effect line.

Warnings follow the reference policy and print on stderr after each command's
report and before cleanup. A line containing one space precedes the warning
block, and each warning line starts with two spaces and `Warning: `; the word
`Warning` is yellow when the effective style enables warning colors. The three
warnings are:

- Fast-shell warning when the wall-clock metric is selected in shell mode,
  outside debug mode, and the minimum wall time is below 5 ms: "Command took
  less than 5 ms to complete. Note that the wall-clock measurements might be
  inaccurate because hyperfine can not calibrate the shell startup time much
  more precise than this limit. You can try to use the `-N`/`--shell=none`
  option to disable the shell completely."
- Ignored-failure warning `Ignoring non-zero exit code.` once per command when
  at least one recorded run was ignored; ignored warmup failures alone do not
  print it.
- Initial-run outlier warning when the first recorded sample's modified z-score
  is positive and above the outlier threshold. For the wall-clock primary metric
  the message is `The first benchmarking run for this command was significantly
  slower than the rest (<value>). This could be caused by (filesystem) caches
  that were not filled until after the first run.` followed by the reference
  hint for the current `--warmup` and `--prepare` use. For another primary metric
  it reports
  `The first benchmarking run for this command had an unusually high value for
  the primary '<metric>' metric (<value>) compared with the rest.`

No low-run warning is printed for explicit `--runs N` below 10, automatic
selection, or bounded `--min-runs`/`--max-runs` selections. Warnings change
neither output data nor exit status. Help, version, usage errors, and guard
failures print no benchmark warnings. `--style none` suppresses the console
report but keeps warnings on stderr.

## Current-tree measurement record

This section records the current-tree measurement artifacts and their provenance.
It is separate from the historical increment 2a scoreboard and increment 2b
accuracy tables below, which remain unchanged as records for their recorded
commits. The current-tree artifacts matching candidate `bin/hyperfart` (398,416
bytes, sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`, stripped)
and reference `/tmp/hf-ref-impl/target/release/hyperfine` (1,390,536 bytes,
sha256 `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
hyperfine 2.0.0 at pin `c5161524980522320c7d3425e714cc0965a869a5`, build
`cargo +1.99.1 build --release --locked`) are:

- Scoreboard: `bench/scoreboard-linux-x86_64.json`, 2,962,565 bytes, sha256
  `bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`,
  `provenance.all_checks_passed: true`, `failures: []`, `aborted: false`,
  `temporary_directory_removed: true`, `exit_status: 0`, twelve workloads.
- Accuracy suite: `bench/accuracy-linux-x86_64.json`, 761,209 bytes, sha256
  `fc7844eafdd791281f4020e4bf0ae129213f418897d9f98fe60bd78585c6e59f`,
  `provenance.all_checks_passed: true`, `failures: []`, `aborted: false`,
  `temporary_directory_removed: true`, `exit_status: 0`, and
  `host_baseline_status.satisfies_phase_2_host_baseline_refresh: true`, bound
  to scoreboard sha256
  `bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`; see the
  [Phase 1 increment 6 record](#phase-1-increment-6-record-12-workload-scoreboard-and-accuracy-refresh).
- Differential report: `bench/differential-linux-x86_64.json`, 942,299 bytes,
  sha256
  `0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`,
  319 probes (233 match, 83 diverge, 3 unavailable, 0 nondeterministic).
- Historical repeat measurement: the four 11-workload scoreboard runs
  `bench/scoreboard-repeat-4-linux-x86_64.json` (2,685,395 bytes, sha256
  `823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`),
  `bench/scoreboard-repeat-5-linux-x86_64.json` (2,685,630 bytes, sha256
  `b6b1cb206ed454fff8c59b8698a987d15e69bb625e781d739a1d8b434357fcba`), and
  `bench/scoreboard-repeat-6-linux-x86_64.json` (2,687,584 bytes, sha256
  `f9e3bf815351417958d41e9beb2844764f98fe863ee0f5e7057a9b5be2fba96c`), together
  with the superseded canonical `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`
  (2,686,532 bytes) and repeats 2 and 3, remain unchanged and historical for
  their 11-workload artifacts. The three-run accuracy repeat record
  (`bench/accuracy-repeat-4-linux-x86_64.json`, 760,846 bytes, sha256
  `1c14937f9d27253113c58a26cc60dc1f4defda6e2d88c4fb7c85b9d2242bb078`;
  `bench/accuracy-repeat-5-linux-x86_64.json`, 760,760 bytes, sha256
  `d4429d5b4af4c4de9f3a0eed282ca26045ffabb7dbc414f8ec6c4561b9b420b9`) and the
  superseded canonical accuracy `9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`
  (760,789 bytes) remain unchanged and historical for their recorded artifacts;
  the current canonical 12-workload scoreboard and new canonical accuracy are
  single runs and no new cross-run repeatability claim is made for them.
- Current-tree baseline:
  `bench/baseline-phase-2-current-tree-linux-x86_64.json`, 173,644 bytes,
  sha256
  `80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`,
  `failures: []`, `aborted: false`, `temporary_directory_removed: true`,
  `exit_status: 0`.

The shipped binary set is `bin/hyperfart` (398,416 bytes, sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`) plus
`bin/hyperfart-plot` (261,976 bytes, sha256
`71c3c7c1cd26aa28aa4f6f9be8f19d2928607f013819e9bb83503efe6e1d614b`), totaling
660,392 bytes, 47.49% of the 1,390,536-byte reference binary size; the plot
binary is 261,976 bytes, 45,120 bytes above the 216,856-byte Phase 2 increment 3
baseline, 28,736 bytes above the 233,240-byte Phase 2 increment 11 baseline, and
12,288 bytes above the 249,688-byte Phase 2 increment 14 binary, with an updated
sha256 from the Phase 2 increment 15 `--reference-metrics` reference metric
table, labels, and MiB scaling change and the later `hyperfart-plot` leak-audit
teardown change, and
`bin/hyperfart` remains
28.65% of the reference
(-71.35%). This supersedes the earlier 611,176-byte shipped-set measurement in
historical increment records and the Phase 2 claims record; those records
remain historical for their recorded commits.

The historical artifacts `bench/baseline-final-tree-linux-x86_64.json` (commit
`c4c9f03c94e1cebdd3489ee4344f97a069034d50`, candidate 390,192 bytes sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`, sha256
`3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`),
`bench/baseline-current-tree-linux-x86_64.json` (sha256
`c732130d0e9507cc2f7a51617cfe19093699b63b2eb679cd76d6f308e279c9fd`), and
`bench/baseline-linux-x86_64.json` (sha256
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`) remain
unchanged and do not describe the current tree.

### Scoreboard conditions and provenance

The canonical scoreboard artifact was produced by `PYTHONDONTWRITEBYTECODE=1
python3 bench/scoreboard-linux-x86_64.py --output
bench/scoreboard-linux-x86_64.json` in 118.37 s (start
`2026-12-30T14:39:58Z`, end `2026-12-30T14:41:57Z`), exited 0,
with `failures: []`, `aborted: false`, `abort_reason: null`,
`temporary_directory_removed: true`, `exit_status: 0`, and twelve workloads.
Candidate provenance records `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; reference
provenance records 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, version
`hyperfine 2.0.0`, pin
`c5161524980522320c7d3425e714cc0965a869a5`, clean source checkout, and build
`cargo +1.99.1 build --release --locked`. The candidate build flags are
`-std=f2023 -Wall -Wextra -I src -Os` (`make clean && make build`; Makefile
sha256 `bc78d6210a8d38fe8787e7918a37bf9dc331f749128008337e93a6dcba136567`),
and the reference artifact records `[profile.release]` lines `lto = true`,
`strip = true`, `codegen-units = 1`.

The host is shared: Solus 4.9 Serenity with
`Linux 7.3.8-378.current x86_64 GNU/Linux`, glibc 2.44, AMD Ryzen 9 9950X3D
16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB, and
`perf_event_paranoid=2`. Host load average was `1.38 1.18 1.25 2/4615 119`
before the run and `0.68 0.99 1.17 1/4589 12608` after; per-workload load
averages are in the artifact. Readable `scaling_cur_freq` at host capture was
624,194 kHz and measurement-process VmHWM was 29,572 KiB. Effective locale was
`LANG=en_DK.utf8`, `LC_NUMERIC=C`, `LC_ALL` unset, with other `LC_*` variables
inherited as `da_DK.utf8`. Toolchain: GNU Fortran (Solus) 15.2.1 20260604,
gcc (Solus) 15.2.1 20260604, GNU Make 4.4.1, file-5.48, valgrind-3.28.1, perf
7.3.11, GNU Time 1.10, and CPython 3.14.11. Sampling records n=10 samples and 1
discarded warmup invocation per workload and tool across twelve workloads,
alternating candidate-first on even sample indexes and reference-first on odd
sample indexes, with 2 valgrind lackey traces per workload and tool, 30 s
per-invocation timeout, 180 s workload timeout, and 900 s global budget.

Workload commands, from `workloads[].args_template_string` in the artifact:

| Workload | Command template |
| --- | --- |
| `direct_true_r20` | `--warmup 0 --runs 20 true` |
| `direct_sleep005_r10` | `--warmup 1 --runs 10 'sleep 0.05'` |
| `shell_sleep005_r10` | `-S --warmup 1 --runs 10 'sleep 0.05'` |
| `parameter_scan_r2` | `--warmup 0 --runs 2 -P n 1 2 'sleep 0.0{n}'` |
| `export_json` | `--warmup 0 --runs 1 --style none --export-json '<temp>/out.json' true` |
| `export_csv` | `--warmup 0 --runs 1 --style none --export-csv '<temp>/out.csv' true` |
| `export_markdown` | `--warmup 0 --runs 1 --style none --export-markdown '<temp>/out.md' true` |
| `export_asciidoc` | `--warmup 0 --runs 1 --style none --export-asciidoc '<temp>/out.adoc' true` |
| `export_orgmode` | `--warmup 0 --runs 1 --style none --export-orgmode '<temp>/out.org' true` |
| `debug_report` | `--debug-mode --warmup 0 --runs 50 --style full 'sleep 0.001'` |
| `full_report_two_commands_r10` | `--warmup 1 --runs 10 --style full 'sleep 0.001' 'sleep 0.002'` |
| `direct_sleep010_r20` | `--warmup 1 --runs 20 'sleep 0.01'` |

### Scoreboard summary

Parent instructions come from `perf stat -j --no-inherit -e
task-clock:u,cycles:u,instructions:u` and cover the parent tool process in user
space only. Wall time is external Python spawn and wait plus the tool and
includes Python overhead. Values are sample means ± sample standard deviation
(divisor n - 1); percentages are candidate minus reference divided by the
reference mean. Raw samples and per-workload load averages are in the artifact.

| Workload | Parent instructions candidate ± SD | Parent instructions reference ± SD | Δ vs reference | Wall candidate ± SD (s) | Wall reference ± SD (s) | Δ vs reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 1,392,256.6 ± 37,615.0 | 4,954,359.8 ± 8,308.3 | -71.90% | 0.004307171 ± 0.000415361 | 0.004759742 ± 0.000568805 | -9.51% |
| `direct_sleep005_r10` | 1,014,625.0 ± 28,694.7 | 3,108,616.3 ± 10,525.0 | -67.36% | 0.556199041 ± 0.000320037 | 0.556523204 ± 0.000327410 | -0.06% |
| `shell_sleep005_r10` | 2,433,406.6 ± 64,216.8 | 13,590,411.9 ± 34,173.9 | -82.09% | 0.595471688 ± 0.000961663 | 0.597076884 ± 0.001224912 | -0.27% |
| `parameter_scan_r2` | 991,428.4 ± 15,728.5 | 1,780,744.9 ± 4,636.4 | -44.33% | 0.062160402 ± 0.000152690 | 0.062377093 ± 0.000227406 | -0.35% |
| `export_json` | 674,639.1 ± 9,477.0 | 763,706.0 ± 2,016.7 | -11.66% | 0.000702323 ± 0.000021362 | 0.000739604 ± 0.000017246 | -5.04% |
| `export_csv` | 544,398.2 ± 7,648.2 | 728,093.0 ± 2,243.1 | -25.23% | 0.000676754 ± 0.000019681 | 0.000725110 ± 0.000013666 | -6.67% |
| `export_markdown` | 506,320.1 ± 4,113.1 | 706,788.7 ± 2,126.2 | -28.36% | 0.000715351 ± 0.000072651 | 0.000722718 ± 0.000011473 | -1.02% |
| `export_asciidoc` | 505,716.2 ± 7,337.8 | 703,838.9 ± 2,889.1 | -28.15% | 0.000693921 ± 0.000027006 | 0.000724623 ± 0.000016317 | -4.24% |
| `export_orgmode` | 505,015.6 ± 7,779.3 | 705,121.8 ± 2,504.6 | -28.38% | 0.000683865 ± 0.000030716 | 0.000819092 ± 0.000293939 | -16.51% |
| `debug_report` | 964,807.8 ± 11.0 | 993,836.3 ± 280.0 | -2.92% | 0.000427531 ± 0.000009324 | 0.000525328 ± 0.000014756 | -18.62% |
| `full_report_two_commands_r10` | 1,695,511.5 ± 37,139.1 | 5,851,698.5 ± 18,988.4 | -71.03% | 0.041699144 ± 0.001763211 | 0.041786173 ± 0.000438312 | -0.21% |
| `direct_sleep010_r20` | 1,402,527.9 ± 28,980.6 | 5,280,231.4 ± 11,688.2 | -73.44% | 0.218812350 ± 0.000681995 | 0.219530597 ± 0.000682217 | -0.33% |

Under the recorded conditions on the recorded host, candidate mean parent
instructions are below reference on all twelve workloads in current canonical
artifact `bfb0e620...`, from -2.92% on `debug_report` to -82.09% on
`shell_sleep005_r10`. Candidate mean wall is below reference on all twelve
workloads in that artifact, from -0.06% on `direct_sleep005_r10` to -18.62% on
`debug_report`. Wall differences on the fixed-duration sleep
(`direct_sleep005_r10`, `shell_sleep005_r10`) and parameter-scan
(`parameter_scan_r2`) workloads are small relative to the fixed workload and
shared-host noise recorded for those rows, and wall time includes Python spawn
and wait overhead. These are single-host, ten-external-sample records across
twelve workloads and not general speed claims.

The historical 11-workload canonical artifact `6a41187...`
(`bench/scoreboard-linux-x86_64.json` at 2,686,532 bytes) recorded parent
instructions below reference on all eleven workloads and wall below reference
on ten of the eleven, with `export_csv` above at +10.76% (candidate 0.000782518
± 0.000242843 s, reference 0.000706473 ± 0.000095822 s), dominated by one
candidate sample of 0.001414945 s (sample index 8; median candidate 0.000689123
s versus reference 0.000673538 s, +2.31%; excluding the maximum candidate
sample the mean is 0.000712248 s, +0.82%). That sign flip and outlier were
tracked as open finding F23 and are closed by the architect decision dated
2026-12-30 after the single repeat-4 measurement recorded the historical
`export_csv` wall mean at or below reference without a single-sample outlier;
see the [Phase 1 increment 3 export_csv repeat and F23 disposition
record](#phase-1-increment-3-export_csv-repeat-and-f23-disposition-record). The
historical `6a41187...` artifact and its row remain unchanged, and the current
canonical 12-workload artifact `bfb0e620...` records `export_csv` wall below
reference at -6.67%. The four historical 11-workload scoreboard runs are
`6a41187...`, repeat 4 `823ac135...`, repeat 5 `b6b1cb20...`, and repeat 6
`f9e3bf81...`, recorded in the [Phase 1 increment 5
record](#phase-1-increment-5-record-repeatability-record-completion-and-f24-disposition);
those four-run statements are scoped to those unchanged historical artifacts,
and the current canonical 12-workload artifact is a single run not one of them.
The three full runs in [Phase 1 increment 3 record: scoreboard and accuracy
repeatability](#phase-1-increment-3-record-scoreboard-and-accuracy-repeatability)
remain scoped to the unchanged repeat-2 and repeat-3 artifacts and their ten
workloads; they repeat the parent-instruction sign on all ten workloads in all
three runs, and the `export_asciidoc` wall sign flips to +0.401% in repeat 2,
so candidate wall is below reference in two of three runs on `export_asciidoc`
and in all three runs on the other nine workloads.

The new workload `direct_sleep010_r20` asks whether, on a non-debug direct
default console report with `sleep 0.01` and 20 internal recorded runs (a
longer-running, higher-sample statistics workload than the existing 10-run
non-debug rows), the candidate retains lower parent user-space instruction mean
and lower external wall mean than the pinned reference, and what within-run
sample variance and 95% confidence-interval/outlier report the workload records
under the recorded host, binaries, and sampling conditions. It runs `--warmup 1
--runs 20 'sleep 0.01'` with n=10 external scoreboard samples, 1 discarded
external warmup per tool, and per-workload load `0.66 1.00 1.18 1/4593 10984`
before and `0.68 0.99 1.17 1/4589 12608` after. Candidate parent instructions
are 1,402,527.9 ± 28,980.6 versus reference 5,280,231.4 ± 11,688.2 (-73.44%),
and candidate wall is 0.218812350 ± 0.000681995 s versus reference 0.219530597
± 0.000682217 s (-0.33%), with candidate range 0.002009552 s and reference
range 0.001783634 s. The candidate preflight default report for the 20 internal
runs records wall 10.5 ms ± 0.2 ms, min 10.4 ms, max 11.5 ms, `Outliers: Wall
Time 1, Memory 6`, and 95% CI [ms] `10.378975 .. 10.596900`; the reference
preflight report records 10.4 ms ± 0.1 ms, min 10.3 ms, max 10.7 ms. Both
preflight invocations exited 0. The falsifier is a rerun under the recorded
conditions with candidate parent instructions at or above reference or
candidate wall at or above reference on this workload. The row covers a longer
direct default console report with 20 internal runs and its captured outlier
and 95% CI output; the record remains single-host, Linux x86_64, ten external
samples, and wall time includes Python spawn and wait overhead.

The earlier Phase 1 increment 2 workload `full_report_two_commands_r10` remains
in the 12-workload set with unchanged id and args (`--warmup 1 --runs 10
--style full 'sleep 0.001' 'sleep 0.002'`); its current canonical row values are
1,695,511.5 ± 37,139.1 versus reference 5,851,698.5 ± 18,988.4 parent
instructions (-71.03%) and wall 0.041699144 ± 0.001763211 s versus reference
0.041786173 ± 0.000438312 s (-0.21%), and historical 11-workload records that
mention its earlier values remain historical.

The five export workloads in current canonical artifact `bfb0e620...` record
parent instruction reductions from -11.66% (`export_json`) to -28.38%
(`export_orgmode`) and wall reductions from -1.02% (`export_markdown`) to
-16.51% (`export_orgmode`); the current canonical `export_orgmode` reference
wall includes one sample of 0.001653433 s (candidate median 0.000677467 s
versus reference median 0.000727312 s, -6.85%; reference-max-excluded
difference -5.85%). The historical `6a41187...` rows recorded
instruction reductions from -11.64% to -28.49% and wall reductions from -3.28%
to -8.62% on four of five, with `export_csv` above at +10.76%, closed as F23 by
the 2026-12-30 architect decision after repeat 4 recorded candidate `export_csv`
wall at or below reference without a single-sample outlier. `debug_report` in
current canonical artifact `bfb0e620...` records -2.92% parent instructions and
-18.62% wall. The F12 and F13 closure evidence is in
[the findings register](FINDINGS.md), the [F12 closure
record](#decimal-formatting-redesign-and-scoreboard-refresh), the [F13 closure
record](#debug-report-iteration-environment-skip-and-artifact-refresh), and
this current-tree record; the historical F12 and F13 records remain intact.

Limits recorded in the artifact and retained here:

- Parent perf counters cover the parent tool process in user space only;
  `--no-inherit` excludes descendants and `:u` excludes kernel time, and the
  counters have no call graphs.
- External wall time includes Python spawn and wait overhead and tool startup;
  differences near that overhead cannot be resolved. Wait4 rusage includes
  reaped descendants.
- Peak RSS: GNU time tool-process peak RSS does not resolve tool-specific RSS
  near the inherited-parent floor; in current canonical artifact `bfb0e620...`
  candidate mean is below reference on nine workloads, equal on
  `direct_sleep005_r10` at 4,374,118.4 B each and on
  `full_report_two_commands_r10` at 4,374,528.0 B each, and above by 2,457.6 B
  on `shell_sleep005_r10` (0.19 candidate sample standard deviations and 0.31
  reference sample standard deviations, F17).
- Startup: `--version` and `--help` are loader-dominated (`_dl_start` 81.45%
  and 77.69% inclusive in
  `bench/performance-profile-report-startup-linux-x86_64.json`, sha256
  `4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`), and no
  source-level startup claim is made (F2/F16).
- Export syscalls: candidate parent syscall counts are above reference on all
  five export workloads (`export_json` 126 versus 120; `export_csv`,
  `export_markdown`, `export_asciidoc`, and `export_orgmode` 125 versus 118
  each); this is an accepted limit and valgrind lackey distorts syscall cost
  (F15). Valgrind lackey syscall counts are static counts from syscall
  translation, not kernel tracepoints or strace.
- The host is shared and the records cover Linux x86_64 only; no macOS or
  Windows result is claimed.

The accuracy suite artifact `bench/accuracy-linux-x86_64.json` (761,209 bytes,
sha256 `fc7844eafdd791281f4020e4bf0ae129213f418897d9f98fe60bd78585c6e59f`)
matches scoreboard `bfb0e620...` and candidate `395e9f09...` in its provenance,
with `all_checks_passed: true` and
`host_baseline_status.satisfies_phase_2_host_baseline_refresh: true`; its
cases, conditions, and instrument limits are in [Accuracy
suite](#accuracy-suite). No accuracy superiority claim beyond that record is
made. This canonical accuracy run is a single run bound to the 12-workload
scoreboard hash `bfb0e620...`; the three historical accuracy runs bound to
scoreboard hash `6a41187...` remain scoped to the unchanged historical
artifacts. The differential report `bench/differential-linux-x86_64.json`
(942,299 bytes, sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`) records 319
probes (233 match, 83 diverge, 3 unavailable, 0 nondeterministic).

### Current-tree baseline refresh

The current-tree baseline artifact
`bench/baseline-phase-2-current-tree-linux-x86_64.json` is 173,644 bytes with
sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`. It was
produced on a clean worktree at `e11829bb04a45a784185ed6969fdec90b13acd75`
(branch `phase-2-increment-1-claims`) by:

```sh
python3 bench/baseline-linux-x86_64.py \
  --output bench/baseline-phase-2-current-tree-linux-x86_64.json \
  --samples 15 --warmup-invocations 2 --timeout-seconds 30 \
  --max-total-seconds 300 \
  --build-gate-result "make clean && make build && make test exited 0 in 75 s with zero lines matching Warning:|Error:|:[0-9]+:[0-9]+: and all markers intact (candidate 398,416 bytes sha256 395e9f09...)"
```

The script exited 0 in 26.08 s (start `2026-12-29T16:31:14Z`, end
`2026-12-29T16:31:40Z`) and recorded `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, and `exit_status: 0`. Candidate
provenance is `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`
(`stripped_state: stripped`); reference provenance is
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, version
`hyperfine 2.0.0` with `version_matches_expected: true`, pin
`c5161524980522320c7d3425e714cc0965a869a5` with
`source_commit_matches_pin: true`, build `cargo +1.99.1 build --release
--locked`, `size_matches_expected: true`, and `sha256_matches_expected: true`.
The artifact records the same host family (Solus 4.9 Serenity,
`Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9 9950X3D 16-Core,
32 logical CPUs, `MemTotal` 195,455,324 kB, `perf_event_paranoid=2`), host load
average `1.17 1.57 1.27 1/4575 44110`, toolchain GNU Fortran (Solus) 15.2.1
20260604, gcc 15.2.1 20260604, GNU Make 4.4.1, GNU strip 2.47.0, file-5.48,
CPython 3.14.11, build flags `-std=f2023 -Wall -Wextra -I src -Os`, Makefile
sha256 `bc78d6210a8d38fe8787e7918a37bf9dc331f749128008337e93a6dcba136567`,
three workloads (`direct_true_r20`, `direct_sleep005_r10`, `shell_true_r20`),
15 timed invocations and 2 discarded warmup invocations per workload and tool,
30 s per-invocation timeout, 300 s global budget, alternating candidate-first
and reference-first order, and the baseline instrument limits (wall includes
Python spawn and wait overhead, wait4 CPU includes waited descendants,
inherited-parent peak RSS floor, shared host, Linux x86_64 only).

Decision and verification: the baseline artifact still matches the unchanged
candidate binary `395e9f09...` (398,416 bytes) and reference binary
`81e263a2...` (1,390,536 bytes); its provenance checks pass with `failures: []`,
`aborted: false`, `temporary_directory_removed: true`, and `exit_status: 0`, so
no baseline refresh was performed and its hash remains
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`. The
scoreboard and accuracy artifacts were refreshed in the [Phase 1 increment 2
record: scoreboard workload and artifact refresh](#phase-1-increment-2-record-scoreboard-workload-and-artifact-refresh)
and again in the [Phase 1 increment 6 record: 12-workload scoreboard and
accuracy refresh](#phase-1-increment-6-record-12-workload-scoreboard-and-accuracy-refresh),
and the differential artifact remains `0b7d0c12...` (942,299 bytes). The baseline
was originally refreshed because `bench/baseline-final-tree-linux-x86_64.json`
records candidate 390,192 bytes sha256 `66b3a36a...` at commit `c4c9f03...`,
not the current 398,416-byte `395e9f09...` binary. Historical artifacts remain
unchanged.

## Permission-denied hardware-counter probe

The two permission-denied probes run on Linux under a seccomp BPF filter that
returns `SECCOMP_RET_ERRNO | EACCES` for `perf_event_open` at the syscall
boundary. The instrument is implemented in `test/differential_hyperfine.py`
with Python standard-library `ctypes` and `errno`; the probed child calls
`prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)` then
`prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &prog)` before `exec`. On x86_64 the
filter checks audit arch `0xc000003e` and denies syscall 298; on aarch64 it
checks audit arch `0xc00000b7` and denies syscall 241. The filter allows other
audit arch values and other syscalls. On other architectures the harness records
both probes as unavailable with the unsupported-architecture reason instead of
running without denial. Each probe records its audit arch and syscall number in
`notes`.

Host conditions: `Linux 7.3.8-378.current x86_64`, glibc 2.44, Python 3.14.11,
`/proc/sys/kernel/perf_event_paranoid` = 2; candidate `bin/hyperfart` 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`, reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf` at commit
`c5161524980522320c7d3425e714cc0965a869a5` with build
`cargo +1.99.1 build --release --locked` and toolchain
`rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)`.

Commands (default `--repeats 2`, `--timeout 20`):

```sh
PYTHONDONTWRITEBYTECODE=1 python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/phase1-inc1-differential-run1.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
PYTHONDONTWRITEBYTECODE=1 python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report bench/differential-linux-x86_64.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

Both runs exited 0. Both recorded 319 probes (233 match, 83 diverge, 3
unavailable, 0 nondeterministic), with 0 differences between runs in per-probe
status, `repeat_consistent`, or focused fields. The committed report
`bench/differential-linux-x86_64.json` is 942,299 bytes, sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`;
`test/differential_hyperfine.py` is sha256
`2ac6e57fc8f3e9e73a05968d7334dfd337bac2b829fd33dcbc86bbb9474c6ba5`.

- `metrics_permission_denied` (`--metrics cpu_cycles -r 1 true`, focus `exit`,
  `stdout`, `stderr`, `effects`) recorded `match`; both binaries exited 1 with
  empty stdout, no effect files, and 111-byte stderr
  `Error: Metric 'cpu_cycles' is unavailable for 'true'. Check platform support and hardware-counter permissions.`
- `metrics_permission_denied_all_csv` (`--metrics all --export-csv out.csv -r 1
  true`, focus `exit`, `effects`) recorded `match`; both binaries exited 0,
  stderr was empty, and `out.csv` had the same 31-column header containing only
  the five base metric groups with no counter columns. Candidate stdout retains
  the `Outliers:` and `95% CI` lines; stdout is outside this probe's focus.

Limits: the filter denies `perf_event_open` with EACCES at the syscall boundary;
`perf_event_paranoid` remained 2 and no restricted account was used; the probe
does not exercise kernel-side capability, cgroup, or paranoid checks. The filter
covers x86_64 and aarch64 only. Falsifier: a probe status other than `match`, a
nondeterministic probe, any change to the other probe statuses, a failure to
install the filter, or a run where `perf_event_open` is not denied would refute
these claims; none was observed.

<a id="final-tree-baseline"></a>

## Historical final-tree baseline

This section records the historical final-tree baseline run on branch
`increment-6-final-verification` from `main` at
`c4c9f03c94e1cebdd3489ee4344f97a069034d50`. The artifact is
`bench/baseline-final-tree-linux-x86_64.json` (sha256
`3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`,
173,643 bytes), produced by `bench/baseline-linux-x86_64.py`. The numbers in
this section are the final-tree measurements for that commit and are historical;
current-tree measurements are in [Current-tree measurement
record](#current-tree-measurement-record).
`bench/baseline-current-tree-linux-x86_64.json` (sha256
`c732130d0e9507cc2f7a51617cfe19093699b63b2eb679cd76d6f308e279c9fd`),
`bench/baseline-linux-x86_64.json` (sha256
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`), and
`bench/verification-baseline-linux-x86_64.json` (sha256
`ad5b7c94892c2a564331af69f05cd24fb4e076d9cb15f28e69070c45c8da38a6`) are
historical records for earlier commits; their numbers, hashes, and host
conditions do not describe the current tree. Their measurement details are in
[the historical current-tree baseline](#historical-current-tree-baseline),
[the historical measurement baseline](hyperfine-parity-plan.md#measurement-baseline),
and [the historical pre-overhaul verification baseline](hyperfine-parity-plan.md#pre-overhaul-verification-baseline).
Open deferrals and exceptions are tracked in
[the findings register](FINDINGS.md).

### Host, build, and binaries

The run started at `2026-12-21T23:54:13Z` and ended at `2026-12-21T23:54:39Z`
with `duration_seconds` 25.80096472997684; the shell wrapper measured 25.84 s.
The script exited 0 and recorded `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, and `exit_status: 0`.

- Host: Solus 4.9 Serenity with `Linux 7.3.8-378.current x86_64 GNU/Linux`
  (`Linux-7.3.8-378.current-x86_64-with-glibc2.44`), glibc 2.44, AMD Ryzen 9
  9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB
  (200,146,251,776 bytes), and `perf_event_paranoid` 2.
- Host capture load average: `1.51 1.44 1.63 2/3022 44798`; readable
  `scaling_cur_freq` 624,194 kHz (624.194 MHz); measurement-process
  `VmRSS` and `VmHWM` 24,492 KiB (25,079,808 bytes). Per-block load averages
  (1/5/15-minute values) were `direct_true_r20` `1.51 1.44 1.63` to
  `1.51 1.44 1.63`, `direct_sleep005_r10` `1.51 1.44 1.63` to
  `1.44 1.43 1.62`, `shell_true_r20` `1.44 1.43 1.62` to `1.44 1.43 1.62`,
  and the CSV observation `1.44 1.43 1.62` to `1.40 1.42 1.62`. The host is
  shared.
- Toolchain: GNU Fortran (Solus) 15.2.1 20260604, gcc (Solus) 15.2.1
  20260604, GNU Make 4.4.1, GNU strip (GNU Binutils) 2.47.0, file-5.48, and
  CPython 3.14.11. Resolved tools: `true` `/usr/bin/true`, `sleep`
  `/usr/bin/sleep`, and `sh` `/usr/bin/sh`.
- Gate: `make clean && make build && make test` exited 0 at commit
  `c4c9f03c94e1cebdd3489ee4344f97a069034d50` on branch
  `increment-6-final-verification` in 68.88 s with no source changes and zero
  lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`. The gate passed
  `passed: leak audit (11 cases)`, `ok: pty progress rendering, phases,
  widths, and visibility`, the documentation verification lines (7 files, 59
  links, 45 anchors; 27 help options, 30 documented options, 3 documented
  exceptions; 318 probes with 231 match, 83 diverge, 4 unavailable, 0
  nondeterministic), and `test/test_probe_definitions.py`.
- Makefile flags: `FFLAGS = -std=f2023 -Wall -Wextra -I src -Os`,
  `TEST_FFLAGS = $(FFLAGS) -fcheck=all` (expanded
  `-std=f2023 -Wall -Wextra -I src -Os -fcheck=all`), C compilation
  `$(CC) $(CFLAGS) -Wall -Wextra -c $< -o $@`, and link
  `$(FC) $(FFLAGS) $(APP_OBJS) $(PLATFORM_LDFLAGS) $(PRODUCTION_LDFLAGS) -o $@`.
  The Makefile sha256 is
  `7f5ca5fc75b333bc4b5d0782ff1f323cc825c09ef34c5cf4ac55a7ce56d44d8d`; the
  Makefile has no production `strip` recipe.

| Binary | Path | State | Size (bytes) | sha256 | Version |
| --- | --- | --- | ---: | --- | --- |
| hyperfart | `bin/hyperfart` | `stripped` | 390,192 | `66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba` | `hyperfart 0.1.0` |
| hyperfart re-stripped copy | temporary copy, removed after measurement | `stripped` | 390,192 | `9182ab0a9262fb8cddb1eac5bcf4df5ae17487010a90f42f0eb2ed72280b7cb6` | `hyperfart 0.1.0` |
| hyperfine reference | `/tmp/hf-ref-impl/target/release/hyperfine` | `stripped` | 1,390,536 | `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf` | `hyperfine 2.0.0` |

The reference binary was reused from the existing clean checkout at commit
`c5161524980522320c7d3425e714cc0965a869a5`, matching the pin. The artifact
records `source_commit_matches_pin`, `version_matches_expected`,
`size_matches_expected`, and `sha256_matches_expected` all true, build command
`cargo +1.99.1 build --release --locked`, toolchain `rustc 1.99.1
(58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)`, and
`[profile.release]` lines `lto = true`, `strip = true`, `codegen-units = 1`.
The production `bin/hyperfart` is already stripped by `-Wl,-s`; the script
copy and `strip --strip-all` produced the re-stripped copy at
`/tmp/hyperfart-baseline-jv1vbdt_/hyperfart.stripped` with matching `--version`
output, and the script recorded `removed_after_measurement: true`.

### Procedure and commands

The exact baseline command was:

```sh
python3 bench/baseline-linux-x86_64.py \
  --output bench/baseline-final-tree-linux-x86_64.json \
  --build-gate-result "make clean && make build && make test exited 0 at commit c4c9f03c94e1cebdd3489ee4344f97a069034d50 (branch increment-6-final-verification) in 68.88 s with no source changes and zero warning/error lines"
```

The script used default sampling: 15 timed invocations and 2 discarded warmup
invocations per workload and tool, 30 s per-invocation timeout, 300 s global
budget, and alternating candidate-first on even sample indexes and
reference-first on odd sample indexes. Workloads:

- `direct_true_r20`: `--warmup 0 --runs 20 true`.
- `direct_sleep005_r10`: `--warmup 2 --runs 10 "sleep 0.05"`, where
  `"sleep 0.05"` is one positional argument.
- `shell_true_r20`: `-S --warmup 0 --runs 20 true`.

### Measured external tool-process results

Values are from the final-tree artifact; seconds are rounded to six decimal
places for display and raw floats are in the JSON. `n = 15` for every row.
`peak_rss_bytes` is in bytes with `stdev = 0` for every row. These values are
measurements for these binaries under the recorded host, load, and commands;
they are not a size, speed, or memory superiority claim.

| Workload | Tool | Metric | n | Mean | Median | Stdev | Min | Max |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | candidate | `wall_seconds` | 15 | 0.004102 | 0.004071 | 0.000283 | 0.003755 | 0.004715 |
| `direct_true_r20` | candidate | `user_seconds` | 15 | 0.003470 | 0.003560 | 0.000428 | 0.002512 | 0.003997 |
| `direct_true_r20` | candidate | `system_seconds` | 15 | 0.000626 | 0.000317 | 0.000616 | 0.000142 | 0.002182 |
| `direct_true_r20` | candidate | `peak_rss_bytes` | 15 | 25489408 | 25489408 | 0 | 25489408 | 25489408 |
| `direct_true_r20` | reference | `wall_seconds` | 15 | 0.004480 | 0.004338 | 0.000425 | 0.004059 | 0.005630 |
| `direct_true_r20` | reference | `user_seconds` | 15 | 0.003695 | 0.003883 | 0.000579 | 0.002628 | 0.004554 |
| `direct_true_r20` | reference | `system_seconds` | 15 | 0.000870 | 0.000537 | 0.000647 | 0.000169 | 0.002203 |
| `direct_true_r20` | reference | `peak_rss_bytes` | 15 | 25489408 | 25489408 | 0 | 25489408 | 25489408 |
| `direct_sleep005_r10` | candidate | `wall_seconds` | 15 | 0.607978 | 0.606882 | 0.002705 | 0.606490 | 0.614975 |
| `direct_sleep005_r10` | candidate | `user_seconds` | 15 | 0.004164 | 0.004425 | 0.000732 | 0.002800 | 0.004950 |
| `direct_sleep005_r10` | candidate | `system_seconds` | 15 | 0.001996 | 0.001592 | 0.000903 | 0.000945 | 0.003465 |
| `direct_sleep005_r10` | candidate | `peak_rss_bytes` | 15 | 25489408 | 25489408 | 0 | 25489408 | 25489408 |
| `direct_sleep005_r10` | reference | `wall_seconds` | 15 | 0.607708 | 0.607448 | 0.001208 | 0.606919 | 0.611923 |
| `direct_sleep005_r10` | reference | `user_seconds` | 15 | 0.004907 | 0.005353 | 0.001089 | 0.003091 | 0.006377 |
| `direct_sleep005_r10` | reference | `system_seconds` | 15 | 0.001841 | 0.001972 | 0.000983 | 0.000416 | 0.003178 |
| `direct_sleep005_r10` | reference | `peak_rss_bytes` | 15 | 25489408 | 25489408 | 0 | 25489408 | 25489408 |
| `shell_true_r20` | candidate | `wall_seconds` | 15 | 0.038088 | 0.037789 | 0.001168 | 0.036966 | 0.040885 |
| `shell_true_r20` | candidate | `user_seconds` | 15 | 0.028905 | 0.029235 | 0.002091 | 0.024700 | 0.032090 |
| `shell_true_r20` | candidate | `system_seconds` | 15 | 0.009020 | 0.009212 | 0.002384 | 0.005633 | 0.012856 |
| `shell_true_r20` | candidate | `peak_rss_bytes` | 15 | 25489408 | 25489408 | 0 | 25489408 | 25489408 |
| `shell_true_r20` | reference | `wall_seconds` | 15 | 0.038813 | 0.038536 | 0.001064 | 0.037721 | 0.041071 |
| `shell_true_r20` | reference | `user_seconds` | 15 | 0.029476 | 0.030238 | 0.001965 | 0.024642 | 0.032544 |
| `shell_true_r20` | reference | `system_seconds` | 15 | 0.009544 | 0.008725 | 0.002226 | 0.007440 | 0.014596 |
| `shell_true_r20` | reference | `peak_rss_bytes` | 15 | 25489408 | 25489408 | 0 | 25489408 | 25489408 |

Wall-time sample standard deviations range from 0.000283 s on `direct_true_r20`
to 0.002705 s on `direct_sleep005_r10`; median and mean differences stay within
the recorded spreads. The `true` workloads approach process and scheduler
resolution, so dispersion is reported rather than treating a single run as a
claim.

### Reported CSV observation for `direct_sleep005_r10`

The script ran 3 interleaved invocations per tool with `--warmup 2 --runs 10
--export-csv <temp-file> "sleep 0.05"`, parsed the single CSV row, and
recorded the reported values. Export-file work is included in the external
process measurement of these invocations and is not merged into the 15-sample
table. `time_wall_clock_unit` is `s` and `memory_peak_resident_unit` is `B`.

| Tool | Invocation | Wall mean (s) | Wall stdev (s) | Memory mean (B) | Memory stdev (B) |
| --- | ---: | ---: | ---: | ---: | ---: |
| candidate | 0 | 0.050926 | 0.001230 | 4350771.2 | 65073.6 |
| reference | 0 | 0.050565 | 0.000031 | 4370432.0 | 3344.4 |
| reference | 1 | 0.050495 | 0.000031 | 4371251.2 | 1727.0 |
| candidate | 1 | 0.050483 | 0.000061 | 4370022.4 | 5935.7 |
| candidate | 2 | 0.050491 | 0.000048 | 4370022.4 | 2325.1 |
| reference | 2 | 0.050492 | 0.000026 | 4367564.8 | 10759.3 |

Candidate reported wall means ranged 0.050483 s to 0.050926 s and reported
memory means 4,350,771.2 B to 4,370,022.4 B; reference wall means ranged
0.050492 s to 0.050565 s and memory means 4,367,564.8 B to 4,371,251.2 B.

### Instrument limits

- Peak RSS is the Linux inherited-parent floor: `wait4` `ru_maxrss` for the
  spawned tool includes pages inherited from the Python measurement process
  before `exec`. Every external `peak_rss_bytes` row in this run recorded the
  same 25,489,408-byte floor (24,892 KiB) with `stdev = 0`, so this instrument
  does not resolve tool-specific peak RSS on these workloads. It is the tool
  process's `ru_maxrss`, not a separate measurement of descendant peak RSS.
- `wait4` CPU totals include CPU used by benchmark children that the tool
  reaped, so this measurement cannot separate tool-only CPU from child CPU,
  especially in shell mode.
- Wall time includes Python spawn and wait overhead and tool startup;
  differences near that overhead cannot be resolved by this instrument.
- The measurement reads no hardware counters or instruction counts.
- The host is shared; load average and readable CPU frequency are recorded,
  and no CPU governor, frequency, `perf_event_paranoid`, or cache state is
  changed.
- Page cache is warm after the discarded warmup invocations; `drop_caches` is
  not used because it requires privilege and would change the system state.
- The measurement covers Linux x86_64 only. No macOS host or macOS reference
  binary is available, and no macOS result is claimed. Windows and
  hardware-counter measurements are out of scope.
- Small workloads such as `true` approach process and scheduler resolution;
  dispersion is reported rather than treating a single run as a claim. These
  values are measurements for the recorded binaries and conditions and make
  no size, speed, or memory superiority claim.

## Precision and host imprint scoreboard

Historical increment 2a record: the artifact hash, candidate hash, and tables
below record the increment 2a run at `e5c0ab0`. The current-tree artifact is
`bench/scoreboard-linux-x86_64.json` (sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`,
2,962,565 bytes) from the [Phase 1 increment 6 record: 12-workload scoreboard
and accuracy
refresh](#phase-1-increment-6-record-12-workload-scoreboard-and-accuracy-refresh);
the current-tree results and limits are in [Current-tree measurement
record](#current-tree-measurement-record). The earlier Phase 1 increment 2
artifact `6a41187...` (2,686,532 bytes) and its 11-workload rows remain
historical. Historical increment 3b rows are in
[Decimal formatting redesign and scoreboard refresh](#decimal-formatting-redesign-and-scoreboard-refresh).

This section records the increment 2a scoreboard on branch
`increment-2a-scoreboard` from `main` at
`e5c0ab0fd938ed29eae04ae0e5237370f3cfa6a0`. The artifact is
`bench/scoreboard-linux-x86_64.json` (sha256
`3b4269ba086244b362529ee979362ec323f0ff4032a7d17756fe184825a5c596`,
2,406,472 bytes), produced by `bench/scoreboard-linux-x86_64.py` with
`python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-linux-x86_64.json`.
The script exited 0 in 97.59 s (wrapper 97.65 s) and recorded `failures: []`,
`aborted: false`, `temporary_directory_removed: true`, all provenance checks
true, ten workloads, one discarded external warmup per workload and tool, ten
samples per workload and tool, two valgrind lackey traces per workload and
tool, and no `unavailable` dimensions.

### Host, binaries, and reference provenance

- Host: Solus 4.9 Serenity with `Linux 7.3.8-378.current x86_64 GNU/Linux`,
  AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal`
  195,455,324 kB, glibc 2.44, and `perf_event_paranoid = 2`. Load average was
  `1.55 1.69 2.21 2/4633 61140` before the scoreboard and
  `1.39 1.57 2.11 2/4610 70149` after; per-workload load averages are in the
  artifact. The host is shared.
- Toolchain: GNU Fortran (Solus) 15.2.1 20260604, gcc (Solus) 15.2.1
  20260604, GNU Make 4.4.1, file-5.48, valgrind-3.28.1, perf 7.3.11, GNU
  Time 1.10, and CPython 3.14.11.
- Candidate: `bin/hyperfart`, 390,192 bytes, sha256
  `66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`,
  `hyperfart 0.1.0`, stripped.
- Reference: `/tmp/hf-ref-impl/target/release/hyperfine`, 1,390,536 bytes,
  sha256 `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
  `hyperfine 2.0.0`, stripped, source checkout `/tmp/hf-ref-impl` at pin
  `c5161524980522320c7d3425e714cc0965a869a5` with clean status.

### Workload timing, CPU, and peak RSS

The measured environment removes `LC_ALL` if present and sets `LC_NUMERIC=C`
while keeping other locale variables and `PATH` inherited. Each workload runs
through both tools with identical argv apart from the script-owned temporary
export path. One discarded external warmup invocation per tool precedes the
ten recorded samples; the warmup invocations are recorded in the artifact. The
tables report sample mean with sample standard deviation in parentheses. Raw
samples are in the artifact.

| Workload | Tool | Wall mean (sd) s | Wall median s | Total CPU mean s | Parent task-clock mean (sd) s | Derived child CPU mean (sd) s | Parent instructions mean | GNU time RSS mean (sd) B |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | candidate | 0.004053 (0.000246) | 0.003989 | 0.004057 | 0.001118 (0.000215) | 0.002939 (0.000255) | 1,411,010 | 3,190,784 (34,648) |
| `direct_true_r20` | reference | 0.004224 (0.000115) | 0.004178 | 0.004295 | 0.001551 (0.000308) | 0.002745 (0.000311) | 4,917,857 | 3,599,565 (42,383) |
| `direct_sleep005_r10` | candidate | 0.556003 (0.000230) | 0.555995 | 0.005295 | 0.001316 (0.000476) | 0.003979 (0.000560) | 1,017,588 | 4,374,118 (1,295) |
| `direct_sleep005_r10` | reference | 0.556656 (0.000441) | 0.556535 | 0.006082 | 0.001523 (0.000201) | 0.004559 (0.000572) | 3,079,304 | 4,373,299 (1,979) |
| `shell_sleep005_r10` | candidate | 0.590783 (0.001118) | 0.590380 | 0.040046 | 0.002385 (0.000545) | 0.037661 (0.001014) | 2,418,812 | 5,818,368 (9,108) |
| `shell_sleep005_r10` | reference | 0.592338 (0.000714) | 0.592315 | 0.041885 | 0.003487 (0.000932) | 0.038398 (0.001166) | 13,455,747 | 5,818,778 (5,181) |
| `parameter_scan_r2` | candidate | 0.062413 (0.000124) | 0.062366 | 0.002078 | 0.000844 (0.000241) | 0.001234 (0.000310) | 1,006,118 | 4,370,842 (1,295) |
| `parameter_scan_r2` | reference | 0.062623 (0.000197) | 0.062576 | 0.002347 | 0.000890 (0.000166) | 0.001457 (0.000152) | 1,768,372 | 4,373,299 (1,979) |
| `export_json` | candidate | 0.000858 (0.000078) | 0.000828 | 0.000829 | 0.000720 (0.000077) | 0.000109 (0.000117) | 3,238,632 | 3,390,259 (131,343) |
| `export_json` | reference | 0.000695 (0.000040) | 0.000680 | 0.000664 | 0.000558 (0.000103) | 0.000106 (0.000093) | 763,553 | 3,528,704 (167,143) |
| `export_csv` | candidate | 0.000674 (0.000024) | 0.000672 | 0.000646 | 0.000520 (0.000088) | 0.000126 (0.000074) | 1,107,779 | 3,368,960 (128,389) |
| `export_csv` | reference | 0.000650 (0.000027) | 0.000640 | 0.000624 | 0.000570 (0.000131) | 0.000054 (0.000122) | 724,332 | 3,608,166 (26,786) |
| `export_markdown` | candidate | 0.000614 (0.000041) | 0.000606 | 0.000586 | 0.000510 (0.000074) | 0.000076 (0.000074) | 500,425 | 3,226,010 (106,552) |
| `export_markdown` | reference | 0.000663 (0.000054) | 0.000650 | 0.000633 | 0.000596 (0.000156) | 0.000037 (0.000163) | 702,042 | 3,597,517 (39,385) |
| `export_asciidoc` | candidate | 0.000652 (0.000059) | 0.000637 | 0.000620 | 0.000489 (0.000098) | 0.000131 (0.000106) | 497,928 | 3,216,998 (77,264) |
| `export_asciidoc` | reference | 0.000708 (0.000070) | 0.000685 | 0.000676 | 0.000553 (0.000097) | 0.000124 (0.000136) | 701,527 | 3,577,037 (108,577) |
| `export_orgmode` | candidate | 0.000645 (0.000047) | 0.000625 | 0.000617 | 0.000516 (0.000117) | 0.000102 (0.000139) | 497,624 | 3,210,445 (94,392) |
| `export_orgmode` | reference | 0.000675 (0.000040) | 0.000665 | 0.000644 | 0.000471 (0.000057) | 0.000173 (0.000054) | 702,980 | 3,464,397 (229,805) |
| `debug_report` | candidate | 0.000462 (0.000045) | 0.000446 | 0.000429 | 0.000479 (0.000055) | -0.000050 (0.000048) | 1,241,462 | 3,206,758 (39,404) |
| `debug_report` | reference | 0.000494 (0.000012) | 0.000497 | 0.000478 | 0.000551 (0.000122) | -0.000073 (0.000124) | 992,818 | 3,310,387 (103,023) |

External wall time includes Python spawn and wait overhead; wait4 CPU includes
waited descendants. Parent task-clock, cycles, and instructions come from a
separate `perf stat -j --no-inherit -e task-clock:u,cycles:u,instructions:u`
invocation. Derived child CPU is the unclamped difference between external
wait4 total CPU and parent task-clock from those separate invocations; it is an
estimate that includes shell and child CPU plus accounting mismatch and timer
granularity, and negative values are recorded as observed. The two negative
`debug_report` values are recorded without clamping.

### Footprint, descriptors, and child processes

Parent-pid-filtered syscall counts and descriptor high-water marks come from
two valgrind lackey traces per tool and workload. The parent pid is parsed from
the lackey Command header; pre-exec child syscalls under cloned child pids are
excluded. Descriptor tracking covers `open`, `openat`, `openat2`, `creat`,
`close`, `dup`, `dup2`, `dup3`, `pipe`, `pipe2`, `socket`, `accept`, `accept4`,
`perf_event_open`, `fcntl` (F_DUPFD and F_DUPFD_CLOEXEC), and the other listed
returning calls in the artifact; descriptors 0-2 are inherited and reported
separately. No `pipe`, `pipe2`, or `socketpair` call appeared on these
workloads, so no descriptor number was unresolved. Child process count totals
successful parent-pid `clone`, `clone3`, `fork`, and `vfork` calls.

| Workload | Tool | Parent syscalls trace 1 | Syscall traces identical | Max fd | Opened descriptor calls | Child processes |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| `direct_true_r20` | candidate | 699 | no | 7 | 126 | 20 |
| `direct_true_r20` | reference | 900 | yes | 10 | 165 | 21 |
| `direct_sleep005_r10` | candidate | 410 | no | 7 | 67 | 11 |
| `direct_sleep005_r10` | reference | 599 | yes | 10 | 88 | 13 |
| `shell_sleep005_r10` | candidate | 1015 | yes | 3 | 67 | 61 |
| `shell_sleep005_r10` | reference | 1596 | no | 5 | 188 | 64 |
| `parameter_scan_r2` | candidate | 224 | yes | 7 | 30 | 4 |
| `parameter_scan_r2` | reference | 315 | yes | 10 | 37 | 6 |
| `export_json` | candidate | 126 | yes | 7 | 14 | 1 |
| `export_json` | reference | 120 | yes | 10 | 15 | 1 |
| `export_csv` | candidate | 125 | yes | 7 | 14 | 1 |
| `export_csv` | reference | 118 | yes | 10 | 15 | 1 |
| `export_markdown` | candidate | 125 | yes | 7 | 14 | 1 |
| `export_markdown` | reference | 118 | yes | 10 | 15 | 1 |
| `export_asciidoc` | candidate | 125 | yes | 7 | 14 | 1 |
| `export_asciidoc` | reference | 118 | yes | 10 | 15 | 1 |
| `export_orgmode` | candidate | 125 | yes | 7 | 14 | 1 |
| `export_orgmode` | reference | 118 | yes | 10 | 15 | 1 |
| `debug_report` | candidate | 96 | yes | 3 | 6 | 0 |
| `debug_report` | reference | 334 | no | 3 | 5 | 1 |

Syscall trace differences were recorded for four tool/workload rows:
`direct_true_r20` candidate `read` 127 versus 130,
`direct_sleep005_r10` candidate `read` 67 versus 66 and `write` 7 versus 8,
`shell_sleep005_r10` reference `clock_gettime` 274 versus 279 and `futex`
19 versus 20, and `debug_report` reference `futex` 63 versus 65. All other
tool/workload syscall counts were identical across the two traces, and
descriptor high-water fields and child process counts were identical across
the two traces for every tool and workload.

Page faults, block I/O, and context switches from wait4 and `/usr/bin/time -v`
are recorded per workload and tool in the artifact. Wait4 minor faults ranged
120.2 to 11,264.0, major faults were 0.0 in all rows, `ru_inblock` and
`ru_oublock` were 0.0 in all rows, voluntary context switches ranged 1.0 to
204.4, and involuntary context switches ranged 0.0 to 21.7. GNU time minor
faults ranged 131.0 to 11,279.0, major faults were 0.0 in all rows, file system
inputs and outputs were 0.0 in all rows, voluntary context switches ranged 0.9
to 204.1, and involuntary context switches ranged 0.0 to 16.8. Block counts are
filesystem I/O accounting units, not bytes, and wait4 rusage includes waited
descendants.

### Candidate-minus-reference deltas

The sign convention is candidate minus reference; positive means the candidate
value is larger. Deltas compare sample means for timing, CPU, and RSS, and
trace-1 counts for footprint columns.

| Workload | Wall mean delta s | Parent task-clock delta s | Parent instructions delta | GNU RSS mean delta B | Max fd delta | Child count delta | Parent syscalls delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | -0.000171 | -0.000432 | -3,506,847 | -408,781 | -3 | -1 | -201 |
| `direct_sleep005_r10` | -0.000653 | -0.000207 | -2,061,716 | 819 | -3 | -2 | -189 |
| `shell_sleep005_r10` | -0.001556 | -0.001102 | -11,036,935 | -410 | -2 | -3 | -581 |
| `parameter_scan_r2` | -0.000209 | -0.000046 | -762,254 | -2,458 | -3 | -2 | -91 |
| `export_json` | 0.000163 | 0.000161 | 2,475,079 | -138,445 | -3 | +0 | +6 |
| `export_csv` | 0.000024 | -0.000050 | 383,447 | -239,206 | -3 | +0 | +7 |
| `export_markdown` | -0.000048 | -0.000085 | -201,616 | -371,507 | -3 | +0 | +7 |
| `export_asciidoc` | -0.000057 | -0.000064 | -203,599 | -360,038 | -3 | +0 | +7 |
| `export_orgmode` | -0.000029 | 0.000044 | -205,355 | -253,952 | -3 | +0 | +7 |
| `debug_report` | -0.000033 | -0.000072 | 248,644 | -103,629 | +0 | -1 | -238 |

### Sleep calibration

The calibration measured the true wall time of a direct `sleep 0.05` child
with `sleep 0.05` resolved to `/usr/bin/sleep` after 2 warmup and 20 recorded
samples. The instrument reads `time.monotonic_ns()` before `os.posix_spawn`
and after `os.wait4`; the span includes spawn, exec, and wait overhead. The
measured true wall time was mean 0.050531 s, median 0.050492 s, sample
standard deviation 0.000098 s, min 0.050434 s, and max 0.050764 s, which is
+0.000531 s (+1.06%) above the nominal 0.05 s. Conditions were `LC_ALL`
removed, `LC_NUMERIC=C`, inherited `PATH` and other locale variables, and a
shared host. Raw calibration samples are in the artifact under
`calibration.sleep_0.05`; this measured true value bounds the nominal 0.05 s
`direct_sleep005_r10` and `shell_sleep005_r10` workloads.

### Instrument limits

- External wall time includes Python spawn and wait overhead and tool startup;
  differences near that overhead cannot be resolved. Wait4 rusage includes
  reaped descendants, so unseparated total CPU, page faults, block counts, and
  context switches cannot attribute tool CPU or tool-only resources.
- Parent perf counters cover the parent tool process in user space only;
  `--no-inherit` excludes descendants and `:u` excludes kernel time. Parent
  instructions and cycles have no call graphs. Derived child CPU spans two
  instruments and two separate invocations per sample, includes accounting
  mismatch and timer granularity, and is unclamped. No perf dimension was
  unavailable; `perf_event_paranoid` was 2 and perf counters worked for both
  binaries. The artifact records explicit `unavailable` objects with the
  instrument error if perf counters are denied at run time.
- The `/usr/bin/time` parent floor measured mean 1,511,424 B (median
  1,449,984 B, min 1,363,968 B, max 1,646,592 B, n = 5) for `/bin/true`.
  Wait4 inherited-parent RSS floors ranged 29,274,112 B to 31,236,096 B across
  workloads. Both instruments measure tool-process peak RSS, not descendant
  peak RSS; values near their inherited floor are not resolvable.
- Valgrind lackey syscall counts come from valgrind's syscall translation, not
  kernel tracepoints or strace. Counts exclude traced children after exec and
  pre-exec child syscalls in the cloned child pid; counts depend on PATH,
  environment, glibc, kernel, and workload. Syscall counts, descriptor
  high-water marks, and child process counts are static footprint instruments
  unrelated to timing. Descriptor high-water marks track the listed syscalls,
  report inherited descriptors 0-2 separately, and exclude valgrind-internal
  descriptors not present in the guest trace. Child process counts include
  successful parent-pid `clone`, `clone3`, `fork`, and `vfork` calls and
  exclude children spawned by children.
- The host is shared; load averages before and after the scoreboard and per
  workload are recorded. No CPU governor, frequency, affinity, cache state, or
  `perf_event_paranoid` is changed, and `drop_caches` is not used. The
  measurements cover Linux x86_64 only and make no superiority claim.

## Accuracy suite

Historical increment 2b record: the artifact hash, candidate hash, host, and
tables in this section record the increment 2b accuracy run at `4af7c78`. The
current-tree artifact is `bench/accuracy-linux-x86_64.json` (sha256
`fc7844eafdd791281f4020e4bf0ae129213f418897d9f98fe60bd78585c6e59f`,
761,209 bytes) from the Phase 1 increment 6 refresh with candidate `bin/hyperfart`
398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
scoreboard sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`; the
current-tree summary is in [Current-tree measurement
record](#current-tree-measurement-record), and its provenance, host-baseline
check, and Phase 3 input are in
[Phase 1 increment 6 record: 12-workload scoreboard and accuracy
refresh](#phase-1-increment-6-record-12-workload-scoreboard-and-accuracy-refresh).
The earlier Phase 1 increment 2 accuracy artifact `9aaf1c7e...` (760,789 bytes)
bound to scoreboard `6a41187...` remains historical.

This section records the increment 2b accuracy suite on branch
`increment-2b-accuracy` from `main` at
`4af7c782d02b3564cd2cfc5566b21ee0886e3b66`. The increment 2b artifact is
`bench/accuracy-linux-x86_64.json` (sha256
`d39f6aeb108d7d1b2b8597d1d3e080a5f94670546629cad8032565cd7db79d09`,
758,875 bytes), produced by `python3 bench/accuracy-linux-x86_64.py --output
bench/accuracy-linux-x86_64.json`. The script exited 0 in 45.35 s (wrapper
46 s) and recorded `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, exit status 0, and all provenance checks
true. The suite is manual and is not invoked by `make test` or CI. It compiles
`bench/ref_timer.c` unchanged and `bench/accuracy_helpers.c` with gcc into a
script-owned temporary directory that is removed before exit. The script
asserts provenance, structural completeness, successful exit codes, and the
600 s time bound, and asserts no accuracy threshold.

### Host, toolchain, and provenance

Host: Solus 4.9 Serenity with `Linux 7.3.8-378.current x86_64 GNU/Linux`,
AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal`
195,455,324 kB, `MemAvailable` 127,730,908 kB, `SwapTotal` 8,388,604 kB,
`SwapFree` 224 kB, glibc 2.44, and `perf_event_paranoid = 2`. The host memory
and swap values are recorded as observed and no memory pressure or swap state
is controlled. Transparent hugepage `enabled` was `[always] madvise never`,
`defrag` was `always defer defer+madvise [madvise] never`, and the helper page
size was 4,096 bytes. Load average was `0.27 1.26 1.77 1/4574 43211` before
the run and `0.20 1.10 1.69 2/4577 44318` after; per-case load averages are in
the artifact. Readable `scaling_cur_freq` at capture was 624,194 kHz, which
varies with host activity. Toolchain: GNU Fortran (Solus) 15.2.1 20260604,
gcc (Solus) 15.2.1 20260604, GNU Make 4.4.1, file-5.48, GNU Time 1.10,
Python 3.14.11, and `SC_CLK_TCK` 100. The host is shared; no CPU governor,
frequency, affinity, cache state, or `perf_event_paranoid` value is changed,
and `drop_caches` is not used.

Candidate: `bin/hyperfart`, 390,192 bytes, sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`,
`hyperfart 0.1.0`, stripped. Reference:
`/tmp/hf-ref-impl/target/release/hyperfine`, 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`hyperfine 2.0.0`, stripped, source checkout `/tmp/hf-ref-impl` at pin
`c5161524980522320c7d3425e714cc0965a869a5` with clean status, build command
`cargo +1.99.1 build --release --locked`. The artifact records all provenance
checks as passed.

### Host baseline status

Historical increment 2b pointer: the increment 2b artifact recorded
`bench/scoreboard-linux-x86_64.json` (sha256
`3b4269ba086244b362529ee979362ec323f0ff4032a7d17756fe184825a5c596`) and an
empty `git diff` against the increment 2a base. That commit-interval assertion
was obsolete after later source and scoreboard changes. The increment 20
refresh replaced it with the current-state check; the current Phase 1 increment
6 refresh records in
[Phase 1 increment 6 record: 12-workload scoreboard and accuracy refresh](#phase-1-increment-6-record-12-workload-scoreboard-and-accuracy-refresh)
that the current `host_baseline_status` records `artifact_sha256_matches: true`,
`satisfies_phase_2_host_baseline_refresh: true`, all six checks true,
`observed_artifact_sha256` and `expected_artifact_sha256`
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`,
`repo_head_commit_at_run_time` `b6b0294e92cc9253e8a68dbcb7296b55d3025332`,
`repo_branch_at_run_time` `phase-1-increment-6-12-workload-scoreboard`,
`repo_worktree_clean_at_run_time: true`, and
`repo_worktree_status_at_run_time: ""`. The earlier Phase 1 increment 2 refresh
recorded `6a41187...` at HEAD `5f3a8f12ae1017cc540c0f8718892048013a4f23` on
branch `phase-1-increment-2-scoreboard-workload` and remains historical.
Candidate identity is established by
the 398,416-byte size and sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`, not by
the HEAD field when the worktree is dirty. No new baseline artifact was
produced, and `bench/baseline-linux-x86_64.py` outputs and existing baseline
artifacts are unchanged.

### True-value definitions and validity conditions

- `ref_timer` calibration. `bench/ref_timer.c` brackets `posix_spawnp` plus
  wait with `clock_gettime(CLOCK_MONOTONIC)`, so each timed sample includes
  spawn and wait overhead; this calibrates external timer overhead for the
  sleep comparisons. The instrument cannot separate child-internal execution
  from spawn and wait, or kernel scheduling delay and timer slack from wall
  time. It is valid as an external overhead calibration when the workload is
  measured through the same spawn-plus-wait path.
- Sleep `end_to_end_true`. External `CLOCK_MONOTONIC` bracket around
  `posix_spawnp` plus `wait4` of `/usr/bin/sleep D`, including spawn, exec,
  loader, child exit, and wait overhead. The helper `bracket` mode uses the
  same bracket as `bench/ref_timer.c` wait4 mode and prints one sample per
  timed run. The instrument cannot see child-internal execution separate from
  spawn and wait. It is valid when the sleep duration is far above spawn and
  wait overhead and shared-host load is recorded; kernel timer slack and sleep
  overshoot remain inside the bracket.
- Sleep `sleep_only_true`. A helper child records
  `clock_gettime(CLOCK_MONOTONIC)` immediately before and after
  `clock_nanosleep(CLOCK_MONOTONIC)`, excluding process start, exec, loader,
  exit, and wait. The instrument cannot separate kernel timer slack, sleep
  overshoot, and scheduler wakeup delay from the span. It is valid when the
  nominal sleep is far above clock and process overhead and shared-host load
  is recorded.
- Tool-reported sleep wall. The wall mean and per-run samples come from the
  tool JSON export summary `time_wall_clock` and measurement values of
  schema_version 2. Tool-reported wall covers the child launch and wait span,
  not tool startup or report rendering; JSON export writing occurs after the
  measured runs. In shell mode each invocation runs the 50-launch shell
  calibration and the reported value uses calibrated shell startup
  subtraction. The instrument is valid when the tool exits 0 and writes the
  requested run count and metric fields, and run-to-run variance and
  across-invocation variance are reported separately.
- CPU-burn true value. The child busy-loops in user space until its own
  `clock_gettime(CLOCK_PROCESS_CPUTIME_ID)` reaches 0.2 s, then records
  `getrusage(RUSAGE_SELF)` `ru_utime` and `ru_stime` and its process CPU time
  in a script-owned truth file; true user CPU is self-measured `ru_utime` and
  true total CPU is `ru_utime + ru_stime`. The instrument cannot see an
  external physical CPU-time standard because the true value and the
  tool-reported CPU both derive from kernel CPU accounting; it tests tool
  reporting and aggregation against the child's own kernel clock. It is valid
  when the target is far above kernel CPU accounting granularity, the burn is
  single-threaded user-space work, no CPU affinity or frequency control is
  applied, and shared-host load is recorded. The measured `SC_CLK_TCK` is 100.
- Allocation true value. The helper allocates N bytes with `malloc`, writes
  one byte per 4,096-byte page, and exits 0; an `alloc 0` helper runs through
  the same path as baseline. Excess is raw tool-reported peak RSS minus the
  paired `alloc 0` baseline. The instrument cannot separate touched
  allocation bytes from code, libraries, stack, heap metadata, page tables,
  and inherited parent pages, and values near the process or inherited-parent
  floor are not resolvable. It is valid for the recorded 8 MiB and 32 MiB
  sizes above those floors, with every page touched and confirmed by helper
  truth rows; available memory, swap state, page size, and transparent
  hugepage state are recorded. The `alloc 0` baseline reports the tool
  parent's inherited floor when that floor exceeds the helper child's own
  resident set, so excess can understate N by that floor difference.
- External allocation cross-checks. GNU time `-v` reports direct helper child
  peak RSS with the GNU time parent floor, measured on `/bin/true` as mean
  1,449,984 B with sample standard deviation 0 B over 5 runs. The helper
  `alloc 0` baseline through GNU time is mean 1,985,740.8 B (sample standard
  deviation 34,803.95 B, n = 5), so both sizes are above the floor. Python
  `os.wait4` direct measurement records `ru_maxrss`, but its inherited-parent
  floor in this run is 36,200,448 B (the `alloc 0` raw value, n = 5), which
  exceeds the helper peaks near 10.5 MB and 35.6 MB; that cross-check cannot
  resolve either allocation and is recorded with its limit. GNU time is the
  resolving external cross-check.

### `ref_timer` calibration results

The compile command `gcc -O2 -Wall -Wextra -o <temp>/ref_timer
bench/ref_timer.c` exited 0 with no output, and the source hash is recorded in
the artifact. Each mode ran 2 warmup and 20 timed runs and printed one line
with the command, mean, min, and max. Raw printed lines and command lines are
in the artifact under `calibration.ref_timer.runs`.

| Child | Mode | Mean s | Min s | Max s |
| --- | --- | ---: | ---: | ---: |
| `/usr/bin/true` | `waitpid` | 0.000148872 | 0.000141400 | 0.000169500 |
| `/usr/bin/true` | `wait4` | 0.000154007 | 0.000147179 | 0.000171639 |
| `/usr/bin/sleep 0.05` | `waitpid` | 0.051060986 | 0.050841765 | 0.051394473 |
| `/usr/bin/sleep 0.05` | `wait4` | 0.051011022 | 0.050642806 | 0.051424273 |

`wait4` minus `waitpid` for `/usr/bin/true` is mean +0.000005135 s, min
+0.000005779 s, max +0.000002139 s. For `/usr/bin/sleep 0.05` the difference is
mean -0.000049964 s, min -0.000198959 s, max +0.000029800 s. The extrema are
independent samples per mode; the differences are measurements for these 20
sample runs and make no claim beyond the recorded dispersion.

### Sleep true values and tool-reported errors

Each true value used 2 warmup and 20 recorded samples. The artifact records
raw samples, summaries, commands, and per-case load averages under
`calibration.sleep_true_values` and in each accuracy case
`true_value_definitions`.

| Nominal s | True definition | Mean s | Sample sd s | Median s | Min s | Max s |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 0.01 | `end_to_end_true` | 0.010334573 | 0.000051537 | 0.010312021 | 0.010285770 | 0.010472409 |
| 0.01 | `sleep_only_true` | 0.010053021 | 0.000000400 | 0.010053017 | 0.010052361 | 0.010053831 |
| 0.05 | `end_to_end_true` | 0.051151992 | 0.000165669 | 0.051211245 | 0.050847835 | 0.051376242 |
| 0.05 | `sleep_only_true` | 0.050238616 | 0.000169659 | 0.050168054 | 0.050052117 | 0.050549506 |
| 0.25 | `end_to_end_true` | 0.251157044 | 0.000201808 | 0.251265018 | 0.250824430 | 0.251431767 |
| 0.25 | `sleep_only_true` | 0.250279014 | 0.000132331 | 0.250329530 | 0.250050621 | 0.250507400 |

Tool invocations used `--warmup 0 --runs 10 --style none --metrics
time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident
--export-json <temp-file>` with a single positional command `sleep D`. Each
tool and case was invoked 3 times. Signed error is tool-reported mean minus
the true mean; relative error percent is signed error divided by the true
mean; within-run variance is the sample variance of the 10 per-run reported
wall values, averaged over the 3 invocations; across-invocation variance is
the sample variance of the 3 reported invocation means. Raw per-run samples
and all 3 invocation commands are in the artifact.

| Case | Tool | Reported mean s | Signed error vs `end_to_end_true` s (%) | Signed error vs `sleep_only_true` s (%) | Within-run variance s² | Across-invocation variance s² |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| direct 0.01 | candidate | 0.010656912 | +0.000322338 (+3.119%) | +0.000603890 (+6.007%) | 2.0305e-06 | 2.6384e-07 |
| direct 0.01 | reference | 0.010369944 | +0.000035371 (+0.342%) | +0.000316923 (+3.153%) | 1.8254e-09 | 1.1796e-09 |
| direct 0.05 | candidate | 0.051104304 | -0.000047687 (-0.093%) | +0.000865688 (+1.723%) | 4.9907e-08 | 1.4660e-08 |
| direct 0.05 | reference | 0.051103998 | -0.000047993 (-0.094%) | +0.000865382 (+1.723%) | 5.4257e-08 | 1.6384e-09 |
| direct 0.25 | candidate | 0.251195627 | +0.000038583 (+0.015%) | +0.000916612 (+0.366%) | 2.5247e-08 | 8.7041e-10 |
| direct 0.25 | reference | 0.251118149 | -0.000038895 (-0.015%) | +0.000839135 (+0.335%) | 2.4689e-08 | 2.8535e-09 |
| shell 0.05 | candidate | 0.051285918 | +0.000133926 (+0.262%) | +0.001047301 (+2.085%) | 1.1832e-07 | 8.7912e-09 |
| shell 0.05 | reference | 0.051386722 | +0.000234730 (+0.459%) | +0.001148105 (+2.285%) | 1.7055e-07 | 5.8792e-10 |

The direct 0.01 candidate first recorded run was 0.020066 s while its other
runs were 0.0103 to 0.0105 s; that first-run value dominates the candidate
within-run variance for that case. Shell mode adds `-S` and each invocation
runs the 50-launch shell calibration; the reported wall is compared against
the same direct true definitions as the direct case. All three true-value and
tool values are recorded without a superiority claim.

### CPU-burn results

The helper ran a single-threaded user-space busy loop to 0.2 s on
`CLOCK_PROCESS_CPUTIME_ID`, with 3 tool invocations of 5 runs each for each
tool. True user CPU is the child's self-measured `ru_utime` mean over the
invocation's 5 runs; true total CPU is self-measured `ru_utime + ru_stime`.
Reported user and total CPU come from the tool JSON summary `time_user` and
`time_cpu` means and per-run measurement values. Raw truth rows and reported
samples are in the artifact.

| Metric | Tool | True mean s | Reported mean s | Signed error s (%) | Within-run variance s² | Across-invocation variance s² | True across-invocation variance s² |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| user CPU | candidate | 0.182733733 | 0.182783067 | +0.000049333 (+0.027%) | 1.4466e-05 | 1.4728e-07 | 1.5645e-07 |
| user CPU | reference | 0.180673933 | 0.180728067 | +0.000054133 (+0.030%) | 1.4239e-05 | 4.6077e-06 | 4.6494e-06 |
| total CPU | candidate | 0.200210933 | 0.200269800 | +0.000058867 (+0.029%) | 4.5172e-09 | 3.5336e-09 | 1.8120e-09 |
| total CPU | reference | 0.200220533 | 0.200287333 | +0.000066800 (+0.033%) | 1.8263e-09 | 2.0264e-09 | 7.4745e-10 |

The direct wrapper `os.posix_spawn` plus `wait4` cross-check over 5 helper
runs measured external `ru_utime` mean 0.1797854 s against self `ru_utime`
mean 0.1797336 s (difference +0.0000518 s) and external total CPU mean
0.2003688 s against self total mean 0.2003014 s (difference +0.0000674 s).
The true value and the tool-reported CPU both derive from kernel CPU
accounting; the case tests tool reporting and aggregation against the child's
own kernel clock, not against an external physical CPU-time standard. No CPU
contention or frequency control is applied, and shared-host load is recorded.

### Allocation results

The helper allocated 0, 8 MiB (8,388,608 B), and 32 MiB (33,554,432 B) and
touched every 4,096-byte page. Each tool ran 3 invocations of 5 runs per size;
the `alloc 0` baseline ran through the same tool path. Raw peak, baseline
peak, excess (raw minus paired baseline), signed error (excess minus N),
relative error, and variance are listed. Raw per-run reported peak values and
helper truth rows are in the artifact.

| Tool | Size | Raw peak mean B | Baseline `alloc 0` mean B | Excess mean B | Signed error B (%) | Within-run excess variance B² | Across-invocation excess-mean variance B² |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| candidate | 8 MiB | 10,483,575.5 | 2,946,389.3 | 7,537,186.1 | -851,421.9 (-10.15%) | 9.0541e+08 | 1.1209e+09 |
| candidate | 32 MiB | 35,643,118.9 | 2,946,389.3 | 32,696,729.6 | -857,702.4 (-2.56%) | 1.2426e+09 | 2.0616e+09 |
| reference | 8 MiB | 10,481,664.0 | 3,246,762.7 | 7,234,901.3 | -1,153,706.7 (-13.75%) | 1.2924e+09 | 9.9349e+10 |
| reference | 32 MiB | 35,627,281.1 | 3,246,762.7 | 32,380,518.4 | -1,173,913.6 (-3.50%) | 1.1509e+09 | 1.0430e+11 |

The candidate `alloc 0` raw mean had across-invocation sample standard
deviation 37,837.2 B and variance 1.4317e+09 B²; the reference `alloc 0` raw
mean had across-invocation sample standard deviation 315,054.9 B and variance
9.9260e+10 B². Within-run variance for `alloc 0` reported peak was 0 B² for
both tools. Excess understates N by the difference between the tool's
inherited-parent floor and the helper child's own baseline, which the artifact
records under `excess.instrument_note`.

GNU time direct helper cross-check over 5 runs per size:

| Size | Raw mean B | Sample sd B | Excess mean B | Signed error B (%) |
| --- | ---: | ---: | ---: | ---: |
| `alloc 0` | 1,985,740.8 | 34,803.95 | n/a | n/a |
| 8 MiB | 10,480,025.6 | 36,128.48 | 8,494,284.8 | +105,676.8 (+1.26%) |
| 32 MiB | 35,658,137.6 | 28,905.11 | 33,672,396.8 | +117,964.8 (+0.35%) |

GNU time `/bin/true` parent floor was mean 1,449,984 B with sample standard
deviation 0 B. Python `os.wait4` direct cross-check recorded raw peak mean
36,200,448 B for all three sizes because its inherited-parent floor exceeds
the helper child peaks near 10.5 MB and 35.6 MB; both sizes are unresolvable by
that cross-check and the exact limitation is recorded in the artifact.

### Instrument limits

- External wall instruments (`ref_timer` and the sleep bracket) include
  spawn, exec, loader, child exit, and wait; they cannot separate
  child-internal execution, kernel scheduling delay, timer slack, or wakeup
  latency. They are valid when workload duration is far above spawn and wait
  overhead and shared-host load is recorded.
- The helper `sleep_only_true` span excludes process start, exec, loader,
  exit, and wait; it includes kernel timer slack, sleep overshoot, and
  scheduler wakeup delay inside the span.
- Tool-reported wall excludes tool startup, reporting, and export writing;
  shell mode adds a shell process layer and the 50-launch shell calibration.
- CPU-burn truth and tool-reported CPU both derive from kernel CPU accounting;
  the case cannot test against an external physical CPU-time standard and
  applies no CPU contention or frequency control.
- Peak RSS includes code, libraries, stack, heap metadata, page tables, and
  inherited parent pages; values near the process or inherited-parent floor
  are not resolvable. The `alloc 0` baseline is the tool parent's inherited
  floor when that floor exceeds the helper's own baseline, so excess
  understates N by that difference. The wrapper `wait4` cross-check floor of
  36,200,448 B exceeds both helper peaks and cannot resolve either size;
  GNU time resolves both sizes above its measured floor.
- The host is shared; load averages, memory state, swap state, page size, and
  transparent hugepage state are recorded and not controlled. No governed
  frequency, affinity, cache state, or `perf_event_paranoid` value is changed,
  and `drop_caches` is not used. The measurements cover Linux x86_64 only; no
  macOS, Windows, or hardware-counter result is claimed. The artifact records
  the complete structured limits under `instrument_limits`.
- Tool JSON exports were parsed as schema_version 2 with the requested run
  counts and metric fields; a schema mismatch or failed invocation is recorded
  as a failure rather than substituted.

### Historical increment 2b Phase 3 input and F12

Historical increment 2b input: the increment 2b accuracy artifact recorded
`phase3_input` from the increment 2a scoreboard `bench/scoreboard-linux-x86_64.json`
(sha256 `3b4269ba086244b362529ee979362ec323f0ff4032a7d17756fe184825a5c596`).
The historical increment 7 accuracy artifact recorded `phase3_input` from the
scoreboard sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`. The
current accuracy artifact `9aaf1c7e...` (760,789 bytes) records
`phase3_input.source_artifact_sha256`
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`; F12
remains closed on `export_json` wall and on instruction evidence, while the
refreshed `export_csv` wall mean is above reference at +10.76% and is tracked
as open finding F23. On `export_json`, candidate parent instructions mean is
674,007.5 versus reference 762,787.9 (-11.64%), candidate wall mean is
0.000676857 s versus 0.000728065 s (-7.03%), and candidate GNU-time RSS mean is
3,201,433.6 B versus 3,569,664.0 B (-368,230.4 B). On `export_csv`, candidate
parent instructions mean is 540,093.0 versus 725,776.3 (-25.58%), candidate
wall mean is 0.000782518 s versus 0.000706473 s (+10.76%, median 0.000689123 s
versus 0.000673538 s, +2.31%, one candidate sample 0.001414945 s), and
candidate GNU-time RSS mean is 3,036,774.4 B versus 3,551,232.0 B (-514,457.6
B). Markup exports show lower candidate parent instructions (about 0.50M versus
0.70M) and lower candidate wall on `export_markdown` (-3.28%),
`export_asciidoc` (-6.95%), and `export_orgmode` (-8.62%). `direct_true_r20`,
`direct_sleep005_r10`, `shell_sleep005_r10`, `parameter_scan_r2`,
`debug_report`, and `full_report_two_commands_r10` also show lower candidate
parent instructions and lower candidate wall. These are measured values from
the recorded scoreboard artifact under its stated limits and are Phase 3
input; no optimization is made in this increment. The F12 gap is tracked as
finding F12 in [docs/FINDINGS.md](FINDINGS.md) with closure criterion: a Phase 3
change records before/after scoreboard `export_json` measurements with
candidate parent instructions and wall at or below the reference under the
recorded conditions, or a recorded architect decision accepts the difference.
The F23 closure criterion is a refreshed scoreboard recording candidate
`export_csv` wall mean at or below reference under the recorded conditions
without a single-sample outlier, or a recorded architect decision accepts the
difference. The falsifier for the F12 gap is a rerun under the recorded
conditions with candidate `export_json` parent instructions and wall at or
below the reference; for F23 it is a rerun with candidate `export_csv` wall at
or below reference.

## Historical current-tree baseline

This section records the historical increment 1 current-tree baseline run on
branch `increment-1-reference-baseline` from `main` at
`abe5cf705d24a31f4f69b982bf427ff619e20bd9`. The artifact is
`bench/baseline-current-tree-linux-x86_64.json` (sha256
`c732130d0e9507cc2f7a51617cfe19093699b63b2eb679cd76d6f308e279c9fd`,
173,493 bytes), produced by `bench/baseline-linux-x86_64.py`. The numbers in
this section are measurements for that earlier commit and do not describe the
current tree; current measurements are in [Current-tree measurement
record](#current-tree-measurement-record).
`bench/baseline-linux-x86_64.json` (commit
`2206017a4f89d94176189f797722103f24da23b7`, sha256
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`) and
`bench/verification-baseline-linux-x86_64.json` (commit
`3d5e1991b01002fecb9577c897b7e48cb4f4702f`, sha256
`ad5b7c94892c2a564331af69f05cd24fb4e076d9cb15f28e69070c45c8da38a6`) are
historical records for those older commits as well; their numbers, hashes, and
host conditions do not describe the current tree. Their measurement details are
in [the historical measurement baseline](hyperfine-parity-plan.md#measurement-baseline)
and [the historical pre-overhaul verification baseline](hyperfine-parity-plan.md#pre-overhaul-verification-baseline).
Open deferrals and exceptions are tracked in
[the findings register](FINDINGS.md).

### Host, build, and binaries

The run started at `2026-12-21T11:25:17Z` and ended at `2026-12-21T11:25:43Z`
with `duration_seconds` 25.88036316400394; the shell wrapper measured 25.93 s.
The script exited 0 and recorded `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, and `exit_status: 0`.

- Host: Solus 4.9 Serenity with `Linux 7.3.8-378.current x86_64 GNU/Linux`
  (`Linux-7.3.8-378.current-x86_64-with-glibc2.44`), glibc 2.44, AMD Ryzen 9
  9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB
  (200,146,251,776 bytes), and `perf_event_paranoid` 2.
- Host capture load average: `5.53 4.59 2.58 6/3368 96311`; readable
  `scaling_cur_freq` 5,262,266 kHz (5,262.266 MHz); measurement-process
  `VmRSS` and `VmHWM` 24,500 KiB (25,088,000 bytes). Per-block load averages
  (1/5/15-minute values) were `direct_true_r20` `5.53 4.59 2.58` to
  `5.53 4.59 2.58`, `direct_sleep005_r10` `5.53 4.59 2.58` to
  `5.14 4.57 2.62`, `shell_true_r20` `5.14 4.57 2.62` to `5.05 4.56 2.63`,
  and the CSV observation `5.05 4.56 2.63` to `5.05 4.56 2.63`. The host is
  shared.
- Toolchain: GNU Fortran (Solus) 15.2.1 20260604, gcc (Solus) 15.2.1
  20260604, GNU Make 4.4.1, GNU strip (GNU Binutils) 2.47.0, file-5.48, and
  CPython 3.14.11. Resolved tools: `true` `/usr/bin/true`, `sleep`
  `/usr/bin/sleep`, and `sh` `/usr/bin/sh`.
- Gate: `make clean && make build && make test` exited 0 at commit
  `abe5cf705d24a31f4f69b982bf427ff619e20bd9` on branch
  `increment-1-reference-baseline` in 72.41 s with no source changes and zero
  lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`.
- Makefile flags: `FFLAGS = -std=f2023 -Wall -Wextra -I src -Os`,
  `TEST_FFLAGS = $(FFLAGS) -fcheck=all` (expanded
  `-std=f2023 -Wall -Wextra -I src -Os -fcheck=all`), C compilation
  `$(CC) $(CFLAGS) -Wall -Wextra -c $< -o $@`, and link
  `$(FC) $(FFLAGS) $(APP_OBJS) $(PLATFORM_LDFLAGS) $(PRODUCTION_LDFLAGS) -o $@`.
  The Makefile sha256 is
  `7f5ca5fc75b333bc4b5d0782ff1f323cc825c09ef34c5cf4ac55a7ce56d44d8d`; the
  Makefile has no production `strip` recipe.

| Binary | Path | State | Size (bytes) | sha256 | Version |
| --- | --- | --- | ---: | --- | --- |
| hyperfart | `bin/hyperfart` | `stripped` | 406,568 | `b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5` | `hyperfart 0.1.0` |
| hyperfart re-stripped copy | temporary copy, removed after measurement | `stripped` | 406,568 | `152f6eca1eaaa283b3ab63415216d6cf8fc5e16e0de50c63f4e69c91ca27d59c` | `hyperfart 0.1.0` |
| hyperfine reference | `/tmp/hf-ref-impl/target/release/hyperfine` | `stripped` | 1,390,536 | `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf` | `hyperfine 2.0.0` |

The reference binary was reused from the existing checkout, not rebuilt. The
checkout `/tmp/hf-ref-impl` was clean at commit
`c5161524980522320c7d3425e714cc0965a869a5`, matching the pin. A bounded tag query
`git ls-remote --tags https://github.com/sharkdp/hyperfine.git 'refs/tags/v2.0.*'`
returned only `v2.0.0`, `v2.0.0-alpha.1`, and `v2.0.0-alpha.2`, so no newer
2.0.X tag exists and the pin stays at that commit. The artifact records
`source_commit_matches_pin`, `version_matches_expected`,
`size_matches_expected`, and `sha256_matches_expected` all true, build command
`cargo +1.99.1 build --release --locked`, toolchain `rustc 1.99.1
(58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)`, and
`[profile.release]` lines `lto = true`, `strip = true`, `codegen-units = 1`.
The production `bin/hyperfart` is already stripped by `-Wl,-s`; the script
copy and `strip --strip-all` produced the re-stripped copy at
`/tmp/hyperfart-baseline-y_5fxf66/hyperfart.stripped` with matching `--version`
output, and the script recorded `removed_after_measurement: true`.

### Procedure and commands

The exact baseline command was:

```sh
python3 bench/baseline-linux-x86_64.py \
  --output bench/baseline-current-tree-linux-x86_64.json \
  --build-gate-result "make clean && make build && make test exited 0 at commit abe5cf705d24a31f4f69b982bf427ff619e20bd9 (branch increment-1-reference-baseline) in 72.41 s with no source changes and zero warning/error lines"
```

The script used default sampling: 15 timed invocations and 2 discarded warmup
invocations per workload and tool, 30 s per-invocation timeout, 300 s global
budget, and alternating candidate-first on even sample indexes and
reference-first on odd sample indexes. Workloads:

- `direct_true_r20`: `--warmup 0 --runs 20 true`.
- `direct_sleep005_r10`: `--warmup 2 --runs 10 "sleep 0.05"`, where
  `"sleep 0.05"` is one positional argument.
- `shell_true_r20`: `-S --warmup 0 --runs 20 true`.

### Measured external tool-process results

Values are from the current-tree artifact; seconds are rounded to six decimal
places for display and raw floats are in the JSON. `n = 15` for every row.
`peak_rss_bytes` is in bytes with `stdev = 0` for every row. These values are
measurements for these binaries under the recorded host, load, and commands;
they are not a size, speed, or memory superiority claim.

| Workload | Tool | Metric | n | Mean | Median | Stdev | Min | Max |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | candidate | `wall_seconds` | 15 | 0.004618 | 0.004511 | 0.000451 | 0.004048 | 0.005730 |
| `direct_true_r20` | candidate | `user_seconds` | 15 | 0.003894 | 0.003905 | 0.000421 | 0.002921 | 0.004694 |
| `direct_true_r20` | candidate | `system_seconds` | 15 | 0.000683 | 0.000474 | 0.000570 | 0.000183 | 0.002461 |
| `direct_true_r20` | candidate | `peak_rss_bytes` | 15 | 25395200 | 25395200 | 0 | 25395200 | 25395200 |
| `direct_true_r20` | reference | `wall_seconds` | 15 | 0.005171 | 0.004902 | 0.000663 | 0.004448 | 0.006693 |
| `direct_true_r20` | reference | `user_seconds` | 15 | 0.003902 | 0.004178 | 0.000664 | 0.002690 | 0.004696 |
| `direct_true_r20` | reference | `system_seconds` | 15 | 0.001307 | 0.001277 | 0.000717 | 0.000355 | 0.002603 |
| `direct_true_r20` | reference | `peak_rss_bytes` | 15 | 25395200 | 25395200 | 0 | 25395200 | 25395200 |
| `direct_sleep005_r10` | candidate | `wall_seconds` | 15 | 0.608102 | 0.606695 | 0.003782 | 0.606156 | 0.619934 |
| `direct_sleep005_r10` | candidate | `user_seconds` | 15 | 0.003960 | 0.003772 | 0.000731 | 0.002929 | 0.005354 |
| `direct_sleep005_r10` | candidate | `system_seconds` | 15 | 0.001947 | 0.002260 | 0.000910 | 0.000363 | 0.003562 |
| `direct_sleep005_r10` | candidate | `peak_rss_bytes` | 15 | 25395200 | 25395200 | 0 | 25395200 | 25395200 |
| `direct_sleep005_r10` | reference | `wall_seconds` | 15 | 0.608381 | 0.606916 | 0.003876 | 0.606447 | 0.619449 |
| `direct_sleep005_r10` | reference | `user_seconds` | 15 | 0.004386 | 0.004551 | 0.001012 | 0.002708 | 0.005875 |
| `direct_sleep005_r10` | reference | `system_seconds` | 15 | 0.001952 | 0.001731 | 0.001177 | 0.000298 | 0.003899 |
| `direct_sleep005_r10` | reference | `peak_rss_bytes` | 15 | 25395200 | 25395200 | 0 | 25395200 | 25395200 |
| `shell_true_r20` | candidate | `wall_seconds` | 15 | 0.039090 | 0.038639 | 0.001441 | 0.038021 | 0.043271 |
| `shell_true_r20` | candidate | `user_seconds` | 15 | 0.028864 | 0.028219 | 0.001936 | 0.024732 | 0.032510 |
| `shell_true_r20` | candidate | `system_seconds` | 15 | 0.010140 | 0.010125 | 0.002200 | 0.007482 | 0.016670 |
| `shell_true_r20` | candidate | `peak_rss_bytes` | 15 | 25395200 | 25395200 | 0 | 25395200 | 25395200 |
| `shell_true_r20` | reference | `wall_seconds` | 15 | 0.039638 | 0.039577 | 0.000938 | 0.038623 | 0.042465 |
| `shell_true_r20` | reference | `user_seconds` | 15 | 0.029889 | 0.029908 | 0.001990 | 0.026477 | 0.033079 |
| `shell_true_r20` | reference | `system_seconds` | 15 | 0.009937 | 0.010172 | 0.002170 | 0.006614 | 0.014176 |
| `shell_true_r20` | reference | `peak_rss_bytes` | 15 | 25395200 | 25395200 | 0 | 25395200 | 25395200 |

Wall-time sample standard deviations range from 0.000451 s on
`direct_true_r20` to 0.003876 s on `direct_sleep005_r10`; median and mean
differences stay within the recorded spreads. The `true` workloads approach
process and scheduler resolution, so dispersion is reported rather than
treating a single run as a claim.

### Reported CSV observation for `direct_sleep005_r10`

The script ran 3 interleaved invocations per tool with `--warmup 2 --runs 10
--export-csv <temp-file> "sleep 0.05"`, parsed the single CSV row, and
recorded the reported values. Export-file work is included in the external
process measurement of these invocations and is not merged into the 15-sample
table. `time_wall_clock_unit` is `s` and `memory_peak_resident_unit` is `B`.

| Tool | Invocation | Wall mean (s) | Wall stdev (s) | Memory mean (B) | Memory stdev (B) |
| --- | ---: | ---: | ---: | ---: | ---: |
| candidate | 0 | 0.051519 | 0.003246 | 4364697.6 | 16965.3 |
| reference | 0 | 0.050505 | 0.000036 | 4345856.0 | 80612.5 |
| reference | 1 | 0.050478 | 0.000057 | 4368384.0 | 4424.2 |
| candidate | 1 | 0.050475 | 0.000052 | 4343808.0 | 84192.5 |
| candidate | 2 | 0.050507 | 0.000036 | 4370432.0 | 3344.4 |
| reference | 2 | 0.050453 | 0.000047 | 4370022.4 | 3586.4 |

Candidate reported wall means ranged 0.050475 s to 0.051519 s and reported
memory means 4,343,808.0 B to 4,370,432.0 B; reference wall means ranged
0.050453 s to 0.050505 s and memory means 4,345,856.0 B to 4,370,022.4 B.

### Instrument limits

- Peak RSS is the Linux inherited-parent floor where the stored floor applies:
  `wait4` `ru_maxrss` for the spawned tool includes pages inherited from the
  Python measurement process before `exec`. Every external
  `peak_rss_bytes` row in this run recorded the same 25,395,200-byte floor
  (24,800 KiB) with `stdev = 0`, so this instrument does not resolve
  tool-specific peak RSS on these workloads. It is the tool process's
  `ru_maxrss`, not a separate measurement of descendant peak RSS.
- `wait4` CPU totals include CPU used by benchmark children that the tool
  reaped, so this measurement cannot separate tool-only CPU from child CPU,
  especially in shell mode.
- Wall time includes Python spawn and wait overhead and tool startup;
  differences near that overhead cannot be resolved by this instrument.
- The measurement reads no hardware counters or instruction counts.
- The host is shared; load average and readable CPU frequency are recorded,
  and no CPU governor, frequency, `perf_event_paranoid`, or cache state is
  changed.
- Page cache is warm after the discarded warmup invocations; `drop_caches` is
  not used because it requires privilege and would change the system state.
- The measurement covers Linux x86_64 only. No macOS host or macOS reference
  binary is available, and no macOS result is claimed. Windows and
  hardware-counter measurements are out of scope.
- Small workloads such as `true` approach process and scheduler resolution;
  dispersion is reported rather than treating a single run as a claim. These
  values are measurements for the recorded binaries and conditions and make
  no size, speed, or memory superiority claim.

## Leak and descriptor audit

The Linux x86_64 memory and descriptor audit runs Valgrind Memcheck 3.28.1 with
`--leak-check=full --show-leak-kinds=all --track-fds=yes --error-exitcode=99`.
Acceptance runs use the stripped `-Os` production binary. Source attribution
uses a debug build with the same sources and `-g -Os` and without `-Wl,-s`; the
exact build command is in `bench/leak-audit-linux-x86_64.json`.

Instrument limits:

- Memcheck covers heap allocations. It does not report stack arrays, static
  storage, or register usage.
- Valgrind reachability classification depends on pointers present at exit and
  can change with optimization and stripping. Source-line attribution requires
  the debug build.
- `--track-fds=yes` reports descriptors open at exit. It does not detect
  descriptors opened and closed between checks, descriptors in children after
  `exec`, or memory-mapped kernel objects.
- Child process allocations after `exec` are outside the hyperfart process.
  `--trace-children=yes` was not used.
- Memcheck does not measure performance; its overhead makes timing invalid.

The historical audit matrix in `bench/leak-audit-linux-x86_64.json` records 47
`hyperfart` cases. Each case uses the production binary for the leak summary and
descriptor count and the debug build for attribution. Every audited case reports
0 bytes in 0 blocks for definitely lost, indirectly lost, and possibly lost, and
`FILE DESCRIPTORS: 3 open (3 inherited) at exit` with no newly opened descriptor
listed.

Runtime-baseline non-finding: no audited case has a reported block whose first
non-allocator frame is in gfortran runtime startup, libc, or the dynamic loader.
The attributed runtime-baseline total is 0 bytes in 0 blocks. Still-reachable
blocks point into hyperfart source under `src/` (`cli.f90`, `export.f90`,
`main.f90`, `metrics.f90`, `posix.f90`, `tokenizer.f90`) and are listed per case
in the JSON file.

Still-reachable blocks are process-lifetime state owned by the `hyperfart`
program: parsed CLI options, raw argument copies, stored command results,
prepared command buffers, and error-message buffers on the active exit path.
`terminate_process` at `src/posix.f90:688-691` calls C `exit` to preserve exit
codes and avoid Fortran `STOP` stderr output, so these allocations remain
reachable at process exit. The state is owned by the `hyperfart` main program
and CLI parse state (`src/main.f90`, `src/cli.f90`); no external owner action is
assigned. Measured scaling shows the state is bounded by input
size and does not grow per iteration: `--runs 1 true` leaves 45 blocks
(2,376 B); `--runs 50 true` leaves 45 blocks (10,413 B), with the byte growth
from stored per-run samples; `--warmup 50 --runs 1 true` leaves 47 blocks
(2,418 B); and `-P n 1 50 --runs 1 true` leaves 1,425 blocks (115,049 B) from
per-command result storage. Falsifier: a fixed-run and fixed-command loop that
increases the still-reachable block count.

Before the fix, `--runs 1 true` left 2 bytes in 2 blocks definitely lost at
`src/main.f90:210` (`style_raw = ''`) and `src/main.f90:235`
(`shell_operator = first_unquoted_operator(...)`). Both were deferred-length
allocatable locals that were no longer reachable when C `exit` terminated the
process. `src/main.f90` now passes `opts%style` or `''` directly to
`resolve_output_style` and deallocates `shell_operator` after each command
check.

`test/leak_audit.sh` runs 11 `hyperfart` cases and 16 `hyperfart-plot` cases (27
cases total) when `command -v valgrind` succeeds and is invoked from `make test`
with `sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot`. The script
checks 0 bytes in 0 blocks for definitely lost, indirectly lost, and possibly
lost, no new descriptor, the expected exit code, and `ERROR SUMMARY: 0 errors`.
It exits nonzero rather than skipping when a supplied binary is missing,
unreadable, or not executable, or when a temporary fixture cannot be created.
The `hyperfart-plot` cases cover `--version`, `--help`, a basic schema-2 summary,
`--histogram`, `--progression`, `--whisker --sort-by median`, `--percentiles`,
`--comparison` across two files with matching command lists, `--parametrized`,
`--svg`, `--html`, an invalid option, an invalid option value, a missing file,
malformed JSON, and an unsupported schema version. CI runs the Linux
`ubuntu-latest` job, where `.github/workflows/ci.yml` installs
`gfortran python3 valgrind`, so `make test` runs the 27-case gate and logs
`passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)` with no
`skip: leak audit` line. The `skip: leak audit (valgrind not installed)` path in
`Makefile` and `skip: leak audit (valgrind not found)` path in
`test/leak_audit.sh` remain for environments without valgrind and still run the
platform-neutral tests.

Measured plot red baseline: against the pre-increment `bin/hyperfart-plot`
(253,784 bytes, sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`),
`sh test/leak_audit.sh ./bin/hyperfart /tmp/hyperfart-plot-baseline` exited 1
with 45 failed assertions over 27 cases. The `plot-summary` case exited 99 and
reported 1,493 bytes definitely lost in 10 blocks and 1,026 bytes indirectly
lost in 20 blocks; `plot-svg` and `plot-html` reported 1,586 and 1,589 bytes
definitely lost in 11 blocks. Allocation origins were main-program allocatable
variables in `src/hyperfart_plot.f90` and their components parsed by
`src/plot_json.f90`.

`src/hyperfart_plot.f90` now releases the main-owned allocatables on normal
completion and before every `exit_with_code` call. Measured green on the fixed
tree: `sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot` exited 0 in
8.31 s with `passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)`;
all 16 plot cases logged `ok: leak audit plot-* (leaks 0, fds 3/3)`. Falsifier:
a nonzero definite, indirect, or possible loss, a newly opened descriptor, a
nonzero memcheck error summary, or a changed deterministic stdout, stderr, exit
status, SVG byte, or HTML byte.

Historical (two-platform CI) evidence: runs `50717706660` (push) and
`50717712482` (pull_request) at commit
`a4a26667f85973c01502e787f8cc57afd89a7f03` passed on both platforms. Ubuntu
installed valgrind 1:3.26.0-0ubuntu1, printed
`passed: leak audit (11 cases)`, and contained no `skip: leak audit` line;
macOS printed `skip: leak audit (valgrind not installed)`. Ubuntu job durations
were 83 s (push) and 85 s (pull_request); macOS job durations were 156 s (push)
and 149 s (pull_request).

## Performance profiling

The increment 3 profile was recorded on the Linux x86_64 host
`Linux 7.3.8-378.current x86_64` with glibc 2.44, AMD Ryzen 9 9950X3D
16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB, and
`perf_event_paranoid = 2`. Tools were GNU Fortran and GCC 15.2.1 20260604,
GNU Make 4.4.1, Python 3.14.11, GNU strip 2.47.0, valgrind 3.28.1, and perf
7.3.9. Host load ranged from 1.0 to 1.8 during the runs. The production
baseline binary at `f94f49da9cddbbccb388aaa29f189004bd3b1738` was 394,184
bytes, sha256
`c07911ef80898f84f217caae880505cd5b62f7463c094e1d9ba49b508c02d436`, built by
`make clean && make build` in 3.74 s. Attribution used a debug build with the
same sources and `-Os` plus `-g` and no strip:

```sh
make BUILD_DIR=/tmp/hf-prof-build/build BIN_DIR=/tmp/hf-prof-build/bin \
  MOD_DIR=/tmp/hf-prof-build/build/mod \
  TEST_BUILD_DIR=/tmp/hf-prof-build/build-test \
  TEST_MOD_DIR=/tmp/hf-prof-build/build-test/mod \
  FFLAGS='-std=f2023 -Wall -Wextra -I src -g -Os' \
  CFLAGS='-g -Os' PRODUCTION_LDFLAGS= build
```

The machine-readable profile artifact is
`bench/performance-profile-linux-x86_64.json`. It records the host, toolchain,
binary hashes, debug build command, workload definitions, callgrind totals and
top functions, `perf stat` samples and summaries, end-to-end samples, export
byte comparisons, and instrument limits.

### Instruments and limits

- `perf stat --no-inherit -e task-clock:u,cycles:u,instructions:u` reports
  parent-only user-space counters. Without `--no-inherit`, the same command on
  `--warmup 0 --runs 50 --style none true` reported 8.98 to 9.43 ms task-clock
  and 11.21 to 11.57 M instructions in three samples, including child task
  counters; with `--no-inherit` the parent-only results were 2.22 ± 0.26 ms
  task-clock and 3.56 ± 0.08 M instructions over 10 samples. The parent-only
  mode is used for tool CPU claims. Wall time from the external process still
  includes child execution and wait time.
- Perf call graphs are unavailable on this host. `perf record -e cycles:u -g`
  exits 255 with `Failure to open event 'cycles:u' on PMU 'cpu'` and the
  `perf_event_paranoid` permission text. `cache-misses:u` was reported
  `<not counted>` in the baseline check. Perf counters cannot separate child
  exec allocations or child CPU from parent CPU without `--no-inherit`.
- Callgrind 3.28.1 on the debug build reports parent instructions after VEX IR.
  It does not trace exec'd child allocations or child instructions by default,
  distorts syscalls and wall time, and does not measure actual CPU or wall
  performance. Use it for function attribution and relative instruction
  reductions, and confirm timing with `perf stat --no-inherit` and repeated
  runs. The stripped production binary supports total counts only; function
  attribution requires the debug build. Memcheck measures memory errors, not
  performance, and its overhead invalidates timing.
- `bench/tool-overhead-linux-x86_64.py` residuals include tool CPU, CSV export
  work, spawn and exec accounting, and timer granularity. Shell-mode tool-only
  CPU is not separable in that protocol. End-to-end wall and CPU repeats with
  `os.posix_spawn` and `os.wait4` include spawn/exec/wait overhead and, in
  direct mode, child time.
- A single callgrind run is an anecdote. Spawn-path callgrind totals vary with
  the randomized `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` length, and real
  parameter-scan totals vary with measured timing values and the number of
  decimal precision iterations. Multi-sample perf and end-to-end summaries are
  reported below.

### Historical baseline profile on the current tree

Callgrind parent instruction (`Ir`) totals and selected inclusive shares from
single runs of the debug build on the baseline tree:

| Workload | Ir | Main measured shares |
|---|---:|---|
| `--version` | 402,045 | dynamic loader self attribution 277,069 (68.9%), including `do_lookup_x` 97,103 (24.15%); `MAIN__` inclusive 44,347 (11.03%); `parse_cli` inclusive 12,828 (3.19%) |
| `--help` | 1,015,823 | libc `__memcpy_avx_unaligned_erms` 472,680 (46.53%); `usage_text` inclusive 603,259 (59.39%) and self 14,200 (1.40%); `do_lookup_x` 97,699 (9.62%) |
| `direct50` (`--warmup 0 --runs 50 --style none true`) | 3,810,134 | `run_prepared_command` 2,276,004 (59.74%); `set_process_environment` 1,435,146 (37.67%); libc `setenv` 742,646 (19.49%); `to_c_string` 714,555 (18.75%); `set_iteration` 492,049 (12.91%); `median` 265,790 (6.98%); `benchmark_when` 216,829 (5.69%) |
| `shell1` (`-S --warmup 0 --runs 1 --style none true`) | 2,784,837 | `calibrate_shell` 2,292,984 (82.34%); `run_prepared_command` 2,301,209 (82.63%); `set_process_environment` 1,212,420 (43.54%); `to_c_string` 750,484 (26.95%) |
| `shell20` (`-S --warmup 0 --runs 20 --style none true`) | 3,908,702 | `run_prepared_command` 3,015,170 (77.14%); `calibrate_shell` 2,148,282 (54.96%); `set_process_environment` 1,689,875 (43.23%); `to_c_string` 947,688 (24.25%) |
| debug 50 runs, `--style full`, one command | 1,910,667 | `set_iteration` 504,312 (26.39%); `set_process_environment` 300,535 (15.73%); `assemble_command_result` 279,985 (14.65%); `_gfortran_st_write` 271,029 (14.19%); `median` 243,815 (12.76%); `integer_to_text_default` 211,206 (11.05%); `render_report` 184,714 (9.67%); `count_outliers` 174,111 (9.11%) |
| debug 50 runs, `--style full`, two commands | 3,388,682 | `set_iteration` 949,358 (28.02%); `assemble_command_result` 561,774 (16.58%); `set_process_environment` 552,273 (16.30%); `_gfortran_st_write` 540,900 (15.96%); `median` 487,311 (14.38%); `integer_to_text_default` 422,384 (12.46%); `benchmark_when` 417,413 (12.32%); `render_report` 413,078 (12.19%); `count_outliers` 348,165 (10.27%) |
| debug 10 runs, five exports (`sleep 0.001`) | 2,418,824 | `write_export_set` 1,689,418 (69.84%); `format_shortest_decimal` 1,398,930 (57.84%); `write_json_export` 970,882 (40.14%); `format_csv` 632,315 (26.14%); `_gfortran_st_write` 512,090 (21.17%); `integer_to_text_default` 423,728 (17.52%); `_gfortran_transfer_real` 285,916 (11.82%) |
| parameter scan `-P n 1 5 --runs 1 --style none --export-csv ... true` | 24,837,810 | `write_export_set` 23,938,322 (96.38%); `format_csv` 23,918,719 (96.30%); `format_shortest_decimal` 23,813,284 (95.88%); `_gfortran_st_write` 6,916,956 (27.85%); `integer_to_text_default` 5,617,619 (22.62%); `_gfortran_transfer_real` 4,534,463 (18.26%); `malloc`/`free` 4.49%/5.44% |

The real parameter-scan total depends on measured timing values. An earlier run
of the same workload recorded 25,487,862 Ir with `format_shortest_decimal` at
24,423,669 Ir (95.8%) and `integer_to_text_default` at 5,765,056 Ir (22.6%).
A deterministic debug workload `-P n 1 5 --runs 1 --style none --export-csv ...
'sleep 0.12345678901234567'` recorded 18,219,497 Ir with
`format_shortest_decimal` 17,320,288 Ir (95.06%) and `integer_to_text_default`
4,045,238 Ir (22.20%).

Perf parent-only counters on the production baseline, 10 samples per workload
(mean ± sample standard deviation; seconds for task-clock, counts for
instructions):

| Workload | Task-clock (ms) | Instructions |
|---|---:|---:|
| `--version` | 0.395 ± 0.066 | 379,671 ± 1 |
| `--help` | 0.416 ± 0.043 | 598,636 ± 1 |
| `--warmup 0 --runs 50 --style none true` | 2.222 ± 0.261 | 3,561,377 ± 82,579 |
| `-S --warmup 0 --runs 1 --style none true` | 1.501 ± 0.240 | 2,638,285 ± 126,073 |
| `-S --warmup 0 --runs 20 --style none true` | 1.796 ± 0.251 | 3,805,025 ± 161,705 |
| debug 10 runs, five exports | 0.600 ± 0.104 | 2,249,826 ± 57 |
| `-P n 1 5 --runs 1 --style none --export-csv ... true` | 2.082 ± 0.127 | 22,850,722 ± 522,886 |
| debug 50 runs, `--style full`, one command | 0.478 ± 0.043 | 1,774,112 ± 31 |
| debug 50 runs, `--style full`, two commands | 0.570 ± 0.056 | 3,140,122 ± 558 |

The tool-overhead script baseline run completed in 22.0 s at load
1.08/1.36/1.41 and met its reference provenance checks. Candidate and reference
10-sample means with sample standard deviations are:

| Workload | Candidate wall (s) | Candidate CPU (s) | Candidate direct residual (s) | Reference wall (s) | Reference CPU (s) | Reference residual (s) |
|---|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | 0.005235 ± 0.002904 | 0.004379 ± 0.000256 | 0.001183 ± 0.000075 | 0.004371 ± 0.000193 | 0.004429 ± 0.000210 | 0.001263 ± 0.000131 |
| `direct_sleep005_r10` | 0.506534 ± 0.000843 | 0.005850 ± 0.000787 | 0.001600 ± 0.000348 | 0.506206 ± 0.000632 | 0.005601 ± 0.000607 | 0.001572 ± 0.000297 |
| `shell_true_r20` | 0.037763 ± 0.001003 | 0.037733 ± 0.001000 | not computed | 0.038430 ± 0.001070 | 0.038639 ± 0.001130 | not computed |

### Export numeric-formatting optimization

`src/export.f90:format_shortest_decimal` previously built
`fmt = '(ES40.' // integer_to_text(p - 1) // 'E3)'` on every precision
iteration and passed the dynamic string to `write`. The change replaces that
construction with a local constant table of the 17 `ES40.pE3` descriptors and
uses the same `p = 1..17` loop, read-back check, fallback descriptor, and
post-loop conversion. No rounding, exponent, sign, zero, subnormal, or
integer-formatting rule changed.

Before and after measurements on the same host, debug build, and workloads:

| Measurement | Before | After | Change |
|---|---:|---:|---:|
| Callgrind `Ir`, `scan_real5` | 24,837,810 | 19,659,444 | -20.8% |
| Callgrind `Ir`, deterministic `scan_dbg_precise5` | 18,219,497 | 13,810,780 | -24.2% |
| Callgrind `Ir`, debug 10 runs five exports | 2,418,824 | 2,053,634 | -15.1% |
| Perf instructions, `scan_real5` (10 samples) | 22,850,722 ± 522,886 | 17,644,063 ± 362,685 | -22.8% |
| Perf task-clock, `scan_real5` (10 samples) | 2.082 ± 0.127 ms | 1.725 ± 0.101 ms | -17.2% |
| Perf cycles, `scan_real5` (10 samples) | 8.513 ± 0.214 M | 6.663 ± 0.168 M | -21.7% |
| Perf instructions, exports 10 runs (10 samples) | 2,249,826 ± 57 | 1,933,417 ± 56 | -14.1% |
| Perf instructions, deterministic `scan_dbg5` (10 samples) | 1,733,000 ± 3 | 1,507,770 ± 9 | -13.0% |
| Perf task-clock, exports 10 runs (10 samples) | 0.600 ± 0.104 ms | 0.611 ± 0.100 ms | +1.8% (within noise) |
| End-to-end wall, `scan_real5` (50 samples) | 0.002963 ± 0.000888 s | 0.002516 ± 0.000222 s | -15.1% |
| End-to-end CPU, `scan_real5` (50 samples) | 0.002801 ± 0.000164 s | 0.002451 ± 0.000167 s | -12.5% |
| End-to-end wall, exports 10 runs (50 samples) | 0.000549 ± 0.000042 s | 0.000521 ± 0.000031 s | -5.1% |
| End-to-end CPU, exports 10 runs (50 samples) | 0.000489 ± 0.000040 s | 0.000460 ± 0.000024 s | -5.9% |

Perf instructions on `direct50` moved from 3,561,377 ± 82,579 to
3,576,492 ± 135,579 (+0.4%), within sample variance; `shell1` moved from
2,638,285 ± 126,073 to 2,601,576 ± 95,409 (-1.4%), also within variance;
`shell20` moved from 3,805,025 ± 161,705 to 3,799,268 ± 187,498 (-0.2%).
`--version` and `--help` instructions were unchanged (379,671 and 598,636), and
debug report instructions were unchanged (1,774,104 and 3,139,973). Callgrind
single-run spawn-path totals varied in both directions with randomized
environment offset length (`direct50` 3,810,134 to 3,908,794; `shell1`
2,784,837 to 2,680,960) and are not used as regression evidence.

On `scan_real5` after the change, `format_shortest_decimal` remains 18,565,572
Ir (94.44%) of 19,659,444; `_gfortran_transfer_real` is 4,780,941 Ir (24.32%)
and `_gfortran_st_write` 4,049,061 Ir (20.60%). On the five-export workload,
`format_shortest_decimal` remains 1,035,505 Ir (50.42%) of 2,053,634 and
`integer_to_text_default` falls to 98,986 Ir (4.82%). The remaining formatted
write/read precision loop is a larger parity-sensitive follow-up; removing the
dynamic format-string construction closed the measured per-iteration
construction cost without changing output bytes.

Export parity evidence: baseline and after binaries produced byte-identical
CSV, Markdown, AsciiDoc, and org-mode files and JSON files that differed only
in the top-level `start_time` value for the deterministic five-export workload
and the deterministic debug parameter scan; the debug one- and two-command
console report bytes matched, and the negative-zero CSV matched. A full
differential run to a temporary report produced 307 probes (220 match, 83
diverge, 4 unavailable, 0 nondeterministic), identical per-probe statuses and
`effect_numeric_formats` to `bench/differential-linux-x86_64.json`, whose
sha256 `bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65`
stayed unchanged. The falsifier for the optimization is a measured reduction
within sample variance or any output byte difference or probe status change;
the instruction reductions on both measured export workloads exceed sample
variance, and no output byte or probe status changed.

### Spawn-path C-string conversion optimization

The increment 4 change replaces the scalar byte loop in `to_c_string`
(`src/posix.f90:264-275`) with one call to libc `memcpy` through a local
`bind(c)` interface in the same module. The subroutine still allocates
`len(text) + 1` bytes, copies every byte of `text` through `len(text)` rather
than `len_trim(text)`, and writes `c_null_char` at `buffer(n + 1)`. Callers,
environment mutation and ordering, randomized offset generation, prepared
command buffers, and export behavior are unchanged.

Measurements ran on the Linux x86_64 host `Linux 7.3.8-378.current x86_64`
with glibc 2.44, AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs,
`MemTotal` 195,455,324 kB, and `perf_event_paranoid = 2`. Tools were GNU
Fortran and GCC 15.2.1 20260604, GNU Make 4.4.1, Python 3.14.11, valgrind
3.28.1, and perf 7.3.9. Host load was about 0.2 to 0.5 during the perf runs
and 0.22 to 0.56 during the tool-overhead runs. The baseline binary at
`66a6f4a1100bc2a3bc7c9d1540ad59bd37b5bec0` was 394,184 bytes, sha256
`6a62f4dfae4a8c61490fed9128f04a2fea7b5d4d3e4340e07a0f394f5e97e7db`. The
candidate `bin/hyperfart` was 394,184 bytes, sha256
`a9dcebca910a9bb664264504c83e84f4cc8f38abcb77a856b4db757254c950c1`, built by
`make clean && make build` in 3.69 s with zero compiler warning lines. The
debug attribution build used the same command as the increment 3 profile;
its hashes were `e19ab90e3c202297ddb3be11b9fab1989b3cb641aa314e2ae4fdd4e1911afb39`
(before) and `5512cfbe2b7ba56a1c8476aa59e8023a9d909e8b04cf8153bb0119f68e037b74`
(after), path-dependent through DWARF. The machine-readable record is
`bench/performance-profile-increment4-linux-x86_64.json`.

Callgrind parent instruction (`Ir`) totals from five repeated runs per
workload on the `-g -Os` debug build, plus `to_c_string` self attribution
from the same runs:

| Workload | Before Ir mean ± SD [min, max] | After Ir mean ± SD [min, max] | Total change | `to_c_string` self before | `to_c_string` self after |
|---|---:|---:|---:|---:|---:|
| `direct50` (`--warmup 0 --runs 50 --style none true`) | 3,741,253 ± 128,669 [3,565,328, 3,880,797] | 3,092,548 ± 51,196 [3,011,261, 3,149,780] | -17.34% | 667,193 ± 59,617 | 18,992 ± 0 |
| `shell1` (`-S --warmup 0 --runs 1 --style none true`) | 2,726,654 ± 108,785 [2,586,615, 2,865,008] | 1,975,180 ± 50,020 [1,913,027, 2,035,784] | -27.56% | 705,912 ± 51,610 | 14,566 ± 0 |

Single-run source-line attribution on `direct50` shows the mechanism. Before
the change, run 1 recorded 3,565,328 Ir with `to_c_string` self 584,352 Ir
(16.39%): the `do i = 1, n` line cost 378,606 Ir, the
`buffer(i) = text(i:i)` assignment cost 188,694 Ir, allocation cost 11,368
Ir, and the remaining lines cost 5,684 Ir. After the change, run 1 recorded
3,084,950 Ir with `to_c_string` self 18,992 Ir (0.62%): the call line cost
1,534 Ir and libc `__memcpy_avx_unaligned_erms` cost 13,852 Ir over 306 calls
from the 406 allocations in that run. The totals vary with the randomized
`HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` length; repeated runs are reported
instead of a single run.

Perf parent-only counters from 10 consecutive samples per workload with
`LC_ALL=C perf stat --no-inherit -x, -e task-clock:u,cycles:u,instructions:u --
<binary> <workload>`. Task-clock:

| Workload | Before mean ± SD (ms) | Before median [min, max] (ms) | After mean ± SD (ms) | After median [min, max] (ms) |
|---|---:|---:|---:|---:|
| `version` | 0.409 ± 0.056 | 0.385 [0.360, 0.500] | 0.416 ± 0.084 | 0.405 [0.310, 0.530] |
| `help` | 0.415 ± 0.062 | 0.385 [0.360, 0.520] | 0.425 ± 0.054 | 0.420 [0.350, 0.520] |
| `direct50` | 2.222 ± 0.061 | 2.200 [2.150, 2.350] | 2.041 ± 0.261 | 2.105 [1.690, 2.320] |
| `shell1` | 1.516 ± 0.051 | 1.500 [1.450, 1.600] | 1.471 ± 0.227 | 1.575 [1.190, 1.730] |
| `shell20` | 1.980 ± 0.044 | 1.980 [1.910, 2.050] | 2.072 ± 0.278 | 2.080 [1.550, 2.610] |
| `report1` | 0.493 ± 0.054 | 0.475 [0.440, 0.600] | 0.563 ± 0.141 | 0.510 [0.430, 0.860] |
| `report2` | 0.618 ± 0.066 | 0.585 [0.560, 0.720] | 0.589 ± 0.089 | 0.540 [0.520, 0.770] |

Instructions:

| Workload | Before mean ± SD | Before median [min, max] | After mean ± SD | After median [min, max] | Change |
|---|---:|---:|---:|---:|---:|
| `version` | 379,674 ± 9.1 | 379,672 [379,669, 379,700] | 379,945 ± 8.5 | 379,942 [379,941, 379,969] | +0.07% |
| `help` | 598,636 ± 1.5 | 598,636 [598,634, 598,638] | 598,911 ± 1.5 | 598,911 [598,908, 598,913] | +0.05% |
| `direct50` | 3,606,338 ± 93,256.5 | 3,633,332 [3,462,520, 3,744,770] | 2,955,122 ± 59,029.2 | 2,941,363 [2,888,984, 3,054,424] | -18.06% |
| `shell1` | 2,589,120 ± 152,561.7 | 2,567,274 [2,287,433, 2,794,091] | 1,936,160 ± 56,914.5 | 1,919,854 [1,867,196, 2,029,099] | -25.22% |
| `shell20` | 3,810,395 ± 167,511.0 | 3,860,440 [3,433,297, 3,984,567] | 2,912,907 ± 58,227.1 | 2,926,857 [2,800,347, 2,984,837] | -23.58% |
| `report1` | 1,774,195 ± 283.5 | 1,774,102 [1,774,100, 1,775,001] | 1,770,976 ± 8.7 | 1,770,974 [1,770,972, 1,771,001] | -0.18% |
| `report2` | 3,139,965 ± 61.9 | 3,139,945 [3,139,943, 3,140,141] | 3,132,327 ± 30.1 | 3,132,313 [3,132,311, 3,132,385] | -0.24% |

The `version` and `help` instruction counts rise by 274 and 275 Ir (0.07%
and 0.05%). Those paths do not call `to_c_string`; the added reference to
`memcpy` adds one dynamic relocation at startup. The report workloads fall
0.18% and 0.24% because their iteration environment values use the changed
conversion. All changes outside the two spawn-path workloads are below 0.3%.

The 10-sample task-clock spread is 3% to 5% of the mean, and the after
samples include outliers. A second measurement ran 60 pairs per workload with
`taskset -c 2` and alternating before/after order:

| Workload | Counter | Before mean ± SD [min, max] | After mean ± SD [min, max] | Paired difference (before - after) |
|---|---|---:|---:|---:|
| `direct50` | task-clock (ms) | 2.0737 ± 0.0346 [2.0200, 2.3000] | 2.0553 ± 0.0208 [2.0300, 2.1300] | 0.0183 ms (0.88%), paired SD 0.0310 ms, SE 0.0040 ms, t=4.58 |
| `direct50` | cycles | 2,877,345 ± 50,683 [2,776,106, 3,130,536] | 2,765,707 ± 39,524 [2,654,189, 2,876,938] | 111,638 (3.88%), paired SD 63,976, SE 8,259, t=13.52 |
| `direct50` | instructions | 3,605,741 ± 123,485 [3,350,998, 3,832,846] | 2,974,767 ± 69,982 [2,783,421, 3,122,648] | 630,974 (17.50%), paired SD 149,057, SE 19,243, t=32.79 |
| `shell1` | task-clock (ms) | 1.5838 ± 0.0153 [1.5600, 1.6200] | 1.5592 ± 0.0195 [1.5300, 1.6200] | 0.0246 ms (1.56%), paired SD 0.0239 ms, SE 0.0031 ms, t=7.83 |
| `shell1` | cycles | 1,999,026 ± 29,780 [1,943,213, 2,069,725] | 1,882,498 ± 26,376 [1,815,788, 1,935,966] | 116,528 (5.83%), paired SD 40,799, SE 5,267, t=22.12 |
| `shell1` | instructions | 2,593,225 ± 97,728 [2,386,820, 2,858,742] | 1,930,695 ± 68,811 [1,753,395, 2,049,955] | 662,530 (25.55%), paired SD 125,669, SE 16,224, t=40.84 |

The instruction reductions match the hypothesis (roughly 16-18% on `direct50`
and 22-25% on `shell1`). The hypothesis that task-clock would fall by a
similar order is not supported: the paired task-clock reduction is 0.88% on
`direct50` and 1.56% on `shell1`, and the `direct50` paired mean difference is
below the unpaired sample standard deviation. Paired t values show the small
task-clock difference is resolvable at 60 pairs, and cycles fall 3.88% and
5.83%. The task-clock instrument includes scheduling and syscall time and has
sample noise comparable to the 1-2% difference; the contribution of each
component is not separated by this measurement. The change was kept because
the compiler emits one `memcpy` call, the instruction and cycle reductions
exceed sample variance, and no correctness or parity check changed.

Tool-overhead script runs completed in 22.004 s (baseline) and 22.035 s
(candidate), with reference provenance checks passing. Candidate external
wait4 means with sample standard deviations:

| Workload | Before wall (s) | Before CPU (s) | Before direct residual (s) | After wall (s) | After CPU (s) | After direct residual (s) |
|---|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | 0.005934 ± 0.004525 | 0.004546 ± 0.000134 | 0.001325 ± 0.000071 | 0.005595 ± 0.003236 | 0.004606 ± 0.000121 | 0.001355 ± 0.000053 |
| `direct_sleep005_r10` | 0.505712 ± 0.000187 | 0.005097 ± 0.000194 | 0.001393 ± 0.000093 | 0.506873 ± 0.003113 | 0.005268 ± 0.000396 | 0.001518 ± 0.000200 |
| `shell_true_r20` | 0.037231 ± 0.000587 | 0.037234 ± 0.000610 | not computed | 0.037585 ± 0.000727 | 0.037601 ± 0.000711 | not computed |

The direct residuals change by +2.3% and +9.0% with sample standard deviations
of 0.000053 s to 0.000200 s; the changes are within sample noise. Reference
residuals were 0.001472 ± 0.000061 s and 0.001510 ± 0.000064 s on
`direct_true_r20`, and 0.001505 ± 0.000135 s and 0.001568 ± 0.000145 s on
`direct_sleep005_r10`. Shell-mode external CPU remains non-separable in this
protocol because it includes the shell process and child time; shell-mode
tool-only CPU is still a methodology item.

Child environment parity used a Python harness that ran both binaries from the
same working directory with a minimal environment (`PATH`, `HOME`, `TMPDIR`,
`LANG=C`, `LC_ALL=C`, `TZ=UTC`, `TERM=dumb`), plus an inherited variable with
internal and trailing spaces. Four scenarios covered direct mode and shell
mode with `--env` values containing spaces, equals signs, empty values, and
trailing spaces, and a parent `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET`
sentinel. The child appended `env` bytes for three launches (`warmup-0`, `0`,
`1`). Each launch asserted the randomized offset value is all `X` and shorter
than 4096 bytes, replaced only that value with a fixed marker, and compared
every other byte and ordering. All 12 normalized launches matched between
baseline and candidate. `test/test_iteration.py` produced identical passing
output on both binaries, and 15 diagnostics cases produced identical exit
status, stdout, and stderr. Baseline and candidate exports were byte-identical
for CSV, Markdown, AsciiDoc, and org-mode on the deterministic five-format,
parameter-scan, negative-zero (`sleep -0.0`), and subnormal (`sleep 5e-324`)
workloads; JSON matched after removing `start_time`; debug console reports for
one and two commands matched byte for byte. The deterministic `to_c_string`
unit tests in `test/test_posix.f90` verify empty, plain, internal-space, tab
and punctuation, high-byte (`char(128)`, `char(200)`, `char(255)`), trailing
space, and 4,600-character inputs for exact length `len(text) + 1`, exact
bytes, and `c_null_char` only at the final element, and the child sees the
exact long environment value.

Leak audit and scaling checks: `make test` passed the 11-case leak audit with
0 bytes in 0 blocks for definitely lost, indirectly lost, and possibly lost
and 3/3 open/inherited descriptors in every case. Representative
still-reachable counts were identical between baseline and candidate:
`--runs 1 true` 45 blocks (2,376 B); `--runs 50 true` 45 blocks (10,413 B);
`--warmup 50 --runs 1 true` 47 blocks (2,418 B); `-P n 1 50 --runs 1 true`
1,425 blocks (115,049 B); five exports 60 blocks (2,963 B with equal-length
temporary directory names); `-S --runs 1 'sleep 0.05'` 46 blocks (2,434 B);
and debug 50-run report 47 blocks (10,517 B). The temporary report from a
full differential run recorded 307 probes (220 match, 83 diverge, 4
unavailable, 0 nondeterministic), identical per-probe statuses,
`effect_numeric_formats`, and `repeat_consistent` values to
`bench/differential-linux-x86_64.json`, whose sha256
`bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65` stayed
unchanged. `make test` completed in 52.46 s and `verify_documentation.py`
reported the same 307-probe summary.

Remaining follow-ups after this change (not implemented here):

- Lazy failure-phrase formatting in `benchmark_when`/`warmup_when` and fast
  `set_iteration` decimal formatting remain in `src/main.f90`. After the
  change, the single-run `direct50` attribution records `set_iteration`
  inclusive 15.77% (486,640 Ir) and `benchmark_when` inclusive 7.04%
  (217,131 Ir); the debug report workloads are dominated by the same paths.
- `median` and `count_outliers` remain in statistics assembly: after the
  change, `direct50` run 1 records `median` inclusive 8.61% (265,583 Ir) and
  `count_outliers` inclusive 6.10% (188,185 Ir).
- The `format_shortest_decimal` write/read precision loop remains 94.44% of
  `scan_real5` after the increment 3 change and stays a separate
  parity-sensitive redesign.
- Report formatting, startup (`--version` is loader-dominated plus the 274 Ir
  relocation cost), permission-denied counters, macOS reference parity, and
  Windows `cmd.exe` handling stay lower-priority or platform items.
- Shell-mode tool-only CPU separation remains a methodology item; the
  environment and C-string path reduction is measured in parent instructions
  but shell-mode tool-only CPU is not separable in the tool-overhead script.

### Lazy failure phrasing and iteration decimal formatting

This change is confined to `src/main.f90`. The failure phrase passed through
`run_lifecycle_command`, `run_preparation_timed`, `handle_child_result`,
`fail_intermediate`, and `fail_benchmark` is replaced by a phase constant and
iteration index. `when_text` formats the existing phrase only inside the two
failure-reporting subroutines. `set_iteration` uses a local `decimal_text`
helper for nonnegative iteration indices instead of `write(number, '(I0)')`.
The helper also formats negative integers with a leading minus sign through
`int64` magnitude conversion. `HYPERFINE_ITERATION` values, parent save and
restore in `restore_iteration`, child environment mutation and ordering,
stored result fields, exports, console reports, exit statuses, and failure
wording are unchanged.

Measurements ran on the Linux x86_64 host `Linux 7.3.8-378.current x86_64`
with glibc 2.44, AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs,
`MemTotal` 195,455,324 kB, and `perf_event_paranoid = 2`. Tools were GNU
Fortran and GCC 15.2.1 20260604, GNU Make 4.4.1, Python 3.14.11, valgrind
3.28.1, and perf 7.3.9. Load was about 0.04 to 0.5 during the measurements.
The baseline binary at `b0a9aca41fed0e53317982ef01925b74bd0ae36c` was 394,184
bytes, sha256
`a9dcebca910a9bb664264504c83e84f4cc8f38abcb77a856b4db757254c950c1`. The
candidate `bin/hyperfart` is 390,088 bytes, sha256
`64e9d23fdb915b1e048649441f0285be1b60e60aceb635dadfcd4f04d97b1096`, built by
`make clean && make build` in 3.66 s with zero compiler warning lines. The
debug attribution build used the same command as the increment 3 profile;
its baseline hash was `1de31ba2b9b63b2f27113b61cf7f41636d41f03eaf6bf4648e77847ea926efaf`
and its candidate hash was
`90f8d44f2277e621f77b9f615e5897d3d79e05c15a155384381d19668af660c5`,
path-dependent through DWARF. The machine-readable record is
`bench/performance-profile-increment5-linux-x86_64.json`.

Callgrind parent instruction (`Ir`) totals on the `-g -Os` debug build, with
nine repeated runs for `direct50` and `shell20`, three for `shell1`, and one
for each deterministic debug report workload. Spawn-path totals vary with the
randomized environment offset length:

| Workload | Before Ir mean ± SD [min, max] | After Ir mean ± SD [min, max] | Change |
|---|---:|---:|---:|
| `direct50` (`--warmup 0 --runs 50 --style none true`) | 3,097,540 ± 56,192 [3,040,782, 3,223,120] | 2,730,515 ± 44,710 [2,690,718, 2,805,247] | -11.85% |
| `shell1` (`-S --warmup 0 --runs 1 --style none true`) | 2,047,399 ± 61,728 [1,978,475, 2,097,593] | 1,997,112 ± 66,448 [1,931,802, 2,064,643] | -2.46% |
| `shell20` (`-S --warmup 0 --runs 20 --style none true`) | 2,980,897 ± 71,604 [2,868,670, 3,091,347] | 2,863,149 ± 92,142 [2,741,275, 3,002,628] | -3.95% |
| `report1` (`--debug-mode --runs 50 --style full 'sleep 0.001'`) | 1,905,866 | 1,509,890 | -20.78% |
| `report2` (two mock commands, `--runs 50`) | 3,379,150 | 2,613,064 | -22.67% |
| `warmup23` (`--warmup 2 --runs 3 --style full 'sleep 0.001'`) | 750,299 | 723,457 | -3.58% |
| `iterations100` (`--runs 100 --style none 'sleep 0.001'`) | 3,001,093 | 2,199,902 | -26.70% |

Attribution on the same callgrind runs:

| Workload | Before `set_iteration` | After `set_iteration` | Before `benchmark_when` | After `benchmark_when` | Before `integer_to_text_default` | After `integer_to_text_default` |
|---|---:|---:|---:|---:|---:|---:|
| `direct50` | 485,215 | 299,089 | 215,847 | 0 | 201,891 | 0 |
| `shell20` | 195,820 | 113,993 | 84,581 | 0 | 79,145 | 0 |
| `report1` | 499,590 | 304,060 | 208,668 | 0 | 211,206 | 18,155 |
| `report2` | 940,126 | 584,629 | 417,413 | 0 | 422,384 | 34,544 |
| `warmup23` | 57,950 | 29,624 | 8,661 | 0 | 24,064 | 17,693 |
| `iterations100` | 998,927 | 619,063 | 421,568 | 0 | 393,412 | 0 |

Perf parent-only counters used
`LC_ALL=C perf stat --no-inherit -x, -e task-clock:u,cycles:u,instructions:u`
with 10 consecutive samples per workload in the inherited host environment.
Task-clock is quantized to 0.01 ms and includes scheduling and syscall time.

Task-clock:

| Workload | Before mean ± SD (ms) | Before median [min, max] (ms) | After mean ± SD (ms) | After median [min, max] (ms) | Change |
|---|---:|---:|---:|---:|---:|
| `version` | 0.464 ± 0.140 | 0.440 [0.300, 0.720] | 0.405 ± 0.084 | 0.385 [0.320, 0.580] | -12.72% |
| `help` | 0.452 ± 0.130 | 0.380 [0.340, 0.730] | 0.465 ± 0.114 | 0.470 [0.330, 0.590] | +2.88% |
| `direct50` | 2.195 ± 0.385 | 2.160 [1.760, 2.740] | 2.231 ± 0.469 | 2.155 [1.720, 2.850] | +1.64% |
| `shell1` | 1.935 ± 0.086 | 1.925 [1.820, 2.100] | 1.563 ± 0.354 | 1.450 [1.220, 2.280] | -19.22% |
| `shell20` | 1.980 ± 0.380 | 2.050 [1.510, 2.370] | 2.067 ± 0.319 | 2.110 [1.580, 2.540] | +4.39% |
| `report1` | 0.542 ± 0.099 | 0.505 [0.440, 0.690] | 0.536 ± 0.102 | 0.560 [0.400, 0.680] | -1.11% |
| `report2` | 0.623 ± 0.092 | 0.565 [0.540, 0.760] | 0.634 ± 0.105 | 0.670 [0.490, 0.780] | +1.77% |
| `warmup23` | 0.464 ± 0.105 | 0.405 [0.380, 0.650] | 0.422 ± 0.059 | 0.400 [0.360, 0.540] | -9.05% |
| `iterations100` | 0.652 ± 0.096 | 0.665 [0.500, 0.780] | 0.520 ± 0.061 | 0.535 [0.430, 0.600] | -20.25% |

Cycles:

| Workload | Before mean ± SD | Before median [min, max] | After mean ± SD | After median [min, max] | Change |
|---|---:|---:|---:|---:|---:|
| `version` | 585,064 ± 185,991 | 469,902 [420,340, 893,153] | 477,587 ± 89,494 | 443,930 [419,237, 708,743] | -18.37% |
| `help` | 718,210 ± 191,077 | 576,878 [562,479, 967,473] | 750,063 ± 195,136 | 727,078 [561,971, 1,003,297] | +4.44% |
| `direct50` | 2,317,578 ± 430,742 | 2,233,524 [1,857,310, 2,961,176] | 2,131,279 ± 430,616 | 2,032,128 [1,652,578, 2,790,561] | -8.04% |
| `shell1` | 2,135,012 ± 121,343 | 2,107,738 [1,921,962, 2,334,644] | 1,688,595 ± 407,698 | 1,681,614 [1,255,385, 2,362,017] | -20.91% |
| `shell20` | 2,334,406 ± 437,228 | 2,484,684 [1,771,632, 2,819,993] | 2,241,408 ± 327,939 | 2,251,548 [1,767,763, 2,774,068] | -3.98% |
| `report1` | 1,179,901 ± 171,177 | 1,083,888 [1,042,673, 1,468,041] | 1,149,978 ± 229,372 | 1,115,202 [925,631, 1,547,276] | -2.54% |
| `report2` | 1,663,386 ± 193,931 | 1,525,958 [1,498,584, 1,942,289] | 1,482,187 ± 218,035 | 1,538,321 [1,221,617, 1,744,408] | -10.89% |
| `warmup23` | 848,420 ± 226,874 | 709,214 [701,814, 1,193,065] | 745,509 ± 125,827 | 697,114 [690,527, 1,099,754] | -12.13% |
| `iterations100` | 1,613,043 ± 207,941 | 1,589,894 [1,284,950, 1,944,763] | 1,101,559 ± 141,239 | 1,003,492 [984,517, 1,325,257] | -31.71% |

Instructions:

| Workload | Before mean ± SD | Before median [min, max] | After mean ± SD | After median [min, max] | Change |
|---|---:|---:|---:|---:|---:|
| `version` | 379,942 ± 1 | 379,942 [379,941, 379,944] | 379,942 ± 1 | 379,942 [379,940, 379,944] | 0.00% |
| `help` | 598,911 ± 1 | 598,911 [598,909, 598,912] | 598,911 ± 1 | 598,911 [598,910, 598,913] | 0.00% |
| `direct50` | 2,944,556 ± 68,510 | 2,941,296 [2,827,685, 3,039,194] | 2,620,295 ± 36,628 | 2,616,512 [2,555,208, 2,697,132] | -11.01% |
| `shell1` | 1,909,733 ± 68,385 | 1,923,780 [1,827,053, 2,006,202] | 1,913,926 ± 42,074 | 1,925,255 [1,821,567, 1,961,865] | +0.22% |
| `shell20` | 2,886,903 ± 64,199 | 2,890,692 [2,758,929, 2,959,164] | 2,739,318 ± 64,540 | 2,736,065 [2,608,068, 2,865,037] | -5.11% |
| `report1` | 1,771,463 ± 31 | 1,771,451 [1,771,449, 1,771,548] | 1,437,088 ± 1 | 1,437,088 [1,437,087, 1,437,090] | -18.88% |
| `report2` | 3,134,091 ± 558 | 3,133,914 [3,133,913, 3,135,679] | 2,488,323 ± 1 | 2,488,323 [2,488,321, 2,488,324] | -20.60% |
| `warmup23` | 698,806 ± 28 | 698,797 [698,795, 698,887] | 676,224 ± 5 | 676,222 [676,221, 676,239] | -3.23% |
| `iterations100` | 2,797,829 ± 10 | 2,797,825 [2,797,823, 2,797,852] | 2,119,714 ± 8 | 2,119,712 [2,119,710, 2,119,738] | -24.24% |

Paired pinned timing used `taskset -c 2` with 60 alternating baseline and
candidate pairs per workload. The paired difference is before minus after;
positive values are reductions. Paired SD, SE, and t are computed from the 60
differences:

| Workload | Counter | Before mean ± SD | After mean ± SD | Paired difference | Paired SD | SE | t |
|---|---|---:|---:|---:|---:|---:|---:|
| `direct50` | task-clock (ms) | 2.2020 ± 0.1313 | 2.0728 ± 0.1317 | 0.1292 (5.87%) | 0.1434 | 0.0185 | 6.98 |
| `direct50` | cycles | 2,840,131 ± 151,298 | 2,343,023 ± 149,473 | 497,108 (17.50%) | 189,508 | 24,465 | 20.32 |
| `direct50` | instructions | 2,964,990 ± 59,118 | 2,636,811 ± 58,028 | 328,179 (11.07%) | 84,639 | 10,927 | 30.03 |
| `shell1` | task-clock (ms) | 1.6543 ± 0.0814 | 1.6475 ± 0.1302 | 0.0068 (0.41%) | 0.0875 | 0.0113 | 0.60 |
| `shell1` | cycles | 1,975,373 ± 112,941 | 1,936,848 ± 157,117 | 38,525 (1.95%) | 107,601 | 13,891 | 2.77 |
| `shell1` | instructions | 1,927,899 ± 61,810 | 1,925,232 ± 51,379 | 2,667 (0.14%) | 83,038 | 10,720 | 0.25 |
| `shell20` | task-clock (ms) | 2.2282 ± 0.0963 | 2.1477 ± 0.0686 | 0.0805 (3.61%) | 0.0923 | 0.0119 | 6.76 |
| `shell20` | cycles | 2,924,592 ± 147,050 | 2,619,618 ± 88,751 | 304,974 (10.43%) | 102,794 | 13,271 | 22.98 |
| `shell20` | instructions | 2,873,980 ± 54,838 | 2,769,490 ± 74,201 | 104,490 (3.64%) | 87,821 | 11,338 | 9.22 |
| `report1` | task-clock (ms) | 0.4668 ± 0.0455 | 0.4347 ± 0.0428 | 0.0322 (6.89%) | 0.0185 | 0.0024 | 13.46 |
| `report1` | cycles | 1,096,907 ± 102,048 | 953,209 ± 84,268 | 143,698 (13.10%) | 42,816 | 5,527 | 26.00 |
| `report1` | instructions | 1,771,479 ± 127 | 1,437,087 ± 1 | 334,392 (18.88%) | 127 | 16 | 20,432 |
| `report2` | task-clock (ms) | 0.5472 ± 0.0350 | 0.4922 ± 0.0285 | 0.0550 (10.05%) | 0.0185 | 0.0024 | 22.97 |
| `report2` | cycles | 1,526,719 ± 93,100 | 1,252,172 ± 64,768 | 274,547 (17.98%) | 33,777 | 4,361 | 62.96 |
| `report2` | instructions | 3,133,951 ± 233 | 2,488,322 ± 2 | 645,628 (20.60%) | 233 | 30 | 21,440 |
| `warmup23` | task-clock (ms) | 0.4025 ± 0.0560 | 0.4032 ± 0.0567 | -0.0007 (-0.17%) | 0.0371 | 0.0048 | -0.14 |
| `warmup23` | cycles | 769,700 ± 146,475 | 753,173 ± 113,835 | 16,527 (2.15%) | 77,175 | 9,963 | 1.66 |
| `warmup23` | instructions | 698,800 ± 8 | 676,224 ± 5 | 22,576 (3.23%) | 11 | 1 | 16,615 |
| `iterations100` | task-clock (ms) | 0.5135 ± 0.0592 | 0.4585 ± 0.0641 | 0.0550 (10.71%) | 0.0626 | 0.0081 | 6.81 |
| `iterations100` | cycles | 1,351,231 ± 163,396 | 1,067,473 ± 154,463 | 283,758 (21.00%) | 144,797 | 18,693 | 15.18 |
| `iterations100` | instructions | 2,798,018 ± 549 | 2,119,712 ± 5 | 678,306 (24.24%) | 549 | 71 | 9,568 |

The instruction reduction on the measured successful-path workloads is
resolved by both instruments: -11.01% on `direct50`, -5.11% on `shell20`,
-18.88% on `report1`, -20.60% on `report2`, -3.23% on `warmup23`, and -24.24%
on `iterations100` in the 10-sample perf measurements. `shell1` instructions
are +0.22% (paired t=0.25) and `version`/`help` instructions are unchanged.
The combined parent instruction hypothesis of roughly 13% on `direct50`, 21%
on `report1`, 23-24% on `report2`, and 27% on `iterations100` overestimated
the measured reductions by about 1.1 to 3.4 percentage points. The hypothesis
that task-clock would fall proportionally with instructions is refuted:
paired task-clock changes are -5.87% on `direct50`, -6.89% on `report1`,
-10.05% on `report2`, and -10.71% on `iterations100`, while instructions fall
11.07%, 18.88%, 20.60%, and 24.24% and cycles fall 17.50%, 13.10%, 17.98%,
and 21.00%. Paired task-clock changes on `shell1` (0.41%, t=0.60) and
`warmup23` (-0.17%, t=-0.14) are within sample noise. The change was kept
because instruction reductions on the targeted workloads exceed sample
variance, cycles fall without a material regression, and no diagnostic,
environment, export, report, differential, or leak check changed. The
falsifier for the optimization is an instruction or cycle reduction within
sample variance, any output or diagnostic byte difference, a differential
status or effect change, a new leak, or a material paired task-clock
regression.

Parity evidence: 13 failure diagnostic cases matched the baseline binary in
exit status, stdout, and stderr byte for byte, covering first benchmark,
benchmark iteration 1, warmup iteration 1, prepare, conclude, setup, cleanup,
shell first-run, debug command error, prepare warmup iteration 1, prepare
benchmark iteration 1, conclude warmup iteration 1, and conclude benchmark
iteration 1 wording. The iteration boundary test observed the exact sequence
`warmup-0`, `warmup-9`, `warmup-10`, `warmup-99`, `warmup-100`, `0`, `9`,
`10`, `99`, `100`, `999`, `1000` across 101 warmup and 1001 recorded runs, and
`test/test_iteration.py` passed on both binaries. Four child environment
scenarios (direct and shell modes, with and without `--env` values containing
spaces, equals signs, empty values, and trailing spaces, and inherited
trailing-space values) produced identical environment bytes and ordering
across three launches after normalizing only
`HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` to a fixed marker; every offset was
all `X` and shorter than 4096 bytes. CSV, Markdown, AsciiDoc, and org-mode
exports were byte-identical for deterministic five-format, negative-zero
(`sleep -0.0`), subnormal (`sleep 5e-324`), and parameter-scan CSV workloads;
JSON exports were byte-identical after normalizing only `start_time`; debug
console reports for one and two commands matched byte for byte.

Leak audit and differential: `make test` passed the 11-case leak audit with
0 bytes in 0 blocks for definitely lost, indirectly lost, and possibly lost
and 3/3 open/inherited descriptors in every case. Representative
still-reachable counts were identical between baseline and candidate:
`--runs 1 true` 45 blocks (2,376 B); `--runs 50 true` 45 blocks (10,413 B);
`--warmup 50 --runs 1 true` 47 blocks (2,418 B); `-P n 1 50 --runs 1 true`
1,425 blocks (115,049 B); five exports 60 blocks (2,893 B with equal-length
temporary directory names); `-S --runs 1 'sleep 0.05'` 46 blocks (2,434 B);
and debug 50-run report 47 blocks (10,517 B). The failure path `--runs 1
--style none false` has one fewer still-reachable block (39 blocks, 2,555 B
against 40 blocks, 2,578 B) and no lost allocations or new block. A temporary
full differential run recorded 307 probes (220 match, 83 diverge, 4
unavailable, 0 nondeterministic), with statuses, `repeat_consistent` values,
candidate `effects`, and candidate `effect_numeric_formats` identical to
`bench/differential-linux-x86_64.json`; the unchanged reference binary showed
the known timing-dependent reference-side `effect_numeric_formats` toggle
between `{}` and `['dec']` on `metrics_base_time_user`. The committed report
hash stayed
`bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65`.

Remaining follow-ups after this change (not implemented here):

- `median` and `count_outliers` remain in statistics assembly: after this
  change, `direct50` and the debug report workloads keep the same statistics
  shares recorded for increment 4.
- The `format_shortest_decimal` write/read precision loop remains 94.44% of
  `scan_real5` and stays a parity-sensitive redesign.
- Report formatting, startup, permission-denied counters, macOS reference
  parity, and Windows `cmd.exe` handling remain lower-priority or platform
  items.
- Shell-mode tool-only CPU separation remains a methodology item.

### Single median reuse and absent-metric statistics skip

This change is confined to `src/outliers.f90` and `src/main.f90`.
`modified_zscores`, `count_outliers`, and `is_initial_outlier` take an
optional `precomputed_median` argument. Existing callers that omit the argument
compute the median exactly as before. `count_outliers` and `is_initial_outlier`
compute the MAD from the same precomputed or freshly computed median and
evaluate the same modified z-score expression without allocating a `zs` array.
`assemble_command_result` computes one median per present metric, stores it in
the result, and passes it to `count_outliers`; `render_command_report` passes
the stored primary median to `is_initial_outlier`. Sample arrays are never
sorted in place. `assemble_command_result` also skips mean, standard deviation,
median, minimum, maximum, and outlier computation for a metric when no recorded
run has `metric_present` true. The metric still allocates and copies its sample
array, stores its presence flags, and keeps the `metric_statistics_t` zero
defaults, so report, export, confidence-interval, and effect-size guards
consume the same data as before.

Measurements ran on the Linux x86_64 host `Linux 7.3.8-378.current x86_64`
with glibc 2.44, AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs,
`MemTotal` 195,455,324 kB, and `perf_event_paranoid = 2`. Tools were GNU Fortran
and GCC 15.2.1 20260604, GNU Make 4.4.1, Python 3.14.11, valgrind 3.28.1, and
perf 7.3.9. The baseline binary at `68533f6` is 390,088 bytes, sha256
`64e9d23fdb915b1e048649441f0285be1b60e60aceb635dadfcd4f04d97b1096`. The
candidate `bin/hyperfart` is 390,088 bytes, sha256
`aba5c16f011be749ece02b67e94c6e3bf61636d46684d383cb7294523b6f1ff8`, built by
`make clean && make build` in 3.75 s with zero compiler warning lines. The
debug attribution build used the same command as the increment 3 profile; its
baseline hash was
`cb6f9b84afc84786a0f90f77686eb9bf30aec71d3c2323bd4c3fb58e8340dde4` and its
candidate hash was
`67a3e5d1aee8670e80ff09f52e00a54e0c210994d8a22f275b7e36078ff37010`,
path-dependent through DWARF. Counterfactual debug builds with only the
precomputed-median change and only the absent-metric skip change were built from
baseline `68533f6` in temporary trees; their debug hashes were
`24f12ad3f3e59c07ec3e0bca1bb88d324a4a2cd9a8ae3ee603dc680a5c9a6235` and
`90a713b26fdee267037fc4c3129e8e4d93a1cede3af8898f95e6c166b372b686`. The
machine-readable record is
`bench/performance-profile-increment6-linux-x86_64.json`.

Callgrind parent instruction (`Ir`) totals on the `-g -Os` debug build used five
repeated runs for `direct50` and three for `shell1` and `shell20`; deterministic
debug workloads and `version`/`help` used one run per binary. Spawn-path totals
vary with the randomized environment offset length:

| Workload | Before Ir mean ± SD [min, max] | After Ir mean ± SD [min, max] | Change |
|---|---:|---:|---:|
| `version` | 401,896 ± 0 [401,896, 401,896] | 401,889 ± 0 [401,889, 401,889] | -0.00% |
| `help` | 1,015,638 ± 0 [1,015,638, 1,015,638] | 1,015,635 ± 0 [1,015,635, 1,015,635] | -0.00% |
| `direct50` (`--warmup 0 --runs 50 --style none true`) | 2,709,206 ± 60,831 [2,630,659, 2,789,176] | 2,620,456 ± 66,818 [2,523,033, 2,710,520] | -3.28% |
| `shell1` (`-S --warmup 0 --runs 1 --style none true`) | 2,002,976 ± 39,258 [1,976,127, 2,048,032] | 1,980,421 ± 42,754 [1,947,688, 2,028,792] | -1.13% |
| `shell20` (`-S --warmup 0 --runs 20 --style none true`) | 2,897,686 ± 39,045 [2,865,176, 2,940,993] | 2,764,115 ± 36,708 [2,721,737, 2,786,058] | -4.61% |
| `report1` (`--debug-mode --runs 50 --style full 'sleep 0.001'`) | 1,510,343 ± 0 [1,510,343, 1,510,343] | 1,327,064 ± 0 [1,327,064, 1,327,064] | -12.13% |
| `report2` (two mock commands, `--runs 50`) | 2,612,132 ± 0 [2,612,132, 2,612,132] | 2,247,974 ± 0 [2,247,974, 2,247,974] | -13.94% |
| `iterations100` (`--debug-mode --runs 100 --style none 'sleep 0.001'`) | 2,199,400 ± 0 [2,199,400, 2,199,400] | 1,810,415 ± 0 [1,810,415, 1,810,415] | -17.69% |

Inclusive attribution on the same callgrind runs:

| Workload | `assemble_command_result` before → after | `median` before → after | `count_outliers` before → after | `modified_zscores` before → after | `is_initial_outlier` before → after |
|---|---:|---:|---:|---:|---:|
| `direct50` | 300,844 → 209,712 | 265,542 → 175,343 | 188,006 → 96,348 | 196,879 → 0 | 18,107 → 8,807 |
| `shell1` | 12,456 → 5,884 | 5,676 → 2,149 | 8,196 → 2,229 | 6,818 → 0 | 651 → 624 |
| `shell20` | 114,365 → 45,210 | 95,323 → 34,223 | 70,921 → 18,747 | 72,934 → 0 | 6,879 → 4,107 |
| `report1` | 279,985 → 105,805 | 243,815 → 84,238 | 174,111 → 44,450 | 181,742 → 0 | 16,858 → 8,303 |
| `report2` | 561,830 → 213,638 | 487,311 → 168,710 | 348,165 → 89,010 | 363,427 → 0 | 33,716 → 17,158 |
| `iterations100` | 591,587 → 219,971 | 529,273 → 182,504 | 370,005 → 94,035 | 389,532 → 0 | 36,054 → 18,182 |

The counterfactual builds isolate each candidate. On `direct50`, where all ten
metrics are present, reuse-only records 2,615,631 Ir (-3.45% against baseline)
and skip-only records 2,727,681 Ir (+0.68%, within spawn-path run variation as
expected for zero skips). On the deterministic report workloads, reuse-only is
6.21%, 7.18%, and 9.09% lower on `report1`, `report2`, and `iterations100`;
skip-only is 8.75%, 10.02%, and 12.77% lower. On `shell20`, reuse-only is 1.55%
lower, skip-only 1.96% lower, and combined 4.61% lower; on `shell1` the
three-run differences are within the spawn-path spread. The mechanism is
visible in attribution: `median` calls fall from 32 to 21 per run when all ten
metrics are present, and absent counter metrics remove the remaining calls on
debug and shell workloads; `modified_zscores` inclusive cost is 0 because
`count_outliers` and `is_initial_outlier` evaluate the same score directly.

Perf parent-only counters used
`LC_ALL=C perf stat --no-inherit -x, -e task-clock:u,cycles:u,instructions:u`
with 10 consecutive samples per workload in the inherited host environment.
Task-clock is quantized to 0.01 ms and includes scheduling and syscall time.

Task-clock:

| Workload | Before mean ± SD (ms) | Before median [min, max] (ms) | After mean ± SD (ms) | After median [min, max] (ms) | Change |
|---|---:|---:|---:|---:|---:|
| `version` | 0.406 ± 0.042 | 0.395 [0.36, 0.48] | 0.390 ± 0.067 | 0.395 [0.30, 0.51] | -3.94% |
| `help` | 0.415 ± 0.053 | 0.410 [0.34, 0.52] | 0.382 ± 0.049 | 0.370 [0.33, 0.49] | -7.95% |
| `direct50` | 2.106 ± 0.227 | 2.215 [1.70, 2.32] | 2.059 ± 0.263 | 2.100 [1.71, 2.38] | -2.23% |
| `shell1` | 1.499 ± 0.166 | 1.560 [1.21, 1.74] | 1.453 ± 0.183 | 1.510 [1.13, 1.64] | -3.07% |
| `shell20` | 1.944 ± 0.232 | 1.975 [1.59, 2.24] | 1.910 ± 0.207 | 2.005 [1.47, 2.08] | -1.75% |
| `report1` | 0.520 ± 0.047 | 0.515 [0.47, 0.61] | 0.520 ± 0.090 | 0.515 [0.40, 0.64] | +0.00% |
| `report2` | 0.571 ± 0.050 | 0.560 [0.52, 0.65] | 0.550 ± 0.067 | 0.540 [0.47, 0.68] | -3.68% |
| `iterations100` | 0.517 ± 0.052 | 0.515 [0.43, 0.60] | 0.470 ± 0.082 | 0.425 [0.40, 0.66] | -9.09% |

Cycles:

| Workload | Before mean ± SD | Before median [min, max] | After mean ± SD | After median [min, max] | Change |
|---|---:|---:|---:|---:|---:|
| `version` | 533,405 ± 68,928 | 530,982 [456,824, 673,698] | 493,220 ± 80,297 | 445,058 [415,934, 669,262] | -7.53% |
| `help` | 605,447 ± 28,952 | 610,167 [562,773, 637,724] | 580,298 ± 28,657 | 570,924 [555,949, 651,112] | -4.15% |
| `direct50` | 2,041,170 ± 242,055 | 2,155,040 [1,668,530, 2,282,290] | 1,935,850 ± 258,420 | 1,986,860 [1,618,660, 2,299,590] | -5.16% |
| `shell1` | 1,627,040 ± 163,908 | 1,716,650 [1,346,830, 1,774,600] | 1,496,530 ± 154,499 | 1,568,860 [1,228,730, 1,672,320] | -8.02% |
| `shell20` | 2,148,850 ± 244,164 | 2,206,500 [1,792,770, 2,483,850] | 2,051,020 ± 207,439 | 2,097,060 [1,690,740, 2,259,270] | -4.55% |
| `report1` | 1,046,440 ± 72,263 | 1,052,510 [938,607, 1,152,900] | 941,457 ± 110,142 | 884,720 [874,140, 1,187,950] | -10.03% |
| `report2` | 1,339,550 ± 85,369 | 1,340,720 [1,236,180, 1,460,300] | 1,237,740 ± 77,311 | 1,198,910 [1,166,340, 1,373,360] | -7.60% |
| `iterations100` | 1,055,290 ± 58,830 | 1,045,310 [987,820, 1,176,860] | 962,360 ± 63,453 | 930,758 [919,882, 1,083,070] | -8.81% |

Instructions:

| Workload | Before mean ± SD | Before median [min, max] | After mean ± SD | After median [min, max] | Change |
|---|---:|---:|---:|---:|---:|
| `version` | 379,942 ± 0.95 | 379,942 [379,941, 379,944] | 379,943 ± 5.93 | 379,942 [379,940, 379,960] | +0.00% |
| `help` | 598,910 ± 1.42 | 598,910 [598,908, 598,913] | 598,911 ± 1.16 | 598,910 [598,909, 598,913] | +0.00% |
| `direct50` | 2,617,580 ± 53,892 | 2,597,150 [2,546,590, 2,720,140] | 2,520,430 ± 70,266 | 2,507,990 [2,431,260, 2,657,540] | -3.71% |
| `shell1` | 1,926,090 ± 57,243 | 1,927,460 [1,834,200, 2,005,460] | 1,933,160 ± 66,291 | 1,920,380 [1,845,090, 2,059,750] | +0.37% |
| `shell20` | 2,715,540 ± 76,441 | 2,707,690 [2,573,100, 2,884,670] | 2,689,600 ± 77,760 | 2,705,420 [2,552,930, 2,779,010] | -0.96% |
| `report1` | 1,436,930 ± 1.05 | 1,436,930 [1,436,930, 1,436,930] | 1,253,190 ± 15.42 | 1,253,180 [1,253,180, 1,253,220] | -12.79% |
| `report2` | 2,490,020 ± 13.75 | 2,490,010 [2,490,010, 2,490,050] | 2,125,270 ± 0.63 | 2,125,270 [2,125,270, 2,125,280] | -14.65% |
| `iterations100` | 2,119,350 ± 0.82 | 2,119,350 [2,119,350, 2,119,350] | 1,728,060 ± 8.67 | 1,728,060 [1,728,050, 1,728,080] | -18.46% |

Paired pinned timing used `taskset -c 2` with 60 alternating baseline and
candidate pairs per workload. The paired difference is before minus after;
positive values are reductions. Paired SD, SE, and t are computed from the 60
differences:

| Workload | Counter | Before mean ± SD | After mean ± SD | Paired difference | Paired SD | SE | t |
|---|---|---:|---:|---:|---:|---:|---:|
| `direct50` | task-clock (ms) | 1.9412 ± 0.0413 | 1.9253 ± 0.0204 | 0.0158 (0.82%) | 0.0402 | 0.0052 | 3.05 |
| `direct50` | cycles | 2,300,990 ± 38,550 | 2,247,060 ± 36,490 | 53,939 (2.34%) | 44,371 | 5,728 | 9.42 |
| `direct50` | instructions | 2,635,740 ± 62,903 | 2,518,110 ± 52,266 | 117,627 (4.46%) | 76,688 | 9,900 | 11.88 |
| `shell1` | task-clock (ms) | 1.5642 ± 0.0278 | 1.5598 ± 0.0231 | 0.0043 (0.28%) | 0.0276 | 0.0036 | 1.21 |
| `shell1` | cycles | 1,870,580 ± 26,534 | 1,858,410 ± 26,726 | 12,168 (0.65%) | 39,651 | 5,119 | 2.38 |
| `shell1` | instructions | 1,938,210 ± 57,588 | 1,922,800 ± 63,670 | 15,410 (0.80%) | 91,059 | 11,756 | 1.31 |
| `shell20` | task-clock (ms) | 2.0647 ± 0.0230 | 2.0557 ± 0.0240 | 0.0090 (0.44%) | 0.0342 | 0.0044 | 2.04 |
| `shell20` | cycles | 2,579,610 ± 33,354 | 2,544,360 ± 32,650 | 35,242 (1.37%) | 49,976 | 6,452 | 5.46 |
| `shell20` | instructions | 2,744,690 ± 66,058 | 2,670,860 ± 77,255 | 73,835 (2.69%) | 111,571 | 14,404 | 5.13 |
| `report1` | task-clock (ms) | 0.4107 ± 0.0097 | 0.4028 ± 0.0067 | 0.0078 (1.91%) | 0.0114 | 0.0015 | 5.34 |
| `report1` | cycles | 910,215 ± 7,579 | 879,010 ± 4,705 | 31,205 (3.43%) | 6,952 | 898 | 34.77 |
| `report1` | instructions | 1,436,710 ± 7.93 | 1,253,780 ± 7.21 | 182,931 (12.73%) | 11.13 | 1.44 | 127,365 |
| `report2` | task-clock (ms) | 0.4773 ± 0.0082 | 0.4643 ± 0.0062 | 0.0130 (2.72%) | 0.0106 | 0.0014 | 9.48 |
| `report2` | cycles | 1,239,930 ± 6,490 | 1,175,780 ± 4,718 | 64,148 (5.17%) | 8,616 | 1,112 | 57.67 |
| `report2` | instructions | 2,490,230 ± 13.26 | 2,123,440 ± 7.26 | 366,787 (14.73%) | 15.45 | 1.99 | 183,942 |
| `iterations100` | task-clock (ms) | 0.4217 ± 0.0089 | 0.4070 ± 0.0081 | 0.0147 (3.48%) | 0.0124 | 0.0016 | 9.15 |
| `iterations100` | cycles | 998,286 ± 6,276 | 926,955 ± 4,275 | 71,332 (7.15%) | 7,715 | 996 | 71.62 |
| `iterations100` | instructions | 2,118,910 ± 3.59 | 1,729,300 ± 1.30 | 389,607 (18.39%) | 3.99 | 0.52 | 756,376 |

The single-median hypothesis held on `direct50` (3-4% expected; 3.28%
callgrind, 3.71% 10-sample instructions, 4.46% paired instructions) and on the
reuse-only counterfactual for `report1`, `report2`, and `iterations100`
(6.21%, 7.18%, 9.09% against 5-7%, 6-7%, 8-9% expected). The absent-metric
skip hypothesis for debug workloads overestimated the isolated candidate:
8.75%, 10.02%, and 12.77% measured against 10-12%, 12-15%, and 15-18%
expected. The combined debug hypotheses overestimated the measured reductions
by 2.9 to 5.2 percentage points: callgrind is -12.13% on `report1`, -13.94% on
`report2`, and -17.69% on `iterations100`; paired instructions are -12.73%,
-14.73%, and -18.39%. On `shell20`, callgrind records -4.61%, paired
instructions -2.69% (t=5.13), and the 10-sample instruction change is -0.96%
within its 76k-78k sample standard deviation. `shell1` instruction changes are
+0.37% in 10 samples and -0.80% paired (t=1.31), within noise. `version` and
`help` instructions are unchanged. The hypothesis that task-clock falls
proportionally with instructions is refuted again: paired task-clock falls
0.82% on `direct50`, 0.28% on `shell1`, 0.44% on `shell20`, 1.91% on
`report1`, 2.72% on `report2`, and 3.48% on `iterations100`, against
instruction reductions of 4.46%, 0.80%, 2.69%, 12.73%, 14.73%, and 18.39% and
cycle reductions of 2.34%, 0.65%, 1.37%, 3.43%, 5.17%, and 7.15%. The change
was kept because instruction and cycle reductions exceed sample variance on
the targeted workloads, the two candidates each show measurable instruction
reductions or the expected zero effect on direct-only workloads, and no parity
or gate failed. The falsifier is an instruction or cycle reduction within
sample variance, any statistics value or input mutation difference, any output
or diagnostic byte difference, a differential status or effect change, a new
leak, or a material paired task-clock regression.

Parity evidence: `test/test_statistics.f90` adds optional-median parity cases
for odd, even, unsorted, tied, zero-MAD, single, finite-extreme, NaN,
infinite, and empty inputs, the 600-value deterministic fixture, and input
immutability before and after median and outlier calls; all 134 assertions
passed. The new deterministic CLI coverage checks debug default, two-command,
full-style, `--metrics all`, and debug mock-shell reports; absent-counter JSON,
CSV, Markdown, AsciiDoc, and org-mode exports; shell default and
`--metrics all` reports; `Outliers:` lines, `95% CI`, Cohen's d line placement
and N/A value, field ordering, exit statuses, and ignored-failure warning text.
Baseline and candidate outputs matched byte for byte for debug default,
two-command, full-style, mock-shell `--metrics all`, direct and shell
ignored-failure warnings, and CSV, Markdown, AsciiDoc, and org-mode exports for
the deterministic five-format, negative-zero (`sleep -0.0`), and subnormal
(`sleep 5e-324`) debug workloads; JSON exports matched after normalizing only
`start_time`. Shell report measured values vary between executions, so shell
reports were compared by row labels, label order, `Outliers:` label order, and
CI line structure; those matched.

Leak audit and differential: `make test` passed the 11-case leak audit with
0 bytes in 0 blocks for definitely lost, indirectly lost, and possibly lost
and 3/3 open/inherited descriptors in every case. Representative
still-reachable counts were identical between baseline and candidate:
`--runs 1 true` 45 blocks (2,376 B); `--runs 50 true` 45 blocks (10,413 B);
`--warmup 50 --runs 1 true` 47 blocks (2,418 B); `-P n 1 50 --runs 1 true`
1,425 blocks (115,049 B); five debug exports 62 blocks (4,544 B with
equal-length temporary directory names); `-S --runs 1 'sleep 0.05'` 46 blocks
(2,434 B); and debug 50-run report 47 blocks (10,517 B). A temporary full
differential run recorded 307 probes (220 match, 83 diverge, 4 unavailable, 0
nondeterministic), with statuses, `repeat_consistent` values, candidate
`effects`, and candidate `effect_numeric_formats` identical to
`bench/differential-linux-x86_64.json`; no reference-side format toggle was
observed in this run. The committed report hash stayed
`bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65`.

Local gates: `make clean && make build` exited 0 in 3.75 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`; `make test` exited 0 in 54.06 s
with zero such lines, the 11-case leak audit passed, and
`verify_documentation.py` reported 307 probes (220 match, 83 diverge, 4
unavailable, 0 nondeterministic); `test_probe_definitions.py` passed.

Instrument limits: callgrind measures parent user-space instructions after VEX
IR on the debug build and does not see child execution; spawn-path totals vary
with randomized offset length; perf `--no-inherit` excludes child CPU and
reports parent task-clock quantized to 0.01 ms; task-clock includes scheduling
and syscall time; Memcheck does not measure performance; paired task-clock was
measured under pinned CPU 2 and does not separate scheduler or syscall
components.

Remaining follow-ups after this change (not implemented here):

- Statistics median workspace reuse remains below 1% of workload cost in the
  baseline because merge comparisons dominate and allocations are a small
  fraction of median cost.
- The `format_shortest_decimal` write/read precision loop remains 94.44% of
  `scan_real5` and stays a parity-sensitive redesign.
- Report formatting, `--version` startup, permission-denied counter
  collection, macOS reference parity, and Windows `cmd.exe` handling remain
  lower-priority or platform exceptions.
- Shell-mode tool-only CPU separation remains a measurement methodology item.
- Remaining tracked proposals: progress-bar/spinner/ETA implementation, CI
  policy items (merge/ledger CI enforcement and scheduled/manual differential
  refresh), and platform exceptions.

### Shell-mode tool-only CPU separation methodology

The increment 7 measurement ran on branch `measure/shell-cpu-separation` from
`main` at `8f4fb1d90040b1cbb4a5b9fdbc5e21beeaef4c37`. It added
`bench/shell-cpu-separation-linux-x86_64.py`, generated
`bench/shell-cpu-separation-linux-x86_64.json`, and updated this document and
`docs/hyperfine-parity-plan.md`. No production source, existing `bench/`
script or artifact, `Makefile`, CI workflow, test, or `STATE.md` changed.

The script compares the candidate `bin/hyperfart` (390,088 bytes, sha256
`aba5c16f011be749ece02b67e94c6e3bf61636d46684d383cb7294523b6f1ff8`)
with the pinned reference `/tmp/hf-ref-impl/target/release/hyperfine`
(1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`hyperfine 2.0.0`, pin `c5161524980522320c7d3425e714cc0965a869a5`) on two
shell workloads: `shell_true_r20` (`-S --warmup 0 --runs 20 true`) and
`shell_sleep005_r10` (`-S --warmup 0 --runs 10 'sleep 0.05'`). For both tools
the script prepends `--style none --metrics
time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident` and
appends `--export-csv <fresh temp path>`, matching the tool-overhead protocol
argument construction. Both binaries accepted every measurement and perf
invocation with exit status 0.

The run used host `Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9
9950X3D 16-Core Processor, 32 logical CPUs, `perf_event_paranoid = 2`, perf
7.3.9, gfortran 15.2.1, and Python 3.14.11. The run recorded load averages
0.32/0.23/0.60 at host capture, 0.37/0.25/0.60 before and after
`shell_true_r20`, and 0.37/0.25/0.60 to 0.22/0.23/0.57 around
`shell_sleep005_r10`. The run completed in 48.23 s with 20 alternating
samples per workload and tool, no failures, no abort, and the temporary
directory removed. A repeat 20-sample run to a temporary output exited 0 in
48.26 s with no failures or abort, all three controls passing, H1-H3 held,
and every candidate and reference workload mean within one reported sample
standard deviation of the committed run. The fixed workload commands recorded
in the artifact are:

```sh
env -u LC_ALL LC_NUMERIC=C perf stat -j --no-inherit \
  -e task-clock:u,cycles:u,instructions:u \
  ./bin/hyperfart --style none \
  --metrics time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident \
  -S --warmup 0 --runs 20 --export-csv <fresh-temp.csv> true

env -u LC_ALL LC_NUMERIC=C perf stat -j --no-inherit \
  -e task-clock:u,cycles:u,instructions:u \
  ./bin/hyperfart --style none \
  --metrics time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident \
  -S --warmup 0 --runs 10 --export-csv <fresh-temp.csv> 'sleep 0.05'

python3 bench/shell-cpu-separation-linux-x86_64.py \
  --samples 20 --output bench/shell-cpu-separation-linux-x86_64.json
```

The reference invocations use the same argv with the reference path.

#### Instruments and environment control

External total CPU comes from `os.posix_spawn` plus `os.wait4` rusage
(`ru_utime + ru_stime`) with stdout and stderr on `/dev/null`. Parent tool CPU
comes from `perf stat -j --no-inherit -e
task-clock:u,cycles:u,instructions:u`; perf stderr is captured to a temporary
file, only JSON lines are parsed, exactly the three expected events are
required, `task-clock` `msec` is converted to seconds, and the invocation must
exit 0. Non-JSON warning lines from hyperfart or the reference are recorded
per perf invocation and do not count as parse failures; `shell_true_r20`
recorded 11 distinct warning lines and `shell_sleep005_r10` recorded none.
Derived child CPU is `external wait4 total CPU - parent perf task-clock` per
sample, computed across two separate invocations and left unclamped. The
artifact labels it as an estimate that includes shell and child CPU plus
any `wait4`-versus-`task-clock` accounting mismatch and timer granularity, with
CSV export work inside parent tool CPU.

The measured environment removes `LC_ALL` when present and sets
`LC_NUMERIC=C`; `LANG` and the other locale variables stay inherited. The
original locale was `LANG=en_DK.utf8` and `LC_NUMERIC=da_DK.utf8` with `LC_ALL`
absent; the effective locale was `LC_NUMERIC=C` with `LC_ALL` absent. The
locale control measured five repetitions of a sequential batch of 70 direct
`/bin/sh` spawns (50 `-c ''` plus 20 `-c true`) per mode: inherited locale
0.034625 ± 0.000275 s, `LC_NUMERIC=C` alone 0.034590 ± 0.000395 s, and
`LC_ALL=C` 0.025155 ± 0.000193 s. The `LC_NUMERIC=C` mean is 0.999 times the
inherited mean, while `LC_ALL=C` is 0.727 times the inherited mean. Setting
`LC_ALL=C` would change child shell CPU and break comparability with the
existing tool-overhead protocol; `LC_NUMERIC=C` fixes perf JSON decimal
parsing without moving child shells into the faster C locale.

#### Controls

The busy-grandchild control ran a direct Python child that forks and waits
for a 0.15 s busy grandchild (3 repetitions). External `wait4` CPU was
0.156604 ± 0.000080 s while `perf stat --no-inherit` parent task-clock was
0.006841 ± 0.000143 s, so external `wait4` includes the waited grandchild and
parent-only task-clock stays small. The no-child debug control ran candidate
`--debug-mode --runs 50 --style none 'sleep 0.001'` (3 repetitions): external
`wait4` CPU was 0.000392 ± 0.000009 s, parent perf task-clock was 0.000448 ±
0.000031 s, and the largest absolute difference was 0.0000797 s, below 1 ms.
Both controls and the locale control passed; the artifact records their
criteria and per-repetition values.

#### Per-workload summaries

Means are ± sample standard deviation (`n = 20`); brackets show `[min, max]`
and `med` is the median. The artifact contains the same fields plus units.

`shell_true_r20`:

| Metric | Candidate | Reference |
|---|---:|---:|
| Wall time (s) | 0.036971 ± 0.000600 [0.035968, 0.038094], med 0.036793 | 0.038333 ± 0.000830 [0.037443, 0.040427], med 0.038211 |
| External user CPU (s) | 0.028323 ± 0.001947 [0.025711, 0.032257], med 0.027964 | 0.029525 ± 0.002180 [0.024732, 0.032057], med 0.030038 |
| External system CPU (s) | 0.008678 ± 0.001857 [0.004542, 0.011172], med 0.008762 | 0.009155 ± 0.002045 [0.005923, 0.013626], med 0.008654 |
| External total CPU (s) | 0.037001 ± 0.000599 [0.036054, 0.038054], med 0.036812 | 0.038680 ± 0.000796 [0.037819, 0.040697], med 0.038576 |
| Parent task-clock (s) | 0.002241 ± 0.000073 [0.002112, 0.002396], med 0.002251 | 0.003263 ± 0.000118 [0.003075, 0.003546], med 0.003247 |
| Parent cycles | 3,512,269 ± 106,727 [3,368,566, 3,747,019], med 3,496,332.5 | 8,191,349 ± 230,715 [7,773,666, 8,647,231], med 8,216,160.5 |
| Parent instructions | 5,977,260 ± 210,951 [5,550,876, 6,450,625], med 5,959,339 | 15,224,510 ± 21,849 [15,190,511, 15,263,834], med 15,221,850 |
| Derived child CPU (s) | 0.034759 ± 0.000600 [0.033762, 0.035874], med 0.034608 | 0.035417 ± 0.000824 [0.034502, 0.037508], med 0.035329 |

`shell_sleep005_r10`:

| Metric | Candidate | Reference |
|---|---:|---:|
| Wall time (s) | 0.537635 ± 0.000913 [0.535754, 0.539704], med 0.537762 | 0.538653 ± 0.000750 [0.537572, 0.540514], med 0.538622 |
| External user CPU (s) | 0.024967 ± 0.002382 [0.020489, 0.029000], med 0.024854 | 0.026055 ± 0.002189 [0.022426, 0.030189], med 0.026416 |
| External system CPU (s) | 0.012091 ± 0.002046 [0.008505, 0.016032], med 0.011925 | 0.012278 ± 0.002268 [0.008310, 0.016149], med 0.012079 |
| External total CPU (s) | 0.037057 ± 0.000887 [0.035251, 0.039085], med 0.037114 | 0.038333 ± 0.000722 [0.037294, 0.040122], med 0.038321 |
| Parent task-clock (s) | 0.002339 ± 0.000147 [0.002011, 0.002632], med 0.002330 | 0.003340 ± 0.000149 [0.003112, 0.003616], med 0.003341 |
| Parent cycles | 3,396,335 ± 216,312 [2,956,941, 3,739,429], med 3,426,022 | 7,792,234 ± 308,657 [7,360,445, 8,490,535], med 7,709,867 |
| Parent instructions | 5,714,180 ± 264,983 [5,342,319, 6,288,920], med 5,665,517.5 | 13,105,401 ± 18,547 [13,072,383, 13,143,602], med 13,097,149 |
| Derived child CPU (s) | 0.034719 ± 0.000917 [0.032813, 0.036662], med 0.034743 | 0.034993 ± 0.000707 [0.033918, 0.036506], med 0.034917 |

#### Paired differences and hypotheses

Paired differences are candidate minus reference per sample index (`n = 20`
pairs); negative values mean the candidate is lower. Paired SD uses divisor
`n - 1`, standard error is `paired_SD / sqrt(n)`, `t` is mean difference divided
by standard error, and percent change divides the mean difference by the
reference mean.

| Workload | Metric | Mean difference | Paired SD | SE | t | Percent change |
|---|---|---:|---:|---:|---:|---:|
| `shell_true_r20` | Parent task-clock (s) | -0.001021490 | 0.000167385 | 0.000037428 | -27.29 | -31.31% |
| `shell_true_r20` | Parent cycles | -4,679,079.7 | 287,772.3 | 64,347.9 | -72.72 | -57.12% |
| `shell_true_r20` | Parent instructions | -9,247,249.8 | 211,127.5 | 47,209.5 | -195.88 | -60.74% |
| `shell_true_r20` | External total CPU (s) | -0.001679350 | 0.000992336 | 0.000221893 | -7.57 | -4.34% |
| `shell_true_r20` | Derived child CPU (s) | -0.000657860 | 0.000991845 | 0.000221783 | -2.97 | -1.86% |
| `shell_sleep005_r10` | Parent task-clock (s) | -0.001001764 | 0.000193242 | 0.000043210 | -23.18 | -29.99% |
| `shell_sleep005_r10` | Parent cycles | -4,395,899.2 | 362,738.3 | 81,110.8 | -54.20 | -56.41% |
| `shell_sleep005_r10` | Parent instructions | -7,391,220.3 | 267,781.3 | 59,877.7 | -123.44 | -56.40% |
| `shell_sleep005_r10` | External total CPU (s) | -0.001275950 | 0.001190767 | 0.000266264 | -4.79 | -3.33% |
| `shell_sleep005_r10` | Derived child CPU (s) | -0.000274186 | 0.001143323 | 0.000255655 | -1.07 | -0.78% |

Hypothesis outcomes under the artifact criteria:

- **H1 held.** Candidate parent task-clock is lower on both workloads by
  31.31% and 29.99% (paired t -27.29 and -23.18), and parent instructions are
  lower by 60.74% and 56.40% (t -195.88 and -123.44). All four differences are
  negative, exceed the paired sample standard deviation, and have `|t| > 2`;
  the falsifier (difference within paired variance or opposite sign) is not
  met. The pre-audit expectation was about 28-30% lower task-clock and 57-61%
  lower instructions; the pre-implementation audit measured 30.39% and 27.87% lower
  task-clock and 61.41% and 57.35% lower instructions. The measured task-clock
  means differ from the audit means by 0.018 ms on each binary for
  `shell_true_r20` (0.27 and 0.15 audit sample standard deviations) and the
  `shell_sleep005_r10` instruction difference from the audit is 0.48 and 0.75
  audit sample standard deviations, under host load 0.37 against 0.15 in the
  audit. The direction, margin over paired variance, and near-range values
  hold.
- **H2 held.** Derived child CPU is 93.94% and 91.56% of external total CPU
  for candidate and reference on `shell_true_r20`, and 93.69% and 91.29% on
  `shell_sleep005_r10`. All four child means are positive and exceed twice
  their sample standard deviation. The candidate-minus-reference derived child
  difference is -0.000658 s (t -2.97) on `shell_true_r20` and -0.000274 s
  (t -1.07) on `shell_sleep005_r10`; both are smaller than the child CPU
  magnitude and smaller than the parent task-clock differences (-0.001021 s
  and -0.001002 s). The falsifier (derived child negative, dominated by noise,
  or derived difference as large as the parent difference) is not met.
- **H3 held.** Derived child CPU is at least 90% of external total CPU for
  both tools and both workloads, and the external total does not agree with
  parent task-clock within variance. The separated parent task-clock
  difference is resolved on both workloads (H1), while the paired external
  total differences are -4.34% (t -7.57) and -3.33% (t -4.79) and mix shell
  child and parent effects. The falsifier (external total and parent
  task-clock agree within variance, making child CPU negligible) is not met.

#### Instrument limits and bounded comparison

- External `wait4` CPU includes CPU used by waited shell and benchmark
descendants, as the busy-grandchild control shows, so unseparated external CPU
cannot attribute tool CPU.
- Parent `perf stat --no-inherit` task-clock is parent-only CPU time (user and
kernel), includes scheduling and syscall time, and excludes descendants, as
the busy-grandchild and no-child controls show. JSON `msec` values record
task-clock at 1 ns resolution (six decimals), while perf text output is
quantized to 0.01 ms; cycles and instructions are parent user-space counters
without call graphs.
- Derived child CPU spans two instruments and two separate invocations per
sample. It is an estimate of shell/child CPU that includes any accounting
mismatch and timer granularity, is not a pure decomposition, and is not
clamped; CSV export work is included in parent tool CPU.
- The host was shared and no CPU affinity, frequency, `perf_event_paranoid`, or
cache state was changed. Load averages before and after each workload are
recorded in the artifact.
- The result applies only to these two shell workloads, this host, the recorded
locale and invocation definition, and the listed sample count. No general
speed, memory, or size superiority claim is made, and no macOS or Windows
result is claimed.

## Increment 8: progress rendering and PTY probes

The increment 8 implementation ran on branch `increment-8-progress` from
`main` at `4fad8986a10d91b2145f2cc91cdf29f44023eade`. It added `src/progress.f90`
and `test/test_progress.f90`, extended `src/main.f90`, `src/posix.f90`, and
`src/spawn_actions.c`, added progress tests to `Makefile`, `test/cli_tests.sh`,
and `test/differential_hyperfine.py`, refreshed
`bench/differential-linux-x86_64.json`, and updated `docs/usage.md`,
`docs/output.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. Existing `bench/` scripts and artifacts other
than the differential report, `STATE.md`, `.github/workflows/ci.yml`, and all
other source and test files are byte-identical.

Reference baseline and pre-implementation gap: the reference source at pin
`c5161524980522320c7d3425e714cc0965a869a5` uses the default template
`" {spinner} {msg:<30} {wide_bar} ETA {eta_precise} "`, initial template
`" {spinner} Initial run: {elapsed:<17} {wide_bar} ETA {eta_precise} "`, ten
braille tick glyphs with 80 ms steady ticks, `max(0, width - 48)` bar cells
with `█`/`░`, and a 16-slot step-duration estimator. Measured with a Python
PTY attaching stderr to a slave with `TIOCSWINSZ` at widths 80, 60, 48, 47,
and 20, the reference draws progress only for `full` and `nocolor` when stderr
is a TTY, hides it for `basic`, `color`, `none`, and non-TTY stderr, shows
header and estimate colors in `full` and plain text in `nocolor`, uses bar
widths 32, 12, 0, 0, and 0 and row counts 2, 2, 2, 3, and 5, emits the
calibration, warmup, prepare, initial-run, estimate, and per-command clear
frames, and clears before the plain error line on failure. The pre-change
candidate binary was 390,088 bytes with sha256
`aba5c16f011be749ece02b67e94c6e3bf61636d46684d383cb7294523b6f1ff8`; under
the same 80-column stderr PTY and `--style full -r 2 -w 0 'sleep 0.25'` it
returned exit 0 with 0 stderr bytes, while the increment 8 candidate returned
exit 0 with 2,528 raw stderr bytes and identical 467-byte stdout length.

Implementation mechanism: `src/progress.f90` holds the pure duration, bar
width/fill, template, row-count, clear-sequence, spinner, estimator, and
style-visibility helpers plus the rendering state. `src/posix.f90` exposes
stderr TTY/width queries, an EINTR-safe stderr write, a SIGALRM hook installed
with `sigaction` without `SA_RESTART`, and timer arm/disarm/install/uninstall
calls; `run_prepared_command` arms an 80 ms `ITIMER_REAL` around `wait4` only
when the hook is installed and calls the tick hook on EINTR when the alarm
flag is set. `src/spawn_actions.c` implements the C wrappers, saves and
restores the previous SIGALRM action and interval timer, and writes stderr
through a loop that retries EINTR. Progress is disabled before any allocation
on non-TTY paths and for `basic`, `color`, and `none`; enabled states allocate
only while a bar is active and deallocate on clear or abort. `make build`
links the same library list as the baseline (`ldd` reports libgfortran, libm,
libgcc_s, libc, and the dynamic loader; no pthread or new dependency appears).

Probe and normalization design: nine new probes use 0.25 s sleeps and the
`progress` area: `progress_full_stderr_tty_w80`,
`progress_full_stderr_tty_w60`, `progress_nocolor_stderr_tty_w80`,
`progress_auto_both_tty_w80`, `progress_basic_stderr_tty_hidden`,
`progress_warmup_prepare_stderr_tty_w80`, `progress_shell_stderr_tty_w80`,
`progress_two_commands_stderr_tty_w80`, and
`progress_failure_stderr_tty_w80`. Existing 307 probe definitions, focus
fields, args, and normalization are unchanged. The new
`normalize_progress_stream` rule splits stderr at clear sequences, validates
each raw clear sequence against the previous raw frame's wrapped-row count at
the probe width, validates canonical clear structure, canonicalizes each kept
frame's clear prefix from the previous kept frame's row count, replaces
spinner glyphs with `S`, elapsed/ETA/estimate values with width-preserving
placeholders (`<elapsed>`, `<eta...>`, `<est>`) while keeping ANSI colors, unit
text, template spacing, and bar fill, drops headerless benchmark transients,
bare `Initial run` frames, and fully filled transient frames, collapses
consecutive identical normalized frames, and retains the final clear or error
entry. `self_check_progress_normalization()` runs at startup and covers
spinner and time replacement, ANSI preservation, bar width and fill
preservation, color difference preservation, clear validation rejection of a
short clear, transient-frame collapse, and idempotence over every fixture and
width.

Repeatability and differential runs: `--repeats 10 --filter progress_` ran 10
reference and 10 candidate executions per new probe in 2 m 8.2 s; all nine
probes matched, both `repeat_consistent` flags were true, and the report
recorded no `repeat_differences` or `unfocused_repeat_differences` entries.
The first temporary full differential run to `/tmp/full1.json` recorded 316
probes (229 match, 83 diverge, 4 unavailable, 0 nondeterministic). All 307
existing probes retained identical status, effects, effect numeric formats,
repeat-consistency, and focused observation fields; 23 unfocused
stdout/effect-numeric-format values differed because timing-dependent unit and
factor display changed between runs (for example shell-mode tiny runs crossing
the zero boundary select `s` instead of `µs` or `ns`, and the reference-side
`effect_numeric_formats` toggle noted in earlier increments). The refreshed
committed report is `bench/differential-linux-x86_64.json` with sha256
`8e1f6900641a4aef48346bfd24fdbc89d496f39a04e413e9ab93801be3a5b0c9`. A second
temporary full run to `/tmp/full2.json` recorded the same 316 probes (229
match, 83 diverge, 4 unavailable, 0 nondeterministic) with zero status,
effect, or focused-field differences against the committed report. The
report's candidate metadata records 406,568 bytes and sha256
`b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5`.

Leak evidence: `test/leak_audit.sh` passed all 11 non-TTY cases with 0 bytes in
0 blocks for definitely, indirectly, and possibly lost and 3/3 open/inherited
descriptors in every case, unchanged from the baseline. A PTY progress smoke
case (`--style full -r 2 -w 0 'sleep 0.05'`, stderr slave PTY at width 80 under
valgrind 3.28.1 with `--leak-check=full --show-leak-kinds=all --track-fds=yes
--error-exitcode=99`) exited 0 with 0/0/0 lost bytes in 0 blocks, 3/3
descriptors, 0 errors, and 2,672 still-reachable bytes in 51 blocks, identical
to the same candidate command with stderr on a pipe (2,672 bytes, 51 blocks)
and to the baseline binary on the same non-progress command (2,672 bytes, 51
blocks): still-reachable delta 0 bytes and 0 blocks. The progress path added
443 heap allocations, all freed before exit (1,366 allocations and 1,315 frees
with 51 still-reachable blocks, versus 923/872 with 51 for the non-progress
path).

Local gates: `make clean && make build` exited 0 in 3.83 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`; the candidate is 406,568 bytes with
sha256 `b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5`.
`make test` exited 0 in 63.18 s with zero such lines, passed the 11-case leak
audit, `passed: progress rendering helpers`, the new PTY progress block
(`pty progress rendering ok`), and `verify_documentation.py` reported 6 files,
48 links, 38 anchors, 27 help options, 30 documented options, 3 documented
exceptions, and `differential report consistency: 316 probes (229 match, 83
diverge, 4 unavailable, 0 nondeterministic)`; `test_probe_definitions.py`
passed. A repeat final-tree `make test` after the documentation update exited 0
in 53.27 s with zero warning/error lines and the same verification lines.

Documentation corrections folded from PR #34 review: task-clock wording now
reads parent-only CPU time (user and kernel), includes scheduling and syscall
time; JSON `msec` resolution now reads 1 ns (six decimals) with perf text
output noted as 0.01 ms. The historical
`bench/shell-cpu-separation-linux-x86_64.*` files remain byte-identical and
retain their old wording; the next ledger update records that note.

Limits and tracked findings at increment 8: live ETA, elapsed, and estimate
numeric values and spinner tick timing or frame count depend on scheduling and
are normalized in probes; Windows spinner and console behavior remain a
platform exception. Live mid-run terminal resize and the full-style `Error:`
prefix color difference recorded in the increment 8 audit were later closed as
F6 and F8 with the `progress_resize_stderr_tty_w80_to_w40` and
`diagnostics_error_prefix_full` probes. No general speed, memory, or parity
superiority claim is made.

CI impact: no new CI gate or timing-sensitive assertion was added. The new PTY
progress block takes 10.62 s standalone. Push run `50736523037` for
implementation commit `a68d5c50dbb8ef3351df96d37948d9c3f9cfad17` succeeded on
both platforms (`gh run view 50736523037 --json status,conclusion,jobs` and
`gh run view 50736523037 --log`): `test (ubuntu-latest)` took 127 s total with
112 s in `Build and test`, logged `passed: leak audit (11 cases)` with no skip
line; `test (macos-26)` took 174 s total with 149 s in `Build and test`,
logged `skip: leak audit (valgrind not installed)`; both logs contained
`ok: pty progress rendering, phases, widths, and visibility` and
`ok: differential report consistency: 316 probes (229 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. Durations are far below the 1,440 s 80%
threshold and 1,620 s margin for the 30-minute timeout. Later main CI evidence
for PR #37 through PR #41 is recorded under CI verification and refresh policy
below.

## CI verification and refresh policy

The workflow keeps unfiltered `on: push:` and `on: pull_request:` triggers with
no branch or path filters and no cancelling concurrency; its comment warns that
filters, `paths-ignore`, or `cancel-in-progress` concurrency can suppress the
merge-commit or ledger-commit push runs. The CI matrix is `os: [ubuntu-latest]`
only: `macos-26` was removed and the macOS job is deferred (F3). After every
merge, post-merge verification checks with `gh run view` and `gh run view
--log` that the merge commit and ledger commit each received a green push run
on `ubuntu-latest`, with `passed: leak audit (11 cases)` and no `skip: leak
audit` line, the PTY progress marker, and the active report consistency line
(318 probes at this writing; PR #37 runs before the PR #38 report refresh
logged 316 probes); a merge is not complete until both runs pass. Workflow
code cannot enforce this rule: repository code cannot force GitHub to create a
push run if the platform suppresses it, and the merge-commit run starts before
the ledger commit exists; no temporary-branch workaround is allowed. Fallback:
record a platform incident and do not accept; a maintainer may rerun only if a
run exists. The full PR #28 through PR #41 evidence, the `e7b2ea1f` ledger
macOS failure, and the architect acceptance recorded on 2026-12-21 are
historical records from the two-job matrix in `docs/hyperfine-parity-plan.md`
under CI verification and refresh policy. The accepted process rules remain
unfiltered `on: push:` and `on: pull_request:` triggers with no branch or path
filters and no cancelling concurrency; post-merge verification of merge and
ledger push runs on `ubuntu-latest` only; and manual pre-merge Linux x86_64
differential refresh with two full runs and provenance flags. The limits stay
recorded: workflow code cannot force GitHub to create push runs, the
merge-commit run cannot verify the later ledger run, and refresh remains
manual.

CI matrix change and timing: `.github/workflows/ci.yml` removes `macos-26` from
the matrix and the macOS compiler-install step and Darwin `sw_vers` branch,
keeping the single `test (ubuntu-latest)` job with the Linux
`gfortran python3 valgrind` install, `uname -a`, and `make clean && make build
&& make test`. Measured Linux job durations from PR #42 push runs:
`50938743131` for merge commit
`bd1a9a5e412e782607fce55dc9eb96e994c437c2` reported `test (ubuntu-latest)`
success in 125 s (`2026-12-22T00:49:36Z` to `00:51:41Z`), and `50938753681`
for ledger commit `9fb4e8996e65bf5271514e9968ad5af9fd65a90d` reported
`test (ubuntu-latest)` success in 126 s (`2026-12-22T00:49:40Z` to
`00:51:46Z`); those runs still ran the macOS job (199 s and 193 s). The Ubuntu
job duration range recorded for PR #37 through PR #41 is 106–131 s. Derived
expectation: each push and pull_request run removes one `test (macos-26)` job
of 193–199 s and keeps one `test (ubuntu-latest)` job at about 106–131 s with
no added steps, so total job time per run drops by about 193–199 s (roughly
60%) and run completion no longer waits on the macOS job or its zero-step
cancellations. The Ubuntu job remains far below the 1,440 s 80% threshold of
the 30-minute timeout. F3 restore condition: a macOS host with the pinned
reference built (hyperfine 2.0.0, commit
`c5161524980522320c7d3425e714cc0965a869a5`, Rust `1.99.1`) becomes available,
and the macOS CI job's zero-step cancellations and timing failures observed on
PRs #35, #37–#39, and #42 are resolved; then restore `macos-26` to the CI
matrix and run the differential probes.

### Recorded main CI evidence for PR #37 through PR #41

Historical evidence recorded while the CI matrix ran `ubuntu-latest` and
`macos-26`. All successful merge and ledger jobs report runner group
`GitHub Actions`; Ubuntu logs show `passed: leak audit (11 cases)` with no
`skip: leak audit` line, macOS logs show `skip: leak audit (valgrind not
installed)`, and both platforms log `ok: pty progress rendering, phases,
widths, and visibility` and `ok: differential report consistency` (316 probes
for PR #37; 318 probes for PR #38 through PR #41).

| PR / commit | Run | Attempt | Job | Conclusion | Duration | Observed UTC | Runner |
| --- | ---: | ---: | --- | --- | ---: | --- | --- |
| #37 merge `43c1b8055934412a33e2a78c62c1eeafed8933bb` | 50792679415 | 3 | `test (ubuntu-latest)` | success | 123 s | 2026-12-21 11:40:57–11:43:00 | `GitHub Actions 1000000474` |
| #37 merge `43c1b8055934412a33e2a78c62c1eeafed8933bb` | 50792679415 | 3 | `test (macos-26)` | success | 197 s | 2026-12-21 20:23:49–20:27:06 | `GitHub Actions 1000000501` |
| #37 ledger `e8100e84ee9bda066a3afbee5690b09539db2b4e` | 50792690605 | 1 | `test (ubuntu-latest)` | success | 121 s | 2026-12-21 11:41:11–11:43:12 | `GitHub Actions 1000000476` |
| #37 ledger `e8100e84ee9bda066a3afbee5690b09539db2b4e` | 50792690605 | 1 | `test (macos-26)` | success | 168 s | 2026-12-21 11:40:57–11:43:45 | `GitHub Actions 1000000477` |
| #38 merge `bb6207980dd09070e7a55aa1688901ce23c2aa20` | 50889901585 | 2 | `test (ubuntu-latest)` | success | 128 s | 2026-12-21 20:17:55–20:20:03 | `GitHub Actions 1000000495` (job from attempt 1) |
| #38 merge `bb6207980dd09070e7a55aa1688901ce23c2aa20` | 50889901585 | 2 | `test (macos-26)` | success | 216 s | 2026-12-21 20:35:14–20:38:50 | `GitHub Actions 1000000503` |
| #38 ledger `17570dce8b434ce00218f97a7d1a6dda9b86efe6` | 50889914758 | 1 | `test (ubuntu-latest)` | success | 130 s | 2026-12-21 20:17:58–20:20:08 | `GitHub Actions 1000000498` |
| #38 ledger `17570dce8b434ce00218f97a7d1a6dda9b86efe6` | 50889914758 | 1 | `test (macos-26)` | success | 184 s | 2026-12-21 20:17:54–20:20:58 | `GitHub Actions 1000000497` |
| #39 merge `a4c7a4ef9018a48c734d45f4d92a486419110a7c` | 50907266763 | 3 | `test (ubuntu-latest)` | success | 122 s | 2026-12-21 21:49:13–21:51:15 | `GitHub Actions 1000000511` (job from attempt 1) |
| #39 merge `a4c7a4ef9018a48c734d45f4d92a486419110a7c` | 50907266763 | 3 | `test (macos-26)` | success | 216 s | 2026-12-21 22:29:35–22:33:11 | `GitHub Actions 1000000527` |
| #39 ledger `690ab7310cea04aaf52dffe240bbde198d5d5b1b` | 50907282116 | 2 | `test (ubuntu-latest)` | success | 118 s | 2026-12-21 21:49:18–21:51:16 | `GitHub Actions 1000000513` (job from attempt 1) |
| #39 ledger `690ab7310cea04aaf52dffe240bbde198d5d5b1b` | 50907282116 | 2 | `test (macos-26)` | success | 205 s | 2026-12-21 22:14:26–22:17:51 | `GitHub Actions 1000000524` |
| #40 merge `1fae1c6f3c682c3aff10bfacf7e5b79500c1354f` | 50922466547 | 1 | `test (ubuntu-latest)` | success | 106 s | 2026-12-21 23:12:16–23:14:02 | `GitHub Actions 1000000540` |
| #40 merge `1fae1c6f3c682c3aff10bfacf7e5b79500c1354f` | 50922466547 | 1 | `test (macos-26)` | success | 190 s | 2026-12-21 23:17:13–23:20:23 | `GitHub Actions 1000000544` |
| #40 ledger `bdb974eddda4a5b39acdb2a2b8adc5f95513fb88` | 50922479521 | 1 | `test (ubuntu-latest)` | success | 131 s | 2026-12-21 23:12:22–23:14:33 | `GitHub Actions 1000000543` |
| #40 ledger `bdb974eddda4a5b39acdb2a2b8adc5f95513fb88` | 50922479521 | 1 | `test (macos-26)` | success | 203 s | 2026-12-21 23:12:17–23:15:40 | `GitHub Actions 1000000542` |
| #41 merge `1de1796fcca5b60c621e294a6ea8c48e3819c75e` | 50929371287 | 1 | `test (ubuntu-latest)` | success | 111 s | 2026-12-21 23:52:19–23:54:10 | `GitHub Actions 1000000556` |
| #41 merge `1de1796fcca5b60c621e294a6ea8c48e3819c75e` | 50929371287 | 1 | `test (macos-26)` | success | 165 s | 2026-12-21 23:52:15–23:55:00 | `GitHub Actions 1000000555` |
| #41 ledger `c4c9f03c94e1cebdd3489ee4344f97a069034d50` | 50929383092 | 1 | `test (ubuntu-latest)` | success | 109 s | 2026-12-21 23:52:24–23:54:13 | `GitHub Actions 1000000558` |
| #41 ledger `c4c9f03c94e1cebdd3489ee4344f97a069034d50` | 50929383092 | 1 | `test (macos-26)` | success | 148 s | 2026-12-22 00:02:21–00:04:49 | `GitHub Actions 1000000560` |

Cancelled prior attempts (all `test (macos-26)`, conclusion `cancelled`, zero
steps, no runner, run conclusion `failure`):

- PR #37 merge run `50792679415` attempts 1 and 2: 2026-12-21 11:40:49–11:55:51
  (902 s) and 11:57:46–12:12:48 (902 s).
- PR #38 merge run `50889901585` attempt 1: 2026-12-21 20:17:47–20:32:49
  (902 s).
- PR #39 merge run `50907266763` attempts 1 and 2: 2026-12-21
  21:49:06–22:04:08 (902 s) and 22:04:21–22:19:22 (901 s); ledger run
  `50907282116` attempt 1: 2026-12-21 21:49:11–22:04:13 (902 s).

PR #41 ledger run `50929383092` did not cancel: the `test (macos-26)` job
waited in the queue from run creation at 2026-12-21 23:52:16 until
2026-12-22 00:02:21 and then completed success in 148 s.

Decision accepted by the architect on 2026-12-21: no scheduled or
`workflow_dispatch` differential-refresh workflow is added.
Routine CI verifies consistency of the committed report; refresh remains a
manual pre-merge Linux x86_64 procedure owned by the architect/maintainer with
two full runs and the provenance flags. Reasons: the pinned reference build requires network
access to clone hyperfine at `c5161524980522320c7d3425e714cc0965a869a5` and
Rust `1.99.1` (`cargo +1.99.1 build --release --locked`; hyperfine 2.0 requires
Rust >= 1.97), the 318-probe run has shared-host timing and nondeterminism and
multi-minute cost, and a new workflow cannot be exercised before merge here.
Trigger: any CLI, report, export, parameter, probe, or reference-pin change.
Reproducer: the clone, pin checkout, build, and two bounded
`test/differential_hyperfine.py` runs with provenance flags and 0
nondeterministic probes recorded in `docs/hyperfine-parity-plan.md`; the
future automation path is a `workflow_dispatch`-only workflow with the pinned
reference build and artifact upload, outside PR jobs.

## Increment record: CI policy, test hardening, and cycle verification

This increment runs on branch `increment-9-ci-policy` from `main` at
`e7b2ea1f6ee5c013e826a9434dd375cb89692eba`. Changed files:
`.github/workflows/ci.yml` (comment only), `test/cli_tests.sh`,
`test/test_progress.f90`, `docs/compatibility.md`, `docs/output.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No `src/` change,
no new workflow file, `STATE.md` and existing `bench/` artifacts unchanged.

Flaky shell-export test: ledger push run `50738161830` on `macos-26` failed
`test/cli_tests.sh:980` with
`shell export wall out of range: 0.0 wall=2.252401113510132` for
`-S --runs 2 --export-json ... 'sleep 0.01 && true'`. Cause: the 50-shell
calibration mean can exceed the tiny measured wall on loaded macOS, and the
documented clamp `max(0, raw - calibration_mean)` legitimately yields `0.0`;
the test rejected `value <= 0`. Fix: `test/cli_tests.sh` uses
`sleep 0.05 && true` for the workload and expected JSON command string while
retaining the JSON schema, units, CPU-sum, memory positivity, summary equality,
upper-bound, and exit-code checks. Local Linux `make test` passed the repaired
test; the failed ledger run remains failed history, followed by the new-head
and final ledger runs on the corrected tree.

Progress display-width exception: progress display width strips ANSI escapes
and counts each UTF-8 scalar value as one column. ASCII and single-column
Unicode match the reference; East Asian wide characters (reference width 2)
and combining marks (reference width 0) can produce different wrapped-row
clear sequences on narrow terminals. Reproducer: 40-column stderr PTY with
`--style nocolor -r 1 -w 0 -n <26 CJK characters> 'sleep 0.25'` gives
four-row clears in the reference and three-row clears in hyperfart.
`test/test_progress.f90` pins the CJK scalar width of 1 and the three-row count
for the 26-CJK-character header plus the 48-column template at width 40; the
exception is recorded in `docs/compatibility.md`, `docs/output.md`, and
`docs/hyperfine-parity-plan.md` with owner implementation, trigger, and
revisit condition. No `src/` change.

PR #34 wording corrections remain in place (`parent-only CPU time (user and
kernel)` and JSON task-clock 1 ns/six decimals with perf text 0.01 ms), and
the historical `bench/shell-cpu-separation-linux-x86_64.*` files remain
byte-identical with their old wording noted as historical.

Local gates: `make clean && make build` exited 0 in 3 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`; `bin/hyperfart` is 406,568 bytes
with sha256 `b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5`.
`make test` exited 0 in 64 s with zero such lines, passed
`passed: progress rendering helpers`, `passed: leak audit (11 cases)`,
`ok: pty progress rendering, phases, widths, and visibility`,
`ok: differential report consistency: 316 probes (229 match, 83 diverge, 4
unavailable, 0 nondeterministic)`, the repaired shell-export test, and
`test_probe_definitions.py`. `verify_documentation.py` reported 6 files, 48
links, 38 anchors, 27 help options, 30 documented options, and 3 documented
exceptions. The differential report is byte-identical with sha256
`8e1f6900641a4aef48346bfd24fdbc89d496f39a04e413e9ab93801be3a5b0c9`; all
`bench/` artifacts are unchanged. `.github/workflows/ci.yml` parses with
Python `yaml.safe_load` (PyYAML 6.0.3); `actionlint` is absent on this host.

New-head CI results at implementation commit
`a372f4d4b0d796fd1dd047cc29365a31b1f834ad`: push run `50739282727` and
pull-request run `50739292825` both succeeded. Push run jobs:
`test (ubuntu-latest)` 115 s, `test (macos-26)` 191 s. Pull-request run jobs:
`test (ubuntu-latest)` 117 s, `test (macos-26)` 169 s. Logs contained Ubuntu
`passed: leak audit (11 cases)` with no skip line, macOS `skip: leak audit
(valgrind not installed)`, `ok: shell mode export JSON schema and adjusted
measurements` on both platforms, `ok: pty progress rendering, phases, widths,
and visibility`, and `ok: differential report consistency: 316 probes (229
match, 83 diverge, 4 unavailable, 0 nondeterministic)`. Documentation-commit CI
results and the final merge and ledger evidence are recorded under CI
verification and refresh policy.

## Increment record: diagnostic Error prefix color and mid-run resize parity

This increment ran on branch `increment-2-progress-parity` from `main` at
`e8100e84ee9bda066a3afbee5690b09539db2b4e`. Changed files: `src/cli.f90`,
`src/main.f90`, `test/differential_hyperfine.py`, `test/cli_tests.sh`,
`test/test_progress.f90`, `bench/differential-linux-x86_64.json`,
`docs/FINDINGS.md`, `docs/compatibility.md`, `docs/output.md`,
`docs/usage.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
`Makefile`, `.github/workflows/ci.yml`, `STATE.md`, `README.md`, and all other
`test/` and `bench/` files are byte-identical. The candidate before this
increment was 406,568 bytes with sha256
`b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5` (rebuilt from
`e8100e84ee9bda066a3afbee5690b09539db2b4e` in a temporary archive copy).

Reference provenance: `/tmp/hf-ref-impl/target/release/hyperfine` was
verified before use, not rebuilt: size 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`--version` `hyperfine 2.0.0`, and checkout commit
`c5161524980522320c7d3425e714cc0965a869a5`, matching the recorded values.

F8 measured comparison. With stderr captured to a pipe and no color
environment overrides, `--style full --metrics bogus true` (post-parse
validation failure, exit 1) produced:

- reference: `b"\x1b[31mError:\x1b[0m Unknown metric 'bogus'. Expected one of: time_wall_clock, time_cpu, time_user, time_system, memory_peak_resident, cpu_cycles, instructions, cache_references, cache_misses, branch_misses\n"`
- candidate before: `b"Error: Unknown metric 'bogus'. Expected one of: time_wall_clock, time_cpu, time_user, time_system, memory_peak_resident, cpu_cycles, instructions, cache_references, cache_misses, branch_misses\n"`
- candidate after: byte-identical to the reference.

`--style full -r 1 false` likewise produced the same
`\x1b[31mError:\x1b[0m Command 'false' terminated ...` bytes and exit 1 on both
binaries after the change. Direct comparison of 21 style and error-point cases
(validation, runtime failure, `full`/`color`/`basic`/`nocolor`/`none`/auto,
`CLICOLOR_FORCE`, `NO_COLOR`, and the reference's pre-style `EmptyRunsRange`
and `UnknownOutputPolicy` errors) produced identical stdout, stderr, and exit
status. The source change adds `diagnostic_color_ready` to `cli_options_t`,
sets it after output-policy validation so pre-style errors stay plain, resolves
diagnostic color from the existing `warning_colors_enabled` rule before
returning a post-clap validation error, and wraps the `Error:` prefix in
`src/main.f90` when enabled. The removed behavior is reproducible from the
temporary `e8100e84` build: its regression check failed the full validation and
runtime prefix cases with plain `Error:` bytes, while the new binary passes all
11 cases in `test/cli_tests.sh`.

F6 measured comparison. The new differential probe
`progress_resize_stderr_tty_w80_to_w40` attaches stderr to an 80-column PTY,
runs `--style nocolor -r 1 -w 0 'sleep 0.25'`, changes `TIOCSWINSZ` to 40
columns after the wide `Initial run:` frame arrives, and compares exit status
and normalized stderr. The progress normalizer infers each frame's drawn width
from its bar cell count (32 cells at 80 columns, 0 at 40 columns), validates
each raw clear against the previous frame's row count at that frame's width,
and requires kept frames at both widths. Both binaries exited 0 and produced
the same normalized stream:

1. `Benchmark 1: sleep 0.25` with `Initial run: <elapsed>`, a 32-cell `░` bar,
   and ETA placeholder, cleared with the two-row sequence `\x1b[1A` plus two
   clears.
2. `Benchmark 1: sleep 0.25` with `Initial run: <elapsed>` and no bar at width
   40, cleared with the three-row sequence `\x1b[2A` plus three clears.
3. `Benchmark 1: sleep 0.25` with `Current estimate: <est> ms` and no bar,
   cleared with the three-row sequence.

Ten reference and ten candidate repetitions were consistent. The candidate
already queries width for each draw and uses the previous frame's row count for
the next clear, so no `src/` change was needed for F6. A local standalone run
of the PTY progress block in `test/cli_tests.sh` took 10.63 s before adding the
resize case and 10.87 s after it (single run on this host; delta +0.24 s), and
the resize case adds one 0.25 s workload invocation plus one Python check. CI
duration change is expected to be about 0.3 s per platform; the recorded jobs
were about 127 s Ubuntu and 207 s macOS, far below the 1,440 s 80% threshold
and 1,620 s margin for the 30-minute timeout. `test/test_progress.f90` adds the
width-40 row-count assertion (3 rows for the header plus 48-column template)
without changing the pinned F7 display-width exception.

Differential refresh. After the probe and behavior changes, the full suite was
run twice to temporary reports with the recorded provenance flags:

```sh
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/differential-run1.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/differential-run2.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

Run 1 exited 0 in 66.75 s and run 2 exited 0 in 68.05 s. Both recorded 318
probes: 231 `match`, 83 `diverge`, 4 `unavailable`, 0 `nondeterministic`. The
per-probe statuses are identical between runs, with zero focused-field
differences. Compared with the previous committed 316-probe report (sha256
`8e1f6900641a4aef48346bfd24fdbc89d496f39a04e413e9ab93801be3a5b0c9`), all 316
existing statuses are unchanged, the nine existing progress probes still match,
and the two added probes `diagnostics_error_prefix_full` and
`progress_resize_stderr_tty_w80_to_w40` both match. The refreshed
`bench/differential-linux-x86_64.json` is 926,692 bytes with sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; its
candidate metadata records 406,576 bytes and sha256
`faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9`. The 83
divergences remain the documented groups: 37 identity substitution, 23 JSON
file-effect metadata identity, 21 retained console stdout lines, 1
standard-output JSON export, and 1 twelve-decimal parameter-scan exception.
The three recorded historical baseline hashes remain unchanged:
`bench/baseline-current-tree-linux-x86_64.json`
`c732130d0e9507cc2f7a51617cfe19093699b63b2eb679cd76d6f308e279c9fd`,
`bench/baseline-linux-x86_64.json`
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`, and
`bench/verification-baseline-linux-x86_64.json`
`ad5b7c94892c2a564331af69f05cd24fb4e076d9cb15f28e69070c45c8da38a6`.

Local gates: `make clean && make build && make test` exited 0 in 70.27 s on
Linux x86_64 (`Linux 7.3.8-378.current x86_64 GNU/Linux`) with GNU Fortran and
gcc 15.2.1 20260604, GNU Make 4.4.1, and Python 3.14.11; the combined log had
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`. The resulting
`bin/hyperfart` is 406,576 bytes with sha256
`faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9`; `ldd`
reports the same libraries as the baseline (libgfortran, libm, libgcc_s, libc,
and the dynamic loader) with no new dependency. The gate passed all unit tests,
`passed: progress rendering helpers`, the 11-case leak audit,
`ok: pty progress rendering, phases, widths, and visibility`, the diagnostic
prefix and resize checks, `python3 test/verify_documentation.py` with 7 files,
58 links, 44 anchors; 27 help options, 30 documented options, 3 documented
exceptions; and `differential report consistency: 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic)`, plus
`python3 test/test_probe_definitions.py`. A repeat `make clean && make build
&& make test` after this documentation update exited 0 in 67.81 s with zero
warning/error lines, the same binary size and sha256, and the same verification
lines.

Instrument and timing limits: the resize probe's trigger is the arrival of the
wide `Initial run:` frame in the parent read loop; the 0.25 s workload leaves
multiple 80 ms ticks for a width-40 frame, and 50 repeated local prototype runs
per binary plus 10 differential-harness repeats per binary were consistent on
this host. The pre-increment 80ms tick schedule and live ETA, elapsed, and
estimate values remain normalized, so frame count and timing are not compared.
The differential cross-binary comparison remains in the manual Linux harness;
CI exercises the candidate-side resize normalization and clear-width check
only.

Post-merge baseline CI status rechecked on 2026-12-21: push run `50792690605`
for `e8100e84ee9bda066a3afbee5690b09539db2b4e` succeeded with
`test (ubuntu-latest)` 121 s and `test (macos-26)` 168 s. Push run
`50792679415` for `43c1b8055934412a33e2a78c62c1eeafed8933bb` completed as
`failure` on attempt 1: `test (ubuntu-latest)` succeeded in 123 s; job
`test (macos-26)` (job id `156746607595`) completed as `cancelled` with zero
steps after remaining queued from `2026-12-21T11:40:49Z` to `11:55:51Z`.
`gh run rerun 50792679415 --failed` created attempt 2 with only the macOS job
requeued (job id `156755960543`, status queued, no runner, zero steps); after
bounded polling from `2026-12-21T11:57:46Z` to `12:07:35Z` the rerun remained
queued with conclusion unset, so the merge commit's final green result was
pending at that check. A later check on 2026-12-21 recorded attempt 3
`success`; see the increment record below.

## Increment record: findings decisions, platform scope, and CI policy

This increment ran on branch `increment-3-findings-decisions` from `main` at
`17570dce8b434ce00218f97a7d1a6dda9b86efe6`. Changed files: `docs/FINDINGS.md`,
`docs/compatibility.md`, `docs/output.md`, `docs/usage.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. `README.md`,
`src/`, `test/`, `bench/`, `Makefile`, `.github/`, and `STATE.md` are
byte-identical. No probe, source, test, or behavior changed.

### Host and platform re-verification

The host is `Linux 7.3.8-378.current x86_64` with GNU Fortran (Solus) 15.2.1
20260604, gcc (Solus) 15.2.1 20260604, GNU Make 4.4.1, Python 3.14.11, and
`/proc/sys/kernel/perf_event_paranoid` equal to `2`.

- F3 macOS reference parity: `uname -srm` returned
  `Linux 7.3.8-378.current x86_64`; `git -C /tmp/hf-ref-impl rev-parse HEAD`
  returned `c5161524980522320c7d3425e714cc0965a869a5` with empty
  `git -C /tmp/hf-ref-impl status --porcelain`; `file` reported both
  `/tmp/hf-ref-impl/target/release/hyperfine` and
  `/tmp/hf-ref-audit/target/release/hyperfine` as Linux x86-64 ELF pie
executables; a bounded `find /tmp -maxdepth 4 -type f -name hyperfine` found
  those two paths only. No macOS host or macOS reference binary is present, so
  F3 remains open as an unprobed environment exception with owner,
  reproducer, and trigger.
- F4 permission-denied counters: `/proc/sys/kernel/perf_event_paranoid` reads
  `2` and was not changed. `id` reported `uid=1000(hakim) gid=1000(hakim)
  groups=1000(hakim),65534(nobody)`; no restricted account was used. A bounded
  direct run `./bin/hyperfart --style none --metrics all --runs 1 --export-csv
  /tmp/hf-inc3/counters.csv true` exited 0 and emitted CSV headers for all
  five counters (`cpu_cycles`, `instructions`, `cache_references`,
  `cache_misses`, `branch_misses`) alongside the five base metrics. Counter
  access is available on this host; no permission-denied result is claimed,
  and F4 remains open as an unprobed environment exception with owner,
  reproducer, and trigger.
- F5 Windows: the architect decision recorded on 2026-12-21 keeps Windows
  support out of scope; F5 remains an open platform exception with owner,
  implementation for Windows support and environment for probing, reproducer,
  and trigger. No Windows parity is claimed.

### F7 progress display-width decision

Decision: path (b), retain the documented progress display-width exception and
the pinned test; do not implement Unicode display-column width in this
increment. The candidate `src/progress.f90:146-178` `progress_display_width`
strips ANSI CSI sequences and UTF-8 continuation bytes and counts each
remaining UTF-8 scalar value as one column. The reference uses hyperfine
`src/output/progress_bar.rs` (`DEFAULT_TEMPLATE`, `INITIAL_TEMPLATE`,
`style_with_template`, `set_benchmark_header`, and `get_progress_bar`) with
`Cargo.lock` pinning `indicatif 0.17.4`, `console 0.15.11`, and
`unicode-width 0.2.2`. `indicatif` also pins a direct `unicode-width 0.1.14`
dependency and its default features enable `unicode-width` and
`console/unicode-width`. `indicatif-0.17.4/src/style.rs:41-49` defines
`measure` with `unicode_width::UnicodeWidthStr::width`;
`src/style.rs:407-445` `WideElement::expand` and `:681-722`
`PaddedStringDisplay` use `console::measure_text_width`;
`src/draw_target.rs:503-518` computes wrapped-row counts with
`console::measure_text_width`. `console-0.15.11/src/utils.rs:73-75`
`measure_text_width` strips ANSI codes and calls `str_width`, and `:709-723`
`str_width` calls `unicode_width::UnicodeWidthStr::width`.
`unicode-width-0.2.2/src/lib.rs:56-122` defines Unicode 16 East Asian
wide/fullwidth, combining and zero-width, emoji ZWJ/modifier/presentation, and
script-ligature rules; `src/tables.rs` is 22,869 lines and 1,563,226 bytes.

The direct comparison used a Python PTY harness with stderr attached to a
40-column slave pseudo-terminal (`TIOCSWINSZ` 24x40), stdout on `/dev/null`,
`TERM=xterm-256color`, `LANG=C.UTF-8`, and inherited `PATH` and `HOME`. For
each case the argv was `<binary> --style nocolor -r 1 -w 0 -n <name> 'sleep
0.25'` with `<binary>` set to `/tmp/hf-ref-impl/target/release/hyperfine` or
`./bin/hyperfart`. The harness command was `python3 /tmp/hf-inc3/pty_probe.py
<binary>`; `/tmp/hf-inc3/pty_repeat.py <binary>` repeated each case three
times. The three cases were 26 copies of U+4E2D `中`, 25 copies of `a` paired
with U+0301 COMBINING ACUTE ACCENT (`a\u0301` repeated 25 times, 50 scalars),
and five copies of the family emoji sequence U+1F468 U+200D U+1F469 U+200D
U+1F467 U+200D U+1F466 (seven scalars per sequence). All 18 runs across the
three cases, two binaries, and three repetitions exited 0. Clear sequence
forms are recorded as cursor-up count and clear-line count:

| Case | Reference clear sequences per run | Hyperfart clear sequences per run |
| --- | --- | --- |
| 26 CJK characters | 6 x (3A/4 clears) plus 2 x (1A/2 clears) | 7 x (2A/3 clears) plus 1 x (1A/2 clears) |
| 25 combining-mark pairs | 6 x (2A/3 clears) plus 2 x (1A/2 clears) | 7 x (3A/4 clears) plus 1 x (1A/2 clears) |
| five family-ZWJ sequences | 6 x (2A/3 clears) plus 2 x (1A/2 clears) | 7 x (3A/4 clears) plus 1 x (1A/2 clears) |

Three repetitions per binary and case produced identical sequence counts. The
six-against-seven wide-row frame count difference follows spinner tick timing;
the frame counts are normalized in the progress probes. The wrapped-row clear
counts are stable: 3A/4 clears is a four-row clear, 2A/3 clears is a three-row
clear, and 1A/2 clears is the two-row headerless width-40 frame emitted by both
binaries. The documented 26-CJK reproducer therefore remains reference four-row
clears against hyperfart three-row clears, combining marks swap to reference
three-row clears against hyperfart four-row clears, and the ZWJ sequence gives
reference three-row clears against hyperfart four-row clears.

Rationale: exact parity requires porting the `unicode-width 0.2.2` generated
width tables and its sequence rules, including emoji ZWJ, modifier, and
presentation sequences and script-specific ligatures. That is substantially
larger than a compact range table. Partial support for wide and combining
characters would still diverge on sequence cases and would replace a
documented, bounded exception with a narrower exception. The observable
difference is limited to wrapped-row clear sequences for narrow terminals when
command names or progress messages contain wide or combining characters;
ASCII and single-column progress behavior matches. The stripped `-Os` binary
size goal and the absence of a new build or runtime dependency also support
retaining the exception. `test/test_progress.f90` and `src/progress.f90` are
unchanged; the test pins the CJK scalar width 1 and the three-row count. F7
remains open with owner implementation, the recorded reproducer, trigger
East Asian wide or combining characters in command display names or progress
messages on a narrow terminal, and revisit condition Unicode display-column
width support.

### F9 CI decision and observed push runs

F9 is closed by the architect decision recorded on 2026-12-21 accepting the
current process rules: unfiltered `on: push:` and `on: pull_request:` triggers
with no branch or path filters and no cancelling concurrency; post-merge
verification of merge and ledger push runs on `ubuntu-latest` and `macos-26`;
and manual pre-merge Linux x86_64 differential refresh with two full runs and
the provenance flags recorded under CI verification and refresh policy in
`docs/hyperfine-parity-plan.md`. The repository and platform limits remain
recorded: workflow code cannot force GitHub to create push runs, the
merge-commit run cannot verify the later ledger run, and refresh remains
manual.

The four main push runs were checked with `gh run view <id> --json ...`, `gh
api repos/{owner}/{repo}/actions/runs/<id>/jobs`, and `gh run view <id> --log`
using a temporary `XDG_CACHE_HOME` under `/tmp/hf-inc3-cache`. All four current
results are `success` on both job names, runner group `GitHub Actions`:

| PR / commit | Run | Attempt | Conclusion | Job | Duration | Runner |
| --- | ---: | ---: | --- | --- | ---: | --- |
| #37 merge `43c1b8055934412a33e2a78c62c1eeafed8933bb` | 50792679415 | 3 | success | `test (ubuntu-latest)` | 123 s (11:40:57Z to 11:43:00Z) | `GitHub Actions 1000000474` |
| #37 merge `43c1b8055934412a33e2a78c62c1eeafed8933bb` | 50792679415 | 3 | success | `test (macos-26)` | 197 s (20:23:49Z to 20:27:06Z) | `GitHub Actions 1000000501` |
| #37 ledger `e8100e84ee9bda066a3afbee5690b09539db2b4e` | 50792690605 | 1 | success | `test (ubuntu-latest)` | 121 s | `GitHub Actions 1000000476` |
| #37 ledger `e8100e84ee9bda066a3afbee5690b09539db2b4e` | 50792690605 | 1 | success | `test (macos-26)` | 168 s | `GitHub Actions 1000000477` |
| #38 merge `bb6207980dd09070e7a55aa1688901ce23c2aa20` | 50889901585 | 2 | success | `test (ubuntu-latest)` | 128 s (20:17:55Z to 20:20:03Z, job from attempt 1) | `GitHub Actions 1000000495` |
| #38 merge `bb6207980dd09070e7a55aa1688901ce23c2aa20` | 50889901585 | 2 | success | `test (macos-26)` | 216 s (20:35:14Z to 20:38:50Z) | `GitHub Actions 1000000503` |
| #38 ledger `17570dce8b434ce00218f97a7d1a6dda9b86efe6` | 50889914758 | 1 | success | `test (ubuntu-latest)` | 130 s (20:17:58Z to 20:20:08Z) | `GitHub Actions 1000000498` |
| #38 ledger `17570dce8b434ce00218f97a7d1a6dda9b86efe6` | 50889914758 | 1 | success | `test (macos-26)` | 184 s (20:17:54Z to 20:20:58Z) | `GitHub Actions 1000000497` |

PR #37 merge run attempt 1 had `failure` with Ubuntu success 123 s and macOS
cancelled with zero steps; attempt 2 was queued at the increment 3 check and
later recorded `failure` with the macOS job cancelled with zero steps from
`11:57:46Z` to `12:12:48Z`; attempt 3 recorded `success`. PR #38 merge run attempt 1 was
`failure` with Ubuntu success 128 s and macOS cancelled with zero steps from
`20:17:47Z` to `20:32:49Z`; attempt 2 was already `success` when checked in
this increment, so no new `gh run rerun --failed` was issued. Logs for all four
current runs show Ubuntu `passed: leak audit (11 cases)` with no skip line,
macOS `skip: leak audit (valgrind not installed)`, `ok: pty progress
rendering, phases, widths, and visibility`, and `ok: differential report
consistency`: 316 probes for PR #37 merge and ledger runs and 318 probes for
PR #38 merge and ledger runs. Expected CI time change from this increment is
0 s because it changes documentation only.

### Documentation, gates, and unchanged artifacts

Before the documentation update, `python3 test/verify_documentation.py
./bin/hyperfart` reported 7 files, 58 links, and 44 anchors; 27 help options,
30 documented options, and 3 documented exceptions; and 318 probes (231 match,
83 diverge, 4 unavailable, 0 nondeterministic). After the update it reported 7
files, 59 links, and 45 anchors; the same 27 help options, 30 documented
options, and 3 documented exceptions; and the same 318 probes.
`python3 test/test_probe_definitions.py` passed. `make clean && make build &&
make test` exited 0 in 67.66 s on this host with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`; `bin/hyperfart` is 406,576 bytes with
sha256 `faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9`.
`bench/differential-linux-x86_64.json` remains 926,692 bytes with sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`;
`bench/baseline-current-tree-linux-x86_64.json` remains
`c732130d0e9507cc2f7a51617cfe19093699b63b2eb679cd76d6f308e279c9fd`,
`bench/baseline-linux-x86_64.json` remains
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`, and
`bench/verification-baseline-linux-x86_64.json` remains
`ad5b7c94892c2a564331af69f05cd24fb4e076d9cb15f28e69070c45c8da38a6`; all other
`bench/` artifacts are byte-identical by hash. A final-tree repeat
`make clean && make build && make test` after the documentation update exited 0
in 68.49 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the same
`bin/hyperfart` size and sha256, and the same verification counts.
`passed: progress rendering helpers`, `passed: leak audit (11 cases)` with no
skip line, and `ok: pty progress rendering, phases, widths, and visibility`
appeared in the gate log.

F9 is closed in `docs/FINDINGS.md`; F10 remains open because `STATE.md` still
records `Decisions: None` and `Open findings: None` and is not edited by the
documentation updates. F3, F4, and F5 remain open with owner, reproducer, and
trigger; F7 remains open with the path (b) decision recorded.

## Format-shortest-decimal precision-loop redesign

This change runs on branch `increment-4-format-shortest-decimal` from `main`
at `690ab7310cea04aaf52dffe240bbde198d5d5b1b`. The changed files are
`src/export.f90`, `test/test_export.f90`, `test/cli_tests.sh`,
`docs/FINDINGS.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`,
and the new machine-readable record
`bench/performance-profile-format-shortest-decimal-linux-x86_64.json` (sha256
`55daddbf6651157bbb85e680d422170f9f9a7983593bcf680da893bdd4a3cc86`).
`STATE.md`, `.github/`, `Makefile`, probe definitions, and all existing
historical `bench/` artifacts are unchanged.

### Implementation and monotonicity verification

`src/export.f90:format_shortest_decimal` previously scanned `p = 1..17`
linearly, performed one formatted `write` plus list-directed `read` per
precision, and built trimmed, mantissa, digit, exponent, integer, fractional,
and sign strings with repeated dynamic allocation. The new implementation
keeps the same `ES40.pE3` descriptors, `read(..., iostat=...)`, and
`same_real` round-trip predicate, and keeps the same output construction rules
for zero, negative zero, subnormal, maximum double, sign, exponent, trailing
zeros, `.0` on JSON integrals, and CSV no-exponent notation.

The precision search is:

- test precision 1 first and return it when it round-trips;
- otherwise binary-search precisions 2..15;
- when 1..15 all fail, test precision 16 and then precision 17;
- when the selected precision is above 2 and at most 15 and its lower boundary
  was not already probed false, probe `selected - 1` and, if that round-trips,
  run the original linear `p = 1..17` scan and take its first passing
  precision.

A written monotonicity argument is not unconditional. For a finite positive
binary64 value, if the p-digit rounded decimal lies in the value's binary64
rounding interval, the next finer decimal has a smaller rounding error because
the p-digit decimal is also on the p+1-digit decimal grid. On the monotone
side, the asymptotic decimal step at precision 16 is comparable to the
binary64 ulp, and at a power of two the binary64 rounding interval is asymmetric
(two ulps above against one ulp below), so precision 15 can round-trip while
precision 16 rounds to the narrower lower side and fails; precision 17 then
succeeds. Precision 1..15 are monotone because the next decimal step exceeds
the interval width; precision 16 is isolated; precision 17 round-trips for
finite binary64 values. The implementation therefore keeps precision 16 and 17
out of the binary-search midpoints and adds the lower-bound guard and linear
fallback for exactness if a boundary check fails.

Edge verification used 1,039,954 positive finite values: the explicit edge
list (negative zero, smallest subnormal, maximum double, powers of ten,
`9.6`, `9.999999999999998`, `0.9999999999999999`, `0.5`, and the
nonmonotone power `2^-645`), every power of two exponent with +/-200 ulp
neighbours, and 200,000 random bit patterns. Comparing the new selection and
formatted text against the linear scan recorded 0 selected-precision or
formatted-text mismatches and 9 nonmonotone predicate observations, all at
precision 16 false after precision 13, 14, or 15 succeeded; precision 17
succeeded in every case. The edge values cover powers of ten, values where
p-digit rounding crosses a decimal exponent (`9.6` at precision 1 and
`9.999999999999998` at precision 15), shortest precisions 1, 2, 15, 16, and
17, negative zero, smallest subnormal, and maximum double.

The remainder of the function uses fixed `character(len=64)` write/read
buffers, first/last nonblank indexing instead of `trim(adjustl(...))`
allocations per probe, a fixed digit buffer instead of digit concatenation,
and direct construction into a 400-byte output buffer before one exact-length
assignment to the returned allocatable string.

### Host, binaries, and commands

Measurements ran on `Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9
9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB, and
`perf_event_paranoid = 2`. Tools were GNU Fortran and GCC 15.2.1 20260604,
GNU Make 4.4.1, Python 3.14.11, GNU strip 2.47.0, valgrind 3.28.1, and perf
7.3.9. Load average was 0.37/1.03/1.00 at capture, 0.54/1.04/1.01 before and
after the perf samples, 0.54/1.04/1.01 to 0.58/1.04/1.01 around paired timing,
and 0.58/1.04/1.01 around end-to-end timing. Production builds used
`make clean && make build` with `FFLAGS = -std=f2023 -Wall -Wextra -I src -Os`
and `PRODUCTION_LDFLAGS = -Wl,-s`. The baseline production binary at
`690ab7310cea04aaf52dffe240bbde198d5d5b1b` was 406,576 bytes, sha256
`faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9`. The
candidate production binary is 406,576 bytes, sha256
`d1dc765e29ce77cab23ecba05e4cfe2309eb857c74fa7d77bcb868689dff80c3`, built
by `make clean && make build` in 3.86 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`. The stripped binary size change is 0 bytes.
Attribution used the `-g -Os` no-strip debug build with
`FFLAGS='-std=f2023 -Wall -Wextra -I src -g -Os'`, `CFLAGS='-g -Os'`, and
`PRODUCTION_LDFLAGS=`: baseline debug 711,736 bytes, sha256
`cd6c44b92ba564859e751fbce540e96db9373f1d20eea8f89c0e9fb845c44fdc`;
candidate debug 710,824 bytes, sha256
`d45e68444b37f77ee47cfa2a794774bb9e1c6a23527340e6829f8a3c074b0f66`.

The measured workloads used placeholder paths `<tmp>` for fresh temporary
outputs:

```sh
<binary> -P n 1 5 --runs 1 --style none --export-csv <tmp>/e.csv true
<binary> --debug-mode -P n 1 5 --runs 1 --style none --export-csv <tmp>/e.csv 'sleep 0.12345678901234567'
<binary> --debug-mode --runs 10 --style none --export-json <tmp>/e.json --export-csv <tmp>/e.csv --export-markdown <tmp>/e.md --export-asciidoc <tmp>/e.adoc --export-orgmode <tmp>/e.org 'sleep 0.001'
valgrind --tool=callgrind --callgrind-out-file=<out> <debug-binary> <workload>
LC_ALL=C perf stat --no-inherit -x, -e task-clock:u,cycles:u,instructions:u -- <binary> <workload>
taskset -c 2 perf stat --no-inherit -x, -e task-clock:u,cycles:u,instructions:u -- <binary> <workload>
```

The temporary measurement driver ran these commands and wrote the artifact;
the driver was removed after the run. The artifact records host and load
snapshots, tool paths and versions, build flags, binary hashes and sizes,
workload arguments with placeholder paths, every callgrind and perf sample,
paired-difference statistics, end-to-end samples, export parity, the
monotonicity verification, differential results, and instrument limits.

### Callgrind attribution

Callgrind parent instruction (`Ir`) totals and `format_shortest_decimal`
attribution from five alternating runs per workload (mean ± sample SD
[minimum, maximum]; deterministic workloads have zero sample SD):

| Workload | Total Ir before | Total Ir after | Change | `format_shortest_decimal` inclusive before (share) | Inclusive after (share) | Self before -> after |
|---|---:|---:|---:|---:|---:|---:|
| `scan_real5` | 18,778,986.2 ± 228,352.6 [18,538,710, 19,065,990] | 9,928,872.2 ± 232,522.8 [9,803,354, 10,343,765] | -47.13% | 17,841,969.6 ± 219,921.8 (95.01%) | 8,992,949.2 ± 230,233.6 (90.57%) | 280,086.4 ± 2,972.6 -> 75,340.8 ± 327.9 |
| `scan_dbg_precise5` | 13,760,107 [13,760,107, 13,760,107] | 6,686,195 [6,686,195, 6,686,195] | -51.41% | 12,911,035 (93.83%) | 5,833,353 (87.24%) | 198,252 -> 45,000 |
| `exports_dbg10` | 1,951,421 [1,951,421, 1,951,421] | 1,454,572 [1,454,572, 1,454,572] | -25.46% | 1,044,284 (53.51%) | 547,429 (37.64%) | 24,259 -> 11,984 |

The remaining `format_shortest_decimal` cost is the bounded set of formatted
write/read round-trip probes and output construction; the total parent
instruction reduction exceeds sample variance on all three workloads.

### Perf parent-only counters

`LC_ALL=C perf stat --no-inherit -x,
-e task-clock:u,cycles:u,instructions:u` with 10 alternating samples per
workload, no CPU pinning, inherited environment. Task-clock values are
milliseconds; values are mean ± sample SD [median; min, max].

| Workload | Metric | Before | After | Change |
|---|---|---:|---:|---:|
| `scan_real5` | task-clock (ms) | 1.730 ± 0.124 [1.695; 1.60, 2.03] | 1.284 ± 0.082 [1.250; 1.21, 1.43] | -25.78% |
| `scan_real5` | cycles | 6,617,225.2 ± 214,337.9 [6,595,504; 6,292,596, 6,957,721] | 4,164,603.2 ± 77,120.3 [4,153,616.5; 4,077,095, 4,344,059] | -37.06% |
| `scan_real5` | instructions | 17,389,293.6 ± 641,540.9 [17,734,317.5; 16,351,324, 17,958,247] | 9,976,495.9 ± 81,030.7 [9,970,955.5; 9,873,522, 10,097,025] | -42.63% |
| `scan_dbg_precise5` | task-clock (ms) | 1.244 ± 0.085 [1.200; 1.17, 1.41] | 0.796 ± 0.038 [0.795; 0.75, 0.89] | -36.01% |
| `scan_dbg_precise5` | cycles | 4,843,554.8 ± 96,383.7 [4,859,158.5; 4,733,139, 5,052,962] | 2,649,773.0 ± 57,290.4 [2,653,265.5; 2,564,380, 2,767,096] | -45.29% |
| `scan_dbg_precise5` | instructions | 13,053,406.1 ± 568.8 [13,053,226.5; 13,053,224, 13,055,025] | 6,366,554.1 ± 4.977 [6,366,552.5; 6,366,551, 6,366,568] | -51.23% |
| `exports_dbg10` | task-clock (ms) | 0.588 ± 0.043 [0.570; 0.54, 0.67] | 0.509 ± 0.047 [0.485; 0.48, 0.63] | -13.44% |
| `exports_dbg10` | cycles | 1,257,086.7 ± 82,469.8 [1,289,922; 1,152,552, 1,391,702] | 1,032,322.2 ± 51,686.7 [1,001,983; 985,313, 1,095,753] | -17.88% |
| `exports_dbg10` | instructions | 1,832,022.9 ± 96.8 [1,831,990; 1,831,978, 1,832,295] | 1,364,236.0 ± 37.8 [1,364,214.5; 1,364,213, 1,364,312] | -25.53% |

### Paired pinned timing

Paired pinned timing used `taskset -c 2 perf stat --no-inherit -x,
-e task-clock:u,cycles:u,instructions:u` with 60 alternating
baseline/candidate pairs per workload; odd pairs reverse the order. The paired
difference is baseline minus candidate, so positive values are reductions.
Paired SD, SE, and t are computed from the 60 differences.

| Workload | Counter | Before mean ± SD | After mean ± SD | Paired difference | Paired SD | SE | t | Change |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `scan_real5` | task-clock (ms) | 1.700 ± 0.051 | 1.219 ± 0.038 | 0.4812 | 0.0631 | 0.0081 | 59.08 | 28.30% |
| `scan_real5` | cycles | 6,722,049.7 ± 161,730.0 | 4,155,928.5 ± 71,874.2 | 2,566,121.2 | 173,269.0 | 22,368.9 | 114.72 | 38.17% |
| `scan_real5` | instructions | 17,513,190.3 ± 487,773.3 | 9,933,392.7 ± 215,000.7 | 7,579,797.7 | 520,164.5 | 67,152.9 | 112.87 | 43.28% |
| `scan_dbg_precise5` | task-clock (ms) | 1.146 ± 0.010 | 0.732 ± 0.007 | 0.4147 | 0.0114 | 0.0015 | 281.28 | 36.18% |
| `scan_dbg_precise5` | cycles | 4,753,989.0 ± 16,791.9 | 2,548,246.8 ± 12,804.2 | 2,205,742.2 | 20,742.4 | 2,677.8 | 823.70 | 46.40% |
| `scan_dbg_precise5` | instructions | 13,053,413.3 ± 1,203.2 | 6,366,578.3 ± 132.7 | 6,686,835.0 | 1,214.4 | 156.8 | 42,652.54 | 51.23% |
| `exports_dbg10` | task-clock (ms) | 0.482 ± 0.036 | 0.453 ± 0.035 | 0.0287 | 0.0505 | 0.0065 | 4.39 | 5.95% |
| `exports_dbg10` | cycles | 1,156,952.6 ± 4,696.3 | 1,014,405.3 ± 184,344.5 | 142,547.3 | 183,544.7 | 23,695.5 | 6.02 | 12.32% |
| `exports_dbg10` | instructions | 1,831,995.9 ± 50.4 | 1,364,227.8 ± 29.2 | 467,768.1 | 59.9 | 7.7 | 60,443.71 | 25.53% |

The paired instruction and cycle reductions are resolved by the perf counter
instrument; the paired task-clock reduction on `exports_dbg10` is smaller
(t = 4.39, 5.95%) because most export wall time remains spawn/exec/wait and
export I/O overhead. The paired task-clock samples include scheduler and
syscall time and are not a pure instruction-to-wall conversion.

### End-to-end timing

End-to-end samples used `os.posix_spawn` plus `os.wait4`, Python
`time.monotonic_ns` wall time, and `ru_utime + ru_stime` CPU time, with 50
alternating baseline/candidate samples per workload. Direct-mode
`scan_real5` includes the child `true` execution; debug export workloads
launch no child but include spawn/exec/wait overhead.

| Workload | Counter | Before mean ± SD (s) | After mean ± SD (s) | Change |
|---|---|---:|---:|---:|
| `scan_real5` | wall | 0.002587 ± 0.000311 | 0.002075 ± 0.000101 | -19.81% |
| `scan_real5` | CPU | 0.002501 ± 0.000166 | 0.002026 ± 0.000100 | -19.00% |
| `scan_dbg_precise5` | wall | 0.001186 ± 0.000082 | 0.000782 ± 0.000054 | -34.10% |
| `scan_dbg_precise5` | CPU | 0.001128 ± 0.000080 | 0.000722 ± 0.000047 | -35.98% |
| `exports_dbg10` | wall | 0.000511 ± 0.000033 | 0.000490 ± 0.000052 | -4.06% |
| `exports_dbg10` | CPU | 0.000458 ± 0.000030 | 0.000432 ± 0.000041 | -5.66% |

### Export parity, tests, and differential comparison

Baseline and candidate binaries were compared on deterministic workloads:
five exports for `--debug-mode --runs 10 --style none 'sleep 0.001'`, five
exports for `--debug-mode -P n 1 5 --runs 1 --style none 'sleep
0.12345678901234567'`, five exports for the 12-decimal parameter scan
`--debug-mode -P d 0.123456789012 0.123456789013 -D 0.000000000001 --runs 1
--style none 'sleep {d}'`, five exports for `--debug-mode --runs 1 --style
none 'sleep -0.0'`, negative-zero CSV, and debug one- and two-command console
reports for `--debug-mode --runs 50 --style full 'sleep 0.001'` and
`... 'sleep 0.001' 'sleep 0.002'`. All 29 non-JSON files matched byte for
byte; all 4 JSON files matched after normalizing only the top-level
`start_time` value. The 12-decimal parameter scan retained exit status 0 and
its documented `diverge` compatibility exception in the differential report.

New exact tests were added in `test/test_export.f90` and
`test/cli_tests.sh`. They pin JSON and CSV round-trip notation and exact
Markdown, AsciiDoc, and org-mode output for negative zero, smallest subnormal,
maximum double, powers of ten, `9.6` and `9.999999999999998` exponent-crossing
rounding, `2^-645` nonmonotone power-of-two precision 15, `0.5` precision 1,
`9.6` precision 2, `9.999999999999998` precision 16, maximum double precision
17, and the 12-decimal parameter scan across all five formats. Existing tests
were not weakened. Because observable output is required to remain identical,
the new tests also pass against the baseline binary's pinned expected bytes;
the recorded old/new comparison is the byte-equality evidence.

Two full differential runs to temporary reports used the recorded provenance
flags:

```sh
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/hf-f1-diff-run1.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

The second run used `/tmp/hf-f1-diff-run2.json`. Run 1 exited 0 in 66.68 s
with sha256 `1676c168dbac7eec5515cf41bbe00a7ac366045777d00e3cf3ac712c60d7ef13`;
run 2 exited 0 in 66.62 s with sha256
`830249275b613a773a637c48f0b3ba999e1cd65a7ca52694f75c054ee06238bf`. Both
recorded 318 probes: 231 `match`, 83 `diverge`, 4 `unavailable`, 0
`nondeterministic`. Per-probe statuses, candidate `effects`, and candidate
`effect_numeric_formats` had 0 differences from
`bench/differential-linux-x86_64.json`; `param_scan_decimal_12_places` stayed
`diverge`. The committed report remained byte-identical at 926,692 bytes,
sha256 `8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`;
probe definitions were unchanged (sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`); the
temporary reports were removed after comparison.

### Local gates and limits

Baseline gates on the starting tree (`690ab7310cea04aaf52dffe240bbde198d5d5b1b`)
exited 0: `make clean && make build` in 3.95 s and `make test` in 66.03 s,
both with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, and
`bin/hyperfart` was 406,576 bytes, sha256
`faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9`.
Candidate gates before the documentation update exited 0: `make clean && make
build` in 3.87 s and `make test` in 64.61 s, zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `bin/hyperfart` 406,576 bytes, sha256
`d1dc765e29ce77cab23ecba05e4cfe2309eb857c74fa7d77bcb868689dff80c3`;
`verify_documentation.py` reported 7 files, 59 links, 45 anchors; 27 help
options, 30 documented options, 3 documented exceptions; and 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic); `test_probe_definitions.py`
passed. The final-tree `make clean && make build && make test` after the
documentation update exited 0 in 68.64 s (build 3.89 s, test 64.74 s) with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the same `bin/hyperfart` size
and sha256, `passed: leak audit (11 cases)` with no skip line, and the same
verification counts: 7 files, 59 links, 45 anchors; 27 help options, 30
documented options, 3 documented exceptions; 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic); `test_probe_definitions.py`
passed.

Instrument limits: perf `--no-inherit` reports parent user-space counters only,
excludes child CPU, and quantizes task-clock to 0.01 ms; perf call graphs are
unavailable on this host under `perf_event_paranoid = 2`. Callgrind measures
parent instructions after VEX IR on the debug build, cannot see child
execution, distorts syscalls and wall time, and spawn-path totals vary with the
randomized `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` length; five alternating
runs are reported. End-to-end wall time includes spawn/exec/wait and child
execution, and direct-mode CPU includes child CPU. The paired pinned task-clock
includes scheduler and syscall time and does not convert instruction reductions
directly into wall time. The temporary measurement driver was removed after
producing the committed artifact.

## Report startup help-text formatting optimization

This change runs on branch `increment-5-report-startup` from `main` at
`bdb974eddda4a5b39acdb2a2b8adc5f95513fb88`. The changed files are
`src/cli.f90`, `test/test_cli.f90`, `test/cli_tests.sh`,
`docs/FINDINGS.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`,
and the new machine-readable record
`bench/performance-profile-report-startup-linux-x86_64.json` (sha256
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`).
`STATE.md`, `.github/`, `Makefile`, probe definitions, and all existing
historical `bench/` artifacts are unchanged.

### Implementation and measured mechanism

`src/cli.f90:usage_text` built its 9,017-byte help string from 341
concatenations whose `nl` and `ell` operands were allocatable variables. The
change replaces those two local allocatable variables with character
parameters `nl = achar(10)` and `ell = char(226) // char(128) // char(166)`.
The literal expression then folds to one constant string, so `usage_text`
allocates and copies the result once instead of performing 341 dynamic
concatenations. The returned bytes, the trailing newline, the UTF-8 ellipsis,
the option list, the error/guard behavior, and every report, export, warning,
diagnostic, and exit status are unchanged.

The measured bottleneck before the change was help-text concatenation.
Callgrind on the `-g -Os` debug build recorded 1,016,286 Ir for `--help`, with
`usage_text` inclusive 602,798 Ir (59.31%), libgfortran
`_gfortran_concat_string` 473,304 Ir (46.57%) over 341 calls, libc
`__memcpy_avx_unaligned_erms` 472,212 Ir (46.46%), `malloc` 79,135 Ir
(7.79%), and `free` 45,238 Ir (4.45%). After the change `--help` recorded
422,526 Ir, `usage_text` inclusive 9,169 Ir (2.17%), no
`_gfortran_concat_string` cost, `__memcpy_avx_unaligned_erms` 9,154 Ir
(2.17%), `malloc` 6,618 Ir (1.57%), and `free` 3,412 Ir (0.81%).

### Host, binaries, and commands

Measurements ran on `Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9
9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB, and
`perf_event_paranoid = 2`. Tools were GNU Fortran and GCC 15.2.1 20260604,
GNU Make 4.4.1, Python 3.14.11, GNU strip 2.47.0, valgrind 3.28.1,
callgrind_annotate 3.28.1, and perf 7.3.9. Load average was 0.75/1.46/1.29 at
capture and 1.17/1.53/1.32 after the measurements. Production builds used
`make clean && make build` with
`FFLAGS = -std=f2023 -Wall -Wextra -I src -Os` and
`PRODUCTION_LDFLAGS = -Wl,-s`. The baseline production binary at
`bdb974eddda4a5b39acdb2a2b8adc5f95513fb88` was 406,576 bytes, sha256
`d1dc765e29ce77cab23ecba05e4cfe2309eb857c74fa7d77bcb868689dff80c3`, built in
3.99 s. The candidate production binary is 390,192 bytes, sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`, built in
3.59 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`. The
stripped binary size change is -16,384 bytes. Attribution used the `-g -Os`
no-strip debug build with
`FFLAGS='-std=f2023 -Wall -Wextra -I src -g -Os'`, `CFLAGS='-g -Os'`, and
`PRODUCTION_LDFLAGS=`: baseline debug 710,840 bytes, sha256
`4e87dfa13717a6afcbdcb1baa1f8c8a479312eceaafd176aba4a68ed04db146a`;
candidate debug 685,064 bytes, sha256
`124f91094611ec6e1aa6cc418f7d3c8612ec7692e8b8034e11f01bf17fa33bd8`.

The recorded workloads were:

```sh
<binary> --version
<binary> --help
<binary> --debug-mode --runs 50 --style full 'sleep 0.001'
<binary> --debug-mode --runs 50 --style full 'sleep 0.001' 'sleep 0.002'
valgrind --tool=callgrind --callgrind-out-file=<out> <debug-binary> <workload>
LC_ALL=C perf stat --no-inherit -x, -e task-clock:u,cycles:u,instructions:u -- <binary> <workload>
taskset -c 2 perf stat --no-inherit -x, -e task-clock:u,cycles:u,instructions:u -- <binary> <workload>
```

The temporary measurement driver ran these commands and wrote the artifact;
the driver and temporary reports were removed after the run.

### Callgrind attribution

Three repeated runs per workload on the `-g -Os` debug build all produced
identical totals (sample SD 0): these four workloads are deterministic and
spawn no child process. Callgrind parent instruction (`Ir`) totals:

| Workload | Before Ir | After Ir | Change |
|---|---:|---:|---:|
| `version` | 403,016 | 403,000 | -0.00% |
| `help` | 1,016,286 | 422,526 | -58.42% |
| `report1` | 1,329,073 | 1,328,072 | -0.08% |
| `report2` | 2,251,485 | 2,250,680 | -0.04% |

The `--version` path remains loader-dominated: `_dl_start` inclusive was
328,261 of 403,016 Ir (81.45%) before and 328,247 of 403,000 Ir (81.45%)
after, with `do_lookup_x` 134,196 Ir (33.30%) and `MAIN__` 44,060 Ir (10.93%)
before, 44,058 Ir (10.93%) after. No source-level startup gain is claimed for
`--version`; its 16 Ir difference is loader and code-layout noise. After the
change, `--help` total Ir is 422,526 with `_dl_start` inclusive 328,247
(77.69%), `MAIN__` 63,584 (15.05%), and `usage_text` 9,169 (2.17%).

Report formatting is unchanged and remains in the residual attribution.
On `report1`, `render_report` inclusive is 190,401 Ir (14.34%, 190,365
before), `render_report_table` 73,894 Ir (5.56%), `format_metric_value`
66,803 Ir (5.03%, 66,779 before), `format_fixed` 59,883 Ir (4.51%),
`append_retained_report` 33,828 Ir (2.55%), and `write_report_text` 20,532 Ir
(1.55%). On `report2`, the two rendered reports total `render_report`
inclusive 418,231 Ir (18.58%, 418,195 before), `render_report_table` 157,915
Ir (7.02%), `format_metric_value` 126,797 Ir (5.63%, 126,773 before),
`format_fixed` 119,525 Ir (5.31%), `append_retained_report` 80,282 Ir
(3.57%), and `write_report_text` 39,744 Ir (1.77%). No report-formatting code
changed in this increment.

### Perf parent-only counters

`LC_ALL=C perf stat --no-inherit -x,
-e task-clock:u,cycles:u,instructions:u` used 10 alternating samples per
workload with no CPU pinning and the inherited environment. Task-clock is in
milliseconds, quantized to 0.01 ms, and includes scheduling and syscall time.
Values are mean ± sample SD [median; min, max].

| Workload | Metric | Before | After | Change |
|---|---|---:|---:|---:|
| `version` | task-clock (ms) | 0.399 ± 0.054 [0.380; 0.360, 0.510] | 0.395 ± 0.027 [0.390; 0.370, 0.450] | -1.00% |
| `version` | cycles | 517,427.2 ± 45,815.0 [504,290.5; 480,380, 621,975] | 507,269.8 ± 31,383.5 [497,934; 476,844, 589,792] | -1.96% |
| `version` | instructions | 380,234.1 ± 0.9 [380,234; 380,233, 380,235] | 380,237.4 ± 8.8 [380,235; 380,233, 380,262] | +0.00% |
| `help` | task-clock (ms) | 0.433 ± 0.023 [0.440; 0.400, 0.470] | 0.417 ± 0.045 [0.425; 0.360, 0.510] | -3.70% |
| `help` | cycles | 649,219.9 ± 27,968.8 [643,877; 614,035, 698,676] | 527,292.3 ± 40,230.8 [516,836.5; 481,296, 614,829] | -18.78% |
| `help` | instructions | 599,201.3 ± 2.2 [599,201; 599,198, 599,205] | 382,120.1 ± 8.5 [382,117; 382,116, 382,144] | -36.23% |
| `report1` | task-clock (ms) | 0.521 ± 0.051 [0.515; 0.460, 0.620] | 0.513 ± 0.061 [0.490; 0.470, 0.680] | -1.54% |
| `report1` | cycles | 1,096,364.7 ± 68,776.2 [1,069,054; 1,034,176, 1,213,663] | 1,083,395.8 ± 44,549.1 [1,086,666.5; 1,033,160, 1,175,819] | -1.18% |
| `report1` | instructions | 1,255,764.2 ± 1.3 [1,255,764; 1,255,763, 1,255,767] | 1,255,367.4 ± 1.4 [1,255,367; 1,255,365, 1,255,370] | -0.03% |
| `report2` | task-clock (ms) | 0.564 ± 0.021 [0.560; 0.540, 0.610] | 0.588 ± 0.073 [0.550; 0.530, 0.750] | +4.26% |
| `report2` | cycles | 1,360,624.8 ± 47,955.4 [1,350,556; 1,313,843, 1,470,632] | 1,379,705.8 ± 103,903.5 [1,344,620.5; 1,310,869, 1,669,501] | +1.40% |
| `report2` | instructions | 2,128,473.5 ± 1.3 [2,128,473; 2,128,472, 2,128,476] | 2,128,472.9 ± 1.7 [2,128,472.5; 2,128,471, 2,128,477] | -0.00% |

### Paired pinned timing and end-to-end timing

Paired pinned timing used `taskset -c 2 perf stat --no-inherit -x,
-e task-clock:u,cycles:u,instructions:u` with 60 alternating baseline/candidate
pairs per workload; odd pairs reverse the order. The paired difference is
baseline minus candidate, so positive values are reductions. Paired SD, SE,
and t are computed from the 60 differences.

| Workload | Counter | Before mean ± SD | After mean ± SD | Paired difference | Paired SD | SE | t | Change |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `version` | task-clock (ms) | 0.3427 ± 0.0102 | 0.3460 ± 0.0162 | -0.0033 | 0.0172 | 0.0022 | -1.50 | -0.97% |
| `version` | cycles | 441,810.3 ± 9,090.4 | 440,878.4 ± 7,081.2 | 931.9 | 5,680.0 | 733.3 | 1.27 | 0.21% |
| `version` | instructions | 380,234.3 ± 2.4 | 380,235.3 ± 6.3 | -1.0 | 7.0 | 0.9 | -1.11 | -0.00% |
| `help` | task-clock (ms) | 0.3787 ± 0.0160 | 0.3507 ± 0.0153 | 0.0280 | 0.0219 | 0.0028 | 9.89 | 7.39% |
| `help` | cycles | 569,119.6 ± 8,817.0 | 447,227.3 ± 8,063.9 | 121,892.3 | 11,255.6 | 1,453.1 | 83.88 | 21.42% |
| `help` | instructions | 599,200.3 ± 3.6 | 382,118.4 ± 4.1 | 217,081.9 | 5.8 | 0.7 | 291,429.96 | 36.23% |
| `report1` | task-clock (ms) | 0.4420 ± 0.0105 | 0.4477 ± 0.0189 | -0.0057 | 0.0207 | 0.0027 | -2.12 | -1.28% |
| `report1` | cycles | 878,218.3 ± 14,618.3 | 879,782.0 ± 12,258.6 | -1,563.7 | 6,178.2 | 797.6 | -1.96 | -0.18% |
| `report1` | instructions | 1,255,766.3 ± 8.4 | 1,255,371.0 ± 9.4 | 395.3 | 13.4 | 1.7 | 228.44 | 0.03% |
| `report2` | task-clock (ms) | 0.5030 ± 0.0148 | 0.5047 ± 0.0146 | -0.0017 | 0.0197 | 0.0025 | -0.66 | -0.33% |
| `report2` | cycles | 1,169,388.7 ± 4,577.5 | 1,174,017.2 ± 3,614.6 | -4,628.6 | 5,628.3 | 726.6 | -6.37 | -0.40% |
| `report2` | instructions | 2,128,476.5 ± 14.0 | 2,128,475.9 ± 13.9 | 0.7 | 20.0 | 2.6 | 0.25 | 0.00% |

End-to-end timing used `os.posix_spawn` plus `os.wait4`, Python
`time.monotonic_ns` wall time, and `ru_utime + ru_stime` CPU time for the
hyperfart process, with 50 alternating samples per workload.

| Workload | Counter | Before mean ± SD (s) | After mean ± SD (s) | Change |
|---|---|---:|---:|---:|
| `version` | wall | 0.000409 ± 0.000081 | 0.000398 ± 0.000035 | -2.73% |
| `version` | CPU | 0.000328 ± 0.000027 | 0.000328 ± 0.000027 | +0.20% |
| `help` | wall | 0.000432 ± 0.000076 | 0.000397 ± 0.000026 | -8.08% |
| `help` | CPU | 0.000352 ± 0.000018 | 0.000331 ± 0.000022 | -5.80% |
| `report1` | wall | 0.000508 ± 0.000076 | 0.000495 ± 0.000031 | -2.55% |
| `report1` | CPU | 0.000428 ± 0.000028 | 0.000427 ± 0.000023 | -0.40% |
| `report2` | wall | 0.000564 ± 0.000046 | 0.000561 ± 0.000029 | -0.65% |
| `report2` | CPU | 0.000493 ± 0.000021 | 0.000490 ± 0.000022 | -0.52% |

The callgrind hypothesis predicted about a 58% reduction in help parent
instructions; callgrind measured -58.42%, while native perf parent
instructions fell 36.23% and cycles 18.78%. The difference between
instruments is consistent with VEX IR instruction counts over-weighting the
eliminated concatenation and allocation helpers relative to native code. The
paired pinned help task-clock reduction is 7.39% (t = 9.89), smaller than the
instruction reduction because the remaining time is loader, syscall, and
scheduler cost. `report1` and `report2` instructions are unchanged within
0.03%, and `version` instructions are unchanged. Inputs outside the help path
show only code-layout noise; no timing regression is claimed or observed
beyond the noisy `report2` unpaired task-clock sample.

### Output parity, tests, and differential comparison

Baseline and candidate binaries matched byte for byte in exit status, stdout,
and stderr on `--version`, `--help` (9018 bytes, sha256
`9b77eb6ca3f693c78c01283cfddc20a08b0fa74154f701604df46442cbaf2d71`),
`report1`, `report2`, deterministic ignored-failure warning, fast-shell
warning, runtime failure diagnostic, unknown-option diagnostic, and debug
`--metrics all` console output. The deterministic five-export workload
`--debug-mode --runs 10 --style none --export-json ... --export-csv ...
--export-markdown ... --export-asciidoc ... --export-orgmode ... 'sleep
0.001'` produced byte-identical CSV, Markdown, AsciiDoc, org-mode, console
stdout, and stderr files; JSON matched raw and after parsed comparison with
only the top-level `start_time` key considered (the debug JSON has no
`start_time` key). Existing tests were not weakened. New assertions in
`test/test_cli.f90` pin the `usage_text` byte length, opening line, UTF-8
ellipsis, and final version option line; `test/cli_tests.sh` now pins the
exact `--help` output length, newline and ellipsis counts, and sha256 digest.
The new assertions also pass against the baseline binary because observable
output is required to remain identical; the recorded old/new comparison is the
byte-equality evidence.

Two full differential runs with the recorded provenance flags exited 0 in
66.97 s (`/tmp/hf-inc5-diff-run1.json`, sha256
`deaf21d0b5749d44cff73b6ecbcd9f8ee044adc1e2f371aedf9e6f9b84c2b6c6`) and
66.88 s (`/tmp/hf-inc5-diff-run2.json`, sha256
`8c3799d6b21c378ace9077d41af943456d3b5518acd7eb8958463574e0c42214`). Both
recorded 318 probes: 231 match, 83 diverge, 4 unavailable, 0
nondeterministic, with 0 per-probe status, candidate-effect,
`effect_numeric_formats`, and `repeat_consistent` differences from
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`
unchanged). Probe definitions were unchanged at sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`.

### CI evidence, gates, and limits

PR #39 merge run `50907266763` for
`a4c7a4ef9018a48c734d45f4d92a486419110a7c` (attempts 1 and 2 failed with
`test (macos-26)` cancelled at 22:04:08Z and 22:19:22Z; attempt 3 succeeded)
completed with `test (ubuntu-latest)` success 122 s and `test (macos-26)`
success 216 s. PR #39 ledger run `50907282116` for
`690ab7310cea04aaf52dffe240bbde198d5d5b1b` (attempt 1 failed with
`test (macos-26)` cancelled at 22:04:13Z; attempt 2 succeeded) completed with
`test (ubuntu-latest)` success 118 s and `test (macos-26)` success 205 s.
PR #40 merge run `50922466547` for
`1fae1c6f3c682c3aff10bfacf7e5b79500c1354f` attempt 1 completed success with
`test (ubuntu-latest)` success in 106 s and `test (macos-26)` success in
190 s, with no failing or cancelled job. PR #40 ledger run
`50922479521` for `bdb974eddda4a5b39acdb2a2b8adc5f95513fb88` attempt 1
completed success with `test (ubuntu-latest)` success 131 s,
`test (macos-26)` success 203 s, and no failing or cancelled job.

Candidate gates before the documentation update exited 0:
`make clean && make build` in 3.58 s and `make test` in 65.34 s, both with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, and `bin/hyperfart` was
390,192 bytes, sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`.
`python3 test/verify_documentation.py ./bin/hyperfart` reported 7 files, 59
links, 45 anchors; 27 help options, 30 documented options, 3 documented
exceptions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). `python3 test/test_probe_definitions.py` passed. The new
`test/test_cli.f90` assertions add 4 `ok:` checks (1079 total `ok:` lines in
`test_cli`). Expected CI time change is approximately 0 s because the change
is two local parameter declarations and adds only fast local tests; local
gates remain far below the 30-minute timeout. The increment's measurement
artifact was written by a temporary `/tmp` driver that was removed; the
differential temporary reports were removed after comparison.

Instrument limits: callgrind measures parent user-space instructions after VEX
IR on the `-g -Os` debug build and not CPU or wall time; its totals here have
zero sample SD because all four workloads are deterministic. Perf
`--no-inherit` reports parent user-space counters only, excludes child CPU,
and quantizes task-clock to 0.01 ms; task-clock includes scheduler and syscall
time; perf call graphs are unavailable at `perf_event_paranoid = 2`.
End-to-end wall time includes spawn/exec/wait overhead, and its CPU is the
wait4 rusage of the hyperfart child process itself. Paired pinned timing on
CPU 2 still includes scheduler and syscall time.

Residual attribution: `--version` remains 81.45% loader inclusive, so no
source-level startup work is justified there. `--help` falls from 1,016,286
to 422,526 Ir and is now 77.69% loader inclusive. Report rendering remains
12-19% of the two debug report workloads and is left unchanged as a bounded
follow-up. The change is bounded to the two parameter declarations in
`src/cli.f90:usage_text`.

## Final-tree verification and baseline

This verification ran on branch `increment-6-final-verification` from `main`
at `c4c9f03c94e1cebdd3489ee4344f97a069034d50` (PR #41 merge
`1de1796fcca5b60c621e294a6ea8c48e3819c75e` and ledger commit
`c4c9f03c94e1cebdd3489ee4344f97a069034d50`). Changed files are `README.md`,
`docs/FINDINGS.md`, `docs/compatibility.md`,
`docs/hyperfine-parity-plan.md`, `docs/measurement.md`, and the new
`bench/baseline-final-tree-linux-x86_64.json`. `STATE.md`, `.github/`, `src/`,
`test/`, `Makefile`, probe definitions, and all existing `bench/` artifacts are
unchanged by hash.

Gates on the final tree before the documentation update:
`make clean && make build && make test` exited 0 in 68.88 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`; `bin/hyperfart` is 390,192 bytes
with sha256 `66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`.
The log recorded `passed: leak audit (11 cases)`, `ok: pty progress rendering,
phases, widths, and visibility`,
`ok: markdown links and anchors: 7 files, 59 links, 45 anchors`,
`ok: option list matches --help: 27 help options, 30 documented options, 3
documented exceptions`, `ok: differential report consistency: 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic)`, and
`python3 test/test_probe_definitions.py` with
`ok: automatic-unit report probes use stable sleep workloads`. After the
documentation update `verify_documentation.py` reports 7 files, 73 links, 56
anchors; the same 27 help options, 30 documented options, and 3 documented
exceptions; and the same 318-probe consistency line. A repeat
`make clean && make build && make test` after the documentation update exited
0 in 67.64 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the
same 390,192-byte binary and sha256, and the same verification lines.

Final-tree baseline: `bench/baseline-linux-x86_64.py` exited 0 in 25.84 s
(wrapper) and wrote `bench/baseline-final-tree-linux-x86_64.json` (173,643
bytes, sha256 `3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`).
The artifact records `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, `exit_status: 0`, all four reference
provenance checks true, default sampling, host load, CPU frequency, memory,
toolchain, build flags, per-metric summaries, CSV observation, and instrument
limits; the numbers are in [Final-tree baseline](#final-tree-baseline).

CI evidence for PR #37 through PR #41 is recorded under
[CI verification and refresh policy](#ci-verification-and-refresh-policy).
Expected CI time change is approximately 0 s because the change is
documentation and one new `bench/` artifact only. `STATE.md` was not edited;
F10 remains open with the current pending ledger entries recorded in
`docs/hyperfine-parity-plan.md`.

## Increment record: increment 1 phase 1 Linux-first scope and CI policy

This increment ran on branch `increment-1-linux-ci-policy` from `main` at
`9fb4e8996e65bf5271514e9968ad5af9fd65a90d`. Changed files:
`.github/workflows/ci.yml`, `README.md`, `docs/usage.md`,
`docs/FINDINGS.md`, `docs/hyperfine-parity-plan.md`, and
`docs/measurement.md`. `STATE.md`, `bench/**`, `src/**`, `test/**`,
`Makefile`, `docs/compatibility.md`, and `docs/output.md` are unchanged.
`src/os_darwin.f90` remains in the tree and is referenced by the `Makefile`.

Workflow change: the matrix is `os: [ubuntu-latest]` only. The macOS
compiler-install step and the Darwin `sw_vers` branch were removed. The
workflow keeps unfiltered `on: push:` and `on: pull_request:`, no concurrency
block, `timeout-minutes: 30`, the Linux `gfortran python3 valgrind` install,
`uname -a`, and `make clean && make build && make test`. Scope text: `README.md`
states that Linux with glibc on x86-64 or AArch64 is the supported platform and
that retained macOS support code is deferred, not supported, not built in CI,
and not verified; `docs/usage.md` states the same for hardware-counter
collection; `docs/FINDINGS.md` records F3 as Deferred with owner, reproducer,
trigger, closure criterion, and restore condition.

Measured Linux-only job durations and source runs: PR #42 push run
`50938743131` attempt 2 (attempt 1 had `test (macos-26)` cancelled) for merge
commit `bd1a9a5e412e782607fce55dc9eb96e994c437c2` recorded
`test (ubuntu-latest)` success in 125 s (`2026-12-22T00:49:36Z` to
`00:51:41Z`) and `test (macos-26)` success in 199 s (`01:15:24Z` to
`01:18:43Z`); PR #42 ledger push run `50938753681` attempt 2 (attempt 1 had
`test (macos-26)` cancelled) for commit
`9fb4e8996e65bf5271514e9968ad5af9fd65a90d` recorded `test (ubuntu-latest)`
success in 126 s (`00:49:40Z` to `00:51:46Z`) and `test (macos-26)` success in
193 s (`01:15:24Z` to `01:18:37Z`). Historical
Ubuntu job durations for PR #37 through PR #41 range from 106 s to 131 s.
Expected CI time change (derived from those measurements): each push and
pull_request run loses one `test (macos-26)` job of 193–199 s and keeps the
single `test (ubuntu-latest)` job at about 106–131 s with no added steps, so
total job time per run drops by about 193–199 s (roughly 60%) and run
completion no longer waits on the macOS job or its zero-step cancellations. The
Ubuntu job remains far below the 1,440 s 80% threshold of the 30-minute
timeout. F3 restore condition: a macOS host with the pinned reference built
(hyperfine 2.0.0, commit `c5161524980522320c7d3425e714cc0965a869a5`, Rust
`1.99.1`) becomes available, and the macOS CI job's zero-step cancellations and
timing failures observed on PRs #35, #37–#39, and #42 are resolved; then
restore `macos-26` to the CI matrix and run the differential probes.

Gates on the branch: `make clean && make build && make test` exited 0 in 70 s
with 0 log lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`; the log contained
`passed: leak audit (11 cases)` with no `skip: leak audit` line,
`ok: pty progress rendering, phases, widths, and visibility`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 and reported 7 files, 73 links, 56 anchors; 27 help
options, 30 documented options, 3 documented exceptions; and 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 and logged
`ok: automatic-unit report probes use stable sleep workloads`. Unchanged
artifact hashes: `bench/differential-linux-x86_64.json`
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`,
`bench/baseline-final-tree-linux-x86_64.json`
`3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`, and
`STATE.md` `083505c99d9d75d47f6384659fb5b741e59c0b70aa5b6aa7de0e7b92a57e9e75`.

Local branch cleanup: before deletion `git branch --merged main` listed
`feature/macos-support` and `main`; `git branch --list | wc -l` reported 40
(39 baseline branches plus this increment branch), and the remote-tracking
count was 39. `feature/macos-support` at
`e14103e85d10f5390e13e72a29c291db170343f7` was deleted with `git branch -d`.
After deletion `git branch --merged main` prints only `main`,
`git branch --list | wc -l` reports 39 (main plus 38 branches not
ancestry-contained in `main`). The remote-tracking count was 39 before pushing
this branch and is 40 after pushing `origin/increment-1-linux-ci-policy`; no
existing remote branch was modified or deleted. Kept branches, all because not
ancestry-contained in `main`: `adopt/optimized-production-build`,
`audit/hyperfine-reference`, `code-overhaul-2-markup-integers`,
`docs/user-docs-overhaul`, `experiment/build-variants-linux-x86_64`,
`feat/increment-1-child-io`, `feat/increment-2-run-bounds`,
`feat/increment-3a-cli-parity`, `feat/increment-3b-exports`,
`feat/increment-4-hardware-counters`, `feat/increment-5-report-style`,
`fix/debug-notation-probe-stability`, `fix/leak-resource-audit`,
`fix/optimized-build-warnings`, `harden-timing-tests`,
`increment-1-linux-ci-policy`, `increment-1-reference-baseline`,
`increment-2-progress-parity`, `increment-3-findings-decisions`,
`increment-4-format-shortest-decimal`, `increment-5-report-startup`,
`increment-6-final-verification`, `increment-8-progress`,
`increment-9-ci-policy`, `measurement-baseline-linux-x86_64`,
`measure/shell-cpu-separation`, `measure/tool-overhead-linux-x86_64`,
`perf/bulk-c-string`, `perf/export-numeric-formatting`,
`perf/lazy-iteration-format`, `perf/statistics-followups`,
`refactor/benchmark-loop`, `refactor/metric-formatting-cleanup`,
`refactor/phase2a-posix-bindings`, `refactor/phase2b-parse-cli`,
`refactor/phase2c-render-report`, `verification/pre-overhaul-baseline`, and
`verify/ci-cleanup`.

## JSON export instruction diagnosis

This diagnosis runs on branch `increment-3a-json-export` from `main` at
`f7635fc09e1ffaf31413d16f2fac7449d24f9826` before any `src/` change for
increment 3a. It attributes the scoreboard `export_json` gap recorded as F12
to a bounded code path and separates cause from correlation with a temporary
counterfactual build. The baseline production binary is `bin/hyperfart`,
390,192 bytes, sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`. A debug
build with symbols used the recorded F1/F2 method:

```sh
make BUILD_DIR=/tmp/hf-3a-dbg-build BIN_DIR=/tmp/hf-3a-dbg-bin \
  FFLAGS='-std=f2023 -Wall -Wextra -I src -g -Os' CFLAGS='-g -Os' \
  PRODUCTION_LDFLAGS= build
```

The debug build completed in 4.15 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, and produced
`/tmp/hf-3a-dbg-bin/hyperfart`, 685,056 bytes, sha256
`d6c2f66ec92efeaacf403be4aed10e7b35429068fe98644b835d3201af50184a`.
Callgrind ran the exact scoreboard `export_json` workload, with comparison
runs for `export_csv` and the same workload with no export:

```sh
valgrind --tool=callgrind --callgrind-out-file=/tmp/hf-cg-json.out \
  /tmp/hf-3a-dbg-bin/hyperfart --warmup 0 --runs 1 --style none \
  --export-json /tmp/hf-cg-json-export.json true
valgrind --tool=callgrind --callgrind-out-file=/tmp/hf-cg-csv.out \
  /tmp/hf-3a-dbg-bin/hyperfart --warmup 0 --runs 1 --style none \
  --export-csv /tmp/hf-cg-csv-export.csv true
valgrind --tool=callgrind --callgrind-out-file=/tmp/hf-cg-noexp.out \
  /tmp/hf-3a-dbg-bin/hyperfart --warmup 0 --runs 1 --style none true
```

The single detailed run recorded 3,655,831 parent instructions for
`export_json`, 1,174,977 for `export_csv`, and 500,436 for no export. The
`export_json` path therefore adds 3,155,395 instructions over the no-export
workload, and `format_number` accounts for 3,023,868 (82.71% of total, 95.83%
of the added path). The attribution below uses `callgrind_annotate` and direct
extraction of `fn`, `cfn`, `calls`, and cost lines from the callgrind output.
Inclusive cost is the self cost plus direct call costs from the caller's call
sites; nested library calls are not added a second time.

| Function or path | Inclusive Ir | Share of 3,655,831 | Self Ir | Calls |
| --- | ---: | ---: | ---: | ---: |
| `write_json_export` | 3,159,756 | 86.43% | 263 | 1 |
| `append_json_result_end` | 2,736,710 | 74.86% | 2,996 | 1 |
| `append_json_result_end` to `format_number` | 2,668,840 | 73.00% | | 40 |
| `append_json_measurement` | 390,480 | 10.68% | 1,655 | 1 |
| `append_json_measurement` to `format_number` | 355,028 | 9.71% | | 5 |
| `format_number` | 3,023,868 | 82.71% | 2,205 | 45 |
| `format_shortest_decimal` | 3,018,359 | 82.56% | 26,027 | 45 |
| `probe_decimal_precision` | 2,985,041 | 81.65% | 216,311 | 235 |
| `_gfortran_transfer_real_write` | 821,842 | 22.48% | | 235 |
| `_gfortran_st_write` | 619,379 | 16.94% | | 235 |
| `_gfortran_st_write_done` | 185,415 | 5.07% | | 235 |
| `_gfortran_transfer_real` | 670,981 | 18.35% | | 235 |
| `_gfortran_st_read` | 208,208 | 5.70% | | 235 |
| `_gfortran_st_read_done` | 105,515 | 2.89% | | 235 |
| `_gfortran_string_len_trim` | 154,236 | 4.22% | | 12,853 |
| `string_builder` functions (all self) | 23,907 | 0.65% | 23,907 | |

The 235 `probe_decimal_precision` calls come from 45
`format_shortest_decimal` calls: precision 1 was probed 45 times, binary-search
midpoints 180 times, precision 16 five times, and precision 17 five times; the
linear fallback ran zero times. Within the probe, the libgfortran internal
formatted write path contributes 1,627,476 inclusive Ir (54.52% of probe cost)
through `_gfortran_transfer_real_write`, `_gfortran_st_write`, and
`_gfortran_st_write_done`, and the list-directed internal read path contributes
987,018 inclusive Ir (33.07%) through `_gfortran_transfer_real`,
`_gfortran_st_read`, and `_gfortran_st_read_done`. The glibc/libgfortran
helpers beneath those calls include `snprintf` 470 calls and 565,135 inclusive
Ir, `strtod` 235 calls and 161,688 inclusive Ir, and
`__printf_fp_buffer_1.isra.0` 235 calls and 310,600 inclusive Ir. The remaining
probe self cost is 216,311 Ir (7.25% of probe cost), dominated by the
`first`/`last` blank-scanning loops and the fixed buffer handling.

| `src/export.f90` probe line | Self Ir | Direct call Ir | Call counts |
| --- | ---: | ---: | --- |
| 212 `write(buffer, precision_formats(precision)) magnitude` | 6,819 | 1,627,476 | `transfer_real_write` 235, `st_write` 235, `st_write_done` 235 |
| 213-216 `first = 1` and leading-blank scan | 105,610 | 83,736 | `_gfortran_string_len_trim` 6,978 |
| 218-221 `last = len(buffer)` and trailing-blank scan | 88,125 | 70,500 | `_gfortran_string_len_trim` 5,875 |
| 225 `read(buffer(first:last), *, iostat=ios) parsed` | 7,297 | 987,018 | `transfer_real` 235, `st_read` 235, `st_read_done` 235 |
| 223 and 226 predicate setup and `same_real` | 2,350 | | |
| 203 and 227 subroutine entry and return | 6,110 | | |

Line 212 carries 54.52% of probe inclusive cost and line 225 carries 33.07%.
The `append_json_result_end` summary block calls `format_number` 40 times for
10 metrics and 4 fields (`mean`, `median`, `min`, `max`), and
`append_json_measurement` calls it 5 times for the 5 non-counter measurement
values. On the recorded workload `--runs 1`, `result_metric_run_count` is 1,
so median, min, and max are bitwise the single sample, while mean is computed
as `(0.0 + sample) / 1.0`. For every finite value except signed zero that
means bitwise equality with the sample; for `-0.0` the sum produces `+0.0`, so
the mean formats as `0.0` and median/min/max format as `-0.0`, as pinned by
the negative-zero export test. For the positive measured values on this
workload the four summary fields have identical formatted text. The 40 summary
calls are 88.89% of all `format_number` calls and 2,668,840 Ir, or 73.00% of
total workload instructions. JSON serialization outside numeric formatting, including all
`string_builder` functions, contributes about 24,000 self Ir (0.65%); the
`export_csv` comparison has 8 `format_display_number` calls, about 42 probes,
and 654,876 Ir in `probe_decimal_precision` (55.74% of its 1,174,977 total),
which matches the same per-call probe mechanism.

### Hypothesis, counterfactual, and falsifier

Hypothesis: on single-run JSON exports, the measured instruction excess is
caused by formatting the same metric value four times in the summary block,
with the cost per formatting call coming from `format_shortest_decimal` calling
`probe_decimal_precision` and its libgfortran internal write/read round trip.
The `export_json` serializer and `string_builder` are too small to account for
the gap.

Counterfactual: the first temporary debug build changed only
`src/export.f90:append_json_result_end` so that when `count == 1` it formatted
`mean` once and reused that text for `median`, `min`, and `max`. That build
completed in 4.01 s with zero warning/error lines, produced
`/tmp/hf-3a-cf-bin/hyperfart`, 685,360 bytes, sha256
`bfb0cbdffa695e7ac802995f8845d1d010a3cbfbd023ad3a862d3faf182ae669`, and
reduced summary formatting calls from 40 to 10 and total `format_number` calls
from 45 to 15. Three alternating baseline/counterfactual callgrind pairs on
the exact `export_json` workload recorded 4,006,513/4,193,817/3,348,900
baseline Ir against 1,661,832/1,662,842/1,652,489 counterfactual Ir, with 255,
265, and 210 baseline probes against 79 counterfactual probes and 15
`format_number` calls in all three runs. The paired differences were 2,344,681,
2,530,975, and 1,696,411 Ir, mean 2,190,689.0, sample SD 438,074.7. This
established the mechanism upper bound, but reusing mean for signed zero would
change `-0.0` median/min/max text to `0.0` because the single-sample mean
produces `+0.0`. A second temporary debug build therefore reused the formatted
text only where the values are bitwise equal: when `count == 1` and
`same_real(mean, median)` holds it reuses the mean text for all four summary
fields; otherwise it formats median separately and reuses the median text for
min and max. The safe counterfactual build completed with zero warning/error
lines, produced `/tmp/hf-3a-cf2-bin/hyperfart`, 685,424 bytes, sha256
`9cedb8a384da5ff14b375c5e2ae6288f21f66b3cb4059a2a84f98c723186526a`, and its
source edit was reverted before the diagnosis commit. Three alternating
baseline/safe-counterfactual callgrind pairs recorded:

| Pair | Baseline total Ir | Baseline probes | Safe counterfactual total Ir | Safe counterfactual probes | Difference Ir |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 4,072,766 | 255 | 1,694,804 | 81 | 2,377,962 |
| 2 | 3,648,376 | 235 | 1,660,551 | 79 | 1,987,825 |
| 3 | 4,013,583 | 255 | 1,731,350 | 83 | 2,282,233 |
| Mean | 3,911,575.0 | 248.3 | 1,695,568.3 | 81.0 | 2,216,006.7 |
| Sample SD | 229,849.8 | 11.5 | 35,405.7 | 2.0 | 203,325.3 |

The baseline single detailed run above (3,655,831 Ir, 235 probes) falls inside
the paired baseline range; the probe count varies because measured wall,
CPU, and counter values change between runs and require different numbers of
round-trip precisions. The safe counterfactual used 15 `format_number` calls
in all three runs and 79 to 83 probes. The observed paired reduction of
2,216,006.7 Ir matches the mechanism estimate: the 156 fewer probes from the
upper-bound pair times 2,985,041 / 235 = 12,702 Ir per probe gives about
1,981,500 Ir from eliminated probe calls plus the associated caller-path cost.
The safe counterfactual debug binary produced outputs byte-identical to the
baseline debug binary on three deterministic fixture sets covering all five
formats: `--debug-mode --runs 1 --style none` with `'sleep 0.1'`, with
`'sleep -0.0'`, and with the 11-value notation edge list (`-0.0`, `5e-324`,
maximum double, `1e-7`, `1e16`, `1e20`, `0.5`, `9.6`,
`6.84940421565126e-195`, `9.999999999999998`, `0.9999999999999999`). All 15
files matched by sha256 in the paired run (the JSON files shared the same
top-level `start_time` second); the negative-zero JSON fixture is
`2cf870eb4fcc757dce5e2c8294ab472e91178aa3fc659c9afbb3b22a02cd10d2` and the
positive debug JSON fixture is
`61f3be88dbb01e33253a06e0037cea2c9e7bbc36c59084df305fd9607475c154` on the
baseline and safe builds. The upper-bound build matched the baseline on the
separate positive debug JSON fixture described above.

Falsifier: if removing repeated summary formatting calls had not reduced
total Ir roughly in proportion to the eliminated probe calls, or if the
counterfactual outputs differed from the baseline on the deterministic
fixtures including signed zero, the hypothesis would be refuted. The three
paired runs and the identical 15 fixture files are consistent with the
mechanism. The missing
`format_shortest_decimal` source change from F1 remains the per-call cost
mechanism: each distinct number still pays the libgfortran write/read probe
cost. Closing the full gap to the reference would require changing that
precision-loop mechanism or a wider distinct-value cache, which reopens the F1
formatting design and is outside increment 3a. The bounded call-site
duplication in `append_json_result_end` is a local change in
`src/export.f90` and does not change the formatting policy or emitted bytes.

Instrument limits: callgrind counts parent user-space instructions after VEX
IR on the `-g -Os` debug build; it does not measure wall time, CPU time, or
child `true` execution. Callgrind distorts syscalls and libc startup, and the
optimized debug build attributes inlined lines approximately; the libgfortran
internal functions are counted by dynamic symbol and call edge because
internal helper symbols and source are not available. The exact workload
includes nondeterministic measured values, so baseline totals and probe counts
vary across runs; the three paired repeats and the fixture comparison bound
that variation. Perf call graphs are unavailable on this host under
`perf_event_paranoid = 2`. Both counterfactual debug binaries and their
temporary source edits were removed from the tree before the diagnosis
commit.

## JSON export fix and scoreboard refresh

This work runs on branch `increment-3a-json-export` from `main` at
`f7635fc09e1ffaf31413d16f2fac7449d24f9826`. The diagnosis commit is `f6aa121`
(`docs/measurement.md` only, no `src/` change) and the source fix commit is
`83365ca` (`src/export.f90`). The fix changes only
`src/export.f90:append_json_result_end`: for a metric summary it formats `mean`
once; when `count == 1` and `same_real(mean, median)` holds, it reuses the mean
text for `median`, `min`, and `max`; otherwise it formats `median` separately
and, when `count == 1`, reuses the median text for `min` and `max`. The
`count > 1` path and `format_shortest_decimal`/`probe_decimal_precision` are
unchanged. The `same_real` guard preserves the signed-zero case where
single-sample `mean` is `+0.0` and `median`/`min`/`max` are `-0.0`.

No new regression test was added: emitted bytes are required to stay equal, so
an output-pinning test would pass on the baseline tree; the existing export
tests already pin single-run summary fields, negative-zero JSON and CSV,
subnormal, maximum double, notation edges, and the 12-decimal scan.

### Build gate, output parity, and differential checks

`make clean && make build && make test` after the source fix exited 0 in
67.94 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, logged
`passed: leak audit (11 cases)` with no skip line,
`ok: pty progress rendering, phases, widths, and visibility`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. The final-tree gate after the documentation
update also exited 0 in 71.88 s with zero warning/error lines, the same three
markers, `ok: markdown links and anchors: 7 files, 82 links, 63 anchors`, and
`ok: automatic-unit report probes use stable sleep workloads`. `bin/hyperfart`
is 390,192 bytes, sha256
`287e770bff140f6d8b191b4d28c6e5d631fd5ac030ac350e0a6a2bb0e571f0a7`. The
baseline binary rebuilt from `f7635fc` in `/tmp/hf-3a-old-src` matched the
recorded hash `66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`.

Output parity compared the baseline and fixed binaries on seven deterministic
debug workloads exporting all five formats: `--debug-mode --runs 10 --style
none` (`sleep 0.001`), `--debug-mode --runs 1 --style none` with `sleep -0.0`,
with `sleep 5e-324`, with `sleep 1.7976931348623157e308`, with two commands
`sleep 0.1` and `sleep 0.2`, the 12-decimal scan `--debug-mode -P d
0.123456789012 0.123456789013 -D 0.000000000001 --runs 1 --style none` with
`sleep {d}`, and the parameter scan `--debug-mode -P n 1 5 --runs 1 --style
none` with `sleep 0.12345678901234567`. All 28 non-JSON files matched byte for
byte, and all 7 JSON files matched after replacing only the top-level
`start_time` value. The normalized JSON sha256 values, identical on baseline
and fixed binaries, are:

| Workload | Normalized JSON sha256 |
| --- | --- |
| `debug_report10` | `03193b3c12add2b9a7490aa1195181fd099d9ec53cfe7c51043fd31eb022d3cb` |
| `negzero` | `2f1b57299ca82996bf74227313c621f0916b2dbe50549ab1a51c80d1a4b7d95b` |
| `subnormal` | `4730d9e6e59518faf137495c8aab408537a581e0e01d76d5d88ae851be243055` |
| `maxdouble` | `370133b146c3cf44a53f980eb96884b348f06cdd115cc11cd55adee703448a6b` |
| `decimal12` | `18d820f5dfead161da251bcdaeec1c9d50b439461504ec30efd3fa2f57dd0527` |
| `precise_scan` | `a56446f12b6bc8ee0f9de0409bf3ce1402d977941d42ed080226fd21e46e47c5` |
| `multi_command` | `d82310fa7bb8a20432b47fe4bdd59b13e90d15caef2d9517b175ffe1c0463687` |

The console debug reports `--debug-mode --runs 50 --style full 'sleep 0.001'`
and `... 'sleep 0.001' 'sleep 0.002'` also matched byte for byte on stdout and
stderr (stdout sha256 `19dbea86f4eb4d18969ae34eb4cd782f682063b3304abb31265c8d5a9d7f1816`
and `0147e1ab06d9b0a40cc43eabd7e8d9709b89b567bebbc8b44a23804ed4eb3917`).

Two full differential runs used the recorded manual provenance flags into
`/tmp/hf-3a-diff-run1.json` and `/tmp/hf-3a-diff-run2.json`; run 1 exited 0 in
66.65 s (sha256 `78e7c02ed6abd4dac83a5e8a701a05368e03d1834deaef081a658fc6f3b30fa4`)
and run 2 exited 0 in 66.96 s (sha256
`494857afe4be7811552ca7812464f1fdb02fa263d1d24e7be248efca05a301ea`). Both
recorded 318 probes with 231 `match`, 83 `diverge`, 4 `unavailable`, and 0
nondeterministic probes, and 0 per-probe differences in status, candidate
`effects`, candidate `effect_numeric_formats`, or `repeat_consistent` against
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`,
unchanged). `param_scan_decimal_12_places` remained `diverge`; the temporary
reports were removed after comparison.

### Refreshed scoreboard

The provenance script changed only the expected candidate sha256 constant to
`287e770bff140f6d8b191b4d28c6e5d631fd5ac030ac350e0a6a2bb0e571f0a7` and kept the
expected size 390,192 bytes. Its `WORKLOADS` list remained at ten workloads
(`direct_true_r20`, `direct_sleep005_r10`, `shell_sleep005_r10`,
`parameter_scan_r2`, `export_json`, `export_csv`, `export_markdown`,
`export_asciidoc`, `export_orgmode`, `debug_report`).
`python3 bench/scoreboard-linux-x86_64.py --output
bench/scoreboard-linux-x86_64.json` exited 0 in 98.18 s artifact time (wrapper
98.25 s), with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, temporary directory
`/tmp/hyperfart-scoreboard-_wenoxsh` removed, and all provenance checks true.
The artifact is 2,408,863 bytes, sha256
`11c9683af6765afdfb73bdac624916dcdf091d36fe2c4485c4e0468f2a4966dd`. Host was
the recorded `Linux 7.3.8-378.current x86_64` with AMD Ryzen 9 9950X3D, 32
logical CPUs, gfortran/gcc 15.2.1, valgrind 3.28.1, perf 7.3.11,
`perf_event_paranoid = 2`, shared-host load average `1.25 1.55 1.69 2/4594
104588` before and `1.71 1.53 1.66 6/4624 113597` after. Candidate is
`bin/hyperfart`, 390,192 bytes, sha256
`287e770bff140f6d8b191b4d28c6e5d631fd5ac030ac350e0a6a2bb0e571f0a7`; reference
is unchanged at 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`.

Refreshed scoreboard table, ten workloads, ten samples per workload and tool,
with sample standard deviation in parentheses (full raw samples and footprint
dimensions are in the artifact):

| Workload | Tool | Wall mean (sd) s | Wall median s | Total CPU mean s | Parent task-clock mean (sd) s | Derived child CPU mean (sd) s | Parent instructions mean | GNU time RSS mean (sd) B |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | candidate | 0.004242 (0.000133) | 0.004223 | 0.004284 | 0.001121 (0.000046) | 0.003163 (0.000141) | 1,372,518 | 3,152,282 (27,046) |
| `direct_true_r20` | reference | 0.004662 (0.000126) | 0.004685 | 0.004856 | 0.001625 (0.000076) | 0.003231 (0.000140) | 4,910,825 | 3,592,192 (48,886) |
| `direct_sleep005_r10` | candidate | 0.558800 (0.003840) | 0.556626 | 0.007415 | 0.001609 (0.000697) | 0.005806 (0.002237) | 1,018,680 | 4,375,347 (4,230) |
| `direct_sleep005_r10` | reference | 0.559651 (0.003883) | 0.557513 | 0.008243 | 0.002231 (0.000750) | 0.006011 (0.002156) | 3,078,475 | 4,373,299 (1,979) |
| `shell_sleep005_r10` | candidate | 0.591205 (0.000943) | 0.591009 | 0.040401 | 0.001973 (0.000420) | 0.038428 (0.000897) | 2,434,734 | 5,812,224 (9,654) |
| `shell_sleep005_r10` | reference | 0.592746 (0.001241) | 0.592603 | 0.042216 | 0.003651 (0.000943) | 0.038564 (0.001075) | 13,437,401 | 5,811,814 (10,116) |
| `parameter_scan_r2` | candidate | 0.062436 (0.000141) | 0.062463 | 0.002143 | 0.000837 (0.000248) | 0.001306 (0.000290) | 994,087 | 4,370,842 (1,295) |
| `parameter_scan_r2` | reference | 0.062639 (0.000203) | 0.062616 | 0.002404 | 0.000955 (0.000247) | 0.001448 (0.000386) | 1,767,034 | 4,372,480 (2,159) |
| `export_json` | candidate | 0.000701 (0.000053) | 0.000686 | 0.000675 | 0.000619 (0.000192) | 0.000056 (0.000165) | 1,480,298 | 3,399,270 (107,289) |
| `export_json` | reference | 0.000691 (0.000080) | 0.000666 | 0.000664 | 0.000596 (0.000135) | 0.000068 (0.000162) | 763,039 | 3,571,302 (115,956) |
| `export_csv` | candidate | 0.000696 (0.000058) | 0.000682 | 0.000665 | 0.000696 (0.000125) | -0.000030 (0.000147) | 1,090,669 | 3,386,982 (110,220) |
| `export_csv` | reference | 0.000678 (0.000050) | 0.000669 | 0.000652 | 0.000638 (0.000203) | 0.000013 (0.000215) | 725,048 | 3,603,661 (41,449) |
| `export_markdown` | candidate | 0.000689 (0.000064) | 0.000669 | 0.000640 | 0.000608 (0.000219) | 0.000032 (0.000195) | 498,885 | 3,221,504 (117,168) |
| `export_markdown` | reference | 0.000741 (0.000103) | 0.000704 | 0.000703 | 0.000767 (0.000206) | -0.000064 (0.000226) | 701,801 | 3,543,450 (176,835) |
| `export_asciidoc` | candidate | 0.000676 (0.000034) | 0.000679 | 0.000627 | 0.000529 (0.000219) | 0.000098 (0.000210) | 501,553 | 3,218,227 (77,981) |
| `export_asciidoc` | reference | 0.000753 (0.000137) | 0.000709 | 0.000689 | 0.000597 (0.000168) | 0.000092 (0.000147) | 701,768 | 3,604,890 (36,352) |
| `export_orgmode` | candidate | 0.000762 (0.000306) | 0.000656 | 0.000647 | 0.000683 (0.000145) | -0.000036 (0.000177) | 503,886 | 3,253,043 (104,976) |
| `export_orgmode` | reference | 0.000718 (0.000105) | 0.000684 | 0.000680 | 0.000634 (0.000144) | 0.000046 (0.000134) | 703,339 | 3,559,834 (136,826) |
| `debug_report` | candidate | 0.000504 (0.000101) | 0.000469 | 0.000459 | 0.000567 (0.000134) | -0.000109 (0.000164) | 1,241,735 | 3,233,792 (114,007) |
| `debug_report` | reference | 0.000522 (0.000023) | 0.000520 | 0.000494 | 0.000672 (0.000174) | -0.000178 (0.000168) | 992,865 | 3,328,819 (55,630) |

Candidate before/after means from the historical increment 2a artifact
(sha256 `3b4269ba086244b362529ee979362ec323f0ff4032a7d17756fe184825a5c596`)
and the refreshed artifact (sha256
`11c9683af6765afdfb73bdac624916dcdf091d36fe2c4485c4e0468f2a4966dd`), with
sample standard deviations in parentheses:

| Workload | Wall before mean (sd) s | Wall after mean (sd) s | Wall delta s | Task-clock before mean (sd) s | Task-clock after mean (sd) s | Task-clock delta s | Instructions before mean (sd) | Instructions after mean (sd) | Instructions delta | RSS before mean (sd) B | RSS after mean (sd) B | RSS delta B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 0.004053 (0.000246) | 0.004242 (0.000133) | +0.000189 | 0.001118 (0.000215) | 0.001121 (0.000046) | +0.000003 | 1,411,010 (38,419) | 1,372,518 (35,668) | -38,491 | 3,190,784 (34,648) | 3,152,282 (27,046) | -38,502 |
| `direct_sleep005_r10` | 0.556003 (0.000230) | 0.558800 (0.003840) | +0.002797 | 0.001316 (0.000476) | 0.001609 (0.000697) | +0.000293 | 1,017,588 (20,380) | 1,018,680 (17,464) | +1,092 | 4,374,118 (1,295) | 4,375,347 (4,230) | +1,229 |
| `shell_sleep005_r10` | 0.590783 (0.001118) | 0.591205 (0.000943) | +0.000423 | 0.002385 (0.000545) | 0.001973 (0.000420) | -0.000412 | 2,418,812 (60,506) | 2,434,734 (63,901) | +15,922 | 5,818,368 (9,108) | 5,812,224 (9,654) | -6,144 |
| `parameter_scan_r2` | 0.062413 (0.000124) | 0.062436 (0.000141) | +0.000023 | 0.000844 (0.000241) | 0.000837 (0.000248) | -0.000007 | 1,006,118 (16,468) | 994,087 (12,207) | -12,031 | 4,370,842 (1,295) | 4,370,842 (1,295) | +0 |
| `export_json` | 0.000858 (0.000078) | 0.000701 (0.000053) | -0.000157 | 0.000720 (0.000077) | 0.000619 (0.000192) | -0.000101 | 3,238,632 (193,451) | 1,480,298 (64,399) | -1,758,334 | 3,390,259 (131,343) | 3,399,270 (107,289) | +9,011 |
| `export_csv` | 0.000674 (0.000024) | 0.000696 (0.000058) | +0.000021 | 0.000520 (0.000088) | 0.000696 (0.000125) | +0.000175 | 1,107,779 (31,338) | 1,090,669 (32,716) | -17,110 | 3,368,960 (128,389) | 3,386,982 (110,220) | +18,022 |
| `export_markdown` | 0.000614 (0.000041) | 0.000689 (0.000064) | +0.000074 | 0.000510 (0.000074) | 0.000608 (0.000219) | +0.000098 | 500,425 (6,508) | 498,885 (6,308) | -1,540 | 3,226,010 (106,552) | 3,221,504 (117,168) | -4,506 |
| `export_asciidoc` | 0.000652 (0.000059) | 0.000676 (0.000034) | +0.000025 | 0.000489 (0.000098) | 0.000529 (0.000219) | +0.000040 | 497,928 (4,852) | 501,553 (7,550) | +3,625 | 3,216,998 (77,264) | 3,218,227 (77,981) | +1,229 |
| `export_orgmode` | 0.000645 (0.000047) | 0.000762 (0.000306) | +0.000117 | 0.000516 (0.000117) | 0.000683 (0.000145) | +0.000167 | 497,624 (7,921) | 503,886 (6,970) | +6,262 | 3,210,445 (94,392) | 3,253,043 (104,976) | +42,598 |
| `debug_report` | 0.000462 (0.000045) | 0.000504 (0.000101) | +0.000043 | 0.000479 (0.000055) | 0.000567 (0.000134) | +0.000088 | 1,241,462 (2) | 1,241,735 (1) | +272 | 3,206,758 (39,404) | 3,233,792 (114,007) | +27,034 |

On `export_json`, candidate parent instructions fell from 3,238,631.7 (SD
193,451.2) to 1,480,298.0 (SD 64,398.7), a change of -1,758,333.7 (-54.29%);
the refreshed reference mean is 763,039.0 (SD 2,528.5), leaving a residual
+717,259.0 (ratio 1.94). Candidate wall mean fell from 0.000858008 s (SD
0.000078322) to 0.000701318 s (SD 0.000052868), a change of -0.000156690 s
(-18.26%); refreshed reference wall mean is 0.000691452 s (SD 0.000079533),
leaving +0.000009866 s (+1.43%). Candidate parent task-clock fell from
0.000719883 s (SD 0.000076983) to 0.000618833 s (SD 0.000191845), a change of
-0.000101050 s (-14.04%), against refreshed reference 0.000595536 s (SD
0.000135479); the task-clock SD after the change exceeds the delta because the
host is shared, task-clock is quantized to 0.01 ms, and no CPU pinning was
used. Candidate GNU-time RSS changed from 3,390,259.2 B (SD 131,342.7) to
3,399,270.4 B (SD 107,288.6), +9,011.2 B (+0.27%), against refreshed
reference 3,571,302.4 B (SD 115,956.1); the RSS delta is smaller than the
sample SD. The other nine workload instruction means changed between -2.73%
(`direct_true_r20`) and +1.26% (`export_orgmode`), and their wall and
task-clock rows in the table above show shared-host variance on unchanged code
paths. Footprint dimensions and sleep calibration are recorded in the
refreshed artifact; the sleep calibration mean is 0.050983 s (SD 0.000306 s).

F12 remains `Open`: the refreshed candidate `export_json` parent instructions
and wall are still above the refreshed reference under the recorded
conditions. The increment 3a gap is reduced by 1,758,334 instructions (-54.29%)
and 0.000157 s wall (-18.26%), and the residual requires changing the F1
`format_shortest_decimal` per-value probe cost or adding a wider distinct-value
cache beyond this bounded call-site fix. Startup workloads `--version` and
`--help` were not added to the ten-workload scoreboard in 3a; F2's
`bench/performance-profile-report-startup-linux-x86_64.json` remains the
startup measurement record, and any startup workload addition needs a separate
decision or charter.

Instrument limits: the scoreboard derives wall from `os.posix_spawn` plus
`os.wait4` and `time.monotonic_ns()`, which includes spawn and wait overhead;
parent perf counters use `--no-inherit` and user-space events only, exclude
child `true` execution, quantize task-clock to 0.01 ms, have no call graph,
and run unpinned on a shared host with ten samples and recorded load averages.
Derived child CPU mixes two instruments and separate invocations and is
unclamped. GNU time RSS measures tool-process peak RSS near the inherited
floor, and differences within sample SD are not resolved. Callgrind
measurements use the debug build and are subject to the diagnosis limits
above; this section makes no superiority claim beyond the recorded
conditions.

## Decimal formatting redesign diagnosis

This diagnosis runs on branch `increment-3b-decimal-format` from `main` at
`b2117d1fd8feb445c873c9ca7c090ddf85db0bf3` before any production `src/` change
for increment 3b. It attributes the shared per-value decimal formatting cost
visible in `export_json` and `export_csv` and evaluates a guarded prototype
outside the tree. The baseline production binary is `bin/hyperfart`,
390,192 bytes, sha256
`287e770bff140f6d8b191b4d28c6e5d631fd5ac030ac350e0a6a2bb0e571f0a7`. The
baseline gate `make clean && make build && make test` exited 0 in 68.70 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and produced that binary.

A debug build with symbols used the recorded F1/F2/3a method:

```sh
make BUILD_DIR=/tmp/hf-3b-dbg-build BIN_DIR=/tmp/hf-3b-dbg-bin \
  FFLAGS='-std=f2023 -Wall -Wextra -I src -g -Os' CFLAGS='-g -Os' \
  PRODUCTION_LDFLAGS= build
```

The debug build completed in 4.20 s with zero warning/error lines and produced
`/tmp/hf-3b-dbg-bin/hyperfart`, 685,424 bytes, sha256
`39cd5689d5c151c22df5907322b2e582b3a9b708512de61ccacf56faf53f3d54`.
Callgrind ran the exact scoreboard `export_json` and `export_csv` workloads and
the same workload with no export:

```sh
valgrind --tool=callgrind --callgrind-out-file=/tmp/hf3b-cg-json.out \
  /tmp/hf-3b-dbg-bin/hyperfart --warmup 0 --runs 1 --style none \
  --export-json /tmp/hf3b-cg/out.json true
valgrind --tool=callgrind --callgrind-out-file=/tmp/hf3b-cg-csv.out \
  /tmp/hf-3b-dbg-bin/hyperfart --warmup 0 --runs 1 --style none \
  --export-csv /tmp/hf3b-cg/out.csv true
valgrind --tool=callgrind --callgrind-out-file=/tmp/hf3b-cg-none.out \
  /tmp/hf-3b-dbg-bin/hyperfart --warmup 0 --runs 1 --style none true
```

The single detailed run recorded 1,658,630 parent instructions for
`export_json`, 1,120,164 for `export_csv`, and 494,513 for no export. The
`export_json` path adds 1,164,117 instructions over no export.
`format_number` contributes 1,022,845 inclusive Ir (61.67% of total, 87.86% of
the added path) over 15 calls; `format_shortest_decimal` contributes 1,021,012
inclusive Ir (61.56%, self 8,701, 0.52%) and calls `probe_decimal_precision` 79
times for 1,009,800 inclusive Ir (60.88%, self 72,506, 4.37%). The 79 probes
come from 15 calls: precision 1 was probed 15 times, binary-search midpoints
60 times, precision 16 twice, precision 17 twice, and the lower guard and
linear fallback zero times.

| Function or path | `export_json` inclusive Ir | Share of 1,658,630 | Self Ir | Calls |
| --- | ---: | ---: | ---: | ---: |
| `write_json_export` | 1,159,055 | 69.88% | | 1 |
| `append_json_result_end` | 735,838 | 44.36% | 3,317 | 1 |
| `append_json_measurement` | 390,635 | 23.55% | | 1 |
| `format_number` | 1,022,845 | 61.67% | | 15 |
| `format_shortest_decimal` | 1,021,012 | 61.56% | 8,701 | 15 |
| `probe_decimal_precision` | 1,009,800 | 60.88% | 72,506 | 79 |
| `_gfortran_transfer_real_write` | 275,699 | 16.62% | | 79 |
| `_gfortran_st_write` | 208,303 | 12.56% | | 79 |
| `_gfortran_st_write_done` | 62,331 | 3.76% | | 79 |
| `_gfortran_transfer_real` | 230,198 | 13.88% | | 79 |
| `_gfortran_st_read` | 70,466 | 4.25% | | 79 |
| `_gfortran_st_read_done` | 35,471 | 2.14% | | 79 |
| `_gfortran_string_len_trim` | 54,629 | 3.29% | | 4,306 |
| `snprintf` | 188,318 | 11.35% | | 158 |
| `strtod` | 56,277 | 3.39% | | 79 |
| `string_builder` functions (all self) | | | 26,430 | |

The probe source-line self and direct-call costs in `src/export.f90` are:

| Probe source line | Self Ir | Direct call Ir | Call counts |
| --- | ---: | ---: | --- |
| 212 `write(buffer, precision_formats(precision)) magnitude` | 2,295 | 547,173 | `transfer_real_write` 79, `st_write` 79, `st_write_done` 79 |
| 213-222 blank scans for `first` and `last` | 65,064 | 51,672 | `_gfortran_string_len_trim` 4,306 |
| 225 `read(buffer(first:last), *, iostat=ios) parsed` | 2,461 | 338,449 | `transfer_real` 79, `st_read` 79, `st_read_done` 79 |
| 203-208, 223-224, 226-227 entry, predicate, and return | 2,844 | | |

Line 212 contributes 549,468 Ir including self (54.41% of probe cost), line
225 contributes 340,910 Ir (33.76%), and the blank scans on lines 213-222
contribute 116,736 Ir (11.56%). The line-attributed sum is within 0.02% of the
probe inclusive total.

On `export_csv`, the single detailed run recorded 604,513 inclusive Ir in
`format_display_number` (53.97% of 1,120,164) over 8 calls, 603,537 in
`format_shortest_decimal`, and 596,677 in `probe_decimal_precision` (53.27%)
over 44 calls. The probe's write path contributed 161,490 + 120,413 + 35,359 =
317,262 Ir (53.16%), its read path contributed 149,585 + 39,631 + 19,756 =
209,000 Ir (35.02%), and `snprintf` ran 88 times for 112,132 Ir and `strtod`
44 times for 35,424 Ir.

### Prototype, counterfactual, and falsifier

Hypothesis: the current per-value cost is dominated by the libgfortran
formatted write and list-directed read inside `probe_decimal_precision`, one
pair per precision searched; replacing the probe search with exact integer
rounding and round-trip interval arithmetic in the same pure Fortran style
removes that cost without changing any formatted bytes.

Prototype design: for positive finite normal magnitudes with decimal exponent
in `[-15, 15]`, decompose the binary64 value as `m * 2**e` with `int128`
arithmetic, compute the exact decimal exponent, round `x / 10**q` to the
nearest decimal with ties to even at each precision using checked `int128`
multiplies and shifts, and accept a precision when the candidate decimal lies
inside `x`'s binary64 rounding interval, with ties accepted only when the
significand is even. The search order replicates the current precision-1 fast
path, binary search over 2..15, precision 16 and 17 checks, and lower-bound
guard. Values that leave the guarded range, overflow a checked `int128`
operation, or hit the precision-16/17 boundary fall back to the unchanged
current probe path. The prototype is a temporary debug edit in a copy of the
tree under `/tmp/hf-3b-proto-src`, built at
`/tmp/hf-3b-proto-dbg-bin/hyperfart`, 695,768 bytes, sha256
`090b1585e7f399132079e6e50eb47b0deb7bb212aa7b5a35d00169712df61c3d`
(no production source file was changed).

Counterfactual callgrind runs used the same `export_json` and `export_csv`
commands as above. Three alternating baseline/prototype pairs recorded:

| Workload | Baseline total Ir mean ± SD | Baseline probes | Prototype total Ir mean ± SD | Prototype probes | Reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| `export_json` | 1,657,644.3 ± 147,412.6 | 67, 79, 87 | 731,405.7 ± 4,749.7 | 0, 0, 0 | -55.88% |
| `export_csv` | 1,180,022.7 ± 7,011.5 | 48, 48, 48 | 571,160.0 ± 2,991.0 | 0, 0, 0 | -51.60% |

The prototype `export_json` single detailed run recorded 732,565 total Ir
(compared with 1,658,630 baseline), `format_shortest_decimal` 82,304 inclusive
Ir over 15 calls, zero `probe_decimal_precision` calls, 79
`precision_roundtrips` calls, and no libgfortran probe write/read path. The
prototype `export_csv` run recorded 570,439 total Ir, `format_shortest_decimal`
52,352 inclusive Ir over 8 calls, zero probe calls, and 48
`precision_roundtrips` calls. The observed reductions of 926,238.7 Ir
(`export_json`) and 608,862.7 Ir (`export_csv`) match the eliminated probe cost
minus the exact-precision path cost.

Value-corpus comparison read 1,288,025 finite and non-finite edge samples from
`/tmp/hf-3b-corpus.bin` (sha256
`f943d7f403009ece2116db76748a03c22abf0a6f7af68fefe0ddba7704f4a7ac`): the
explicit edge list including negative zero, positive zero, `5e-324`, minimum
normal, maximum double, notation boundaries `1e-7` and `1e16`, `9.6`,
`9.999999999999998`, `0.9999999999999999`, `6.84940421565126e-195`, and
`2^-645`; every power of two exponent with +/-200 ulp neighbours; 200,000
random finite bit patterns; 200,000 random samples with binary exponents
spanning the guarded range; and 50,000 decimal-derived values in
`1e-15..1e15`. Baseline and prototype dump programs produced 1,288,025 lines
each, 2,576,050 formatted strings, with identical sha256
`bd80f8df72d80ab3a498e1d2cac499625ab86bdb3e15b8cfd1b56a89410dc6eb` and zero
mismatches for both `json_style` true and false. Deterministic fixture
comparison on the seven debug export workloads and two console debug reports
(39 files) matched with zero differences; the normalized JSON files (top-level
`start_time` replaced by the literal `NORMALIZED`) and console hashes are:

| Fixture | sha256 |
| --- | --- |
| `debug_report10.json` | `f905c0524c45212ff7b4d4d656cc05d8733a7a3f6e93a408399107890b32cf04` |
| `negzero.json` | `833b4010a657894d9fba7334bc2142acfa1c0895660dc44342a3308a1553526c` |
| `subnormal.json` | `187e4725846e01aa3059410e008d0aab70b2261dd8b5d4d46d3d7f3ed089234b` |
| `maxdouble.json` | `5c07ac08e63577f735fd22e7e6e8fa02fc89e7d2f38de6d9bff6b56d407da953` |
| `multi_command.json` | `67a1c52cbbc3e7360602e50f4d5edf43888908f34b9a70f4040bd4e3bd15f02c` |
| `decimal12.json` | `d3b6c1f62e365d0318daab8822c2900273de340bafb8e8db89d8892ca2869cc4` |
| `precise_scan.json` | `0f30f92680e3664e2f905fafea46d879677845d564501353395ba0dbfb3265fc` |
| `console_ci.stdout` | `19dbea86f4eb4d18969ae34eb4cd782f682063b3304abb31265c8d5a9d7f1816` |
| `console_two.stdout` | `0147e1ab06d9b0a40cc43eabd7e8d9709b89b567bebbc8b44a23804ed4eb3917` |

The sorted 39-line fixture hash manifest has sha256
`4a102d1f2c44d28743ab017e9048428fb4839982fe4739cd12600efd8bdcd5d5`.

Falsifier: if total Ir had not fallen roughly in proportion to the eliminated
native probe cost, if the exact-precision path had not covered the measured
workloads, or if any formatted string differed on the 1,288,025-value corpus or
the 39 fixture files including negative zero, subnormal, maximum double, the
12-decimal scan, and both console reports, the hypothesis would be refuted. The
paired totals, zero probe calls on both measured workloads, and zero corpus
mismatches are consistent with the mechanism. The guarded fallback keeps
unchanged behavior for values outside the prototype range.

Instrument limits: callgrind counts parent user-space instructions after VEX
IR on the `-g -Os` debug build, cannot see child execution or wall time, and
distorts syscalls; line attribution approximates inlined optimized code;
libgfortran internal functions are counted by dynamic symbol and call edge.
The exact scoreboard workloads include nondeterministic measured values, so
baseline probe counts and total Ir vary across runs; three alternating pairs
and the single detailed run bound that variation. Prototype source edits,
debug builds, and temporary dump programs lived only under `/tmp` and were
removed before the production change.

## Decimal formatting redesign and scoreboard refresh

This work runs on branch `increment-3b-decimal-format` from `main` at
`b2117d1fd8feb445c873c9ca7c090ddf85db0bf3`. The diagnosis commit is `419d443`
(`docs/measurement.md` only, no `src/` change) and the production source
commit is `0ee7b36` (`src/export.f90`). The documentation and artifact commit
changes `bench/scoreboard-linux-x86_64.py` (expected candidate sha256 and size
constants only; `WORKLOADS` remains ten), refreshed
`bench/scoreboard-linux-x86_64.json`, `docs/measurement.md`,
`docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`. `STATE.md` (sha256
`55db64bb91fe49a9ffdbde47c44abcbaa0e09aced53bb2d8925260373114d4ca`),
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`),
`bench/accuracy-linux-x86_64.json` (sha256
`d39f6aeb108d7d1b2b8597d1d3e080a5f94670546629cad8032565cd7db79d09`),
`bench/baseline-final-tree-linux-x86_64.json` (sha256
`3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`),
`bench/performance-profile-report-startup-linux-x86_64.json`, and historical
`bench/` artifacts are unchanged.

### Production change

`src/export.f90:format_shortest_decimal` now calls a pure Fortran
`try_fast_decimal` fast path before the existing probe search. For positive
finite normal binary64 magnitudes whose decimal exponent is in `[-15, 15]`,
`try_fast_decimal` decomposes the value as `m * 2**e`, determines the decimal
exponent with an exact comparison, and replicates the existing precision
search: precision 1, binary search over 2..15, precision 16 and 17 checks, and
the lower-bound guard with linear fallback. Each candidate precision uses
checked `int128` arithmetic to round `x / 10**q` to the nearest p-digit decimal
with ties to even, and `precision_roundtrips` accepts the candidate only when
it lies inside the binary64 rounding interval of `x`, with midpoint ties
accepted only when the significand is even. Values outside the guarded decimal
exponent range, values whose checked `int128` operation would overflow, and
values hitting the precision-16/17 boundary use the unchanged
`probe_decimal_precision` fallback. The output construction shared by both
paths is `build_shortest_text`, which keeps the existing trailing-zero trim,
notation thresholds, JSON `.0` rule, CSV no-exponent rule, and sign handling
unchanged. No formatting policy, confidence interval, Cohen's d, outlier,
console, report, or emitted-byte behavior changes. The production change did
not modify `src/string_builder.f90`; its measured self cost is 26,430 Ir on the
`export_json` profile and does not account for the probed cost. No new
regression test was added: emitted bytes are unchanged, existing export tests
pin signed zero, subnormal, maximum double, notation edges, the 12-decimal
scan, and all five formats, and the broad value-corpus comparison covers the
new fast path; expected CI time change is 0 s because no test, Makefile, or
workflow file changed.

The production build `make clean && make build` completed in 3.74 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`. The stripped binary is
394,320 bytes (+4,128 B from 390,192), sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`. A
production debug build with the recorded flags completed with zero warning
lines and produced `/tmp/hf-3b-prod-dbg-bin/hyperfart`, 694,816 bytes, sha256
`126a8f904bea30b675770c1fd88cde34f1a8f947e1aa3092f2adbf58ec752ec3`. One
callgrind run per workload on that debug binary recorded 740,696 parent
instructions for `export_json` (baseline 1,658,630, -55.34%), 573,172 for
`export_csv` (baseline 1,120,164, -48.83%), and 481,961 with no export
(baseline 494,513). On `export_json`, `format_number` is 89,490 inclusive Ir
and `format_shortest_decimal` 87,653 over 15 calls, `precision_roundtrips` runs
83 times for 61,036 Ir, `probe_decimal_precision` runs 0 times, and
`build_shortest_text` contributes 3,169 Ir over 15 calls. On `export_csv`,
`format_display_number` is 53,620 inclusive Ir and `format_shortest_decimal`
52,644 over 8 calls, `precision_roundtrips` runs 48 times for 35,418 Ir,
`probe_decimal_precision` runs 0 times, and `build_shortest_text` contributes
1,600 Ir over 8 calls. The production reduction matches the prototype pair
mean reduction of 926,238.7 Ir on `export_json` and 608,862.7 Ir on
`export_csv` within the layout and measured-value variation recorded in the
diagnosis.

### Parity and differential checks

Baseline `bin/hyperfart` rebuilt from `b2117d1` in `/tmp/hf-3b-base-src`
matched 390,192 bytes and sha256
`287e770bff140f6d8b191b4d28c6e5d631fd5ac030ac350e0a6a2bb0e571f0a7`. Output
parity compared that binary with the new binary on the seven deterministic
debug export workloads used in 3a (10-run exports, negative zero, subnormal,
maximum double, two-command export, 12-decimal parameter scan, and precise
parameter scan), each exporting JSON, CSV, Markdown, AsciiDoc, and org-mode,
plus two console debug reports for confidence intervals and Cohen's d. All 39
files matched: 28 non-JSON exports and 4 console stdout/stderr files matched
byte for byte, and all 7 JSON files matched after replacing only the top-level
`start_time` value with the literal `NORMALIZED`. The normalized JSON and
console hashes are identical to the prototype table above, and the sorted
39-line fixture hash manifest is sha256
`4a102d1f2c44d28743ab017e9048428fb4839982fe4739cd12600efd8bdcd5d5`. The
production dump program over the 1,288,025-value corpus (sha256
`f943d7f403009ece2116db76748a03c22abf0a6f7af68fefe0ddba7704f4a7ac`) produced
1,288,025 lines and 2,576,050 formatted strings with sha256
`bd80f8df72d80ab3a498e1d2cac499625ab86bdb3e15b8cfd1b56a89410dc6eb`, zero
mismatches against the baseline dump program for both `json_style` true and
false.

Two full differential runs used the recorded manual provenance flags into
`/tmp/hf-3b-diff-run1.json` and `/tmp/hf-3b-diff-run2.json`:

```sh
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/hf-3b-diff-run1.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

Run 1 exited 0 in 66.80 s (928,456 bytes, sha256
`9abe1d656666654c64876f49bcafa6677c9c182636f4cbb279f1e53efab92f68`);
run 2 used `/tmp/hf-3b-diff-run2.json` and exited 0 in 66.88 s (932,158
bytes, sha256 `c1e1157f09ceb1e67e793205e12ac006c1c5e31b76ad776e9652546ff85ae54c`).
Both recorded 318 probes with 231 `match`, 83 `diverge`, 4 `unavailable`, and
0 nondeterministic probes, and 0 per-probe differences in status, candidate
`effect`, candidate `effect_numeric_formats`, or `repeat_consistent` against
`bench/differential-linux-x86_64.json`; `param_scan_decimal_12_places` remained
`diverge`. The committed differential report stayed byte-identical at sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; probe
definitions remained sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`; the
temporary reports were removed after comparison.

### Refreshed scoreboard

`bench/scoreboard-linux-x86_64.py` changed only `CANDIDATE_SHA256` to
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a` and
`CANDIDATE_SIZE_BYTES` to 394,320; `WORKLOADS` remains the ten workloads
(`direct_true_r20`, `direct_sleep005_r10`, `shell_sleep005_r10`,
`parameter_scan_r2`, `export_json`, `export_csv`, `export_markdown`,
`export_asciidoc`, `export_orgmode`, `debug_report`). `python3
bench/scoreboard-linux-x86_64.py --output bench/scoreboard-linux-x86_64.json`
exited 0 in 97.34 s (bound 900 s) with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, temporary directory
`/tmp/hyperfart-scoreboard-hlczds6c` removed, `exit_status: 0`, ten workloads,
and all provenance checks true (`all_checks_passed: true`; candidate size,
sha256, and version; reference size, sha256, version, source commit, clean
checkout, and stripped state). The artifact is 2,407,159 bytes, sha256
`416f03d9c5f7b59491ce13eb7008d176a98d73d4630999db5dea256b4fac0edf`. Host was
`Linux 7.3.8-378.current x86_64` with AMD Ryzen 9 9950X3D, 32 logical CPUs,
gfortran/gcc 15.2.1, valgrind 3.28.1, perf 7.3.11, glibc 2.44,
`perf_event_paranoid = 2`, shared-host load average `1.45 1.46 1.63 2/4579
107567` before and `1.32 1.41 1.59 2/4585 116576` after, captured
2026-12-29T02:58:58Z. Candidate is `bin/hyperfart`, 394,320 bytes, sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`; reference
is unchanged at 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`. The sleep
calibration mean is 0.050554 s (SD 0.000109 s).

| Workload | Tool | Wall mean (sd) s | Wall median s | Total CPU mean s | Parent task-clock mean (sd) s | Derived child CPU mean (sd) s | Parent instructions mean | GNU time RSS mean (sd) B |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | candidate | 0.003969 (0.000156) | 0.003924 | 0.003976 | 0.000986 (0.000142) | 0.002990 (0.000202) | 1,383,859.6 | 3,171,123.2 (42,250.4) |
| `direct_true_r20` | reference | 0.004310 (0.000199) | 0.004264 | 0.004391 | 0.001536 (0.000279) | 0.002855 (0.000412) | 4,910,064.3 | 3,534,438.4 (141,856.1) |
| `direct_sleep005_r10` | candidate | 0.556205 (0.000371) | 0.556096 | 0.005510 | 0.001254 (0.000285) | 0.004256 (0.000360) | 1,012,508.0 | 4,372,889.6 (2,115.2) |
| `direct_sleep005_r10` | reference | 0.556483 (0.000557) | 0.556195 | 0.005935 | 0.002055 (0.000473) | 0.003880 (0.000503) | 3,078,321.0 | 4,372,889.6 (2,115.2) |
| `shell_sleep005_r10` | candidate | 0.591018 (0.001607) | 0.590829 | 0.040266 | 0.002325 (0.000579) | 0.037941 (0.001608) | 2,414,130.2 | 5,813,043.2 (12,181.3) |
| `shell_sleep005_r10` | reference | 0.592490 (0.001057) | 0.592835 | 0.041971 | 0.003104 (0.000617) | 0.038867 (0.001113) | 13,440,472.1 | 5,817,958.4 (9,498.6) |
| `parameter_scan_r2` | candidate | 0.063172 (0.002551) | 0.062314 | 0.002061 | 0.000841 (0.000095) | 0.001219 (0.000177) | 1,005,063.7 | 4,372,070.4 (2,115.2) |
| `parameter_scan_r2` | reference | 0.062588 (0.000141) | 0.062626 | 0.002346 | 0.000936 (0.000145) | 0.001409 (0.000158) | 1,769,469.1 | 4,372,480.0 (2,158.8) |
| `export_json` | candidate | 0.000672 (0.000081) | 0.000646 | 0.000639 | 0.000513 (0.000112) | 0.000127 (0.000131) | 671,913.0 | 3,182,592.0 (44,577.7) |
| `export_json` | reference | 0.000728 (0.000084) | 0.000694 | 0.000698 | 0.000637 (0.000157) | 0.000062 (0.000166) | 762,012.9 | 3,538,534.4 (202,460.6) |
| `export_csv` | candidate | 0.000644 (0.000079) | 0.000615 | 0.000616 | 0.000483 (0.000089) | 0.000133 (0.000114) | 541,506.8 | 3,083,059.2 (103,388.3) |
| `export_csv` | reference | 0.000696 (0.000042) | 0.000696 | 0.000666 | 0.000588 (0.000113) | 0.000078 (0.000116) | 725,190.1 | 3,548,774.4 (187,734.1) |
| `export_markdown` | candidate | 0.000653 (0.000066) | 0.000623 | 0.000620 | 0.000489 (0.000088) | 0.000131 (0.000124) | 507,224.9 | 3,209,625.6 (73,429.0) |
| `export_markdown` | reference | 0.000710 (0.000081) | 0.000689 | 0.000677 | 0.000587 (0.000080) | 0.000090 (0.000106) | 702,430.9 | 3,508,633.6 (179,791.1) |
| `export_asciidoc` | candidate | 0.000656 (0.000066) | 0.000637 | 0.000627 | 0.000510 (0.000124) | 0.000117 (0.000140) | 505,499.1 | 3,248,128.0 (102,372.7) |
| `export_asciidoc` | reference | 0.000687 (0.000034) | 0.000687 | 0.000657 | 0.000484 (0.000077) | 0.000174 (0.000065) | 700,760.6 | 3,482,828.8 (224,837.3) |
| `export_orgmode` | candidate | 0.000638 (0.000035) | 0.000631 | 0.000602 | 0.000492 (0.000087) | 0.000110 (0.000093) | 504,425.7 | 3,205,939.2 (149,976.1) |
| `export_orgmode` | reference | 0.000695 (0.000050) | 0.000679 | 0.000664 | 0.000569 (0.000093) | 0.000096 (0.000097) | 701,477.7 | 3,460,710.4 (186,900.6) |
| `debug_report` | candidate | 0.000472 (0.000045) | 0.000457 | 0.000436 | 0.000422 (0.000010) | 0.000014 (0.000044) | 1,244,586.3 | 3,253,862.4 (103,174.4) |
| `debug_report` | reference | 0.000509 (0.000034) | 0.000502 | 0.000493 | 0.000515 (0.000092) | -0.000022 (0.000097) | 992,937.0 | 3,306,700.8 (63,515.2) |

Candidate before/after means from the increment 3a artifact (sha256
`11c9683af6765afdfb73bdac624916dcdf091d36fe2c4485c4e0468f2a4966dd`) and the
refreshed artifact (sha256
`416f03d9c5f7b59491ce13eb7008d176a98d73d4630999db5dea256b4fac0edf`), with
sample standard deviations in parentheses:

| Workload | Wall before mean (sd) s | Wall after mean (sd) s | Wall delta s | Task-clock before mean (sd) s | Task-clock after mean (sd) s | Task-clock delta s | Instructions before mean (sd) | Instructions after mean (sd) | Instructions delta | RSS before mean (sd) B | RSS after mean (sd) B | RSS delta B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 0.004242 (0.000133) | 0.003969 (0.000156) | -0.000273 | 0.001121 (0.000046) | 0.000986 (0.000142) | -0.000135 | 1,372,518.2 (35,668.0) | 1,383,859.6 (23,029.3) | +11,341.4 | 3,152,281.6 (27,046.0) | 3,171,123.2 (42,250.4) | +18,841.6 |
| `direct_sleep005_r10` | 0.558800 (0.003840) | 0.556205 (0.000371) | -0.002595 | 0.001609 (0.000697) | 0.001254 (0.000285) | -0.000355 | 1,018,679.8 (17,464.3) | 1,012,508.0 (23,852.0) | -6,171.8 | 4,375,347.2 (4,230.3) | 4,372,889.6 (2,115.2) | -2,457.6 |
| `shell_sleep005_r10` | 0.591205 (0.000943) | 0.591018 (0.001607) | -0.000187 | 0.001973 (0.000420) | 0.002325 (0.000579) | +0.000351 | 2,434,733.7 (63,900.7) | 2,414,130.2 (67,436.8) | -20,603.5 | 5,812,224.0 (9,654.4) | 5,813,043.2 (12,181.3) | +819.2 |
| `parameter_scan_r2` | 0.062436 (0.000141) | 0.063172 (0.002551) | +0.000736 | 0.000837 (0.000248) | 0.000841 (0.000095) | +0.000004 | 994,086.8 (12,206.6) | 1,005,063.7 (16,779.4) | +10,976.9 | 4,370,841.6 (1,295.3) | 4,372,070.4 (2,115.2) | +1,228.8 |
| `export_json` | 0.000701 (0.000053) | 0.000672 (0.000081) | -0.000030 | 0.000619 (0.000192) | 0.000513 (0.000112) | -0.000106 | 1,480,298.0 (64,398.7) | 671,913.0 (9,498.9) | -808,385.0 | 3,399,270.4 (107,288.6) | 3,182,592.0 (44,577.7) | -216,678.4 |
| `export_csv` | 0.000696 (0.000058) | 0.000644 (0.000079) | -0.000051 | 0.000696 (0.000125) | 0.000483 (0.000089) | -0.000212 | 1,090,669.1 (32,716.0) | 541,506.8 (6,923.7) | -549,162.3 | 3,386,982.4 (110,219.7) | 3,083,059.2 (103,388.3) | -303,923.2 |
| `export_markdown` | 0.000689 (0.000064) | 0.000653 (0.000066) | -0.000036 | 0.000608 (0.000219) | 0.000489 (0.000088) | -0.000120 | 498,885.1 (6,308.3) | 507,224.9 (7,272.0) | +8,339.8 | 3,221,504.0 (117,168.4) | 3,209,625.6 (73,429.0) | -11,878.4 |
| `export_asciidoc` | 0.000676 (0.000034) | 0.000656 (0.000066) | -0.000020 | 0.000529 (0.000219) | 0.000510 (0.000124) | -0.000019 | 501,553.2 (7,550.5) | 505,499.1 (5,182.5) | +3,945.9 | 3,218,227.2 (77,980.7) | 3,248,128.0 (102,372.7) | +29,900.8 |
| `export_orgmode` | 0.000762 (0.000306) | 0.000638 (0.000035) | -0.000124 | 0.000683 (0.000145) | 0.000492 (0.000087) | -0.000190 | 503,886.4 (6,969.7) | 504,425.7 (6,389.4) | +539.3 | 3,253,043.2 (104,976.3) | 3,205,939.2 (149,976.1) | -47,104.0 |
| `debug_report` | 0.000504 (0.000101) | 0.000472 (0.000045) | -0.000032 | 0.000567 (0.000134) | 0.000422 (0.000010) | -0.000145 | 1,241,735.0 (0.9) | 1,244,586.3 (8.0) | +2,851.3 | 3,233,792.0 (114,007.4) | 3,253,862.4 (103,174.4) | +20,070.4 |

On `export_json`, candidate parent instructions fell from 1,480,298.0
(SD 64,398.7) to 671,913.0 (SD 9,498.9), a change of -808,385.0 (-54.61%);
the refreshed reference mean is 762,012.9 (SD 2,949.8), so the candidate is
90,099.9 instructions (-11.82%) below the reference. Candidate wall mean fell
from 0.000701318 s (SD 0.000052868) to 0.000671768 s (SD 0.000081486), a change
of -0.000029550 s (-4.21%); the refreshed reference wall mean is 0.000728367 s
(SD 0.000084053), so the candidate is 0.000056599 s (-7.77%) below the
reference. Candidate parent task-clock fell from 0.000618833 s (SD 0.000191845)
to 0.000512687 s (SD 0.000112388), a change of -0.000106146 s (-17.15%),
against refreshed reference 0.000636588 s (SD 0.000156772). Candidate GNU-time
RSS changed from 3,399,270.4 B (SD 107,288.6) to 3,182,592.0 B (SD 44,577.7),
-216,678.4 B (-6.37%), against refreshed reference 3,538,534.4 B (SD
202,460.6).

On `export_csv`, candidate parent instructions fell from 1,090,669.1
(SD 32,716.0) to 541,506.8 (SD 6,923.7), a change of -549,162.3 (-50.35%);
the refreshed reference mean is 725,190.1 (SD 2,862.2), so the candidate is
183,683.3 instructions (-25.33%) below the reference. Candidate wall mean fell
from 0.000695580 s (SD 0.000057796) to 0.000644280 s (SD 0.000079047), a change
of -0.000051300 s (-7.38%); the refreshed reference wall mean is 0.000695858 s
(SD 0.000042102), so the candidate is 0.000051578 s (-7.41%) below the
reference. Candidate parent task-clock fell from 0.000695601 s (SD 0.000124688)
to 0.000483105 s (SD 0.000089414), a change of -0.000212496 s (-30.55%),
against refreshed reference 0.000587791 s (SD 0.000113103). Candidate GNU-time
RSS changed from 3,386,982.4 B (SD 110,219.7) to 3,083,059.2 B (SD 103,388.3),
-303,923.2 B (-8.97%), against refreshed reference 3,548,774.4 B (SD
187,734.1). The other eight workload instruction means changed between -0.85%
(`shell_sleep005_r10`) and +1.67% (`export_markdown`) on unchanged code paths,
with wall and task-clock rows above showing shared-host variance; no
superiority claim is made beyond the recorded conditions, host, and load.

F12 is `Closed` in `docs/FINDINGS.md`: under the recorded scoreboard
conditions the candidate `export_json` parent instructions and wall are below
the refreshed reference means, and the shared `export_csv` gap is also closed.
The remaining measured differences in the Phase 3 scoreboard are the
`debug_report` parent instruction mean (candidate 1,244,586.3 versus reference
992,937.0; unchanged code path) and the loader-dominated startup floor covered
by F2's separate profile. Startup workloads `--version` and `--help` remain
absent from the ten-workload scoreboard; the workload set was unchanged, F2's
`bench/performance-profile-report-startup-linux-x86_64.json` remains the
startup measurement record, and any startup workload addition needs a separate
decision or charter.

### Local gates and limits

Final-tree `make clean && make build && make test` on the tree with these
documentation updates exited 0 in 66.80 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)` with no
`skip: leak audit` line, `ok: pty progress rendering, phases, widths, and
visibility`, `ok: differential report consistency: 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic)`, `ok: markdown links and anchors:
7 files, 83 links, 64 anchors`, `ok: option list matches --help: 27 help
options, 30 documented options, 3 documented exceptions`, and `ok:
automatic-unit report probes use stable sleep workloads`. `bin/hyperfart` is
394,320 bytes, sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with those
exact link, anchor, and option counts, and `python3
test/test_probe_definitions.py` exited 0.

Instrument limits: the callgrind numbers use the `-g -Os` debug build, count
parent user-space instructions after VEX IR, cannot see child execution, wall
time, or CPU time, distort syscalls, and attribute inlined optimized lines
approximately; the exact scoreboard workloads contain nondeterministic
measured values so counts vary between runs. The scoreboard derives wall from
`os.posix_spawn` plus `os.wait4` and `time.monotonic_ns()`, which includes
spawn and wait overhead; parent perf counters use `--no-inherit` and user-space
events only, exclude child `true` execution, have no call graph, use perf
task-clock resolution recorded in the artifact, and run unpinned on a shared
host with ten samples and recorded load averages. Derived child CPU mixes two
instruments and separate invocations and is unclamped. GNU time RSS measures
tool-process peak RSS near the inherited floor, and differences within sample
SD are not resolved. The temporary debug builds, baseline source build, dump
programs, corpus file, parity outputs, differential reports, and scoreboard
captures were removed after measurement; the committed scoreboard artifact
records the final-tree provenance and temporary directory removal.

## Debug-report parent-instruction diagnosis

This diagnosis runs on branch `increment-6-debug-report-diagnosis` from `main`
at `6161c01d9f3728a87d57efc6789b39782e037897`. The changed files are
`docs/measurement.md`, `docs/FINDINGS.md`, `docs/hyperfine-parity-plan.md`, and
the new machine-readable record
`bench/performance-profile-debug-report-linux-x86_64.json` (46,023 bytes,
sha256 `6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`).
`STATE.md`, all `src/` files, `test/` files, `Makefile`, `.github/`, the
reference pin, `bench/scoreboard-linux-x86_64.json` (sha256
`416f03d9c5f7b59491ce13eb7008d176a98d73d4630999db5dea256b4fac0edf'),
`bench/accuracy-linux-x86_64.json`, `bench/differential-linux-x86_64.json`
(sha256 `8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`),
and all historical `bench/` artifacts are unchanged. No source change was
made; the diagnosis falsified the report-path hypothesis, as recorded below.

### Hypothesis, falsifier, and result

Hypothesis: report rendering and formatting contribute a material share of the
`debug_report` candidate-parent-instruction excess, and a bounded byte-identical
change in `src/report.f90` can reduce candidate `debug_report` parent
instructions to at or below the reference mean under the recorded conditions.

Falsifier: callgrind and the full-vs-none control show report rendering and
formatting do not account for the excess (the gap remains dominated by runtime,
statistics, environment, or mock-command work), or no byte-identical bounded
change in `src/report.f90` reduces the exact scoreboard `debug_report` parent
instruction mean to at or below 992,937.0.

The falsifier fired on both clauses. The full report output path measured by
the `--style none` control is 214,052 callgrind Ir (16.29% of 1,313,968 Ir) on
the debug build and 193,462.25 native instructions (15.59% of 1,240,825.08) on
the production binary. The native candidate excess over the reference is
247,662.83 instructions (24.94% of the reference mean 993,162.25). The
candidate `--style none` control mean is 1,047,362.83 instructions, which is
54,200.58 instructions above the reference full-report mean 993,162.25 and
54,425.83 above the scoreboard reference mean 992,937.0. Even if the entire
report output path were removed, the candidate would remain above the
reference mean under the recorded conditions, so no byte-identical bounded
change in `src/report.f90` can reach the reference mean. The dominant measured
shares are the dynamic loader, per-iteration environment `setenv`, mock-command
`parse_float_value`, statistics median/outlier work, and command assembly.

### Host, binaries, and commands

Measurements ran on `Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9
9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB, and
`perf_event_paranoid = 2`. Tools were GNU Fortran and GCC 15.2.1 20260604,
GNU Make 4.4.1, Python 3.14.11, GNU strip 2.47.0, valgrind 3.28.1,
callgrind_annotate 3.28.1, and perf 7.3.11. Host load average was
`1.64 1.08 0.73` at perf capture start, `1.64 1.08 0.73` at perf capture end,
and `1.27 1.03 0.72` at artifact capture. Both callgrind and perf used the
following effective environment policy: remove `LC_ALL`, set `LC_NUMERIC=C`,
and keep `LANG=en_DK.utf8` and all other variables inherited, matching
`bench/scoreboard-linux-x86_64.py`. Both used the repository root as working
directory.

The production candidate binary is `bin/hyperfart` at source commit
`6161c01d9f3728a87d57efc6789b39782e037897`, 394,320 bytes, sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`,
version `hyperfart 0.1.0`, built by `make clean && make build`. The reference
production binary is `/tmp/hf-ref-impl/target/release/hyperfine`, 1,390,536
bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
version `hyperfine 2.0.0`, source commit
`c5161524980522320c7d3425e714cc0965a869a5`. The debug build used the recorded
no-strip flags `FFLAGS='-std=f2023 -Wall -Wextra -I src -g -Os'`,
`CFLAGS='-g -Os'`, and `PRODUCTION_LDFLAGS=`, built in 3.97 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:` as
`/tmp/hf-inc6-debug/bin/hyperfart`, 694,784 bytes, sha256
`f8dae732a49263fe3b94c42d54cd7e056b98adc41e84c3135ccce8a1e70fd697`.

Recorded workloads:

```sh
debug_report:      <binary> --debug-mode --warmup 0 --runs 50 --style full 'sleep 0.001'
control_none:      <binary> --debug-mode --warmup 0 --runs 50 --style none 'sleep 0.001'
report1:           <binary> --debug-mode --runs 50 --style full 'sleep 0.001'
report2:           <binary> --debug-mode --runs 50 --style full 'sleep 0.001' 'sleep 0.002'
callgrind:         valgrind --tool=callgrind --callgrind-out-file=<out> /tmp/hf-inc6-debug/bin/hyperfart <workload argv>
callgrind_annotate: callgrind_annotate --inclusive=yes --auto=no --threshold=100 --tree=both <out>
perf_stat:         perf stat --no-inherit -x, -e task-clock:u,cycles:u,instructions:u -- <binary> <workload argv>
```

The temporary measurement drivers ran these commands, wrote the artifact, and
were removed after measurement. The raw callgrind totals for every repeat and
every perf sample for every tool and workload are recorded in the artifact.

### Callgrind attribution and full-vs-none control

Three repeats per workload on the `-g -Os` debug build produced identical
totals within each fixed environment, argv, and working directory (sample SD
0). Callgrind total Ir shifts by a few hundred to a few thousand Ir (up to about
0.4% across the recorded runs) with environment, argv, and working-directory
layout changes through libc string-comparison alignment in loader and
environment handling; the exact workload was measured with the scoreboard
effective-environment policy and the exact scoreboard argv.

| Workload | Repeats (Ir) | Total Ir | Change from `debug_report` |
| --- | --- | ---: | ---: |
| `debug_report` | 1,313,968; 1,313,968; 1,313,968 | 1,313,968 | 0 |
| `debug_report` control `--style none` | 1,099,916; 1,099,916; 1,099,916 | 1,099,916 | -214,052 (-16.29%) |
| `report1` | 1,322,474; 1,322,474; 1,322,474 | 1,322,474 | +8,506 |
| `report2` | 2,235,127; 2,235,127; 2,235,127 | 2,235,127 | +921,159 |

On the exact `debug_report` workload, inclusive Ir, share of 1,313,968, and
call count for the recorded targets:

| Target | Inclusive Ir | Share | Calls |
| --- | ---: | ---: | ---: |
| `_dl_start` | 328,182 | 24.98% | 1 |
| `MAIN__` | 956,261 | 72.78% | 1 |
| `collect_run_samples` | 539,838 | 41.08% | 1 |
| `set_iteration` | 285,855 | 21.76% | 50 |
| `set_process_environment` | 274,888 | 20.92% | 50 |
| `run_mock_command` | 229,728 | 17.48% | 50 |
| `parse_mock_sleep` | 226,178 | 17.21% | 50 |
| `parse_float_value` | 203,078 | 15.46% | 50 |
| `render_report` | 190,249 | 14.48% | 1 |
| `assemble_command_result` | 105,805 | 8.05% | 1 |
| `median` | 84,238 | 6.41% | 11 |
| `render_report_table` | 73,594 | 5.60% | 1 |
| `format_metric_value` | 66,763 | 5.08% | 8 |
| `format_fixed` | 72,795 | 5.54% | 10 |
| `append_retained_report` | 34,022 | 2.59% | 1 |
| `parse_cli` | 33,424 | 2.54% | 1 |
| `write_report_text` | 19,880 | 1.51% | 1 |
| `format_retained_ci_value` | 13,228 | 1.01% | 2 |
| `get_process_environment` | 7,891 | 0.60% | 5 |
| `unset_process_environment` | 4,905 | 0.37% | 1 |
| `count_outliers` | 44,450 | 3.38% | 5 |
| `median_absolute_deviation` | 49,644 | 3.78% | 6 |

Inclusive costs overlap: `MAIN__` contains `collect_run_samples`,
`render_report`, `assemble_command_result`, `parse_cli`, and
`write_report_text`; `collect_run_samples` contains `set_iteration`,
`set_process_environment`, `run_mock_command`, `parse_mock_sleep`, and
`parse_float_value`; `render_report` contains `render_report_table`,
`format_metric_value`, `append_retained_report`, and its metrics helpers;
`format_fixed` is 59,879 Ir over 8 calls from `format_metric_value` and 12,916
Ir over 2 calls from `format_retained_ci_value`. `malloc` is 73,540 Ir (5.60%)
over 1,365 calls and `free` is 50,213 Ir (3.82%) over 1,472 calls across the
process. The report path is `render_report` plus `write_report_text`:
210,129 Ir (15.99%). Removing the metrics.f90 leaves `format_metric_value`
(66,763 Ir) and the 12,916 Ir `format_fixed` call inside
`format_retained_ci_value` leaves an upper bound of 130,450 Ir (9.93%) for
`src/report.f90` source cost; small metrics helpers called by `report.f90` are
included in that bound.

The `--style none` control records zero `render_report` and zero
`write_report_text` calls and 1,099,916 total Ir. Its non-report shares are
`collect_run_samples` 539,838 Ir (49.08%), `set_iteration` 285,855 (25.99%),
`run_mock_command` 229,728 (20.89%), `parse_mock_sleep` 226,178 (20.56%),
`assemble_command_result` 105,805 (9.62%), `median` 84,393 (7.67%), and
`count_outliers` 44,450 (4.04%). The full-vs-none delta is 214,052 Ir
(16.29%). The report rendering and formatting path therefore does not account
for the excess; the exact workload remains dominated by loader, environment,
mock-command parsing, statistics, and command-assembly work outside
`src/report.f90`.

For continuity, `report1` records `render_report` 190,360 Ir (14.39%),
`format_metric_value` 66,799 (5.05%), `append_retained_report` 33,790
(2.56%), and `write_report_text` 19,925 (1.51%). `report2` records two
`render_report` calls totaling 418,204 Ir (18.71%), `format_metric_value`
126,817 (5.67%), `append_retained_report` 80,234 (3.59%), and
`write_report_text` 39,362 (1.76%). These shares match F2's residual
attribution (`render_report` 14.34% on `report1` and 18.58% on `report2`).
The totals differ from F2's increment 5 debug values by -5,598 Ir (-0.42%) on
`report1` and -15,553 Ir (-0.69%) on `report2`; the increment 3b export source
and binary layout changed between the two profiles, and the report code did
not change. `debug_report` and `report1` differ only by the explicit
`--warmup 0` option; the default warmup is 0, and the 8,506 Ir difference is
option parsing plus fixed-layout libc environment-search alignment.

### Perf parent-only counters and full-vs-none control

`perf stat --no-inherit -x,
-e task-clock:u,cycles:u,instructions:u` used 12 alternating pairs per
workload with the effective environment, stdout to `/dev/null`, and the
inherited environment. Even pairs ran candidate first and odd pairs ran
reference first. Task-clock is in seconds after dividing perf's msec output by
1,000; it includes scheduling and syscall time and is quantized by perf's
output resolution. Values are mean ± sample SD [median; min, max] over 12
samples per tool; all 48 raw samples are in the artifact.

| Workload | Tool | Task-clock (ms) | Cycles | Instructions |
| --- | --- | ---: | ---: | ---: |
| `debug_report` | candidate | 0.500 ± 0.066 [0.490; 0.440, 0.680] | 1,032,247.9 ± 108,637.6 [1,085,284.5; 879,675, 1,162,673] | 1,240,825.08 ± 5.07 [1,240,823.5; 1,240,823, 1,240,841] |
| `debug_report` | reference | 0.539 ± 0.064 [0.535; 0.480, 0.700] | 942,131.8 ± 120,488.3 [1,014,228.5; 804,158, 1,070,754] | 993,162.25 ± 414.93 [993,253.5; 992,496, 993,707] |
| `debug_report` `--style none` | candidate | 0.466 ± 0.068 [0.445; 0.390, 0.630] | 795,671.8 ± 86,629.5 [790,284; 705,191, 910,454] | 1,047,362.83 ± 1.11 [1,047,363; 1,047,361, 1,047,365] |
| `debug_report` `--style none` | reference | 0.419 ± 0.056 [0.410; 0.350, 0.570] | 654,055.9 ± 64,032.9 [666,668.5; 523,821, 718,510] | 560,254.25 ± 341.79 [560,169.5; 559,831, 560,998] |

Task-clock is recorded in milliseconds in the table to match the existing
scoreboard convention; perf emitted `msec` and the artifact stores seconds.

Native parent-instruction results:

| Quantity | Value |
| --- | ---: |
| Candidate `debug_report` mean | 1,240,825.08 |
| Reference `debug_report` mean | 993,162.25 |
| Candidate minus reference | +247,662.83 (+24.94% of reference) |
| Candidate `--style none` control mean | 1,047,362.83 |
| Reference `--style none` control mean | 560,254.25 |
| Candidate full-vs-none delta | 193,462.25 (15.59% of candidate exact) |
| Reference full-vs-none delta | 432,908.00 (43.59% of reference exact) |
| Candidate report path below reference report path by | 239,445.75 |
| Candidate control minus reference full-report mean | +54,200.58 |
| Candidate control minus scoreboard reference mean 992,937.0 | +54,425.83 |

The native report-path delta is 193,462.25 instructions, which is smaller than
the 247,662.83-instruction excess. The reference spends 432,908.00
instructions on its own report path and 560,254.25 on its non-report control;
the candidate spends less on reporting (193,462.25) and 487,108.58 more on
non-report work than the reference control. The candidate control mean is
itself above the reference full-report mean, so the report path cannot be the
excess and a bounded `src/report.f90` change cannot reach the reference mean
under the recorded conditions.

### Diagnosis, finding, and decision boundary

The hypothesis is falsified on both clauses. The gap is dominated by work
outside `src/report.f90`: loader startup (`_dl_start` 328,182 Ir, 24.98%),
per-iteration environment setting (`set_iteration` 285,855 Ir, 21.76%;
`set_process_environment` 274,888 Ir, 20.92%), mock-command parsing
(`run_mock_command` 229,728 Ir, 17.48%; `parse_mock_sleep` 226,178 Ir, 17.21%;
`parse_float_value` 203,078 Ir, 15.46%), statistics and outliers (`median`
84,238 Ir, 6.41%; `count_outliers` 44,450 Ir, 3.38%; `median_absolute_deviation`
49,644 Ir, 3.78%), and command assembly (`assemble_command_result` 105,805 Ir,
8.05%). Report rendering and formatting are 15.99% of callgrind Ir and 15.59%
of native instructions; the report.f90-excluding-metrics upper bound is 9.93%
of callgrind Ir. The report-path residual from F2 is measured and does not
account for the excess.

Finding F13 is added to `docs/FINDINGS.md` with owner `implementation`, exact
reproducer commands, trigger, status Open, closure criterion, and this
diagnosis evidence. No source change was made. Closing the gap requires a
charter over the dominant non-report source files (`src/posix.f90`,
`src/main.f90`, `src/cli.f90`, `src/statistics.f90`, `src/outliers.f90`), or a
recorded architect decision that accepts, bounds, or defers the difference.
No output-byte, layout, rounding, warning, color, parity, or readability
tradeoff is proposed because the measured report path cannot close the gap.
The current scoreboard artifact remains
`bench/scoreboard-linux-x86_64.json` (2,407,159 bytes, sha256
`416f03d9c5f7b59491ce13eb7008d176a98d73d4630999db5dea256b4fac0edf`), F12's
evidence pointer is unchanged, and no scoreboard or accuracy refresh was run
because the binary is unchanged.

### Local gates and limits

`make clean && make build && make test` exited 0 in 67.29 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)`
with no `skip: leak audit` line, `ok: pty progress rendering, phases, widths,
and visibility`, `ok: differential report consistency: 318 probes (231 match,
83 diverge, 4 unavailable, 0 nondeterministic)`, `ok: markdown links and
anchors: 7 files, 83 links, 64 anchors`, `ok: option list matches --help: 27
help options, 30 documented options, 3 documented exceptions`, and `ok:
automatic-unit report probes use stable sleep workloads`. The rebuilt
`bin/hyperfart` is 394,320 bytes, sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`, matching
the baseline. Two full differential runs into temporary reports exited 0 in
66.68 s and 66.69 s, both recording 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic) with 0 per-probe differences against
`bench/differential-linux-x86_64.json` on `status`, `effect`,
`effect_numeric_formats`, and `repeat_consistent`; `param_scan_decimal_12_places`
remained `diverge`. The committed differential report stayed sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`, probe
definitions (`test/differential_hyperfine.py`) stayed sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`, and the
temporary reports were removed after comparison. `python3
test/verify_documentation.py ./bin/hyperfart` and `python3
test/test_probe_definitions.py` exited 0, and `git diff --check` exited 0.

Instrument limits: perf counters are parent user-space only; `--no-inherit`
excludes waited descendants and `:u` excludes kernel time; perf has no call
graph, task-clock includes scheduling and syscall time, and perf task-clock
resolution is 0.001 ms. The host is shared and no CPU affinity, frequency, or
cache state is controlled; 12 alternating pairs bound the means under the
recorded conditions. Callgrind counts parent user-space instructions after VEX
IR on the `-g -Os` debug build (694,784 bytes versus 394,320 bytes production),
cannot see child execution or wall or CPU time, distorts syscalls, attributes
inlined optimized code approximately, and shifts by a few hundred to a few
thousand Ir (up to about 0.4% across the recorded runs) with fixed environment,
argv, and working-directory layout through libc string-comparison alignment. The exact scoreboard workload contains nondeterministic measured
values, so native instruction counts vary across samples (candidate SD 5.1 and
reference SD 414.9 over 12 samples); the scoreboard records ten samples per
tool. The full-vs-none report attribution assumes `--style none` removes only
report output work; the control produces zero stdout bytes and calls no
`render_report` or `write_report_text`. The ten-workload scoreboard set remains
unchanged and does not include `--version` or `--help`, which remain covered
by F2's startup profile and are loader-dominated (81.45% `_dl_start` on
`--version` and 77.69% loader inclusive on `--help`). GNU-time RSS measures
tool-process peak RSS near the inherited floor and remains an accepted
instrument limit; no candidate-above-reference RSS gap was recorded in F12's
refreshed scoreboard. Temporary debug builds, callgrind outputs, perf samples,
and differential reports are removed after measurement; only the structured
diagnosis artifact is committed.

## Debug-report iteration-environment skip and artifact refresh

This increment runs on branch `increment-7-debug-report-skip-iteration` from
`main` at `f13739202ea78f8cbc43e2c61ec0a763403057d7`. The changed files are
`src/main.f90`, `test/test_iteration.py`,
`bench/scoreboard-linux-x86_64.py`, refreshed
`bench/scoreboard-linux-x86_64.json`, `bench/accuracy-linux-x86_64.py`,
refreshed `bench/accuracy-linux-x86_64.json`, `docs/measurement.md`,
`docs/FINDINGS.md`, and `docs/hyperfine-parity-plan.md`. `STATE.md`,
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`),
`test/differential_hyperfine.py` (sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`), the
reference pin, `Makefile`, `.github/`, and all frozen historical artifacts are
unchanged. The F13 diagnosis artifact remains 46,023 bytes, sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

### Hypothesis, source change, and falsifier

Hypothesis: in debug mode every setup, prepare, benchmark, conclude, and
cleanup command runs through `run_mock_command` and spawns no child, so the
per-iteration `HYPERFINE_ITERATION` environment updates observed by F13
(285,855 callgrind Ir, 21.76%, 50 `set_process_environment` calls) are
unobservable; gating them off in debug mode reduces `debug_report` parent
instructions to at or below the reference mean while leaving output bytes and
non-debug behavior unchanged. Reference evidence: the pinned reference
`MockExecutor::run_command_and_measure` in
`/tmp/hf-ref-impl/src/benchmark/executor.rs:352` takes `_iteration:
BenchmarkIteration` and does not set or read the process environment. Source
evidence: `src/main.f90` debug branches in `prepare_command_run`,
`run_warmup_phase`, `measure_initial_run`, `collect_run_samples`, and
`finish_command_cycle` call `run_mock_command` and skip every `prepare_child`
and `run_prepared_command` call; no debug path reads `HYPERFINE_ITERATION`
after the skipped updates.

`src/main.f90` now gates the `set_iteration` calls in `run_warmup_phase`,
`measure_initial_run`, and the `collect_run_samples` benchmark loop on
`.not. cmd_opts%debug_mode`. The top-level `get_process_environment` save in
`prepare_command_run` and `restore_iteration` call in `collect_run_samples` are
also gated on `.not. cmd_opts%debug_mode`, with `saved_iteration_out = ''` and
`iteration_present_out = .false.` in debug mode, because no debug path reads
or restores the variable. Non-debug iteration values, warmup prefixes, save
and restore behavior, lifecycle behavior, and `src/posix.f90` are unchanged.
`test/test_iteration.py` adds exact byte assertions for
`--debug-mode --warmup 0 --runs 50 --style full 'sleep 0.001'` (463 bytes,
sha256 `19dbea86f4eb4d18969ae34eb4cd782f682063b3304abb31265c8d5a9d7f1816`),
the invalid `badcmd` debug error (exit 1, empty stdout, exact stderr), and a
debug lifecycle case with parent `HYPERFINE_ITERATION=parent-sentinel` (462
bytes, sha256 `13f24afce452d147885a96b90c3653e6e027ad59c92b1065afc0ecd7fa5c472d`,
exit 0). The new `test/test_iteration.py`
cases pin exact output, error, and lifecycle bytes and exit status; the
absence of the 50 `set_iteration`/`set_process_environment` calls is shown by
callgrind attribution and source audit, not by the test.

Falsifier: the optimization claim is refuted if the refreshed scoreboard
`debug_report` candidate parent instruction mean is not at or below the
reference mean under the recorded conditions, if callgrind does not show the
`set_iteration` and `set_process_environment` removal, or if output bytes,
differential statuses, or the leak audit change. All three checks passed.

### Host, toolchain, builds, and environment policy

Host: Solus 4.9 Serenity with `Linux 7.3.8-378.current x86_64 GNU/Linux`,
AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal`
195,455,324 kB, glibc 2.44, and `perf_event_paranoid = 2`. Toolchain: GNU
Fortran and GCC 15.2.1 20260604, GNU Make 4.4.1, Python 3.14.11, GNU strip
2.47.0, valgrind and callgrind_annotate 3.28.1, and perf 7.3.11. Callgrind and
perf removed `LC_ALL` when present, set `LC_NUMERIC=C`, kept other environment
variables inherited, ran from the repository root, and sent stdout to
`/dev/null`; the host was shared and unpinned. Callgrind load average was
`0.88 0.79 0.74 4/4620 4062` before and `0.88 0.79 0.74 1/4619 4147` after.
Perf load average was `0.92 0.80 0.75 1/4623 4210` before and
`1.25 0.87 0.77 1/4622 4414` after.

Production baseline `make clean && make build` took 3.49 s with 0 warning or
error lines and produced `bin/hyperfart` 394,320 bytes, sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`. Candidate
production `make clean && make build` took 3.52 s with 0 warning or error lines
and produced 394,320 bytes, sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`. The
recorded no-strip debug build flags were
`FFLAGS='-std=f2023 -Wall -Wextra -I src -g -Os'`, `CFLAGS='-g -Os'`, and
`PRODUCTION_LDFLAGS=`; the baseline debug build took 3.97 s with 0 warning or
error lines at `/tmp/hf-inc7-baseline-debug/bin/hyperfart`, 694,792 bytes,
sha256 `beb3a077bad2b0e39d52337d37371bb37e6fa6f101440642ab8a9219fda4efd9`;
the candidate debug build took 4.07 s with 0 warning or error lines at
`/tmp/hf-inc7-candidate-debug/bin/hyperfart`, 695,184 bytes, sha256
`23ca725ca69540d320fc2b97aab456fa26e3ba8806374d54f7f1276ddcd1e967`. Debug
binary hashes include the build path in DWARF data. The reference binary is
`/tmp/hf-ref-impl/target/release/hyperfine`, 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`.

### Callgrind before and after

Three repeats per workload and debug build produced identical totals within
each tool and workload, so sample SD is 0 Ir for all four rows. Commands were
`env -u LC_ALL LC_NUMERIC=C valgrind --tool=callgrind
--callgrind-out-file=<out> <debug-binary> --debug-mode --warmup 0 --runs 50
--style <full|none> 'sleep 0.001'` and `callgrind_annotate --inclusive=yes
--auto=no --threshold=100 --tree=both <out>`.

| Tool and workload | Repeats (Ir) | Total Ir | Change vs baseline |
| --- | --- | ---: | ---: |
| baseline `debug_report` | 1,315,758; 1,315,758; 1,315,758 | 1,315,758 | 0 |
| candidate `debug_report` | 1,021,565; 1,021,565; 1,021,565 | 1,021,565 | -294,193 (-22.36%) |
| baseline `--style none` | 1,102,074; 1,102,074; 1,102,074 | 1,102,074 | 0 |
| candidate `--style none` | 807,554; 807,554; 807,554 | 807,554 | -294,520 (-26.73%) |

Inclusive Ir and calls for the recorded targets:

| Function | baseline `debug_report` | candidate `debug_report` | baseline `--style none` | candidate `--style none` |
| --- | ---: | ---: | ---: | ---: |
| `set_iteration` | 288,227 (50) | 0 (0) | 288,227 (50) | 0 (0) |
| `set_process_environment` | 277,260 (50) | 0 (0) | 277,260 (50) | 0 (0) |
| `collect_run_samples` | 542,201 (1) | 255,664 (1) | 542,201 (1) | 255,664 (1) |
| `run_mock_command` | 229,721 (50) | 229,423 (50) | 229,721 (50) | 229,423 (50) |
| `parse_mock_sleep` | 226,171 (50) | 225,873 (50) | 226,171 (50) | 225,873 (50) |
| `parse_float_value` | 203,071 (50) | 202,773 (50) | 203,071 (50) | 202,773 (50) |
| `median` | 84,238 (11) | 84,238 (11) | 84,393 (11) | 84,393 (11) |
| `count_outliers` | 44,450 (5) | 44,450 (5) | 44,450 (5) | 44,450 (5) |
| `assemble_command_result` | 105,805 (1) | 105,986 (1) | 105,805 (1) | 105,986 (1) |
| `render_report` | 190,259 (1) | 190,586 (1) | 0 (0) | 0 (0) |
| `render_report_table` | 73,594 (1) | 73,744 (1) | 0 (0) | 0 (0) |
| `append_retained_report` | 34,032 (1) | 34,120 (1) | 0 (0) | 0 (0) |
| `write_report_text` | 20,487 (1) | 20,487 (1) | 0 (0) | 0 (0) |
| `format_metric_value` | 66,763 (8) | 66,832 (8) | 0 (0) | 0 (0) |
| `_dl_start` | 328,184 (1) | 328,170 (1) | 328,184 (1) | 328,170 (1) |
| `MAIN__` | 958,182 (1) | 664,003 (1) | 744,498 (1) | 449,992 (1) |

`set_iteration` and `set_process_environment` drop from 50 calls to 0 on both
workloads. The measured debug_report reduction of 294,193 Ir exceeds F13's
285,855 Ir set_iteration attribution by 8,338 Ir, from removing the
`get_process_environment` save, the `unset_process_environment` restore
(4,905 Ir in F13), and small code-layout changes. Remaining debug_report
attribution is `_dl_start` 328,170 Ir (32.12%), `MAIN__` 664,003 (65.00%),
`collect_run_samples` 255,664 (25.03%), `run_mock_command` 229,423 (22.45%),
`parse_mock_sleep` 225,873 (22.11%), `parse_float_value` 202,773 (19.85%),
`render_report` 190,586 (18.66%), `assemble_command_result` 105,986 (10.37%),
`median` 84,238 (8.25%), `count_outliers` 44,450 (4.35%), and
`render_report_table` 73,744 (7.22%). The full-vs-none delta is 214,011 Ir
(20.95%) after the change, versus 213,684 Ir (16.24%) before.

### Native perf before and after

Commands were `env -u LC_ALL LC_NUMERIC=C perf stat --no-inherit -x,
-e task-clock:u,cycles:u,instructions:u -- <binary> --debug-mode --warmup 0
--runs 50 --style <full|none> 'sleep 0.001'`, with stdout to `/dev/null`.
Twelve alternating pairs were run for baseline versus candidate and twelve
fresh alternating pairs for candidate versus reference per workload; even pairs
ran the first listed binary first and odd pairs reversed the order. Values are
mean ± sample SD [median; min, max] over 12 samples per binary. Task-clock is
shown in milliseconds; perf emitted msec.

| Workload | Binary | Task-clock ms | Cycles | Instructions |
| --- | --- | ---: | ---: | ---: |
| `debug_report` | baseline | 0.503 ± 0.067 [0.480; 0.450, 0.650] | 1,007,475.2 ± 78,147.7 [997,098.5; 883,345, 1,213,234] | 1,241,502.75 ± 1.48 [1,241,502; 1,241,501, 1,241,505] |
| `debug_report` | candidate | 0.472 ± 0.052 [0.450; 0.430, 0.610] | 863,675.8 ± 80,133.8 [887,327.5; 761,686, 980,282] | 964,047.42 ± 8.75 [964,045; 964,044, 964,075] |
| `debug_report` | candidate (reference pair) | 0.475 ± 0.043 [0.470; 0.420, 0.550] | 885,315.9 ± 84,315.4 [889,511; 757,693, 981,250] | 964,044.92 ± 0.79 [964,045; 964,044, 964,046] |
| `debug_report` | reference | 0.544 ± 0.040 [0.530; 0.500, 0.620] | 970,145.1 ± 100,060.4 [997,465; 817,529, 1,111,373] | 993,182.33 ± 332.98 [993,161.5; 992,661, 993,649] |
| `debug_report` `--style none` | baseline | 0.445 ± 0.028 [0.445; 0.420, 0.510] | 792,674.7 ± 59,170.0 [787,385.5; 724,239, 939,853] | 1,048,040.50 ± 0.90 [1,048,041; 1,048,039, 1,048,042] |
| `debug_report` `--style none` | candidate | 0.463 ± 0.042 [0.465; 0.400, 0.520] | 672,770.5 ± 107,674.5 [625,167.5; 588,953, 947,929] | 770,294.67 ± 1.37 [770,294; 770,293, 770,297] |
| `debug_report` `--style none` | candidate (reference pair) | 0.454 ± 0.060 [0.445; 0.380, 0.540] | 688,334.7 ± 78,151.2 [692,968; 579,923, 799,011] | 770,294.33 ± 1.44 [770,294.5; 770,292, 770,297] |
| `debug_report` `--style none` | reference | 0.424 ± 0.041 [0.410; 0.380, 0.520] | 623,137.5 ± 60,254.7 [628,112.5; 534,287, 722,391] | 560,054.75 ± 310.28 [559,965; 559,661, 560,632] |

Candidate `debug_report` parent instructions changed from 1,241,502.75 ± 1.48
to 964,047.42 ± 8.75, a change of -277,455.33 (-22.35%). Candidate is
29,134.92 instructions (-2.93%) below the fresh reference mean 993,182.33
± 332.98 and 28,874.0 below the refreshed scoreboard reference mean 992,921.4.
Candidate `--style none` instructions changed from 1,048,040.50 ± 0.90 to
770,294.67 ± 1.37 (-277,745.83, -26.50%), still 210,239.9 above the reference
control mean 560,054.75. The candidate full-vs-none instruction delta is
193,752.75 (20.10% of candidate exact) versus reference 433,127.58 (43.61%).
Task-clock sample dispersion is large on the shared host; the candidate mean
is below the fresh reference mean on the full workload and within sample SD on
the control, so task-clock is not used as the closure signal.

### Output parity, gates, and differential runs

Output parity between baseline `b3fea464...` and candidate `ce7b966c...`
compared exit status, stdout, and stderr bytes for `debug_report`, `report1`,
`report2`, `--version`, `--help`, debug `--metrics all`, invalid
`badcmd` and `sleep nope` debug commands, and debug lifecycle commands with
parent `HYPERFINE_ITERATION=parent-sentinel` and with `--metrics all`; all ten
fixtures matched. Deterministic five-export files matched: CSV 346 bytes,
Markdown 111, AsciiDoc 111, and org-mode 111 were byte-identical; JSON was
equal after normalizing only top-level `start_time`. Baseline and candidate
debug report bytes are 463 bytes sha256
`19dbea86f4eb4d18969ae34eb4cd782f682063b3304abb31265c8d5a9d7f1816`; lifecycle
report bytes are 462 bytes sha256
`13f24afce452d147885a96b90c3653e6e027ad59c92b1065afc0ecd7fa5c472d`.

`make clean && make build && make test` after the source and test change exited
0 in 67.75 s with 0 lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`,
`passed: leak audit (11 cases)` with no skip line, `ok: pty progress rendering,
phases, widths, and visibility`, and `ok: differential report consistency: 318
probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic)`. Existing
iteration and lifecycle integration cases passed on the candidate. Two full
differential runs used the recorded reference provenance flags into
`/tmp/hf-inc7-diff-run1.json` and `/tmp/hf-inc7-diff-run2.json`:

```sh
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/hf-inc7-diff-run1.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

Run 1 exited 0 in 66.83 s (931,592 bytes, sha256
`d4945030b6c4254b078bcb8c3c87aaed3c948a92635aa7a79bc14c11eb64cfb8`); run 2
exited 0 in 66.71 s (930,600 bytes, sha256
`44d4b4b2c532ac33d808e864640f4173346417da79ab170e2068990d520e81b4`). Both
recorded 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic) with 0 per-probe differences against
`bench/differential-linux-x86_64.json` on `status`, `effect`,
`effect_numeric_formats`, and `repeat_consistent`; the temporary reports were
removed after comparison. The committed report sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c` and probe
definitions sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6` are
unchanged.

### Refreshed scoreboard

`bench/scoreboard-linux-x86_64.py` updated only `CANDIDATE_SHA256` to
`ce7b966c...` and `CANDIDATE_SIZE_BYTES` to 394,320; `WORKLOADS` remains ten.
`python3 bench/scoreboard-linux-x86_64.py --output
bench/scoreboard-linux-x86_64.json` exited 0 in 97.28 s (bound 900 s) with
`failures: []`, `aborted: false`,
`temporary_directory_removed: true`, `exit_status: 0`, ten workloads, and all
provenance checks true (`all_checks_passed: true`; candidate size, sha256, and
version; reference size, sha256, version, source commit, clean checkout, and
stripped state). The artifact is 2,408,060 bytes, sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`. Host load
average was `1.25 1.07 0.88 2/4621 66515` before and `1.01 1.01 0.88 2/4619
75524` after, captured 2026-12-29T07:57:16Z.

| Workload | Tool | Wall mean (sd) s | Wall median s | Parent task-clock mean (sd) s | Parent instructions mean (sd) | GNU time RSS mean (sd) B |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | candidate | 0.004106868 (0.000308739) | 0.004006135 | 0.001091408 (0.000221307) | 1,385,732.1 (35,943.7) | 3,196,518.4 (65,740.5) |
| `direct_true_r20` | reference | 0.004328683 (0.000302958) | 0.004244705 | 0.001507179 (0.000300518) | 4,923,036.6 (9,688.9) | 3,595,468.8 (49,295.9) |
| `direct_sleep005_r10` | candidate | 0.557020574 (0.000765700) | 0.557088986 | 0.001520495 (0.000197941) | 1,022,641.1 (26,947.1) | 4,372,480.0 (2,158.8) |
| `direct_sleep005_r10` | reference | 0.558943718 (0.001835522) | 0.559291742 | 0.002110744 (0.000435319) | 3,085,638.8 (10,068.4) | 4,373,299.2 (1,978.6) |
| `shell_sleep005_r10` | candidate | 0.592027737 (0.001227221) | 0.591897245 | 0.002167798 (0.000438083) | 2,468,295.1 (63,305.4) | 5,804,032.0 (10,033.1) |
| `shell_sleep005_r10` | reference | 0.592537068 (0.001574707) | 0.592531742 | 0.003822447 (0.000569350) | 13,454,614.0 (25,066.4) | 5,804,441.6 (7,589.6) |
| `parameter_scan_r2` | candidate | 0.062249921 (0.000157425) | 0.062227356 | 0.000733265 (0.000083606) | 1,001,793.2 (12,962.5) | 4,371,251.2 (1,727.0) |
| `parameter_scan_r2` | reference | 0.062401066 (0.000180453) | 0.062430705 | 0.000909861 (0.000135208) | 1,772,840.7 (6,701.7) | 4,371,251.2 (1,727.0) |
| `export_json` | candidate | 0.000687572 (0.000011129) | 0.000686121 | 0.000531554 (0.000067714) | 678,110.3 (10,167.1) | 3,126,476.8 (98,532.2) |
| `export_json` | reference | 0.000742917 (0.000033836) | 0.000732262 | 0.000526983 (0.000050279) | 763,000.6 (2,939.1) | 3,594,240.0 (39,204.3) |
| `export_csv` | candidate | 0.000692273 (0.000032626) | 0.000688317 | 0.000481276 (0.000059014) | 540,511.8 (7,067.5) | 2,990,489.6 (101,650.0) |
| `export_csv` | reference | 0.000738251 (0.000027149) | 0.000733392 | 0.000524975 (0.000032228) | 725,585.9 (2,307.0) | 3,608,985.6 (44,302.9) |
| `export_markdown` | candidate | 0.000681002 (0.000014098) | 0.000682657 | 0.000463634 (0.000035370) | 504,332.6 (6,264.0) | 3,239,116.8 (104,798.6) |
| `export_markdown` | reference | 0.000717223 (0.000026706) | 0.000715597 | 0.000510118 (0.000038984) | 702,727.3 (2,077.4) | 3,597,107.2 (44,149.1) |
| `export_asciidoc` | candidate | 0.000688646 (0.000016041) | 0.000685176 | 0.000523419 (0.000076268) | 504,859.6 (6,667.4) | 3,237,888.0 (70,767.2) |
| `export_asciidoc` | reference | 0.000742042 (0.000018819) | 0.000738511 | 0.000570716 (0.000038163) | 701,094.3 (2,936.8) | 3,606,118.4 (26,134.6) |
| `export_orgmode` | candidate | 0.000683012 (0.000044407) | 0.000670662 | 0.000509691 (0.000067901) | 510,127.2 (5,457.8) | 3,248,128.0 (96,079.1) |
| `export_orgmode` | reference | 0.000738217 (0.000040984) | 0.000743211 | 0.000520021 (0.000063390) | 704,029.3 (2,524.7) | 3,599,155.2 (55,730.0) |
| `debug_report` | candidate | 0.000448802 (0.000042517) | 0.000431838 | 0.000493053 (0.000059751) | 964,370.8 (13.1) | 3,264,102.4 (94,404.7) |
| `debug_report` | reference | 0.000538335 (0.000032293) | 0.000523257 | 0.000592758 (0.000062244) | 992,921.4 (336.0) | 3,326,771.2 (49,710.1) |

On `debug_report`, candidate parent instructions changed from 1,244,586.3
(SD 8.0) to 964,370.8 (SD 13.1), a change of -280,215.5 (-22.51%); the
refreshed reference mean is 992,921.4 (SD 336.0), so the candidate is 28,550.6
instructions (-2.87%) below reference. Candidate wall fell from 0.000472253 s
(SD 0.000045365) to 0.000448802 s (SD 0.000042517), below refreshed reference
0.000538335 s (SD 0.000032293); candidate task-clock is 0.000493053 s (SD
0.000059751) versus reference 0.000592758 s (SD 0.000062244), and candidate
GNU-time RSS is 3,264,102.4 B versus reference 3,326,771.2 B. `export_json`
candidate parent instructions are 678,110.3 (SD 10,167.1) versus reference
763,000.6 (SD 2,939.1), and wall 0.000687572 s versus 0.000742917 s;
`export_csv` candidate instructions are 540,511.8 (SD 7,067.5) versus
reference 725,585.9 (SD 2,307.0), and wall 0.000692273 s versus 0.000738251 s.
Both export rows remain at or below reference, so F12 closure evidence stands
with the refreshed scoreboard pointer.

### Refreshed accuracy and F14 script fix

The pre-fix `bench/accuracy-linux-x86_64.py` failed on current `main` because
`SCOREBOARD_SHA256` was pinned to the increment 2a scoreboard
`3b4269ba...`, `CANDIDATE_SHA256`/`CANDIDATE_SIZE_BYTES` were pinned to the
390,192-byte binary `66b3a36a...`, and the
`git diff e5c0ab0..HEAD -- src test Makefile .github` empty assertion could
not hold after increment 3b changed `src/export.f90` and increment 7 changes
`src/main.f90` and tests. On `main` at `f137392`, the pre-fix
`collect_host_baseline_status` recorded three failures:
`host_baseline_status.sha256` (observed `416f03d9...` versus expected
`3b4269ba...`), `host_baseline_status.git_diff` (`source/build tree differs
from base: src/export.f90`), and `host_baseline_status.satisfied`. The script
records `structure.host_baseline_status` failures when
`artifact_sha256_matches` or `satisfies_phase_2_host_baseline_refresh` is not
true and exits 1 when `failures` is nonempty; the reproducer was `python3
bench/accuracy-linux-x86_64.py --output <tmp>` on current `main` with the
pre-fix constants. This dev-tooling defect is recorded as finding F14.

The bounded fix updates `SCOREBOARD_SHA256` to
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800` and the
candidate constants to `ce7b966c...` / 394,320, removes
`HOST_BASELINE_COMMIT`, `HOST_BASELINE_BASE_COMMIT`, the commit-interval
`git diff` check, and `source_unchanged_from_base`, and replaces them in
`collect_host_baseline_status` with a current-state check. That check requires
the scoreboard on disk to match `SCOREBOARD_SHA256`; the scoreboard candidate
provenance and metadata sha256 and size to match the candidate constants; the
scoreboard `all_checks_passed` to be true; and the recorded host fields,
candidate provenance, and reference provenance to be present. It records
`repo_head_commit_at_run_time`, `repo_branch_at_run_time`,
`repo_worktree_status_at_run_time`, `repo_worktree_clean_at_run_time`, and
`candidate_source_commit_note`, and keeps failure recording for every missing
or mismatched condition and for an unsatisfied status. Measurement, Phase 3
logic, workloads, and other script behavior are unchanged.

`python3 bench/accuracy-linux-x86_64.py --output
bench/accuracy-linux-x86_64.json` exited 0 in 45.23 s (artifact `harness`
duration 45.19 s; bound 600 s) with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, `exit_status: 0`, provenance
`all_checks_passed: true` with candidate 394,320 bytes sha256
`ce7b966c...`, and `phase3_input.source_artifact_sha256`
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800` equal to the
refreshed scoreboard sha256. The `host_baseline_status` checks
`host_fields_present`, `candidate_provenance_present`,
`reference_provenance_present`, `candidate_sha256_matches`,
`candidate_size_matches`, and `scoreboard_provenance_all_checks_passed` are all
true, `artifact_sha256_matches` is true,
`satisfies_phase_2_host_baseline_refresh` is true,
`repo_head_commit_at_run_time` is
`d466031e34ec0372cbe37cbbdc961d9b45ef88f7`, `repo_branch_at_run_time` is
`increment-7-debug-report-skip-iteration`,
`repo_worktree_status_at_run_time` is empty, and
`repo_worktree_clean_at_run_time` is true. The artifact records
`candidate_source_commit_note`: candidate identity is established by expected
size 394,320 bytes and sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`, and
`repo_head_commit_at_run_time` is not the candidate source commit when the
worktree is dirty. Host kernel is `7.3.8-378.current`, load average was
`3.57 2.33 1.47 4/4673 120` before and `2.42 2.21 1.46 3/4663 1229` after,
and the artifact is 760,214 bytes, sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`.

Correction record: the initial increment 7 accuracy run recorded HEAD
`f13739202ea78f8cbc43e2c61ec0a763403057d7` because it ran before the source
and test changes were committed, so that HEAD was the branch base and not the
candidate source commit. Commit `76a2eb77b118ec833dd439a5d2c45ae49a6bd0e2`
added `src/main.f90` and `test/test_iteration.py`; the accuracy script was then
updated to record `repo_head_commit_at_run_time`, `repo_branch_at_run_time`,
`repo_worktree_status_at_run_time`, `repo_worktree_clean_at_run_time`, and
`candidate_source_commit_note` in commit
`d466031e34ec0372cbe37cbbdc961d9b45ef88f7`. `bin/hyperfart` was rebuilt from
the clean commit `d466031e34ec0372cbe37cbbdc961d9b45ef88f7` with
`make clean && make build`, produced 394,320 bytes sha256 `ce7b966c...`,
and the accuracy script was rerun on that clean tree in 45.23 s (artifact
duration 45.19 s; bound 600 s). The corrected artifact therefore records HEAD
`d466031e34ec0372cbe37cbbdc961d9b45ef88f7`, which contains the candidate
source, a clean worktree, and candidate identity by size and sha256; the docs
and artifact commit that follows changes no source, test, or binary file.

### Findings, gates, and limits

F13 is closed: the refreshed scoreboard `debug_report` candidate parent
instruction mean 964,370.8 ± 13.1 is below the reference mean 992,921.4 ± 336.0
under the recorded conditions, and the fresh perf candidate mean 964,047.42
± 8.75 is below the fresh reference mean 993,182.33 ± 332.98. Output bytes,
differential statuses, repeat consistency, and the leak audit are unchanged.
F14 is closed by the bounded accuracy-script fix and refreshed run above.
Remaining debug_report cost is dominated by loader startup, mock-command
parsing (`run_mock_command`, `parse_mock_sleep`, `parse_float_value`),
statistics and outliers, command assembly, and report rendering.

Instrument limits: callgrind counts parent user-space instructions after VEX
IR on the `-g -Os` debug builds, cannot see child execution or wall or CPU
time, distorts syscalls, attributes inlined optimized code approximately, and
shifts with environment, argv, and working-directory layout. Native perf
counters are parent user-space only, exclude kernel time and waited
descendants, have no call graph, use perf task-clock resolution 0.001 ms, and
run unpinned on a shared host; task-clock rows show sample dispersion but
instruction rows are stable. The scoreboard derives wall from spawn plus
wait4, uses ten samples per tool, measures GNU-time RSS near the inherited
floor, and does not include `--version` or `--help`. The accuracy suite remains
manual and asserts no accuracy threshold. The new debug-mode regression test
executes three invocations with no child spawns and adds under 0.01 s measured
by `/usr/bin/time`; expected CI time change is near 0 s because no Makefile,
CI job, or workflow file changed. Temporary debug builds, callgrind and perf
outputs, parity files, differential reports, and temporary accuracy directories
are removed; only the refreshed scoreboard and accuracy artifacts are
committed.

## Increment 8 record: phase 3 dispositions and decimal property and round-trip tests

This increment runs on branch `increment-8-phase3-dispositions-roundtrip-tests`
from `main` at `ec31f983d7bcfdee811edaa4384cb52f80aa5217`. Changed files:
`test/test_export.f90`, new `test/test_export_roundtrip.py`, `Makefile` (one
new `python3 test/test_export_roundtrip.py ./$(BIN_DIR)/hyperfart` invocation
in the `test` target), `docs/measurement.md`, `docs/FINDINGS.md`, and
`docs/hyperfine-parity-plan.md`. `src/`, `bench/`, `.github/`, `STATE.md`,
`README.md`, `docs/usage.md`, `docs/output.md`, and `docs/compatibility.md`
are unchanged.

Post-merge CI verification on `main`: `gh run view 52479355305` reported
`conclusion: success` for merge commit
`9bd3d5526c74f9a07b5f46a1affa924fdd24fd11` (08:12:22Z to 08:14:23Z, 121 s),
and `gh run view 52479368108` reported `conclusion: success` for ledger commit
`ec31f983d7bcfdee811edaa4384cb52f80aa5217` (08:12:26Z to 08:14:23Z, 117 s).
Baseline artifact hashes before and after the increment: `bin/hyperfart`
394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bench/scoreboard-linux-x86_64.json` 2,408,060 bytes sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` 760,214 bytes sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
`bench/performance-profile-debug-report-linux-x86_64.json` sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

Phase 3 remaining-gap dispositions are recorded as F15 through F18 in
`docs/FINDINGS.md`. F15 records the export workload parent syscall counts in
`3bdaf18d...`: candidate totals exceed reference on all five export workloads
(`export_json` 126 versus 120, `export_csv` 125 versus 118, `export_markdown`
candidate traces 126 and 125 versus 118, `export_asciidoc` 125 versus 118, and
`export_orgmode` candidate traces 125 and 126 versus 118); the two markdown and
org-mode workloads varied by one `read` across traces, while `export_json`,
`export_csv`, and `export_asciidoc` were identical across traces. The pattern
is runtime startup initialization (more `mmap`, `newfstat`, `newfstatat`,
`rt_sigaction`, `rt_sigprocmask`, `ioctl`, and `time`; fewer other calls),
candidate wall is below reference on all five export workloads, valgrind lackey
distorts syscall cost, and no bounded source change to the runtime startup
calls has been identified; the disposition is an accepted tradeoff with
closure criterion recorded in F15. F16 records the loader-dominated `--version`
(`_dl_start` inclusive 81.45%) and `--help` (loader inclusive 77.69%) paths as
an accepted limit. F17 records the GNU time tool-process peak RSS
inherited-parent floor as an accepted instrument limit; candidate mean is at or
below reference on all ten workloads in `3bdaf18d...`, with ratio 1.000 on
`parameter_scan_r2`, 0.999813 on `direct_sleep005_r10`, 0.999929 on
`shell_sleep005_r10`, and 0.829 to 0.902 on the other seven workloads. F18 is
closed as not reproduced in the refreshed artifact: candidate
`parameter_scan_r2` wall is 0.062249921 ± 0.000157425 s versus reference
0.062401066 ± 0.000180453 s, and candidate median is 0.062227356 s versus
reference 0.062430705 s.

The new deterministic Fortran property test `test_decimal_property_corpus` in
`test/test_export.f90` uses the xorshift64 generator with shifts 13, 7, and 17
and fixed seed `88172645463325252`. It checks 32 explicit edge values and 2,048
pseudo-random finite binary64 bit patterns, 2,080 values total, with 994
negative random values. The explicit edges are negative zero, positive and
negative smallest subnormal (`5e-324`), positive and negative minimum normal
(`2.2250738585072014e-308`), positive and negative maximum finite double
(`1.7976931348623157e308`), `9.6`, `9.999999999999998`,
`0.9999999999999999`, `1e-7`, `1e16`, `1e20`, positive and negative `2^-645`,
`1e-5` with both nearest neighbours, `1e16` with both nearest neighbours,
`1e15`, `1e-6`, `1e-4`, the 12-decimal parameter-scan values
`0.000000000001`, `0.123456789012`, `0.123456789013`, `0.999999999999`,
`1.000000000001`, `-0.123456789012`, and `9.999999999999`, positive zero, and
`1.0`. For every value the test parses both `format_number` and
`format_display_number` output back with list-directed input and compares exact
binary64 bits; checks the negative-zero sign separately; checks JSON number
grammar with no `NaN`, `Inf`, `D` exponent, leading `+`, or uppercase `E`;
checks that JSON exponent notation occurs exactly when the decimal exponent is
below `-5` or at least 16; and checks display output has no exponent form, no
`NaN`/`Inf`, and the expected sign policy. The test prints
`ok: decimal property corpus: xorshift64 seed 88172645463325252, 2080 values
(32 explicit + 2048 random finite binary64 patterns), 994 negative random
values` and took 0.04 s measured by `/usr/bin/time`.

The new cross-format test `test/test_export_roundtrip.py` runs the binary in
`--debug-mode -r 1 --style none` with all five export paths in three bounded
invocations: a small-value group with negative zero, smallest subnormal,
minimum normal, notation-threshold neighbours around `1e-5`, 12-decimal values,
and `2^-645` (15 values); a medium and large group with `9.6`,
`9.999999999999998`, `1e-4`, `1e15`, `1e16` with both nearest neighbours,
`1e20`, maximum double, and `9.999999999999` (10 values); and a random group
with `12.345678` plus 16 pseudo-random six-decimal values generated by Python
`random.Random(20261229)` from 17 `randint(-100000000, 100000000)` draws in the
range [-100, 100] (17 values; 42 values total). JSON is parsed with the Python
standard library and a rejecting `parse_constant`; numeric fields must be
finite, measurement values and summary median, min, and max must round-trip to
the exact binary64 bits of the input decimal value, negative zero keeps its
sign in measurement, median, min, and max, single-run `stddev` is `null`, and
the summary mean for negative zero is the reference `+0.0`. CSV columns and
row counts match the 13-column header and command count; time unit is `s`,
memory unit is `B`, single-run stddev fields are empty per the documented
policy, time wall mean, median, min, and max round-trip to exact bits (mean is
`+0.0` for negative zero), and memory fields are zero. Markdown, AsciiDoc, and
org-mode tables have four columns and the expected data row count; command
cells preserve the exact command text; units match across the three formats;
mean cells match cross-format and match the unit-selected fixed display
formatting (`3` decimals for `s`, `1` decimal otherwise); change and factor
cells match across the three formats; maximum double renders its full
309-digit fixed mean in the `s` group without truncation; and subnormal,
negative zero, and notation-edge command cells remain intact. Observed
markup display policy: the small group selects `ns`, so the smallest subnormal
displays `0.0`, and the negative-zero markup mean displays `0.0` because the
mean statistic is `+0.0` while the command cell, JSON measurement/median/min/max,
and CSV median/min/max preserve the negative-zero sign; the debug sleep parser
accepts `-0.0` and preserves its sign in the parsed value. The test prints
`ok: export round-trip checks: JSON, CSV, Markdown, AsciiDoc, org-mode; 42
values across 3 invocations; explicit edges, 12-decimal values, notation
thresholds, and 16 pseudo-random values from seed 20261229` and took 0.02 s
measured by `/usr/bin/time`.

Local gates after the documentation update: `make clean && make build && make
test` exited 0 in 68.85 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)` with no skip
line, the PTY progress markers, the 318-probe differential marker (231 match,
83 diverge, 4 unavailable, 0 nondeterministic), the new property line, and the
new round-trip line. `bin/hyperfart` remained 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`; the
scoreboard, accuracy, differential, and profile hashes remained as listed
above. `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7
files, 88 links, 69 anchors; 27 help options, 30 documented options, 3
documented exceptions; and the 318-probe differential line. `python3
test/test_probe_definitions.py` exited 0, and `git diff --check` exited 0.
Measured added test time is 0.06 s combined (0.04 s Fortran plus 0.02 s
Python), so expected CI time change is about 0.1 s with no workflow or job
change, below the 2–7 s expectation.

## Increment 9 record: phase 5 ergonomics (man page, completions, install)

This increment runs on branch `increment-9-phase5-ergonomics` from `main` at
`6bb048ca5be0edfbe1f877fb305e0454c7607bab`. Changed files: new
`doc/hyperfart.1`, new `doc/completions/hyperfart.bash`,
`doc/completions/hyperfart.zsh`, and `doc/completions/hyperfart.fish`,
`Makefile` (`PREFIX ?= /usr/local`, `DESTDIR ?=`, an `install` target, and one
`sh test/test_install.sh ./$(BIN_DIR)/hyperfart` invocation in the `test`
target), `test/verify_documentation.py` (new man-page and completion
consistency check with existing checks unchanged), new `test/test_install.sh`,
`README.md` (Install section), `docs/hyperfine-parity-plan.md`, and
`docs/measurement.md`. `src/`, `bench/`, `.github/`, `STATE.md`,
`docs/usage.md`, `docs/output.md`, `docs/compatibility.md`, `docs/FINDINGS.md`,
`test/differential_hyperfine.py`, and all existing test files except the
extended `test/verify_documentation.py` are unchanged.

Post-merge CI verification on `main`: `gh run view 52481252201` reported
`conclusion: success` for merge commit
`6e11d6b223c307a708408079cb75c252bc2bba11` (118 s), and `gh run view
52481262593` reported `conclusion: success` for ledger commit
`6bb048ca5be0edfbe1f877fb305e0454c7607bab` (124 s). Baseline artifact hashes
before and after the increment: `bin/hyperfart` 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bench/scoreboard-linux-x86_64.json` 2,408,060 bytes sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` 760,214 bytes sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
`bench/performance-profile-debug-report-linux-x86_64.json` sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

Before the extension, `python3 test/verify_documentation.py ./bin/hyperfart`
reported 7 files, 88 links, 69 anchors; 27 help options, 30 documented options,
3 documented exceptions; and 318 probes. `doc/hyperfart.1` adds a valid roff
man page with `.TH HYPERFART 1` and the required sections NAME, SYNOPSIS,
DESCRIPTION, OPTIONS, EXIT STATUS, ENVIRONMENT, EXAMPLES, and SEE ALSO. Option
coverage is all 27 public long options from `--help` plus `-S` and `-N`, with
the full short-option aliases described in the OPTIONS section; hidden and
removed options are absent. `groff -man -Tutf8 doc/hyperfart.1` exited 0 and
`man -l doc/hyperfart.1` rendered all eight headings. The bash, zsh, and fish
completion files cover all 27 public long options and all 17 public short
options and contain no hidden or removed options; the zsh file starts with
`#compdef hyperfart`. `bash -n` and `zsh -n` exited 0; fish is not installed on
the host, so `test/test_install.sh` prints the explicit marker
`skip: fish completion syntax (fish not installed)`.

The `install` target depends on `build`, defaults to `PREFIX=/usr/local` and
empty `DESTDIR`, and writes `$(DESTDIR)$(PREFIX)/bin/hyperfart` mode 0755,
`$(DESTDIR)$(PREFIX)/share/man/man1/hyperfart.1` mode 0644,
`$(DESTDIR)$(PREFIX)/share/bash-completion/completions/hyperfart` mode 0644,
`$(DESTDIR)$(PREFIX)/share/zsh/site-functions/_hyperfart` mode 0644, and
`$(DESTDIR)$(PREFIX)/share/fish/vendor_completions.d/hyperfart.fish` mode 0644.
`sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s measured by
`/usr/bin/time -f 'elapsed=%e'`. It staged
`make install DESTDIR="$stage" PREFIX=/usr` into a `mktemp -d` directory with a
cleanup trap, checked exit 0, all five paths and modes, byte identity with the
source binary, man page, and three completions, installed binary `--version`
output `hyperfart 0.1.0`, installed binary `--help` exit 0 with usage, repeat
install idempotence, bash and zsh syntax, the fish skip marker, and printed
`passed: install target checks`. A separate staged invocation with
`DESTDIR="$tmp" PREFIX=/opt/hyperfart` installed the same five files under
`$tmp/opt/hyperfart`, and that staged binary reported `hyperfart 0.1.0`. The
staged file list for `PREFIX=/usr` was:

| Installed path | Mode | Source |
|---|---|---|
| `$stage/usr/bin/hyperfart` | 0755 | `bin/hyperfart` |
| `$stage/usr/share/man/man1/hyperfart.1` | 0644 | `doc/hyperfart.1` |
| `$stage/usr/share/bash-completion/completions/hyperfart` | 0644 | `doc/completions/hyperfart.bash` |
| `$stage/usr/share/zsh/site-functions/_hyperfart` | 0644 | `doc/completions/hyperfart.zsh` |
| `$stage/usr/share/fish/vendor_completions.d/hyperfart.fish` | 0644 | `doc/completions/hyperfart.fish` |

The documentation check adds the summary
`ok: man page and completions match --help: 27 long options, 17 short options,
8 man sections, 3 completions`; after the `README.md` link to `doc/hyperfart.1`
the existing link summary is 7 files, 89 links, 69 anchors, and the existing
option and differential summaries are unchanged at 27 help options, 30
documented options, 3 documented exceptions and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in
0.04 s. `python3 test/test_probe_definitions.py` exited 0 in
0.03 s, and `git diff --check` exited 0 in
0.00 s.

Local gates after the documentation update: `make clean && make build && make
test` exited 0 in 69.29 s measured by
`/usr/bin/time -f 'elapsed=%e'` with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)` with no skip
line, `pty progress rendering ok`, `ok: pty progress rendering, phases,
widths, and visibility`, the 318-probe differential marker (231 match, 83
diverge, 4 unavailable, 0 nondeterministic), `passed: install target checks`,
`ok: bash completion syntax (bash -n)`, `ok: zsh completion syntax (zsh -n)`,
`skip: fish completion syntax (fish not installed)`, and the extended
documentation summary. `bin/hyperfart` and the four recorded bench artifact
hashes remained unchanged; no bench artifact was regenerated. `README.md` adds
an Install section describing `make install`, `PREFIX`, `DESTDIR`, the five
install paths and modes, `man hyperfart`, `man -l doc/hyperfart.1`, and a link
to `doc/hyperfart.1`.

Phase 5 follow-ups remain later slices: F7 Unicode width stays open with its
recorded status, the `hyperfart-plot`/statistics companion (including the Welch
t-test mention) is not implemented here, and the help/error audit is not
implemented here. Expected CI time change is about 0-2 s from the 117-121 s
baseline because the new staged-install and documentation checks are local file
and syntax operations and no workflow or job file changed.

## Increment 10 record: hyperfart-plot JSON reader, Welch statistics, and terminal summary

This increment runs on branch `increment-10-plot-reader` from `main` at
`183b54a7e5d29b5403a545eaa55b3d9dd6f40713`. Changed files: new
`src/plot_json.f90`, new `src/plot_stats.f90`, new
`src/hyperfart_plot.f90`, new `test/test_plot.f90`, new
`test/test_hyperfart_plot.py`, `Makefile`, `test/test_install.sh`, `README.md`,
`docs/usage.md`, and `docs/hyperfine-parity-plan.md`. Existing `src/` files,
`bench/` artifacts, `doc/` files, `.github/`, `STATE.md`, and the forbidden
docs and tests are unchanged. `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

The new companion binary `bin/hyperfart-plot` is 64,536 bytes sha256
`0982c075bed3be1450acbdc601dad8bc4e75ac30af381b42134d58b4573833ed`. The
Makefile builds plot objects and modules under `build/plot` and `build-test/plot`,
links production objects against the existing `build/statistics.o` and
`build/outliers.o` without adding plot objects to `LIB_SRCS` or `APP_OBJS`,
installs `$(DESTDIR)$(PREFIX)/bin/hyperfart-plot` mode 0755, and runs
`./bin/test_plot` and `python3 test/test_hyperfart_plot.py
./bin/hyperfart-plot` in `test`. `test/test_install.sh` now checks six installed
files, including the plot binary byte identity, installed `--version` output
`hyperfart-plot 0.1.0`, and installed `--help` usage, while preserving all
existing checks and skip markers.

JSON reader scope and rejection evidence: `test/test_plot.f90` parses a
hyperfine 2.0 fixture and a hyperfart schema-2 fixture with nested metadata,
extra metrics, counters, booleans, nulls, escaped quotes, backslashes, `\n`,
`\t`, `\/`, `\u00e9`, and a surrogate-pair emoji decoded to UTF-8
`f0 9f 98 80`; it checks `schema_version`, version key and value,
`primary_metric`, default and explicit metric values, and exponent numbers. The
same test rejects empty and truncated documents, array roots, object and array
trailing commas, unterminated strings, invalid escapes, leading zeros, empty
fractions, leading plus signs, overflowing `1e999`, trailing data, unpaired
high and low surrogates, schema versions 1 and 3, non-numeric schema versions,
missing or invalid metadata, missing required fields, non-object results,
non-object commands, empty results and measurements, missing metrics,
non-object metric entries, missing metric values, string and null metric
values, and 70-level nesting; 60 nested arrays (61 containers including the root
object) are accepted, confirming the documented 64-container bound. A missing
file read fails in the reader API.

Statistics and Welch evidence: `src/plot_stats.f90` reuses `statistics_mod` and
`outliers_mod` for mean, median, sample standard deviation, minimum, maximum,
95% t confidence interval, outlier count, and Cohen's d. The Welch p-value uses
`log_gamma` and a regularized incomplete beta continued fraction bounded at 400
iterations. Unit fixtures check summary statistics and CI for
`[0.09, 0.10, 0.14]`, outlier count 1 for `[4.0, 0.0, 0.2, -0.2]`, Cohen's d
`2.89 / sqrt(0.50035)` for `[2, 3, 4]` versus `[0.09, 0.10, 0.14]`, and N/A for
n<2 and zero pooled variance. Welch fixtures check df=1 t=-2 with p
`(2/pi)*atan(1/2) = 0.29516723530086655` within 1e-9 relative, df=2 t=-3/sqrt(2)
with p `1 - 3/sqrt(13) = 0.167960...` within 1e-9 relative, and reference
p-values at (t, df) pairs (2.0, 4) 0.11611652351681558, (2.5, 7)
0.04099221858575289, (1.0, 10) 0.34089313230206, (2.086, 20)
0.049996354457440204, and (3.0, 30) 0.005389964065651945 within 1e-4 absolute.
It also checks p(t)=p(-t) within 1e-14, p(0)=1, p decreasing at large |t|,
p(50, 10) = 2.4743103293026855e-13 positive and below 1e-12, df<=0 N/A, and
Welch N/A for n<2 or a zero denominator.

CLI integration evidence: `test/test_hyperfart_plot.py` creates deterministic
hyperfine 2.0 and hyperfart schema-2 JSON fixtures with multiple commands,
multiple metrics, escaped command text, nested extra fields, and zero-variance
and n=1 N/A cases, then invokes the binary with `PATH=/nonexistent`. It checks
`--version` output `hyperfart-plot 0.1.0`, `--help` usage, exit statuses 0/1/2,
default and explicit `--metric` selection including the equals form, per-file
sections with no cross-file comparisons, all required statistics fields against
independently computed values, Welch t/df/p against analytic df=1 and df=2
closed forms, N/A fields, deterministic repeat output, absence of metadata
timestamps and platform strings, and exit 1 diagnostics for missing files,
malformed JSON, trailing data, unsupported schema, missing metric, and
non-numeric values. Both new tests are deterministic and took 0.00 s (Fortran)
and 0.03 s (Python), 0.03 s combined against the 2 s bound. A separate
`env -i PATH=/nonexistent ./bin/hyperfart-plot` run exited 0 and printed the
expected schema and version lines.

Local gates: `make clean && make build && make test` exited 0 in 67.15 s measured
by `/usr/bin/time -f 'elapsed=%e'` with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)` with no skip
line, `pty progress rendering ok`, `ok: pty progress rendering, phases,
widths, and visibility`, the 318-probe differential marker (231 match, 83
diverge, 4 unavailable, 0 nondeterministic), `passed: install target checks`
with six installed files, `ok: bash completion syntax (bash -n)`, `ok: zsh
completion syntax (zsh -n)`, `skip: fish completion syntax (fish not
installed)`, `passed: plot json, statistics, and welch tests`, and
`passed: hyperfart-plot cli tests`. `sh test/test_install.sh ./bin/hyperfart`
exited 0 in 0.03 s; `python3 test/verify_documentation.py ./bin/hyperfart` exited
0 in 0.04 s with 7 files, 92 links, 72 anchors; 27 help options, 30 documented
options, 3 documented exceptions; and the unchanged man/completion and 318-probe
summaries. `python3 test/test_probe_definitions.py` exited 0 in 0.03 s and `git
diff --check` exited 0 in 0.00 s. The measured gate total is 67.15 s versus
69.29 s recorded in increment 9, a -2.14 s difference within run-to-run
variation; added test time is 0.03 s, so expected CI time change is within the
stated +2-5 s window from compiling the plot sources and tests with no workflow
or job change. Deferred work remains SVG and HTML plots, terminal histograms,
whisker/progression/parametrized plots, the gnuplot-over-CSV fallback decision,
and F7 Unicode width parity; F7 and `docs/FINDINGS.md` are unchanged.

## Increment 11 record: hyperfart-plot terminal and SVG histograms

This increment runs on branch `increment-11-plot-histogram` from `main` at
`dd052052a9dc7e62269deed8d07afc7e977839e5`. Changed files: new
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `Makefile`, `README.md`, `docs/usage.md`,
`docs/hyperfine-parity-plan.md`, and `docs/measurement.md`. Existing hyperfart
`src/` files, `src/plot_json.f90`, `src/plot_stats.f90`, `bench/` artifacts,
`doc/` files, `.github/`, `STATE.md`, `docs/FINDINGS.md`, `docs/output.md`,
`docs/compatibility.md`, and existing tests other than the extended plot tests
are unchanged. `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 89,240 bytes sha256
`cdea418442fa79b5872ad3bf57a17c8e0e3ad931aa0f9dd2141045a37be8e339`. The
Makefile adds `plot_render.o` build and test rules and links it into
`bin/hyperfart-plot` and `bin/test_plot` without adding it to `LIB_SRCS` or
`APP_OBJS`; the hyperfart link line, install list, and existing test commands
are unchanged.

Histogram binning and terminal rendering evidence: `src/plot_render.f90`
computes 1..100 equal-width bins over `[min, max]` with
`min(N-1, floor((value-min)/(max-min)*N))`, puts all-equal values into one bin
with that value as its range, and keeps bin counts summing to the sample count.
Unit fixtures check `[0,1,2,3]` with 2 bins gives `[2,2]`; `[0,10]` with 5 bins
puts endpoints in the first and last bins with count 1 and an empty middle bin;
`[-10,-5,0,5,10]` with 2 bins gives `[2,3]`; all-equal `[3,3,3]` gives one bin
count 3; 1 bin gives count 3; and 100 bins sum to 3. Terminal output has an
ASCII header with command index, bin count, and sample count, and per-bin range,
count, and `#` bar scaled to 40 characters by `max(1, floor(count*40/max))`;
empty bins print `count=0` with an empty bar. The unit test checks ASCII-only
output and byte-identical repeated rendering. Integration tests check the same
counts and bars against independently computed fixtures for hyperfine 2.0 and
hyperfart schema-2 files, default and `--bins` 3 and 1, multiple files, and
deterministic repeated output.

SVG and escaping evidence: `xml_escape` replaces `&`, `<`, `>`, `"`, and `'`
with `&amp;`, `&lt;`, `&gt;`, `&quot;`, and `&apos;`; unit fixtures verify all
five and the empty string. `render_svg_histogram` emits an XML declaration,
`xmlns="http://www.w3.org/2000/svg"`, explicit `width`, `height`, and `viewBox`,
a `<title>`, a background rectangle, one `<g>` panel per command with command
text, metric label, axis `<line>`, one `<rect>` bar per bin, and range/count
labels, ending with a newline. It emits no `<script>`, xlink, image, CSS import,
CSS url, or font-family reference. Integration tests parse the output with
`xml.etree.ElementTree`, check the SVG root and attributes, panel count, axis
line count, bar count equal to the expected bin count, escaped command and
metric text, XML-special command round-trip, byte-identical repeated SVG, and
stdout summary retention. `--svg` with zero or multiple files, invalid or
missing `--bins`, duplicate options, and `--bins` without a chart option exit 2
with lowercase `error:` and usage; unwritable SVG paths and invalid input with
`--svg` exit 1 with `Error:` and no stdout. All integration invocations run with
`PATH=/nonexistent`.

Local gates after the documentation update: `make clean && make build && make
test` exited 0 in 68.92 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)` with no skip
line, `pty progress rendering ok`, `ok: pty progress rendering, phases, widths,
and visibility`, the 318-probe differential marker (231 match, 83 diverge, 4
unavailable, 0 nondeterministic), `passed: install target checks` with six
installed files, and the new plot test markers. The Fortran plot unit test took
0.00 s and the Python CLI test took 0.04
s, 0.04 s combined against the 2 s bound.
`test/test_install.sh ./bin/hyperfart`, `python3
test/verify_documentation.py ./bin/hyperfart`, `python3
test/test_probe_definitions.py`, and `git diff --check` exited 0. Expected CI
time change is about +1-2 s from the 110-129 s baseline from compiling
`plot_render` and running the deterministic plot tests, with no workflow or job
change. Deferred work remains whisker, progression, parametrized, and
benchmark-comparison plots, HTML output, any gnuplot-over-CSV fallback
decision, and F7 Unicode width parity; no gnuplot fallback is introduced, and
F7 and `docs/FINDINGS.md` are unchanged.

## Increment 12 record: progression charts and SVG output hardening

This increment runs on branch `increment-12-plot-progression` from `main` at
`ddbb2a2f07d45b4c21d437611fab8a5d27e52dc3`. Changed files:
`src/hyperfart_plot.f90` (progression options, width validation, progression
SVG selection, and `--svg -` rejection), `src/plot_render.f90` (progression
terminal and SVG renderers and XML control-character replacement),
`src/plot_stats.f90` (moving-average computation and default width),
`test/test_plot.f90` (moving-average, terminal progression, SVG progression,
and control-character unit checks), `test/test_hyperfart_plot.py`
(progression CLI, SVG, control-byte, `--svg -`, and option-error integration
checks), `README.md`, `docs/usage.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No new source file was added and `Makefile`,
all non-plot `src/` files, `src/plot_json.f90`, `bench/` artifacts, `doc/`
files, `.github/`, `STATE.md`, `docs/FINDINGS.md`, `docs/output.md`,
`docs/compatibility.md`, and non-plot test files are unchanged. `bin/hyperfart`
remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 109,848 bytes sha256
`09442d1756088b58be86f44d42e89b7dd2c8132dfc71555b444b5581395960e0`. The
moving average for `N` samples and width `W` uses edge-padded clamping,
`(1 / W) * sum_{k=0..W-1} v(clamp(i + k - floor(W / 2), 1, N))`, matching the
hyperfine 2.0.0 reference script; unit checks cover widths 1, 2, 3, and 10 on
`[1,2,3,4,5]` or three samples and default widths 1, 1, 1, 1, and 2 for sample
counts 1, 4, 5, 9, and 10. Terminal progression output is ASCII-only, lines are
at most 80 columns, the exact layout is pinned in unit and CLI tests, sample
markers are `*`, moving-average markers are `o` with `*` precedence on
collision, and the header reports the moving-average width or `none`. SVG
progression output has one `<g>` panel per command, one `<circle>` per sample,
an axis `<line>`, and a `<polyline>` when the moving average is enabled;
`--no-moving-average` omits it. `xml_escape` replaces XML-disallowed ASCII
control bytes with UTF-8 U+FFFD (`EF BF BD`) and preserves tab, line feed, and
carriage return. Unit and CLI tests parse the control-character fixture with
`xml.etree.ElementTree` and find no raw disallowed C0 byte in either SVG chart
type. Integration tests also check `--svg -` and `--svg=-` exit 2 with no file
and no stdout, and all option-interaction exit-2 cases.

Deterministic repeat evidence: two `--progression` runs on the
`/tmp/hf-hyperfine.json` fixture compared with `cmp` exited 0 with byte-identical
stdout; two `--progression --svg` runs produced byte-identical SVG files sha256
`536ee34732103ced3143def803805dc5eb38bf4c9f9645eb8093e3974b8ed806` and
byte-identical stdout. On the same fixture, the default summary,
`--histogram --bins 3`, `--svg` histogram, and `--histogram --bins 5 --svg`
outputs were byte-identical to the pre-change binary (captured output files
compared with `cmp`, all exited 0).

Local gates: `make clean && make build && make test` exited 0 in 69.68 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, `pty progress rendering ok`, `ok: pty progress rendering, phases,
widths, and visibility`, the 318-probe differential marker (231 match, 83
diverge, 4 unavailable, 0 nondeterministic), `passed: install target checks`,
`passed: plot json, statistics, welch, and render tests`, and `passed:
hyperfart-plot cli tests`. The Fortran plot unit test took 0.00 s and the Python
CLI test took 0.06 s, 0.06 s combined against the 2 s bound.
`sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.04 s with 7 files,
92 links, 72 anchors, 27 help options, 30 documented options, 3 documented
exceptions; `python3 test/test_probe_definitions.py` exited 0 in 0.03 s; `git
diff --check` exited 0. Expected CI time change is about +1-2 s from compiling
the extended plot modules and tests, with no workflow or job file changes;
the recent CI baseline is 104-131 s and post-merge PR #53 runs measured 116 s
and 145 s. The local gate total changed by -4.04 s from the 73.72 s baseline,
within run-to-run variation. Deferred work remains whisker, parametrized, and
benchmark-comparison plots, HTML output, any gnuplot-over-CSV fallback
decision, and F7 Unicode width parity; raw non-ASCII bytes remain preserved
without UTF-8 validation, the plot binary remains Fortran/libc-only, and
`docs/FINDINGS.md` is unchanged.

## Increment 13 record: box-and-whisker charts

This increment runs on branch `increment-13-plot-whisker` from `main` at
`b8c7062cea1f67eaeb3b032a5b531452b6c41428`. Changed files:
`src/plot_stats.f90` (Hyndman-Fan type 7 quartiles, 1.5 IQR fences, whisker
endpoints, and ascending fliers), `src/plot_render.f90` (32-column ASCII
whisker chart, SVG whisker chart with shared vertical scale, and XML escaping
through the existing escaper), `src/hyperfart_plot.f90` (`--whisker` option,
chart ordering, SVG chart selection, `--bins` interaction, and duplicate
rejection), `test/test_plot.f90` (whisker statistics, exact terminal layout,
collision precedence, flier wrapping, and SVG structure/coordinate unit
checks), `test/test_hyperfart_plot.py` (whisker CLI, fixtures, fliers, combined
chart order, SVG structure, shared scale, control-byte handling, determinism,
and option errors), `README.md`, `docs/usage.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No new source file was added and `Makefile`,
all non-plot `src/` files, `src/plot_json.f90`, `bench/` artifacts, `doc/`
files, `.github/`, `STATE.md`, `docs/FINDINGS.md`, `docs/output.md`,
`docs/compatibility.md`, and non-plot test files are unchanged. `bin/hyperfart`
remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 146,840 bytes sha256
`6971f8679a8c0830567a14532a6caa2d6a580712ae0df45e9264e00c8dd1c196`.
Quartiles use `h = 1 + (N - 1) * p`, `k = floor(h)`, and
`s(k) + (h - k) * (s(k + 1) - s(k))` for `k < N`, with `s(N)` when `k == N`, and
fences `Q1 - 1.5 * IQR` and `Q3 + 1.5 * IQR`. Unit fixtures cover
`[1,2,3,4,5]` (`Q1=2`, median `3`, `Q3=4`, `IQR=2`, whiskers `1..5`, no
fliers), `[1,2,3,4,100]` (whiskers `1..4`, flier `100`, upper fence `7`),
`[1,2]` (`Q1=1.25`, median `1.5`, `Q3=1.75`, `IQR=0.5`, whiskers `1..2`),
`[5,5]` (all `5`, no fliers), `[7]` (all `7`, no fliers), and `[-5,-4,-3]`
(`Q1=-4.5`, median `-4`, `Q3=-3.5`, `IQR=1`, fences `-6` and `-2`, whiskers
`-5..-3`). Median equality with the summary `Median` is checked for odd and
even counts, and a 40-sample fixture checks eight ascending fliers and
continuation-line wrapping.

Terminal whisker output has a header with command index and sample count,
numeric lines for all whisker fields, a flier line (`none` when zero), and a
32-column plot with column formula
`min(31, max(0, floor((value - min) / (max - min) * 31)))` and column 0 when
`max <= min`. Markers are `.`, `-`, `=`, `<`, `>`, `x`, and `|`; draw precedence
is `-`, `=`, `<`, `>`, `x`, `|`, so median wins ties and fliers win over
whisker endpoints. Output is ASCII-only, lines are at most 80 columns, and the
`[1,2,3,4,5]` layout is pinned in docs and unit/CLI tests. SVG whisker output
has one XML declaration, `xmlns`, explicit `width`, `height`, and `viewBox`, a
`<title>`, a background rectangle, and one `<g>` panel per command with command
text, metric label, numeric subtitle, axis line, six `<line>` elements, a box
`<rect>`, and one `<circle>` per flier. All panels share one global minimum and
maximum scale with `offset = clamp(floor((v - gmin) / span * 100), 0, 100)` and
`y = baseline - offset`, or midpoint `baseline - 50` when `span <= 0`. On a
two-command fixture `[1,2,3,4,5]` and `[10,20,30,40,100]`, the second panel box
is at `y=401`, height `20`, with median `y=411` and flier `cy=340`; a
per-command scale would place them at `y=407`, height `22`, median `y=418`, and
flier `cy=340`. Unit and CLI tests check escaping, U+FFFD replacement of
disallowed C0 bytes, absence of `<script>`, xlink, images, CSS imports, URLs,
and fonts, valid XML, deterministic bytes, and the final newline.

Deterministic repeat evidence: on `/tmp/inc13-fixture.json`, two `--whisker`
runs produced byte-identical stdout sha256
`c65d9413365a3557a8e932792dc2f36dfb8207614843f7fcfe1455ad8134aeca`; two
`--whisker --svg` runs produced byte-identical stdout and SVG files sha256
`f43507e273978175d3fe5456859d42159f1e1e810a30d11e3a2df68a09dd6539`.
`--whisker --svg -` and `--svg=-` exited 2 with empty stdout and created no `-`
file. On the same fixture, default summary, `--histogram`, `--progression`,
`--svg` histogram, `--bins 3 --svg` histogram, and `--progression --svg`
outputs were byte-identical to the pre-change binary (`cmp` exited 0 for all).

Local gates: `make clean && make build && make test` exited 0 in 75.44 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, `pty progress rendering ok`, `ok: pty progress rendering, phases,
widths, and visibility`, the 318-probe differential marker (231 match, 83
diverge, 4 unavailable, 0 nondeterministic), `passed: install target checks`,
`passed: plot json, statistics, welch, and render tests`, and `passed:
hyperfart-plot cli tests`. The Fortran plot unit test took 0.00 s and the Python
CLI test took 0.09 s. `sh test/test_install.sh ./bin/hyperfart` exited 0 in
0.04 s; `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in
0.05 s with 7 files, 92 links, 72 anchors, 27 help options, 30 documented
options, and 3 documented exceptions; `python3 test/test_probe_definitions.py`
exited 0 in 0.04 s; `git diff --check` exited 0. Expected CI time change is about
+1-2 s from compiling the extended plot modules and tests, with no workflow or
job file changes. Deferred work remains parametrized and benchmark-comparison
plots, HTML output, any gnuplot-over-CSV fallback decision, and F7 Unicode width
parity; raw non-ASCII bytes remain preserved without UTF-8 validation, the plot
binary remains Fortran/libc-only, the reference sort, label, and title script
options are not implemented, and `docs/FINDINGS.md` is unchanged.

## Increment 14 record: benchmark-comparison chart and Makefile prerequisite fix

This increment runs on branch `increment-14-plot-comparison` from `main` at
`1cef809ff01436649c9c3f706d8ee5a7fc775733`. Changed files:
`Makefile` (two-line prerequisite fix adding `$(PLOT_BUILD_DIR)/plot_stats.o`
to `$(PLOT_BUILD_DIR)/plot_render.o` and
`$(TEST_PLOT_BUILD_DIR)/plot_stats.o` to
`$(TEST_PLOT_BUILD_DIR)/plot_render.o`, with no other Makefile change),
`src/plot_stats.f90` (comparison data type, global-max terminal bar rule, and
shared-scale SVG y mapping), `src/plot_render.f90` (ASCII comparison terminal
renderer and self-contained SVG comparison renderer), `src/hyperfart_plot.f90`
(`--comparison` option, selector and `--bins` interactions, input-file count
rules, metric and command-list validation before SVG write or stdout, and
comparison output ordering), `test/test_plot.f90` (comparison bar scaling,
terminal exact layout, SVG structure, shared-scale coordinates, signed and
zero means, XML escaping, and determinism), `test/test_hyperfart_plot.py`
(comparison CLI one/two files, combined chart order, explicit metric across
different primary metrics, comparison SVG structure and repeat bytes, shared
scale, signed and zero means, control-byte handling, `env -i`, and mismatch
and option-error matrix), `README.md`, `docs/usage.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No new source file
was added and all non-plot `src/` files, `src/plot_json.f90`, `bench/`
artifacts, `doc/` files, `.github/`, `STATE.md`, `docs/FINDINGS.md`,
`docs/output.md`, `docs/compatibility.md`, and non-plot test files are
unchanged. `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 171,544 bytes sha256
`e82d4f0a361f6c75d2f3c1e7255b704c555d52ded839a8c3a8bfd2a37e9df837`.
Comparison means are each command's selected metric mean per file, matching
summary `Mean`; terminal bars use the global maximum mean across commands and
files with width `min(40, max(1, floor(mean / global_max * 40)))` for positive
means when the global maximum is positive, width 0 for means at or below zero,
and width 0 for every bar when the global maximum is at or below zero. On
`/tmp/inc14/c1.json` and `/tmp/inc14/c2.json` with commands `echo one` and
`echo two`, means are 2 and 20 in file 1 and 4 and 40 in file 2, giving widths
2, 4, 20, and 40. Terminal rows format the mean with the same 17-significant-
digit ASCII scientific notation as summary `Mean` and use a 40-column bar field
of `#` characters padded with `.`. SVG comparison panels use one shared scale
with `low = min(0, gmin)`, `high = max(0, gmax)`, `span = high - low`,
`offset = clamp(floor((v - low) / span * 100), 0, 100)`, and
`y = baseline - offset`, or `y = baseline` when `span <= 0`, with bars spanning
`y(0)` to `y(mean)`. For the two-file fixture the SVG height is 530, panel
baselines are 256 and 486, bar x positions are 85 and 445 with width 270, and
bars are `(85, 251, 270, 5)`, `(445, 246, 270, 10)`, `(85, 436, 270, 50)`, and
`(445, 386, 270, 100)`; a per-command first-command scale would place the first
bar at `y=206, height=50`. For means `-3` and `0`, the bars are `(85, 156, 270,
100)` and `(445, 156, 270, 0)`; when all means are zero, both bars are at
`y=256, height=0`.

Baseline preservation: on `/tmp/inc14/baseline.json`, default summary,
`--histogram`, `--progression`, `--whisker`, `--svg` histogram,
`--progression --svg`, and `--whisker --svg` outputs from the pre-change binary
(`1cef809f`) and the new binary were byte-identical (`cmp` exited 0 for stdout
and for all three SVG files). Deterministic repeat evidence: on
`/tmp/inc14/c1.json` and `/tmp/inc14/c2.json`, two `--comparison` runs produced
byte-identical stdout sha256
`73e17e74fb348212b970d704737abee06091e6118209b718416f245bea8d7462`; two
`--comparison --svg` runs produced byte-identical stdout and SVG files sha256
`679b06964c17f3bec76b4db332a27c8fe4a87f911eeb68d67b4605278baf06a1`.
`LC_ALL=C` and `LC_ALL=C.UTF-8 COLUMNS=40` runs produced the same comparison
stdout, and `env -i PATH=/nonexistent` exited 0 with identical stdout.
`--comparison --svg -` and `--comparison --svg=-` exited 2 with empty stdout
and created no `-` file. Data-mismatch cases (command count, command order,
command text, and conflicting primary metrics without `--metric`) each exited 1
with `Error:` on stderr, empty stdout, and no SVG file; option-misuse cases
(duplicate `--comparison`, zero input files, `--comparison --svg` with zero
input files, `--svg` combined with comparison and another selector, `--bins`
with comparison-only or comparison SVG output, and `--comparison --svg -` or
`--comparison --svg=-`) each exited 2 with lowercase `error:`, usage on stderr,
empty stdout, and no output file. Mismatched commands and metrics were checked
with the existing shared fixture and `test/test_hyperfart_plot.py`.

Parallel-build result: before the Makefile fix, `make clean && make -j8 build`
exited 2 with `Fatal Error: Cannot open module file 'plot_stats_mod.mod'` in
`build/plot/plot_render.o`; after the two-line prerequisite fix it exited 0 in
2 s with zero warning or error lines, and a serial rebuild exited 0 with the
same binary hashes. Local gates: `make clean && make build && make test` exited
0 in 70 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`,
`passed: leak audit (11 cases)`, `pty progress rendering ok`, `ok: pty
progress rendering, phases, widths, and visibility`, the 318-probe differential
marker (231 match, 83 diverge, 4 unavailable, 0 nondeterministic), `passed:
install target checks`, `passed: plot json, statistics, welch, and render
tests`, and `passed: hyperfart-plot cli tests`. The Fortran plot unit test took
2 ms and the Python CLI test took 107 ms. `sh test/test_install.sh
./bin/hyperfart` exited 0 in 36 ms; `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 43 ms with 7 files, 92 links, 72 anchors, 27 help
options, 30 documented options, and 3 documented exceptions; `python3
test/test_probe_definitions.py` exited 0 in 35 ms; `git diff --check` exited
0. Expected CI time change is about +1-2 s from compiling the extended plot
modules and tests and the prerequisite fix, with no workflow or job file
changes; recent CI runs were 104-153 s and post-merge PR #55 runs were 131 s
and 104 s. Deferred work remains parametrized plots, HTML output, any
gnuplot-over-CSV fallback decision, and F7 Unicode width parity; raw non-ASCII
command and path bytes remain preserved without UTF-8 validation, the plot
binary remains Fortran/libc-only, the reference `--benchmark-names`, `--title`,
and `-o` script options are not implemented, and `docs/FINDINGS.md` is
unchanged.

## Increment 15 record: parametrized errorbar chart

This increment runs on branch `increment-15-plot-parametrized` from `main` at
`72dc6c2295314d542b4f253060c2a76b530db227`. Changed files:
`src/plot_json.f90` (optional trailing `require_parameters` argument on
`parse_export_json`, parameter presence, name, value, and validity fields on
`plot_result_t`, and strict finite-decimal parameter extraction when required),
`src/plot_stats.f90` (parametrized data types and terminal and SVG scale mapping
helpers), `src/plot_render.f90` (deterministic ASCII terminal parametrized
renderer and self-contained SVG parametrized renderer with shared scales,
cap half-width, and XML escaping), `src/hyperfart_plot.f90`
(`--parametrized` option, selector and `--bins` and input-file count
interactions, parameter and metric validation before SVG write or stdout, and
`--comparison` then `--parametrized` output ordering), `test/test_plot.f90`
(parameter extraction accepted grammar and rejection matrix, default parser
ignoring malformed and multiple parameters, terminal layout and plot markers
including collision and zero-stddev cases, SVG structure, shared-scale
coordinates, one-sample geometry, XML escaping and control replacement, and
determinism), `test/test_hyperfart_plot.py` (parametrized CLI one and two files,
JSON number and numeric-string parameter values, duplicate values, one-sample
zero stddev, combined comparison and parametrized order, parametrized SVG with
repeat bytes and shared scale, `env -i` and locale determinism, control-byte
XML validity, validation error matrix, and option-error matrix), `README.md`,
`docs/usage.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
No new source file was added and `Makefile`, all non-plot `src/` files,
`bench/` artifacts, `doc/` files, `.github/`, `STATE.md`, `docs/FINDINGS.md`,
`docs/output.md`, `docs/compatibility.md`, and non-plot test files are
unchanged. `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 208,600 bytes sha256
`bdafaaf055dd6c64138dbee66a5fd698312fee688da5c0e94941001a0ce0bb40`. The
optional `parameters` extraction is active only with `--parametrized`; without
it the reader ignores absent, malformed-shape, zero-member, and multi-member
`parameters` exactly as before. With `--parametrized` each result requires a
`parameters` object with one member whose value object has a finite decimal
`value` string or JSON number; the terminal section and shared-scale SVG chart
use each result's parameter value, selected metric mean, and selected metric
sample standard deviation (`0.0` for one sample). Fixture files `a.json` and
`b.json` carry points `p=1 mean=10 stddev=1` (samples `[9,10,11]`), `p=2
mean=20 stddev=2` (`[18,20,22]`), `p=2 mean=30 stddev=3` (`[27,30,33]`), and
`p=4 mean=40 stddev=4` (`[36,40,44]`). Shared bounds are `x_min=1`, `x_max=4`,
`y_min=9`, and `y_max=44`; terminal plots are `*-`, `--*--`, `---*---`, and
`----*----` at columns 0-1, 7-11, 15-21, and 23-31. SVG height is 510 with
baselines 220 and 440; point coordinates are `(40, 218)`, `(280, 189)`,
`(280, 380)`, and `(760, 352)`, with errorbars `(40, 220)-(40, 215)`,
`(280, 195)-(280, 183)`, `(280, 389)-(280, 372)`, and `(760, 363)-(760, 340)`.
A per-file x scale would place `p=2` at x=760 in the first file and x=40 in the
second file, and a per-file y scale would place the first file's second mean at
y=136 rather than 189. One sample with `p=5`, `mean=7`, and `stddev=0` gives
SVG height 290 with midpoint x=400, y=170, a zero-height errorbar
`(400, 170)-(400, 170)`, caps from x=395 to 405 at y=170, and circle
`(400, 170)`.

Baseline preservation: the pre-change binary rebuilt from base `72dc6c22` has
sha256 `e82d4f0a361f6c75d2f3c1e7255b704c555d52ded839a8c3a8bfd2a37e9df837`
(matching Baseline). On `/tmp/inc15/preserve/p1.json`, `p2.json`,
`malformed.json` (array `parameters`), and `multi.json` (two parameter
members), default summary, `--histogram`, `--progression`, and `--whisker`
outputs from the pre-change and new binaries were byte-identical for every
file; `--comparison p1.json p2.json`, histogram `--svg` on `p1.json`,
progression `--svg` on `p1.json`, whisker `--svg` on `p1.json`, and comparison
`--svg p1.json p2.json` were byte-identical for both stdout and SVG files
(`cmp` exited 0 for every pair). Deterministic repeat evidence: two
`--parametrized a.json b.json` runs produced byte-identical stdout sha256
`40e18382d4ea48e7766029768bfc8c909cf3b9bcccc8f1e4d4b06a81ea261162` (2,166
bytes); two `--parametrized --svg` runs produced byte-identical SVG files sha256
`99b64a3be24fe029e571fa8728886f9dd3e5e6df4472d1efb30d59c6561f7ae6` (2,724
bytes) and identical stdout; `env -i PATH=/nonexistent`, `LC_ALL=C`, and
`LC_ALL=C.UTF-8 COLUMNS=40` runs produced identical stdout. `--parametrized
--svg -` and `--parametrized --svg=-` exited 2 with empty stdout and created no
`-` file. `test/test_hyperfart_plot.py` covers 14 parameter and metric
validation cases in both terminal and SVG forms; each exits 1 with `Error:`,
empty stdout, and no SVG file. Its 13 parametrized option-misuse cases exit 2
with lowercase `error:`, usage on stderr, empty stdout, and no output file.
Existing histogram, progression, and whisker SVG tests still reject zero and
multiple input files with exit 2.

Local gates: `make clean && make build && make test` exited 0 in 71.43 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY progress markers, the 318-probe differential marker (231
match, 83 diverge, 4 unavailable, 0 nondeterministic), `passed: install target
checks`, `passed: plot json, statistics, welch, and render tests`, and
`passed: hyperfart-plot cli tests`. The Fortran plot unit test took 0.00 s and
the Python CLI test took 0.14 s. `sh test/test_install.sh ./bin/hyperfart`
exited 0 in 0.03 s; `python3 test/verify_documentation.py ./bin/hyperfart`
exited 0 in 0.04 s with 7 files, 94 links, 74 anchors, 27 help options, 30
documented options, and 3 documented exceptions; `python3
test/test_probe_definitions.py` exited 0 in 0.03 s; `git diff --check` exited
0. Expected CI time change is about +1-2 s from compiling the extended plot
reader, plot modules, and tests, with no workflow or job file changes; recent
CI runs were 104-153 s and post-merge PR #56 runs were 149 s and 150 s.
Deferred work remains HTML output, any gnuplot-over-CSV fallback decision, and
F7 Unicode width parity; raw non-ASCII command and path bytes remain preserved
without UTF-8 validation, the plot binary remains Fortran/libc-only, hyperfart
JSON exports without `parameters` are rejected in `--parametrized` mode, the
reference `--log-x`, `--log-y`, `--titles`, and deprecated `--parameter-name`
script options are not implemented, and `docs/FINDINGS.md` is unchanged.

## Increment 16 record: phase 6 runtime dependency gates

This increment runs on branch `increment-16-runtime-dependency-gates` from
`main` at `7cc6ac1d3af5c13ef408b2c242fd496ea14a37dd`. Changed files:
`test/test_runtime_dependencies.py` (new R1 gate script),
`test/test_python_imports.py` (new R2 gate script), `Makefile` (two added
recipe lines in the `test` target), `README.md` (one sentence in the build and
test section), `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No
product source, binary, benchmark artifact, existing test file, workflow or
job file, `doc/` file, `STATE.md`, `docs/FINDINGS.md`, `docs/compatibility.md`,
or `docs/output.md` changed. The `Makefile` diff is the two added recipe lines
`python3 test/test_runtime_dependencies.py ./$(BIN_DIR)/hyperfart
./$(BIN_DIR)/hyperfart-plot` and `python3 test/test_python_imports.py`.

The R1 gate accepts optional binary paths defaulting to `./bin/hyperfart` and
`./bin/hyperfart-plot`. It walks `src/` and requires every file to have
extension `.f90`, `.c`, `.h`, or `.inc`; checks that each binary exists, is a
regular file, and begins with the ELF magic bytes `\x7fELF`; runs `ldd` with a
10 s timeout and rejects a nonzero exit, `not a dynamic executable`, `not
found`, or a dependency basename outside `linux-vdso.so.1`, `libc.so.6`,
`libm.so.6`, `libgcc_s.so.*`, `libgfortran.so.*`, `libquadmath.so.*`, and
`ld-linux-*.so.*`; and runs each binary with environment `{"PATH":
"/nonexistent"}` and `--version` with a 10 s timeout, requiring exit 0, exact
stdout `hyperfart 0.1.0\n` or `hyperfart-plot 0.1.0\n` for the executable
basename, and empty stderr. The R1 gate checks product source extensions, ELF
format, linked shared libraries, and empty-environment startup; it does not
prove the absence of `dlopen` or statically linked third-party code.

The R2 gate accepts optional file or directory paths defaulting to `test/` and
`bench/`, discovers `.py` files in sorted order, parses each with `ast.parse`,
and classifies every `import` and `from ... import` top-level module name as
standard library, repository-local, or disallowed. It rejects syntax errors
and relative imports, requires Python 3.10 or newer with
`sys.stdlib_module_names`, and allows repository-local module stems found under
`test/` and `bench/` for future R3 bench-helper consolidation. The current tree
scan covers 17 Python files and 201 imports, all standard library; the gate
scans its own file and `test/test_runtime_dependencies.py`.

Positive gate evidence: `python3 test/test_runtime_dependencies.py
./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 0.02 s and printed `passed:
runtime dependency gate (2 binaries, 23 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1)`; `python3 test/test_python_imports.py` exited 0 in 0.12 s and
printed `passed: python standard-library import gate (17 files, 201 imports:
201 stdlib, 0 local)`. `ldd bin/hyperfart` and `ldd bin/hyperfart-plot` listed
only `linux-vdso.so.1`, `libgfortran.so.5`, `libm.so.6`, `libgcc_s.so.1`,
`libc.so.6`, and `/usr/lib64/ld-linux-x86-64.so.2`; `env -i
PATH=/nonexistent ./bin/hyperfart --version` printed `hyperfart 0.1.0` and
`env -i PATH=/nonexistent ./bin/hyperfart-plot --version` printed
`hyperfart-plot 0.1.0`, both exit 0. Negative evidence: `python3
test/test_runtime_dependencies.py /tmp/inc16-check/not_elf` exited 1 with
`FAIL: binary is not an ELF executable: /tmp/inc16-check/not_elf (starts with
b'not ')`; a temporary script copy under `/tmp/inc16-check/copy/test` with
`/tmp/inc16-check/copy/src/helper.py` exited 1 with `FAIL: product source
src/helper.py has disallowed extension '.py'`; `python3
test/test_python_imports.py /tmp/inc16-check/third_party.py` exited 1 with
`FAIL: /tmp/inc16-check/third_party.py:1: disallowed module import 'numpy' (not
standard library or repository-local)`; a temporary file importing `json` and
`__future__` exited 0 with `passed: python standard-library import gate (1
files, 2 imports: 2 stdlib, 0 local)`; a temporary file importing the
repository-local stem `test_iteration` exited 0 with `passed: python
standard-library import gate (1 files, 1 imports: 0 stdlib, 1 local)`; and a
temporary file importing `not_a_local_module` exited 1 with `FAIL:
/tmp/inc16-check/local_bad.py:1: disallowed module import 'not_a_local_module'
(not standard library or repository-local)`.

Baseline preservation: `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bin/hyperfart-plot` remains 208,600 bytes sha256
`bdafaaf055dd6c64138dbee66a5fd698312fee688da5c0e94941001a0ce0bb40`;
`bench/scoreboard-linux-x86_64.json` remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
`bench/performance-profile-debug-report-linux-x86_64.json` remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

Local gates: `make clean && make build && make test` exited 0 in 70.47 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY markers `ok: pty compact and wide layouts and style color
selection` and `ok: pty progress rendering, phases, widths, and visibility`,
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`, `passed: install target checks`, `passed:
plot json, statistics, welch, and render tests`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 23 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, and `passed: python
standard-library import gate (17 files, 201 imports: 201 stdlib, 0 local)`.
`sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s and printed
`passed: install target checks`; `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 94 links, 74 anchors, 27 help
options, 30 documented options, 3 documented exceptions, 27 long options, 17
short options, 8 man sections, 3 completions, and the 318-probe differential
line; `python3 test/test_probe_definitions.py` exited 0 in 0.04 s and printed
`ok: automatic-unit report probes use stable sleep workloads`; `git diff
--check` exited 0. Expected CI time change is about +0.5-1 s from the two short
Python scans, with no workflow or job file changes; recent CI runs were
104-154 s and post-merge PR #57 runs were 154 s and 131 s. `docs/FINDINGS.md`
is unchanged.

## Increment 17 record: phase 6 R4/R5 audit and disposition, R3 deferral, phase 7 consistency

This increment runs on branch `increment-17-phase6-audit-docs` from `main` at
`a1775f057c6ee7a4781cd71ef1c9209b888dc634`. Changed files: `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, bench, gate, workflow, `Makefile`, `doc/`, `bin/`, or `build/` file
changed, and no staged or untracked file exists outside the three documentation
paths. No Python test script, `Makefile` recipe, or bench file changed in this
increment.

Baseline preservation: `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bin/hyperfart-plot` remains 208,600 bytes sha256
`bdafaaf055dd6c64138dbee66a5fd698312fee688da5c0e94941001a0ce0bb40`;
`bench/scoreboard-linux-x86_64.json` remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`;
`bench/performance-profile-debug-report-linux-x86_64.json` remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`; and all
`bench/*.json` artifacts are untouched.

### R4 audit of Python test scripts

The eight Python scripts invoked by `make test` remain in Python. Each entry is
based on reading the script in the current tree.

| Script | Lines | Executes or parses | Orchestration basis | Decision |
| --- | ---: | --- | --- | --- |
| `test/test_iteration.py` | 268 | Spawns the candidate with child re-exec modes, lifecycle phases, `-L` expansion, `--env` overrides, a randomized offset wrapper, debug-mode byte fixtures, and decimal-boundary fixtures; compares JSONL event sequences and base64 report bytes. | Subprocess spawning, environment construction and removal, JSONL parsing, temporary directories, timeouts, byte-exact checks. | Keep Python. |
| `test/test_streams.py` | 289 | Spawns the candidate with a shell wrapper or `--shell=none`, `--show-output`, failing phases, input and output policies, export ordering, and a 200,000-byte pipe drain; counts stream markers and parses JSONL events. | Subprocess spawning, stdio capture, wrapper script creation, JSONL parsing, temporary directories, timeouts. | Keep Python. |
| `test/test_export_roundtrip.py` | 425 | Runs debug-mode five-format exports over edge, threshold, and seeded random values; parses JSON, CSV, Markdown, AsciiDoc, and org-mode output and compares float bit patterns. | Subprocess spawning, JSON and CSV parsing, Markdown and markup table parsing, temporary directories. | Keep Python. |
| `test/test_hyperfart_plot.py` | 3,908 | Builds JSON fixtures, runs `hyperfart-plot` for chart and validation cases, parses terminal text and SVG XML, and compares deterministic bytes and exit statuses. | Subprocess spawning with `PATH=/nonexistent`, JSON fixture generation, regex parsing, ElementTree XML parsing, temporary directories. | Keep Python. |
| `test/test_runtime_dependencies.py` | 234 | Walks `src/` extensions, checks ELF magic, runs `ldd` and parses dependency basenames, and runs both binaries with `PATH=/nonexistent` and `--version`. | Filesystem walk, `ldd` subprocess, output parsing, environment control, timeouts. | Keep Python. |
| `test/test_python_imports.py` | 176 | Walks `test/` and `bench/` Python files, parses each file's AST, classifies imports against `sys.stdlib_module_names` and local module stems, and rejects relative imports. | Python AST scanning and inspection of the Python standard-library module name set. | Keep Python. |
| `test/verify_documentation.py` | 810 | Scans Markdown links and anchors, runs `--help`, and parses option lists, man-page roff, completions, the differential JSON report summary and reference metadata, and the per-probe divergence classification against exception markers in `docs/compatibility.md`. | Filesystem scans, regex text parsing, `--help` subprocess, JSON parsing. | Keep Python. |
| `test/test_probe_definitions.py` | 76 | Imports `test/differential_hyperfine.py`, loads `define_probes()`, and checks report probes for stable sleep workloads and explicit unit selection. | Python module import and object inspection of probe definitions. | Keep Python. |

Manual and helper Python files outside `make test` keep the same boundary.
`test/differential_hyperfine.py` (2,661 lines) is the manual differential suite;
it uses `pty.openpty`, termios and fcntl resize ioctls, subprocess execution,
temporary directories, JSON normalization, and report generation, so it stays
in Python. `test/rss_reference.py` (17 lines) is a helper invoked by
`test/cli_tests.sh` at line 183; it touches 64 MiB, reads `ru_maxrss` through
`resource.getrusage`, converts Linux KiB to bytes, and writes the value, so it
stays in Python.

Shell and Fortran port assessment for `test_iteration.py`: the script tests
lifecycle environment values across setup, prepare, benchmark, conclude, and
cleanup; `HYPERFINE_ITERATION` values including two warmup entries and run
indices; expanded `-L` parameter lists with two labels; two 4,096-character
`--env` values; failure-phase truncation; randomized environment offset
presence, variation, override, and `--shell` wrapper calibration; debug-mode
report, error, and lifecycle bytes; and iteration decimal boundaries. A POSIX
shell port would need a JSON parser to build and compare the JSONL event
sequences and a JSON encoder for the child records, shell arrays or external
tools for event sequence comparison, and byte-exact handling of base64 report
output, or it would call Python and add a wrapper. A Fortran port would need
process spawning, environment override, pipe capture, JSON parsing and
encoding, temporary-directory handling, and timeout control outside the
language standard, duplicating runtime machinery and losing the independent
oracle that the Python child provides. Keep Python.

Shell and Fortran port assessment for `test_streams.py`: the script tests child
stdout and stderr markers across every lifecycle phase, parent stdin and the
`FILE` and `null` input policies, the `--shell` wrapper calibration stream
suppression, `--show-output`, all output policies including a 200,000-byte
pipe drain and per-command files, failure phases, export creation ordering,
and partial stdout export ordering. A POSIX shell port would need a JSON parser
for the event log, reliable marker counting per stream, temporary wrapper and
input files, and exact diagnostic checks; a Fortran port would need the same
process, stdio, JSON, and temporary-directory machinery. Both ports would lose
the byte-exact assertions or depend on an external JSON tool. Keep Python.

No `make test` Python script was ported or changed, and no `Makefile` line
changed in this increment.

### R5 disposition of bench scripts and helpers

The disposition keeps every bench file in place. No bench file was moved,
renamed, or edited, and all `bench/*.json` artifacts are untouched. Historical
measurement records in `bench/*.md` and the raw capture files reference the
existing paths, so archive moves are deferred with the R3 consolidation plan.

| Path | Lines | Role | Disposition |
| --- | ---: | --- | --- |
| `bench/accuracy-linux-x86_64.py` | 4,302 | Active accuracy measurement driver; compiles `ref_timer.c` and `accuracy_helpers.c`, records truth and candidate and reference comparisons, and holds current candidate constants. | Keep in place as an active driver. |
| `bench/adopted-build-linux-x86_64.py` | 792 | Historical adopted-build one-shot; records `O2` and `Os` passes through the baseline script with a historical baseline commit. | Keep in place as historical provenance. |
| `bench/baseline-linux-x86_64.py` | 1,542 | Baseline measurement driver for three workloads and CSV observations; invoked by baseline and build-variant records. | Keep in place as an active driver. |
| `bench/build-variants-linux-x86_64.py` | 1,430 | Historical build-flag and stripping experiment with pinned historical baseline commit, Makefile hash, and binary hashes. | Keep in place as historical provenance. |
| `bench/scoreboard-linux-x86_64.py` | 4,234 | Active eleven-workload scoreboard driver with current candidate constants and provenance checks. | Keep in place as an active driver. |
| `bench/shell-cpu-separation-linux-x86_64.py` | 2,522 | Historical shell-mode CPU separation one-shot; its default candidate constants pin the historical 390,088-byte binary. | Keep in place as historical provenance. |
| `bench/tool-overhead-linux-x86_64.py` | 1,691 | Historical tool-overhead one-shot with `/usr/bin/time` and wait4 RSS and CPU records. | Keep in place as historical provenance. |
| `bench/accuracy_helpers.c` | 423 | Helper compiled by the accuracy driver for bracket, sleep-span, CPU-burn, and allocation truth records. | Keep in place as a helper. |
| `bench/ref_timer.c` | 165 | Helper compiled by the accuracy driver and the historical control-sleep script for waitpid and wait4 timing calibration. | Keep in place as a helper. |
| `bench/control-sleep.sh` | 105 | One-shot historical alternating sleep check with `ref_timer`; referenced by historical scoreboard records and raw captures. | Keep in place as historical provenance. |
| `bench/scoreboard.sh` | 83 | One-shot historical scoreboard protocol; referenced by historical scoreboard records and raw captures. | Keep in place as historical provenance. |
| `bench/shell-validation.sh` | 83 | One-shot historical shell-validation check; referenced by historical scoreboard records and raw captures. | Keep in place as historical provenance. |
| `bench/sleep005-check.sh` | 83 | One-shot historical alternating `sleep 0.05` check; referenced by the historical audit record and raw capture. | Keep in place as historical provenance. |
| `bench/sleep010-check.sh` | 83 | One-shot historical alternating `sleep 0.10` check; referenced by historical scoreboard, audit, and validation records and raw captures. | Keep in place as historical provenance. |
| `bench/wait4-cost-check.sh` | 108 | One-shot historical wait4 cost check with pinned historical old and new binary hashes; referenced by historical validation record and raw capture. | Keep in place as historical provenance. |

The disposition follows the recorded artifacts: `bench/*.json` files and the
historical Markdown and raw capture files name these paths, and no current
refresh command requires a move or a content edit. The R3 duplicate-helper
inventory below is the only consolidation candidate, and it is deferred rather
than performed here.

### R3 deferral and bounded plan

A top-level definition scan of the seven `bench/*.py` scripts (16,513 lines)
finds 40 duplicated function and class definitions with 156 definition
occurrences across the seven scripts. The register entry is F19 with owner
`implementation`, trigger `next bench-maintenance or dev-tooling increment`,
status `Open; deferred with recorded plan`, and closure criterion: a shared
bench helper module removes the duplicated helper definitions across the seven
bench scripts while preserving each script's CLI options, JSON output fields
and provenance values, and the R2 import gate passes with the local module
allowance.

The 40 duplicated helper names group as follows:

- Provenance, host, locale, environment, and filesystem metadata, 18 names:
  `build_effective_environment`, `collect_candidate_provenance`, `collect_host`,
  `collect_locale_record`, `collect_reference_provenance`,
  `collect_toolchain`, `describe_binary`, `locale_snapshot`, `parse_os_release`,
  `read_cpu_frequency`, `read_cpu_model`, `read_loadavg`,
  `read_perf_event_paranoid`, `read_self_status_memory`, `read_total_memory`,
  `sha256_file`, `utc_now`, and `version_record`.
- Process execution, ordering, parsing, and summarization, 14 names:
  `instrument_description`, `order_for_index`, `order_name`, `parse_elapsed`,
  `parse_perf_stderr`, `parse_stripped_state`, `parse_time_report`,
  `record_failure`, `run_bounded_invocation`, `run_command`, `run_workload`,
  `summarize`, `summarize_metrics`, and `workload_argv`.
- Build-experiment orchestration, 6 names: `ExperimentError`,
  `extract_link_command`, `load_baseline_module`, `run_measurement_pass`,
  `run_read_command`, and `run_shell`.
- Per-script entry points kept local, 2 names: `main` and `parse_args`.

The same scan finds 21 repeated top-level constant names: `BASELINE_SCRIPT`,
`BUILD_TIMEOUT_SECONDS`, `CANDIDATE_SHA256`, `CANDIDATE_SIZE_BYTES`,
`CANDIDATE_VERSION`, `GATE_TIMEOUT_SECONDS`, `GNU_TIME_PATH`,
`LOCALE_VARIABLES`, `MEASUREMENT_TIMEOUT_SECONDS`, `METRICS_LIST`,
`PERF_EVENTS`, `PERF_EVENT_SPEC`, `REFERENCE_BUILD_COMMAND`, `REFERENCE_PIN`,
`REFERENCE_SHA256`, `REFERENCE_SIZE_BYTES`, `REFERENCE_TOOLCHAIN`,
`REFERENCE_VERSION`, `REPO_ROOT`, `SIGKILL`, and `WORKLOADS`.

Bounded next-increment plan: add `bench/bench_common.py` and move the
provenance, host, locale, environment, and filesystem metadata group first,
then the process execution, ordering, parsing, and summarization group. Keep
`main` and `parse_args` in each script so CLI options and defaults stay
script-specific. Move the build-experiment group only when the historical
adopted-build or build-variants scripts are next maintained. Verification for
that increment is syntax checking all seven scripts and the module, running
`python3 test/test_python_imports.py bench` so the local module allowance is
exercised, comparing each script's `--help` output before and after, and
comparing existing `bench/*.json` key shapes and provenance fields read-only
and temporary output or dry records without modifying any committed `bench/*.json`
artifact.

### Findings register and phase 7 consistency check

`docs/FINDINGS.md` adds F19 with owner, pointer, trigger, status, and closure
criterion, updates the F10 pointer and the scope-notes open-findings list to
`F4, F5, F7, F10, F15, F16, F17, F19`, and leaves F1, F2, F3, F4, F5, F6, F7,
F8, F9, F11, F12, F13, F14, F15, F16, F17, and F18 unchanged in status. The
F10 update is a pointer correction from PR #49 to PR #58; the status and
closure criterion are unchanged.

Phase 7 consistency check: `README.md`, `docs/usage.md`, `docs/output.md`,
`docs/compatibility.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`,
`docs/FINDINGS.md`, `STATE.md` read-only, and `Makefile` were compared against
the current tree. The checks found these statements consistent:

- Binary names, sizes, and hashes: `bin/hyperfart` 394,320 bytes sha256
  `ce7b966c...` and `bin/hyperfart-plot` 208,600 bytes sha256 `bdafaaf0...`
  match the increment 15 and 16 records and the current build.
- Plot features and deferrals: `README.md` and `docs/usage.md` list summary,
  histogram, progression, whisker, comparison, and parametrized terminal and
  SVG charts; `docs/usage.md` lists HTML output, a gnuplot-over-CSV decision,
  and F7 Unicode width parity as deferred. No mismatch was found.
- Gate list: `README.md` describes the two development-only gates, the
  `Makefile` invokes `test/test_runtime_dependencies.py` and
  `test/test_python_imports.py`, and the increment 16 record documents R1 and
  R2 with current markers. No mismatch was found.
- Findings statuses: the register open set `F4, F5, F7, F10, F15, F16, F17,
  F19`, deferred F3, and closed F1, F2, F6, F8, F9, F11, F12, F13, F14, F18
  match the scope notes and the plan's current findings section after this
  update.
- `STATE.md` read-only check: the merged increments table runs through PR #58
  and merge `66a0984fd100045203f7bc248562aef0c30ee0d8`; `Decisions: None` and
  `Open findings: None` remain. The F10 row previously said PR #49 and was
  corrected in `docs/FINDINGS.md`; the plan's current findings section was
  corrected to match. `STATE.md` was not edited.
- CI durations: the increment 16 record states recent CI runs were 104-154 s
  and post-merge PR #57 runs were 154 s and 131 s. Post-merge PR #58 runs were
  149 s and 116 s; the historical record remains accurate and this increment
  records the new observation without run ids.
- No discrepancy required editing a file outside `docs/FINDINGS.md`,
  `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.

Local gates after documentation edits: baseline reproduction before edits ran
`make clean && make build && make test` with exit 0 in 71 s and zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`. Final gates ran
`make clean && make build && make test` with exit 0 in 71 s and
zero warning or error lines; `passed: leak audit (11 cases)`, the PTY markers,
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`, `passed: install target checks`,
`passed: plot json, statistics, welch, and render tests`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 23
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, and `passed:
python standard-library import gate (17 files, 201 imports: 201 stdlib, 0
local)` were present. `sh test/test_install.sh ./bin/hyperfart` exited 0 and
printed `passed: install target checks`; `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.04 s with 7 files, 95 links, 75 anchors; 27 help
options, 30 documented options, 3 documented exceptions; 27 long options, 17
short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic);
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s and printed `ok:
automatic-unit report probes use stable sleep workloads`; `git diff --check`
exited 0. Expected CI time change is about 0 s because the change is
documentation only; post-merge PR #58 runs were 149 s and 116 s.

## Increment 18 record: hyperfart-plot self-contained HTML output

This increment runs on branch `increment-18-plot-html` from `main` at
`9e80637ef8ad3bdceefbcca5dca49158858c72a1`. Changed files:
`src/plot_render.f90` (deterministic HTML document wrapper that removes only
the leading SVG XML declaration and newline, embeds the inline SVG, and escapes
the title with `xml_escape`), `src/hyperfart_plot.f90` (`--html FILE` and
`--html=FILE` parsing, duplicate, missing, empty, and dash rejection, combined
`--svg` and `--html` rejection, shared selector, `--bins`, and input-count rules,
HTML file writes through the existing write-error pattern, and shared chart
output routing with matching terminal stdout), `test/test_plot.f90` (HTML unit
checks for doctype, exact fixed structure, ending newline, XML declaration
removal, unchanged SVG embedding, title escaping including C0 replacement,
declaration-free input, and determinism), `test/test_hyperfart_plot.py`
(cli HTML checks for all five chart types with inline SVG ElementTree parsing,
byte equality to `--svg` after declaration removal, terminal stdout equality,
repeat and `env -i PATH=/nonexistent` determinism, forbidden-element checks,
`--html=` equals form, `--bins` acceptance, escaping title check, and the
HTML error matrix), `README.md`, `docs/usage.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No new source file was added and `Makefile`,
all non-plot `src/` files, `bench/` artifacts, `doc/` files, `.github/`,
`STATE.md`, `docs/FINDINGS.md`, `docs/output.md`, `docs/compatibility.md`, and
non-plot test files are unchanged.

`bin/hyperfart-plot` is 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`.
`bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bench/scoreboard-linux-x86_64.json` remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
`bench/performance-profile-debug-report-linux-x86_64.json` remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

HTML document output: `--html FILE` and `--html=FILE` emit `<!DOCTYPE html>`,
`<html lang="en">`, `<head>`, `<meta charset="utf-8">`, one `<title>`, `</head>`,
`<body>`, the selected inline `<svg>` element, `</body>`, and `</html>` with no
indentation and a final newline. The title names the chart and metric, or the
parameter versus metric for parametrized charts, and uses `xml_escape`. The
inline SVG is the selected `--svg` chart with only the leading
`<?xml version="1.0" encoding="UTF-8"?>` line and newline removed; the HTML
file contains no XML declaration, script, link, image, iframe, CSS import,
`url(`, `font-family`, or external reference beyond the SVG `xmlns` URL. Charts
selected by `--html` are the histogram default and the progression, whisker,
comparison, and parametrized charts, with the same selector, `--bins`,
input-count, validation, and error rules as `--svg`. On the local
`/tmp/hf-pres/a.json` and `b.json` fixtures, histogram, progression, whisker,
comparison, and parametrized HTML files were 4,043, 1,825, 2,328, 1,958, and
2,903 bytes, each with zero XML declarations and one `http` occurrence. For each
of the five chart types, `test/test_hyperfart_plot.py` verifies the HTML
structure, parses the inline SVG with ElementTree, compares the inline SVG bytes
with the corresponding `--svg` file after declaration removal, compares HTML
stdout with the `--svg` stdout, verifies repeated and `env -i PATH=/nonexistent`
HTML runs are byte-identical, and rejects forbidden elements. The HTML option
matrix covers duplicate, missing, empty, `--html -`, and `--html=-` arguments,
combined `--svg` and `--html`, selector conflicts including
`--html --histogram --progression`, `--bins` with progression, whisker,
comparison, or parametrized HTML, zero and multiple input files for histogram,
progression, and whisker HTML, zero input files for comparison and parametrized
HTML, unwritable paths, missing input, and parametrized validation failure;
usage errors exit 2 with empty stdout and no file, and runtime errors exit 1
with `Error:` and empty stdout. Unit tests check the exact wrapper structure,
declaration removal, unchanged embedding, title escaping including `& < > " '`
and C0 replacement, declaration-free input, and determinism.

Baseline preservation: the pre-change `bin/hyperfart-plot` from base
`9e80637e` has sha256
`bdafaaf055dd6c64138dbee66a5fd698312fee688da5c0e94941001a0ce0bb40` (208,600
bytes). On `/tmp/hf-pres/a.json` and `b.json`, default summary, `--histogram`,
`--progression`, `--whisker`, `--comparison`, `--parametrized`, and the five
`--svg` invocations plus `--histogram --svg` produced byte-identical stdout and
chart files between the pre-change and new binaries (`diff -r` exited 0).
`--html -` and `--html=-` exited 2 with empty stdout and created no `-` file;
`git diff --stat` lists only the eight allowed paths.

Local gates: `make clean && make build && make test` exited 0 in 72 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY style and progress markers, `passed: install target checks`,
`passed: plot json, statistics, welch, and render tests`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 23
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (17 files, 201 imports: 201 stdlib, 0 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. The Fortran plot unit test took 0.002 s and
the Python CLI test took 0.17 s. `sh test/test_install.sh ./bin/hyperfart`
exited 0 in 0.03 s; `python3 test/verify_documentation.py ./bin/hyperfart`
exited 0 in 0.04 s with 7 files, 96 links, 76 anchors, 27 help options, 30
documented options, 3 documented exceptions, 27 long options, 17 short options,
8 man sections, and 3 completions; `python3 test/test_probe_definitions.py`
exited 0 in 0.04 s; `git diff --check` exited 0. Expected CI time change is
about +1-2 s from compiling the extended plot modules and tests, with no
workflow or job changes; recent CI runs were 107-154 s and the post-merge PR
#59 merge run was 140 s. Deferred work remains any gnuplot-over-CSV fallback
decision and F7 Unicode width parity; HTML output is implemented, raw non-ASCII
bytes remain preserved without UTF-8 validation, the plot binary remains
Fortran/libc-only, the reference `--log-x`, `--log-y`, `--titles`, and
deprecated `--parameter-name` script options are not implemented, and
`docs/FINDINGS.md` is unchanged.

## Increment 19 record: F7 Unicode display-width core and range tables

This increment runs on branch `increment-19-f7-width-core` from `main` at
`d01c32b1e3f8fd967b7b093d77f8d9039b87d040`. Changed files:
`src/display_width.f90` (new `display_width_mod` with pure
`unicode_display_width`), `src/display_width_tables.inc` (new generated
Unicode 16 range tables), `test/test_progress.f90` (new
`test_unicode_display_width` subroutine with 26 unit checks; existing tests and
comments unchanged), `Makefile` (test-only `$(TEST_BUILD_DIR)/display_width.o`
rule and `$(BIN_DIR)/test_progress` prerequisite and link addition),
`docs/FINDINGS.md` (F7 pointer and evidence update), `docs/measurement.md`,
and `docs/hyperfine-parity-plan.md`. `src/progress.f90`, all other `src/`
files, product binaries, existing test assertions, all other docs, and bench
artifacts are unchanged. The module is not linked into `bin/hyperfart` or
`bin/hyperfart-plot`; `progress_display_width` still strips ANSI escapes and
counts each non-escape scalar as one column, so the documented F7 compatibility
exception remains and F7 stays Open.

Module behavior: `unicode_display_width` decodes valid UTF-8 greedily, counts
each invalid or truncated byte as one column and advances one byte, and applies
width precedence: printable ASCII 1, C0 and C1 controls 0, explicit U+2D7F
width 1, U+115F and U+17A4 width 2, U+17D8 width 3; zero width for Mn/Me/Cf
ranges, Hangul V/T ranges U+1160..U+11FF and U+D7B0..U+D7FF, and prepended marks
U+0605, U+070F, U+0890, U+0891, and U+08E2; East Asian W/F ranges width 2; wide
emoji ZWJ clusters count the leading width-2 base and each joined wide emoji
adds 0 while intervening zero-width marks preserve the pending join; all other
codepoints width 1. The module header lists unported sequence rules (CRLF,
VS16 and emoji presentation, keycaps, modifiers, punctuation variation
selectors, script ligatures, and unassigned-property edge cases) as part of the
F7 integration decision. The module uses only Fortran intrinsics and the
included table and adds no runtime dependency.

Tables: generated from Python 3.14 `unicodedata.unidata_version` 16.0.0 with
the standard library only; the file has 122 East Asian W/F ranges and 368
Mn/Me/Cf ranges, 134 lines, 8,015 bytes, and sha256
`433a3cfc455ac68148a795070cefc7131eba37b4c5b2a38253da11991f8025c2`.
Generator command (run from the repository root; `cmp` exits 0 when rerun to a
temporary file):

```sh
python3 - > /tmp/display_width_tables.inc <<'PY'
import unicodedata

def collect(predicate):
    ranges = []
    start = None
    previous = None
    for code in range(0x110000):
        if predicate(code):
            if start is None:
                start = code
            elif code != previous + 1:
                ranges.append((start, previous))
                start = code
            previous = code
    if start is not None:
        ranges.append((start, previous))
    return ranges

def emit_array(target, values):
    lines = [f"  integer, parameter :: {target} = [ &"]
    width = 8
    for index in range(0, len(values), width):
        chunk = values[index:index + width]
        body = ", ".join(str(value) for value in chunk)
        if index + width < len(values):
            lines.append(f"    {body}, &")
        else:
            lines.append(f"    {body} ]")
    return lines

wide = collect(lambda code: unicodedata.east_asian_width(chr(code)) in ("W", "F"))
zero = collect(lambda code: unicodedata.category(chr(code)) in ("Mn", "Me", "Cf"))

lines = []
lines.append("! Generated Unicode 16 display-width range tables.")
lines.append(f"! Source: Unicode {unicodedata.unidata_version} data via Python standard-library unicodedata.")
lines.append(f"! East Asian Wide/Fullwidth ranges: {len(wide)}; General_Category Mn/Me/Cf ranges: {len(zero)}.")
lines.append("! Regenerate with the command recorded in docs/measurement.md; do not edit by hand.")
lines.append(f"  integer, parameter :: wide_range_count = {len(wide)}")
lines.extend(emit_array("wide_range_low(wide_range_count)", [low for low, _ in wide]))
lines.extend(emit_array("wide_range_high(wide_range_count)", [high for _, high in wide]))
lines.append(f"  integer, parameter :: zero_range_count = {len(zero)}")
lines.extend(emit_array("zero_range_low(zero_range_count)", [low for low, _ in zero]))
lines.extend(emit_array("zero_range_high(zero_range_count)", [high for _, high in zero]))
print("\n".join(lines))
PY
cmp /tmp/display_width_tables.inc src/display_width_tables.inc
```

Width evidence: `test/test_progress.f90` adds 26 checks in
`test_unicode_display_width` and keeps every existing assertion and comment,
including the pinned scalar-width CJK and three-row exception checks. Measured
widths: empty 0, ASCII `abc` 3; braille spinner U+280B, bar glyphs U+2588 and
U+2591, and `µ` U+00B5 each 1; U+4E2D 2 and 26 CJK scalars 52; U+0301 0, 25
combining marks 0, and `a` plus 25 combining marks 1; one family ZWJ sequence
(`U+1F468 ZWJ U+1F469 ZWJ U+1F467 ZWJ U+1F466`) 2 and five family sequences
10; `a` plus ZWJ plus U+1F468 3 and `a` plus ZWJ plus `b` 2; U+1160, U+1161,
and U+11A8 0; U+115F 2, U+17A4 2, U+17D8 3, U+2D7F 1; C0 byte 0; invalid byte
0xFF 1; truncated E4 B8 2; and a repeated complex-string call returns the same
width. The test binary prints `passed: progress rendering helpers`.

Makefile wiring: adds `$(TEST_BUILD_DIR)/display_width.o:
src/display_width.f90 src/display_width_tables.inc` compiled with
`$(TEST_FFLAGS)` and adds `$(TEST_BUILD_DIR)/display_width.o` only to the
`$(BIN_DIR)/test_progress` prerequisite and link command. `LIB_SRCS`,
`APP_OBJS`, `build`, and product targets are unchanged.

Unchanged artifacts: `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bin/hyperfart-plot` remains 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`;
`bench/scoreboard-linux-x86_64.json` remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
`bench/performance-profile-debug-report-linux-x86_64.json` remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.
Falsifier: a changed binary or bench hash, a changed `src/progress.f90`, or a
Makefile change outside the test rule would refute the staged test-only slice
claim.

Gates: `make clean && make build && make test` exited 0 in 72 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: progress rendering
helpers`, `passed: leak audit (11 cases)`, the PTY style and progress markers
(`pty style layouts ok`, `pty progress rendering ok`, `ok: pty progress
rendering, phases, widths, and visibility`), `passed: install target checks`,
plot markers (`passed: plot json, statistics, welch, and render tests`,
`passed: hyperfart-plot cli tests`), `passed: runtime dependency gate (2
binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`,
`passed: python standard-library import gate (17 files, 201 imports: 201
stdlib, 0 local)`, and `ok: differential report consistency: 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic)`. `sh
test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.04 s with 7 files,
96 links, 76 anchors, 27 help options, 30 documented options, 3 documented
exceptions, 27 long options, 17 short options, 8 man sections, and 3
completions; `python3 test/test_probe_definitions.py` exited 0 in 0.03 s;
`git diff --check` exited 0. Expected CI time change is about +0.5-1 s from
compiling the module and running the added unit checks, with no workflow
change; recent CI runs were 107-154 s and the post-merge PR #60 runs were
147 s and 146 s. F7 remains open; the planned next integration step wires
`unicode_display_width` into `progress_display_width`, updates progress/PTY
tests and `docs/compatibility.md` and `docs/output.md`, refreshes the
differential, scoreboard, and accuracy artifacts, then closes F7 if evidence
supports it.

## Increment 20 record: F7 progress display width integration and artifact refresh

This increment ran on branch `increment-20-f7-integration` from `main` at
`78db6d8d235c9903f5cfd0383f713d1c7cbd15e1`. Changed files:
`src/progress.f90` (ANSI CSI stripping preserved, width returned from
`unicode_display_width`), `src/display_width.f90` (U+A8FA zero width and
residual header list), `Makefile` (`display_width.o` product rule,
`progress.o` prerequisite, `APP_OBJS`, and test `progress.o` prerequisite),
`test/test_progress.f90` (wide, combining, ZWJ, ANSI-stripped, U+A8FA, and
row-clear checks), `bench/scoreboard-linux-x86_64.py` and
`bench/accuracy-linux-x86_64.py` (candidate constants and scoreboard hash),
the refreshed `bench/scoreboard-linux-x86_64.json`,
`bench/accuracy-linux-x86_64.json`, and
`bench/differential-linux-x86_64.json`, `docs/compatibility.md`,
`docs/output.md`, `docs/usage.md`, `docs/FINDINGS.md`, this record, and the
parity plan record. `src/display_width_tables.inc` remains unchanged at sha256
`433a3cfc455ac68148a795070cefc7131eba37b4c5b2a38253da11991f8025c2`;
`bin/hyperfart-plot` remains 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`;
`bench/performance-profile-debug-report-linux-x86_64.json` remains 46,023
bytes sha256 `6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`;
all other historical and frozen bench artifacts are unchanged.

Integration: `progress_display_width` strips ANSI CSI sequences and standalone
`ESC` bytes into a cleaned string and returns `unicode_display_width`. It
stays pure, preserves existing ASCII, template, and ANSI behavior, and
replaces scalar counting and continuation-byte skipping. New `bin/hyperfart`
is 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
reproduced by two clean builds.

Width tests: `test_unicode_display_width` retains its prior checks and adds
U+A8FA width 0. `test_fraction_and_display_width` pins CJK U+4E2D width 2,
ANSI-stripped CJK width 2, 25 combining `a\u0301` pairs width 25, five family
ZWJ sequences width 10, and row counts at 40 columns for `Benchmark 1: ` plus
each name with the 48-column template: 4 for 26 CJK, 3 for 25 combining pairs,
and 3 for five family-ZWJ sequences. Existing ASCII, template, ANSI, bar,
spinner, and micro-sign checks are unchanged. The test binary prints `passed:
progress rendering helpers`.

PTY verification used a temporary Python harness (not committed) attaching
stderr to a 40-column PTY with `--style nocolor -r 1 -w 0 -n <name> 'sleep
0.25'` against `/tmp/hf-ref-impl/target/release/hyperfine` and
`./bin/hyperfart`:

| Case | Reference clear rows | Candidate clear rows | Both exit |
| --- | --- | --- | --- |
| 26 CJK characters | 4 | 4 | 0 |
| 25 `a\u0301` pairs | 3 | 3 | 0 |
| Five family-ZWJ sequences | 3 | 3 | 0 |

Artifact refresh on clean worktrees: `bench/scoreboard-linux-x86_64.py` exited
0 in 97.26 s with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, provenance `all_checks_passed: true`, all
nine provenance checks true, and candidate provenance matching 398,416 bytes
sha256 `395e9f09...`; artifact 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`. The
accuracy script exited 0 in 45.29 s with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, provenance `all_checks_passed: true`, all
six `host_baseline_status` checks true,
`repo_worktree_clean_at_run_time: true`, and
`phase3_input.source_artifact_sha256` matching the refreshed scoreboard hash;
artifact 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`. Two
differential runs exited 0 in 66.78 s and 66.84 s against the pinned reference
with candidate provenance 398,416 bytes sha256 `395e9f09...`; both recorded
318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic) with
identical per-probe statuses. The committed report is run 1: 931,424 bytes
sha256 `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`.
Falsifier: a candidate PTY clear count differing from 4, 3, or 3, a nonzero
nondeterministic probe count, changed probe statuses, or a changed
`bin/hyperfart-plot` or frozen artifact hash would refute the claims above.

Gates: baseline before edits `make clean && make build && make test` exited 0
in 71.66 s; the gate after code and test edits exited 0 in 72.21 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: progress rendering
helpers`, `passed: leak audit (11 cases)`, PTY markers `ok: pty compact and
wide layouts and style color selection` and `ok: pty progress rendering,
phases, widths, and visibility`, `passed: install target checks`, plot markers
`passed: plot json, statistics, welch, and render tests` and `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (17 files, 201 imports: 201 stdlib, 0 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. Expected CI time change is about +1-2 s for
the additional display-width code and tests, with no workflow change; the
post-merge PR #61 CI runs were 147 s and 152 s.

Findings: F7 is closed with the integration, width and PTY evidence, refreshed
artifact provenance, and removal of the wide/combining exception from
`docs/compatibility.md` and `docs/output.md`. F20 records residual unported
`unicode-width 0.2.2` sequence rules (CRLF, VS16 and emoji presentation, keycap
and emoji modifier sequences, punctuation variation-selector pairs, script
ligatures, `Prepend` characters outside the five prepended marks, and
unassigned-property edge cases) as an open documented limit with owner
implementation, pointer, trigger, reproducer, and closure criterion. The
register open set is F4, F5, F10, F15, F16, F17, F19, and F20; F3 remains
deferred, and F7 joins the closed set.

## Increment 21 record: final help and error text audit, documentation consistency, and branch cleanup

This increment ran on branch `increment-21-final-audit` from `main` at
`97af151ae1d9719644832d9f876e4337774d6928`. Changed files:
`docs/compatibility.md`, `docs/FINDINGS.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No source, test, bench, binary, artifact,
workflow, or `STATE.md` change.

Unchanged artifacts: `bin/hyperfart` is 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`;
scoreboard sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`;
accuracy sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`;
differential report sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e` with
318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic);
performance profile sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`;
and display-width tables sha256
`433a3cfc455ac68148a795070cefc7131eba37b4c5b2a38253da11991f8025c2`.

Baseline gate: `make clean && make build && make test` exited 0 in 70.82 s
(build 5.14 s, test 65.68 s) with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: progress rendering helpers`,
`passed: leak audit (11 cases)`, PTY markers `pty style layouts ok`,
`ok: pty compact and wide layouts and style color selection`, `pty progress
rendering ok`, and `ok: pty progress rendering, phases, widths, and
visibility`, `passed: plot json, statistics, welch, and render tests`,
`passed: hyperfart-plot cli tests`, `passed: install target checks`, `passed:
runtime dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1)`, `passed: python standard-library import gate (17 files, 201
imports: 201 stdlib, 0 local)`, and `ok: differential report consistency: 318
probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic)`.

Help and error text audit: representative direct comparisons of
`./bin/hyperfart` and `/tmp/hf-ref-impl/target/release/hyperfine` ran in fresh
temporary directories per command and compared exit status, stdout, and stderr;
committed differential probe statuses were read without refreshing the report.

| Category | Commands or probe IDs | Observed difference class | Documented status |
| --- | --- | --- | --- |
| Help and version | `--help`, `-h`, `--help true`, `--version`, `-V`, `--version true`; `cli_help_long`, `cli_help_short`, `cli_help_with_command`, `cli_version_long`, `cli_version_short`, `cli_version_with_command` | Exit 0 both; program name and version identity (`hyperfart 0.1.0` versus `hyperfine 2.0.0`); shorter help prose, wrapping, blank-line whitespace, and example set (`--metrics time_cpu,time_user` versus `--metrics time_cpu,instructions`) | Documented under CLI and parsing and report normalization |
| Parse and usage errors | Unknown long and short options, missing command, missing value, repeated option, `-S -N`, `--show-output --output`, `--show-output --style`, invalid `--style`/`--runs`, removed `--reference`, standalone `--unit`, `--run`; `cli_*` and `exit_*` identity probes | Exit 2 both; exact match for missing value, invalid value, and `--reference`; program-name identity for usage lines, conflicts, repeats, missing command, and guard example; unknown-option, abbreviation, and standalone-unit raw lines omit two leading spaces before clap `tip:` lines (horizontal whitespace normalized) | Documented identity substitution and normalization; tip indentation noted in `docs/compatibility.md` |
| Post-clap and runtime errors | Unknown metric, invalid metric unit, empty and duplicate metric, bad `--env` assignment, guard assignment, missing shell executable, empty and whitespace commands, unterminated quote, invalid `--debug-mode` command, export open and write failures; `exit_metrics_*`, `exit_env_bad_assignment`, `guard_assignment`, `shell_missing_executable_calibration`, `cli_empty_command`, `cli_whitespace_command`, `param_direct_unterminated_quote`, `exit_export_*` | Exit 1 both except empty command exit 2 both; exact wording matches for metrics, environment, shell, empty and whitespace command, unterminated quote, export open, and export write stderr; guard differs only by program name; invalid debug command exits 1 with `Error: Invalid --debug-mode ...` where the reference panics with exit 101; export write stdout differs by timing and retained lines | Documented under exit status and diagnostics, run-count selection, JSON metadata, and retained-line exceptions |
| Matched probes | `exit_metrics_unknown`, `exit_metrics_unit_invalid`, `exit_metrics_empty`, `exit_metrics_duplicate`, `exit_env_bad_assignment`, `exit_runs_zero`, `exit_runs_noninteger`, `exit_missing_runs_value`, `exit_export_empty_path`, `exit_export_missing_dir`, `exit_export_directory_path`, `param_direct_unterminated_quote`, `cli_empty_command`, `cli_whitespace_command`, `shell_missing_executable_calibration`, `shell_custom_unterminated`, `cli_hidden_reference_bare`, `cli_hidden_reference_value`, `cli_hidden_debug_mode`, `exit_runtime_not_found`, `diagnostics_error_prefix_full` | Match | Stay matched in the committed 318-probe report |

Decision: keep candidate help and error wording where the documented
differences cover it and keep reference wording where compatibility requires
it; no code or help-text change is needed. The audit added one docs-only
clarification in `docs/compatibility.md`: raw help output omits trailing spaces
on reference blank lines and unknown-option parse errors omit the reference's
two leading spaces before clap `tip:` lines; both are horizontal whitespace
normalized by the differential harness. No undocumented behavior difference
remains.

Consistency: F10 active references were updated from PR #61 and merge
`bdd55c92098488de3c0a3b1b90d622f1743424dd` to PR #62 and merge
`3671cf05a74b4ddf6cce3bd4426b58df42ef97a2` in `docs/FINDINGS.md` and the
current findings paragraph of `docs/hyperfine-parity-plan.md`, with
`Decisions: None`, `Open findings: None`, and a read-only `STATE.md` re-check
in increment 21. The register open set remains F4, F5, F10, F15, F16, F17,
F19, and F20; F3 remains deferred; F7 and F18 remain closed; no status changed.
Checked against the current tree: binary and artifact hashes, the 318-probe
summary, unchanged performance profile, F7 closed and F20 open, R1 and R2 gates
in `make test`, the plot feature and deferred list (only the gnuplot-over-CSV
decision besides F19, F20, and the accepted limits), and the README, usage,
output, compatibility, measurement, parity plan, and findings statements. No
discrepancy outside the four allowed docs was found; the increment 5 307-probe
area table in the parity plan remains historical.

Branch cleanup: `gh pr list --state merged --limit 200 --json headRefName,headRefOid` returned 62 merged pull requests. Pre-cleanup local branch count was 59 (58 before creating `increment-21-final-audit`); 57 local branches had a tip SHA equal to the matching merged PR `headRefOid` and branch name, and were deleted with `git branch -D`. `main` and the current branch `increment-21-final-audit` were not deleted. Post-cleanup local branch count is 2, deleted count is 57, and remaining unmatched count is 0. Remote refs were unchanged (`git for-each-ref refs/remotes/` before and after identical, 61 refs including `origin/HEAD`), the current branch remained `increment-21-final-audit`, and `git status` was clean.

Final acceptance on the documentation tree: `make clean && make build && make test` exited 0 in 71.90 s (build 5.14 s, test 66.77 s) with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all baseline markers intact; `sh test/test_install.sh ./bin/hyperfart`, `python3 test/verify_documentation.py ./bin/hyperfart`, `python3 test/test_probe_definitions.py`, and `git diff --check` exited 0. Expected CI time change is about 0 s because the change is documentation only; recent CI runs were 105-301 s and post-merge PR #62 runs were 125 s and 115 s. Remaining deferred items are F3, F4, F5, F10, F15, F16, F17, F19, F20, and the gnuplot-over-CSV decision.

## Phase 1 increment 2a record: bench_common bootstrap and R2 allowlist

This increment ran on branch `phase-1-increment-2a-bench-helpers` from `main`
at `b65b8d756768a2d76c14bfbf2492a85ac8b3a90b`. Changed files:
`bench/bench_common.py` (new), the seven `bench/*.py` scripts
(`accuracy-linux-x86_64.py`, `adopted-build-linux-x86_64.py`,
`baseline-linux-x86_64.py`, `build-variants-linux-x86_64.py`,
`scoreboard-linux-x86_64.py`, `shell-cpu-separation-linux-x86_64.py`, and
`tool-overhead-linux-x86_64.py`), `test/test_python_imports.py`,
`docs/FINDINGS.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/`, `bench/*.json`, workflow, binary,
other `test/`, or `STATE.md` change.

Helpers migrated: 7 of 38 helper names migrated and 31 remaining. The migrated
names are `utc_now`, `sha256_file`, `parse_stripped_state`,
`locale_snapshot`, `build_effective_environment`, `order_for_index`, and
`order_name`; each of the seven scripts imports its former helper names from
`bench_common` and keeps `main` and `parse_args` local. The remaining 31 names
are `collect_candidate_provenance`, `collect_host`, `collect_locale_record`,
`collect_reference_provenance`, `collect_toolchain`, `describe_binary`,
`parse_os_release`, `read_cpu_frequency`, `read_cpu_model`, `read_loadavg`,
`read_perf_event_paranoid`, `read_self_status_memory`, `read_total_memory`,
`version_record`, `instrument_description`, `parse_elapsed`,
`parse_perf_stderr`, `parse_time_report`, `record_failure`,
`run_bounded_invocation`, `run_command`, `run_workload`, `summarize`,
`summarize_metrics`, `workload_argv`, `ExperimentError`,
`extract_link_command`, `load_baseline_module`, `run_measurement_pass`,
`run_read_command`, and `run_shell`. An AST scan of top-level `FunctionDef`
and `ClassDef` nodes in the seven scripts finds 0 occurrences of the seven
migrated names and leaves `main` and `parse_args` local.

R2 allowlist: `test/test_python_imports.py` defines
`ALLOWED_LOCAL_MODULES = frozenset({"bench_common"})` and classifies a module
as local only when its stem is in that explicit allowlist and exists under
`test/` or `bench/`; other repository-local stems, third-party modules, and
relative imports fail. `python3 -B test/test_python_imports.py` exited 0 with
`passed: python standard-library import gate (18 files, 201 imports: 194
stdlib, 7 local)`, and `python3 -B test/test_python_imports.py bench` exited 0
with `passed: python standard-library import gate (8 files, 123 imports: 116
stdlib, 7 local)`. Temporary-file checks: importing `bench_common` exited 0;
importing `test_iteration`, importing `other_local`, importing `numpy`, and a
relative import each exited 1 with the disallowed-import or relative-import
diagnostic; temporary files were removed.

Equivalence: before edits, `sha256sum bench/*.json bin/hyperfart
bin/hyperfart-plot STATE.md` and `python3 -B` AST parses of the seven scripts
recorded the baseline, and `--help` stdout, stderr, and exit status snapshots
were captured from temporary `b65b8d7` copies under `/tmp`. After edits,
`python3 -B` parses of all eight bench Python files succeeded; `--help` stdout,
stderr, and exit 0 were byte-identical for all seven scripts; representative
`parse_args` namespaces matched old versus new for all seven scripts with
repository-root path normalization for the `/tmp` old copies; helper
signatures and `__module__` bindings matched `bench_common`; `utc_now()`
returned an ISO-Z string; `sha256_file` matched the baseline digest on a known
temporary fixture; `parse_stripped_state` matched on six `stripped`,
`not stripped`, unknown, and mixed-case fixtures; `locale_snapshot` matched
on a fixed environment dict with the script `LOCALE_VARIABLES` tuples (14
keys); `build_effective_environment` matched on three environment dicts
including `LC_ALL` removal and `LC_NUMERIC=C`; `order_for_index` matched for
0 through 3; `order_name` matched for both orders; and the baseline module
attributes read by `adopted-build-linux-x86_64.py` and
`build-variants-linux-x86_64.py` remained present. The old scripts are
`/tmp` copies of `b65b8d7`; the comparison harness was temporary and removed.

Artifact and ledger hashes remain unchanged from the baseline: all 19
`bench/*.json` files, `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`,
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`, and
`STATE.md` sha256
`fadf132eb1db1e15675913c41bfbbf2a5815ba3c129d2c6a4deaa8ffa7b98df1`.
`STATE.md` records only the PR #64 row (merge commit
`fab725da7acf602a87a6dc94b54e759ffd4ca5d5`, reviewed commit
`549836b6cabab6f01da048fafa70bb44aa19e916`), `Decisions: None`, and `Open
findings: None`; F10 remains open and `STATE.md` was read only.

Gates: baseline `make clean && make build && make test` exited 0 in 72 s and
the post-edit run exited 0 in 70 s, both with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including
`passed: leak audit (11 cases)`, `passed: runtime dependency gate`, the R2
gate, and `ok: differential report consistency: 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic)`. Expected CI change is about 0 to
1 s because the R2 scan reads one new file and seven local import nodes with no
workflow or product change; observed `main` CI runs were 138-149 s overall and
129-140 s for the Linux test job. F19 remains open with 7 of 38 helper names
migrated; the current findings section in `docs/hyperfine-parity-plan.md` and
`docs/FINDINGS.md` carry the partial progress and the F10 pointer.

## Phase 1 increment 2b record: parsing helpers moved to bench_common

This increment ran on branch `phase-1-increment-2b-bench-helpers` from `main`
at `8d1fd198c4a194d9f55b1320e4cf67564b9ed868`. Changed files:
`bench/bench_common.py`, `bench/accuracy-linux-x86_64.py`,
`bench/baseline-linux-x86_64.py`, `bench/scoreboard-linux-x86_64.py`,
`bench/shell-cpu-separation-linux-x86_64.py`,
`bench/tool-overhead-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
other test, workflow, artifact, binary, `STATE.md`, `bench/*.json`, or R2 gate
change. Five helper names moved to `bench/bench_common.py`:
`parse_elapsed`, `parse_perf_stderr`, `parse_time_report`, `workload_argv`, and
`parse_os_release`. Progress is 12 of 38 helper names migrated and 26
remaining, with 97 duplicate helper occurrences left in the seven scripts. An
AST scan of top-level functions and classes in the seven scripts finds 0
definitions of the five moved names, 26 remaining helper names with 97
occurrences, and only `main`, `parse_args`, and those 26 names repeated across
scripts. `parse_time_report` preserves the 13-field scoreboard schema and the
5-field tool-overhead schema as `parse_time_report_scoreboard` and
`parse_time_report_tool_overhead`, imported as `parse_time_report` in the
respective script; `parse_os_release` has one implementation matching both
source forms; `workload_argv` uses `WORKLOAD_METRICS_LIST` in `bench_common`,
equal to the unchanged script-visible `METRICS_LIST` constants. The unused
`re` import in `bench/tool-overhead-linux-x86_64.py` was removed after its only
reference left with `parse_time_report`; other script imports remain
referenced.

Equivalence: `bench/*.json`, binary, and `STATE.md` hashes were captured
before edits; old-versus-new output snapshots came from a temporary detached
worktree at `8d1fd198` under `/tmp`. `parse_elapsed` matched both scripts for
`0:01.50` (1.5), `1:02:03.25` (3723.25), ` 2:03.5 ` (123.5), and the `ValueError`
message for `bad`; both old and new also reject `1.5` with the same
`unrecognized elapsed time format` error. `parse_perf_stderr` matched on the
fixture with two event lines, one non-JSON warning, one malformed JSON line,
one non-object JSON line, one missing counter-value line, and one duplicate
event line for both scripts. `parse_time_report` matched the full 13-field
report and the 5-field report for both scripts, including the sorted
missing-field `ValueError` messages; the scoreboard schema keeps the extra
fields and the tool-overhead schema keeps its shorter schema. `workload_argv`
matched exact argv lists for `csv_path=None` and a `Path` csv path on both
workloads for both scripts, and the metrics value equals `METRICS_LIST`.
`parse_os_release` matched on `/etc/os-release` for all five scripts and both
source forms equal. `--help` stdout, stderr, and exit 0 matched byte-for-byte
for all seven scripts, and representative `parse_args` namespaces matched for
the five editable scripts. R2 scans exited 0: default `passed: python
standard-library import gate (18 files, 202 imports: 195 stdlib, 7 local)` and
bench `passed: python standard-library import gate (8 files, 124 imports: 117
stdlib, 7 local)`. `python3 test/verify_documentation.py ./bin/hyperfart`,
`python3 test/test_probe_definitions.py`, and `git diff --check` exited 0.

Artifact and ledger hashes are unchanged from the `8d1fd198` baseline: all 19
`bench/*.json` files, `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`,
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`, and
`STATE.md` sha256
`730ee021858b137f9cdab00013ded39f5189501ee32824a405e17b92a9c59323`.
`STATE.md` records the PR #64 and PR #65 rows (PR #65 merge
`0690196f5d4dd02a1155975b95bce80e9e92cf96`, reviewed
`2fd0f05ab971be6799a327664d30106b17d28415`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran.

Gates: baseline `make clean && make build && make test` exited 0 in 71.60 s and
the post-edit run exited 0 in 71.01 s, both with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, PTY, install, plot, R1, R2, the 318-probe differential
(`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and documentation
verification. Expected CI change is about 0 s; observed post-merge `main` CI for
PR #65 was 116 s run / 109 s job for merge commit `0690196f` and 143 s run /
134 s job for ledger commit `8d1fd198`. F19 remains open with 12 of 38 helper
names migrated and 26 remaining; F10 remains open, and the `STATE.md` pointer
in `docs/FINDINGS.md` and the parity plan current findings section records the
PR #64 and PR #65 rows and sha256
`730ee021858b137f9cdab00013ded39f5189501ee32824a405e17b92a9c59323`.

## Phase 1 increment 2c record: summarization and version helpers moved to bench_common

This increment ran on branch `phase-1-increment-2c-bench-helpers` from `main`
at `a086b8bb43c6f30becd4b77ac298995fe5ab7995`. Changed files:
`bench/bench_common.py`, `bench/accuracy-linux-x86_64.py`,
`bench/baseline-linux-x86_64.py`, `bench/scoreboard-linux-x86_64.py`,
`bench/shell-cpu-separation-linux-x86_64.py`,
`bench/tool-overhead-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, workflow, artifact, binary, `STATE.md`, `bench/*.json`, or R2 gate
change. Four helper names moved to `bench/bench_common.py`: `summarize`,
`summarize_metrics`, `record_failure`, and `version_record`. Progress is 16 of
38 helper names migrated and 22 remaining, with 80 duplicate helper
occurrences left in the seven scripts. An AST scan of top-level functions and
classes in the seven scripts finds 0 definitions of the 16 migrated names, 22
remaining helper names with 80 occurrences, and only `main`, `parse_args`, and
those 22 names repeated across scripts. Each of the five editable scripts
imports the appropriate `bench_common` bindings; `version_record` is bound to
the script-local `run_command` with `functools.partial`, preserving the
`(argv)` call signature in accuracy, scoreboard, shell-cpu, and tool-overhead
and the `(name, argv)` signature in baseline. `run_command` remains local to
each script. The unused `statistics` import was removed from baseline and
scoreboard after their only remaining use left with `summarize`; other script
imports remain referenced.

Variant preservation: `summarize` keeps four distinct shapes and value-type
rules (`summarize_accuracy`, `summarize_scoreboard`, `summarize_shell_cpu`, and
`summarize_baseline`, with baseline and tool-overhead sharing the no-cast
variant); `summarize_metrics` keeps the direct-record lookup with optional
extractor for scoreboard and tool-overhead paired with each script's
`summarize` variant and the nested `summary_values` lookup for shell-cpu;
`record_failure` keeps accuracy's `case` field, scoreboard's `workload` field,
the shell-cpu and tool-overhead `block` parameter mapped to `phase`, and
tool-overhead's `index: int` annotation; `version_record` keeps the four result
shapes, including accuracy's `command_string` and always-present keys,
baseline's `(name, argv)` convention, `shlex.quote` joining, stdout-only output,
and conditional `stderr`/`error`, scoreboard's `shlex.join` and combined output
with always-present keys, and shell-cpu/tool-overhead combined output with
conditional `stdout`/`stderr`/`error`.

Equivalence: `bench/*.json`, binary, and `STATE.md` hashes were captured
before edits; old-versus-new snapshots came from temporary copies of `main` at
`a086b8bb` under `/tmp`. Exact recursive type and value comparisons matched for
all five scripts:

- `summarize`: old and new dicts matched on `[]`, `[5]`, `[1, 2, 3]`, and
  `[None, 1, 2]`, including accuracy's `count`, `variance`,
  `variance_definition`, `range`, and `variance_note`, scoreboard's `count`,
  `range`, and `stdev_note`, shell-cpu's `n` and float casting, and
  baseline/tool-overhead's `n` with int `min`/`max` types preserved.
- `summarize_metrics`: exact dict matched for scoreboard and tool-overhead on
  direct records with and without the optional extractor, and for shell-cpu on
  records with nested `summary_values`; each script retained its own
  `summarize` shape.
- `record_failure`: exact appended failure dicts matched for accuracy
  (`case`), scoreboard (`workload`), shell-cpu and tool-overhead (`block`
  mapped to `phase`), with `invocation=None` and a dict invocation, including
  `index` and `failure_detail`.
- `version_record`: exact dict matched on `["python3", "-c",
  "print('bench-version')"]`, a stderr-only command, and a missing command
  path for all five script bindings, including command quoting,
  `first_line`/`full_output`, conditional `stdout`/`stderr`/`error` keys,
  baseline's `(name, argv)` compatibility, and accuracy's error entry.

Helper call signatures also matched old versus new for all five scripts.
`--help` stdout, stderr, and exit 0 matched the `a086b8bb` baseline for all
seven scripts; for `adopted-build-linux-x86_64.py` the baseline was run with
its old source against the repository bench `__file__` because its default
output path is derived from `__file__`. Representative `parse_args` namespaces
matched for the five editable scripts. R2 scans exited 0: default `passed:
python standard-library import gate (18 files, 207 imports: 200 stdlib, 7
local)` and bench `passed: python standard-library import gate (8 files, 129
imports: 122 stdlib, 7 local)`. The baseline counts were 202 imports (195
stdlib, 7 local) and 124 imports (117 stdlib, 7 local); the increase is the two
standard-library imports added to `bench_common.py` and the five `functools`
imports in the editable scripts, minus the two removed unused `statistics`
imports. `python3 test/verify_documentation.py ./bin/hyperfart`,
`python3 test/test_probe_definitions.py`, and `git diff --check` exited 0.

Artifact and ledger hashes are unchanged from the `a086b8bb` baseline: all 19
`bench/*.json` files, `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`,
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`, and
`STATE.md` sha256
`f8201a0949abc9d1050453fb5fdb0d18dae5eb4884a88c7001177a011eb0bb03`.
`STATE.md` records the PR #64, PR #65, and PR #66 rows (PR #66 merge
`26c77e21d9001b1b3ac904e1b14f9a794a07b821`, reviewed
`94ffe5ab92ab3283056915006e95d0c104f8e13c`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran.

Gates: baseline `make clean && make build && make test` exited 0 in 71 s; the
post-edit run exited 0 in 72 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, PTY, install, plot, R1, R2, the 318-probe differential
(`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and documentation
verification. Expected CI change is about 0 s; observed post-merge `main` CI
for PR #66 was 143 s run / 134 s job for merge commit `26c77e21` (run
`52530354049`) and 139 s run / 131 s job for ledger commit `a086b8bb` (run
`52530367932`). F19 remains open with 16 of 38 helper names migrated and 22
remaining; F10 remains open with the pointer updated to the PR #64, PR #65,
and PR #66 rows and sha256
`f8201a0949abc9d1050453fb5fdb0d18dae5eb4884a88c7001177a011eb0bb03`; F20 is
unchanged.

## Phase 1 increment 2d record: host metadata readers moved to bench_common

This increment ran on branch `phase-1-increment-2d-bench-helpers` from `main`
at `ab9e68c725c17d0b032cb23b8883c772babcb9b9`. Changed files:
`bench/bench_common.py`, `bench/accuracy-linux-x86_64.py`,
`bench/baseline-linux-x86_64.py`, `bench/scoreboard-linux-x86_64.py`,
`bench/shell-cpu-separation-linux-x86_64.py`,
`bench/tool-overhead-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, workflow, artifact, binary, `STATE.md`, `bench/*.json`, or R2 gate
change. Four helper names moved to `bench/bench_common.py`:
`read_cpu_frequency`, `read_cpu_model`, `read_loadavg`, and `read_total_memory`.
Progress is 20 of 38 helper names migrated and 18 remaining, with 61 duplicate
helper occurrences left in the seven scripts. An AST scan of top-level
functions and classes in the seven scripts finds 0 definitions of the moved
names in the five editable scripts, imports of the original names from
`bench_common` in each script namespace (four names in accuracy, baseline,
scoreboard, and tool-overhead; `read_cpu_model`, `read_loadavg`, and
`read_total_memory` in shell-cpu-separation, which does not define or import
`read_cpu_frequency`), 18 remaining helper names with 61 occurrences, and only
`main`, `parse_args`, and those 18 names repeated across scripts. No script-
local wrapper definitions were added and no call sites or JSON/provenance
fields changed.

Variant preservation: `read_cpu_model` and `read_cpu_frequency` each had a
nested condition form in baseline and a combined condition form in accuracy,
scoreboard, shell-cpu-separation (model only), and tool-overhead. Both forms
are behaviorally identical; the shared helpers keep the exact result keys,
units, integer/float types, first-source preference for the cpufreq path, the
`/proc/cpuinfo` fallback for frequency, and `None` on OSError or no parse.
`read_total_memory` and `read_loadavg` had one identical implementation across
the five scripts; the shared helpers keep the exact keys, `kib`/`bytes`
integer relation, float load fields, optional `running_entities`,
`total_entities`, and `last_pid`, partial-record return on numeric parse
failure, and `None` on OSError.

Equivalence: old-versus-new snapshots came from temporary copies of `main` at
`ab9e68c7` under `/tmp`. On this host `read_cpu_model` returned the same string
(`AMD Ryzen 9 9950X3D 16-Core Processor`, `str`) old and new for all five
scripts, and the two source forms matched. `read_cpu_frequency` matched
structurally for all four scripts (same keys, `source`, `raw`, `unit`, integer
`khz`, float `mhz`, and volatile reading handled by structural comparison;
host source was the cpufreq path in kHz). `read_total_memory` matched exactly
for all five scripts, including `source`, `raw`, integer `kib`, and `bytes ==
kib * 1024`. `read_loadavg` matched key sets, value types, and structure for
all five scripts (volatile numeric loads and `last_pid` excluded from exact
value comparison). Controlled fixtures matched old and new for missing
`/proc/cpuinfo`, missing colon on a matching line, missing cpufreq fallback,
non-numeric frequency lines, missing or short or non-integer `MemTotal`, full
loadavg, bad numeric loadavg partial record, missing entities, bad entities,
bad pid, and OSError returning `None` for all applicable scripts. `--help`
stdout, stderr, and exit 0 matched the `ab9e68c7` baseline for all seven
scripts after normalizing the temporary baseline and repository paths (the
unchanged adopted-build script embeds the repository root in a default path,
so both runs used equal-length root paths); representative `parse_args`
namespaces matched for all ten cases on the five editable scripts. R2 scans
exited 0: default `passed: python standard-library import gate (18 files, 207
imports: 200 stdlib, 7 local)` and bench `passed: python standard-library
import gate (8 files, 129 imports: 122 stdlib, 7 local)`.

Artifact and ledger hashes are unchanged from the `ab9e68c7` baseline: all 19
`bench/*.json` files, `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`,
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`, and
`STATE.md` sha256
`1f792db06b6196a96d9cd391711c1c1549b21179ee5c62f8c0a1f35ff22eff58`.
`STATE.md` records the PR #64 through PR #67 rows (PR #67 merge
`2de9b9c854732d55a855a0bc980ed61c9723044d`, reviewed
`90ca205dff9e76abcc2ab0743c88252f16c85e43`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran.

Gates: baseline `make clean && make build && make test` exited 0 in 72.12 s;
the post-edit run exited 0 in 73.85 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, PTY, install, plot, R1, R2, the 318-probe differential
(`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and documentation
verification. Expected CI change is about 0 s; observed post-merge `main` CI
for PR #67 was 343 s run / 334 s job (201 s setup, about 128 s build/test) for
merge commit `2de9b9c8` (run `52532516929`) and 166 s run / 159 s job for
ledger commit `ab9e68c7` (run `52532529289`). F19 remains open with 20 of 38
helper names migrated and 18 remaining; F10 remains open with the read-only
`STATE.md` pointer updated to the PR #64 through PR #67 rows, merge
`2de9b9c854732d55a855a0bc980ed61c9723044d` (reviewed
`90ca205dff9e76abcc2ab0743c88252f16c85e43`), sha256
`1f792db06b6196a96d9cd391711c1c1549b21179ee5c62f8c0a1f35ff22eff58`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

## Phase 1 increment 2e record: provenance and metadata helpers moved to bench_common

This increment ran on branch `phase-1-increment-2e-bench-helpers` from `main`
at `b488b7e85af4ba2910781e78b4b7bb26512347d4`. Changed files:
`bench/bench_common.py`, all seven bench scripts (`accuracy`,
`adopted-build`, `baseline`, `build-variants`, `scoreboard`,
`shell-cpu-separation`, and `tool-overhead`), `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, workflow, artifact, binary, `STATE.md`, `bench/*.json`, or R2 gate
change. Five helper names moved to `bench/bench_common.py`:
`read_perf_event_paranoid`, `read_self_status_memory`, `describe_binary`,
`collect_locale_record`, and `collect_candidate_provenance`. Progress is 25 of
38 helper names migrated and 13 remaining, with 40 duplicate helper occurrences
left in the seven scripts. An AST scan of top-level functions and classes in
the seven scripts finds 0 definitions of the five moved names, no local
`FunctionDef` or `ClassDef` wrappers for them, the expected `bench_common`
imports in each script namespace, 13 remaining helper names with 40
occurrences, and only `main`, `parse_args`, and those 13 names repeated across
scripts. `read_perf_event_paranoid` binds directly in accuracy, baseline,
scoreboard, shell-cpu-separation, and tool-overhead; `read_self_status_memory`
binds directly in accuracy, baseline, scoreboard, and tool-overhead and is not
imported by shell-cpu-separation. `describe_binary` and
`collect_locale_record` bind through `functools.partial` with each script's
`run_command` and `version_record` callables so the old call signatures stay
unchanged; `collect_candidate_provenance` binds through a direct variant alias.
No call sites, CLI options, JSON fields, or provenance values changed.

Variant preservation: `describe_binary` keeps six script variants and two
wrappers. Accuracy keeps 10 fields and calls `run_command(["file", ...],
timeout=15.0)` with `version_command` from `version.get("command")`. Baseline
keeps 12 fields, calls `version_record("version", ...)` and
`run_command(["file", ...])`, takes `version_stdout` from `full_output`,
`version_stderr` from `stderr`, and `version_command` from the passed
argument. Scoreboard keeps 12 fields with `version_command` from
`version.get("command")`. Shell-cpu-separation keeps 11 fields with
`version_stdout` and `version_stderr` and no `version_command`. Tool-overhead
keeps 12 fields with `version_record([...])` and `version_command` from the
passed argument. The adopted-build wrapper calls `module.describe_binary` and
resets `stripped_state` through `module.parse_stripped_state`; the
build-variants wrapper calls `module.describe_binary` and resets
`stripped_state` through the shared `parse_stripped_state`; the baseline module
keeps both `describe_binary` and `parse_stripped_state` attributes.
`collect_locale_record` keeps accuracy's `timeout=15.0` calls, original
`locale` call without an environment argument, unstripped stdout and stderr,
and omission of paths and rationale; scoreboard and shell-cpu-separation keep
environment arguments and default timeouts, paths, trailing-newline stripping,
and their distinct rationale strings. `collect_candidate_provenance` keeps 8
keys for scoreboard, including `expected_version` and
`version_matches_expected`, and 6 keys for shell-cpu-separation, omitting those
2 keys while keeping `candidate_version`. `read_perf_event_paranoid` and
`read_self_status_memory` keep their single implementations, exact keys, types,
and `None` behavior.

Equivalence: old-versus-new snapshots came from a temporary copy of `main` at
`b488b7e8` under `/tmp` with an equal-length root path for the adopted-build
`--help` comparison. `read_perf_event_paranoid` matched exactly on this host
for all five scripts (`path` `/proc/sys/kernel/perf_event_paranoid`, `raw`
`2`, integer `value` `2`), and controlled fixtures matched for valid, negative,
invalid, empty, and OSError inputs. `read_self_status_memory` matched key sets
`vmrss_kib`, `vmrss_bytes`, `vmhwm_kib`, `vmhwm_bytes`, integer types, and
`kib * 1024 == bytes` for all four scripts; controlled fixtures matched sample,
reversed, missing-line, invalid, mixed, and OSError inputs. `describe_binary`
old-versus-new dictionaries matched exactly on `bin/hyperfart` for all five
direct variants and both dynamic-module wrappers, with the field counts above,
and spy modules confirmed the wrappers call the dynamic module rather than a
directly imported baseline function. `collect_locale_record` old-versus-new
dictionaries matched exactly on a fixed environment for accuracy, scoreboard,
and shell-cpu-separation, including accuracy's unstripped output and original
environment call, newline handling, paths, and the distinct rationale strings.
`collect_candidate_provenance` old-versus-new dictionaries matched exactly on a
fixed namespace and candidate dictionary for scoreboard (8 keys) and
shell-cpu-separation (6 keys), including match booleans. `--help` stdout,
stderr, and exit 0 matched the `b488b7e8` baseline for all seven scripts, and
representative `parse_args` namespaces matched for all seven. R2 scans exited
0: default `passed: python standard-library import gate (18 files, 207 imports:
200 stdlib, 7 local)` and bench `passed: python standard-library import gate
(8 files, 129 imports: 122 stdlib, 7 local)`.

Artifact and ledger hashes are unchanged from the `b488b7e8` baseline: all 19
`bench/*.json` files, `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`,
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`, and
`STATE.md` sha256
`0061950aaf871281947583d172696d930bd9626500871dc730d832293eb78cb6`.
`STATE.md` records the PR #64 through PR #68 rows (PR #68 merge
`b18a2659509780f2cd9a85b06f93565f937ed710`, reviewed
`a97038a83d43261f0853a7d83c2ef137ad304a67`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran.

Gates: baseline `make clean && make build && make test` exited 0 in 72.03 s;
the post-edit runs exited 0 in 74.75 s before documentation edits and 76.57 s
after documentation edits with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, PTY, install, plot, R1, R2, the 318-probe differential
(`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and documentation
verification. Expected CI change is about 0 s; observed post-merge `main` CI
for PR #68 was 142 s run / 133 s job for merge commit `b18a2659` (run
`52535234225`) and 158 s run / 149 s job for ledger commit `b488b7e8` (run
`52535246976`). F19 remains open with 25 of 38 helper names migrated and 13
remaining; F10 remains open with the read-only `STATE.md` pointer updated to
the PR #64 through PR #68 rows, merge
`b18a2659509780f2cd9a85b06f93565f937ed710` (reviewed
`a97038a83d43261f0853a7d83c2ef137ad304a67`), sha256
`0061950aaf871281947583d172696d930bd9626500871dc730d832293eb78cb6`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

## Phase 1 increment 2f record: host, toolchain, and reference-provenance helpers moved to bench_common

This increment ran on branch `phase-1-increment-2f-bench-helpers` from `main`
at `8d9684ab90ba74c4f71af02d4c6a154c19df2b4e`. Changed files:
`bench/bench_common.py`, the five editable bench scripts (`accuracy`,
`baseline`, `scoreboard`, `shell-cpu-separation`, `tool-overhead`),
`docs/FINDINGS.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
No product source, test, workflow, artifact, binary, `STATE.md`, `bench/*.json`,
or R2 gate change. Three helper names moved to `bench/bench_common.py`:
`collect_reference_provenance`, `collect_host`, and `collect_toolchain`;
progress is 28 of 38 helper names migrated and 10 remaining, with 26 duplicate
helper occurrences left in the seven scripts. The five editable scripts bind
the shared helpers through `functools.partial` with each script's
`run_command`, `version_record`, `GNU_TIME_PATH`, and accuracy's local
`read_memory_state` and `read_text_file` callbacks; no local `FunctionDef` or
`ClassDef` wrappers with the moved names remain, and `main` and `parse_args`
stay local. Baseline keeps zero-argument `collect_host` and `collect_toolchain`
module attributes for the adopted-build and build-variants dynamic callers. An
AST scan of the seven scripts finds 0 top-level definitions of the three moved
names, the expected `bench_common` bindings, 10 remaining helper names with 26
occurrences, and only `main`, `parse_args`, and those 10 names repeated across
scripts. Unused standard-library and `bench_common` imports left behind by the
removed definitions were pruned in the five editable scripts; no still-used
import was removed.

Variant preservation: `collect_reference_provenance` keeps three shapes.
Baseline and tool-overhead (15 keys) include `cargo_toml_release_profile_lines`
from the source checkout `Cargo.toml` `[profile.release]` section, set
`source_checkout` when `.git` or `Cargo.toml` exists, and omit status, clean,
and stripped fields. Scoreboard (17 keys) omits the cargo profile field, adds
`source_checkout_status_porcelain`, `source_checkout_clean`, and
`stripped_matches_expected`, runs both `git rev-parse HEAD` and `git status
--porcelain` when `.git` exists, and sets `source_checkout` only when `.git`
exists. Shell-cpu (15 keys) omits the cargo profile and status/clean fields and
includes `stripped_matches_expected`; `source_checkout` is set only when
`.git` exists. All four occurrences use the same `parents[2]` fallback and pass
the script's `run_command`. `collect_host` keeps five shapes with exact key
sets and tool-path subsets: accuracy (21 keys) includes `memory_state` from its
local `read_memory_state`, `transparent_hugepage` from local `read_text_file`,
`command_lines`, and `loadavg_after_run: None`, calls `run_command(["uname",
"-srmo"], timeout=15.0)`, and resolves `gcc`, `python3`, `true`, `sleep`, `sh`,
`time`, `file`, and `git`; baseline (15 keys) has `loadavg_at_capture`,
`measurement_process_memory`, `cpu_frequency`, and tool paths `true`, `sleep`,
`sh`; scoreboard (18 keys) adds `kernel_release`, `machine`, `hostname`,
`loadavg_before_run`, `loadavg_after_run: None`, and tool paths `true`,
`sleep`, `sh`, `valgrind`, `perf`, `time`; shell-cpu (15 keys) has
`kernel_release`, `machine`, `loadavg_at_capture`, `hostname`, no
`measurement_process_memory`, no `cpu_frequency`, no before/after loadavg
fields, and tool paths `perf`, `true`, `sleep`, `sh` (the pre-existing and
enumerated key set is 15; the charter prose count of 16 did not match the
code); tool-overhead (17 keys) has `kernel_release`, `machine`,
`loadavg_at_capture`, `measurement_process_memory`, `cpu_frequency`,
`hostname`, and tool paths `time`, `true`, `sleep`, `sh`. Accuracy keeps its
local `read_memory_state` and `read_text_file` definitions and passes them as
callbacks; the other four call `run_command(["uname", "-srmo"])` without a
timeout keyword. `collect_toolchain` keeps five shapes with exact command order
and command lists: accuracy `gfortran`, `gcc`, `make`, `file`, `gnu_time` (with
`GNU_TIME_PATH`) with one-argument `version_record(argv)` and
`clock_ticks_per_second` from `os.sysconf("SC_CLK_TCK")` when available;
baseline `gfortran`, `gcc`, `make`, `strip`, `file` with two-argument
`version_record(name, argv)` and no clock ticks; scoreboard `gfortran`, `gcc`,
`make`, `file`, `valgrind`, `perf`, `gnu_time` with one-argument calls;
shell-cpu `gfortran`, `gcc`, `make`, `strip`, `file`, `locale` with one-argument
calls; tool-overhead `gfortran`, `gcc`, `make`, `strip`, `file` with
one-argument calls. All variants keep the exact `versions` and `python` block
fields.

Equivalence: old-versus-new snapshots came from a temporary copy of `main` at
`8d9684ab` under `/tmp`. `collect_reference_provenance` old-versus-new result
dictionaries matched exactly on
`/tmp/hf-ref-impl/target/release/hyperfine` for all four bindings (15, 15, 17,
and 15 keys), including git commit, clean git status, cargo profile lines, pin
matching, size and sha256 checks, and stripped checks, and matched on synthetic
fixtures covering a cargo-only checkout, a checkout with neither `.git` nor
`Cargo.toml`, a clean git checkout, and a dirty git checkout. `collect_host`
old-versus-new dictionaries matched in key order, key sets, value types,
tool-path subsets, and invariant values on this host for all five scripts;
volatile `captured_utc`, loadavg, cpufreq, total-memory, and process-memory
values were compared structurally, and accuracy's `memory_state`,
`transparent_hugepage`, `command_lines`, and `loadavg_after_run` behavior and
the other script-specific omissions were confirmed. Spy checks confirmed
`run_command(["uname", "-srmo"], timeout=15.0)` for accuracy and no timeout
keyword for the other four variants, and confirmed the script partials bind
the script-local callbacks. `collect_toolchain` old-versus-new dictionaries
matched exactly on this host for all five scripts, including versions output,
command order, Python block fields, and clock-ticks presence for accuracy and
absence for the others; spy checks confirmed command lists, accuracy and
scoreboard `GNU_TIME_PATH` values, baseline's two-argument
`version_record(name, argv)` calls, and one-argument calls for accuracy,
scoreboard, shell-cpu, and tool-overhead. Baseline `collect_host` and
`collect_toolchain` zero-argument attributes were exercised directly and
through both adopted-build and build-variants `load_baseline_module` paths,
matching the direct baseline old/new comparison. `--help` stdout, stderr, and
exit 0 matched the `8d9684ab` baseline for all six scripts without archive-root
path defaults and for the five editable scripts byte-for-byte; the unchanged
adopted-build script differed only in wrapping of its repository-root default
output path (matching after normalizing the archive root and whitespace), and
representative `parse_args` namespaces matched the baseline for all five
editable scripts. R2 scans exited 0: default `passed: python standard-library
import gate (18 files, 208 imports: 201 stdlib, 7 local)` and bench `passed:
python standard-library import gate (8 files, 130 imports: 123 stdlib, 7
local)`.

Artifact and ledger hashes are unchanged from the `8d9684ab` baseline: all 19
`bench/*.json` files, `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`,
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`, and
`STATE.md` sha256
`45ba27f54e79f8c45a56020f28a1183f8a3956490f0c67a44542a2826fb67b66`.
`STATE.md` records the PR #64 through PR #69 rows (PR #69 merge
`6eda62e157cf023f0a6dabb04eaf08849a817a22`, reviewed
`260fa059dbdf5ae48506abd82034b71e6d63985a`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran.

Gates: baseline `make clean && make build && make test` exited 0 in 72.78 s;
the post-edit run after the documentation edits exited 0 in 78.29 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact,
including `passed: leak audit (11 cases)`, PTY, install, plot, R1, R2, the
318-probe differential (`231 match, 83 diverge, 4 unavailable, 0
nondeterministic`), and documentation verification;
`python3 test/verify_documentation.py ./bin/hyperfart` reported 7 files, 114
links, 93 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes, `python3 test/test_probe_definitions.py` exited 0, and `git
diff --check` exited 0. Expected CI change is about 0 s; observed post-merge `main`
CI for PR #69 was 123 s run / 116 s job for merge commit `6eda62e1` and 135 s
run / 127 s job for ledger commit `8d9684ab`. F19 remains open with 28 of 38
helper names migrated and 10 remaining; F10 remains open with the read-only
`STATE.md` pointer updated to the PR #64 through PR #69 rows, merge
`6eda62e157cf023f0a6dabb04eaf08849a817a22` (reviewed
`260fa059dbdf5ae48506abd82034b71e6d63985a`), sha256
`45ba27f54e79f8c45a56020f28a1183f8a3956490f0c67a44542a2826fb67b66`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

## Phase 1 increment 2g record: build-wrapper helpers moved to bench_common

This increment ran on branch `phase-1-increment-2g-bench-helpers` from `main`
at `ca4b66ac94f550307ca5751423d9b390d53ff623`. Changed files:
`bench/bench_common.py`, `bench/adopted-build-linux-x86_64.py`,
`bench/build-variants-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, workflow, artifact, binary, `STATE.md`, `bench/*.json`, forbidden bench
script, or R2 gate file changed. Six helper names moved to
`bench/bench_common.py`: `ExperimentError`, `extract_link_command`,
`load_baseline_module`, `run_measurement_pass`, `run_read_command`, and
`run_shell`; F19 progress is 34 of 38 helper names migrated and 4 remaining
(`instrument_description`, `run_bounded_invocation`, `run_command`,
`run_workload`) with 14 duplicate occurrences (3, 2, 5, and 4). Scripts bind
the helpers with direct imports, aliases, or `functools.partial`, preserving
call forms and zero-argument module attributes; no local `FunctionDef` or
`ClassDef` with the six moved names remains in the two scripts, and `main` and
`parse_args` stay local. The two scripts import `functools.partial` directly,
and `bench_common.py` imports `argparse` for the `run_measurement_pass_adopted`
`args` annotation.

Variant differences preserved: `ExperimentError` is the shared
`bench_common.ExperimentError` class in both scripts, subclasses
`RuntimeError`, and keeps `str(ExperimentError("msg")) == "msg"` with
raise/except behavior. `extract_link_command` keeps the identical last-match
logic: stripped lines containing ` -o bin/hyperfart` that do not start with
`make`, else `None`. `load_baseline_module` keeps zero-argument bindings with
adopted-build module name `hyperfart_baseline_measure_adopted` and error
`cannot load baseline script: <path>`, and build-variants module name
`hyperfart_baseline_measure` and error `cannot load <path>`; both expose
baseline attributes including `collect_host`, `collect_toolchain`,
`run_command`, `version_record`, and `collect_reference_provenance`.
`run_read_command` keeps `cwd=REPO_ROOT`, default `timeout=30.0`, success keys
`command`, `exit_code`, `stdout`, `stderr`, error keys `command`,
`exit_code`, `stdout`, `stderr`, `error`, adopted-build `error = str(exc)` for
`OSError` and `TimeoutExpired`, and build-variants
`command timed out after <timeout> seconds` for timeout with `str(exc)` for
`OSError`. `run_shell` keeps `["bash", "-c", command]`, `cwd=REPO_ROOT`,
`time.monotonic()` duration measurement, adopted-build success keys `command`,
`exit_code`, `stdout`, `stderr`, `timed_out`, `duration_seconds`,
build-variants success keys `command`, `exit_code`, `output`, `timed_out`,
`duration_seconds` with `stdout + stderr`, and byte `errors="replace"`
decoding on timeout into `stdout`/`stderr` for adopted-build or concatenated
`output` for build-variants. `run_measurement_pass` keeps two signatures and
result shapes: adopted-build builds the temporary pass output, passes the
exact argv order including reference pin, build command, toolchain, sha256,
size, build command, and gate summary, uses timeout 360.0 s and
`cwd=REPO_ROOT`, raises `ExperimentError` with the exact
`baseline measurement pass failed for <state> pass <index>: exit <code>:
<stderr stripped>` message on nonzero exit, removes the temporary directory,
rewrites `evidence["build"]` with the exact keys, `notes` text, and
`effective_makefile_variables` callback values, and sets
`evidence["wrapper"]` with the exact keys; build-variants passes the exact
argv without reference pin fields, uses timeout 360 s and `cwd=REPO_ROOT`,
records nonzero exit and `TimeoutExpired` without raising, keeps exact record
key order, records candidate size and sha256 when the binary exists and `None`
otherwise, loads output JSON when the file exists, and records `parse_error`
only for `OSError` or `JSONDecodeError`.

Equivalence: old sources were extracted from `ca4b66ac` with `git show` and
loaded alongside the branch modules in a temporary verification script; the
command `python3 /tmp/verify_2g.py` exited 0 with `PASS: 2g equivalence
checks`. Verified: signatures of `extract_link_command`,
`load_baseline_module`, `run_measurement_pass`, `run_read_command`, and
`run_shell` match for both scripts; `ExperimentError` identity via
`bench_common`, `issubclass(..., RuntimeError)`, `str`, and raise/except in
both scripts; four `extract_link_command` fixtures (single link line, last of
multiple, ignored `make` lines, no match, whitespace stripped);
`load_baseline_module` module names, baseline attributes, and exact
missing-path `ExperimentError` messages in both scripts with a nonexistent
no-suffix fixture path; `run_read_command` old/new exact dicts, key order, and
values for `true`, `/usr/bin/printf x`, a nonexistent executable `OSError`,
and timeout `sleep 5` at `0.1` s, including adopted-build `str(exc)` versus
build-variants `command timed out after 0.1 seconds`; spy checks confirming
`run_read_command` `cwd=REPO_ROOT` and default `timeout=30.0`; `run_shell`
old/new exact dicts for `printf x`, combined stdout and stderr, nonzero exit,
and timeout `sleep 5` at `0.1` s, key-order differences, and timeout byte
decoding; spy checks confirming `run_shell` argv, `cwd=REPO_ROOT`, and timeout
forwarding; both `run_measurement_pass` variants with spied `subprocess.run`
and fixtures, verifying exact argv lists/order, timeout, `cwd=REPO_ROOT`,
result key order, adopted gate summary and notes rewrite, fixture JSON,
temporary-directory cleanup, exact nonzero-exit `ExperimentError`, and
build-variants nonzero exit recorded without raise, timeout recorded with
`timed_out: True` and decoded `stdout`/`stderr`, invalid JSON giving
`evidence: None` plus `parse_error`, missing output giving `evidence: None`,
and missing or present candidate size and sha256; `--help` stdout, stderr, and
exit 0 byte-equality; representative `parse_args` namespace equality for both
scripts. An AST scan of the seven scripts finds 0 top-level definitions of the
six moved names and 0 of the 28 previously migrated names, 4 remaining names
with 14 occurrences (`instrument_description` 3, `run_bounded_invocation` 2,
`run_command` 5, `run_workload` 4), and only `main`, `parse_args`, and those 4
names repeated across scripts. `python3 -m py_compile bench/*.py` exited 0,
and no unused imports remain in the three edited scripts; adopted-build pruned
`importlib.util`, `subprocess`, `tempfile`, and `time`, build-variants pruned
`importlib.util`, and all still-used imports remain. R2 scans exited 0 with
`passed: python standard-library import gate (18 files, 210 imports: 203
stdlib, 7 local)` and `passed: python standard-library import gate (8 files,
132 imports: 125 stdlib, 7 local)`.

Artifact, binary, and ledger hashes are unchanged from `ca4b66ac`: all 19
`bench/*.json` files, including scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`0700b0234c3722506d26d6574fae627fed7c467c63bd8c25d2b0e790660981f6`.
`STATE.md` records the PR #64 through PR #70 rows (PR #70 merge
`cfd6d1f9a3810296e43c57bc059929729be21c1b`, reviewed
`3e75ba1c3fdcd4b7e79ac57c950322de23bc0c4e`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #70 post-merge `main` CI was merge run `52540653121` success
145 s run / 136 s job and ledger run `52540671851` success 120 s run / 113 s
job. F19 remains open with 34 of 38 helper names migrated and 4 remaining; F10
remains open with the read-only `STATE.md` pointer updated to the PR #64
through PR #70 rows, merge
`cfd6d1f9a3810296e43c57bc059929729be21c1b` (reviewed
`3e75ba1c3fdcd4b7e79ac57c950322de23bc0c4e`), sha256
`0700b0234c3722506d26d6574fae627fed7c467c63bd8c25d2b0e790660981f6`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

Gates: `python3 -m py_compile bench/*.py` exited 0; `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 210 imports: 203 stdlib, 7 local)`; `python3
test/test_python_imports.py bench` exited 0 with `passed: python
standard-library import gate (8 files, 132 imports: 125 stdlib, 7 local)`;
`python3 test/test_probe_definitions.py` exited 0; `git diff --check` exited
0; and `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7
files, 117 links, 96 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). `make clean && make build && make test` exited 0 in 77.22 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, `pty style layouts ok`,
`pty progress rendering ok`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, ...)`, `passed: python standard-library import gate (18
files, 210 imports: 203 stdlib, 7 local)`, the 318-probe differential marker
(`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and
documentation verification.

## Phase 1 increment 2h record: run_command and instrument_description moved to bench_common

This increment ran on branch `phase-1-increment-2h-bench-helpers` from `main`
at `e0b2db7926b53f6e72732bdb9a9af42bf29018e6`. Changed files:
`bench/bench_common.py`, `bench/accuracy-linux-x86_64.py`,
`bench/baseline-linux-x86_64.py`, `bench/scoreboard-linux-x86_64.py`,
`bench/shell-cpu-separation-linux-x86_64.py`,
`bench/tool-overhead-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, workflow, artifact, binary, `STATE.md`, `bench/*.json`, forbidden bench
script, or R2 gate file changed. `run_command` and `instrument_description`
moved to `bench/bench_common.py`; F19 progress is 36 of 38 helper names
migrated and 2 remaining (`run_bounded_invocation` and `run_workload`) with 6
duplicate occurrences (2 and 4). Scripts bind the moved names with direct
imports, aliases, or `functools.partial`; no local `FunctionDef` or `ClassDef`
with the two moved names remains in the five scripts, and `main` and
`parse_args` stay local. All five scripts pruned `import subprocess`; all
still-used imports remain.

Variant differences preserved: `run_command` keeps three shapes. Accuracy
keeps signature `(argv: list[str], timeout: float = 30.0, environment:
dict[str, str] | None = None) -> dict`, forwards `env=environment`, includes
`command_string: shlex.join(argv)` in every result branch, and returns success
key order `command`, `command_string`, `exit_code`, `stdout`, `stderr` and
error key order `command`, `command_string`, `exit_code`, `stdout`, `stderr`,
`error`; `version_record_accuracy` still reads `command_string`. Scoreboard
and shell-cpu keep signature `(argv: list[str], timeout: float = 15.0,
environment: dict[str, str] | None = None) -> dict`, forward
`env=environment`, and omit `command_string`. Baseline and tool-overhead keep
signature `(argv: list[str], timeout: float = 15.0) -> dict` with no
`environment` parameter and no `env` argument. All variants keep
`subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
check=False[, env=environment])` with no `cwd`, success key order `command`,
`exit_code`, `stdout`, `stderr` for the non-accuracy shapes, error key order
`command`, `exit_code`, `stdout`, `stderr`, `error`, and the exact error
strings `command not found: <exc>`, `command timed out after <timeout>
seconds`, and `str(exc)`. `instrument_description` keeps three shapes: 16
top-level keys in order for baseline (`args.samples`,
`args.warmup_invocations`, `args.timeout_seconds`, `args.max_total_seconds`,
no script-local constants); 10 top-level keys in order for shell-cpu with
`derived_child_cpu_label` equal to script-local `DERIVED_CHILD_LABEL`,
`controls`, five-key `sampling`, and 8 `instrument_limits` strings; 9
top-level keys in order for tool-overhead with `GNU_TIME_PATH`,
`MIN_SPAWNER_FLOOR_RUNS`, `RESIDUAL_LABEL`, and
`SHELL_NON_SEPARABLE_REASON` passed through `functools.partial`, `sampling`
matching shell-cpu, and exact evaluated strings (including the literal
`/usr/bin/time` in the first `instrument_limits` entry).

Equivalence: old sources were extracted from `e0b2db79` with `git show` into a
temporary tree and loaded alongside the branch modules with
`python3 /tmp/verify_2h.py`, which exited 0 with `PASS: 2h equivalence
checks`. Verified for all five scripts: `run_command` signatures, exact
old/new result dicts and key order for `true`, `printf x`, missing executable
`/nonexistent-cmd-xyz`, timeout `sleep 5` at `0.1` s, `false`, and directory
`/tmp` OSError; accuracy `command_string` presence in success, not-found,
timeout, and OSError branches equal to `shlex.join(argv)`; spy checks
confirming default timeouts 30.0 s for accuracy and 15.0 s for the other four
scripts, `env=environment` forwarding for accuracy, scoreboard, and shell-cpu
with sentinel dictionaries and no `command_string` in those two non-accuracy
results, no `environment` parameter and no `env` keyword for baseline and
tool-overhead, and identical old/new spy calls. `instrument_description`
old/new exact ordered dicts and JSON order for baseline, shell-cpu, and
tool-overhead with two distinct sentinel `argparse.Namespace` values, proving
the `args` fields are read and key counts are 16, 10, and 9 with 8 shell-cpu
`instrument_limits` strings. All 27 pre-existing partial bindings in the five
scripts (accuracy `collect_toolchain` and baseline `collect_toolchain`
included), plus the two new `instrument_description` partials for 29 total,
keep matching signatures and representative spy calls through
`version_record`, `describe_binary`, `collect_locale_record`, `collect_host`,
`collect_toolchain`, and `collect_reference_provenance`; accuracy
`version_record` reads
`command_string`, `collect_locale_record` in accuracy, scoreboard, and
shell-cpu passes `environment=`, and `collect_host` compares exact except
fixed host readings with accuracy local memory state and transparent-hugepage
values checked structurally. `--help` stdout, stderr, and exit 0 are
byte-identical to `e0b2db79` for all five scripts and representative
`parse_args` namespaces match. An AST scan of the seven scripts finds 0
top-level definitions of the 36 migrated names, 2 remaining names with 6
occurrences (`run_bounded_invocation` 2, `run_workload` 4), and only `main`,
`parse_args`, `run_bounded_invocation`, and `run_workload` repeated across
scripts; unused imports and unresolved annotation names are zero for the five
edited scripts and `bench_common.py`.

Gates: `python3 -m py_compile bench/*.py` exited 0; `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 205 imports: 198 stdlib, 7 local)`; `python3
test/test_python_imports.py bench` exited 0 with `passed: python
standard-library import gate (8 files, 127 imports: 120 stdlib, 7 local)`;
`python3 test/test_probe_definitions.py` exited 0; `git diff --check` exited
0; `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with
7 files, 119 links, 98 anchors; 27 help options, 30 documented options, 3 documented exceptions; 27 long options, 17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic); and `make clean && make build && make test` exited 0 in
71.84 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, `pty style layouts ok`, `pty progress rendering ok`,
`passed: install target checks`, `passed: hyperfart-plot cli tests`, `passed:
runtime dependency gate (2 binaries, 25 product source files, ...)`, R1/R2, the
318-probe differential marker (`231 match, 83 diverge, 4 unavailable, 0
nondeterministic`), and documentation verification.

Artifact, binary, and ledger hashes are unchanged from `e0b2db79`: all 19
`bench/*.json` files, including scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`2d1076f84e8cfaad825e3ab83499a54b5060996621b4fd8997daa194d1453a9d`.
`STATE.md` records the PR #64 through PR #71 rows (PR #71 merge
`3a18e19382c6f093d95454b5ded23a95ce887b30`, reviewed
`b5abb1d94dbb5a32453b077b1912df56f457a956`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #71 post-merge `main` CI was merge run `52543989295` success
148 s run / 139 s job and ledger run `52544001819` success 157 s run / 149 s
job. F19 remains open with 36 of 38 helper names migrated and 2 remaining; F10
remains open with the read-only `STATE.md` pointer updated to the PR #64
through PR #71 rows, merge
`3a18e19382c6f093d95454b5ded23a95ce887b30` (reviewed
`b5abb1d94dbb5a32453b077b1912df56f457a956`), sha256
`2d1076f84e8cfaad825e3ab83499a54b5060996621b4fd8997daa194d1453a9d`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.


## Phase 1 increment 2i record: run_bounded_invocation moved to bench_common

This increment ran on branch `phase-1-increment-2i-bench-helpers` from `main`
at `69c422b2bfd734e71e58501801e7d550e15505cc`. Changed files:
`bench/bench_common.py`, `bench/shell-cpu-separation-linux-x86_64.py`,
`bench/tool-overhead-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, workflow, artifact, binary, `STATE.md`, `bench/*.json`, forbidden bench
script, or R2 gate file changed. `run_bounded_invocation` moved to
`bench/bench_common.py`; F19 progress is 37 of 38 helper names migrated and 1
remaining (`run_workload`) with 4 duplicate occurrences. The two scripts import
`run_bounded_invocation_shell_cpu as run_bounded_invocation` and
`run_bounded_invocation_tool_overhead as run_bounded_invocation`; no local
`FunctionDef` or `ClassDef` with the moved name remains in the two scripts, and
`main` and `parse_args` stay local. `bench/bench_common.py` added
`import signal` and `import threading`; shell-cpu pruned `import signal` and
`import threading`; tool-overhead pruned `import shlex`, `import signal`, and
`import threading`; all still-used imports remain.

Variant differences preserved: shell-cpu keeps signature `(argv: list[str],
timeout_seconds: float, environment: dict[str, str], deadline: float,
stderr_path: Path | None = None) -> dict`, docstring `Spawn argv, redirect
streams, and reap with wait4.`, and the 7-key `base` order `argv`,
`argv_string`, `started_utc`, `timed_out`, `failure`, `failure_detail`,
`captured_stderr_path: str(stderr_path) if stderr_path else None`; when
`stderr_path is not None` it opens the path with `os.open(stderr_path,
os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)` and duplicates fd 2 to that fd,
otherwise fd 2 duplicates the devnull fd, and the extra fd closes after spawn
and in the spawn `OSError` path. Tool-overhead keeps signature
`(argv: list[str], timeout_seconds: float, environment: dict[str, str],
deadline: float) -> dict`, docstring `Spawn argv, redirect stdout/stderr to
/dev/null, and reap with wait4.`, and the 6-key `base` order `argv`,
`argv_string`, `started_utc`, `timed_out`, `failure`, `failure_detail` with no
`captured_stderr_path`; both fd 1 and fd 2 duplicate the devnull fd. Both
shapes keep the deadline pre-check updates and `global time budget exceeded
before spawn`, `os.posix_spawn(..., file_actions=file_actions, setsid=True)`,
spawn `OSError` updates and `spawn failed: {exc}`, `threading.Timer` with
daemon flag and `os.killpg(pid, signal.SIGKILL)` on timeout, `os.wait4(pid, 0)`
retry on `InterruptedError`, wait `OSError` updates and `wait4 failed: {exc}`,
failure-detail order for timeout, signal, nonzero exit, and the final update
key order through `completed_utc` (`utc_now()`).

Equivalence: old sources were extracted with
`git show 69c422b2:bench/shell-cpu-separation-linux-x86_64.py` and
`git show 69c422b2:bench/tool-overhead-linux-x86_64.py` into
`/tmp/verify_2i_old/bench/` and loaded alongside the branch modules with
`python3 /tmp/verify_2i.py`, which exited 0 with `PASS: 2i equivalence
checks`. The controlled invocations used `true`, `false`, `sh -c 'printf err
>&2'`, `sleep 5.987654` at `timeout_seconds` 0.1, an expired deadline
`time.monotonic() - 1.0`, and `/nonexistent-binary-xyz` with executable paths
resolved by `shutil.which` and an environment containing `LC_ALL=C` and the
host `PATH`. Verified: `inspect.signature` and docstring equality for both
scripts against the old functions; exact old/new key lists and stable fields
(ignoring `wall_seconds`, `wall_ns`, `started_utc`, `completed_utc`, and
CPU/RSS noise where applicable) for `true`, `false`, timeout, expired deadline,
and spawn failure; shell-cpu with `stderr_path=None`, with a temporary
`stderr_path`, and with the 4-argument call, including `captured_stderr_path`
values, stderr file content `err`, truncated reuse of an existing file, file
mode `0o600`, and fd closure; tool-overhead without a stderr path and absent
`captured_stderr_path`; success relations `peak_rss_bytes == ru_maxrss_kib *
1024`, `cpu_total_seconds == user_seconds + system_seconds`, exit status and
signal fields, and `argv_string == shlex.join(argv)`; nonzero exit fields
`exit_code 1`, `exit_status 1`, `exited True`, `failure True`, `failure_detail
"exited with status 1"`; timeout fields `timed_out True`, `failure True`,
`invocation timed out after 0.1 seconds`, `terminated_by_signal True`, `signal
== signal.SIGKILL`, `exited False`, `exit_code == -9`, and no leftover child
process; deadline fields `failure True`, `deadline_exceeded True`, `None`
wall/CPU/RSS/exit fields, `timed_out False`, and no stderr file creation;
spawn-failure `spawn_error`, `failure True`, `exit_code None`, numeric wall
fields, and opened stderr file; `--help` stdout, stderr, and exit 0
byte-identical to `69c422b2` for both scripts; and representative `parse_args`
namespaces equal. An AST scan of the seven scripts finds 0 top-level
definitions of the 37 migrated names, 1 remaining name `run_workload` with 4
occurrences (baseline, scoreboard, shell-cpu-separation, tool-overhead), and
only `main`, `parse_args`, and `run_workload` repeated across scripts; unused
imports and unresolved annotation names are zero for `bench_common.py` and the
two edited scripts.

Gates: `python3 -m py_compile bench/*.py` exited 0. `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 202 imports: 195 stdlib, 7 local)`. `python3
test/test_python_imports.py bench` exited 0 with `passed: python
standard-library import gate (8 files, 124 imports: 117 stdlib, 7 local)`.
`python3 test/test_probe_definitions.py` exited 0. `git diff --check` exited 0.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
122 links, 101 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`make clean && make build && make test` exited 0 in 75.33 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including
`passed: leak audit (11 cases)`, `pty style layouts ok`, `pty progress
rendering ok`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source
files, ...)`, `passed: python standard-library import gate (18 files, 202
imports: 195 stdlib, 7 local)`, the 318-probe differential marker (`231 match,
83 diverge, 4 unavailable, 0 nondeterministic`), and documentation
verification.

Artifact, binary, and ledger hashes are unchanged from `69c422b2`: all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), including
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`3ba1c91e7800b47b1fc26d2389a0a6f927d07b43517964910c612b81e5e7c10a`.
`STATE.md` records the PR #64 through PR #72 rows (PR #72 merge
`5479a86209dd9a4d62e9aa9f3e73057c51a63337`, reviewed
`5b91b846d7a706bdb73eb5d22fbb3c4dbaf1346d`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #72 post-merge `main` CI was merge run `52547274799` success
171 s run / 161 s job and ledger run `52547287837` success 120 s run / 114 s
job. F19 remains open with 37 of 38 helper names migrated and 1 remaining; F10
remains open with the read-only `STATE.md` pointer updated to the PR #64
through PR #72 rows, merge
`5479a86209dd9a4d62e9aa9f3e73057c51a63337` (reviewed
`5b91b846d7a706bdb73eb5d22fbb3c4dbaf1346d`), sha256
`3ba1c91e7800b47b1fc26d2389a0a6f927d07b43517964910c612b81e5e7c10a`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

## Phase 1 increment 2j record: run_workload for baseline and shell-cpu-separation moved to bench_common

This increment ran on branch `phase-1-increment-2j-bench-helpers` from `main`
at `d6afc4b389996abcfee416634e6f2f6335059b9d`. Changed files:
`bench/bench_common.py`, `bench/baseline-linux-x86_64.py`,
`bench/shell-cpu-separation-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/hyperfine-parity-plan.md`, and this record. No product source, test,
workflow, artifact, binary, `STATE.md`, `bench/*.json`, forbidden bench script,
or R2 gate file changed. F19 progress is 37 of 38 helper names migrated with
`run_workload` partially migrated (2 of 4 occurrences moved: baseline,
shell-cpu-separation; 2 remaining occurrences in scoreboard, tool-overhead).
`bench/bench_common.py` added `run_workload_baseline` and
`run_workload_shell_cpu`; `run_workload` in baseline binds
`run_timed_invocation`, `record_invocation_failure`, and
`summarize_invocations`, and `run_workload` in shell-cpu-separation binds
`METRICS_LIST`, `PERF_EVENT_SPEC`, `workload_template`, `DERIVED_CHILD_LABEL`,
`parse_perf_result`, `record_failure`, `run_bounded_invocation`,
`summarize_samples`, and `paired_comparisons`. Both script bindings use
`functools.partial` and set `__doc__ = None`; no local `FunctionDef` or
`ClassDef` named `run_workload` remains in the two scripts, `main` and
`parse_args` stay local, and scoreboard and tool-overhead are untouched.
Shell-cpu-separation pruned the four imports that became unused,
`order_for_index`, `order_name`, `read_loadavg`, and `workload_argv`; the shared
implementation calls `bench_common`'s `workload_argv`, `order_for_index`,
`order_name`, and `read_loadavg` directly. `bench_common.py` added no imports,
and unused-import and unresolved-annotation scans find zero for
`bench_common.py` and the two edited scripts.

Variant differences preserved: baseline keeps `run_workload(workload: dict,
tools: dict[str, Path], args: argparse.Namespace, environment: dict[str, str],
deadline: float, failures: list[dict], abort_state: dict) -> dict` with
`__doc__` None and the block key order `id`, `description`, `args`,
`samples_requested`, `warmup_invocations_requested`, `loadavg_before`,
`warmup`, `timed`; its warmup and timed loops keep order sequence, invocation
annotations, failure records, the four abort keys `timed_out`, `spawn_error`,
`wait_error`, and `deadline_exceeded`, and summaries over `candidate` and
`reference`. Shell-cpu-separation keeps `run_workload(workload: dict,
tools: dict[str, Path], args: argparse.Namespace, environment: dict[str, str],
perf_path: str, tmpdir: Path, deadline: float, failures: list[dict],
abort_state: dict) -> dict` with `__doc__` None and the block key order `id`,
`description`, `mode`, `recorded_runs`, `args`, `metrics_list`,
`perf_event_spec`, `argv_templates`, `samples_requested`, `order_policy`,
`two_invocation_policy`, `loadavg_before`, `order_sequence`, `samples`,
`summaries`, `paired_comparisons`, `acceptance`, `failures`, `aborted`,
`abort_reason`; its sample loop keeps the two-invocation bounded calls, stderr
path and `parse_perf_result` call, `record_failure` calls for `external_cpu`,
`parent_perf`, and `perf_parse`, derived child CPU calculation, summary value
key order, sample key order, abort conditions and reason order, summaries,
paired comparisons, and acceptance fields.

Equivalence: old sources were extracted from `d6afc4b3` with `git archive
d6afc4b3 bench` into `/tmp/hf-old-2j/bench/` and compared with the branch
modules. `python3 /tmp/sig_2j.py` printed identical signatures and `__doc__`
`None` for the baseline 7-parameter and shell-cpu 9-parameter script-visible
`run_workload` bindings; the only differences were the new `functools.partial`
bindings. An AST body comparison after callback and constant renaming matched
both old bodies, including literal block key orders and referenced names; the
baseline binding wires `run_timed_invocation`, `record_invocation_failure`, and
`summarize_invocations`; the shell-cpu binding wires the nine names listed
above. `python3 /tmp/dry_2j.py` produced byte-identical 165,080-byte JSON output
for old and new modules across 12 scenarios: baseline zero samples, pre-aborted
state, warmup candidate timeout, timed candidate nonzero exit, and timed
reference wait error; shell-cpu zero samples, pre-aborted state, one successful
sample, external candidate failure, perf failure plus parse failure, perf
timeout, and derived child `None`. The harness used spied or fixture-returning
callbacks for `run_timed_invocation`, `record_invocation_failure`,
`summarize_invocations`, `run_bounded_invocation`, `parse_perf_result`,
`record_failure`, and `read_loadavg`, and did not run real perf,
`/usr/bin/time`, valgrind, or benchmark workloads. `python3
/tmp/binding_args_2j.py` confirmed the binding identity and equal representative
`parse_args` namespaces; `--help` stdout, stderr, and exit 0 were byte-identical
to `d6afc4b3` for baseline (2,785 bytes) and shell-cpu (2,884 bytes). An AST
scan of the seven scripts finds 0 top-level definitions of the 37 migrated
names, 2 top-level definitions of `run_workload` (scoreboard and
tool-overhead), and no repeated top-level names beyond `main`, `parse_args`,
and `run_workload`.

Gates: `python3 -m py_compile bench/*.py` exited 0. `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 202 imports: 195 stdlib, 7 local)`. `python3
test/test_python_imports.py bench` exited 0 with `passed: python
standard-library import gate (8 files, 124 imports: 117 stdlib, 7 local)`.
`python3 test/test_probe_definitions.py` exited 0. `git diff --check` exited 0.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with
7 files, 124 links, 103 anchors; 27 help options, 30 documented options,
3 documented exceptions; 27 long options, 17 short options, 8 man sections,
3 completions; and 318 probes (231 match, 83 diverge, 4 unavailable,
0 nondeterministic). `make clean && make build && make test` exited 0 in
70.86 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and
all markers intact, including `passed: leak audit (11 cases)`, PTY style and
progress rendering, install, plot, runtime dependency, R2, the 318-probe
differential (`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and
documentation verification.

Artifact, binary, and ledger hashes are unchanged from `d6afc4b3`: all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), including
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`eec76c330937b31d03d017ee1734e6b39e6cb76dc7c57c142e7133c03db64fac`.
`STATE.md` records the PR #64 through PR #73 rows (PR #73 merge
`bedf97a7087a11b43929f7431546b0b80a12f6b8`, reviewed
`085d8caa00cf9a4faa45a38f7b1c9663931caaf3`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #73 post-merge `main` CI: merge CI success 138 s run / 129 s
job; ledger CI success 128 s run / 119 s job. F19 remains open with 37 of 38 helper names migrated and `run_workload`
partially migrated (2 of 4 occurrences); F10 remains open with the read-only
`STATE.md` pointer updated to the PR #64 through PR #73 rows, merge
`bedf97a7087a11b43929f7431546b0b80a12f6b8` (reviewed
`085d8caa00cf9a4faa45a38f7b1c9663931caaf3`), sha256
`eec76c330937b31d03d017ee1734e6b39e6cb76dc7c57c142e7133c03db64fac`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.


## Phase 1 increment 2k record: run_workload for scoreboard moved to bench_common

This increment ran on branch `phase-1-increment-2k-bench-helpers` from `main`
at `2b91f47c2f1c1afec392d23f725acbb87d9d5efd`. Changed files:
`bench/bench_common.py`, `bench/scoreboard-linux-x86_64.py`,
`docs/FINDINGS.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
No product source, test, workflow, artifact, binary, `STATE.md`, `bench/*.json`,
forbidden bench script, or R2 gate file changed. F19 progress is 37 of 38 helper
names migrated with `run_workload` partially migrated (3 of 4 occurrences moved:
baseline, shell-cpu-separation, scoreboard; 1 remaining occurrence in
tool-overhead). `bench/bench_common.py` added `run_workload_scoreboard`;
scoreboard's script-visible `run_workload` is a `functools.partial` binding
`VALGRIND_TRACES_PER_TOOL`, `materialize_args`, `run_process`,
`read_text_if_exists`, `run_perf_sample`, `run_gnu_time_sample`,
`run_valgrind_trace`, `build_tool_block`, `fill_workload_deltas`,
`workload_argv_template`, and `record_failure`, with `__doc__ = None`. No local
`FunctionDef` or `ClassDef` named `run_workload` remains in scoreboard, `main`
and `parse_args` stay local, and tool-overhead remains untouched with its local
8-parameter `run_workload`. Scoreboard's call site is unchanged and still
passes 12 positional arguments with the same provenance dict construction.
`bench_common.py` added no imports; scoreboard pruned no imports; unused-import
and unresolved-annotation scans find zero for `bench_common.py` and scoreboard;
`bench_common.py` ends with a trailing newline; no stdlib symbol was re-exported
through `bench_common.py`.

Exact scoreboard shape preserved: `run_workload(workload: dict, tools:
dict[str, Path], binaries: dict[str, dict], provenance: dict, perf_path: str |
None, valgrind_path: str, tmpdir: Path, environment: dict[str, str], args:
argparse.Namespace, deadline: float, failures: list[dict], abort_state: dict)
-> dict` with `__doc__` None. The implementation keeps the warmup, sample, and
valgrind trace loops, order alternation, path naming, failure record call shapes
(the timeout form with no invocation and the invocation forms with the
invocation dict), abort conditions and reason strings, `provenance[label]
["provenance"]` and `provenance["checks"]` references, `build_tool_block` and
`fill_workload_deltas` call order, `loadavg_before` and `loadavg_after`
handling, and the literal return key order `id`, `description`, `args`,
`args_template_string`, `export_suffix`, `argv_templates`,
`samples_requested`, `warmup_invocations_requested`, `warmup_invocations`,
`warmup_policy`, `valgrind_traces_per_tool`, `sample_order`, `order_policy`,
`loadavg_before`, `loadavg_after`, `candidate`, `reference`, `aborted`, and
`abort_reason`.

Equivalence: old sources were extracted from `2b91f47c` with `git archive
2b91f47c bench` into `/tmp/hf-old-2k/bench/` and compared with the branch
modules. `python3 /tmp/check_2k.py` confirmed identical `inspect.signature` and
`__doc__` None for the 12-parameter script-visible `run_workload`; the partial's
bound callbacks and constant are identical to scoreboard's local objects in the
recorded order; scoreboard has no top-level `run_workload` definition; the
seven-script AST scan finds 0 top-level definitions of the 37 migrated names,
1 top-level `run_workload` definition (tool-overhead), and only `main` and
`parse_args` repeated across scripts; the old and new bodies match as ASTs after
callback renaming (15 statements), covering literal keys and key order, return
key order, provenance references, `record_failure` argument shapes, order and
pair strings, path patterns, and abort conditions; the scoreboard call site AST
matches with 12 positional arguments and the same provenance dict construction;
`--help` stdout, stderr, and exit 0 are byte-identical to `2b91f47c` (3,536
bytes stdout, 0 bytes stderr); and representative `parse_args` namespaces
match. `python3 /tmp/dry_2k.py` compared old and new modules with spied or
fixture-returning callbacks for `read_loadavg`, `time.monotonic`,
`run_process`, `read_text_if_exists`, `materialize_args`, `run_perf_sample`,
`run_gnu_time_sample`, `run_valgrind_trace`, `build_tool_block`,
`fill_workload_deltas`, `workload_argv_template`, and `record_failure`; it
produced byte-identical JSON results (35,274 compared bytes), failure lists,
abort states, and callback call logs across 11 scenarios: zero samples,
pre-aborted state, warmup success, warmup failure, sample success, external
failure with stderr read, per-workload deadline timeout before sample, timeout
before valgrind, perf parse failure, GNU-time failure, and valgrind parse
failure. No real perf, GNU time, valgrind, or benchmark workload ran.

Gates: `python3 -m py_compile bench/*.py` exited 0. `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 202 imports: 195 stdlib, 7 local)`. `python3
test/test_python_imports.py bench` exited 0 with `passed: python standard-library
import gate (8 files, 124 imports: 117 stdlib, 7 local)`. `python3
test/test_probe_definitions.py` exited 0 with `ok: automatic-unit report probes
use stable sleep workloads`. `git diff --check` exited 0. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files, 126 links, 105 anchors; 27 help options, 30 documented options, 3 documented exceptions; 27 long options, 17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`make clean && make build && make test` exited 0 in 70.79 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact,
including `passed: leak audit (11 cases)`, PTY style and progress rendering,
install, plot, runtime dependency, R2, the 318-probe differential (`231 match,
83 diverge, 4 unavailable, 0 nondeterministic`), and documentation verification.

Artifact, binary, and ledger hashes are unchanged from `2b91f47c`: all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), including
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`27cbad4801251132f57d73bae101f4c99fac17513b1df61e63329088e22e6d76`.
`STATE.md` records the PR #64 through PR #74 rows (PR #74 merge
`4bca3288ab29cbb229cbc7bc5b6f017427fb12b7`, reviewed
`3b036fe05d6b79ad1d788073906f1a24aa862a48`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #74 post-merge `main` CI: merge CI success 160 s run / 151 s
job; ledger CI success 148 s run / 140 s job. F19 remains open with 37 of 38
helper names migrated and `run_workload` partially migrated (3 of 4
occurrences); F10 remains open with the read-only `STATE.md` pointer updated to
the PR #64 through PR #74 rows, merge
`4bca3288ab29cbb229cbc7bc5b6f017427fb12b7` (reviewed
`3b036fe05d6b79ad1d788073906f1a24aa862a48`), sha256
`27cbad4801251132f57d73bae101f4c99fac17513b1df61e63329088e22e6d76`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

## Phase 1 increment 2l record: run_workload for tool-overhead moved to bench_common

This increment ran on branch `phase-1-increment-2l-bench-helpers` from `main`
at `35e8c06f1c80af9909cd3f92ec70e2116a23be02`. Changed files:
`bench/bench_common.py`, `bench/tool-overhead-linux-x86_64.py`,
`docs/FINDINGS.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
No product source, test, workflow, artifact, binary, `STATE.md`, `bench/*.json`,
forbidden bench script, or R2 gate file changed. `bench/bench_common.py` added
`run_workload_tool_overhead` and changed `describe_binary_adopted_build` to call
shared `parse_stripped_state` because the baseline module no longer binds that
attribute. Tool-overhead's script-visible `run_workload` is a
`functools.partial` binding `make_direct_residual`,
`make_shell_residual_record`, `parse_csv_report`, `parse_time_report`,
`record_failure`, `run_bounded_invocation`, `summarize_metrics`,
`EXTERNAL_METRICS`, `TOOL_PROCESS_METRICS`, `DIRECT_RESIDUAL_METRICS`,
`GNU_TIME_PATH`, `RESIDUAL_LABEL`, and `SHELL_NON_SEPARABLE_REASON`, with
`__doc__ = None`. No local `FunctionDef` or `ClassDef` named `run_workload`
remains in tool-overhead, `main` and `parse_args` stay local, and tool-overhead
pruned `order_for_index`, `order_name`, `read_loadavg`, and `workload_argv`
after the move. `bench_common.py` added no imports; unused-import and
unresolved-name scans find zero for `bench_common.py` and tool-overhead;
`bench_common.py` ends with a trailing newline; no stdlib symbol was re-exported
through `bench_common.py`.

Exact tool-overhead shape preserved: `run_workload(workload: dict, tools:
dict[str, Path], args: argparse.Namespace, environment: dict[str, str], tmpdir:
Path, deadline: float, failures: list[dict], abort_state: dict) -> dict` with
`__doc__` None. The implementation keeps the block and return key orders,
policy and error strings, two-invocation external wait4/CSV and `/usr/bin/time`
flow, failure entries, abort conditions and reasons, direct and shell residual
callbacks, `summarize_metrics` and lambda extractors, and `loadavg_before` and
`loadavg_after` wiring. The unchanged call site still passes eight positional
arguments.

Equivalence: old sources were extracted from `35e8c06f` with `git archive
35e8c06f bench` into `/tmp/hf-old-2l/bench/` and compared with the branch
modules. `python3 /tmp/check_2l.py` confirmed identical `inspect.signature` and
`__doc__` None for the 8-parameter script-visible `run_workload`; the 13
partial arguments are identical to tool-overhead's local callbacks/constants
and tool-overhead-specific `bench_common` aliases in the recorded order;
tool-overhead has no top-level `run_workload` definition; the old and new
bodies match as ASTs after callback/constant renaming, including literal key
orders, strings, failure entries, abort conditions, extractors, and provenance
wiring; the call site AST matches with eight positional arguments; `--help`
stdout, stderr, and exit 0 match (2,213 bytes stdout, 0 bytes stderr); and
representative `parse_args` namespaces match. `python3 /tmp/dry_2l.py`
compared old and new modules with spied or fixture-returning callbacks for
`run_bounded_invocation`, `workload_argv`, `parse_csv_report`,
`parse_time_report`, `record_failure`, `make_direct_residual`,
`make_shell_residual_record`, `summarize_metrics`, `read_loadavg`,
`order_for_index`, and `order_name`; it produced byte-identical JSON results
(344,013 compared bytes), failure lists, abort states, and callback call logs
across 18 scenarios: zero samples, pre-aborted, direct and shell success with
two samples, external failure with and without abort, external timed-out and
deadline branches, external CSV parse failure, time invocation failure and
abort, time report exit-status/nonzero/ValueError/OSError/missing branches,
time CSV parse failure, and direct/shell residual and summary extractor
branches. No real perf, `/usr/bin/time`, valgrind, or benchmark workload ran.

Final F19 closure checks: all 38 helper names are implemented in
`bench/bench_common.py` (80 canonical or variant definitions across the
inventory); 0 top-level `FunctionDef` or `ClassDef` occurrences of those 38
names remain in the seven scripts; only `main` and `parse_args` are repeated
top-level definitions across the seven scripts (2 names, 14 occurrences: 7
each). Each of the seven scripts imports with `sys.dont_write_bytecode = True`,
has zero unresolved free or call names, and every `from bench_common import
...` name and every `partial` binding exists and is callable (accuracy 12
imports/5 partials, adopted-build 9/2, baseline 13/6, build-variants 10/2,
scoreboard 18/7, shell-cpu 18/8, tool-overhead 13/7). Baseline dynamic
attributes `collect_host` and `collect_toolchain` resolve and work with zero
arguments (returning 15-key and 2-key dicts), `collect_host_baseline`,
`collect_toolchain_baseline`, `run_command`, `version_record`,
`describe_binary`, and `collect_reference_provenance` resolve and work on
controlled fixtures, and the adopted-build `describe_binary` wrapper works with
the baseline module (12 keys). `--help` bytes and representative `parse_args`
namespaces match the `5a376cf3` pre-F19 baseline for all seven scripts, and 17
representative JSON/provenance fixture comparisons (`summarize`,
`instrument_description`, `record_failure`, `collect_candidate_provenance`,
and `collect_reference_provenance`) match old and new.

Accepted migration consequences: helper names that became unused in a script
after helper bodies moved to `bench_common.py` were pruned from script import
lists; observed missing original names per script are accuracy 8, adopted-build
0, baseline 8, build-variants 0, scoreboard 9, shell-cpu-separation 10, and
tool-overhead 14 (the 14 include the four 2l prunes `order_for_index`,
`order_name`, `read_loadavg`, and `workload_argv`, plus ten names pruned by
earlier increments). `functools.partial` bindings expose bound keyword or
positional parameters in `inspect.signature` (for `collect_reference_provenance`
the keyword-bound `run_command_fn` and `expected_reference_version` appear),
`collect_candidate_provenance` script aliases omit the `args` annotation, and
partial objects' `__doc__` is the partial type docstring rather than the
original function docstring; callable call forms, behavior, and `run_workload`
`__doc__ = None` are preserved.

Gates: `python3 -m py_compile bench/*.py` exited 0. `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 202 imports: 195 stdlib, 7 local)`. `python3
test/test_python_imports.py bench` exited 0 with `passed: python standard-library
import gate (8 files, 124 imports: 117 stdlib, 7 local)`. `python3
test/test_probe_definitions.py` exited 0 with `ok: automatic-unit report probes
use stable sleep workloads`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 with 7 files, 128 links, 107 anchors; 27 help options,
30 documented options, 3 documented exceptions; 27 long options, 17 short
options, 8 man sections, 3 completions; and 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic). `git diff --check` exited 0. `make clean &&
make build && make test` exited 0 in 75 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, PTY style and progress rendering, install, plot, runtime
dependency, R2, the 318-probe differential (`231 match, 83 diverge, 4
unavailable, 0 nondeterministic`), and documentation verification.

Artifact, binary, and ledger hashes are unchanged from `35e8c06f`: all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`);
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`4d792c36e7e86f279db8e97f6e3a4e88a885ca49cb9639c7cc94c5035f024f51`.
`STATE.md` records the PR #64 through PR #75 rows (PR #75 merge
`03c0d4f2459bb6039afe5bec3816fcb901d98cbf`, reviewed
`08ffcc953fc0d27f63fd93462407c89520f983de`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #75 post-merge `main` CI: merge run `52555612156` success 151 s
run / 141 s job; ledger run `52555623977` success 151 s run / 142 s job. F19 is
closed; open findings are F4, F10, and F20, F3 remains deferred, F10 remains
open with the read-only `STATE.md` pointer updated to PR #64 through PR #75,
merge `03c0d4f2459bb6039afe5bec3816fcb901d98cbf` (reviewed
`08ffcc953fc0d27f63fd93462407c89520f983de`), sha256
`4d792c36e7e86f279db8e97f6e3a4e88a885ca49cb9639c7cc94c5035f024f51`,
`Decisions: None`, and `Open findings: None`; F20 and phase 2 are untouched.

## Phase 1 F20 decision record

Decision: the architect decision recorded 2026-12-29 accepts the documented
residual `unicode-width 0.2.2` sequence limit and closes F20. This increment is
documentation-only: no source, test, Makefile, bench script, binary, benchmark
artifact, or `STATE.md` change occurred, no measurement workload reran, and
phase 2 remains untouched and will refresh artifacts after any future source
change.

Evidence:

- The pinned crate `unicode-width 0.2.2` in `/tmp/hf-ref-impl/Cargo.lock` has
  checksum `b4ac048d71ede7ee76d585517add45da530660ef4390e49b098733c6e897f254`,
  matching the cached `.crate`. Its generated `src/tables.rs` is 22,869 lines
  and 1,563,226 bytes, sha256
  `4c3e673da24634c269562ca4d3652b494542c78cafe56da69d23df9178adffd4`, and
  declares `pub const UNICODE_VERSION: (u8, u8, u8) = (17, 0, 0);`. Its
  generator `scripts/unicode.py` fetches Unicode 17.0.0 data files from
  `unicode.org` (DerivedCoreProperties.txt, UnicodeData.txt, emoji-data.txt,
  EastAsianWidth.txt, NormalizationTest.txt, emoji-variation-sequences.txt,
  emoji-test.txt); those data files are not present locally, and local Python
  3.14.11 `unicodedata.unidata_version` is `16.0.0`.
- Current `src/display_width_tables.inc` is 8,015 bytes, sha256
  `433a3cfc455ac68148a795070cefc7131eba37b4c5b2a38253da11991f8025c2`, with
  Unicode 16.0.0 data (122 East Asian W/F ranges, 368 Mn/Me/Cf ranges);
  `src/display_width.f90` is 255 lines, sha256
  `11f8256226c664962f15d8e84763c385047d1008cc0050f8e0cfb5c0d036226d`.
  The earlier active statement that `unicode-width 0.2.2` `src/lib.rs:56-122`
  defined Unicode 16 rules is corrected in the active compatibility and parity
  sections; historical increment records keep their recorded values.
- Observed residual scope: wrapped-row clear sequences on narrow terminals when
  progress display names or messages contain one of the listed unported
  sequences (CRLF, VS16 and emoji presentation, keycap and emoji modifier
  sequences, punctuation variation-selector pairs, script ligatures (Arabic,
  Buginese, Hebrew, Khmer, Kirat Rai, Lisu, Old Turkic, Tifinagh), `Prepend`
  characters outside the five prepended marks U+0605, U+070F, U+0890, U+0891,
  and U+08E2, and unassigned-property/data-version edge cases). ASCII,
  single-column, wide, combining, and family-ZWJ behavior matches the reference
  in the recorded 40-column PTY cases; no timing, statistics, export, report,
  artifact, or product dependency is affected, and no build or runtime
  dependency is added.
- Rationale: honest full parity requires porting the whole `unicode-width
  0.2.2` reverse state machine (CRLF, emoji ZWJ/presentation/modifier/keycap/
  regional-indicator/tag sequences, variation-selector and punctuation pairs,
  script ligatures, `Prepend`, text-presentation cases, and unassigned-property
  behavior) plus replacing the current Unicode 16 tables with the crate's
  Unicode 17 tables. Partial rule porting without the full state machine and
  matching data would create a narrower exception and require revalidating all
  F7 behavior and binary-size effects. F20's closure criterion explicitly
  allows an architect decision accepting the limit, and phase 2+ work remains.
- Unchanged hashes: `bin/hyperfart` 398,416 bytes sha256
  `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
  `bin/hyperfart-plot` 212,696 bytes sha256
  `755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; all 19
  `bench/*.json` files (`sha256sum bench/*.json | sha256sum`)
  `8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`;
  `STATE.md` sha256
  `fc8f2a947a0bf3bfc321d01de19ea38ac6f2239416423e9bd26cdd63543df59c`.
- PR #76 post-merge `main` CI: merge run `52559579118` success 150 s run /
  142 s job; ledger run `52559592622` success 128 s run / 120 s job.
- Read-only F10 pointer: `STATE.md` records PR #64 through PR #76 rows (PR #76
  merge `cbccfc75c892fb5ee6ea9c6f99bd8bcb9bb8a120`, reviewed
  `f2500d24849c798a531423cfc6c5e883f4040b52`), sha256
  `fc8f2a947a0bf3bfc321d01de19ea38ac6f2239416423e9bd26cdd63543df59c`,
  `Decisions: None`, and `Open findings: None`, re-checked read-only in phase 1
  F20 decision. F10 remains open; `STATE.md` is not edited.

Files changed: `docs/FINDINGS.md`, `docs/measurement.md`,
`docs/hyperfine-parity-plan.md`, `docs/compatibility.md`, `docs/output.md`, and
`docs/usage.md`. Expected CI change is about 0 s (documentation-only; no source
or workflow change).

Gates: `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7
files, 136 links, 115 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). `python3 test/test_python_imports.py` exited 0 with
`passed: python standard-library import gate (18 files, 202 imports: 195
stdlib, 7 local)`; `python3 test/test_python_imports.py bench` exited 0 with
`passed: python standard-library import gate (8 files, 124 imports: 117
stdlib, 7 local)`. `python3 test/test_probe_definitions.py` exited 0 with
`ok: automatic-unit report probes use stable sleep workloads`. `git diff
--check` exited 0. `make clean && make build && make test` exited 0 in 71 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, PTY style and progress
rendering, install, plot, runtime dependency, R2, the 318-probe differential
(`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and documentation
verification. Binaries and artifacts remained unchanged after the build:
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`, all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`)
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`, and
`STATE.md` sha256
`fc8f2a947a0bf3bfc321d01de19ea38ac6f2239416423e9bd26cdd63543df59c`.

## Phase 2 claims record

This increment ran on branch `phase-2-increment-1-claims` from `main` at
`e11829bb04a45a784185ed6969fdec90b13acd75`. Changed files: `README.md`,
`docs/measurement.md`, `docs/FINDINGS.md`,
`docs/hyperfine-parity-plan.md`, and the new artifact
`bench/baseline-phase-2-current-tree-linux-x86_64.json`. No source, test,
Makefile, workflow, `bench/*.py`, historical `bench/*.json`, `STATE.md`,
`docs/usage.md`, or `docs/compatibility.md` change occurred.

Claims recorded: the README `Measured record` section and the `Current-tree
measurement record` section above carry the binary-size comparison (single
`bin/hyperfart` versus the reference binary and the whole shipped binary set
basis), the ten-workload scoreboard parent-instruction and wall summary table
with n=10, 1 discarded warmup, sample standard deviations, host, load,
commands, build flags, binary hashes, reference pin, and instrument limits; the
export and `debug_report` reductions; the accuracy and differential provenance;
and the no-superiority limits for GNU time peak RSS (F17), loader-dominated
startup (F2/F16), export parent syscall counts (F15), shared-host and Linux
x86_64 scope, and instrument limits. Historical F12 and F13 records remain
intact. The README and this document state that these are single-host records
for the recorded binaries and conditions, not general superiority claims.

Baseline refresh: clean current-tree `make clean && make build && make test`
exited 0 in 75 s at `e11829bb04a45a784185ed6969fdec90b13acd75` with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact (leak audit 11
cases, PTY, install, plot, runtime dependency gate, R2, 318-probe differential,
documentation verification). Candidate binary `bin/hyperfart` is 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` is 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`. The
baseline command above exited 0 in 26.08 s and wrote
`bench/baseline-phase-2-current-tree-linux-x86_64.json` (173,644 bytes, sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`) with
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, candidate 398,416 bytes sha256 `395e9f09...`, reference
1,390,536 bytes sha256 `81e263a2...`, `source_commit_matches_pin: true`,
`version_matches_expected: true`, `size_matches_expected: true`, and
`sha256_matches_expected: true`. Historical baseline artifacts remain
unchanged: `bench/baseline-final-tree-linux-x86_64.json` sha256 `3e5faf0f...`,
`bench/baseline-current-tree-linux-x86_64.json` sha256 `c732130d...`,
`bench/baseline-linux-x86_64.json` sha256 `8db997a9...`, and
`bench/verification-baseline-linux-x86_64.json` sha256 `ad5b7c94...`.

Decision and verification: scoreboard `bench/scoreboard-linux-x86_64.json`
(264ac8d...), accuracy `bench/accuracy-linux-x86_64.json` (b696c5b5...), and
differential `bench/differential-linux-x86_64.json` (a257e75b...) already match
candidate `395e9f09...` and current source in their provenance, so no refresh
was run and their hashes are unchanged. The baseline refresh was required
because `bench/baseline-final-tree-linux-x86_64.json` records commit `c4c9f03...`
with candidate 390,192 bytes sha256 `66b3a36a...`, not the current 398,416-byte
`395e9f09...` binary. `STATE.md` remains read-only at sha256
`3bee6391471156d956f0a0e717489655835b42c4254a86a2ea5c6f530d13a0ed` and records
the PR #64 through PR #77 rows (PR #77 merge
`accb5ec3ffe9f16e173a5939487ed367d22344e1`, reviewed
`a873b3c061e8a5f993cf5ebf13e18b387aa27691`), `Decisions: None`, and
`Open findings: None`; F10 remains open, F4 remains open, F3 remains deferred,
and all other findings statuses are unchanged.

Gates after the documentation edits: `make clean && make build && make test`
exited 0 in 71 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`
and all markers intact (`passed: leak audit (11 cases)`, `ok: pty progress
rendering, phases, widths, and visibility`, install checks, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, ...)`, `passed: python standard-library import gate (18
files, 202 imports: 195 stdlib, 7 local)`, 318-probe differential consistency,
and `ok: automatic-unit report probes use stable sleep workloads`).
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
155 links, 131 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_python_imports.py` exited 0 with `18 files, 202 imports: 195
stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0 with `8
files, 124 imports: 117 stdlib, 7 local`; `test/test_python_imports.py` is
unchanged. `python3 test/test_probe_definitions.py` exited 0 with `ok:
automatic-unit report probes use stable sleep workloads`. `git diff --check`
exited 0. Binaries, artifacts, and `STATE.md` remain unchanged after the final
gates: `bin/hyperfart` 398,416 bytes sha256 `395e9f09...`,
`bin/hyperfart-plot` 212,696 bytes sha256 `755425ce...`, scoreboard `264ac8d...`,
accuracy `b696c5b5...`, differential `a257e75b...`, baseline artifacts
`3e5faf0f...`, `c732130d...`, `8db997a9...`, `ad5b7c94...`, and new baseline
`80be6206...`; `STATE.md` sha256 `3bee6391...`. Expected CI change is about 0 s
because there is no product source, test behavior, or workflow change.

## Phase 3 increment 1 record: statistics property tests

This increment ran on branch `phase-3-increment-1-statistics-properties` from
`main` at `1d7b18d1468054332727040e08b71683ef84814a`. Changed files:
`test/test_statistics.f90`, `test/test_plot.f90`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
Makefile, workflow, other test file, `bench/*.py`, `bench/*.json`, `bin/`,
`doc/`, or `STATE.md` change occurred; all existing assertions in the two test
programs are unchanged.

`test/test_statistics.f90` adds `test_statistics_properties` with four helper
checks using fixed integer(int64) LCG seeds and explicit `mod`; no intrinsic
random seed, clock, date, environment, file, subprocess, or network call is
used. The LCG is
`seed = mod(1103515245_int64 * seed + 12345_int64, 2147483648_int64)`.

- Confidence intervals and `t_critical_95`: 126 seeded samples across seeds
  `123456789` and `987654321` for n=2..64 check validity, `lower <= mean <=
  upper`, midpoint equals mean, and width `2 * t_critical_95(n-1) *
  sample_stddev / sqrt(n)`; width scales by 2.5 under sample scale 2.5 and
  bounds shift by 3.5 under sample translation 3.5; n=0 and n=1 remain invalid
  with zero bounds. The df 1..30 table strictly decreases and stays above the
  normal 95% critical value `1.959963984540054`; the df grid 31, 40, 60, 120,
  300 strictly decreases and stays above that value; df=300 matches the
  independent Student-t critical value `1.967903011261107` within `1e-3`; and
  df=1000000 converges to the normal value within `1e-5`.
- Cohen's d: 64 seeded pairs with sizes 2..32 check validity, anti-symmetry,
  translation invariance with shift 4.25, positive scale invariance with
  factor 2.75, sign agreement with the mean difference, and increased
  magnitude after a 2.0 separation shift; empty, n<2, and zero pooled-variance
  cases remain invalid with d=0.
- Outlier detection: seeded samples of sizes 0..128 for seeds `135791357` and
  `246802468` plus deterministic ties, mixed negative/large, large-offset,
  all-zero, and constant fixtures check count bounds, zscore lengths, and
  agreement with an in-test reference insertion sorter, median, MAD with
  epsilon replacement, and threshold `1.4826 * 10.0`; translation 3.5 and
  scale 2.25 leave counts, initial flags, and zscores invariant on
  non-degenerate MAD fixtures; the signed threshold formula, optional
  precomputed median calls, and bitwise unchanged inputs are checked.

`test/test_plot.f90` adds `test_welch_properties`, `test_beta_properties`, and
`test_summary_properties` with fixed integer(int64) LCG seeds and no
environment or clock dependence.

- Welch and Student-t: 128 seeded pairs from seed `777001337` with n1,n2=2..40
  check validity, `t(A,B) = -t(B,A)`, symmetric df and p, df bounds
  `min(n1-1,n2-1) <= df <= n1+n2-2`, `0 <= p <= 1`, and common translation
  (3.25) and positive scaling (2.5) invariance; equal-mean fixtures give t=0
  and p=1; empty, constant, NaN, and infinite inputs keep the invalid or
  zero-p behavior asserted by these assertions. Student-t grid values
  t=0.1..5.0 and df=0.5..30 check bounds, symmetry, strict decrease with |t|,
  non-increase with df at fixed positive |t|, p(0,df)=1, closed forms for
  df=1 (`1 - (2/pi) atan t`), df=2 (`1 - t / sqrt(t^2 + 2)`), and df=4
  (`1 - 1.5 s + 0.5 s^3` with `s = t / sqrt(4 + t^2)`), and five additional
  references computed from a standalone Python incomplete-beta implementation;
  64 seeded positive t/df pairs from seed `777001337 + 91` check the same
  symmetry and monotonicity directions.
- Incomplete beta: a deterministic grid of seven x values in (0,1) and eight
  positive (a,b) pairs including half-integers and (25,15) and (100,50) check
  values in [0,1], the symmetry `I_x(a,b) + I_{1-x}(b,a) = 1` within `1e-9`,
  and nondecreasing values in x; x<=0 returns 0, x>=1 returns 1, and invalid
  a/b values return 0.
- Summary: 32 seeded samples from seed `864200975` with sizes 2..32 check
  translation (7.5) and positive scale (2.5) invariants for count, ci_valid,
  outliers, mean, median, stddev, minimum, maximum, and CI bounds.

Measured runtime and gates: before the test edits, `make clean && make build &&
make test` exited 0 in 74.21 s; after the test edits it exited 0 in 71.28 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all existing
markers intact, including `passed: statistics and outliers`, `passed: plot
json, statistics, welch, and render tests`, `passed: leak audit (11 cases)`,
PTY progress rendering, install checks, `passed: hyperfart-plot cli tests`,
`passed: runtime dependency gate (2 binaries, 25 product source files, ...)`,
`passed: python standard-library import gate (18 files, 202 imports: 195
stdlib, 7 local)`, the 318-probe differential (`231 match, 83 diverge, 4
unavailable, 0 nondeterministic`), and documentation verification. Ten-run
subprocess timing gave test_statistics mean 0.008798 s versus 0.000680 s before
and test_plot mean 0.001806 s versus 0.001506 s before, an added mean runtime
of 8.4 ms, below the run-to-run variation of the full suite.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
155 links, 131 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_python_imports.py` exited 0 with `18 files, 202 imports: 195
stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0 with `8
files, 124 imports: 117 stdlib, 7 local`;
`python3 test/test_probe_definitions.py` exited 0; and `git diff --check`
exited 0.

Unchanged hashes remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`, the 19
pre-existing `bench/*.json` files (`sha256sum bench/*.json` excluding
`bench/baseline-phase-2-current-tree-linux-x86_64.json` piped to `sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), the
phase 2 baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
`80be6206...`, scoreboard `264ac8d...`, accuracy `b696c5b5...`, differential
`a257e75b...`, and `STATE.md` sha256
`8eeb24a1eacc907e8e5e16327b8f4b973d88e6061f1224eaed29c3dc6abace9e`.
`git diff --name-only` lists only the five changed files. No probe or
differential artifact refresh was required because no product behavior or
source changed.

Read-only F10 pointer: `STATE.md` at `main`
`1d7b18d1468054332727040e08b71683ef84814a` records the PR #64 through PR #78
rows (PR #78 merge `bff0369a4a54af6fd4a0fb0e56bd673059e49c91`, reviewed
`33a05c77917398cb3d03a5b01ade911e0886096d`), `Decisions: None`, and `Open
findings: None`, with sha256
`8eeb24a1eacc907e8e5e16327b8f4b973d88e6061f1224eaed29c3dc6abace9e`; re-checked
read-only in phase 3 increment 1. F10 remains open, F4 remains open, F3 remains
deferred, and all other finding statuses are unchanged; `STATE.md` is not
edited.

Deferred to later phase 3 increments: signal handling and exit codes beyond
the existing child-signal, `--ignore-failure`, and CLI cases; environment and
locale independence across `LANG`, `LC_ALL`, and `LC_NUMERIC`; additional
shell-syntax edge cases such as heredocs, backticks, command substitutions, and
deeper nesting; additional malformed-input and error-diagnostic matrices for
CLI parameters, exports, plot JSON, invalid bytes or paths, and very large
inputs; remaining export and console round-trip paths including styles,
multi-command parameter exports, debug-mode console/export, and error paths;
and differential reference-defect or quirk decisions and probe changes.
Expected CI change is about 0-2 s from adding checks to existing test binaries
with no source or workflow change; recent Ubuntu CI jobs ran 127-149 s against
the 30-minute timeout.

## Phase 3 increment 2 record: environment and locale independence tests

This increment ran on branch `phase-3-increment-2-locale-independence` from
`main` at `b07346a5ac7c4c1f5b1f7a871eadb7ae5d60b66b`. Changed files:
`test/test_locale_independence.py`, `Makefile`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
workflow, other test file, `bench/*.py`, `bench/*.json`, `bin/`, `doc/`, or
`STATE.md` change occurred. The new script uses only the Python standard
library (`json`, `pathlib`, `re`, `subprocess`, `sys`, `tempfile`) and
`subprocess.run` with explicit environments, bytes capture, `timeout=30`, and
one `tempfile.TemporaryDirectory` per script run. The `Makefile` adds one
`test:` line invoking the script with both binary paths.

The environment matrix uses complete environment dictionaries and does not
skip cases based on installed locale data. Every variant is `c` with the
listed changes: `c` has `PATH=/usr/bin:/bin`, `HOME=<fixed temp home>`,
`LANG=C`, `LC_ALL=C`, `TZ=UTC`, `TERM=dumb`; `minimal` is `{}`;
`minimal_no_path` has `PATH=/nonexistent`; `c_utf8` sets `LC_ALL=C.UTF-8` and
`LANG=C.UTF-8`; `lc_all_de` sets `LC_ALL=de_DE.UTF-8` and `LANG=de_DE.UTF-8`;
`lc_all_fr` sets `LC_ALL=fr_FR.UTF-8` and `LANG=fr_FR.UTF-8`; `lang_de` omits
`LC_ALL` and `LC_NUMERIC` and sets `LANG=de_DE.UTF-8`; `lc_numeric_de` omits
`LC_ALL`, sets `LANG=C`, and sets `LC_NUMERIC=de_DE.UTF-8`;
`lc_all_c_numeric_de` sets `LC_ALL=C`, `LC_NUMERIC=de_DE.UTF-8`, and
`LANG=de_DE.UTF-8`; `tz_auckland` sets `TZ=Pacific/Auckland`.

The script defines six check groups and prints one `ok:` line per group:

- Version and help: for all ten environments including `minimal`, `--version`
  and `--help` exit 0 with empty stderr and byte-identical stdout across
  environments; `--version` is `hyperfart 0.1.0\n` and `--help` starts with
  the description and `Usage: hyperfart [OPTIONS] <command>...` heading and
  contains the `-V, --version` option.
- Debug report and five exports: for all ten environments, `--debug-mode
  --warmup 1 --runs 2 --style full` with `--export-json`, `--export-csv`,
  `--export-markdown`, `--export-asciidoc`, and `--export-orgmode` on
  `sleep 0.123` exits 0 with empty stderr; stdout and the CSV, Markdown,
  AsciiDoc, and org-mode files are byte-identical to `c`; JSON objects are
  equal to `c` after deleting `metadata.start_time`; raw JSON bytes are equal
  after replacing only the `start_time` string with a sentinel; `start_time`
  matches `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$`; JSON contains measurement
  value `0.123`; CSV and markup contain no comma-decimal rendering of the
  command or values (`sleep 0,123`, `0,123`, and `123,0` in markup); and
  stdout contains `123.0 ms`.
- Parameter scan and substitutions: for all ten environments, `--debug-mode
  --warmup 0 --runs 1 --parameter-scan d 0.1 0.3 --parameter-step-size 0.1`
  with the five exports on `sleep {d}` exits 0 with empty stderr; stdout and
  CSV, Markdown, AsciiDoc, and org-mode bytes are identical across
  environments; JSON objects are equal after removing `metadata.start_time`;
  commands are `sleep 0.1`, `sleep 0.2`, `sleep 0.3`; parameter values are
  `"0.1"`, `"0.2"`, `"0.3"`; and no output contains comma-decimal parameter
  or command values.
- Numeric parsing and diagnostics: for all ten environments, five cases exit
  1 with empty stdout and identical stderr bytes across environments:
  `--min-benchmarking-time 0,5 -r 1 true` and `--debug-mode -r 1 'sleep
  0,123'` contain `invalid float literal`; `--parameter-scan d 0,1 0,3
  --debug-mode -r 1 'sleep {d}'` contains `Invalid decimal`; a debug-mode
  `--export-json` to a fixed missing directory contains `Could not create
  export file` and `os error 2`; and `--input` on a fixed missing path with
  `-r 1 /bin/true` contains `does not exist`.
- Child locale pass-through: for `c`, `lc_all_de`, `lc_all_fr`, `lang_de`,
  `lc_numeric_de`, `lc_all_c_numeric_de`, and `c_utf8`, an executable
  `/bin/sh` script that prints `LC_ALL`, `LANG`, `LC_NUMERIC`, and `TZ` with
  explicit unset markers runs under `--shell=none --show-output -r 1`; the
  child lines equal the environment dictionary values with unset markers and
  the report contains `Benchmark 1`. One `-S` shell-mode case under
  `lc_all_de` asserts the same values.
- Plot locale independence: `hyperfart-plot --parametrized <scan.json>` and
  `hyperfart-plot <scan.json>` on the generated parameter-scan JSON exit 0
  with empty stderr and byte-identical stdout under `c`, `minimal_no_path`,
  `lc_all_de`, `lc_all_fr`, `lang_de`, and `lc_numeric_de`; the summary case
  contains `Command 1: sleep 0.1` and both outputs contain no comma-decimal
  numeric value.

Measured runtime and gates: `python3 test/test_locale_independence.py
./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 0.11 s and printed six `ok:`
lines. `make clean && make build && make test` exited 0 in 75.79 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all existing markers
intact, including `passed: statistics and outliers`, `passed: plot json,
statistics, welch, and render tests`, `passed: leak audit (11 cases)`, PTY
progress rendering, install checks, `passed: hyperfart-plot cli tests`,
`passed: runtime dependency gate (2 binaries, 25 product source files, ...)`,
`passed: python standard-library import gate (19 files, 208 imports: 201
stdlib, 7 local)`, the 318-probe differential (`231 match, 83 diverge, 4
unavailable, 0 nondeterministic`), and documentation verification.
`python3 test/test_python_imports.py` exited 0 with `19 files, 208 imports:
201 stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0
with `8 files, 124 imports: 117 stdlib, 7 local`;
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
155 links, 131 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic);
`python3 test/test_probe_definitions.py` exited 0; and `git diff --check`
exited 0.

Unchanged hashes remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`, the 19
pre-existing `bench/*.json` files (`sha256sum bench/*.json` excluding
`bench/baseline-phase-2-current-tree-linux-x86_64.json` piped to `sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), the
phase 2 baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
`80be6206...`, scoreboard `264ac8d...`, accuracy `b696c5b5...`, differential
`a257e75b...`, and `STATE.md` sha256
`aa85bb851b7ede02a4c142fc9be4071e9397a952dc2102e60fd970f5b9bf9249`.
`git diff --name-only` lists only the five changed files. No probe or
differential artifact refresh was required because no product behavior or
source changed.

Read-only F10 pointer: `STATE.md` at `main`
`b07346a5ac7c4c1f5b1f7a871eadb7ae5d60b66b` records the PR #64 through PR #79
rows (PR #79 merge `7e0d1713e95b0e0bc53515153772cce370c1411a`, reviewed
`f0a0b647bbf926ad0c1ba6450c8cff296866939a`), `Decisions: None`, and `Open
findings: None`, with sha256
`aa85bb851b7ede02a4c142fc9be4071e9397a952dc2102e60fd970f5b9bf9249`; re-checked
read-only in phase 3 increment 2. F10 remains open, F4 remains open, F3 remains
deferred, and all other finding statuses are unchanged; `STATE.md` is not
edited.

This record also applies the PR #79 wording cleanup in the phase 3 increment 1
record in both documents: the outlier fixture list now reads "ties, mixed
negative/large, large-offset, all-zero, and constant fixtures", matching the
five fixtures in `test/test_statistics.f90`, and the Welch input sentence now
reads "empty, constant, NaN, and infinite inputs keep the invalid or zero-p
behavior asserted by these assertions".

Deferred to later phase 3 increments: parent-process signal tests, which
mostly pin default termination behavior that the pinned reference also
implements with no signal handler; shell-syntax unit vectors for heredocs,
backticks, and command substitutions; malformed-input and export/console
round-trip matrices beyond the coverage in `test_cli.f90`, `test_cli.sh`,
`test_export.f90`, `test_export_roundtrip.py`, `test_streams.py`, and
`test_hyperfart_plot.py`; and differential reference-defect decisions.
Expected CI change is about 1-4 s added to the Linux job from one new Python
script with bounded subprocess calls, well below the 30-minute job timeout and
below the 80% threshold; recent Ubuntu CI jobs ran 106-137 s job time.

PR #79 was reviewed at commit `f0a0b647bbf926ad0c1ba6450c8cff296866939a` and
merged as `7e0d1713e95b0e0bc53515153772cce370c1411a`; post-merge `main` CI for
that merge and the ledger commit `b07346a5ac7c4c1f5b1f7a871eadb7ae5d60b66b`
was success. The active F10 pointers were updated to record the PR #79 row and
`STATE.md` sha256 `aa85bb851b7ede02a4c142fc9be4071e9397a952dc2102e60fd970f5b9bf9249`.

## Phase 3 increment 3 record: shell-syntax edge cases and match decisions

This increment ran on branch `phase-3-increment-3-shell-syntax-edge` from
`main` at `2626268f5eb79432beb62de19b6bdf38da274164`. Changed files:
`test/test_shell_syntax.f90`, `test/test_shell_syntax_edge.py`, `Makefile`,
`docs/FINDINGS.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No product source, workflow, other test file,
`bench/`, `bin/`, `doc/`, historical artifact, or `STATE.md` change occurred;
all existing assertions in `test/test_shell_syntax.f90` are unchanged.

`test/test_shell_syntax.f90` adds 32 vectors (6 assignment and 26 operator)
before the existing failure check, for 99 assertions total. Notation below:
`nl` is line feed, `tab` is tab, and `cr` is carriage return.

- Assignment vectors: `'\' + nl + ' A=1 command'` true;
  `A='hello` + nl + `world' command` true; `A=1` + nl + `B=2 command` true;
  `A` + nl + `=1 command` false; `A` + tab + `=1 command` false;
  `char(195) // char(169) // '=1 command'` false.
- Command substitution and arithmetic vectors:
  `echo $(echo a && echo b)` -> `&&`; `echo $(echo a || echo b)` -> `||`;
  `echo $(echo a | cat)` -> `|`; `echo $(echo a > out)` -> `>`;
  `echo $(echo $(echo a && echo b))` -> `&&`;
  `echo $(echo "a && b")` -> none; `echo $(echo 'a && b')` -> none;
  `echo $(echo a \&\& b)` -> none; `echo $((1 + 2))` -> none;
  `echo $((1 && 2))` -> `&&`; `echo $(echo a; echo b)` -> none.
- Backtick vectors: `` echo `true && false` `` -> `&&`;
  `` echo `true || false` `` -> `||`; `` echo `echo "a && b"` `` -> none;
  `` echo `echo 'a && b'` `` -> none; `` echo `echo \&\&` `` -> none.
- Heredoc vectors: `cat <<EOF` + nl + `hello && echo bad` + nl + `EOF` -> `&&`;
  `cat <<EOF` + nl + `hello | grep h` + nl + `EOF` -> `|`;
  `cat <<'EOF'` + nl + `hello` + nl + `EOF` -> none.
- Subshell and brace group vectors: `(echo a && echo b)` -> `&&`;
  `{ echo a && echo b; }` -> `&&`; `{ echo a; echo b; }` -> none.
- Nesting, quote, and continuation vectors:
  `echo "$(printf '%s' 'a && b')"` -> none;
  `echo "$(echo "a && b")"` -> `&&`;
  `echo a \` + nl + `\` + nl + ` && b` -> `&&`;
  `echo a` + cr + nl + `&& b` -> `&&`.

`test/test_shell_syntax_edge.py` uses only the standard-library imports
`pathlib`, `subprocess`, `sys`, and `tempfile`, accepts the binary path as its
one argument, runs in a temporary directory with `timeout=30`, defines
`run(args)` and `child_lines(...)`, makes 35 subprocess calls with `-r 1 -w
0`, sleeps nowhere, and makes no timing or memory assertions. It prints one
`ok:` line per group and exited 0 in 0.36 s. The groups and exact cases are:

- Guard rejection (12 cases): for each `(command, operator)` pair, exit 1,
  empty stdout, and stderr equal to `Error: Command '<command>' contains
  unquoted shell syntax ('<operator>').\nExplicitly choose how to execute
  it:\n  -S / --shell=default  Interpret shell syntax.\n  -N / --shell=none
  Run directly, passing '<operator>' as a literal argument.\n`; the pairs are
  (`echo $(echo a && echo b)`, `&&`), (`echo $(echo a || echo b)`, `||`),
  (`echo $(echo a | cat)`, `|`), (`echo $(echo a > out)`, `>`),
  (`echo $(echo $(echo a && echo b))`, `&&`),
  (`` echo `echo a && echo b` ``, `&&`),
  (`` echo `true || false` ``, `||`), (`(echo a && echo b)`, `&&`),
  (`{ echo a && echo b; }`, `&&`),
  (`cat <<EOF` + nl + `hello && echo bad` + nl + `EOF`, `&&`),
  (`cat <<EOF` + nl + `hello | grep h` + nl + `EOF`, `|`), and
  (`echo "$(echo "a && b")"`, `&&`); the redirect target `out` does not exist
  after the runs.
- Direct-mode literal and no-guard cases (7 cases): exit 0 with no guard for
  `echo $(printf hi)` -> `$(printf hi)`; `` echo `printf hi` `` ->
  `` `printf hi` ``; `echo $((1+2))` -> `$((1+2))`;
  `echo $(echo a; echo b)` -> `$(echo a; echo b)`;
  `echo $(echo "a && b")` -> `$(echo a && b)`; and
  `` echo `echo "a && b"` `` -> `` `echo a && b` ``. For
  `cat <<'EOF'` + nl + `hello` + nl + `EOF`, exit 1, nonempty stderr, no
  `Benchmark` in stdout, a nonempty child-error prefix before `Error: Command
  'cat <<'EOF'\nhello\nEOF'`, and the `terminated with non-zero exit code
  <N> in the first benchmark run.` diagnostic in stderr.
- `-N` and `--shell=none` bypass (4 cases): exit 0 with literal output for
  `-N` with `echo $(echo a && echo b)` -> `$(echo a && echo b)`, `-N` with
  `` echo `echo a && echo b` `` -> `` `echo a && echo b` ``, `--shell=none`
  with `echo $(printf hi)` -> `$(printf hi)`, and `--shell=none` with
  `` echo `printf hi` `` -> `` `printf hi` ``.
- `-S` shell execution (11 cases): exit 0 with child lines before
  `Benchmark 1:` equal to: `` echo `printf hi` `` -> `hi`;
  `echo $(printf hi)` -> `hi`; `echo $((1+2))` -> `3`;
  `cat <<EOF` + nl + `heredoc-line` + nl + `EOF` -> `heredoc-line`;
  `cat <<EOF` + nl + `hello && echo bad` + nl + `EOF` -> `hello && echo bad`;
  `cat <<'EOF'` + nl + `quoted && $(literal)` + nl + `EOF` ->
  `quoted && $(literal)`; `(echo left; echo right)` -> lines `left` and
  `right`; `{ echo a && echo b; }` -> lines `a` and `b`;
  `echo "$(printf '%s' "$(printf nested)")"` -> `nested`;
  `echo "$(printf '%s' 'a && b')"` -> `a && b`; and
  `echo 'a` + nl + `&&` + nl + `b'` -> lines `a`, `&&`, and `b`.
- `--shell=default` alias (1 case): `echo $(printf alias)` -> `alias`.

Measured runtime and gates: `python3 test/test_shell_syntax_edge.py
./bin/hyperfart` exited 0 in 0.36 s and printed five `ok:` lines covering 35
cases. `./bin/test_shell_syntax` exited 0 with 99 `ok:` assertions and
`passed: shell syntax guard`. `make clean && make build && make test` exited
0 in 71.82 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and
all existing markers intact, including `passed: statistics and outliers`,
`passed: plot json, statistics, welch, and render tests`, the six locale
`ok:` lines, `passed: progress rendering helpers`, `ok: pty progress
rendering, phases, widths, and visibility`, `passed: leak audit (11 cases)`,
`passed: install target checks`, `passed: hyperfart-plot cli tests`,
`passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 212 imports: 205 stdlib, 7 local)`,
the 318-probe differential (`231 match, 83 diverge, 4 unavailable, 0
nondeterministic`), and documentation verification. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files, 155
links, 131 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_python_imports.py` exited 0 with `20 files, 212 imports:
205 stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0
with `8 files, 124 imports: 117 stdlib, 7 local`; `python3
test/test_probe_definitions.py` exited 0; and `git diff --check` exited 0.

Unchanged hashes remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`, the 19
pre-existing `bench/*.json` files (`sha256sum bench/*.json` excluding
`bench/baseline-phase-2-current-tree-linux-x86_64.json` piped to `sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), the
phase 2 baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
`80be6206...`, scoreboard `264ac8d...`, accuracy `b696c5b5...`, differential
`a257e75b...`, and `STATE.md` sha256
`147fddcb312b39b2040db5bc1a42dfec290db9e12f78ee2a372b1e5a080c9dcf`.
`git diff --name-only` lists only the seven changed files. No probe or
differential artifact refresh was required because no product behavior or
source changed.

Read-only F10 pointer: `STATE.md` at `main`
`2626268f5eb79432beb62de19b6bdf38da274164` records the PR #64 through PR #80
rows (PR #80 merge `1fe8662061368144a3bab51ff8cb77f3bb99b8c5`, reviewed
`afb810a9665479ad655453ccacb50baebbade964`), `Decisions: None`, and `Open
findings: None`, with sha256
`147fddcb312b39b2040db5bc1a42dfec290db9e12f78ee2a372b1e5a080c9dcf`; re-checked
read-only in phase 3 increment 3. F10 remains open, F4 remains open, F3
remains deferred, and all other finding statuses are unchanged; `STATE.md` is
not edited.

Match decisions: the scanner and shell-mode cases match the pinned hyperfine
2.0.0 reference binary on every checked case; no beat decisions were
recorded. The same script exited 0 against
`/tmp/hf-ref-impl/target/release/hyperfine`. The differential report was not
refreshed and no probe changed because no product behavior or probe changed.

`docs/compatibility.md` adds the shell-syntax scanner scope and match-decision
entry under `Parameters, names, shells, and guards` with no new links or
anchors; documentation verification counts are unchanged. The PR #80 review
reflow is applied to the phase 3 increment 1 record in both documents: the
outlier fixture sentence no longer orphans `scale 2.25 leave counts,`, and the
Welch input sentence wraps the overlong Student-t grid line, with wording
unchanged.

PR #80 merged as `1fe8662061368144a3bab51ff8cb77f3bb99b8c5`; post-merge
`main` CI was success for the merge commit run `52572646543` (created
`17:15:33Z`, completed `17:18:09Z`, 156 s run; job `test (ubuntu-latest)`
started `17:15:51Z`, completed `17:18:09Z`, 138 s job) and the ledger commit
`2626268f5eb79432beb62de19b6bdf38da274164` run `52572660793` (created
`17:15:38Z`, completed `17:18:10Z`, 152 s run; job `test (ubuntu-latest)`
started `17:15:46Z`, completed `17:18:10Z`, 144 s job). The active F10
pointers were updated to record the PR #80 row and `STATE.md` sha256
`147fddcb312b39b2040db5bc1a42dfec290db9e12f78ee2a372b1e5a080c9dcf`.

Deferred: the PR #80 review noted a theoretical locale export-loop path-reuse
gap in `test/test_locale_independence.py`; that file is out of scope for this
increment and is not edited. Remaining phase 3 categories are malformed-input
and error-diagnostic matrices, export and console round-trip paths,
parent-process signal tests, and differential reference-defect decisions.
Expected CI change is about 1-3 s added to the Linux job from the new Python
script and unit vectors; recent Ubuntu CI jobs ran 137-144 s job time, below
the 30-minute timeout and 80% threshold. The first PR CI run failed on Ubuntu
because the system `cat` returned child exit code 3 for the three missing file
arguments while the local system `cat` returned 1, and the script initially
pinned `1` in the reference diagnostic; the script now asserts a nonempty
numeric child exit code in that diagnostic while keeping the hyperfart process
exit 1 and the diagnostic wording, and the local rerun passed.

## Phase 4 increment 1 record: hyperfart-plot reference-script feature matrix, help audit re-check, and measured-gap ranking

This documentation-only increment ran on branch
`phase-4-increment-1-plot-matrix` from `main` at
`7130decddaceec57f42bc62ef91af97977133daa`. Changed files:
`docs/compatibility.md`, `docs/usage.md`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, probe, binary, workflow, `doc/`, `bench/`, or `STATE.md` change occurred.

Feature matrix: `docs/compatibility.md` adds `## hyperfart-plot reference
scripts` with 9 matrix rows (the eight reference scripts plus the shared
output/dependency model) and three decision groups. Reference evidence is the
eight Python files in `scripts/` at pinned hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`, 715 lines total:
`advanced_statistics.py` 66, `plot_benchmark_comparison.py` 91,
`plot_histogram.py` 131, `plot_parametrized.py` 123, `plot_progression.py` 95,
`plot_utils.py` 74, `plot_whisker.py` 76, and `welch_ttest.py` 59. Decisions:
10 match/extension items (summary statistics; two-sided Welch t and p with own
incomplete-beta implementation and all-commands-against-first degrees of
freedom; Cohen's d; 95% confidence intervals and outlier counts; type-7
quartiles and 1.5 IQR whisker fences; edge-padded moving-average math and
default `max(1, N/5)`; explicit integer histogram bin count and count-sum
rules; command-count and order comparison validation; parametrized
one-parameter, same-name, and shared-metric validation; deterministic
ASCII/SVG/HTML output and zero Python runtime dependency),
23 deliberate documented divergences accepted without follow-up (matplotlib GUI
`plt.show()`; raster `-o`/`--output` images; `--title`; `--labels`;
`--legend-location`; `--type`; `--min`/`--t-min`; `--max`/`--t-max`;
`--log-count`; `--sort-by`; `--benchmark-names`; `--titles`; `--log-x`;
`--log-y`/`--log-time`; deprecated `--parameter-name`; `-w` short form for
`--moving-average-width`; automatic histogram bins; fixed reference metric
label/unit table with MiB and counter display scaling; reference argparse
diagnostics and exit behavior with JSON schema strictness differences and
integer option bounds (`--bins` 1..100 versus unrestricted integer or auto;
`--moving-average-width` 1..10000 versus unrestricted integer); Welch
significance verdict and two-benchmark-only mode; `--time-unit` display
conversion; result `name` field handling (reference display names versus raw
`command` text); and parametrized one-sample standard deviation null handling
(`float("nan")` in the reference versus `0.0`)), and 1 follow-up tracked as F21
(optional deterministic percentiles output `P_05`, `P_25`, `P_75`, `P_95`, IQR,
with proposed phase 4 increment 2 using type-7 quantiles without changing
existing default output, charts, or unit formatting). Every table option and
behavior claim was checked against the pinned scripts, current source,
`--help`, and `test/test_hyperfart_plot.py`. The final matrix records result
name-field handling as a deliberate divergence, compares reference display
names with `hyperfart-plot` raw `command` strings in the comparison row, and
records parametrized one-sample standard deviation null handling (`float("nan")`
in the reference versus `0.0`).
`docs/usage.md` replaces the incomplete four-option deferred sentence with the
complete unimplemented reference options and behaviors, the deterministic
terminal/SVG/HTML and zero-runtime-dependency design, a link to the
compatibility matrix, and the F21 follow-up.

Findings register: `docs/FINDINGS.md` adds F21 with owner `implementation`,
item `hyperfart-plot advanced-statistics percentiles follow-up`, reproducer
pointers to the feature matrix and `scripts/advanced_statistics.py:45-60`,
trigger `a bounded plot feature increment`, status `Open; proposed as phase 4
increment 2 optional terminal percentiles output`, and closure criterion for an
optional deterministic percentiles output with type-7 quantiles, tests, and
docs or a recorded architect decision accepting the divergence. The F10 row,
Scope notes, and the current findings paragraph and pending ledger paragraph in
`docs/hyperfine-parity-plan.md` now name open findings F4, F10, and F21, with F3
deferred and existing closed statuses unchanged.

Help and error text audit re-check: no drift was found. `src/cli.f90` last
changed in `1de1796` (PR #41) by folding the `usage_text` concatenation into a
constant with unchanged `--help` bytes (9018 bytes, sha256
`9b77eb6ca3f693c78c01283cfddc20a08b0fa74154f701604df46442cbaf2d71`);
`src/main.f90` last changed in `9bd3d55` (PR #49) by gating debug-mode
`HYPERFINE_ITERATION` updates with no help or error text change; product source
last changed in `3671cf0` (PR #62, increment 20) in `src/display_width.f90` and
`src/progress.f90` only; `doc/hyperfart.1` and the three completions are
unchanged since PR #51 `5904337` (`git diff 5904337 HEAD -- doc/` is empty);
`docs/usage.md` last changed in PR #77 `accb5ec` for the F20 Unicode limit
note, with no CLI text change; and `src/hyperfart_plot.f90` and the other plot
sources last changed in `3b99095` (PR #60) with plot `--help` at 1536 bytes
sha256 `06600af3fd581b4dc79dcf62ffc58f6c627e3aaaf261c300e62bcd3dfb695ac6`.
Commands: `./bin/hyperfart --version` printed `hyperfart 0.1.0`;
`./bin/hyperfart-plot --version` printed `hyperfart-plot 0.1.0`;
`./bin/hyperfart --help` printed 182 lines and 9018 bytes; `./bin/hyperfart-plot
--help` printed the 13-option usage and option list. `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.17 s with
`ok: help, version, and usage exit statuses` and `passed: hyperfart-plot cli
tests`, pinning the usage line, all 11 long option names, version bytes, and
exit 2 for missing files, unknown options, and missing `--metric` value.

Acceptance gates: `make clean && make build && make test` exited 0 in 72 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact,
including `passed: statistics and outliers`, `passed: plot json, statistics,
welch, and render tests`, `passed: leak audit (11 cases)`, `passed: install
target checks`, `passed: hyperfart-plot cli tests`, `passed: runtime dependency
gate (2 binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`,
`passed: python standard-library import gate (20 files, 212 imports: 205
stdlib, 7 local)`, and the 318-probe differential marker. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
156 links, 132 anchors (one intended new link in `docs/usage.md` to the
compatibility matrix anchor); 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). `python3 test/test_probe_definitions.py` exited 0 in 0.04 s;
`python3 test/test_python_imports.py` exited 0 in 0.12 s with `20 files, 212
imports: 205 stdlib, 7 local`; `python3 test/test_python_imports.py bench`
exited 0 in 0.07 s with `8 files, 124 imports: 117 stdlib, 7 local`; and `git
diff --check` exited 0.

Remaining measured-gap ranking (current artifacts, no new benchmarks):

1. F15 export workload parent syscall counts (126 versus 120 on `export_json`;
   125 versus 118 on the other four export workloads; accepted architect
   limit; candidate wall below reference on all five; valgrind lackey cost
   distortion; no bounded source change identified): keep closed, no
   speculative source change, revisit only with a measured hypothesis.
2. F17 GNU time tool-process peak RSS instrument floor (candidate below
   reference on eight workloads; two near-equal rows above by 2,048 B and
   6,144 B within about one sample standard deviation; instrument cannot
   resolve tool-specific RSS): keep closed as an accepted instrument limit, use
   a different instrument only for a defined measurement question, make no user
   claim.
3. F16 loader-dominated startup (`--version` and `--help` `_dl_start`
   81.45%/77.69% inclusive; no source-level startup claim): keep closed as an
   accepted limit, no speculative optimization below the loader floor.
4. Measurement breadth limits (single shared Linux x86_64 host, n=10, single
   recorded tree; no macOS or Windows claim): record as a known limit; if
   resources allow, prefer a bounded repeated scoreboard or accuracy run or a
   second host over source work; no product change.
5. Whole-toolchain size (`bin/hyperfart` plus `bin/hyperfart-plot` is 611,112
   bytes, 43.95% of the 1,390,536-byte reference; measured win; no size ratchet
   gate): keep reported, monitor only if plot features such as F21 land, no
   size reduction needed.
6. New axes (hyperfart-plot reference-script matrix, documentation/man/
   completion/install gates, potential new scoreboard workloads): the matrix
   closes the feature-review question and F21 is the bounded follow-up; new
   scoreboard workloads only with a defined measured question.
7. Differential and accuracy limits (318 probes: 231 match, 83 diverge, 4
   unavailable, 0 nondeterministic; all divergences classified in
   compatibility; unavailable F3 macOS and F4 permission-denied; Windows out of
   scope with F5 closed): keep F3 deferred, F4 open, F5 closed, no probe or
   artifact refresh.

No current measured gap justifies a source change in this increment; F15, F16,
and F17 stay closed, and no finding reopens without new measured evidence.

Unchanged hashes: `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; `STATE.md`
sha256 `ecbc9b4312f518c7300966147f98584fc591c3b17aa1e9deafd6d6bb5a90cbdf`;
scoreboard `bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`; accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`;
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`;
current-tree baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; and the 19
pre-existing `bench/*.json` files (all except the current-tree baseline) retain
aggregate sha256
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`.
`git diff --name-only` lists only the five changed documentation files.

Active F10 pointer: `STATE.md` at `main`
`7130decddaceec57f42bc62ef91af97977133daa` records the PR #64 through PR #81
rows (PR #81 merge `b52cfb6c8911c5694e7e05a4e8ca18c645be0a0c`, reviewed
`d674ce878043d82fd7668c1efbe4d0f44014ac32`), `Decisions: None`, and `Open
findings: None`, with sha256
`ecbc9b4312f518c7300966147f98584fc591c3b17aa1e9deafd6d6bb5a90cbdf`; re-checked
read-only in phase 4 increment 1. F10 remains open, F4 remains open, F21 is
open, F3 remains deferred, and all other finding statuses are unchanged;
`STATE.md` is not edited.

Post-merge `main` CI for PR #81 was verified before this increment: merge commit
`b52cfb6c8911c5694e7e05a4e8ca18c645be0a0c` run `52578609291` success (created
`17:48:08Z`, completed `17:50:31Z`, 143 s run; job `test (ubuntu-latest)`
started `17:48:16Z`, completed `17:50:30Z`, 134 s job) and ledger commit
`7130decddaceec57f42bc62ef91af97977133daa` run `52578620226` success (created
`17:48:12Z`, completed `17:50:50Z`, 158 s run; job `test (ubuntu-latest)`
started `17:48:21Z`, completed `17:50:50Z`, 149 s job). Expected CI change is
about 0 s from this documentation-only increment; recent Ubuntu CI jobs ran
134-149 s job time, below the 30-minute timeout. No probe or artifact refresh
is required.

Falsifier: any reference script option or behavior absent from the matrix, or
any help, man page, completion, or option-count drift, would make the feature
review or the audit re-check incomplete.

## Phase 4 increment 2 record: hyperfart-plot optional deterministic percentiles output and F21 closure

This increment ran on branch `phase-4-increment-2-plot-percentiles` from `main`
at `f0a76249dd626ff90924886db3329ce3d232cfad`. Changed files:
`src/plot_stats.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/FINDINGS.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `doc/`, `Makefile`, `.github/`, `bench/`,
`STATE.md`, `src/plot_render.f90`, `src/plot_json.f90`, `src/cli.f90`, or
`src/main.f90` change occurred; no build artifact is committed.

Starting-state verification and post-merge CI: `main` and `origin/main` were at
`f0a76249dd626ff90924886db3329ce3d232cfad` with a clean worktree; `STATE.md`
sha256 was `b321a369543902b12761e9b5c452a67aa5a433e419bea451b6135e9ad9a9119c`
with merged-increment rows PR #64 through PR #82, `Decisions: None`, and
`Open findings: None`. Post-merge `main` CI for PR #82 was verified green:
merge commit `5bca34e5c379d348ba6618497ca3d62882b8df30` run `52581763813`
success (created `18:05:40Z`, completed `18:07:44Z`, 124 s run; job
`test (ubuntu-latest)` started `18:05:47Z`, completed `18:07:44Z`, 117 s job)
and ledger commit `f0a76249dd626ff90924886db3329ce3d232cfad` run `52581781345`
success (created `18:05:46Z`, completed `18:07:47Z`, 121 s run; job
`test (ubuntu-latest)` started `18:05:52Z`, completed `18:07:46Z`, 114 s job).
The active F10 pointer now cites PR #64 through PR #82 (PR #82 merge
`5bca34e5c379d348ba6618497ca3d62882b8df30`, reviewed
`d2fd00ea91e8d4d01767551c0f499ab0734c48b7`) and `STATE.md` sha256
`b321a369543902b12761e9b5c452a67aa5a433e419bea451b6135e9ad9a9119c`;
`STATE.md` was re-checked read-only in phase 4 increment 2 and was not edited.

Implementation and exact output: `src/plot_stats.f90` adds public
`percentiles_t` (`sample_count`, `p05`, `p25`, `p75`, `p95`, `iqr`) and pure
`compute_percentiles(values, result)`, which sorts a copy of the values, calls
the existing private `type7_quantile` at p=0.05, 0.25, 0.75, and 0.95, sets
`iqr = p75 - p25`, and returns zeros without crashing for an empty input.
`src/hyperfart_plot.f90` adds the long flag `--percentiles` with no value. It is
allowed with any number of input files, `--metric`, and every chart flag; it
does not count as a chart selector or alter selector, conflict, or `--bins`
rules, and existing validation and exit statuses are unchanged. Repeating it
exits 2 with `error: option '--percentiles' specified more than once` and the
usage line; `--percentiles=...` remains an unknown-option exit 2. When set,
`write_file_analysis` prints for every command in every file these lines
immediately after `  Outliers: <n>`, before any Welch/Cohen fields and before
any chart blocks:

```text
  P_05: <format_real>
  P_25: <format_real>
  P_75: <format_real>
  P_95: <format_real>
  IQR: <format_real>
```

The values use `format_real` (`ES24.16E3`, 17 significant digits) in base
units, with no unit conversion, no range-line formatting, and no change to
comparison or parametrized sections. For a command with samples
`[1, 2, 3, 4, 5]`, `./bin/hyperfart-plot --percentiles` prints
`  P_05: 1.2000000000000000E+000`, `  P_25: 2.0000000000000000E+000`,
`  P_75: 4.0000000000000000E+000`, `  P_95: 4.7999999999999998E+000`, and
`  IQR: 2.0000000000000000E+000`. Without `--percentiles`, no percentile field
is printed. `print_help` and the `fail_cli` usage string add `[--percentiles]`
after `[--parametrized]`; help adds the exact option line
`  --percentiles  print deterministic ASCII percentiles per command`.
`hyperfart-plot --help` is now 1,619 bytes sha256
`996c323a2102f2830ee6d975689a6f0efc219032c3bacc0fd73089e0a230a7c1`
(previously 1,536 bytes sha256
`06600af3fd581b4dc79dcf62ffc58f6c627e3aaaf261c300e62bcd3dfb695ac6`). The
`hyperfart` help text, man page, and completions are unchanged.

Tests and fail-on-old-state: `test/test_plot.f90` imports `percentiles_t` and
`compute_percentiles` and adds 55 `ok: percentiles` assertions covering n=0
zeros, one sample all equal with IQR 0, `[1,2]`, `[1,2,3,4]`, `[1,2,3,4,5]`,
unsorted input, all-equal and mixed ties, negative values, large values, and
type-7 interpolation at p=5/25/75/95. `./bin/test_plot` exited 0 in 0.002 s with
819 `ok:` lines including the 55 new percentile lines and
`passed: plot json, statistics, welch, and render tests`. `test/test_hyperfart_plot.py`
updates the exact `--help` usage and option assertions for `--percentiles` and
adds a check group that runs `--percentiles` on one file and multiple files,
all commands, default and explicit metrics, ties and small-sample fixtures,
all terminal chart flags, comparison, parametrized, and single-file and
multi-file SVG/HTML chart combinations; it parses `P_05`, `P_25`, `P_75`,
`P_95`, and `IQR` with an independent Python type-7 reference, asserts exact
labels, ordering after `Outliers` and before Welch/Cohen fields, fixed
fixture values (`[1,2,3,4,5]` gives 1.2, 2, 4, 4.8, 2; `[1,2]` gives 1.05,
1.25, 1.75, 1.95, 0.5; `[5]` gives all 5 and IQR 0), repeat-run byte
determinism, no percentile fields in default output, byte-identical SVG/HTML
files with and without the flag, and exact duplicate diagnostic, anonymous
equals-form unknown option, help inclusion, and `--percentiles --help` exit 0.
The new marker is `ok: deterministic percentiles, ordering, and chart
invariance`; `python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0
in 0.17 s with 30 `ok:` lines and `passed: hyperfart-plot cli tests`. Fail-on-old-state:
the pre-change binary `/tmp/hyperfart-plot-pre-f21` (212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`) exits 2
with `error: unknown option '--percentiles'` for `--percentiles x.json` and
for repeated `--percentiles --percentiles x.json`, exits 2 with
`error: unknown option '--percentiles=1'` for `--percentiles=1`, and the updated
Python test exits 1 against that binary at the help usage assertion. Compiling
the new `test/test_plot.f90` against the old `plot_stats_mod` fails with
`Error: Symbol 'percentiles_t' referenced at (1) not found in module
'plot_stats_mod'` and `Error: Symbol 'compute_percentiles' ... not found`.

Acceptance gates: `make clean && make build && make test` exited 0 in 74 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, all existing markers
intact, and the new percentile unit and CLI markers present (`passed: plot json,
statistics, welch, and render tests`, `passed: hyperfart-plot cli tests`,
`passed: install target checks`, `passed: leak audit (11 cases)`,
`passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 212 imports: 205 stdlib, 7 local)`, and
the 318-probe differential marker). `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 156 links, 132 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 in 0.04 s with `ok:
automatic-unit report probes use stable sleep workloads`; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s with
`passed: install target checks` (the Makefile test target also ran the install
target checks); `python3 test/test_python_imports.py` exited 0 in 0.13 s with
`20 files, 212 imports: 205 stdlib, 7 local`; `python3
test/test_python_imports.py bench` exited 0 in 0.07 s with `8 files, 124
imports: 117 stdlib, 7 local`; and `git diff --check` exited 0 in 0.01 s.

Size, hashes, and size-budget decision: `bin/hyperfart` remains 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`
(28.65% of the reference, -71.35%) and `bin/hyperfart-plot` is 212,760 bytes
sha256 `e4dd7c80123c37cd05bf581618849571842af0dc8e2dd0f1e819de326bb89fed`,
64 bytes above the previous 212,696 bytes (+0.03%). The whole shipped binary
set (`bin/hyperfart` plus `bin/hyperfart-plot`) is 611,176 bytes, 43.95% of
the 1,390,536-byte reference binary size (611,176 / 1,390,536 =
43.9525477945...%, rounded to the existing two-decimal style). No size ratchet
or no-growth gate was added: the 64-byte growth is allowed because it implements
the required F21 feature, `bin/hyperfart` is unchanged, the single-binary and
whole-shipped comparisons cover their stated bases, and both remain below the
reference.

Artifact no-refresh determination: before and after the build,
`grep -R -n -E "hyperfart-plot|755425ce|212696|212,696" bench/*.json` returned
no matches; the scoreboard, accuracy, baseline, and differential artifacts track
`bin/hyperfart` only and their provenance and JSON contain no `hyperfart-plot`
size or hash reference. All `bench/*.json` hashes are unchanged, including
scoreboard `bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
current-tree baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`,
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`, and the
19 pre-existing `bench/*.json` files retain aggregate sha256
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`. No
measurement artifact refresh is required.

Documentation and findings updates: `docs/compatibility.md` updates the
`advanced_statistics.py` row for `--percentiles` and the exact fields and
format, updates the output-model row to the new plot binary size and sha256,
records the matrix decision counts as 11 match/extension items (adding type-7
percentile bands), 23 deliberate divergences, and no open follow-up (0 items),
states F21 is closed by this implementation, and keeps `--time-unit` display
conversion, 3-decimal/range-line formatting, 17-significant-digit scientific
notation, and result `name` field handling as documented divergences.
`docs/usage.md` adds `--percentiles` to the synopsis and option list, documents
the exact output lines, field order, type-7 definition, base-unit scientific
notation, chart/SVG/HTML invariance, repeat-option error, and example values,
and replaces the F21 follow-up sentence with the implemented state and updated
matrix reference. `README.md` updates the current whole-shipped measurement and
plot usage. `docs/measurement.md` updates the current-tree shipped-binary-set
statement. `docs/FINDINGS.md` closes F21 with evidence, updates F10 to PR #64
through PR #82 and `STATE.md` sha256
`b321a369543902b12761e9b5c452a67aa5a433e419bea451b6135e9ad9a9119c`, and
records open findings F4 and F10 with F3 deferred and F21 closed.
`docs/hyperfine-parity-plan.md` updates its current findings and pending ledger
paragraphs and adds this record. Historical increment records, including old
plot hashes and the Phase 2 claims record, remain unchanged; the current-state
measurements superseded by this increment are the README Measured record, the
`docs/measurement.md` Current-tree measurement record, the
`docs/compatibility.md` output-model row, and the new phase 4 increment 2
records.

Expected CI change: about 1-3 s from compiling the changed plot sources and
running the additional unit and CLI tests, with no workflow or Makefile change.
Recent Ubuntu CI jobs ran 114-149 s job time, below the 30-minute timeout and
80% threshold. Remaining deferred items are F4 (open, unprobed
permission-denied hardware-counter collection), F3 (deferred macOS reference
parity with recorded restore condition), and F10 (open `STATE.md` ledger gap);
no open `hyperfart-plot` follow-up remains. Falsifiers: any type-7 percentile
value mismatch against the pinned reference fixtures, any default-output byte
change without `--percentiles`, any SVG or HTML byte change with the flag, any
accepted duplicate or equals form, or any documentation help/man/completion
drift would refute the feature claims; no such mismatch was observed.

## Phase 1 increment 3 record: scoreboard and accuracy repeatability

This increment records run-to-run repeatability of the current-tree scoreboard
and accuracy claims on branch `phase-1-increment-3-measurement-repeatability`
from `main` at `4be469b608b8de6162ef329be05d4be70ace8135`. Changed files:
`bench/scoreboard-repeat-2-linux-x86_64.json`,
`bench/scoreboard-repeat-3-linux-x86_64.json`,
`bench/accuracy-repeat-2-linux-x86_64.json`,
`bench/accuracy-repeat-3-linux-x86_64.json`, `README.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, workflow, probe, existing `bench/` artifact, historical artifact,
`STATE.md`, `Makefile`, `doc/`, or branch change occurred.

Defined question: under the recorded shared host, current binaries, and default
script parameters, how much do the scoreboard per-workload means and the
accuracy per-case means vary across three independent full runs, and do the
scoreboard signs and accuracy signed-error directions repeat? The three runs
are the canonical artifact (run 1) plus repeat 2 and repeat 3. Commands:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-repeat-2-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-repeat-2-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-repeat-3-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-repeat-3-linux-x86_64.json
```

`PYTHONDONTWRITEBYTECODE=1` was set in the repeat process environment because
importing `bench_common` otherwise writes an untracked `bench/__pycache__`
directory that `.gitignore` does not ignore, and the accuracy script captures
`git status --porcelain` for `host_baseline_status`; script argv, default
parameters, and workloads are unchanged. The accuracy repeat commands ran on a
clean worktree before the scoreboard command of the same repeat, and the repeat
2 artifacts were committed before repeat 3 so the repeat 3 accuracy capture also
saw a clean worktree.

Variance definitions: across-run variance is the sample variance of the three
full-run means (n = 3, divisor n - 1 = 2), and cross-run mean, sample standard
deviation, minimum, maximum, and range use those three run means. Within-run
variance and sample standard deviation remain the artifact's n = 10 values for
scoreboard workloads and the invocation or all-sample values recorded in the
accuracy artifact. Three full runs on one shared Linux x86_64 host measure
repeatability under these recorded conditions only and do not support a general
superiority claim.

Conditions common to the six artifacts: host Solus 4.9 Serenity,
`Linux 7.3.8-378.current x86_64 GNU/Linux`, glibc 2.44, AMD Ryzen 9 9950X3D
16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB,
`perf_event_paranoid=2`, and shared-host load recorded per run below. Toolchain:
GNU Fortran (Solus) 15.2.1 20260604, gcc (Solus) 15.2.1 20260604, GNU Make
4.4.1, file-5.48, valgrind-3.28.1, perf 7.3.11, GNU Time 1.10, and CPython
3.14.11. Locale: `LANG=en_DK.utf8`, `LC_NUMERIC=C`, `LC_ALL` unset, and other
`LC_*` variables inherited as `da_DK.utf8`. Candidate: `bin/hyperfart`,
398,416 bytes, sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`, version
`hyperfart 0.1.0`. Reference:
`/tmp/hf-ref-impl/target/release/hyperfine`, 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`hyperfine 2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`, build
`cargo +1.99.1 build --release --locked`. All six artifacts record
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, and `provenance.all_checks_passed: true`; both repeat accuracy
artifacts record all six `host_baseline_status.checks` true,
`satisfies_phase_2_host_baseline_refresh: true`, and empty
`repo_worktree_status_at_run_time`. The repeat 2 accuracy artifact records
`repo_head_commit_at_run_time` `4be469b608b8de6162ef329be05d4be70ace8135` and
branch `phase-1-increment-3-measurement-repeatability`; repeat 3 records
`ed4f8f929c7fd7ffcf90e0b4b622d4c30712a372` on the same branch.

### Scoreboard artifacts and conditions

| Artifact | Run | UTC start | UTC end | Duration s | Load before | Load after | `scaling_cur_freq` kHz | Process VmHWM KiB | Bytes | SHA-256 |
| --- | --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: | --- |
| `bench/scoreboard-linux-x86_64.json` | canonical | 2026-12-29T11:32:20Z | 2026-12-29T11:33:57Z | 97.20 | `1.65 1.75 1.72 2/4614 87324` | `0.76 1.43 1.61 1/4610 96333` | 624,194 | 28,260 | 2,405,268 | `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb` |
| `bench/scoreboard-repeat-2-linux-x86_64.json` | repeat 2 | 2026-12-29T19:44:10Z | 2026-12-29T19:45:47Z | 97.38 | `3.66 2.43 1.13 3/4690 1245` | `2.06 2.25 1.20 2/4657 10254` | 5,310,084 | 29,472 | 2,406,579 | `d1a9d6b5d3bcbb03b281ce6f06e4b23524c3d8b3fd55bbd3242534a411379411` |
| `bench/scoreboard-repeat-3-linux-x86_64.json` | repeat 3 | 2026-12-29T19:46:40Z | 2026-12-29T19:48:17Z | 97.52 | `1.49 2.06 1.19 4/4656 11400` | `1.62 1.92 1.22 4/4662 20409` | 4,255,394 | 29,512 | 2,408,274 | `96b34bcf6c72b4e4bd82b743ca86187775ef8489074de111807f73e7fb7c24da` |

All three scoreboard runs record 10 workloads, sample count 10 per workload and
tool, the same workload set, and unchanged candidate and reference provenance
(9 provenance checks passed in each run).

#### Scoreboard parent instructions across runs

Means are parent instructions from `perf stat -j --no-inherit -e
task-clock:u,cycles:u,instructions:u`, parent user-space process only. R1 is the
canonical artifact, R2 is repeat 2, R3 is repeat 3. Δ% is candidate minus
reference divided by the reference mean.

| Workload | Candidate R1, R2, R3 | Candidate mean ± SD | Candidate range | Reference R1, R2, R3 | Reference mean ± SD | Reference range | Δ% R1, R2, R3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 1,389,592.3, 1,407,507.3, 1,387,837.7 | 1,394,979.1 ± 10,885.2 | 19,669.6 | 4,915,994.6, 4,939,192.3, 4,942,297.8 | 4,932,494.9 ± 14,373.8 | 26,303.2 | -71.733%, -71.503%, -71.919% |
| `direct_sleep005_r10` | 1,014,542.2, 1,028,776.7, 1,016,851.6 | 1,020,056.8 ± 7,639.4 | 14,234.5 | 3,080,510.2, 3,095,777.8, 3,097,726.4 | 3,091,338.1 ± 9,427.7 | 17,216.2 | -67.066%, -66.768%, -67.174% |
| `shell_sleep005_r10` | 2,454,181.4, 2,443,642.4, 2,444,821.8 | 2,447,548.5 ± 5,774.4 | 10,539.0 | 13,487,015.7, 13,542,513.5, 13,554,383.6 | 13,527,970.9 ± 35,961.4 | 67,367.9 | -81.803%, -81.956%, -81.963% |
| `parameter_scan_r2` | 996,847.9, 1,003,192.7, 1,002,410.1 | 1,000,816.9 ± 3,459.5 | 6,344.8 | 1,770,047.8, 1,776,533.3, 1,777,184.0 | 1,774,588.4 ± 3,945.7 | 7,136.2 | -43.682%, -43.531%, -43.596% |
| `export_json` | 675,794.3, 674,469.2, 679,812.3 | 676,691.9 ± 2,782.4 | 5,343.1 | 763,379.5, 765,897.2, 764,430.5 | 764,569.1 ± 1,264.6 | 2,517.7 | -11.473%, -11.937%, -11.069% |
| `export_csv` | 540,213.3, 542,820.3, 541,840.7 | 541,624.8 ± 1,316.8 | 2,607.0 | 724,680.4, 728,679.0, 728,562.6 | 727,307.3 ± 2,275.7 | 3,998.6 | -25.455%, -25.506%, -25.629% |
| `export_markdown` | 507,140.7, 502,263.0, 505,383.1 | 504,928.9 ± 2,470.4 | 4,877.7 | 703,320.6, 705,038.6, 706,227.7 | 704,862.3 ± 1,461.5 | 2,907.1 | -27.893%, -28.761%, -28.439% |
| `export_asciidoc` | 502,160.3, 508,387.1, 502,147.4 | 504,231.6 ± 3,598.8 | 6,239.7 | 703,723.2, 703,458.8, 703,467.4 | 703,549.8 ± 150.2 | 264.4 | -28.642%, -27.730%, -28.618% |
| `export_orgmode` | 506,185.5, 510,344.1, 506,084.0 | 507,537.9 ± 2,430.8 | 4,260.1 | 702,644.3, 704,261.9, 706,146.8 | 704,351.0 ± 1,752.9 | 3,502.5 | -27.960%, -27.535%, -28.332% |
| `debug_report` | 964,369.8, 964,811.8, 964,812.8 | 964,664.8 ± 255.5 | 443.0 | 992,843.3, 993,579.8, 993,134.8 | 993,186.0 ± 370.9 | 736.5 | -2.868%, -2.895%, -2.852% |

Sign consistency for parent instructions: candidate mean is below reference on
10 of 10 workloads in run 1, 10 of 10 in repeat 2, and 10 of 10 in repeat 3 (30
of 30 workload-run pairs). No workload changes sign across the three runs.

#### Scoreboard wall time across runs

Wall time is external Python spawn and wait plus the tool and includes Python
overhead. R1, R2, and R3 are the three run means in seconds.

| Workload | Candidate R1, R2, R3 (s) | Candidate mean ± SD (s) | Candidate range (s) | Reference R1, R2, R3 (s) | Reference mean ± SD (s) | Reference range (s) | Δ% R1, R2, R3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 0.003997640, 0.004304601, 0.004007460 | 0.004103234 ± 1.7446e-04 | 3.0696e-04 | 0.004373893, 0.004523204, 0.004319623 | 0.004405574 ± 1.0542e-04 | 2.0358e-04 | -8.602%, -4.833%, -7.227% |
| `direct_sleep005_r10` | 0.556036494, 0.555765731, 0.556052172 | 0.555951466 ± 1.6104e-04 | 2.8644e-04 | 0.556418645, 0.556124570, 0.556726256 | 0.556423157 ± 3.0087e-04 | 6.0169e-04 | -0.069%, -0.065%, -0.121% |
| `shell_sleep005_r10` | 0.595678789, 0.591640621, 0.591637191 | 0.592985534 ± 2.3324e-03 | 4.0416e-03 | 0.597037503, 0.592601062, 0.592284799 | 0.593974455 ± 2.6574e-03 | 4.7527e-03 | -0.228%, -0.162%, -0.109% |
| `parameter_scan_r2` | 0.062156171, 0.062344767, 0.062466870 | 0.062322603 ± 1.5653e-04 | 3.1070e-04 | 0.062314303, 0.062585252, 0.062610061 | 0.062503205 ± 1.6406e-04 | 2.9576e-04 | -0.254%, -0.384%, -0.229% |
| `export_json` | 0.000683424, 0.000686915, 0.000645990 | 0.000672109 ± 2.2687e-05 | 4.0925e-05 | 0.000729812, 0.000714022, 0.000703105 | 0.000715646 ± 1.3428e-05 | 2.6707e-05 | -6.356%, -3.796%, -8.123% |
| `export_csv` | 0.000666528, 0.000640906, 0.000620940 | 0.000642791 ± 2.2853e-05 | 4.5588e-05 | 0.000723748, 0.000716438, 0.000687018 | 0.000709068 ± 1.9443e-05 | 3.6730e-05 | -7.906%, -10.543%, -9.618% |
| `export_markdown` | 0.000681741, 0.000659648, 0.000674881 | 0.000672090 ± 1.1308e-05 | 2.2093e-05 | 0.000724949, 0.000665188, 0.000732004 | 0.000707380 ± 3.6710e-05 | 6.6816e-05 | -5.960%, -0.833%, -7.804% |
| `export_asciidoc` | 0.000685549, 0.000676708, 0.000625966 | 0.000662741 ± 3.2153e-05 | 5.9583e-05 | 0.000723882, 0.000674005, 0.000676733 | 0.000691540 ± 2.8043e-05 | 4.9878e-05 | -5.296%, +0.401%, -7.502% |
| `export_orgmode` | 0.000674261, 0.000652804, 0.000647250 | 0.000658105 ± 1.4265e-05 | 2.7011e-05 | 0.000725305, 0.000687366, 0.000695403 | 0.000702691 ± 1.9992e-05 | 3.7939e-05 | -7.038%, -5.028%, -6.925% |
| `debug_report` | 0.000441862, 0.000413151, 0.000456290 | 0.000437101 ± 2.1960e-05 | 4.3139e-05 | 0.000517578, 0.000542974, 0.000534405 | 0.000531652 ± 1.2920e-05 | 2.5396e-05 | -14.629%, -23.910%, -14.617% |

Sign consistency for wall time: candidate mean is below reference on 10 of 10
workloads in run 1, 9 of 10 in repeat 2, and 10 of 10 in repeat 3 (29 of 30
workload-run pairs). `export_asciidoc` differs from the canonical sign in
repeat 2: candidate 0.000676708 s versus reference 0.000674005 s, +0.401%, with
run-to-run candidate standard deviation 3.2153e-05 s and reference 2.8043e-05
s. The other nine workloads keep a negative candidate-minus-reference wall sign
in all three runs. The fixed-duration sleep and parameter-scan differences
remain below 0.4% of the workload duration, and `export_asciidoc` repeat 2
differs by about 0.4% of a sub-millisecond wall time.

### Accuracy artifacts and conditions

| Artifact | Run | UTC start | UTC end | Duration s | Load before | Load after | `scaling_cur_freq` kHz | `MemAvailable` KiB | `SwapFree` KiB | Bytes | SHA-256 |
| --- | --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
| `bench/accuracy-linux-x86_64.json` | canonical | 2026-12-29T11:34:05Z | 2026-12-29T11:34:51Z | 45.24 | `0.72 1.40 1.60 1/4622 96453` | `1.01 1.36 1.57 2/4609 97562` | 4,455,498 | 125,747,788 | 1,432 | 760,301 | `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61` |
| `bench/accuracy-repeat-2-linux-x86_64.json` | repeat 2 | 2026-12-29T19:43:21Z | 2026-12-29T19:44:06Z | 45.19 | `3.46 2.17 0.98 4/4652 120` | `3.80 2.43 1.12 4/4673 1229` | 5,302,019 | 119,196,808 | 132 | 759,335 | `f7c999ed9c751f6ba405c899ac2641dfa48134ef119cfd70a7511c76e321bcb2` |
| `bench/accuracy-repeat-3-linux-x86_64.json` | repeat 3 | 2026-12-29T19:45:52Z | 2026-12-29T19:46:37Z | 45.17 | `1.97 2.23 1.20 2/4647 10275` | `1.54 2.07 1.19 4/4663 11384` | 624,194 | 122,082,188 | 136 | 760,542 | `95702d5c6f57ee4d60cd0c7becbf742ffa6c2c6f798de97f6793e9ae51e7d660` |

Accuracy artifacts record `MemTotal` 195,455,324 kB and `SwapTotal` 8,388,604 kB
and do not change host memory or swap state. The canonical accuracy artifact
records `host_baseline_status.repo_head_commit_at_run_time`
`015a1f540316361b972cef0a5693868ef4b13a51` and branch
`increment-20-f7-integration`; all three accuracy artifacts record
`repo_worktree_clean_at_run_time: true`.

#### Sleep reported wall means across runs

R1, R2, and R3 are the `reported_wall_mean` values in seconds. Signed-error
signs are listed in run order canonical, repeat 2, repeat 3, computed against
each run's recorded true-value mean; `repeat` means all three signs match and
`no repeat` means at least one repeat differs from the canonical sign.

| Case | Tool | Reported mean R1, R2, R3 (s) | Cross-run mean ± SD (s) | Range (s) | Signed error vs `end_to_end_true` R1, R2, R3 | Signed error vs `sleep_only_true` R1, R2, R3 |
| --- | --- | ---: | ---: | ---: | --- | --- |
| direct 0.01 | candidate | 0.010762225, 0.010688504, 0.010699748 | 0.010716826 ± 3.9717e-05 | 7.3721e-05 | +,+,+ (repeat) | +,+,+ (repeat) |
| direct 0.01 | reference | 0.010443591, 0.010403603, 0.010471464 | 0.010439553 ± 3.4110e-05 | 6.7861e-05 | +,+,+ (repeat) | +,+,+ (repeat) |
| direct 0.05 | candidate | 0.050519620, 0.050527824, 0.050508801 | 0.050518748 ± 9.5415e-06 | 1.9023e-05 | -,+,- (no repeat) | +,+,+ (repeat) |
| direct 0.05 | reference | 0.050533738, 0.050477534, 0.050523077 | 0.050511450 ± 2.9852e-05 | 5.6204e-05 | -,+,- (no repeat) | +,+,+ (repeat) |
| direct 0.25 | candidate | 0.250737107, 0.250540848, 0.250515274 | 0.250597743 ± 1.2137e-04 | 2.2183e-04 | -,+,- (no repeat) | +,+,+ (repeat) |
| direct 0.25 | reference | 0.250519430, 0.250530705, 0.250556858 | 0.250535664 ± 1.9200e-05 | 3.7427e-05 | -,+,- (no repeat) | +,+,+ (repeat) |
| shell 0.05 | candidate | 0.050502774, 0.050447549, 0.050535291 | 0.050495205 ± 4.4358e-05 | 8.7742e-05 | -,+,- (no repeat) | +,+,+ (repeat) |
| shell 0.05 | reference | 0.050560235, 0.050400110, 0.050519611 | 0.050493319 ± 8.3237e-05 | 1.6012e-04 | -,-,- (repeat) | +,+,+ (repeat) |

Against `sleep_only_true`, all eight sleep case and tool rows have a positive
signed error in all three runs. Against `end_to_end_true`, the sign repeats for
direct 0.01 candidate and reference (positive in all three runs) and shell 0.05
reference (negative in all three runs), and it does not repeat for direct 0.05
candidate and reference, direct 0.25 candidate and reference, and shell 0.05
candidate (all -,+,- with the canonical run negative, repeat 2 positive, and
repeat 3 negative).

#### Sleep true-value summaries across runs

| Nominal s | Definition | Mean R1, R2, R3 (s) | Cross-run mean ± SD (s) | Range (s) |
| ---: | --- | ---: | ---: | ---: |
| 0.01 | `end_to_end_true` | 0.010342051, 0.010397034, 0.010377544 | 0.010372210 ± 2.7877e-05 | 5.4983e-05 |
| 0.01 | `sleep_only_true` | 0.010054044, 0.010061632, 0.010062088 | 0.010059254 ± 4.5180e-06 | 8.0433e-06 |
| 0.05 | `end_to_end_true` | 0.051004817, 0.050433955, 0.050570619 | 0.050669797 ± 2.9807e-04 | 5.7086e-04 |
| 0.05 | `sleep_only_true` | 0.050215318, 0.050054700, 0.050052645 | 0.050107555 ± 9.3332e-05 | 1.6267e-04 |
| 0.25 | `end_to_end_true` | 0.251088878, 0.250449160, 0.250582139 | 0.250706726 ± 3.3757e-04 | 6.3972e-04 |
| 0.25 | `sleep_only_true` | 0.250071142, 0.250059008, 0.250056841 | 0.250062330 ± 7.7074e-06 | 1.4301e-05 |

#### CPU-burn reported means across runs

| Metric | Tool | Reported mean R1, R2, R3 (s) | Cross-run mean ± SD (s) | Range (s) | Signed error vs true R1, R2, R3 |
| --- | --- | ---: | ---: | ---: | --- |
| user CPU | candidate | 0.182444267, 0.183606467, 0.182230000 | 0.182760244 ± 7.4064e-04 | 1.3765e-03 | +,+,+ (repeat) |
| total CPU | candidate | 0.200317200, 0.200372533, 0.200341933 | 0.200343889 ± 2.7718e-05 | 5.5333e-05 | +,+,+ (repeat) |
| user CPU | reference | 0.179810533, 0.181027067, 0.180014400 | 0.180284000 ± 6.5154e-04 | 1.2165e-03 | +,+,+ (repeat) |
| total CPU | reference | 0.200268667, 0.200374000, 0.200358133 | 0.200333600 ± 5.6791e-05 | 1.0533e-04 | +,+,+ (repeat) |

All four CPU-burn rows have a positive signed error relative to the run's true
mean in all three runs. Total CPU cross-run standard deviation is smaller than
user CPU cross-run standard deviation for both tools.

#### Allocation peak RSS and excess across runs

Raw peak is `reported_peak_rss_mean_bytes`; excess is the paired `excess` mean
(raw peak minus paired `alloc 0` baseline). Signed error compares excess with
the recorded allocation size N (8,388,608 B or 33,554,432 B).

| Tool | Size | Raw peak mean R1, R2, R3 (B) | Raw cross-run mean ± SD (B) | Raw range (B) | Excess mean R1, R2, R3 (B) | Excess cross-run mean ± SD (B) | Excess range (B) | Excess signed error vs N R1, R2, R3 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| candidate | `alloc_0` | 2,932,736.0, 2,969,600.0, 2,965,504.0 | 2,955,946.7 ± 20,205.1 | 36,864.0 | n/a | n/a | n/a | n/a |
| candidate | `alloc_8MiB` | 10,483,029.3, 10,479,206.4, 10,478,660.3 | 10,480,298.7 ± 2,380.5 | 4,369.1 | 7,550,293.3, 7,509,606.4, 7,513,156.3 | 7,524,352.0 ± 22,535.9 | 40,686.9 | -,-,- (repeat) |
| candidate | `alloc_32MiB` | 35,593,420.8, 35,581,952.0, 35,613,081.6 | 35,596,151.5 ± 15,743.4 | 31,129.6 | 32,660,684.8, 32,612,352.0, 32,647,577.6 | 32,640,204.8 ± 24,995.7 | 48,332.8 | -,-,- (repeat) |
| reference | `alloc_0` | 3,616,768.0, 3,609,941.3, 3,582,634.7 | 3,603,114.7 ± 18,061.7 | 34,133.3 | n/a | n/a | n/a | n/a |
| reference | `alloc_8MiB` | 10,495,044.3, 10,488,490.7, 10,465,826.1 | 10,483,120.4 ± 15,331.5 | 29,218.1 | 6,878,276.3, 6,878,549.3, 6,883,191.5 | 6,880,005.7 ± 2,762.3 | 4,915.2 | -,-,- (repeat) |
| reference | `alloc_32MiB` | 35,628,100.3, 35,617,723.7, 35,638,203.7 | 35,628,009.2 ± 10,240.3 | 20,480.0 | 32,011,332.3, 32,007,782.4, 32,055,569.1 | 32,024,894.6 ± 26,624.1 | 47,786.7 | -,-,- (repeat) |

Excess understates N in all three runs for both tools and both allocation
sizes, consistent with the recorded `excess.instrument_note`. The `alloc 0`
baseline raw peak varies across runs by 36,864.0 B for candidate and 34,133.3 B
for reference; the 8 MiB and 32 MiB candidate excess cross-run standard
deviations are 22,535.9 B and 24,995.7 B, and the reference excess cross-run
standard deviations are 2,762.3 B and 26,624.1 B.

Breadth and instrument limits retained: the three runs cover one shared Linux
x86_64 host with n = 3 full-run means, so they cannot bound behavior on another
host, another load state, macOS, or Windows. Scoreboard wall time includes
Python spawn and wait overhead and tool startup; perf counters cover the parent
tool process in user space only; GNU time peak RSS has the inherited-parent
floor; valgrind lackey syscall counts are static counts with translation and
cost distortion. Accuracy true values inherit the recorded definitions and
limits: external sleep brackets include spawn, exec, loader, exit, and wait;
`sleep_only_true` includes timer slack, overshoot, and wakeup delay; CPU-burn
truth and tool-reported CPU both derive from kernel CPU accounting and apply no
CPU affinity or frequency control; allocation excess includes code, libraries,
stack, heap metadata, page tables, and inherited-parent floor differences.
`scaling_cur_freq` varied between 624,194 kHz and 5,310,084 kHz across the six
runs, load averages varied across runs, and swap free memory was 132 to 1,432
kB during accuracy runs; no CPU frequency, affinity, cache state, swap state,
or `perf_event_paranoid` value was changed. The recorded host load, frequency,
and memory state are conditions, not controlled factors.

Falsifier: a further full run on the same binaries and host that records
candidate parent instructions at or above reference on any workload would
refute parent-instruction sign consistency under these conditions. The
recorded `export_asciidoc` wall sign flip already refutes a claim that candidate
wall is below reference on all ten workloads in every full run; the canonical
artifact and the other nine workloads retain their recorded signs. Any accuracy
run whose signed-error direction differs from the recorded three-run pattern
would narrow the stated sign repeatability.

## Phase 2 increment 1 record: hyperfart-plot divergence ranking

This documentation-only increment ran on branch
`phase-2-increment-1-plot-divergence-ranking` from `main` at
`2019b0ecd606c9ad968c3bbb050c613fc7919c8b`. Changed files: `docs/measurement.md`,
`docs/compatibility.md`, `docs/usage.md`, and
`docs/hyperfine-parity-plan.md`. No product source, test, workflow, `doc/`,
`bin/`, `bench/`, `STATE.md`, or `docs/FINDINGS.md` change occurred, and no
build or measurement artifact was refreshed. `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remains 212,760 bytes sha256
`e4dd7c80123c37cd05bf581618849571842af0dc8e2dd0f1e819de326bb89fed`.

The defined question is: which of the 23 documented `hyperfart-plot`
divergences from the eight pinned hyperfine 2.0.0 reference scripts has the
clearest bounded Linux testable extension, and which stay accepted non-goals
under the no-Python and no-runtime-dependency constraints? The method reads the
23 items from `docs/compatibility.md` `Matrix decisions` and confirms the count
is 23, reads each reference script at pinned hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`, and reads the current plot sources
and tests to record reference behavior, current behavior, the Linux
task or observable limitation, boundedness, test surface, and documentation
impact for each item. Source reading is the instrument for behavior claims in
this record; no new benchmark or user study was run, and no reference Python
screenshot or image output was produced in this increment. User-facing value
ranks below are hypotheses, not measured demand. The check that settles a
value hypothesis is a count of reference-style invocations or user reports
naming the task; no usage frequency is claimed.

Ranking criteria are ordered: user-facing value on Linux, clear testability,
bounded source and option scope, and low compatibility risk. A candidate clears
the first-extension bar only when it has a bounded source change, clear option
validation, a clear test surface, no new dependency, deterministic ASCII, SVG,
and HTML behavior, and no default-output change outside the new option or named
behavior. Accepted non-goals are GUI, raster image, matplotlib-only, and
external-library behaviors that cannot be provided under the current no-Python
and no-runtime-dependency constraints, plus deprecated or broad validation
changes with low value or high compatibility risk.

Reference evidence inventory at the pinned commit: eight Python scripts, 715
lines total, `advanced_statistics.py` 66, `plot_benchmark_comparison.py` 91,
`plot_histogram.py` 131, `plot_parametrized.py` 123, `plot_progression.py` 95,
`plot_utils.py` 74, `plot_whisker.py` 76, and `welch_ttest.py` 59. Their PEP 723
headers declare matplotlib, numpy, scipy, or pyqt6 depending on the script, and
each plotting script calls `plt.show()` when `-o`/`--output` is absent
(`scripts/plot_histogram.py:2-8,124-127`;
`scripts/plot_whisker.py:2-7,69-72`;
`scripts/plot_progression.py:2-8,88-91`;
`scripts/plot_benchmark_comparison.py:2-8,84-87`;
`scripts/plot_parametrized.py:2-7,116-119`;
`scripts/advanced_statistics.py:2-6`; `scripts/welch_ttest.py:2-6`). The current
`hyperfart-plot` binary uses only the Fortran runtime and libc and emits
deterministic terminal, SVG, and HTML output
(`test/test_runtime_dependencies.py`, `test/test_hyperfart_plot.py`).

Decision groups account for all 23 items once each: 1 first extension, 13
queued, and 9 accepted divergences. The ranked queue table lists the first
extension and queued items in rank order; the accepted-divergence table lists
the accepted non-goals. Every reference claim cites a pinned script line range,
and every current-behavior claim cites current source or test lines.

### Ranked queue

| Rank | Divergence and decision | Reference behavior (pinned script lines) | Current behavior (source and test lines) | Linux user-facing question or cost | Boundedness | Test surface | Docs impact |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | `--sort-by median` for `--whisker` (`first extension`) | `scripts/plot_whisker.py:30,49-53`: `--sort-by` choices `["median"]`, default none; when `median`, sort indices by summary metric `median` ascending and reorder labels and values before plotting (`55-68`). | `src/hyperfart_plot.f90:616-632` renders whiskers in input result order; `src/plot_stats.f90:194-246` computes type-7 quartiles and median; `src/hyperfart_plot.f90:252-253` rejects `--sort-by` as unknown option. Existing tests: `test/test_plot.f90:1291-1414` whisker statistics, `1554-1715` whisker render; `test/test_hyperfart_plot.py:2653,2962` whisker CLI and SVG markers. Documented divergence: `docs/compatibility.md:932`. | A user cannot sort whisker panels by median to read ordering across commands; task: run `hyperfart-plot --whisker --sort-by median results.json` on a multi-command export and compare panels from lowest to highest median. Demand unmeasured; check: count reference-style `--sort-by median` invocations or user reports requesting sorted whisker order. | Add option parsing and validation for `--sort-by median` requiring `--whisker`; invalid, missing, empty, or duplicate value exits 2; stable sort of whisker items by computed median in `src/hyperfart_plot.f90` `write_whisker_output` with an optional pure helper in `src/plot_stats.f90`; only opt-in whisker terminal, SVG, and HTML panel order changes; default `--whisker` bytes remain unchanged; no new dependency. | Add Fortran helper tests in `test/test_plot.f90` (ascending median order, stable equal-median ties, one-sample and all-equal cases) and a Python CLI group in `test/test_hyperfart_plot.py` (input order differs from median order; terminal, SVG, and HTML panel order; repeat determinism; default `--whisker` byte invariance without the option; missing, invalid, duplicate, and without-`--whisker` exit 2; help usage and option line). | `docs/usage.md` `hyperfart-plot` option and example; `docs/compatibility.md` `plot_whisker.py` row and 23-item divergence status; `README.md` plot example and shipped size; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` increment records; `bin/hyperfart-plot` size and sha256 references at `README.md:42-44`, `docs/compatibility.md:938`, `docs/measurement.md:157-159,9154-9158`, and `docs/hyperfine-parity-plan.md:9991-9995,10147-10148`. |
| 2 | Result `name` field handling (`queued`) | `scripts/plot_utils.py:46`, `plot_histogram.py:80`, `plot_whisker.py:43`, `plot_progression.py:81`, `plot_benchmark_comparison.py:51-57`, `advanced_statistics.py:49`, and `welch_ttest.py:31` use `result.get("name", result["command"])` for labels, legends, diagnostics, and comparison matching. | `src/plot_json.f90:239-250` parses `command` and ignores unknown fields including `name`; `src/hyperfart_plot.f90:762-763` prints command text; `src/hyperfart_plot.f90:344-368` compares raw `command`; `src/hyperfart_plot.f90:564-565` uses command text in comparison labels; `src/plot_render.f90:243-246,668-669` render command text. Tests: `test/test_plot.f90:67-146`; `test/test_hyperfart_plot.py:145` fixture supplies `name` and `1882,3645,4501` assert command text. Documented divergence: `docs/compatibility.md:939-947`. | A named export loses its display name in summary headings, chart labels, diagnostics, and comparison matching; task: use `hyperfine -n` or `hyperfart -n` names in a multi-command chart or comparison and see those names. Demand unmeasured; check: count named-export outputs or user reports about missing names. | Add optional `name` parse in `src/plot_json.f90` and a display-name helper used by `src/hyperfart_plot.f90` and `src/plot_render.f90`; changes default output for exports containing `name` and comparison matching from raw `command` to display names, so a dedicated compatibility decision and existing test byte updates are required; no new dependency. | Update `test/test_plot.f90` JSON parse tests for present and absent `name` and fallback to `command`; add Python CLI checks for terminal, SVG, and HTML labels, comparison matching and mismatch diagnostics by display name, default command-only exports byte-identical, repeat determinism, and help unchanged. | `docs/usage.md` Output and comparison validation; `docs/compatibility.md` shared name paragraph and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 3 | `--time-unit` (`second` or `millisecond`) display conversion for time metrics (`queued`, bounded conversion subpart) | `scripts/advanced_statistics.py:20-34`: `--time-unit` choices `second` and `millisecond`, default `second`; rejects non-`time_*` metrics with `parser.error` exit 2; `36-60` formats values to 3 decimals with a unit suffix and prints range lines. `plot_utils.py:17-28` supplies metric labels and units. | `src/hyperfart_plot.f90:252-253` rejects `--time-unit` as unknown; `src/hyperfart_plot.f90:746-815` prints summary fields and `src/hyperfart_plot.f90:836-843` formats with `ES24.16E3` in base units; `src/hyperfart_plot.f90:781-786` prints separate percentile fields. Tests: `test/test_plot.f90:1416-1552`; `test/test_hyperfart_plot.py:1882,1960-2338`. Documented divergence: `docs/compatibility.md:936`. | Time values print as base-unit scientific notation, so a 0.002 s sample is not shown as 2 ms; task: read a millisecond time summary with a `ms` suffix and 3-decimal values. Demand unmeasured; check: count requests for millisecond output or reports that scientific seconds are hard to read. | Bounded subpart: opt-in `--time-unit` (`second` or `millisecond`) converting displayed time fields for `time_*` metrics only; non-time metric exits 2; invalid, missing, empty, or duplicate value exits 2; terminal summary fields only, keeping chart and SVG/HTML bytes unchanged; 3-decimal/range-line formatting and 17-significant-digit notation remain accepted divergences unless a separate formatting option is defined; no new dependency. | Add Fortran formatting and conversion helper tests in `test/test_plot.f90`; add Python CLI checks for `second`, `millisecond`, default byte invariance without the option, non-time metric error exit 2, missing/invalid/duplicate value exit 2, chart/SVG/HTML byte invariance with the flag, repeat determinism, and help usage. | `docs/usage.md` Output and option/divergence list; `docs/compatibility.md` `advanced_statistics.py` row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 4 | `-w` short form for `--moving-average-width` (`queued`) | `scripts/plot_progression.py:38-44` registers `-w` and `--moving-average-width` with `type=int` and `metavar=num_runs`; default width is `max(1, num // 5)` at `67-71`. | `src/hyperfart_plot.f90:152-178` parses only `--moving-average-width` and equals form; `src/hyperfart_plot.f90:450-476` validates integer 1..10000; `src/hyperfart_plot.f90:252-253` rejects `-w` as unknown. Tests: `test/test_hyperfart_plot.py:2599,3080-3110`; moving-average unit tests `test/test_plot.f90:1125-1186`. Documented divergence: `docs/compatibility.md:933`. | A user copying a reference progression command with `-w 3` receives `error: unknown option '-w'`; task: run the same `-w 3` progression invocation as the reference script. Demand unmeasured; check: count `-w` invocations in reference examples or user reports. | Add `-w` as an alias for `--moving-average-width` with separate `-w N` and attached `-wN` forms consistent with argparse, reusing `parse_moving_average_width_value` validation; missing, invalid, out-of-range, duplicate, and without-`--progression` exit 2; opt-in only, default output unchanged, no new dependency. | Add Python CLI checks for `-w 3`, `-w3`, equality with long form bytes, repeat determinism, missing/invalid/out-of-range/duplicate errors exit 2, without `--progression` error, default bytes unchanged, and help usage; Fortran moving-average tests remain the math coverage. | `docs/usage.md` moving-average and option list; `docs/compatibility.md` progression row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 5 | `--min`/`--t-min` histogram range lower bound (`queued`) | `scripts/plot_histogram.py:53-59,86-90,106`: `--min` and `--t-min` are float options for display minimum, default data minimum, passed as `range=(value_min, value_max)`. | `src/plot_render.f90:95-138` always bins over command `[min, max]`; `src/hyperfart_plot.f90:252-253` rejects `--min` and `--t-min` as unknown. Tests: `test/test_plot.f90:974-1082`; `test/test_hyperfart_plot.py:2472`. Documented divergence: `docs/compatibility.md:931`. | A user cannot restrict histogram bins to a subrange to inspect clustered fast timings; task: run `hyperfart-plot --histogram --min 0 --max 0.05 results.json` and focus on that interval. Demand unmeasured; check: count histogram range requests or user reports. | Add opt-in `--min`/`--t-min` value parsing and validation; define finite numeric validation and interaction with `--max`/`--t-max`; apply the range to `compute_histogram` and terminal/SVG/HTML histogram output; define out-of-range sample handling and empty/all-equal range rules; default histogram bytes unchanged without the option; no new dependency. | Add `test/test_plot.f90` histogram tests for lower-bound clipping or exclusion, empty range, all-equal range, and count-sum rule; add `test/test_hyperfart_plot.py` checks for both option names, equals and separate forms, missing/invalid/duplicate exit 2, default byte invariance, terminal/SVG/HTML bytes, repeat determinism, and help. | `docs/usage.md` histogram binning and option list; `docs/compatibility.md` histogram row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 6 | `--max`/`--t-max` histogram range upper bound (`queued`) | `scripts/plot_histogram.py:60-66,91-95,106`: `--max` and `--t-max` are float options for display maximum, default data maximum, passed as `range=(value_min, value_max)`. | `src/plot_render.f90:95-138` bins over `[min, max]` only; `src/hyperfart_plot.f90:252-253` rejects `--max` and `--t-max` as unknown. Tests: `test/test_plot.f90:974-1082`; `test/test_hyperfart_plot.py:2472`. Documented divergence: `docs/compatibility.md:931`. | A user cannot cap a histogram upper bound to exclude rare slow outliers from the display; task: run `hyperfart-plot --histogram --max 0.05 results.json` and inspect the common range. Demand unmeasured; check: count histogram range requests or user reports. | Same bounded source path as rank 5 for the upper bound; define validation, `--min`/`--max` ordering, out-of-range handling, and terminal/SVG/HTML output; default bytes unchanged without the option; no new dependency. | Add `test/test_plot.f90` upper-bound and range tests; add `test/test_hyperfart_plot.py` checks for `--max`/`--t-max` forms, validation errors exit 2, default byte invariance, terminal/SVG/HTML bytes, repeat determinism, and help. | Same documentation and binary hash references as rank 5. |
| 7 | `--title` chart title (`queued`) | `scripts/plot_histogram.py:25,116-117`, `plot_whisker.py:29,63-64`, `plot_progression.py:36,76-77`, and `plot_benchmark_comparison.py:31,78-79` accept `--title` and call `plt.title(args.title)` when set. | `src/hyperfart_plot.f90:252-253` rejects `--title` as unknown; SVG titles are fixed strings at `src/plot_render.f90:216,385,630,807,948`; HTML `<title>` is generated at `src/plot_render.f90:1054-1080`. Tests check fixed titles: `test/test_hyperfart_plot.py:636-637,752-753,823-824,4638`; render unit tests `test/test_plot.f90:974-1082,1188-1289,1554-1715,1717-1904,2076-2329`. Documented divergence: `docs/compatibility.md:931-936`. | Saved charts cannot carry a user title; task: write `--svg whisker.svg --title "baseline vs candidate"` and have the title appear in the SVG and HTML title. Demand unmeasured; check: count requests for chart titles or user reports. | Add opt-in `--title TEXT` parsing and validation; propagate the escaped title to SVG `<title>` and HTML `<title>` for selected chart output; missing, empty, or duplicate value exits 2; terminal output and default SVG/HTML bytes remain unchanged without the option; no new dependency. | Add Fortran render tests in `test/test_plot.f90` for escaped title in SVG and HTML and deterministic title bytes; add `test/test_hyperfart_plot.py` checks for chart types, HTML, missing/empty/duplicate value errors exit 2, default bytes unchanged, repeat determinism, and help. | `docs/usage.md` chart options and divergences; `docs/compatibility.md` matrix rows and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 8 | `--log-count` histogram logarithmic count axis (`queued`) | `scripts/plot_histogram.py:67-71,119-122`: `--log-count` flag calls `plt.yscale("log")`; otherwise `plt.ylim(0, None)`. | `src/plot_render.f90:159-170,256-268` maps bin counts linearly to ASCII bar width and SVG bar height; `src/hyperfart_plot.f90:252-253` rejects `--log-count` as unknown. Tests: `test/test_plot.f90:974-1082`; `test/test_hyperfart_plot.py:2472,2801`. Documented divergence: `docs/compatibility.md:931`. | A high-count bin compresses smaller bins in a long-tail histogram; task: inspect a histogram with `--log-count` so low-count bins remain visible. Demand unmeasured; check: count `--log-count` invocations or user reports about histogram tail visibility. | Add opt-in `--log-count` flag; define one deterministic integer bar scaling rule for terminal and SVG (zero count empty, positive counts scaled monotonically from `log(count + 1)`), validation duplicate exits 2, default bytes unchanged without the flag, no new dependency. | Add `test/test_plot.f90` histogram unit tests for zero count, monotonic log scaling, and maximum count; add `test/test_hyperfart_plot.py` checks for terminal, SVG, and HTML output, duplicate error exit 2, default byte invariance, repeat determinism, and help. | `docs/usage.md` histogram output and divergences; `docs/compatibility.md` histogram row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 9 | `--log-x` parametrized logarithmic parameter axis (`queued`) | `scripts/plot_parametrized.py:31-33,110-111`: `--log-x` flag calls `plt.xscale("log")` on the parameter axis. | `src/plot_stats.f90:496-524` maps parameter values linearly; `src/plot_render.f90:891-933,960-1043` renders terminal and SVG parametrized x positions linearly; `src/hyperfart_plot.f90:252-253` rejects `--log-x` as unknown. Tests: `test/test_plot.f90:2076-2329`; `test/test_hyperfart_plot.py:3839,4168,4501`. Documented divergence: `docs/compatibility.md:935`. | Parameters spanning orders of magnitude cluster on a linear x axis; task: plot parameter values 1, 10, and 100 with `--parametrized --log-x`. Demand unmeasured; check: count parametrized log-axis requests or reports. | Add opt-in `--log-x` flag requiring `--parametrized`; validate duplicate or without-parametrized as exit 2, and reject non-positive parameter values as exit 1 data validation because log is undefined; change x mapping in `src/plot_stats.f90` and terminal/SVG/HTML only when set; default bytes unchanged; no new dependency. | Add `test/test_plot.f90` log x mapping and non-positive validation tests; add `test/test_hyperfart_plot.py` checks for terminal/SVG/HTML positions, invalid option interactions exit 2, non-positive data exit 1, default byte invariance, repeat determinism, and help. | `docs/usage.md` parametrized output and divergences; `docs/compatibility.md` parametrized row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 10 | `--log-y`/`--log-time` parametrized logarithmic metric axis (`queued`) | `scripts/plot_parametrized.py:34-40,105-108`: `--log-y` alias `--log-time` calls `plt.yscale("log")`; otherwise `plt.ylim(0, None)`. | `src/plot_stats.f90:526-540` maps mean and stddev linearly on y; `src/plot_render.f90:891-933,960-1043` renders linear y positions; `src/hyperfart_plot.f90:252-253` rejects `--log-y` and `--log-time` as unknown. Tests: `test/test_plot.f90:2076-2329`; `test/test_hyperfart_plot.py:3839,4168,4501`. Documented divergence: `docs/compatibility.md:935`. | Means and error bars covering orders of magnitude compress small values on a linear y axis; task: plot means 0.1, 1, and 10 with `--parametrized --log-y`. Demand unmeasured; check: count parametrized log-y requests or reports. | Add opt-in `--log-y`/`--log-time` flag requiring `--parametrized`; duplicate or without-parametrized exits 2; reject non-positive y bounds as exit 1 data validation because log is undefined; change y mapping in `src/plot_stats.f90` and terminal/SVG/HTML only when set; default bytes unchanged; no new dependency. | Add `test/test_plot.f90` log y mapping and non-positive validation tests; add `test/test_hyperfart_plot.py` checks for both option names, terminal/SVG/HTML positions, invalid interactions exit 2, non-positive data exit 1, default byte invariance, repeat determinism, and help. | `docs/usage.md` parametrized output and divergences; `docs/compatibility.md` parametrized row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 11 | `--labels` comma-separated histogram and whisker labels (`queued`) | `scripts/plot_histogram.py:26-28,77-80` and `plot_whisker.py:31-33,40-43`: `--labels` is a comma-separated label list; otherwise labels use `result.get("name", result["command"])`. | `src/plot_json.f90:239-250` ignores `name`; `src/hyperfart_plot.f90:762-763` prints command labels; `src/plot_render.f90:243-246,668-669` print command labels in histograms and whiskers; `src/hyperfart_plot.f90:252-253` rejects `--labels` as unknown. Tests: `test/test_plot.f90:974-1082,1554-1715`; `test/test_hyperfart_plot.py:2472,2653,2801,2962`. Documented divergence: `docs/compatibility.md:931-932`. | Users cannot supply short chart labels for histogram or whisker commands; task: label four long commands as `A,B,C,D` in terminal and SVG charts. Demand unmeasured; check: count `--labels` invocations or reports. | Add opt-in `--labels` comma-separated value; define validation (count matches result count; missing, empty, duplicate, and mismatch exit 2) and multi-file behavior (one list per input file or reject with multiple files); apply to histogram and whisker terminal/SVG/HTML labels only when set; default bytes unchanged; no new dependency. | Add `test/test_plot.f90` render label tests for histogram and whisker; add `test/test_hyperfart_plot.py` checks for terminal/SVG/HTML labels, count mismatch and missing/invalid/duplicate exit 2, default byte invariance, repeat determinism, and help. | `docs/usage.md` histogram and whisker output and divergences; `docs/compatibility.md` histogram and whisker rows and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 12 | `--benchmark-names` comparison file labels (`queued`) | `scripts/plot_benchmark_comparison.py:32-34,45-48,59-62`: `--benchmark-names` takes one name per input file, asserts the count matches files, and uses the names instead of `filename.stem`. | `src/hyperfart_plot.f90:553-585` stores input paths as comparison labels; `src/plot_render.f90:773-774,841-845` prints paths in terminal and SVG comparison output; `src/hyperfart_plot.f90:252-253` rejects `--benchmark-names` as unknown. Tests: `test/test_plot.f90:1717-1904`; `test/test_hyperfart_plot.py:3645,3646`. Documented divergence: `docs/compatibility.md:934`. | Comparison charts label files by long input paths, and a user cannot assign short group names; task: label two result files `baseline` and `candidate` in `--comparison`. Demand unmeasured; check: count `--benchmark-names` invocations or reports. | Add opt-in file labels; current CLI takes positional file arguments and has no multi-value option, so define repeated `--benchmark-names NAME` per file or a comma-separated value as the bounded form, with count-match validation exit 2; affects comparison terminal/SVG/HTML labels only when set; default path labels unchanged; no new dependency. | Add `test/test_plot.f90` comparison render label tests; add `test/test_hyperfart_plot.py` checks for names in terminal/SVG/HTML, count mismatch, missing, empty, and duplicate errors exit 2, default path labels unchanged, repeat determinism, and help. | `docs/usage.md` comparison output and divergences; `docs/compatibility.md` comparison row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 13 | `--titles` comma-separated parametrized file titles (`queued`, low priority) | `scripts/plot_parametrized.py:41-43,113-114`: `--titles` is a comma-separated title list passed to `plt.legend`. | `src/hyperfart_plot.f90:696-744` builds parametrized file entries from input paths; `src/plot_render.f90:948,960-1043` uses fixed title and path labels; `src/hyperfart_plot.f90:252-253` rejects `--titles` as unknown. Tests: `test/test_plot.f90:2076-2329`; `test/test_hyperfart_plot.py:3839,4168,4501`. Documented divergence: `docs/compatibility.md:935`. | Parametrized panels are labeled by input path with no custom series titles; task: label two parametrized files with short titles. Demand unmeasured; check: count `--titles` invocations or reports. | Add opt-in comma-separated titles mapped to files with count-match validation exit 2; overlaps `--benchmark-names` in purpose; affects parametrized terminal/SVG/HTML labels only when set; default bytes unchanged; no new dependency. | Add `test/test_plot.f90` parametrized render title tests; add `test/test_hyperfart_plot.py` checks for titles in terminal/SVG/HTML, count mismatch and missing/invalid/duplicate exit 2, default byte invariance, repeat determinism, and help. | `docs/usage.md` parametrized output and divergences; `docs/compatibility.md` parametrized row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |
| 14 | Fixed reference metric label and unit table with MiB and counter display scaling (`queued`, high compatibility risk) | `scripts/plot_utils.py:7-14,17-28,31-39,41-47,68-69`: fixed 10-entry metric table with labels, units, memory scale `1024**2`, unscaled counters, `--metric` choices from the table, and unavailable-metric diagnostics. | `src/plot_json.f90:205-310` accepts any metric name present with numeric value in every measurement; `src/hyperfart_plot.f90:760` prints raw metric name; `src/hyperfart_plot.f90:836-843` prints base-unit scientific notation; no label or MiB scaling. Tests: `test/test_plot.f90:67-146,336-388`; `test/test_hyperfart_plot.py:1882,1904`. Documented divergence: `docs/compatibility.md:930`. | Output uses raw metric names and base units, so memory values appear as large byte counts and labels differ from reference labels; task: read `memory_peak_resident` as `Peak resident memory` in MiB with counters unscaled. Demand unmeasured; check: count requests for reference labels/MiB or reports. | Adding a fixed table and scaling changes default output bytes for known metrics and restricts accepted metric names; requires a dedicated formatting decision or an explicit opt-in mode; source changes touch `src/plot_json.f90`, `src/hyperfart_plot.f90`, and `src/plot_render.f90`; no new dependency. | Add `test/test_plot.f90` table label, unit, MiB scaling, and unknown-metric tests; add `test/test_hyperfart_plot.py` checks for terminal/SVG/HTML labels and values, default byte decision, metric validation, repeat determinism, and help. | `docs/usage.md` Output and metric name sections; `docs/compatibility.md` `plot_utils.py` row and 23-item status; `README.md`; `docs/measurement.md` and `docs/hyperfine-parity-plan.md` records; plot binary size and sha256 references listed in rank 1. |

### Accepted divergences

These 9 items are accepted divergences without an immediate extension. GUI, raster
image, and matplotlib-only behaviors cannot be provided without a plotting
library under the current no-Python and no-runtime-dependency constraints;
deprecated, external-library validation, and superset behaviors have low value
or high compatibility risk relative to their scope.

| Item and decision | Reference behavior (pinned script lines) | Current behavior (source and test lines) | Linux user-facing question or cost | Boundedness | Test surface | Docs impact |
| --- | --- | --- | --- | --- | --- | --- |
| Matplotlib GUI `plt.show()` (`accept divergence`) | `scripts/plot_histogram.py:124-127`, `plot_whisker.py:69-72`, `plot_progression.py:88-91`, `plot_benchmark_comparison.py:84-87`, and `plot_parametrized.py:116-119` call `plt.show()` when no output file is given; PEP 723 headers declare matplotlib and pyqt6 (`plot_histogram.py:2-8`, `plot_whisker.py:2-7`). | `src/hyperfart_plot.f90:885-935` help and `src/hyperfart_plot.f90:506-538` file writers define terminal, SVG, and HTML output only; `src/plot_render.f90:182-201,300-358,546-592,765-785,891-933` render terminal charts; no GUI code or toolkit link. Tests: `test/test_hyperfart_plot.py:1860,2472,4638`; `test/test_runtime_dependencies.py` checks linked libraries. | A user cannot open an interactive window; task: inspect a chart in a desktop window from the reference script. Interactive display is unavailable on headless Linux and requires a GUI toolkit. Demand unmeasured; check: count interactive-window requests. | Accepted non-goal: implementing a GUI requires a new plotting or window-system dependency, which the current no-Python and no-runtime-dependency constraints forbid; terminal, SVG, and HTML cover headless use. | Existing CLI tests cover terminal, SVG, and HTML output and runtime dependencies; no GUI test surface exists without adding a dependency. | `docs/usage.md` final plot paragraph and `docs/compatibility.md:938` already record this divergence; a future scope change would update both, `README.md`, and records, without a current hash change. |
| Raster `-o`/`--output` images (`accept divergence`) | `scripts/plot_histogram.py:52,124-125` saves PNG or other image with `dpi=600`; `plot_whisker.py:34,69-70`, `plot_progression.py:37,88-89`, `plot_benchmark_comparison.py:35,84-85`, and `plot_parametrized.py:44,116-117` use `plt.savefig`. | `src/hyperfart_plot.f90:197-250` accepts only `--svg FILE` and `--html FILE`; `src/hyperfart_plot.f90:506-538` writes text SVG or HTML; `src/hyperfart_plot.f90:252-253` rejects `--output` as unknown. Tests: `test/test_hyperfart_plot.py:2801,4638`. | A user cannot write a PNG or other raster image; task: save a 600-dpi PNG for a document or slide. Demand unmeasured; check: count raster output requests. | Accepted non-goal: raster encoding requires a new graphics or image library dependency; current self-contained SVG and HTML are vector output written without dependencies. | Existing SVG/HTML tests cover byte determinism and structure; raster output has no dependency-free test surface. | `docs/usage.md` final plot paragraph and `docs/compatibility.md:931-938` record this divergence; any future raster scope change would update usage, compatibility, README, records, and plot hashes. |
| `--legend-location` (`accept divergence`) | `scripts/plot_histogram.py:30-48,108-113`: 12 legend locations, default `upper center`, passed to `plt.legend`. | `src/plot_render.f90:182-283` draws one stacked panel per command and `src/plot_render.f90:300-358` draws per-command terminal charts with no shared legend; `src/hyperfart_plot.f90:252-253` rejects `--legend-location` as unknown. Tests: `test/test_hyperfart_plot.py:2472,2801`. | A user cannot move a shared legend because the current charts do not overlay commands in one matplotlib axes; task: place a legend at `lower center` on an overlay histogram. Demand unmeasured; check: count legend-location requests. | Accepted non-goal: legend placement is a matplotlib overlay-layout feature; reproducing overlay geometry and legend boxes in ASCII and SVG is a chart redesign, not a bounded option. | Existing terminal/SVG panel tests cover labels and geometry; no legend-placement surface exists. | `docs/usage.md` final plot paragraph and `docs/compatibility.md:931` record this divergence; scope change would update usage, compatibility, README, records, and plot hashes. |
| `--type` histogram style (`accept divergence`) | `scripts/plot_histogram.py:49-51,98`: `--type` accepts matplotlib `histtype` values `bar`, `barstacked`, `step`, and `stepfilled`, default `bar`. | `src/plot_render.f90:182-201` draws ASCII `#` bars and `src/plot_render.f90:259-274` draws filled SVG `<rect>` bars; `src/hyperfart_plot.f90:252-253` rejects `--type` as unknown. Tests: `test/test_plot.f90:974-1082`; `test/test_hyperfart_plot.py:2472,2801`. | A user cannot select step or stacked histogram rendering; task: render a step histogram like the reference script. Demand unmeasured; check: count `--type` requests. | Accepted non-goal: the four styles map to matplotlib plotting semantics; defining equivalent terminal glyphs and SVG paths is a rendering redesign, not a bounded option. | Existing histogram tests cover default bar output; style variants would require new render tests only if implemented. | `docs/usage.md` final plot paragraph and `docs/compatibility.md:931` record this divergence; scope change would update usage, compatibility, README, records, and plot hashes. |
| Deprecated `--parameter-name` (`accept divergence`) | `scripts/plot_parametrized.py:25-30,49-53`: `--parameter-name` accepts a value, writes `warning: --parameter-name is deprecated; names are inferred from benchmark results` to stderr, and does not change parameter inference. | `src/hyperfart_plot.f90:666-694` validates exactly one inferred parameter and matching names; `src/hyperfart_plot.f90:252-253` rejects `--parameter-name` as unknown. Tests: `test/test_plot.f90:1906-2074`; `test/test_hyperfart_plot.py:3839,4501`. | A user copying the deprecated option receives an unknown-option error; task: run a legacy reference command with `--parameter-name p`. Demand unmeasured; check: count uses of the deprecated option. | Accepted divergence: the option has no functional effect beyond a deprecation warning, parameter inference already exists, and adding a warning-only shim encourages obsolete usage with little user value. | Existing parametrized tests cover inferred names and validation; a warning-shim test would be small if scope changed. | `docs/usage.md` final plot paragraph and `docs/compatibility.md:935` record this divergence; no current hash change. |
| Automatic histogram bins (`accept divergence`) | `scripts/plot_histogram.py:29,97`: `--bins` is a string, omitted value uses numpy `bins="auto"`, explicit value converted with `int`. | `src/hyperfart_plot.f90:74-75,184-195,427-448` defaults to 10 and requires integer 1..100; `src/plot_render.f90:81-138` bins with the fixed count; `src/hyperfart_plot.f90` rejects non-integer values. Tests: `test/test_plot.f90:974-1082`; `test/test_hyperfart_plot.py:2472,3023-3136`. | A user cannot request reference automatic bin selection; task: use `--bins auto` to let the library choose bin count. Demand unmeasured; check: count automatic-bin requests. | Accepted divergence: reference `auto` delegates to numpy/matplotlib bin estimators, an external-library algorithm; copying it changes default bin counts and default output bytes, while the current fixed default 10 is deterministic and documented. | Existing histogram tests cover fixed bin counts and bounds; automatic selection would need a defined algorithm and new unit/CLI tests if scope changed. | `docs/usage.md` final plot paragraph and `docs/compatibility.md:931` record this divergence; no current hash change. |
| Reference argparse diagnostics, schema strictness, and integer option bounds (`accept divergence`) | Reference scripts use argparse: `scripts/plot_utils.py:31-39,41-47,50-74` uses `parser.error` exit 2 for unknown metric, unavailable metric, empty results, and primary-metric mismatch; scripts accept permissive JSON and unrestricted integer options (`plot_histogram.py:29,97`; `plot_progression.py:39-44`). | `src/hyperfart_plot.f90:92-253,937-949` implements own CLI errors exit 2; `src/plot_json.f90:139-223` requires `schema_version` 2, metadata version, `primary_metric`, and non-empty results; document and metric failures exit 1 at `src/hyperfart_plot.f90:325-329`; bounds are `--bins` 1..100 and `--moving-average-width` 1..10000 at `src/hyperfart_plot.f90:427-476`. Tests: `test/test_plot.f90:148-301,1906-2074`; `test/test_hyperfart_plot.py:1853-1860,3023-3136,3196`. | Reference Python scripts accept exports with only `results` and unrestricted integer options, while `hyperfart-plot` rejects missing schema metadata exit 1 and rejects extreme integer bounds exit 2; task: feed a hand-written `{"results": ...}` JSON export or `--bins 1000`. Demand unmeasured; check: count inputs rejected by current validation or requests to relax bounds. | Accepted divergence: matching argparse wording and exit behavior ties diagnostics to Python argparse, while the strict schema and bounds are deliberate validation that protects memory and deterministic output; relaxing them changes exit codes and accepted inputs. | Existing JSON rejection, CLI error, and bounds tests cover current behavior; alternative validation would need new tests across `test_plot.f90` and `test_hyperfart_plot.py`. | `docs/usage.md` Supported JSON scope and Exit status, `docs/compatibility.md:930-938`, and records already document this divergence; no current hash change. |
| Welch significance verdict and two-benchmark-only mode (`accept divergence`) | `scripts/welch_ttest.py:22-34` requires exactly two benchmarks and at least two measurements per benchmark and exits 2 with `parser.error`; `40-55` calls scipy `ttest_ind`, prints `t` and `p` with 3 decimals, and prints a `p < 0.05` significance verdict. | `src/plot_stats.f90:318-465` computes two-sided Welch t, Welch-Satterthwaite df, and p with own incomplete beta; `src/hyperfart_plot.f90:746-815` prints `WelchT`, `WelchDf`, and `WelchP` for every command after the first against the first, with 17-significant-digit notation and no verdict. Tests: `test/test_plot.f90:390-792`; `test/test_hyperfart_plot.py:1882,1960`. | A user wanting a strict two-benchmark significance verdict does not get one; the current output is a superset with degrees of freedom and all-command comparisons. Task: read Welch `t` and `p` per command without a verdict line. Demand unmeasured; check: count verdict requests. | Accepted divergence: adding a verdict changes default output bytes and the two-benchmark restriction would remove current all-command comparisons; the current superset covers the statistical quantities and is deterministic without scipy. | Existing Welch unit, property, and CLI tests cover current math and output; a verdict mode would need new default-byte and test decisions. | `docs/usage.md` Output and statistics and `docs/compatibility.md:937` record this divergence; no current hash change. |
| Parametrized one-sample standard deviation null handling (`accept divergence`) | `scripts/plot_parametrized.py:93-100` passes `float("nan")` as `yerr` when summary `stddev` is null, then calls `plt.errorbar` at `100`. | `src/plot_stats.f90:118-139` computes summary stddev; `src/statistics.f90:155-173` returns 0.0 for one sample; `src/hyperfart_plot.f90:696-744` stores that stddev for parametrized points; `docs/usage.md` Parametrized data validation states 0.0 for one sample. Tests: `test/test_plot.f90:2290-2304`; `test/test_hyperfart_plot.py:3839,4168,4501`. | A one-sample parametrized result draws a zero-height errorbar instead of an undefined NaN errorbar; task: compare one-sample parameter results. Demand unmeasured; check: count single-sample parametrized inputs or reports. | Accepted divergence: NaN errorbar endpoints are undefined in terminal and SVG coordinate mapping and depend on matplotlib handling; current 0.0 is deterministic and documented, and representing missing stddev would need a new rendering rule. | Existing parametrized render and CLI tests cover one-sample 0.0 behavior and SVG caps at mean; a missing-stddev rule would need new tests. | `docs/usage.md` Parametrized data validation and `docs/compatibility.md:935` record this divergence; no current hash change. |

### Recommendation

The top candidate clears the first-extension bar, so the recommended first
extension increment is `--sort-by median` for `--whisker`. The candidate option
is `--sort-by` with value `median` and requires `--whisker`; missing, empty,
invalid, or duplicate values exit 2 with an `error:` diagnostic and usage line,
and `--sort-by` without `--whisker` exits 2. The behavior is a stable ascending
sort by each command's computed whisker median (equal medians keep input
order), applied to terminal ASCII whisker output and whisker SVG/HTML panel
order; comparison and parametrized sections are unchanged. Without the option,
`--whisker` terminal, SVG, and HTML bytes remain unchanged, so default output
is unchanged.

Files likely to change for that increment are `src/hyperfart_plot.f90`
(option parsing and validation, `write_whisker_output` ordering),
`src/plot_stats.f90` (optional pure stable median-order helper),
`test/test_plot.f90`, `test/test_hyperfart_plot.py`, `docs/usage.md`,
`docs/compatibility.md`, `README.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. Tests to add are Fortran unit checks for
median ordering, equal-median tie stability, one-sample and all-equal cases,
and Python CLI checks for terminal/SVG/HTML panel order, repeat determinism,
default `--whisker` byte invariance, missing/invalid/duplicate/without-`--whisker`
exit 2, and help usage/option text. Documentation to update is the option and
example in `docs/usage.md`, the `plot_whisker.py` row and 23-item status in
`docs/compatibility.md`, the plot example and shipped size in `README.md`, and
the increment records in `docs/measurement.md` and
`docs/hyperfine-parity-plan.md`.

Expected artifact effect: `bin/hyperfart-plot` bytes and sha256 change, so the
whole-shipped size and hash references at `README.md:42-44`,
`docs/compatibility.md:938`, `docs/measurement.md:157-159,9154-9158`, and
`docs/hyperfine-parity-plan.md:9991-9995,10147-10148` require update.
`bin/hyperfart` remains unchanged. Existing `bench/*.json` artifacts track
`bin/hyperfart` only and contain no `hyperfart-plot` hash reference; the
extension charter must re-verify whether any measurement refresh is required
before claiming no refresh. No new dependency, workflow, or gate is needed.

### Limits and falsifiers

- Demand is unmeasured. Every user-facing value rank is a hypothesis; the
  settling check is a count of reference-style invocations or user reports for
  the named task, and no frequency is claimed.
- Reference GUI, raster, and matplotlib styling claims are derived from the
  pinned script lines and PEP 723 dependency declarations; no reference Python
  script was executed in this increment, so rendered image appearance is not
  measured.
- Current behavior claims are derived from source and test reading. The
  acceptance commands in the parity plan were run after these documentation
  edits; no product binary or measurement artifact changed.
- A falsifier for the count claim is any duplicate, dropped, or merged entry in
  the 23-item tables; a falsifier for the recommendation is any candidate
  requirement that needs a new dependency, changes default output without an
  option, or lacks a clear test. A falsifier for a reference behavior cell is a
  pinned script line that contradicts the cited option syntax, default,
  validation, or effect.

## Phase 2 increment 2 record: hyperfart-plot `--sort-by median` for `--whisker`

This increment ran on branch `phase-2-increment-2-plot-whisker-sort-by-median`
from `main` at `4c4f72508f1d958362fe7fbb781e84ff07af37d0`. Changed files:
`src/hyperfart_plot.f90`, `src/plot_stats.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bin/**` tracked content,
`bench/**`, `STATE.md`, or `docs/FINDINGS.md` edit occurred. No branch was
deleted or merged.

Baseline verification before edits: `main` head
`4c4f72508f1d958362fe7fbb781e84ff07af37d0` with clean worktree; candidate
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; plot binary
`bin/hyperfart-plot` 212,760 bytes sha256
`e4dd7c80123c37cd05bf581618849571842af0dc8e2dd0f1e819de326bb89fed`; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`; accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`;
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`;
current-tree baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; repeat
artifacts scoreboard repeat 2 `d1a9d6b5...` 2,406,579 B, repeat 3 `96b34bcf...`
2,408,274 B, accuracy repeat 2 `f7c999ed...` 759,335 B, repeat 3 `95702d5c...`
760,542 B; `STATE.md` 407 bytes sha256
`80fa357e32846c1476df106a380bac8677b354a0c6845eed8d0799fa8370b392`; and
`docs/FINDINGS.md` sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.
The pinned reference `scripts/plot_whisker.py:30,49-53` uses
`--sort-by` with `choices=["median"]`, default none, and stable ascending
`summary[metric]["median"]` ordering; the charter ordering rule uses each
command's computed type-7 median, which the existing `compute_whisker` median
produces.

Pre-change failure evidence: the pre-change plot binary saved outside the
repository (`212,760` bytes sha256 `e4dd7c80...`) exited 2 on
`hyperfart-plot --whisker --sort-by median whisker.json` with
`error: unknown option '--sort-by'` and the pre-change usage line. Compiling a
`stable_median_order` caller against the pre-change `plot_stats_mod` exited 1
with `Error: Symbol 'stable_median_order' referenced at (1) not found in module
'plot_stats_mod'`. Running the new `test/test_hyperfart_plot.py` against the
pre-change binary exited 1 at the updated `--help` usage assertion.

Implementation: `src/plot_stats.f90` exports pure
`stable_median_order(medians, order)`, which initializes indices `1..N` and
insertion-sorts them ascending with strict `>` shifts so equal medians keep
input order. `src/hyperfart_plot.f90` accepts `--sort-by median` and
`--sort-by=median`, rejects duplicate, missing, empty, and non-`median` values
with exit 2 and a lowercase `error:` plus usage line, and rejects `--sort-by`
without `--whisker` with exit 2 after the existing chart-selector and input
validation so existing conflict rules stay in place. `write_whisker_output`
populates `command_whisker_t` items in stable ascending median order before
`render_svg_whisker`; `write_file_analysis` keeps summary, histogram, and
progression output in input order and, with `--sort-by median`, emits each
file's terminal whisker panels after those summaries and non-whisker charts in
stable ascending median order with the original input index in each
`Whisker for Command N` header. The default path without `--sort-by` is
unchanged and `src/plot_render.f90` was not modified.

Default byte invariance: for `whisker.json` with commands `whisker-1` through
`whisker-7` and medians `3, 3, 1.5, 5, 7, -4, 1`, the pre-change and post-change
bytes are identical: terminal `--whisker` output 4,863 bytes sha256
`7895b99840e8c3e997b9d344fa746b828b61874068c3bb40e2cf58754ab8a559`,
`--whisker --svg` 7,491 bytes sha256
`72529abf29955d41c0b9b6ca98b2cb516331f4da6e421624cd9d1f8382bd6c2e`, and
`--whisker --html` 7,601 bytes sha256
`51a9af0bcb0ece7e33ab6118f3cb94969d1d263206caf8a4e7782246dc8a2ccb`; terminal
stdout from the SVG and HTML runs also matched the default terminal bytes. The
Python CLI test pins the terminal size and normalized layout sha256 (3,779
normalized bytes, sha256
`966540c95bb524e5b18feba830d99899d2f598ae9f03c3015e3f80040ca576ac`, with
`ES24.16E3` scientific tokens replaced by `<FLOAT>` for host-independent layout
pinning) plus the exact SVG and HTML sizes and sha256 values. With `--sort-by
median`, the ordered whisker command indices are `6, 7, 3, 1, 2, 4, 5`; the tie
between `whisker-1` and `whisker-2` at median 3 keeps input order `1` before
`2`, and terminal summaries remain `1` through `7` in input order.

Tests added: `test/test_plot.f90` calls `test_median_order` for ascending order
`[3,1,2] -> 2,3,1`, equal-median ties `[2,1,2,1,3] -> 2,4,1,3,5`, single sample
`[7] -> 1`, and all-equal `[4,4,4] -> 1,2,3`; `test_plot` prints 835 `ok:`
lines and `passed: plot json, statistics, welch, and render tests`.
`test/test_hyperfart_plot.py` adds the new `ok:` groups for terminal, SVG, and
HTML panel order with equals form and repeat determinism; default pre-change
byte hashes; validation errors with no output file; and combined
`--histogram`/`--comparison` order invariance; the CLI test exits 0 in 0.19 s
with 34 `ok:` lines and `passed: hyperfart-plot cli tests`.

Build and gates: `make clean && make build` exited 0 in 5.19 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`; `make clean && make build && make
test` exited 0 in 75.59 s with zero matching warning or error lines and all
existing markers intact, including `passed: plot json, statistics, welch, and
render tests`, `passed: leak audit (11 cases)`, `ok: pty progress rendering,
phases, widths, and visibility`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 163 links, 139 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes.
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s with `ok:
automatic-unit report probes use stable sleep workloads`; `python3
test/test_python_imports.py` exited 0 in 0.13 s with `20 files, 213 imports: 206
stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with `8 files, 124 imports: 117 stdlib, 7 local`; and `git diff --check` exited
0 in 0.01 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 216,856 bytes sha256
`efd0de4221a8b6a3c5f0b97e51ea4a5398c575e562bdbd38a22f442a14abe99b`, 4,096
bytes above the 212,760-byte baseline. The whole shipped set is 615,272 bytes,
44.25% of the 1,390,536-byte reference (615,272 / 1,390,536 =
44.2473...%). `docs/compatibility.md` moves `--sort-by` out of the
`plot_whisker.py` divergence list into match/extension for stable ascending
type-7 median ordering with default none and validation requiring `--whisker`
and rejecting missing, empty, invalid, and duplicate values with exit 2;
`Matrix decisions` records 12 match/extension items and 22 deliberate
documented divergences; the historical phase 2 increment 1 ranking record stays
unchanged. `docs/usage.md` and `README.md` document the option, ordering,
validation, exit status, and example; `docs/FINDINGS.md` was not edited, with F3
deferred, F4 and F10 open, and F21 closed.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat artifacts;
`STATE.md` and `docs/FINDINGS.md` hashes are unchanged. The literal grep
command `grep -R -n -E
"hyperfart-plot|e4dd7c80|212760|212,760" bench/*.json` returns one line,
`bench/build-variants-linux-x86_64.json:30255`, where the measured value
`"time_wall_clock_median": "0.050521276000000004"` contains the digit
substring `212760`; no `bench/*.json` file contains `hyperfart-plot`, the old
plot hash `e4dd7c80`, or the old plot size reference. No measurement artifact
refresh is required or was performed. Expected CI change is test-run overhead
only with no workflow, Makefile, or dependency change; observed PR CI job time
is recorded in the PR report.

## Phase 2 increment 3 record: hyperfart-plot result `name` display handling

This increment ran on branch `phase-2-increment-3-plot-result-name` from `main`
at `8a93719ecb89acf7fbbfa69a2e296f88a707c33b` and changed `src/plot_json.f90`,
`src/hyperfart_plot.f90`, `test/test_plot.f90`, `test/test_hyperfart_plot.py`,
`README.md`, `docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`,
and `docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred, and no branch was deleted or merged. The
pinned reference scripts select labels and comparison matching names with
`result.get("name", result["command"])` (`scripts/plot_utils.py:46`,
`plot_histogram.py:80`, `plot_whisker.py:43`, `plot_progression.py:81`,
`plot_benchmark_comparison.py:51-57`, `advanced_statistics.py:49`,
`welch_ttest.py:31`).

Baseline verification before edits: `main` head
`8a93719ecb89acf7fbbfa69a2e296f88a707c33b` with a clean worktree; candidate
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; plot
binary `bin/hyperfart-plot` 216,856 bytes sha256
`efd0de4221a8b6a3c5f0b97e51ea4a5398c575e562bdbd38a22f442a14abe99b`; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and current-tree baseline
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; `STATE.md`
508 bytes sha256
`2df732797a40a9fb3533586c6bfdbc28af205fa36130f8163f275f5e7ad532f8`; and
`docs/FINDINGS.md` sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.

Implementation and behavior: `src/plot_json.f90` adds optional result fields
`has_name` and `name`, parses an optional string `name` member on each result,
rejects a number, boolean, null, object, or array `name` with
`result N field 'name' must be a string`, and exports pure
`result_display_name(result)`, which returns `name` when present and `command`
when absent. An empty string is preserved as the display name without trimming.
`src/hyperfart_plot.f90` uses `result_display_name` for terminal summary
headings, comparison validation and comparison command labels, parametrized
labels, and the existing `command` fields passed to histogram, progression,
whisker, comparison, and parametrized renderers; `src/plot_render.f90` is
unchanged. Comparison matching compares display names, so files with different
raw commands and equal display names match, while files with equal raw commands
and different display names exit 1 with `Error:`, empty stdout, and no chart
file. Terminal chart-only headers still print command indices only, and no CLI
option, help text, usage synopsis, `doc/` completion, or man page changed.

Pre-change fail evidence with the saved pre-change binary: a named fixture
printed `Command 1: sleep 0.1` and SVG `Command 1: sleep 0.1` instead of
`alpha task`; comparison of `named.json` and `named-b.json` (equal names
`alpha task`/`beta task`, different raw commands) exited 1 with
`Error: command list mismatch in 'named-b.json': command 1`; a numeric `name`
exited 0 and was ignored; a `result_display_name` caller failed to compile
against the old module with `Error: Symbol 'result_display_name' referenced at
(1) not found in module 'plot_json_mod'`; and the updated Python CLI test
exited 1 against the pre-change binary at `AssertionError: ('echo "café" \\ path',
'command-1')`.

Default invariance and post-change behavior: direct `cmp` against the pre-change
binary confirmed identical unnamed terminal (780 bytes sha256
`9dacbf7f57502ad36384ebd85d056f634ee1c84ee9315e9d34845eace077cd2f`), histogram
SVG (3,905 bytes sha256
`df488106af4261c654121532618f90963538a235324fbb8aa63a3763a74ba369`), and HTML
(4,017 bytes sha256
`21e3662aa1bc20ca7c5e428e4fcb40632fa69afc39a66ac156727d627d2306a4`) outputs;
`--help` bytes were also identical. The Python test pins a fixed unnamed fixture
(`default-invariance.json`) with those SVG and HTML hashes and terminal 791
bytes sha256 `34b74e453d182c5a2f8fc641e3e2e0a6856dd30c944d86f3f95a083bbab98726`.
Named output shows `alpha task` and `beta task` in terminal summary, histogram,
progression, whisker, comparison, and parametrized labels, while absent and
empty `name` values fall back to `command` and render as an empty display name;
a non-string `name` exits 1 with `Error: ...: result 1 field 'name' must be a
string`, empty stdout, and no SVG or HTML file; display names with XML and
control characters are escaped and control bytes are replaced by U+FFFD in SVG
and HTML; repeated named terminal, SVG, and HTML runs are byte-identical.

Gates and after-state: `make clean && make build && make test` exited 0 in 75 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact,
including `passed: plot json, statistics, welch, and render tests` (854 `ok:`
lines), `passed: leak audit (11 cases)`, the PTY progress markers, `passed:
install target checks`, `passed: hyperfart-plot cli tests` (39 `ok:` lines, 0.216
s standalone), the runtime dependency gate (2 binaries, 25 product source
files), the Python standard-library import gates (20 files, 213 imports: 206
stdlib, 7 local; `bench` 8 files, 124 imports: 117 stdlib, 7 local), and the
318-probe differential marker. `./bin/test_plot` exited 0 in 0.002 s with 854
`ok:` lines. `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in
0.051 s with 7 files, 163 links, 139 anchors and matching option and
man/completion counts. `python3 test/test_probe_definitions.py` exited 0 in
0.037 s; `python3 test/test_python_imports.py` exited 0 in 0.136 s;
`python3 test/test_python_imports.py bench` exited 0 in 0.077 s; `sh
test/test_install.sh ./bin/hyperfart` exited 0 in 0.035 s; and `git diff
--check` exited 0.

After the build `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` is 216,856 bytes sha256
`38aa3f581db4e7cb665044e7619b2a507c59f39aebc7e84935f317a96f5ebf00`; the plot
size is unchanged from the pre-change 216,856 bytes and the hash changed from
`efd0de42...`. The whole shipped set is 615,272 bytes, 44.25% of the
1,390,536-byte reference. `STATE.md` and `docs/FINDINGS.md` remain unchanged at
their baseline hashes, and all 24 `bench/*.json` hashes are unchanged. `grep -R
-n -E "hyperfart-plot|38aa3f58|efd0de42|216856|216,856" bench/*.json` returned
no matches (exit 1), so no measurement artifact refresh was required or
performed.

Compatibility and findings updates: `docs/compatibility.md` replaces the shared
result `name` divergence paragraph with the fallback display-name match and
extension statement, updates the histogram, whisker, progression, comparison,
parametrized, advanced-statistics, and Welch rows, records 13 match/extension
items and 21 deliberate documented divergences, and updates the current plot
hash; `docs/usage.md` documents the optional `name` field, fallback, heading and
chart-label use, comparison matching, and non-string exit 1 behavior, and removes
result `name` field handling from the deferred divergence sentence; `README.md`
updates the plot example, description, and current plot hash. The historical
phase 2 increment 1 ranking and phase 2 increment 2 records remain unchanged.
`STATE.md` and `docs/FINDINGS.md` were not edited; F3 remains deferred, F4 and
F10 remain open, and F21 remains closed. No workflow, Makefile, gate, job, or
dependency changed; expected CI duration change is small test-run overhead only
within the observed 108-150 s host variance, and the observed PR CI job duration
is recorded in the PR report.

## Phase 2 increment 4 record: hyperfart-plot `--time-unit` summary conversion

This increment ran on branch `phase-2-increment-4-plot-time-unit` from `main`
at `fca9ca36ead83e1e8cc57f2747aae28cb008c2d1` and changed
`src/hyperfart_plot.f90`, `src/plot_stats.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bin/**` tracked content,
`bench/**`, `STATE.md`, or `docs/FINDINGS.md` edit occurred, and no branch was
deleted or merged.

Reference behavior: pinned `/tmp/hf-ref-impl/scripts/advanced_statistics.py` at
`c5161524980522320c7d3425e714cc0965a869a5` lines 20-34 add
`--time-unit` with `choices=["second", "millisecond"]` and default `None`;
lines 36-60 select the metric, reject a selected metric that does not satisfy
`metric.startswith("time_")` with `parser.error` exit 2, keep seconds without
scaling, and convert milliseconds with unit `ms` and scale `0.001`, printing
3-decimal suffixes and range lines. `hyperfart-plot` implements the bounded
conversion subpart in its existing 17-significant-digit scientific notation
and keeps 3-decimal/range-line reference formatting as a documented divergence.

Baseline verification before edits: `main` head
`fca9ca36ead83e1e8cc57f2747aae28cb008c2d1` with a clean worktree; candidate
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; plot binary
`bin/hyperfart-plot` 216,856 bytes sha256
`38aa3f581db4e7cb665044e7619b2a507c59f39aebc7e84935f317a96f5ebf00`; shipped
set 615,272 bytes, 44.25% of the 1,390,536-byte reference; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`hyperfine 2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical
scoreboard `bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`; accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`;
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`;
current-tree baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; repeat
artifacts scoreboard repeat 2 `d1a9d6b5...` 2,406,579 B, repeat 3 `96b34bcf...`
2,408,274 B, accuracy repeat 2 `f7c999ed...` 759,335 B, repeat 3 `95702d5c...`
760,542 B; `STATE.md` 609 bytes sha256
`bcaad5ca33a4b3bca16150e86ca8c04541856def874a888a4746c33bfcfb0fe2`; and
`docs/FINDINGS.md` sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.

Implementation: `src/plot_stats.f90` exports pure
`is_time_metric(metric)` returning true when the length is at least 5 and
`metric(1:5) == 'time_'`, and pure
`convert_time_value(value, milliseconds)` returning the input value for seconds
and `value * 1000.0` for milliseconds. `src/hyperfart_plot.f90` parses
`--time-unit second|millisecond` in separate and equals forms, rejects missing,
empty, unsupported, case-mismatched, and duplicate values with exit 2, a
lowercase `error:` diagnostic, and the usage line, and after all input files
parse validates every file selected metric with `is_time_metric`, exiting 2
with a lowercase `error:` diagnostic and usage line, empty stdout, and no SVG
or HTML file written when a selected metric is not a `time_*` metric.
`write_file_analysis` formats `Mean`, `StdDev`, `Median`, `Min`, `Max`, valid
`Ci95Lower` and `Ci95Upper`, and optional `P_05`, `P_25`, `P_75`, `P_95`, and
`IQR` through `write_time_line` or `write_optional_time_line`, appending ` s`
or ` ms` only when `--time-unit` is set and preserving `N/A` without a suffix.
`Count`, `Outliers`, `WelchT`, `WelchDf`, `WelchP`, `CohensD`, headings, display
names, terminal charts, comparison and parametrized sections, and SVG and HTML
chart bytes use the unchanged paths and raw values. `print_help` and
`fail_cli` add `[--time-unit second|millisecond]` to the usage line, and help
adds the option line
`  --time-unit second|millisecond  convert time_* summary fields to seconds or milliseconds`.
`src/plot_render.f90` was not modified.

Pre-change failure evidence from the saved pre-change binary
`/tmp/hf-plot-inc4/hyperfart-plot-pre` (216,856 bytes sha256 `38aa3f58...`): it
exited 2 on `--time-unit millisecond time-unnamed.json` with
`error: unknown option '--time-unit'`; compiling updated `test/test_plot.f90`
against the pre-change `plot_stats_mod` exited 1 with `Error: Symbol
'is_time_metric' referenced at (1) not found in module 'plot_stats_mod'` and
the same error for `convert_time_value`; and updated
`test/test_hyperfart_plot.py` against the pre-change binary exited 1 at the
updated `--help` usage assertion. For `non-time.json`,
`--time-unit second non-time.json` exited 2 with empty stdout under both
binaries, with the old binary reporting `unknown option` and the new binary
reporting
`error: option '--time-unit' can only be used with a time_ metric; selected metric is 'memory_peak_resident'`.

Default invariance and behavior: direct `cmp` confirmed identical pre-change
and post-change default outputs for unnamed `time-unnamed.json` (terminal
1,090 bytes sha256
`ac1fa6d9b20d79d47e46e9a76d699ea71bffbfdbce3db6c29aa49f910b4c38b1`, SVG
4,301 bytes sha256
`05e9dffc702fd6cc39f80aeb807933089480053d20b3b16588e8d3a8feec33b3`, HTML
4,413 bytes sha256
`94e1bcf6e9fae266556ea5a5c0a662e6ec9f2ce7d30728ce1852db4993dc7dcb`) and
`non-time.json` (terminal 368 bytes sha256
`036d0b5a479514bb833598f25806e641a85a8a22d80762eee2dcc1a3b57e188e`, SVG
2,089 bytes sha256
`6fd7c980c962d8812c9d3cd770ceb18d0fa9d944844bee7eaf3b4d0abfcedae7`, HTML
2,206 bytes sha256
`808007b763ebd9eaf5bbdf4c28237ce5ba3551b5d4229c3db9aca33b6b3e8cd9`).
The committed Python CLI test pins those unnamed default terminal, SVG, and
HTML hashes for `time-unnamed.json` and keeps the existing unnamed
`default-invariance.json` pins. On `time-unnamed.json` with commands
`echo alpha` `[1,3]`, `echo beta` `[2,4]`, and `echo single` `[0.5]`,
`--time-unit second` prints `Mean: 2.0000000000000000E+000 s` and
`--time-unit millisecond` prints `Mean: 2.0000000000000000E+003 ms`, with scaled
suffixes on all summary time fields and optional percentiles, `Ci95Lower: N/A`
and `Ci95Upper: N/A` without suffix for the one-sample command, and unchanged
`Count`, `Outliers`, `WelchT`, `WelchDf`, `WelchP`, `CohensD`, headings, and
display names. With and without `--time-unit`, terminal histogram, progression,
whisker, comparison, and parametrized text outside time summary lines is
identical, SVG and HTML chart bytes for histogram, progression, whisker,
comparison, and parametrized output are byte-identical, both separate and
equals forms convert identically, second and millisecond runs repeat
byte-identically, multi-file `time_wall_clock` and `time_cpu` inputs convert
independently, and invalid, missing, empty, duplicate, and case-mismatched
values plus non-time selected metrics exit 2 with lowercase `error:` and usage
(with non-time SVG and HTML targets not created).

Tests and gates: `test/test_plot.f90` adds `test_time_unit_helpers` with 12
assertions covering `time_` prefix acceptance and short, empty, non-time, and
case-mismatched rejection plus seconds identity and millisecond 1000 scaling for
positive, zero, and negative values; `./bin/test_plot` exited 0 in 0.002 s with
866 `ok:` lines and `passed: plot json, statistics, welch, and render tests`.
`test/test_hyperfart_plot.py` updates the help usage and option assertions and
adds 7 `ok:` groups covering option forms, summary and percentile conversion,
N/A and non-time field invariance, invalid and non-time validation, multi-file
conversion, repeat determinism, default hashes, and chart, comparison,
parametrized, SVG, and HTML byte invariance; `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.255 s with 46
`ok:` lines and `passed: hyperfart-plot cli tests`. `make clean && make build &&
make test` exited 0 in 73 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all existing markers intact, including
`passed: plot json, statistics, welch, and render tests`, `passed: leak audit
(11 cases)`, `ok: pty progress rendering, phases, widths, and visibility`,
`passed: install target checks`, `passed: hyperfart-plot cli tests`, `passed:
runtime dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1)`, `passed: python standard-library import gate (20 files, 213
imports: 206 stdlib, 7 local)`, and the 318-probe differential marker. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.051 s with 7 files,
163 links, 139 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.038 s; `python3
test/test_python_imports.py` exited 0 in 0.136 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.072 s
with 8 files, 124 imports: 117 stdlib, 7 local; `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.036 s with `passed: install target checks`; and
`git diff --check` exited 0.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 225,048 bytes sha256
`21a0ad9dcb23001082e6217264c85b5ac60cb53ecdacdc68292d65b4381af7a3`, 8,192
bytes above the 216,856-byte baseline. The whole shipped set is 623,464 bytes,
44.84% of the 1,390,536-byte reference (623,464 / 1,390,536 =
44.8362358112...%). `docs/compatibility.md` updates the
`advanced_statistics.py` row and `Matrix decisions` to 14 match/extension items
with `--time-unit` conversion added and 21 deliberate documented divergences
with the remaining 3-decimal/range-line and 17-significant-digit scientific
notation formatting difference retained; the historical phase 2 increment 1
ranking and increment 2 and 3 records remain unchanged. `docs/usage.md` and
`README.md` document the option, scaling, suffixes, time-metric-only exit 2
rule, unchanged chart and chart-file bytes, examples, and current plot size and
hash. `STATE.md` and `docs/FINDINGS.md` were not edited; F3 remains deferred,
F4 and F10 remain open, and F21 remains closed.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts. `grep -R -n -E
"hyperfart-plot|38aa3f58|21a0ad9d|216856|216,856|225048|225,048" bench/*.json`
returned no matches (exit 1), so no measurement artifact refresh was required
or performed. This increment changes plot source, tests, and docs only with no
workflow, Makefile, gate, job, or dependency change; expected CI duration
change is small test-run overhead only within the observed 108-150 s host
variance for the single `test (ubuntu-latest)` job, and the observed PR CI job
duration is recorded in the PR report. Falsifiers: any default-output,
terminal-chart, comparison, parametrized, SVG, or HTML byte change without
`--time-unit`, any wrong scaling or suffix, any accepted invalid or non-time
invocation, or any help, usage, compatibility, or current-size drift would
refute the behavior and documentation claims; no such mismatch was observed.

## Phase 2 increment 5 record: hyperfart-plot `-w` short form for `--moving-average-width`

This increment ran on branch `phase-2-increment-5-plot-short-width` from `main`
at `7212191704f4c726429e09e8b08e9c03084232b7` and changed
`src/hyperfart_plot.f90`, `test/test_hyperfart_plot.py`, `README.md`,
`docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bin/**` tracked content,
`bench/**`, `STATE.md`, or `docs/FINDINGS.md` edit occurred, and no branch was
deleted or merged.

Reference behavior: pinned `/tmp/hf-ref-impl/scripts/plot_progression.py` at
`c5161524980522320c7d3425e714cc0965a869a5` lines 38-44 register
`-w`/`--moving-average-width` with `type=int` and `metavar="num_runs"`, and
lines 66-74 use `max(1, num // 5)` when absent and
`args.moving_average_width` otherwise. A standard-library `argparse` probe
accepts `-w 3`, `-w3`, and `-w=3` as integer `3` and exits 2 for non-integer,
empty, and missing values. `hyperfart-plot` reuses
`parse_moving_average_width_value` for the 1..10000 integer bounds, default
`max(1, N/5)`, and progression-only requirement across all short forms.

Baseline verification before edits: `main` head
`7212191704f4c726429e09e8b08e9c03084232b7` with clean worktree; candidate
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; plot binary
`bin/hyperfart-plot` 225,048 bytes sha256
`21a0ad9dcb23001082e6217264c85b5ac60cb53ecdacdc68292d65b4381af7a3`; shipped
set 623,464 bytes, 44.84% of the 1,390,536-byte reference; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`; accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`;
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`;
current-tree baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; repeat
artifacts scoreboard repeat 2 `d1a9d6b5...` 2,406,579 B, repeat 3 `96b34bcf...`
2,408,274 B, accuracy repeat 2 `f7c999ed...` 759,335 B, repeat 3 `95702d5c...`
760,542 B; `STATE.md` 710 bytes sha256
`3c12c436a8d7c116fb3ea21f7e87a648fbae2deb2a93967875bf77ba096e37e3`; and
`docs/FINDINGS.md` sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.

Implementation: `src/hyperfart_plot.f90` treats `-w` as the same separate-form
branch as `--moving-average-width`, keeps the long equals branch unchanged, and
adds an attached/equals branch for `len(arg) >= 3` and `arg(1:2) == '-w'` that
passes `arg(4:)` for `-w=N`, an empty token for `-w=`, and `arg(3:)` for `-wN`
to the existing `parse_moving_average_width_value`. Missing values, empty
values, non-integers, negatives, zero, values above 10000, duplicate forms
across `-w` and `--moving-average-width`, and use without `--progression` exit
2 with a lowercase `error:` diagnostic and the existing usage line.
`--progression --no-moving-average -w 3` still validates the width and
suppresses the curve. Help and `fail_cli` usage lines add `[-w N]` before
`[--moving-average-width N]`, and the option list adds a `-w N` line with the
same description as the preserved `--moving-average-width N` line. No renderer
change was needed and `src/plot_render.f90` was not modified.

Pre-change fail evidence: the saved pre-change binary
`/tmp/hf-plot-inc5/hyperfart-plot-pre` (225,048 bytes sha256 `21a0ad9d...`)
exited 2 on `--progression -w 3`, `--progression -w3`, and
`--progression -w=3` with `error: unknown option '-w'`, `error: unknown option
'-w3'`, and `error: unknown option '-w=3'` plus the pre-change usage line. The
updated `test/test_hyperfart_plot.py` exited 1 against that binary at the
updated `--help` usage assertion (`test/test_hyperfart_plot.py:1956`).

Default and long-form invariance: direct `cmp` against the pre-change binary
confirmed identical default progression output for `progression.json`
(terminal 4,701 bytes sha256
`c6571abf62f3e6da3e7f836bffc864bd27ebadc69e7a6d0dc99e86ea0ec07a8b`, SVG 4,133
bytes sha256
`230ca16e83c3ef738409b2b17f9fb916def3fafd6737b0d8fd5a92aada2780c9`, HTML 4,247
bytes sha256
`6ec0925dca634073c99ff599ea37270cb21b15f17023de5d2bf7c7c399451080`) and
identical long-form `--moving-average-width 3` output (terminal 4,701 bytes
sha256
`163cfd32df77654db3ac6d8733082eaa282d9dbb3caead041e98a9d673423176`, SVG 4,133
bytes sha256
`32c664a1c6081e182efa4a1ea9945614b9881569acffe7a2b4968a9100c5b9db`, HTML 4,247
bytes sha256
`b15b43a4a7152eaa7e134de29f564017ca05478b658866c9c5af24cea4314968`).

Post-change behavior: `-w 3`, `-w3`, and `-w=3` terminated progression output
matches `--moving-average-width 3` byte-for-byte, and their SVG and HTML files
match the long-form files byte-for-byte; repeated terminal, SVG, and HTML runs
are byte-identical. `--progression --no-moving-average -w 3` matches the long
form byte-for-byte and prints `moving_average_width=none`. Error cases for
missing value, empty `-w=`, non-integer separate and attached values, negative,
zero, `10001`, duplicate `-w`, mixed `-w` and `--moving-average-width`
duplicates, `-w` without `--progression` alone and with `--whisker` or
`--histogram`, and `--no-moving-average -w 0` all exited 2 with empty stdout,
a lowercase `error:` prefix, and the usage line.

Tests and gates: `test/test_hyperfart_plot.py` updates the help usage and
option assertions and adds four `ok:` groups covering alias equivalence,
repeat determinism, SVG and HTML equivalence, `--no-moving-average`
interaction, pinned default pre-change bytes, and validation errors; `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.28 s with 50
`ok:` lines and `passed: hyperfart-plot cli tests`. `./bin/test_plot` exited 0
in 0.00 s with 866 `ok:` lines and `passed: plot json, statistics, welch, and
render tests`. `make clean && make build && make test` exited 0 in 77.12 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all existing markers
intact, including `passed: leak audit (11 cases)`, `ok: pty progress rendering,
phases, widths, and visibility`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 163 links, 139 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes. `python3
test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.13 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.04 s; and `git diff --check` exited 0 in 0.01 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 225,048 bytes sha256
`8fec8a7592c7355e306f18216c023ae67b7e05e45a2b9f5bc85ef4f4c60a5bc9`, unchanged in
size from the 225,048-byte baseline with a changed hash from `21a0ad9d...`. The
whole shipped set is 623,464 bytes, 44.84% of the 1,390,536-byte reference
(623,464 / 1,390,536 = 44.8362358112...%). `docs/compatibility.md` moves the
`-w` short forms out of the `plot_progression.py` divergence list into
match/extension for `-w N`, `-wN`, and `-w=N` aliases with the same 1..10000
bounds, default `max(1, N/5)`, progression-only requirement, and unchanged
output, while keeping reference argparse diagnostics and integer bounds
recorded separately; `Matrix decisions` records 15 match/extension items and 20
deliberate documented divergences, and the phase 2 increment 1 ranking and
increment 2 through 4 records remain unchanged. `docs/usage.md` and `README.md`
document the aliases, validation, exit status, and example, and remove the
`-w` short form from the deferred divergence list. `docs/FINDINGS.md` was not
edited; F3 remains deferred, F4 and F10 remain open, and F21 remains closed.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 710 bytes sha256 `3c12c436...` and `docs/FINDINGS.md`
sha256 `f941f1fc...` are unchanged. The literal grep command `grep -R -n -E
"hyperfart-plot|21a0ad9d|8fec8a75|225048|225,048" bench/*.json` returned no
matches (exit 1), so no measurement artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is small
test-run overhead only within the observed 108-150 s host variance for the
single `test (ubuntu-latest)` job, which remains far below the 30-minute
timeout, and the observed PR CI job duration is recorded in the PR report.
Falsifiers: any non-identical `-w` alias terminal, SVG, or HTML byte, any
accepted invalid, duplicate, or progression-less alias, any change to default
or long-form output, or any help, usage, compatibility, or current-hash drift
would refute the behavior and documentation claims; no such mismatch was
observed.

## Phase 2 increment 6 record: hyperfart-plot `--min`/`--t-min` histogram lower bound

This increment ran on branch `phase-2-increment-6-plot-histogram-min` from
`main` at `2a258b27283d6c4d53fe75a3e84cdd9d3f69943a` and changed
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `src/plot_stats.f90`,
`test/test_plot.f90`, `test/test_hyperfart_plot.py`, `README.md`,
`docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bin/**` tracked content, `bench/**`,
`STATE.md`, or `docs/FINDINGS.md` edit occurred, and no branch was deleted or
merged.

Reference behavior: pinned `/tmp/hf-ref-impl/scripts/plot_histogram.py` at
`c5161524980522320c7d3425e714cc0965a869a5` lines 53-59 register `--min` and
`--t-min` as `float` options with destination `value_min`; lines 86-90 default
`value_min` to the data minimum when absent; and line 106 passes
`range=(value_min, value_max)` to `plt.hist`. `hyperfart-plot` implements the
bounded histogram lower-bound subpart: finite decimal validation, histogram
output requirement, per-command effective range `[lower, data_max]`,
out-of-range exclusion, and unchanged default bytes. `--max`/`--t-max` remains a
queued deliberate documented divergence.

Baseline verification before edits: `main` head
`2a258b27283d6c4d53fe75a3e84cdd9d3f69943a` with clean worktree; candidate
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; plot binary
`bin/hyperfart-plot` 225,048 bytes sha256
`8fec8a7592c7355e306f18216c023ae67b7e05e45a2b9f5bc85ef4f4c60a5bc9`; shipped
set 623,464 bytes, 44.84% of the 1,390,536-byte reference; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and current-tree baseline
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; repeat
artifacts scoreboard repeat 2 `d1a9d6b5...` 2,406,579 B, repeat 3 `96b34bcf...`
2,408,274 B, accuracy repeat 2 `f7c999ed...` 759,335 B, repeat 3 `95702d5c...`
760,542 B; `STATE.md` 811 bytes sha256
`a2142afb0c5ae7592b9eb66532a53ef7ca6b46d333e9eb6b6659c920772b5381`; and
`docs/FINDINGS.md` sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.

Implementation: `src/plot_stats.f90` exports pure
`histogram_lower_bound_valid(lower_bound, data_max)`, which requires both values
finite and `data_max > lower_bound`. `src/plot_render.f90` adds optional
`lower_bound` to `compute_histogram`. Without the optional argument, the
existing `[min, max]` path, counts, labels, and all-equal one-bin behavior are
unchanged. With the optional argument, bins span `[lower_bound, data_max]` with
equal width, samples strictly below `lower_bound` are excluded, samples at
`lower_bound` and `data_max` are included, `sample_count` remains the total input
count, empty lower bins remain with count 0, and all-equal data with
`lower_bound < data_max` produces the requested bin count with all samples in the
last bin. `src/hyperfart_plot.f90` parses `--min VALUE`, `--min=VALUE`,
`--t-min VALUE`, and `--t-min=VALUE`; validates finite decimal syntax with
optional sign, fraction, and exponent; rejects missing, empty, invalid, `nan`,
`inf`, `-inf`, overflowing non-finite, and duplicate forms including mixed
aliases with exit 2, a lowercase `error:` diagnostic, and usage; requires
`--histogram` or histogram `--svg`/`--html` output with none of `--progression`,
`--whisker`, `--comparison`, and `--parametrized`; and after parsing all input
files validates `lower < data maximum` for every command in every file before
any stdout or chart file write, exiting 2 with empty stdout and no chart file on
failure. The lower bound is passed to terminal histogram calls and
`write_histogram_output` for SVG/HTML histogram output; progression, whisker,
comparison, parametrized, and non-histogram chart output paths are unchanged.
`print_help` and `fail_cli` add `[--min VALUE]` to the usage line, and help adds
`  --min VALUE, --t-min VALUE  histogram lower bound; bins span [VALUE, data
maximum] and exclude samples below VALUE (default: data minimum)`.

Pre-change failure evidence with saved
`/tmp/hf-plot-inc6/hyperfart-plot-pre` (225,048 bytes sha256 `8fec8a75...`): the
old binary exited 2 on `--histogram --min 0 min-invariance.json` and
`--histogram --t-min 0 min-invariance.json` with `error: unknown option '--min'`
and `error: unknown option '--t-min'` plus the pre-change usage line. Compiling
updated `test/test_plot.f90` against the saved pre-change plot modules with
`gfortran -std=f2023 -Wall -Wextra -I src -Os -fcheck=all -I
/tmp/hf-plot-inc6/oldmod -I build-test/mod -c test/test_plot.f90` exited 1 with
`Symbol 'histogram_lower_bound_valid' referenced at (1) not found in module
'plot_stats_mod'` and `More actual than formal arguments in procedure call` for
the four-argument `compute_histogram` calls. Running the updated
`test/test_hyperfart_plot.py` against the pre-change binary exited 1 at the
updated `--help` usage assertion.

Default invariance: direct `cmp` against the pre-change binary confirmed
identical default histogram bytes for `min-invariance.json` commands `min-a`
`[-2, 0, 1, 2, 3, 4]`, `min-b` `[5, 5, 5, 5]`, and `min-c` `[-1, 0, 2, 4, 8]`:
terminal `--histogram` output 2,890 bytes sha256
`e3aa943cd0ce623714eb9d332400a88ec36f3f5caed5216bd44d54e0b35037b9`, histogram
SVG 4,310 bytes sha256
`68a6dd4eeffb43fa8074b66172cc0a048b347888ab1e314920009456a874e080`, and
histogram HTML 4,422 bytes sha256
`b8781d36b64461a6dcb491af6bb3a07afa0e923963dee7c85b961405a27262fc`; SVG and
HTML run terminal summaries were also identical (1,199 bytes sha256
`039f26463ebcab67b519349e74f7268dacc48591137619b415f2c999a8e718df`). The
Python CLI test pins the terminal, SVG, and HTML sizes and hashes.

Post-change behavior: `--min 0`, `--min=0`, `--t-min 0`, and `--t-min=0` with
`--histogram --bins 4` produced identical bytes. For lower 0 and bins 4, command
`min-a` produced counts `[1, 1, 1, 2]` summing to 5 in-range samples with
`samples=6`, labels from `[0.000000E+000, 1.000000E+000)` through
`[3.000000E+000, 4.000000E+000]`; `min-b` produced `[0, 0, 0, 4]` with
`samples=4`, showing empty lower bins and all-equal data binned over
`[0, 5]`; and `min-c` produced `[1, 1, 1, 1]` with `samples=5` and final label
`[6.000000E+000, 8.000000E+000]`. Lower 2 with bins 2 produced `min-a` counts
`[1, 2]` with samples 6 and excluded values below 2 included endpoints 2 and 4;
lower -6 with bins 5 kept all samples for commands whose minimum is above -6;
multi-file runs with `min-invariance.json` and `min-second.json` used each
command's own maximum (`min-d` maximum 10 over `[0, 10]`); progression sections
and comparison sections were byte-identical with and without `--min`; terminal,
SVG, and HTML histogram runs repeated byte-identically and the SVG/HTML fixtures
parsed as valid XML/HTML with the expected bars, labels, and counts. Validation
cases for missing, empty, invalid, `nan`, `inf`, `-inf`, overflow non-finite,
duplicate same and mixed aliases, `lower >= data_max` on the first, equal,
above, and later-file commands, without histogram output, with progression,
whisker, comparison, or parametrized selectors, and with conflicting selectors
all exited 2 with empty stdout, a lowercase `error:` diagnostic, usage line, and
no chart file.

Tests and gates: `./bin/test_plot` exited 0 in 0.00 s with 907 `ok:` lines and
`passed: plot json, statistics, welch, and render tests`;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.29 s
with 56 `ok:` lines and `passed: hyperfart-plot cli tests`. `make clean && make
build && make test` exited 0 in 76.39 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, `ok: pty progress rendering, phases, widths, and
visibility`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.06 s with 7 files, 164 links, 140 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.14 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.08 s
with 8 files, 124 imports: 117 stdlib, 7 local; `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.04 s; and `git diff --check` exited 0 in 0.007 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 225,048 bytes sha256
`407160afd0bb63900c67e570d231e6fcebf49c034976a280bae9431b5b32b3aa`, unchanged in
size from the 225,048-byte baseline with a changed hash from `8fec8a75...`. The
whole shipped set is 623,464 bytes, 44.84% of the 1,390,536-byte reference
(623,464 / 1,390,536 = 44.8362358112...%). `docs/compatibility.md` moves
`--min`/`--t-min` out of the `plot_histogram.py` deliberate divergence list into
match/extension with finite-value validation, histogram-output requirement,
effective `[lower, data_max]` range, out-of-range exclusion, and unchanged
default bytes; `Matrix decisions` records 16 match/extension items and 19
deliberate documented divergences, retaining `--max`/`--t-max`; the historical
phase 2 increment 1 ranking and increment 2 through 5 records remain unchanged.
`docs/usage.md`, `README.md`, and the current-tree record document the range,
validation, exclusion, examples, and current plot hash. `STATE.md` and
`docs/FINDINGS.md` were not edited; F3 remains deferred, F4 and F10 remain open,
and F21 remains closed.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` sha256 `a2142afb...` and `docs/FINDINGS.md` sha256
`f941f1fc...` are unchanged. The literal grep command `grep -R -n -E
"hyperfart-plot|8fec8a75|407160af|225048|225,048" bench/*.json` returned no
matches (exit 1), so no measurement artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is small
test-run overhead only, about 0-5 s within the observed 108-150 s host variance
for the single `test (ubuntu-latest)` job, which remains far below the
30-minute timeout, and the observed PR CI job duration is recorded in the PR
report. Falsifiers: any default histogram terminal, SVG, or HTML byte change,
any progression, whisker, comparison, parametrized, or non-histogram chart byte
change, any wrong range, exclusion, count, or label, any accepted invalid,
duplicate, non-finite, `lower >= data_max`, or histogram-less invocation, or
any help, usage, compatibility, current-hash, or artifact drift would refute
the behavior and documentation claims; no such mismatch was observed.

## Phase 2 increment 7 record: hyperfart-plot `--max`/`--t-max` histogram upper bound

This increment ran on branch `phase-2-increment-7-plot-histogram-max` from
`main` at `54118dda82cc09f33b7400f18f6453489923742b` and changed
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `src/plot_stats.f90`,
`test/test_plot.f90`, `test/test_hyperfart_plot.py`, `README.md`,
`docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bin/**` tracked content, `bench/**`,
`STATE.md`, or `docs/FINDINGS.md` edit occurred, and no branch was deleted or
merged.

Reference behavior: pinned `/tmp/hf-ref-impl/scripts/plot_histogram.py` at
`c5161524980522320c7d3425e714cc0965a869a5` lines 60-66 register `--max` and
`--t-max` as `float` options with destination `value_max`; lines 91-95 default
`value_max` to the data maximum when absent; and line 106 passes
`range=(value_min, value_max)` to `plt.hist`. `hyperfart-plot` implements the
bounded histogram upper-bound subpart and the combined `--min`/`--max` range,
completing the histogram display range.

Baseline verification before edits: `main` head
`54118dda82cc09f33b7400f18f6453489923742b` with clean worktree; candidate
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; plot binary
`bin/hyperfart-plot` 225,048 bytes sha256
`407160afd0bb63900c67e570d231e6fcebf49c034976a280bae9431b5b32b3aa`; shipped
set 623,464 bytes, 44.84% of the 1,390,536-byte reference; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and current-tree baseline
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; repeat
artifacts scoreboard repeat 2 `d1a9d6b5...` 2,406,579 B, repeat 3 `96b34bcf...`
2,408,274 B, accuracy repeat 2 `f7c999ed...` 759,335 B, repeat 3 `95702d5c...`
760,542 B; `STATE.md` 912 bytes sha256
`ae47f31a60f19c299a3869b5ab1a3449d8bb3e1b1542fed0109a618f8dafbbc1`; and
`docs/FINDINGS.md` sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.

Implementation: `src/plot_stats.f90` adds pure
`histogram_upper_bound_valid(upper_bound, data_min)`, which requires both values
finite and `data_min < upper_bound`, and pure
`histogram_range_valid(lower_bound, upper_bound)`, which requires both values
finite and `lower_bound < upper_bound`; `histogram_lower_bound_valid` is
unchanged. `src/plot_render.f90` adds optional `upper_bound` after optional
`lower_bound` to `compute_histogram`. Without either bound, the existing
`[min, max]` path, counts, labels, and all-equal one-bin behavior are unchanged.
With a bound, the effective range is `[lower_bound, upper_bound]` with each
omitted bound taken from the command's data minimum or maximum; it requires the
effective upper bound above the effective lower bound, excludes samples strictly
outside the inclusive endpoints, keeps `sample_count` as the total input count,
keeps empty bins with count 0, bins all-equal data with `upper > value` over
`[value, upper]` with the requested bin count and values at the lower endpoint in
the first bin, and returns `N` bins with all counts 0 when the combined range
contains no samples. `src/hyperfart_plot.f90` parses `--max VALUE`, `--max=VALUE`,
`--t-max VALUE`, and `--t-max=VALUE` through a shared finite-decimal bound
parser; rejects missing, empty, invalid, `nan`, `inf`, `-inf`, overflowing
non-finite, and duplicate same or mixed alias forms with exit 2, a lowercase
`error:` diagnostic, and usage; requires `--histogram` or histogram
`--svg`/`--html` output with none of `--progression`, `--whisker`,
`--comparison`, and `--parametrized`; and after parsing all input files validates
before any stdout or chart file write that `lower < upper` when both bounds are
set, `lower < data maximum` when only the lower bound is set (unchanged), and
`data minimum < upper` when only the upper bound is set, exiting 2 with empty
stdout and no chart file on failure. The bounds are passed to terminal histogram
calls and `write_histogram_output` for SVG/HTML histogram output; progression,
whisker, comparison, parametrized, and non-histogram chart output paths are
unchanged. `print_help` and `fail_cli` add `[--max VALUE]` to the usage line, and
help adds `  --max VALUE, --t-max VALUE  histogram upper bound; bins span [data
minimum, VALUE] and exclude samples above VALUE (default: data maximum)`.

Pre-change failure evidence with saved
`/tmp/hf-plot-inc7/hyperfart-plot-pre` (225,048 bytes sha256 `407160af...`): the
old binary exited 2 with empty stdout on `--histogram --max 1 invariance.json`
and `--histogram --t-max 1 invariance.json` with `error: unknown option '--max'`
and `error: unknown option '--t-max'` plus the pre-change usage line. Compiling
updated `test/test_plot.f90` against the saved pre-change plot modules with
`gfortran -std=f2023 -Wall -Wextra -I src -Os -fcheck=all -I
/tmp/hf-plot-inc7/oldmod -I build-test/mod -c test/test_plot.f90` exited 1 with
`Symbol 'histogram_upper_bound_valid' referenced at (1) not found in module
'plot_stats_mod'`, the same missing symbol for `histogram_range_valid`, and
`Keyword argument 'upper_bound' ... is not in the procedure` for the four
upper-bound calls. Running updated `test/test_hyperfart_plot.py` against the
pre-change binary exited 1 at the updated `--help` usage assertion.

Default and lower-bound invariance: direct `cmp` against the pre-change binary
confirmed identical default histogram bytes for `invariance.json` commands
`max-a` `[-2, 0, 1, 2, 3, 4]`, `max-b` `[5, 5, 5, 5]`, `max-c` `[-1, 0, 2, 4,
8]`, and `max-d` `[-3, 0, 5, 10]`: terminal `--histogram` output 4,028 bytes
sha256 `d708bd3d2d455444854e1451aa064c89f313eebdbd7f652525267bcb3d044866`,
histogram SVG 6,144 bytes sha256
`3b8aa41e6f0322da869d8b81f8d31165fb96a0988b885d081a662c1a3316069a`, and
histogram HTML 6,256 bytes sha256
`529ace670abf93bc3954976578964e3d86d16c0ca00e776e49b28320086705ab`. Direct
`cmp` also confirmed identical pre-change and post-change `--min 0 --bins 4`
output: terminal 3,037 bytes sha256
`1eb109d5d7018131dcdfd343a7568920c6b3d79c7685ab031f03b3d3b327f77c`, SVG
3,778 bytes sha256
`8969a699a8fb7553b7091bfa9b36248c2f91ce0e49150c590167681d09727416`, and HTML
3,890 bytes sha256
`d8683d97a6aa4a89b3af7a295bad6558460f7222ad9a5bd48df34593ff29bc5b`. The
Python CLI test pins those six sizes and hashes.

Post-change behavior: `--max 6`, `--max=6`, `--t-max 6`, and `--t-max=6` with
`--histogram --bins 4 invariance.json` produced identical bytes. Command `max-a`
produced counts `[1, 2, 2, 1]` with `samples=6` and labels from
`[-2.000000E+000, 0.000000E+000)` through `[4.000000E+000, 6.000000E+000]`;
all-equal `max-b` produced `[4, 0, 0, 0]` with `samples=4` over `[5, 6]` and
labels `[5.000000E+000, 5.250000E+000)` through
`[5.750000E+000, 6.000000E+000]`; `max-c` excluded 8 above the upper bound and
`max-d` excluded 10. Combined `--min`/`--max` forms (`--min 0 --max 4`,
`--min=0 --t-max=4`, `--t-min 0 --max=4`, `--min=0 --max=4`) with `--bins 4`
produced identical bytes; `max-a` produced counts `[1, 1, 1, 2]` with
`samples=6`, including endpoints 0 and 4 and excluding -2, with labels
`[0.000000E+000, 1.000000E+000)` through `[3.000000E+000, 4.000000E+000]`;
`max-b` outside `[0, 4]` produced `[0, 0, 0, 0]` with `samples=4`. Combined
bounds `[11, 20]` with `--bins 3` produced all-zero counts for every command
while retaining each total sample header, with labels
`[1.100000E+001, 1.400000E+001)` through `[1.700000E+001, 2.000000E+001]`.
Multi-file `--max 6 --bins 4 invariance.json max-second.json` used each command's
own data minimum; `max-e` `[-4, 0, 5, 12]` produced counts `[1, 1, 0, 1]` with
labels `[-4.000000E+000, -1.500000E+000)` through
`[3.500000E+000, 6.000000E+000]`. Progression, comparison, and parametrized
sections were byte-identical with and without `--max` or combined bounds;
terminal, SVG, and HTML upper and combined runs repeated byte-identically, and
the SVG and HTML fixtures parsed as valid XML/HTML with the expected bars,
labels, and counts. Validation cases for missing, empty, invalid, `nan`, `inf`,
`-inf`, overflow non-finite, duplicate same and mixed aliases, `upper <=
data_min` on the first, equal, below, later-file, SVG, and HTML commands, `--min
>= --max`, `--max` without histogram output, progression, whisker, comparison,
and parametrized selectors, their SVG variants, and conflicting selectors all
exited 2 with empty stdout, a lowercase `error:` diagnostic, usage line, and no
chart file.

Tests and gates: `./bin/test_plot` exited 0 in 0.00 s with 967 `ok:` lines and
`passed: plot json, statistics, welch, and render tests`;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.31 s
with 64 `ok:` lines and `passed: hyperfart-plot cli tests`. `make clean && make
build && make test` exited 0 in 73.61 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, `ok: pty progress rendering, phases, widths, and
visibility`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 164 links, 140 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 in 0.03 s; `python3
test/test_python_imports.py` exited 0 in 0.14 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.03 s; and `git diff --check` exited 0 in 0.00 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 225,048 bytes sha256
`3dec4e862f4c459cab2c010ebd5d05fb3f396d3062feb7c706c7963fa9c8dfa1`, unchanged in
size from the 225,048-byte baseline with a changed hash from `407160af...`. The
whole shipped set is 623,464 bytes, 44.84% of the 1,390,536-byte reference
(623,464 / 1,390,536 = 44.8362358112...%). `docs/compatibility.md` moves
`--max`/`--t-max` out of the `plot_histogram.py` deliberate divergence list into
match/extension with finite-value validation, histogram-output requirement,
effective upper and combined bounds, out-of-range exclusion, and unchanged
default bytes; `Matrix decisions` records 17 match/extension items and 18
deliberate documented divergences, removing `--max`/`--t-max` while keeping
automatic bins, `--title`, `--labels`, `--log-count`, `--benchmark-names`,
`--titles`, log axes, deprecated `--parameter-name`, the fixed metric table,
argparse diagnostics/cli-bounds, the Welch verdict, 3-decimal formatting, and
parametrized one-sample null handling unchanged; the ranking paragraph notes
phase 2 increment 7 completes the histogram display range; the historical phase
2 increment 1 ranking and increment 2 through 6 records remain unchanged.
`docs/usage.md`, `README.md`, and the current-tree record document the range,
validation, exclusion, examples, and current plot hash. `STATE.md` and
`docs/FINDINGS.md` were not edited; F3 remains deferred, F4 and F10 remain open,
and F21 remains closed.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 912 bytes sha256 `ae47f31a...` and `docs/FINDINGS.md`
sha256 `f941f1fc...` are unchanged. The literal grep command `grep -R -n -E
"hyperfart-plot|407160af|3dec4e86|225048|225,048" bench/*.json` returned no
matches (exit 1), so no measurement artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is small
test-run overhead only, about 0-5 s within the observed 108-150 s host variance
for the single `test (ubuntu-latest)` job, which remains far below the
30-minute timeout, and the observed PR CI job duration is recorded in the PR
report. Falsifiers: any default histogram terminal, SVG, or HTML byte change,
any existing `--min` lower-bound byte change, any progression, whisker,
comparison, parametrized, or non-histogram chart byte change, any wrong range,
exclusion, count, label, or all-equal behavior, any accepted invalid, duplicate,
non-finite, `upper <= data_min`, `min >= upper`, or histogram-less invocation,
or any help, usage, compatibility, current-hash, or artifact drift would refute
the behavior and documentation claims; no such mismatch was observed.

## Phase 2 increment 8 record: hyperfart-plot `--title` chart title

This increment ran on branch `phase-2-increment-8-plot-title` from `main` at
`e26f9c4f169f1e733b4647d55371bd5c1f90180b` and changed
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred, and no branch was deleted or merged.
Pinned `/tmp/hf-ref-impl/scripts` at
`c5161524980522320c7d3425e714cc0965a869a5` register `--title` in
`plot_histogram.py:25,116-117`, `plot_whisker.py:29,63-64`,
`plot_progression.py:36,76-77`, and `plot_benchmark_comparison.py:31,78-79`
and call `plt.title(args.title)` only when the value is truthy;
`plot_parametrized.py` has no `--title` option (its title-like option is
`--titles` at line 42). Reference argparse accepts `--title TEXT`,
`--title=TEXT`, an empty string with no title applied, and duplicate values
with the last winning; each script always renders a chart and has no terminal
title. This increment matches the reference title role for histogram,
progression, whisker, and comparison charts, with hyperfart's SVG `<title>` and
HTML `<title>` output form, stricter validation, and no terminal title recorded
as the match/extension decision in `docs/compatibility.md`.

Implementation: `src/plot_render.f90` adds an optional `title` argument after
the chart data to `render_svg_histogram`, `render_svg_progression`,
`render_svg_whisker`, and `render_svg_comparison`. When the argument is present,
the SVG `<title>` is exactly `xml_escape(title)` with no prefix; when absent,
all four fixed titles remain `hyperfart-plot histogram: <metric>`,
`hyperfart-plot progression: <metric>`, `hyperfart-plot whisker: <metric>`, and
`hyperfart-plot comparison: <metric>` with the same escaping as before.
`render_html_document` continues to escape its raw `title` argument, so the
HTML document `<title>` matches the escaped SVG `<title>` without
double-escaping and the inline SVG matches the corresponding `--svg` bytes
apart from XML declaration removal. `src/hyperfart_plot.f90` parses `--title
TEXT` and `--title=TEXT` verbatim without trimming, stores the value, rejects
missing, empty, and duplicate same or mixed forms with exit 2 and lowercase
`error:` plus the usage line before reading inputs or writing output, requires
`--svg` or `--html`, and rejects `--title` with `--parametrized` with or without
`--svg` or `--html`. It passes the raw title to SVG renderers (which escape
once) and to `render_html_document` (which escapes once) only for histogram
(including default chart), progression, whisker, and comparison output; default
SVG/HTML bytes, terminal summary and terminal chart output, and parametrized
output are unchanged. `print_help` and `fail_cli` add `[--title TEXT]` to the
usage line, and help adds `  --title TEXT   set the SVG and HTML chart title
(requires --svg or --html)`.

Baseline and pre-change evidence: before edits `main` was clean at
`e26f9c4f169f1e733b4647d55371bd5c1f90180b`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 225,048 bytes sha256
`3dec4e862f4c459cab2c010ebd5d05fb3f396d3062feb7c706c7963fa9c8dfa1`; shipped
set was 623,464 bytes, 44.84% of the 1,390,536-byte reference; reference
1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`264ac8d...`, accuracy `b696c5b...`, differential `a257e75...`, and current-tree
baseline `80be620...`; repeat artifacts scoreboard repeat 2 `d1a9d6b5...`
2,406,579 B, repeat 3 `96b34bcf...` 2,408,274 B, accuracy repeat 2 `f7c999ed...`
759,335 B, repeat 3 `95702d5c...` 760,542 B; `STATE.md` 1,013 bytes sha256
`8bc373c12fda254d0ad752fa70d916e5436397ff15d6e5c3cf71737164b70367` and
`docs/FINDINGS.md` sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`. The saved
pre-change binary `/tmp/hf-plot-inc8/hyperfart-plot-pre` (225,048 bytes sha256
`3dec4e862f4c459cab2c010ebd5d05fb3f396d3062feb7c706c7963fa9c8dfa1`) exited 2
with empty stdout on `--title "x" results.json` and `--title=x results.json`
with `error: unknown option '--title'` and
`error: unknown option '--title=x'`; `--svg out.svg --title x results.json`
also exited 2 with `error: unknown option '--title'` and created no file.
Compiling updated `test/test_plot.f90` against saved pre-change plot modules
exited 2 with `Error: More actual than formal arguments in procedure call` on
the added title renderer calls, and the updated `test/test_hyperfart_plot.py`
against the pre-change binary exited 1 at the updated `--help` usage assertion.

Default-byte invariance and title behavior: direct comparison against the saved
pre-change binary confirmed identical default terminal, SVG, and HTML bytes for
all five chart types with `equal=True` for each pair. For histogram
(`hyperfine.json`): terminal 3,030 bytes sha256 `eb0b3f8b...`, SVG 4,689 bytes
sha256 `409af0eb...`, HTML 4,801 bytes sha256 `023ed1e6...`. For progression
(`progression.json`): terminal 4,701 bytes sha256 `c6571abf...`, SVG 4,133
bytes sha256 `230ca16e...`, HTML 4,247 bytes sha256 `6ec0925d...`. For whisker
(`whisker.json`): terminal 4,863 bytes sha256 `7895b998...`, SVG 7,491 bytes
sha256 `72529abf...`, HTML 7,601 bytes sha256 `51a9af0b...`. For comparison
(`c1.json c2.json`): terminal 1,950 bytes sha256 `35131bc5...`, SVG 1,784 bytes
sha256 `7365a04d...`, HTML 1,897 bytes sha256 `db5fbda3...`. For parametrized
(`pa.json pb.json`): terminal 2,170 bytes sha256 `d4b352c4...`, SVG 2,726 bytes
sha256 `2cb36433...`, HTML 2,846 bytes sha256 `7cc405d3...`. The Python title
group pins the default SVG and HTML sizes and hashes and the terminal sizes and
hashes after replacing terminal floats with `<FLOAT>` by the existing regex
(histogram 2,482 bytes sha256 `d45ecba2...`, progression 4,172 bytes
`c066507f...`, whisker 3,779 bytes `966540c9...`, comparison 1,306 bytes
`03ab5f8f...`, parametrized 1,594 bytes `4ba3ab57...`), verifies `--title TEXT` and `--title=TEXT`
for histogram default `--svg`/`--html`, progression, whisker, and comparison,
checks the escaped title `a &amp; b &lt; c &gt; d &quot; e &apos; f` plus U+FFFD
replacement for a control byte, one `<title>` per SVG and two per HTML, XML
parsing, HTML inline SVG equality, byte-identical repeats, title SVG/HTML bytes
that differ from default only on the title line, and unchanged terminal summary
and terminal chart bytes. The Fortran `test_title_render` group checks the four
SVG renderers and `render_html_document` with and without a title, the same
escaping and control replacement, fixed-title equality when absent, single
`<title>` in SVG, and deterministic repeated bytes. Validation tests check
missing, empty separate, empty equals, duplicate separate, duplicate equals,
duplicate mixed values, `--title` without `--svg`/`--html`, `--title` with
`--parametrized --svg`, `--title` with `--parametrized --html`, and `--title`
with `--parametrized` terminal output all exit 2 with empty stdout, lowercase
`error:`, usage line, and no chart file.

Tests and gates: `./bin/test_plot` exited 0 in 0.00 s with 1,004 `ok:` lines
and `passed: plot json, statistics, welch, and render tests`; `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.35 s with 67
`ok:` lines and `passed: hyperfart-plot cli tests`. `make clean && make build &&
make test` exited 0 in 76.39 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, `ok: pty progress rendering, phases, widths, and
visibility`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 164 links, 140 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 in 0.03 s; `python3
test/test_python_imports.py` exited 0 in 0.15 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and
`git diff --check` exited 0 in 0.01 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 229,144 bytes sha256
`6753409d33e89ede1dc1157dada81d98b58c246ec2f2681c0b1a6d302cc5711c`, 4,096 bytes
above the 225,048-byte baseline and 12,288 bytes above the 216,856-byte Phase 2
increment 3 baseline. The whole shipped set is 627,560 bytes, 45.13% of the
1,390,536-byte reference (627,560 / 1,390,536 = 45.1307984834...%).
`docs/compatibility.md` adds `--title` to the `plot_histogram.py`,
`plot_whisker.py`, `plot_progression.py`, and `plot_benchmark_comparison.py`
current-behavior and match/extension columns with escaped SVG/HTML title text,
no fixed prefix, unchanged default and terminal bytes, and stricter validation
(missing, empty, duplicate, requiring `--svg` or `--html`, rejecting
parametrized); `plot_parametrized.py` stays without `--title`; `Matrix
decisions` records 18 match/extension items and 17 deliberate documented
divergences, removes `--title` from the divergence list, notes phase 2
increment 8 covers `--title`, and updates the current plot hash; the 9 accepted
non-goals are unchanged. `docs/usage.md`, `README.md`, and the current-tree
record document the title option, validation, escaping, examples, and current
plot hash.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 1,013 bytes sha256 `8bc373c1...` and `docs/FINDINGS.md`
sha256 `f941f1fc...` are unchanged. The literal grep command `grep -R -n -E
"hyperfart-plot|6753409d|3dec4e86|229144|229,144" bench/*.json` returned no
matches (exit 1), so no measurement artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is about
0-5 s from added Fortran and Python tests, within the observed 107-146 s host
variance for the single `test (ubuntu-latest)` job, which remains far below the
1,800 s timeout and the 1,440 s 80% threshold; the observed PR CI job duration
is recorded in the PR report. Falsifiers: any default terminal, SVG, or HTML
byte change in any of the five chart types, any change to terminal summary or
terminal chart bytes with `--title`, any fixed-title prefix left in an SVG or
HTML title, any double-escaping, any wrong escaped special character or control
replacement, any accepted missing, empty, duplicate, chart-less, or
parametrized `--title` invocation, any help, usage, compatibility, current-hash,
or artifact drift would refute the behavior and documentation claims; no such
mismatch was observed.

## Phase 2 increment 9 record: hyperfart-plot --log-count histogram logarithmic count axis

This increment ran on branch `phase-2-increment-9-plot-log-count` from `main`
at `f1fe7ce3dd1ad0bd07ef0eb6a2cfc8ca7464820f` and changed
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-8-plot-title` was deleted as housekeeping before creating the
increment branch; no remote branch was changed and no merge to `main` occurred.
Pinned `/tmp/hf-ref-impl/scripts/plot_histogram.py` at
`c5161524980522320c7d3425e714cc0965a869a5` registers `--log-count` with
`action="store_true"` and help `Use a logarithmic y-axis for the event count`
at lines 67-71, and calls `plt.yscale("log")` when `args.log_count` is true and
`plt.ylim(0, None)` otherwise at lines 119-122; `plot_whisker.py`,
`plot_progression.py`, `plot_benchmark_comparison.py`, and
`plot_parametrized.py` have no `--log-count`. The reference script does not
transform bin counts, does not reject duplicate flags, leaves zero-count bins at
count 0, and has no terminal rendering or shared cross-command axis. This
increment matches the opt-in histogram log-count role and records hyperfart's
deterministic integer `log(count + 1)` terminal and SVG/HTML bar scaling with
per-command maximum normalization, unchanged counts, range labels, headers,
geometry, and default bytes, and stricter validation (duplicate exits 2 and
histogram output is required) as the match/extension decision in
`docs/compatibility.md`; no matplotlib axis ticks or terminal marker are added.
`docs/compatibility.md` records 19 match/extension items and 16 deliberate
documented divergences, and the 9 accepted non-goals remain unchanged.

Implementation: `src/plot_render.f90` adds the pure public function
`histogram_log_bar(count, max_count, extent)`. It returns 0 when `count <= 0`,
`max_count <= 0`, or `extent <= 0`; for positive `count` and `max_count` it
computes
`int(floor(log(real(count + 1, real64)) / log(real(max_count + 1, real64)) * real(extent, real64)))`
with the intrinsic natural logarithm, clamped to `[1, extent]`. The maximum-count
bin maps to the full extent, every positive count maps to at least 1, larger
counts clamp to the extent, and the result is monotonic non-decreasing in count.
`render_terminal_histogram` takes an optional `log_count` argument with default
`.false.` and uses extent `histogram_bar_width` (40). `render_svg_histogram`
takes an optional `log_count` after the existing optional `title` argument and
forwards it to `append_svg_panel`, which uses extent `svg_plot_height` (100);
`y` is the baseline minus the height. When `log_count` is absent or false, the
existing linear formulas are unchanged byte for byte. `src/hyperfart_plot.f90`
parses only the flag form `--log-count`, rejects a duplicate with exit 2 and
`error: option '--log-count' specified more than once`, keeps `--log-count=1` on
the existing unknown-option exit 2 path, and validates histogram chart
eligibility with the same predicate as `--bins`, `--min`, and `--max` before
input files are read or output is written: `--histogram` terminal output, or
histogram `--svg`/`--html` output with none of `--progression`, `--whisker`,
`--comparison`, and `--parametrized`. Terminal and SVG/HTML histogram rendering
pass the flag for every command in every input file, and `write_histogram_output`
combines `--title` and `--log-count`. `print_help` and `fail_cli` add
`[--log-count]` and the option line
`  --log-count    scale histogram bars by log(count + 1)`.

Baseline and pre-change evidence: before edits `main` was clean at
`f1fe7ce3dd1ad0bd07ef0eb6a2cfc8ca7464820f`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 229,144 bytes sha256
`6753409d33e89ede1dc1157dada81d98b58c246ec2f2681c0b1a6d302cc5711c`; the shipped
set was 627,560 bytes, 45.13% of the 1,390,536-byte reference; canonical
artifacts were scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, and current-tree baseline `80be620...`; `STATE.md` was 306 bytes
sha256 `6b8d6deef0b004aca55d465f18e5de42c3e3d8bc5dce9c885cd12b7c92369559` and
`docs/FINDINGS.md` was 82,002 bytes sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`. The saved
pre-change binary `/tmp/hf-plot-inc9/hyperfart-plot-pre` exited 2 with empty
stdout on `--log-count` and `--log-count=1`, reporting
`error: unknown option '--log-count'` and
`error: unknown option '--log-count=1'` with the old usage line. Compiling the
updated `test/test_plot.f90` against saved pre-change plot modules exited 2
with `Error: Symbol 'histogram_log_bar' referenced at (1) not found in module
'plot_render_mod'` on the added import and calls, and the updated
`test/test_hyperfart_plot.py` against the pre-change binary exited 1 at the
updated `--help` synopsis assertion.

Default-byte invariance and log-count behavior: direct `cmp` against the saved
pre-change binary on a `log_a.json` fixture (15 samples at 0.0, 3 at 1.0, 1 at
2.0, command `log-a`) with `--bins 4 --max 4` confirmed identical default bytes
for terminal 659 bytes sha256
`6c2a2d5e1fc4dd3c22fc8abded54b8cd9f7b11253fbae8ab919570260afa15ea`, SVG 1,130
bytes sha256
`c14acf134a04b02ef1844c38ab29a53c32314d4eb48e4dbfe5aba78d0003b80c`, and HTML
1,242 bytes sha256
`429c5821e23cee76fd2399e9992a6d3ba6bd8b82f9ac00be00e37c280e05be39`; direct
comparison for a progression fixture confirmed identical terminal 1,971 bytes
sha256 `8fc5c22889c62e3f4dde111aaab5a4878def75ef1a1e4452e9e7cab9c8b75085` and
SVG 1,768 bytes sha256
`46270c894eed1f978adb7397ab82ee4e285847fda2d5309bd2c1b28d78e19af3`. The
existing pinned default hashes for all five chart types in
`test/test_hyperfart_plot.py` were not altered and still pass: histogram
normalized terminal 2,482 bytes `d45ecba2...`, SVG 4,689 bytes `409af0eb...`,
HTML 4,801 bytes `023ed1e6...`; progression 4,172 bytes `c066507f...`, 4,133
bytes `230ca16e...`, 4,247 bytes `6ec0925d...`; whisker 3,779 bytes
`966540c9...`, 7,491 bytes `72529abf...`, 7,601 bytes `51a9af0b...`; comparison
1,306 bytes `03ab5f8f...`, 1,784 bytes `7365a04d...`, 1,897 bytes `db5fbda3...`;
parametrized 1,594 bytes `4ba3ab57...`, 2,726 bytes `2cb36433...`, 2,846 bytes
`7cc405d3...`. With `--log-count --bins 4 --max 4`, the same `log_a` fixture has
bin counts 15, 3, 1, 0 and per-command max 15: terminal bar lengths are 40, 20,
10, 0 (`#` repeated 40, 20, 10, and an empty bar for count 0), and SVG bar
rectangles are `x=40 y=120 height=100`, `x=220 y=170 height=50`,
`x=400 y=195 height=25`, and `x=580 y=220 height=0` with widths 178. The second
fixture `log_b.json` (7 samples at 0.0, 3 at 1.0, 1 at 2.0) normalizes by its own
maximum 7 to terminal 40, 26, 13, 0 and SVG 100, 66, 33, 0. An all-zero range
from `--min 10 --max 20` gives zero bars and zero-height rectangles; all-equal
one-bin data gives 40 terminal characters and SVG height 100. Fortran
`test_histogram_log_count` checks `histogram_log_bar` zero count, zero max,
zero extent, fixed counts `0,1,3,15` with max 15 giving `0,10,20,40` and
`0,25,50,100`, full extent at maximum, clamping above maximum, monotonic order,
terminal and SVG unchanged headers/labels/geometry with only bar lengths and
`y`/`height` changed, absent-equals-false output, all-equal one-bin, and
all-zero range cases. The Python log-count group covers terminal, SVG, and HTML
output for one file, multiple files, and multi-command per-command maxima,
counts and range labels unchanged with `--bins`/`--min`/`--max`, HTML inline SVG
equality with `--svg`, byte-identical repeated runs, unchanged progression bytes
in `--histogram --progression --log-count` while histogram bars scale, escaped
`--title` with scaled bars, and validation errors (duplicate `--log-count`,
`--log-count=1`, and `--log-count` without histogram output including
progression, whisker, comparison, parametrized, and progression/parametrized
SVG or HTML) exiting 2 with empty stdout, lowercase `error:`, usage line, and no
chart file.

Tests and gates: `./bin/test_plot` exited 0 in 0.00 s with 1,086 `ok:` lines and
`passed: plot json, statistics, welch, and render tests`; `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.36 s with 69
`ok:` lines and `passed: hyperfart-plot cli tests`. `make clean && make build &&
make test` exited 0 in 75.49 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, `ok: pty progress rendering, phases, widths, and
visibility`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 164 links, 140 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 in 0.03 s; `python3
test/test_python_imports.py` exited 0 in 0.15 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and
`git diff --check` exited 0 in 0.00 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 229,144 bytes sha256
`bc8a4d31fbd7ef4e8b4ddfe043c990ba2d055790671b93f0d11eb1f97631049c`, with the
same 229,144-byte size as the 229,144-byte baseline and 12,288 bytes above the
216,856-byte Phase 2 increment 3 baseline. The whole shipped set is 627,560
bytes, 45.13% of the 1,390,536-byte reference (627,560 / 1,390,536 =
45.1307984834...%). `docs/compatibility.md` adds the `--log-count`
current-behavior and match/extension entries to the `plot_histogram.py` row with
the deterministic integer `log(count + 1)` scaling, per-command maximum
normalization, unchanged counts, labels, and default bytes, and stricter
validation, removes `--log-count` from that row's divergence list,
records 19 match/extension items and 16 deliberate documented divergences in
`Matrix decisions`, removes `--log-count` from the divergence list, notes phase
2 increment 9 covers `--log-count`, and updates the current plot hash; the 9
accepted non-goals are unchanged and `plot_parametrized.py` remains without
`--log-count`. `docs/usage.md`, `README.md`, and the current-tree record
document the option, integer scaling rule, validation, examples, and current
plot hash; `doc/hyperfart.1` and `doc/completions/*` stay unchanged.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 306 bytes sha256 `6b8d6dee...` and `docs/FINDINGS.md`
82,002 bytes sha256 `f941f1fc...` are unchanged, with F3 deferred, F4 and F10
open, and F21 closed. The literal grep command `grep -R -n -E
"hyperfart-plot|6753409d|bc8a4d31|229144|229,144" bench/*.json` returned no
matches (exit 1), so no measurement artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is about
0-5 s from added Fortran and Python tests, within the observed 127-146 s host
variance for the single `test (ubuntu-latest)` job, which remains far below the
1,800 s timeout and the 1,440 s 80% threshold; the observed PR CI job duration
is recorded in the PR report. Falsifiers: any default terminal, SVG, or HTML
byte change in any of the five chart types, any terminal or SVG/HTML histogram
bar length or height inconsistent with the integer `log(count + 1)` rule,
per-command maximum normalization replaced by a shared cross-command maximum,
zero-count bars given positive height, any change to histogram headers, range
labels, `count=` text, geometry, titles, colors, or XML structure under
`--log-count`, any non-histogram output change under `--log-count`, any
accepted duplicate `--log-count`, `--log-count=1`, or histogram-less
`--log-count` invocation, any change to `bin/hyperfart` or any `bench/*.json`
hash, any help, usage, compatibility, current-hash, or artifact drift would
refute the behavior and documentation claims; no such mismatch was observed.


## Phase 2 increment 10 record: hyperfart-plot --log-x parametrized logarithmic parameter axis

This increment ran on branch `phase-2-increment-10-plot-log-x` from `main` at
`54aab4cadd6a98aa398e7a045f18a01fad3a9839` and changed `src/plot_stats.f90`,
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-9-plot-log-count` was deleted as housekeeping before creating
the increment branch; no remote branch was changed and no merge to `main`
occurred. Pinned `/tmp/hf-ref-impl/scripts/plot_parametrized.py` at
`c5161524980522320c7d3425e714cc0965a869a5` registers `--log-x` with
`action="store_true"` and help `Use a logarithmic x (parameter) axis` at lines
31-33 and calls `plt.xscale("log")` when `args.log_x` is true at lines 110-111;
`--log-y`/`--log-time` are registered separately at lines 34-40 and applied at
lines 105-108, so both flags can be set together. The reference script performs
no non-positive parameter validation, rejects `--log-x=...` through argparse's
explicit-argument error, accepts a duplicate `--log-x` flag, and has no
terminal output because it always renders a matplotlib chart. The other five
plot scripts have no `--log-x`. This increment matches the opt-in parametrized
parameter log-axis flag role and records hyperfart's deterministic integer
SVG/HTML x mapping, unchanged terminal parametrized output, unchanged y
mapping, labels, title, geometry, and default bytes, and stricter validation
(requires `--parametrized`, duplicate rejected, `--log-x=...` unknown, and
non-positive parameters exit 1) as the match/extension decision in
`docs/compatibility.md`; `--log-y`/`--log-time` remain unimplemented.

Implementation: `src/plot_stats.f90` extends pure public
`parametrized_svg_x(value, minimum, maximum, left, width, log_x)` with optional
`log_x` defaulting to `.false.`. With `log_x=.true.` and finite positive
`value`, `minimum`, and `maximum`, when `maximum > minimum` it computes
`offset = int(floor((log(value) - log(minimum)) / (log(maximum) - log(minimum)) * real(width, real64)))`
with the intrinsic natural logarithm (the ratio is base-independent), clamps
`offset` to `[0, width]`, and returns `left + offset`. When `maximum <= minimum`
the existing midpoint `left + width / 2` remains. If any of `value`, `minimum`,
or `maximum` is non-positive or non-finite, or the log span is not positive, it
falls back to the existing linear clamped mapping without evaluating `log` of a
non-positive value. Absent or false preserves the existing linear formula byte
for byte. `src/plot_render.f90` adds optional `log_x` to `render_svg_parametrized`
and `append_svg_parametrized_panel` and passes it only to `parametrized_svg_x`;
the shared global `x_min`/`x_max`, y mapping, errorbar heights, cap half-width,
panel geometry, subtitle `x_min`/`x_max`, labels, title, colors, and XML
structure stay unchanged in the shared SVG bytes. `src/hyperfart_plot.f90`
parses only the exact `--log-x` flag, rejects a duplicate with exit 2 and
`error: option '--log-x' specified more than once`, keeps `--log-x=1` on the
unknown-option exit 2 path, requires `--parametrized` before input files are
read, and in `validate_parametrized` rejects any non-finite or non-positive
parameter in any result of any file with exit 1 and
`Error: result N in 'PATH' has non-positive parameter 'NAME' for --log-x`
before `build_parametrized`, chart writing, or stdout output. Terminal
parametrized rendering keeps its existing signature and bytes. Help and usage
add `[--log-x]` and
`  --log-x        use a logarithmic parameter x axis (requires --parametrized)`.

Baseline and pre-change evidence: before edits `main` was clean at
`54aab4cadd6a98aa398e7a045f18a01fad3a9839`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 229,144 bytes sha256
`bc8a4d31fbd7ef4e8b4ddfe043c990ba2d055790671b93f0d11eb1f97631049c`; the shipped
set was 627,560 bytes, 45.13% of the 1,390,536-byte reference; canonical
artifacts were scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, and current-tree baseline `80be620...`; `STATE.md` was 407 bytes
sha256 `ea64a5344e3a6ddb83186c42b092b92c0f51e8fe57c75abdba9a98b2f93654d8` and
`docs/FINDINGS.md` was 82,002 bytes sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`. The saved
pre-change binary `/tmp/hf-plot-inc10/hyperfart-plot-pre` exited 2 with empty
stdout on `--parametrized --log-x pa.json`, reporting
`error: unknown option '--log-x'` with the old usage line. Compiling updated
`test/test_plot.f90` against saved pre-change `plot_stats_mod` and
`plot_render_mod` modules exited 1 with the first errors
`Error: More actual than formal arguments in procedure call at (1)` on the
added `parametrized_svg_x(..., log_x)` calls at lines 2952, 2955, and 2958.
Running updated `test/test_hyperfart_plot.py` against the pre-change binary
exited 1 at the updated `--help` synopsis assertion in `main`.

Default-byte invariance and log-x behavior: direct `cmp` against the saved
pre-change binary on the two-file parametrized fixture `pa.json`/`pb.json`
(`p=1,10` and `p=10,100`, means 10,20,30,40 with stddev 1,2,3,4) confirmed
identical default bytes for terminal 2,178 bytes sha256
`d999e548f34659e2bc28894e014ce3709a123897ec7758f4477f4b7101a83de2`, SVG 2,730
bytes sha256
`7c60f2f553ff34973102becb39b421e2c69c610a30da10f2223f45abb7f943cc`, and HTML
2,850 bytes sha256
`f657dcffa8f1a82ed01b053ff68e8f38f04e785dde5e78d7a7e20986f48af490`. The
existing pinned default hashes for all five chart types in
`test/test_hyperfart_plot.py` were not altered and still pass: histogram
normalized terminal 2,482 bytes `d45ecba2...`, SVG 4,689 bytes `409af0eb...`,
HTML 4,801 bytes `023ed1e6...`; progression 4,172 bytes `c066507f...`, 4,133
bytes `230ca16e...`, 4,247 bytes `6ec0925d...`; whisker 3,779 bytes
`966540c9...`, 7,491 bytes `72529abf...`, 7,601 bytes `51a9af0b...`; comparison
1,306 bytes `03ab5f8f...`, 1,784 bytes `7365a04d...`, 1,897 bytes `db5fbda3...`;
parametrized normalized terminal 1,594 bytes `4ba3ab57...`, SVG 2,726 bytes
`2cb36433...`, HTML 2,846 bytes `7cc405d3...`. With `--parametrized --log-x`
the terminal stdout matched the default stdout byte for byte (same 2,178 bytes
and hash). The log-x SVG maps the shared global `x_min=1`/`x_max=100` points
`p=1`, `10`, `10`, `100` to circle `cx` values `40`, `400`, `400`, `760`;
error bars are `x1=40 y1=220 x2=40 y2=215`, `x1=400 y1=195 x2=400 y2=183`,
`x1=400 y1=389 x2=400 y2=372`, and `x1=760 y1=363 x2=760 y2=340`, with caps
clamped at the edges (`40`-`45` and `755`-`760`) or centered at `395`-`405`.
The y coordinates, cap y coordinates, subtitle, labels, title, geometry, and
element counts match the linear SVG. HTML with `--log-x` matched the `--svg`
log-x bytes apart from the XML declaration removal through `check_html_file`,
and repeated runs produced byte-identical SVG and HTML files. Without
`--log-x`, a fixture with parameters `-2` and `0` exited 0 and mapped to circle
`cx` `40` and `760` with the linear formula; with `--parametrized --log-x
--svg` the same fixture exited 1 with `Error: result 1 in 'np.json' has
non-positive parameter 'p' for --log-x`, empty stdout, and no SVG file.
Duplicate `--log-x` exited 2 with
`error: option '--log-x' specified more than once`; `--log-x=1` exited 2 with
`error: unknown option '--log-x=1'`; `--log-x` without `--parametrized` exited
2 with `error: option '--log-x' requires '--parametrized'`; the Python group
also checks a zero value in a later result and a negative value in a second
file with `--svg`/`--html`, and `--log-x` without `--parametrized` alone and
with `--histogram`, `--svg`, `--html`, `--whisker`, `--progression`, and
`--comparison`. Fortran `test_parametrized_log_x` checks `1 -> 40`, `10 -> 400`,
`100 -> 760`, equal positive bounds midpoint `400`, monotonicity, defensive
non-positive fallbacks, absent-equals-false linear output, unchanged terminal
output, and SVG element counts, subtitle, labels, y coordinates, caps, and
determinism with only x coordinates changed. The Python log-x group checks one
file with parameters 1, 10, 100 and two files sharing the global scale, SVG and
HTML circle/errorbar/cap x coordinates, unchanged y coordinates, labels,
subtitle, title, geometry, and element counts, HTML inline SVG equality with
`--svg`, repeat byte identity, terminal byte identity with and without
`--log-x`, default parametrized terminal/SVG/HTML pinned hashes, non-positive
linear acceptance without `--log-x`, and all exit 2 and exit 1 validation
cases.

Tests and gates: `./bin/test_plot` exited 0 in 0.00 s with 1,226 `ok:` lines and
`passed: plot json, statistics, welch, and render tests`; `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.38 s with 71
`ok:` lines and `passed: hyperfart-plot cli tests`. `make clean && make build &&
make test` exited 0 in 75.13 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, `ok: pty progress rendering, phases, widths, and
visibility`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 164 links, 140 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.16 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.08 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.03 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and
`git diff --check` exited 0 in 0.01 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 233,240 bytes sha256
`6ccb868f813cd388a3c7d1ab9c39d75575fe5713e6583e1642a93528f9b91056`, 4,096
bytes above the 229,144-byte Phase 2 increment 9 baseline and 16,384 bytes
above the 216,856-byte Phase 2 increment 3 baseline. The whole shipped set is
631,656 bytes, 45.43% of the 1,390,536-byte reference (631,656 / 1,390,536 =
45.4253611556...%). `docs/compatibility.md` adds `--log-x` to the
`plot_parametrized.py` current-behavior and match/extension entries, removes
`--log-x` from that row's divergence list, records 20 match/extension items and
15 deliberate documented divergences in `Matrix decisions`, removes `--log-x`
from the divergence list, notes phase 2 increment 10 covers `--log-x`, and
updates the current plot hash; the 9 accepted non-goals are unchanged and
`--log-y`/`--log-time` remain divergences. `docs/usage.md`, `README.md`, and the
current-tree record document the option, deterministic log mapping, validation,
examples, and current plot hash; `doc/hyperfart.1` and `doc/completions/*` stay
unchanged.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 407 bytes sha256 `ea64a534...` and `docs/FINDINGS.md`
82,002 bytes sha256 `f941f1fc...` are unchanged, with F3 deferred, F4 and F10
open, and F21 closed. The literal grep command `grep -R -n -E
"hyperfart-plot|bc8a4d31|6ccb868f|229144|229,144|233240|233,240" bench/*.json`
returned no matches (exit 1), so no measurement artifact refresh was required
or performed. This increment changes plot source, tests, and docs only with no
workflow, Makefile, gate, job, or dependency change; expected CI duration change
is about 0-5 s from added Fortran and Python tests, within the observed 113-146
s host variance for the single `test (ubuntu-latest)` job, which remains far
below the 1,800 s timeout and the 1,440 s 80% threshold; the observed PR CI job
duration is recorded in the PR report. Falsifiers: any default terminal, SVG,
or HTML byte change when `--log-x` is absent, any terminal or non-parametrized
chart change under `--log-x`, any circle or errorbar or cap x coordinate
inconsistent with
`40 + clamp(floor((log(p) - log(x_min)) / (log(x_max) - log(x_min)) * 720), 0, 720)`,
any change to y coordinates, cap y coordinates, subtitle, labels, title,
geometry, colors, or XML structure under `--log-x`, any HTML inline SVG
difference from `--svg`, any accepted duplicate `--log-x`, `--log-x=1`, or
`--log-x` without `--parametrized`, any accepted zero or negative parameter
with `--log-x`, any rejected zero or negative parameter without `--log-x`, any
accepted `--log-y` or `--log-time`, any change to `bin/hyperfart` or any
`bench/*.json` hash, or any help, usage, compatibility, current-hash, or
artifact drift would refute the behavior and documentation claims; no such
mismatch was observed.


## Phase 2 increment 11 record: hyperfart-plot --log-y/--log-time parametrized logarithmic metric axis

This increment ran on branch `phase-2-increment-11-plot-log-y` from `main` at
`0e452d164c459bb3fcc6cc973d83cd69eca0fbc8` and changed `src/plot_stats.f90`,
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-10-plot-log-x` was deleted as housekeeping before creating
the increment branch; no remote branch or remote-tracking ref was changed and
no merge to `main` occurred. Pinned `/tmp/hf-ref-impl/scripts/plot_parametrized.py`
at `c5161524980522320c7d3425e714cc0965a869a5` registers `--log-y` and
`--log-time` in one `add_argument` call with `dest="log_y"`,
`action="store_true"`, and help `Use a logarithmic metric y axis` at lines
34-40, so the two spellings are aliases for one boolean; lines 105-108 call
`plt.yscale("log")` when `args.log_y` is true and `plt.ylim(0, None)` otherwise.
`--log-x` is registered separately at lines 31-33 and applied separately at
lines 110-111, so both axes can be logarithms together. The reference passes
`yerr=stddevs` at line 100, does not validate zero or negative y values,
accepts duplicate or alias-spelled flags through argparse, rejects
`--log-y=...` and `--log-time=...` through argparse's explicit-argument error,
and has no terminal output; the other five plot scripts have no
`--log-y`/`--log-time`. This increment matches the opt-in parametrized
logarithmic metric y-axis flag role for both aliases in one state and records
hyperfart's deterministic integer terminal/SVG/HTML y mapping, shared global
`y_min`/`y_max`, unchanged x mapping, subtitle, labels, title, geometry,
metric label/unit handling, and default bytes, and stricter validation
(duplicate or mixed aliases exit 2, `--log-y=...`/`--log-time=...` unknown,
either alias requires `--parametrized`, and non-positive or non-finite
errorbar bounds `mean - stddev` and `mean + stddev` exit 1) as the
match/extension decision in `docs/compatibility.md`; `--log-y`/`--log-time`
moves from the deliberate divergence list to match/extension.

Implementation: `src/plot_stats.f90` extends pure public
`parametrized_terminal_column(value, minimum, maximum, log_y)` and
`parametrized_svg_y(value, minimum, maximum, baseline, log_y)` with optional
`log_y` defaulting to `.false.`. With `log_y=.true.` and finite positive
`value`, `minimum`, and `maximum`, when `maximum > minimum`, the terminal
formula is
`int(floor((log(value) - log(minimum)) / (log(maximum) - log(minimum)) * 31.0_real64))`
clamped to `[0, 31]` and the SVG formula is
`offset = int(floor((log(value) - log(minimum)) / (log(maximum) - log(minimum)) * 100.0_real64))`
clamped to `[0, 100]` with `y = baseline - offset`, using the natural-log
intrinsic (the ratio is base-independent). Equal or reversed bounds keep the
existing terminal column 0 and SVG midpoint `baseline - 50`. If `value`,
`minimum`, or `maximum` is non-positive or non-finite, both functions avoid
evaluating `log` of a non-positive value and fall back to the existing linear
clamped formulas; absent or false preserves the linear formulas byte for byte.
`src/plot_render.f90` adds optional `log_y` to `render_terminal_parametrized`,
`render_svg_parametrized`, and `append_svg_parametrized_panel` and passes it to
the three `parametrized_terminal_column` calls for `mean - stddev`, `mean +
stddev`, and `mean` and to the three `parametrized_svg_y` calls for `y_low`,
`y_high`, and `y_mean`; `log_x` stays independent so both mappings apply
together. Header text, parameter/mean/stddev text, command and file labels,
plot width, x coordinates, cap x coordinates, subtitle `y_min`/`y_max` text,
title, geometry, colors, XML structure, and metric label/unit handling stay
unchanged. `src/hyperfart_plot.f90` parses only the exact `--log-y` and
`--log-time` flags into one `log_y_requested` logical, rejects a repeated or
mixed alias with exit 2 and `error: option '--log-y' or '--log-time' specified
more than once`, keeps `--log-y=1` and `--log-time=1` on the unknown-option exit
2 path, requires `--parametrized` before inputs are read with
`error: option '--log-y' or '--log-time' requires '--parametrized'`, and in
`validate_parametrized` rejects any non-finite or non-positive lower bound
`mean - stddev` or upper bound `mean + stddev` in any result of any file with
exit 1 and `Error: result N in 'PATH' has non-positive or non-finite y bounds
for parameter 'NAME' and metric 'METRIC' for --log-y/--log-time` before
`build_parametrized`, chart writing, or stdout output. `write_parametrized_output`
accepts optional `log_y` and passes it to `render_svg_parametrized`, and
terminal output is rendered with `render_terminal_parametrized(parametrized,
log_y=log_y_requested)`. Help and usage add `[--log-y|--log-time]` and
`  --log-y, --log-time  use a logarithmic metric y axis (requires --parametrized)`.

Baseline and pre-change evidence: before edits `main` was clean at
`0e452d164c459bb3fcc6cc973d83cd69eca0fbc8`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 233,240 bytes sha256
`6ccb868f813cd388a3c7d1ab9c39d75575fe5713e6583e1642a93528f9b91056`; the shipped
set was 631,656 bytes, 45.43% of the 1,390,536-byte reference; canonical
artifacts were scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and current-tree baseline
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`;
`STATE.md` was 508 bytes sha256
`282600b55811f00996fcf6ad3003e0a35718e7485088b334eb6d2150f3975d40` and
`docs/FINDINGS.md` was 82,002 bytes sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`. The saved
pre-change binary `/tmp/hf-plot-inc11/hyperfart-plot-pre` exited 2 with empty
stdout on `--parametrized --log-y pa.json` and `--parametrized --log-time
pa.json`, reporting `error: unknown option '--log-y'` and `error: unknown
option '--log-time'` with the old usage line. Compiling updated
`test/test_plot.f90` against saved pre-change `plot_stats_mod` and
`plot_render_mod` modules built from `HEAD` exited 1 with the first errors
`Error: More actual than formal arguments in procedure call at (1)` on the
added `parametrized_terminal_column(..., .true.)` calls at lines 3115, 3118,
3121, and 3124. Running updated `test/test_hyperfart_plot.py` against the
pre-change binary exited 1 at the updated `--help` synopsis assertion in
`main`.

Default-byte invariance and log-y behavior: direct `cmp` against the saved
pre-change binary on the two-file parametrized fixture `pa.json`/`pb.json`
(`p=1,2` and `p=2,4`, means 10,20,30,40 with stddev 1,2,3,4) confirmed identical
default bytes for terminal 2,170 bytes sha256
`d4b352c408b33db4e51d10ba1eb12887bb08176aa5ed40acfc3421f25db76116`, SVG 2,726
bytes sha256
`2cb3643380e9188f7e2d16debecfb2e53068adb0e705de90e28b99e5d4ee0156`, and HTML
2,846 bytes sha256
`7cc405d3ca8a01988307d700ed3225210b544f1005474037b356901140d9107b`. The
existing pinned default hashes for all five chart types in
`test/test_hyperfart_plot.py` were not altered and still pass, including
parametrized normalized terminal 1,594 bytes `4ba3ab57...`, SVG 2,726 bytes
`2cb36433...`, and HTML 2,846 bytes `7cc405d3...`. With `--parametrized
--log-x` alone, direct `cmp` also confirmed identical pre-change and new bytes:
terminal 2,170 bytes sha256
`d4b352c408b33db4e51d10ba1eb12887bb08176aa5ed40acfc3421f25db76116`, SVG 2,726
bytes sha256
`626f7dce8a24f0b0ca7d7423a36db0efa9af176b10d4106a35b5d7833ffa0a49`, and HTML
2,846 bytes sha256
`001c7ba767cc2d5e97081acdd8f1c780d6735907753c607ffc016b223481bb88`.
With `--parametrized --log-y` on the same fixture, terminal output was 2,170
bytes sha256
`614b9f461ebe9bfd4f2b6bece3680e08d1877771b8d30023496dc96ed19134c5` with plot
lines `plot [--*-............................]`,
`plot [.............--*--..............]`,
`plot [.....................--*--......]`, and
`plot [...........................--*--]`; SVG output was 2,726 bytes sha256
`28bc1508fdb9fbd049652761e13d20c8ff1aa248d05ac43cf1e74bac7a811236` with
circle `cy` values `214`, `170`, `365`, and `347` for shared `y_min=9` and
`y_max=44`; HTML output was 2,846 bytes sha256
`2b14141b8c1a200d6924af939c95aeef702bf418f60878efdc747d9d45aafe31`.
`--log-time` produced byte-identical terminal, SVG, and HTML output to
`--log-y` in every case, and repeated runs were byte-identical. The pure
functions map `minimum=1` and `maximum=100` values `1`, `10`, and `100` to
terminal columns `0`, `15`, and `31` and SVG offsets `0`, `50`, and `100`
(`y=baseline`, `baseline - 50`, and `baseline - 100`); equal positive bounds map
to terminal column 0 and SVG `baseline - 50`, and non-positive or non-finite
inputs fall back to the linear clamped mapping without evaluating a non-positive
log. On a fixture with means `1`, `10`, `100` and positive stddev bounds across
two files (`y_min=0.5`, `y_max=150`), terminal and SVG/HTML y coordinates used
the shared global range; `--log-y` and `--log-time` changed only terminal plot
columns and SVG/HTML errorbar `y1`/`y2`, cap `y1`/`y2`, and circle `cy` while x
coordinates, subtitle `y_min`/`y_max`, labels, title, geometry, colors, and
element counts stayed unchanged; HTML inline SVG matched `--svg --log-y` bytes
apart from XML declaration removal; `--log-x --log-y` and `--log-x --log-time`
applied both mappings independently and produced byte-identical results. Without
`--log-y`/`--log-time`, a fixture with zero and negative sample values exited 0
with the linear mapping; with either alias, non-positive bounds in a later
result or second file and non-finite bounds exited 1 with uppercase `Error:`,
empty stdout, and no chart file; duplicate, mixed, equals-form, and
parametrized-less invocations exited 2 with lowercase `error:` and usage.

Tests and gates: `./bin/test_plot` exited 0 in 0.00 s with 1,396 `ok:` lines and
`passed: plot json, statistics, welch, and render tests`; `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.41 s with 74
`ok:` lines and `passed: hyperfart-plot cli tests`. `make clean && make build &&
make test` exited 0 in 75.37 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, `ok: pty progress rendering, phases, widths, and
visibility`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 164 links, 140 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 in 0.03 s; `python3
test/test_python_imports.py` exited 0 in 0.16 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and
`git diff --check` exited 0 in 0.00 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 233,240 bytes sha256
`ccd33426d259bb03243e8c1f916e3196878fca53cfb8e4b7247e1615e027bed2`, unchanged
in size from the 233,240-byte Phase 2 increment 10 baseline and 16,384 bytes
above the 216,856-byte Phase 2 increment 3 baseline. The whole shipped set is
631,656 bytes, 45.43% of the 1,390,536-byte reference (631,656 / 1,390,536 =
45.4253611556...%). `docs/compatibility.md` adds `--log-y`/`--log-time`
current behavior and match/extension entries to the `plot_parametrized.py` row,
removes them from that row's divergence list, records 21 match/extension items
and 14 deliberate documented divergences in `Matrix decisions`, removes
`--log-y`/`--log-time` from the divergence list, notes phase 2 increment 11
covers both aliases, and updates the current plot hash; the 9 accepted
non-goals and the `plot_utils.py` row are unchanged, and metric label/unit
handling remains the fixed reference table divergence. `docs/usage.md`,
`README.md`, and the current-tree record document both aliases, the
deterministic terminal 31-column and SVG/HTML 100-unit log-y formulas, shared
global `y_min`/`y_max`, validation, independent combination with `--log-x`,
unchanged metric label/unit behavior, examples, and current plot hash;
`doc/hyperfart.1` and `doc/completions/*` stay unchanged.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 508 bytes sha256 `282600b5...` and `docs/FINDINGS.md`
82,002 bytes sha256 `f941f1fc...` are unchanged, with F3 deferred, F4 and F10
open, and F21 closed. The literal grep command `grep -R -n -E
"hyperfart-plot|6ccb868f|ccd33426|233240|233,240" bench/*.json` returned no
matches (exit 1), so no measurement artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is about
0-5 s from added Fortran and Python tests, within the observed 113-147 s host
variance for the single `test (ubuntu-latest)` job, which remains far below the
1,800 s timeout and the 1,440 s 80% threshold; the observed PR CI job duration
is recorded in the PR report. Falsifiers: any default terminal, SVG, or HTML
byte change when `--log-y`/`--log-time` is absent, any change to `--log-x`
alone output, any non-parametrized chart change under `--log-y`/`--log-time`,
any terminal plot column or SVG/HTML errorbar, cap, or circle y coordinate
inconsistent with the logarithmic formulas, any change to x coordinates,
subtitle, labels, title, geometry, colors, XML structure, or metric labels and
units under `--log-y`/`--log-time`, any HTML inline SVG difference from
`--svg`, any accepted duplicate or mixed alias, `--log-y=...`, `--log-time=...`,
or parametrized-less alias, any accepted non-positive or non-finite y bound
with either alias, any rejected non-positive y value without either alias, any
change to `bin/hyperfart` or any `bench/*.json` hash, or any help, usage,
compatibility, current-hash, or artifact drift would refute the behavior and
documentation claims; no such mismatch was observed.


## Phase 2 increment 12 record: hyperfart-plot --labels comma-separated histogram and whisker labels

This increment ran on branch `phase-2-increment-12-plot-labels` from `main` at
`fd57866d0aa13af75c6e3a668a26a2146fd44d76` and changed `src/plot_render.f90`,
`src/hyperfart_plot.f90`, `test/test_plot.f90`, `test/test_hyperfart_plot.py`,
`README.md`, `docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`,
and `docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-11-plot-log-y` was deleted as housekeeping before creating the
increment branch; no remote branch or remote-tracking ref was changed and no
merge to `main` occurred. Pinned `/tmp/hf-ref-impl/scripts/plot_histogram.py`
and `plot_whisker.py` at `c5161524980522320c7d3425e714cc0965a869a5` register
`--labels` as a string option (`plot_histogram.py:26-28`,
`plot_whisker.py:31-33`), split it on commas when non-empty and otherwise fall
back to `[b.get("name", b["command"]) for b in results]`
(`plot_histogram.py:77-80`, `plot_whisker.py:40-43`), preserve whitespace and
empty elements through Python `str.split(",")`, do not validate label count,
accept duplicate `--labels` with the last value and `--labels=...` through
argparse, reorder labels with values under `--sort-by median`
(`plot_whisker.py:49-53`), use labels for the whisker legend and x ticks
(`plot_whisker.py:65,68`) and histogram legend (`plot_histogram.py:101-107`),
and have no terminal output; the other four plot scripts do not accept
`--labels`. The implementation matches the opt-in comma-separated histogram and
whisker label role and absent-option result `name`/`command` fallback, and
records hyperfart's deterministic terminal panel-header label, single-input-file
scope, label reordering under median sort, XML escaping, and stricter validation
as the match/extension decision in `docs/compatibility.md`.

Implementation: `src/plot_render.f90` extends `render_terminal_histogram` with
optional `label` after `log_count` and `render_terminal_whisker` with optional
`label`, printing `  Histogram for Command N: <label> (bins=..., samples=...):`
and `  Whisker for Command N: <label> (samples=...):` when present with raw label
text and preserving the exact default headers, bin/stat lines, plots, and line
counts when absent. SVG/HTML panel labels keep using `Command N:
<xml_escape(item%command)>`. `src/hyperfart_plot.f90` parses `--labels TEXT` and
`--labels=TEXT` into a deferred-length array in input result order, splits on
commas preserving whitespace, rejects missing values with
`error: option '--labels' requires a value`, empty values with
`error: option '--labels' requires a non-empty value`, duplicate option
occurrences with `error: option '--labels' specified more than once`, empty
elements with `error: option '--labels' requires non-empty comma-separated
labels`, duplicate identical labels with `error: option '--labels' contains
duplicate label 'LABEL'`, count mismatches with `error: option '--labels' count
does not match input result count`, multiple input files with `error: option
'--labels' requires exactly one input file`, and non-histogram/non-whisker use
with `error: option '--labels' requires '--histogram' or '--whisker' output`, all
exit 2 with usage on stderr and empty stdout. Chart eligibility and single-file
scope validate before inputs are read, count validates after the single input
parses and before stdout or chart writes, and `--labels` labels only histogram
and whisker panels: `write_histogram_output` and `write_whisker_output` set
`items%command` to the label (for sorted whisker panels, the label of
`order(idx)`) while summary headings, comparison, parametrized, progression,
metrics, ranges, bins, counts, titles, and default bytes remain unchanged.
`write_file_analysis` passes the label for `idx` to terminal histogram panels
and the label for `idx` or `order(idx)` to terminal whisker panels. Help and
usage add `[--labels TEXT]` and `  --labels TEXT  comma-separated histogram and
whisker labels (one per result)`.

Baseline and pre-change evidence: before edits `main` was clean at
`fd57866d0aa13af75c6e3a668a26a2146fd44d76`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 233,240 bytes sha256
`ccd33426d259bb03243e8c1f916e3196878fca53cfb8e4b7247e1615e027bed2`; the shipped
set was 631,656 bytes, 45.43% of the 1,390,536-byte reference; canonical
artifacts were scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, and current-tree baseline `80be620...`; `STATE.md` was 609 bytes
sha256 `78a8505d20e04c3403da58bb4140fdd59001947191fceb6f69dfd3c9d4fe071f` and
`docs/FINDINGS.md` was 82,002 bytes sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`. The saved
pre-change binary `/tmp/hf-plot-inc12/hyperfart-plot-pre` exited 2 with empty
stdout on `--histogram --labels A,B named.json`, reporting
`error: unknown option '--labels'` with the old usage line. Compiling updated
`test/test_plot.f90` against the pre-change `plot_render_mod` built from `HEAD`
exited 1 with the first errors `Error: Keyword argument 'label' at (1) is not
in the procedure` on the added `label=` calls starting at line 2074. Running
updated `test/test_hyperfart_plot.py` against the pre-change binary exited 1 at
the updated `--help` synopsis assertion in `main`.

Default-byte invariance and labels behavior: direct `cmp` against the saved
pre-change binary on the two-result named fixture `named.json` (`raw-one` named
`alpha task` with values 1, 3 and `raw-two` named `beta task` with values 2, 4)
confirmed identical default bytes for terminal `--histogram` 2,059 bytes sha256
`0b04ee64d82aed353b80178c361ebe33951a8e0358502c2d4ada9312c2f9ce0e`, terminal
`--whisker` 1,341 bytes sha256
`b397f5b254d8c78949633a405566b8066866c5e131c2471d37e37c21a90c2fc9`, terminal
`--histogram --whisker` 2,619 bytes sha256
`d9991638013908c069d8be63ccba60991bd5aa2fe9f2ca6ea4550ccb1e5f146d`, SVG
histogram 3,908 bytes sha256
`f1f97c6e6feca35f55aa3f16d8bb368675a7f17c2f663127ff1c835d8a2ed6ae`, HTML
histogram 4,020 bytes sha256
`a7d0a091e3df56670b4d83eb686aafbd4fa09963e07ee59e98361e3a96d48280`, SVG
whisker 2,132 bytes sha256
`eec829a0108ec2aa67375fa33e2d584716bd4c59ae07f37b8212cf7b107bbb3a`, and
HTML whisker 2,242 bytes sha256
`d194fafe54f5466fb10de34ba94149ed34a1ee77c9560553af9e74f9f98bed27`. Existing
pinned default hashes for all five chart types in `test/test_hyperfart_plot.py`
were not altered and still pass. With `--labels A,B`, terminal `--histogram`
output was 2,065 bytes sha256
`e78451f5ed0862ff633d6e12ec59e47dcd1f151ec8dc33d0ed2329a4db316a85` with
headers `  Histogram for Command 1: A (bins=10, samples=2):` and
`  Histogram for Command 2: B (bins=10, samples=2):` while summary headings kept
`Command 1: alpha task` and `Command 2: beta task`; terminal `--whisker` output
was 1,347 bytes sha256
`c2edcc53b47569a22ef405a99d6122a8e6f128b0dae27dbf45f6632157a11ca9` with
headers `  Whisker for Command 1: A (samples=2):` and
`  Whisker for Command 2: B (samples=2):`; SVG histogram output was 3,891 bytes
sha256 `06b21dc91264b121bdee62a4838c691074157eee5241f7d28f2b08a402103c94` and
HTML histogram 4,003 bytes sha256
`09a2f21eedc7d521cccd70b6cb3de65f776f1597dfc120c11c3735162cba92d7`; SVG
whisker output was 2,115 bytes sha256
`e76aec0ee8061a2c9d6d9a87e3681d09cadf6dc9287937712a15cd11dfd2b46c` and HTML
whisker 2,225 bytes sha256
`915b3bf12da8909e7a8521b735f8c837c8ccefa69a06d5f5f039b134f09b4110`.
`--labels=A,B` produced byte-identical terminal, SVG, and HTML output to the
separate form in every case, and repeated runs were byte-identical. Whitespace
was preserved: `--labels "A, B"` was accepted and produced labels `A` and ` B`,
and `--labels "A, A"` was accepted because `A` and ` A` differ after comma
splitting. XML-special labels were printed raw in terminal headers and escaped
with U+FFFD control-byte filtering in SVG and HTML
(`Command 1: A &amp; &lt;B&gt;` for label `A & <B>`); HTML inline SVG matched
the corresponding `--svg` bytes after XML declaration removal. Under
`--whisker --sort-by median --labels SLOW,FAST` on an input-ordered
slow-then-fast fixture, terminal panels printed Command 2 with label `FAST`
before Command 1 with label `SLOW` while summary headings stayed in input order,
and SVG/HTML sorted panels used `Command 1: FAST` and `Command 2: SLOW`.
Combining `--labels` with `--log-count`, `--title`, `--bins`, `--min`, and
`--max` left bars, titles, ranges, and counts equal to the unlabeled option
output after replacing only the panel headers; combining with progression,
comparison, or parametrized output left those sections identical after
replacing only histogram/whisker panel headers. Without `--labels`, named-result
display names stayed in summary headings, default histogram and whisker
headers, and SVG/HTML panel labels. Validation exited 2 with empty stdout, a
lowercase `error:` diagnostic, the usage line, and no chart file for missing,
empty, and `--labels=` values, empty elements `A,,B`, `A,`, and `,A`, duplicate
option occurrences, duplicate label strings `A,A`, count mismatches both small
and large with terminal, SVG, and HTML targets, multiple input files, and
`--labels` alone or with progression, comparison, or parametrized terminal,
SVG, or HTML output.

Tests and gates: `make clean && make build && make test` exited 0 in 74.78 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including
`passed: leak audit (11 cases)`, `ok: pty progress rendering, phases, widths,
and visibility`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `./bin/test_plot` exited 0 in 0.00 s with
1,432 `ok:` lines and `passed: plot json, statistics, welch, and render tests`;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.43 s
with 76 `ok:` lines and `passed: hyperfart-plot cli tests`. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
164 links, 140 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.03 s; `python3
test/test_python_imports.py` exited 0 in 0.16 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and
`git diff --check` exited 0 in 0.00 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 245,528 bytes sha256
`fe100fc8eecd63fe8b3d8f294c1ae9b0ed7693bc7cb947c8ed17026368901e1a`, 28,672
bytes above the 216,856-byte Phase 2 increment 3 baseline and 12,288 bytes above
the 233,240-byte Phase 2 increment 11 baseline. The whole shipped set is 643,944
bytes, 46.31% of the 1,390,536-byte reference (643,944 / 1,390,536 =
46.3090491724...%). `docs/compatibility.md` adds `--labels` current behavior
and match/extension entries to the `plot_histogram.py` and `plot_whisker.py`
rows, removes `--labels` from both rows' divergence lists, records 22
match/extension items and 13 deliberate documented divergences in `Matrix
decisions`, removes `--labels` from the divergence list, notes phase 2
increment 12 covers `--labels`, updates the shared result `name` paragraph and
current plot hash, and keeps the 9 accepted non-goals and `plot_utils.py` row
unchanged. `docs/usage.md`, `README.md`, and the current-tree record document
the option, comma splitting with preserved whitespace, validation, terminal and
SVG/HTML label formats, XML escaping, median-sort reordering, option
combinations, examples, unchanged default bytes and result `name` fallback, and
current plot hash; `doc/hyperfart.1` and `doc/completions/*` stay unchanged.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 609 bytes sha256 `78a8505d...` and `docs/FINDINGS.md`
82,002 bytes sha256 `f941f1fc...` are unchanged, with F3 deferred, F4 and F10
open, and F21 closed. The literal grep command `grep -R -n -E
"hyperfart-plot|ccd33426|fe100fc8|233240|233,240|245528|245,528"
bench/*.json` returned no matches (exit 1), so no measurement artifact refresh
was required or performed. This increment changes plot source, tests, and docs
only with no workflow, Makefile, gate, job, or dependency change; expected CI
duration change is about 0-5 s from added Fortran and Python tests, within the
observed 106-147 s host variance for the single `test (ubuntu-latest)` job,
which remains far below the 1,800 s timeout and the 1,440 s 80% threshold; the
observed PR CI job duration is recorded in the PR report. Falsifiers: any
default terminal, SVG, or HTML byte change when `--labels` is absent, any change
to result `name` display fallback without `--labels`, any change to summary
headings, comparison, parametrized, progression, metrics, ranges, titles, or
non-histogram/non-whisker charts under `--labels`, any label not matching
comma-split input order or not following its command under `--sort-by median`,
any raw or escaped panel label inconsistent with the terminal raw and SVG/HTML
XML-escaped formats, any HTML inline SVG difference from `--svg`, any accepted
missing, empty, `--labels=`, empty-element, duplicate-option, duplicate-label,
count-mismatch, multi-file, or chart-less `--labels` invocation, any rejected
valid whitespace-preserving label list, any change to `bin/hyperfart` or any
`bench/*.json` hash, or any help, usage, compatibility, current-hash, or
artifact drift would refute the behavior and documentation claims; no such
mismatch was observed.


## Phase 2 increment 13 record: hyperfart-plot --benchmark-names comparison file labels

This increment ran on branch `phase-2-increment-13-plot-benchmark-names` from
`main` at `551d6eda7043178619356358ba61378b35c551d5` and changed
`src/plot_stats.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-12-plot-labels` was deleted after verifying that its tree
`b2b2035a485814a29feef4381bfcbf46ec2b4443` matched the squash merge
`5318c43872ecf27cedc5be47415f2787be93d5a6` tree and that
`git ls-remote --heads origin phase-2-increment-12-plot-labels` returned
`6b1c05b115c94dee9b1ef9a86257cee8a43c8f4a`; no remote branch or
remote-tracking ref was changed and no merge to `main` occurred. Pinned
`/tmp/hf-ref-impl/scripts/plot_benchmark_comparison.py` at
`c5161524980522320c7d3425e714cc0965a869a5` registers `--benchmark-names` with
`nargs="+"` and help `Names of the benchmark groups` at lines 32-34, asserts
`len(args.files) == len(args.benchmark_names)` with message
`Number of benchmark names must match the number of input files.` at lines
45-48 (an `AssertionError`, not argparse exit 2), builds command display names
`[b.get("name", b["command"]) for b in results]` and asserts equal command
lists across files at lines 50-57, selects `args.benchmark_names[i]` or
`filename.stem` for file labels at lines 59-62, and uses command display names
for bar legends and file labels for x ticks at lines 71-82. Reference
`--benchmark-names` tokens are space-separated argparse values: each token is
one file label, internal whitespace is preserved, an empty token is accepted
by argparse, a duplicate option occurrence keeps the last list, and
`--benchmark-names baseline,candidate` for two files supplies one label and
fails the count assertion. The script has no terminal output and no zero or
negative numeric limit. Reference default file labels use `filename.stem`;
hyperfart keeps input paths verbatim without `--benchmark-names`.

Implementation: `src/plot_stats.f90` adds the pure helper `split_label_list`
with `label_item_t`, status constants `label_list_ok`, `label_list_empty`,
`label_list_empty_element`, and `label_list_duplicate`, and duplicate index and
value outputs. It splits on commas with no trimming, preserves surrounding
whitespace, and returns empty-token, empty-element, duplicate-label, or success
status without I/O. `src/hyperfart_plot.f90` refactors `--labels` to call this
helper while preserving its exact diagnostics, statuses, and output bytes, and
adds `--benchmark-names TEXT` and `--benchmark-names=TEXT` with option-specific
exit 2 diagnostics: `option '--benchmark-names' requires a value`,
`requires a non-empty value`, `requires non-empty comma-separated labels`,
`specified more than once`, `contains duplicate label '<value>'`, and
`requires '--comparison'`; count validation exits 2 with `error: option
'--benchmark-names' count does not match input file count` against input file
count before input reads or chart writes, including zero input files.
`build_comparison` sets `data%paths(f)%text` to the supplied label when set and
keeps `analyses(f)%path` otherwise; comparison command labels, display-name
matching, per-file `File:` paths, title, metric, subtitle, bar labels,
geometry, colors, and XML structure stay unchanged. Terminal comparison rows
print the supplied label raw; SVG/HTML comparison file lines print `f: <label>`
through the existing XML escaper and control-byte filter. Help and usage add
`[--benchmark-names TEXT]` and `  --benchmark-names TEXT  comma-separated
comparison file labels (one per file)`.

Baseline and pre-change evidence: before edits `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` was 245,528 bytes sha256
`fe100fc8eecd63fe8b3d8f294c1ae9b0ed7693bc7cb947c8ed17026368901e1a`, and the
shipped set was 643,944 bytes, 46.31% of the 1,390,536-byte reference binary;
canonical artifacts were scoreboard `264ac8d...`, accuracy `b696c5b...`,
differential `a257e75...`, and current-tree baseline `80be620...`; `STATE.md`
was 710 bytes sha256
`3b104f9252fecdad3233ccad6695a18067b03b40eda400a11f28c547c394ff82` and
`docs/FINDINGS.md` was 82,002 bytes sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`. The saved
pre-change binary `/tmp/hf-plot-inc13/hyperfart-plot-pre` exited 2 with empty
stdout on `--comparison --benchmark-names baseline,candidate c1.json c2.json`,
reporting `error: unknown option '--benchmark-names'` with the old usage line.
Compiling updated `test/test_plot.f90` against the pre-change `plot_stats_mod`
built from `main` exited 1 with `Error: Symbol 'split_label_list' referenced
at (1) not found in module 'plot_stats_mod'` and missing `label_item_t` and
`label_list_*` symbols starting at line 2197. Running updated
`test/test_hyperfart_plot.py` against the pre-change binary exited 1 at the
updated `--help` synopsis assertion at line 2252.

Default-byte invariance and benchmark-names behavior: direct `cmp` against the
saved pre-change binary on the two-file unnamed comparison fixture
`c1.json`/`c2.json` produced identical bytes for terminal `--comparison`
(1,950 bytes, sha256
`35131bc57b9db3d5a8c8741d9ae29dccb77d4cc0dfaf8468135d425eccad176a`), SVG
comparison (1,784 bytes, sha256
`7365a04d9e89692d0667a1719eba163b7acf99a1bb76e090c3b9f63ac9229a72`), and HTML
comparison (1,897 bytes, sha256
`db5fbda30f39cd09607844d73086b72411e08645959ea748af28533216fabd26`); existing
pinned default hashes for all five chart types in `test/test_hyperfart_plot.py`
were unchanged and passed, and no `--labels` behavior or error message changed.
With `--comparison --benchmark-names baseline,candidate named.json
named-other.json`, terminal rows printed `baseline` and `candidate`, per-file
sections kept `File: named.json` and `File: named-other.json`, summary and
comparison command headings stayed `alpha task` and `beta task`, comparison
matching and mismatch diagnostics still used display names, and `--benchmark-names=baseline,candidate`
produced identical bytes. A three-file unnamed comparison with `A,B,C` accepted
three labels, a single-file comparison with `only` succeeded, and whitespace
was preserved (`baseline, candidate` produced `baseline` and ` candidate`).
SVG and HTML comparison panels printed `1: baseline` and `2: candidate` with no
input paths in those lines, HTML inline SVG matched `--svg` after XML
declaration removal, and repeats were byte-identical. A special label
`a & <b> "c" 'd'` plus control byte `0x01` printed raw in terminal rows and
escaped as `a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;` with U+FFFD
replacement in SVG and HTML without a raw control byte. `--benchmark-names`
combined with `--title` (title text unchanged), with `--html`, and with
`--histogram --progression --comparison --labels A,B --benchmark-names solo`,
where histogram headers changed to labels `A`/`B` and the comparison row to
`solo` while every other byte matched the unlabeled output after replacing only
those labels. Validation exited 2 with empty stdout, lowercase `error:`, usage
line, and no chart file for missing, empty, `--benchmark-names=`,
empty-element, duplicate-option, duplicate-label, count-mismatch (small, large,
zero files, SVG, and HTML), and `--benchmark-names` without `--comparison`
alone or with `--histogram`, `--progression`, `--whisker`, `--parametrized`,
`--labels`, `--log-count`, `--log-x`, `--log-y`, `--log-time`, `--svg`,
`--html`, or `--histogram --svg`.

Tests and gates: `make clean && make build && make test` exited 0 in 73.51 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, `ok: pty progress rendering,
phases, widths, and visibility`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `./bin/test_plot` exited 0 in 0.00 s with
1,479 `ok:` lines and `passed: plot json, statistics, welch, and render tests`;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.53 s
with 81 `ok:` lines and `passed: hyperfart-plot cli tests`. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
164 links, 140 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.16 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s; and
`git diff --check` exited 0 in 0.01 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 249,688 bytes sha256
`d56853ecaf7afbe7b0eab35a200f7802ded6f052576b7b39614d310ce4e679d8`, 32,832
bytes above the 216,856-byte Phase 2 increment 3 baseline and 16,448 bytes above
the 233,240-byte Phase 2 increment 11 baseline. The whole shipped set is
648,104 bytes, 46.61% of the 1,390,536-byte reference (648,104 / 1,390,536 =
46.6082143864...%). `docs/compatibility.md` adds `--benchmark-names` current
behavior and match/extension entries to the `plot_benchmark_comparison.py` row,
removes `--benchmark-names` from its divergence list while keeping
`filename.stem` labels, `-o`/`--output`, and `plt.show()`, records 23
match/extension items and 12 deliberate documented divergences in `Matrix
decisions`, removes `--benchmark-names` from the divergence list, notes phase 2
increment 13 covers `--benchmark-names`, updates the shared result `name`
paragraph and current plot hash, and keeps the 9 accepted non-goals and
`plot_utils.py` row unchanged. `docs/usage.md`, `README.md`, and the
current-tree record document the option, comma splitting with preserved
whitespace, validation, terminal and SVG/HTML file-label replacement, XML
escaping, option combinations, examples, unchanged default bytes and result
`name` fallback, and current plot hash; `doc/hyperfart.1` and
`doc/completions/*` stay unchanged.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 710 bytes sha256 `3b104f92...` and `docs/FINDINGS.md`
82,002 bytes sha256 `f941f1fc...` are unchanged, with F3 deferred, F4 and F10
open, and F21 closed. The literal grep command `grep -R -n -E
"hyperfart-plot|fe100fc8|d56853ec|245528|245,528|249688|249,688"
bench/*.json` returned no matches (exit 1), so no measurement artifact refresh
was required or performed. This increment changes plot source, tests, and docs
only with no workflow, Makefile, gate, job, or dependency change; expected CI
duration change is about 0-5 s from added Fortran and Python tests, within the
observed 106-148 s host variance for the single `test (ubuntu-latest)` job,
which remains far below the 1,800 s timeout and the 1,440 s 80% threshold; the
observed PR CI job duration is recorded in the PR report. Falsifiers: any
default terminal, SVG, or HTML byte change when `--benchmark-names` is absent,
any change to `--labels` output or diagnostics, any change to result `name`
display fallback or comparison matching, any change to per-file `File:` paths,
command or legend labels, title, metric, subtitle, bar labels, geometry, or XML
structure under `--benchmark-names`, any terminal or SVG/HTML file label
inconsistent with raw terminal or XML-escaped and control-filtered output, any
HTML inline SVG difference from `--svg`, any accepted missing, empty,
empty-element, duplicate-option, duplicate-label, count-mismatch, or
non-comparison `--benchmark-names` invocation, any rejected valid
whitespace-preserving label list, any change to `bin/hyperfart` or any
`bench/*.json` hash, or any help, usage, compatibility, current-hash, or
artifact drift would refute the behavior and documentation claims; no such
mismatch was observed.

## Phase 2 increment 14 record: hyperfart-plot --titles parametrized file titles

This increment ran on branch `phase-2-increment-14-plot-titles` from `main` at
`bd08d4e036aaf13730a5d06962bf5802fa8e6658` and changed `src/plot_stats.f90`,
`src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. Housekeeping before edits verified the
phase 2 increment 13 squash-merge evidence: `git rev-parse
d2c3a56479002dad55dec359d200a0b1c768ceec^{tree}` and `git rev-parse
998de3abd65c2cead7609f4279714b749ce66971^{tree}` both returned
`be2ad002d81037f065be46d2291daa18c563871b`, and `git ls-remote --heads origin
phase-2-increment-13-plot-benchmark-names` returned
`d2c3a56479002dad55dec359d200a0b1c768ceec`; the local
`phase-2-increment-13-plot-benchmark-names` branch was deleted with `git branch
-D`, and no remote branch or remote-tracking ref was changed.

Reference behavior at pinned hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`: `scripts/plot_parametrized.py:41-43`
registers `--titles` as a string with help "Comma-separated list of titles for
the plot legend"; lines `85-100` plot one errorbar series per input file;
lines `113-114` execute `if args.titles: plt.legend(args.titles.split(","))`.
The reference splits on commas with Python `str.split(",")`, preserving
whitespace and allowing empty elements, treats an empty `--titles ""` as falsy
so no legend call occurs, does not validate the title count against input files
so a mismatch reaches matplotlib legend handling, accepts a duplicate
`--titles` flag with the last value winning, accepts `--titles=...`, uses the
titles as per-file series and legend labels in its one-series-per-file loop,
does not use result `name` or `command` for the legend, keeps `--titles`
distinct from `--title`, registers it only in `plot_parametrized.py`, and has
no terminal output or zero or negative numeric limit. The current
`hyperfart-plot` before this increment built parametrized file entries from
input paths (`src/hyperfart_plot.f90` `build_parametrized`), and
`render_terminal_parametrized` and `append_svg_parametrized_panel` printed
`File: <path>` raw in terminal and XML-escaped in SVG/HTML panels.

Baseline hashes and state before edits: `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 249,688 bytes sha256
`d56853ecaf7afbe7b0eab35a200f7802ded6f052576b7b39614d310ce4e679d8`; shipped set
648,104 bytes, 46.61% of the 1,390,536-byte reference binary
`/tmp/hf-ref-impl/target/release/hyperfine` sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`; canonical
scoreboard `bench/scoreboard-linux-x86_64.json` sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`bench/accuracy-linux-x86_64.json` sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `bench/differential-linux-x86_64.json` sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`, and
current-tree baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; `STATE.md`
811 bytes sha256
`5dcc15c6a34cbbde3010b19ee77444417b1416cdcd9e02c3b598af17dba5ff3a`;
`docs/FINDINGS.md` 82,002 bytes sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.

The pre-change plot binary was saved outside the repository as
`/tmp/hf-plot-inc14/hyperfart-plot-pre` (249,688 bytes sha256 `d56853ec...`).

Implementation: `src/plot_stats.f90` exports the pure helper
`parametrized_file_label(path, title)` with an optional title argument, returning
the non-empty title when present and the path otherwise, preserving raw special
and control bytes and whitespace. `src/hyperfart_plot.f90` parses `--titles
TEXT` and `--titles=TEXT`, splits the value through the shared
`split_label_list` helper and `report_label_list_error` with option name
`--titles`, stores titles in input file order, and rejects missing, empty,
empty-element, duplicate-option, and duplicate identical title values with
exit 2, lowercase `error:`, the usage line, empty stdout, and no chart file.
It rejects `--titles` without `--parametrized` with `error: option '--titles'
requires '--parametrized'` and validates `size(titles) /= nfiles` with `error:
option '--titles' count does not match input file count`, both before input
files are read and before output or chart writes; zero input files with titles
exits 2. `build_parametrized` calls `parametrized_file_label` so
`data%files(f)%path` is `titles(f)%value` when set and `analyses(f)%path`
otherwise, leaving `data%files(f)%points(c)%command = result_display_name(...)`,
comparison matching, per-file summary `analysis%path`, and all other uses
unchanged. `src/plot_render.f90` was not modified because
`render_terminal_parametrized` prints `data%files(f)%path` raw and
`append_svg_parametrized_panel` prints `xml_escape(data%files(file_index)%path)`;
terminal titled `File:` lines are therefore raw and SVG/HTML titled panel
headers are XML-escaped and control-byte filtered. `print_help` and `fail_cli`
add `[--titles TEXT]` after `[--benchmark-names TEXT]` before
`[--percentiles]`, and help adds `  --titles TEXT  comma-separated
parametrized file titles (one per file)`.

Pre-change failure evidence: the saved pre-change binary exited 2 with empty
stdout on `--parametrized --titles baseline,candidate pa.json pb.json` with
`error: unknown option '--titles'` and the pre-change usage line. Compiling
updated `test/test_plot.f90` against the pre-change `plot_stats_mod` built from
`main` exited 2 with `Error: Symbol 'parametrized_file_label' referenced at (1)
not found in module 'plot_stats_mod'` at line 25 and `Error: Function
'parametrized_file_label' at (1) has no IMPLICIT type` starting at line 3230.
Running updated `test/test_hyperfart_plot.py` against the pre-change binary
exited 1 at the updated `--help` synopsis assertion at line 2252.

Default-byte invariance: direct `cmp` against the saved pre-change binary on
the two-file unnamed parametrized fixture `pa.json`/`pb.json` produced identical
bytes for terminal `--parametrized` (2,170 bytes, sha256
`d4b352c408b33db4e51d10ba1eb12887bb08176aa5ed40acfc3421f25db76116`), SVG
parametrized (2,726 bytes, sha256
`2cb3643380e9188f7e2d16debecfb2e53068adb0e705de90e28b99e5d4ee0156`), and HTML
parametrized (2,846 bytes, sha256
`7cc405d3ca8a01988307d700ed3225210b544f1005474037b356901140d9107b`); existing
pinned default hashes for all five chart types in `test/test_hyperfart_plot.py`
were unchanged and passed, and no `--labels` or `--benchmark-names` behavior or
error message changed.

Titles behavior: with `--parametrized --titles baseline,candidate pa.json
pb.json`, the terminal parametrized section printed `  File: baseline` and `  File:
candidate` raw, per-file summary sections kept `File: pa.json` and `File:
pb.json`, summary headings and point labels stayed `a-one`, `a-two`, `b-one`,
and `b-two`, and the parametrized body line count matched the default section.
The titled parametrized section equaled `expected_parametrized_text` with title
paths, repeated runs were byte-identical, and `--titles=baseline,candidate`
produced identical stdout and SVG bytes. SVG panel headers printed `File:
baseline` and `File: candidate`, HTML inline SVG matched `--svg` after XML
declaration removal, and repeat HTML bytes matched. Whitespace was preserved:
`--titles "baseline, candidate"` produced `baseline` and ` candidate` and
printed `  File:  candidate`. A single-input run with one title (`only`) and a
three-file run with `A,B,C` succeeded with summary paths and display names
unchanged. A special title `a & <b> "c" 'd'` plus control byte `0x01` printed
raw in terminal output and escaped as `a &amp; &lt;b&gt; &quot;c&quot;
&apos;d&apos;` with U+FFFD replacement in SVG and HTML without a raw control
byte. Named parametrized results kept display names `alpha task` and `beta
task` in summary headings, SVG/HTML point labels `command=alpha task` and
`command=beta task`, and comparison matching. `--titles` combined with
`--log-x` and with `--log-y` and `--log-time`: titled SVG bytes matched the
corresponding untitled SVG after replacing only `File: baseline</text>` and
`File: candidate</text>` with the input paths, log mapping checks passed, and
titled terminal log-y/log-time output matched untitled output after replacing
only the `File:` lines; terminal `--log-x` titled output equaled untitled titled
output. `--comparison --parametrized --benchmark-names A,B --titles T1,T2` on
the named fixtures printed comparison rows `A` and `B` with display-name
command headings, parametrized `File: T1` and `File: T2`, summary paths
`pt-named-a.json` and `pt-named-b.json`, and no title text in comparison rows.
`--parametrized --histogram --progression --labels A,B --titles only pa.json`
matched the untitled labeled run after replacing only `  File: only` with `  File:
pa.json`, keeping histogram labels `A`/`B` and progression output; multi-file
`--parametrized --progression --titles baseline,candidate` matched untitled
output after replacing only the two `File:` lines. `--title` with
`--parametrized --titles` (terminal and `--svg`) still exited 2 with `error:
option '--title' cannot be combined with '--parametrized'`, empty stdout, usage
line, and no chart file. Validation exited 2 with empty stdout, lowercase
`error:`, usage line, and no chart file for missing value, empty value,
`--titles=`, `A,,B`, `A,`, `,A`, duplicate identical `A,A`, duplicate option
occurrence (separate and mixed forms), count mismatch (too few, too many, zero
files, SVG target, HTML target), and `--titles` without `--parametrized` alone
or with `--histogram`, `--comparison`, `--progression`, `--whisker`,
`--labels`, `--benchmark-names`, `--log-count`, `--log-x`, `--log-y`,
`--log-time`, `--svg`, `--html`, `--histogram --svg`, or `--progression
--html`.

Tests and gates: `make clean && make build && make test` exited 0 in 75.78 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, `ok: pty progress rendering,
phases, widths, and visibility`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `./bin/test_plot` exited 0 in 0.00 s with
1,516 `ok:` lines and `passed: plot json, statistics, welch, and render tests`;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.49 s
with 84 `ok:` lines and `passed: hyperfart-plot cli tests`. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
164 links, 140 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.17 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and
`git diff --check` exited 0 in 0.01 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 249,688 bytes sha256
`d12a2331da3ad738f82bb23116d81045d0cee319cf87c21124fa815d767ad06d`, 32,832
bytes above the 216,856-byte Phase 2 increment 3 baseline and 16,448 bytes above
the 233,240-byte Phase 2 increment 11 baseline; its size matched the 249,688-byte
Phase 2 increment 13 binary and its sha256 changed. The whole shipped set is
648,104 bytes, 46.61% of the 1,390,536-byte reference (648,104 / 1,390,536 =
46.6082143864...%). `docs/compatibility.md` adds `--titles` current behavior and
match/extension entries to the `plot_parametrized.py` row, removes `--titles`
from its divergence list while keeping one-sample standard deviation, deprecated
`--parameter-name`, `-o`/`--output`, and `plt.show()`, records 24
match/extension items and 11 deliberate documented divergences in `Matrix
decisions`, removes `--titles` from the divergence list, notes phase 2
increment 14 covers `--titles`, updates the shared result `name` paragraph and
current plot hash, and keeps the 9 accepted non-goals, `plot_utils.py` row, and
fixed metric table unchanged. `docs/usage.md`, `README.md`, and the
current-tree record document the option, shared comma splitting with preserved
whitespace, validation, parametrized `File:` panel-label replacement, XML
escaping, option combinations, examples, unchanged default bytes, and result
`name` fallback; `doc/hyperfart.1` and `doc/completions/*` stay unchanged.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 811 bytes sha256 `5dcc15c6...` and `docs/FINDINGS.md`
82,002 bytes sha256 `f941f1fc...` are unchanged, with F3 deferred, F4 and F10
open, and F21 closed. The literal grep command `grep -R -n -E
"hyperfart-plot|d56853ec|d12a2331|249688|249,688" bench/*.json` returned no
matches (exit 1), so no measurement artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is about
0-5 s from added Fortran and Python tests, within the observed 106-148 s host
variance for the single `test (ubuntu-latest)` job, which remains far below the
1,800 s timeout and the 1,440 s 80% threshold; the observed PR CI job duration
is recorded in the PR report. Falsifiers: any default terminal, SVG, or HTML
byte change when `--titles` is absent, any change to `--labels` or
`--benchmark-names` behavior or diagnostics, any change to result `name`
display fallback or comparison matching, any change to per-file summary `File:`
paths, command or point labels, parameter/mean/stddev or subtitle text, SVG
`<title>`, metrics, geometry, or XML structure under `--titles`, any terminal or
SVG/HTML parametrized `File:` label inconsistent with raw terminal or
XML-escaped and control-filtered output, any HTML inline SVG difference from
`--svg`, any accepted missing, empty, empty-element, duplicate-option,
duplicate-title, count-mismatch, zero-file, or non-parametrized `--titles`
invocation, any rejected valid whitespace-preserving title list, any change to
`bin/hyperfart` or any `bench/*.json` hash, or any help, usage, compatibility,
current-hash, or artifact drift would refute the behavior and documentation
claims; no such mismatch was observed.

## Phase 2 increment 15 record: hyperfart-plot --reference-metrics reference metric table labels, units, and MiB scaling

This increment runs on branch `phase-2-increment-15-plot-reference-metrics`
from `main` at `3559b38f69adb7a77ee3ce7caba6f9f4b3117654` and changes
`src/plot_stats.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_json.f90`, `src/plot_render.f90`,
other `src/**`, other `test/**`, `Makefile`, `.github/**`, `doc/**`,
`bench/**`, `STATE.md`, or `docs/FINDINGS.md` change occurred. Housekeeping
before edits verified the phase 2 increment 14 squash-merge evidence:
`git rev-parse 3514fd374dfea18ba2ca8dc9ef898f65456ff74d^{tree}` and
`git rev-parse 2a13fe1ee4629b0b4586fc6e9d7219fb7b035ace^{tree}` both returned
`7da2ccbab0a2f28c41d111532e8a3dc357280193`, and `git ls-remote --heads origin
phase-2-increment-14-plot-titles` returned
`3514fd374dfea18ba2ca8dc9ef898f65456ff74d`; the local
`phase-2-increment-14-plot-titles` branch was deleted with `git branch -D`, and
no remote branch or remote-tracking ref was changed.

Reference behavior at pinned hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`: `scripts/plot_utils.py:7-14`
defines `Metric(label, unit="", scale=1)` with `axis_label = f"{label}
[{unit}]"` when the unit is non-empty and `label` otherwise; lines `17-28`
define the exact 10-entry table: `time_wall_clock` (`Wall-clock time`, `s`, 1,
`Wall-clock time [s]`), `time_cpu` (`Total CPU time`, `s`, 1, `Total CPU time
[s]`), `time_user` (`User CPU time`, `s`, 1, `User CPU time [s]`),
`time_system` (`System CPU time`, `s`, 1, `System CPU time [s]`),
`memory_peak_resident` (`Peak resident memory`, `MiB`, `1024**2` = `1048576`,
`Peak resident memory [MiB]`), `cpu_cycles` (`CPU cycles`, no unit, 1, `CPU
cycles`), `instructions` (`Completed CPU instructions`, no unit, 1,
`Completed CPU instructions`), `cache_references` (`Cache references`, no unit,
1, `Cache references`), `cache_misses` (`Cache misses`, no unit, 1, `Cache
misses`), and `branch_misses` (`Mispredicted branches`, no unit, 1,
`Mispredicted branches`). Lines `31-39` restrict `--metric` choices to that
table and describe times in seconds, memory in MiB, and hardware counters as
unscaled counts; lines `41-47` reject a metric absent from any result `summary`
with `parser.error` exit 2 naming `result.get("name", result["command"])`; lines
`59-69` default to `primary_metric` (or `time_wall_clock`), reject differing
primary metrics across files and unknown table names with `parser.error` exit
2. The plotting scripts divide values by `metric_info.scale` and print
`metric_info.axis_label` (`plot_histogram.py:75,82,115`, `plot_whisker.py:38,45,66`,
`plot_progression.py:53,57,86`, `plot_benchmark_comparison.py:39,58,81`,
`plot_parametrized.py:48,94-96,103`, and `advanced_statistics.py:28-43,53`).
The current `hyperfart-plot` before this increment accepted arbitrary metric
names, printed raw metric names and base-unit values, and had no metric table
or MiB scaling.

Baseline hashes and state before edits: `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 249,688 bytes sha256
`d12a2331da3ad738f82bb23116d81045d0cee319cf87c21124fa815d767ad06d`; shipped set
648,104 bytes, 46.61% of the 1,390,536-byte reference binary
`/tmp/hf-ref-impl/target/release/hyperfine` sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`; canonical
scoreboard `bench/scoreboard-linux-x86_64.json` sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`bench/accuracy-linux-x86_64.json` sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `bench/differential-linux-x86_64.json` sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`, and
current-tree baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; `STATE.md`
912 bytes sha256
`bd2a9e4596e9ac84d4e9229b76ec50f1df0c9d631b8cb61cf95c0cc26f5ae960`;
`docs/FINDINGS.md` 82,002 bytes sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.
The pre-change plot binary was saved outside the repository as
`/tmp/hf-plot-inc15/hyperfart-plot-pre` (249,688 bytes sha256
`d12a2331da3ad738f82bb23116d81045d0cee319cf87c21124fa815d767ad06d`).

Implementation: `src/plot_stats.f90` exports pure `reference_metric_info(name,
found, label, unit, scale)`, `reference_metric_axis_label(name, found,
axis_label)`, `reference_metric_scale(name, found, scale)`,
`reference_metric_scale_values(name, found, values)`, and
`reference_metric_count = 10`, with exact case-sensitive length-checked name
matching for the 10 entries, axis labels `label [unit]` for non-empty units and
`label` for unitless counters, and scale `1024.0_real64 ** 2` for
`memory_peak_resident` and `1.0_real64` for other entries.
`src/hyperfart_plot.f90` parses the exact flag `--reference-metrics` (duplicate
exits 2 with `error: option '--reference-metrics' specified more than once`;
`--reference-metrics=1` remains unknown option exit 2), rejects an unknown
explicit `--metric` with exit 2 before input reads, validates each parsed file's
omitted-metric `primary_metric` with exit 2 before output, divides selected
metric values by the table scale before summaries, Welch, Cohen's d, histogram,
progression, whisker, comparison, and parametrized computation, and replaces
human-readable metric labels and default titles with table axis labels while
keeping raw metric names in diagnostics; `--time-unit millisecond` on a time
metric keeps chart/SVG/HTML labels at `[s]` and prints `Metric: <label> [ms]` in
the terminal summary. `print_help` and `fail_cli` usage lines add
`[--reference-metrics]` after `[--titles TEXT]` and an option line
`  --reference-metrics  use reference metric labels, units, and MiB scaling (10
metrics)`. Without the flag, the existing label and base-unit paths are
unchanged.

Pre-change failure evidence: `/tmp/hf-plot-inc15/hyperfart-plot-pre
--reference-metrics --metric memory_peak_resident missing.json` exited 2 with
empty stdout and stderr `error: unknown option '--reference-metrics'` plus the
pre-change usage line; `--help` contained zero `reference-metrics` matches.
The updated `./bin/test_plot` compiled against the saved pre-change
`plot_stats_mod` (compiled from `git show main:src/plot_stats.f90` into
`/tmp/hf-plot-inc15/premod`) failed to compile with `Error: Symbol
'reference_metric_count' ... not found in module 'plot_stats_mod'` and the same
missing-symbol errors for `reference_metric_info`,
`reference_metric_axis_label`, `reference_metric_scale`, and
`reference_metric_scale_values`. `python3 test/test_hyperfart_plot.py
/tmp/hf-plot-inc15/hyperfart-plot-pre` exited 1 at the updated `--help` synopsis
assertion (`main` line 2296, missing `[--reference-metrics]`).

Default-byte invariance: the 19 invocation pairs in
`/tmp/hf-plot-inc15/compare_default.py` compared the saved pre-change binary and
the new binary without `--reference-metrics` across summary time and memory,
custom metric `metric&<m>`, percentiles, time-unit millisecond, histogram with
bounds, `--log-count`, progression, `--whisker --sort-by median`, comparison,
parametrized `--log-x --log-y`, `--labels`, and SVG/HTML charts with `--title`;
all 19 pairs matched in exit status, stdout, stderr, and chart bytes (0
mismatches). Representative measured outputs: custom metric summary and SVG
stdout 760 bytes sha256
`2baa758f8c5a8075cd22610413d7fb02f0ec9dbd054d783f3ce3575b8e037ab1` and SVG
3906 bytes with raw `metric&amp;&lt;m&gt;`; default memory summary 767 bytes
sha256 `79c558f36c6a8e851d30a8c4b40878ef34245adbac5c25838970ba7582c80de9` with
`Metric: memory_peak_resident` and mean `1.5728640000000000E+006`; `--title`
whisker SVG 2090 bytes; histogram HTML 6093 bytes; progression SVG 5344 bytes;
comparison SVG 5783 bytes; parametrized SVG 5893 bytes; titled histogram HTML
5839 bytes. The updated Python test's existing pinned hashes for all five chart
types and all existing option defaults passed unchanged.

Reference-metrics behavior evidence: each of the 10 table entries was run with
`--reference-metrics --metric NAME`, `--svg`, and `--html` over a two-sample
fixture with extra unselected `unknown_metric`. Measured terminal `Metric:`
lines and SVG `<title>` text were exactly: `Wall-clock time [s]` (mean
1.5000000000000000E+000), `Total CPU time [s]`
(2.0000000000000001E-001), `User CPU time [s]`
(1.0000000000000001E-001), `System CPU time [s]`
(2.0000000000000000E-002), `Peak resident memory [MiB]`
(1.5000000000000000E+000), `CPU cycles` (1.5000000000000000E+002),
`Completed CPU instructions` (2.0000000000000000E+003), `Cache references`
(2.0000000000000000E+001), `Cache misses` (2.0000000000000000E+000), and
`Mispredicted branches` (4.0000000000000000E+000). Counters had no unit
brackets and stayed unscaled; time metrics stayed in seconds. HTML inline SVG
matched `--svg` byte for byte after XML declaration removal for all 10 entries,
and repeated invocations were byte-identical.

Memory scaling evidence: for a fixture with memory bytes `[1,2,3,4,100]` and
`[4,8]` times `1048576`, `--reference-metrics` printed `Metric: Peak resident
memory [MiB]` and summary mean `1.5000000000000000E+000` for bytes
`[1048576, 2097152]`, while without the flag the same file printed `Metric:
memory_peak_resident` and mean `1.5728640000000000E+006` bytes. With
`--histogram --bins 4 --min 2 --max 6`, bin ranges were `[2.000000E+000,
3.000000E+000)`, `[3.000000E+000, 4.000000E+000)`, `[4.000000E+000,
5.000000E+000)`, and `[5.000000E+000, 6.000000E+000]` with counts 1,1,1,0;
without the flag `--histogram --max 6` exited 2 because the minimum sample was
1,048,576 bytes, while under the flag the same bound succeeded. Progression
samples and min/max, whisker min/q1/median/q3/max/whiskers/IQR/fliers (flier
`100` MiB), percentiles, `--log-count` bars, `--sort-by median` panels, and
comparison means all matched scaled MiB values. Comparison with the flag printed
`Comparison (metric: Peak resident memory [MiB]):` and means 3, 12, 7, 18 MiB
versus default bytes means 3,145,728, 12,582,912, 7,340,032, 18,874,368.
Parametrized terminal and SVG printed `Parametrized (parameter: p, metric: Peak
resident memory [MiB]):`, `Parameter: p Metric: Peak resident memory [MiB]`,
subtitle `points=2 x_min=1.000000E+000 x_max=4.000000E+000
y_min=1.585786E+000 y_max=2.082843E+001`, and scaled means/stddev; HTML inline
SVG matched `--svg`; `--log-y` validation exited 1 with `Error:` naming raw
metric `memory_peak_resident` for zero bounds.

Metric-name restriction, interactions, and validation evidence: explicit
`--metric unknown` with a missing input file exited 2 with empty stdout,
`error: unknown metric 'unknown' for --reference-metrics`, usage line, no chart
file, and no file-read error. Omitted-metric `metric&<m>` exited 2 after parse
with empty stdout, `error: unknown metric 'metric&<m>' for --reference-metrics`,
usage line, and no chart file. A valid explicit table metric with unknown
`primary_metric` succeeded with label `Wall-clock time [s]`; extra unselected
metrics were ignored; missing selected table metric measurement exited 1 with
`Error: ... missing metric 'memory_peak_resident'`; missing `primary_metric`
exited 1; mixed-table independent multi-file summaries succeeded with each
file's axis label, while comparison and parametrized shared-metric mismatches
exited 1 with `Error: input files select different metrics: 'time_wall_clock'
and 'memory_peak_resident'`. `--time-unit second` printed `Wall-clock time [s]`
with ` s` fields, `--time-unit millisecond` printed `Wall-clock time [ms]` with
`1.5000000000000000E+003 ms`, and its SVG retained `<title>hyperfart-plot
histogram: Wall-clock time [s]</title>` and `Metric: Wall-clock time [s]` with
bytes equal to the no-time-unit SVG. `--reference-metrics` combined with
`--histogram`, `--progression`, `--whisker`, `--comparison`, `--parametrized`,
`--percentiles`, `--labels`, `--benchmark-names`, `--titles`, `--log-count`,
`--log-x`, `--log-y`, `--log-time`, `--min`, `--max`, and `--title`; duplicate
`--reference-metrics` exited 2 with `error: option '--reference-metrics'
specified more than once`, and `--reference-metrics=1` exited 2 with `error:
unknown option '--reference-metrics=1'`, both with empty stdout, usage line,
and no chart file. Terminal summary-only invocation without a chart selector
succeeded.

Tests and gates: `make clean && make build && make test` exited 0 in 75.59 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, `ok: pty progress rendering,
phases, widths, and visibility`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `./bin/test_plot` exited 0 in 0.00 s with
1,609 `ok:` lines and `passed: plot json, statistics, welch, and render tests`;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.57 s
with 86 `ok:` lines and `passed: hyperfart-plot cli tests`. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.06 s with 7 files,
164 links, 140 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.18 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s; and
`git diff --check` exited 0 in 0.01 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`, 4,096
bytes above the 249,688-byte Phase 2 increment 14 binary, 36,928 bytes above the
216,856-byte Phase 2 increment 3 baseline, and 20,544 bytes above the
233,240-byte Phase 2 increment 11 baseline. The whole shipped set is 652,200
bytes, 46.90% of the 1,390,536-byte reference (652,200 / 1,390,536 =
46.9027770586...%). `docs/compatibility.md` updates the `plot_utils.py` row and
`Matrix decisions` to record opt-in `--reference-metrics` match/extension for
the exact 10-entry labels/units/axis labels, `1024**2` MiB scaling, unscaled
unitless counter labels, selected-metric table restriction, reference labels
across terminal/SVG/HTML output, and display-unit bounds, with match/extension
count 25 and deliberate documented divergence count 11, rewording the
fixed-table item to default raw metric labels, base units, and arbitrary
metric-name acceptance when the flag is absent while keeping argparse
 diagnostics/schema, formatting, and other items, the 9 accepted non-goals,
`plot_utils.py` reference behavior, 17-digit formatting divergence, and absent-
option behavior unchanged; `doc/hyperfart.1` and `doc/completions/*` stay
unchanged.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 912 bytes sha256 `bd2a9e45...` and `docs/FINDINGS.md`
82,002 bytes sha256 `f941f1fc...` are unchanged, with F3 deferred, F4 and F10
open, and F21 closed. The literal grep command `grep -R -n -E
"hyperfart-plot|d12a2331|42e24c76|253784|253,784|249688|249,688" bench/*.json`
returned no matches (exit 1), so no measurement artifact refresh was required
or performed. This increment changes plot source, tests, and docs only with no
workflow, Makefile, gate, job, or dependency change; expected CI duration change
is about 0-5 s from added Fortran and Python tests, within the observed
104-317 s host variance for the single `test (ubuntu-latest)` job, which remains
far below the 1,800 s timeout and the 1,440 s 80% threshold; the observed PR CI
job duration is recorded in the PR report. Falsifiers: any default terminal,
SVG, or HTML byte change when `--reference-metrics` is absent, any change to
arbitrary metric names, raw metric labels, or base-unit values by default, any
change to existing pinned hashes or assertions, any table entry label, unit,
axis label, or scale differing from the reference 10-entry table, any case or
unknown metric accepted under the flag, any memory value not divided by
`1048576` or counter/time value scaled under the flag, any chart, summary,
comparison, parametrized, subtitle, or bounds value not in display units, any
change to `--time-unit` chart bytes or millisecond summary label interaction,
any change to comparison/parametrized shared-metric diagnostics or missing
metric exit 1 schema behavior, any change to `bin/hyperfart` or any
`bench/*.json` hash, or any help, usage, compatibility, current-hash, or
artifact drift would refute the behavior and documentation claims; no such
mismatch was observed.

## Phase 5 increment 1 record: hyperfart-plot man page and shell completions

The phase 5 increment 1 documentation and packaging gap closed on branch
`phase-5-increment-1-plot-man-completions` from `main` at
`5575b682c2653055be17441578db3382552d3579` (merge
`44d2d369ba0b8f5f2b4b063420ff3de656f07709` for PR #99). The increment adds
`doc/hyperfart-plot.1`, `doc/completions/hyperfart-plot.bash`,
`doc/completions/hyperfart-plot.zsh`, and
`doc/completions/hyperfart-plot.fish`; updates only the `install` rules in
`Makefile`; extends `test/test_install.sh` and `test/verify_documentation.py`;
and updates `README.md`, `docs/usage.md`, `docs/FINDINGS.md` (F22),
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
binary, workflow, or benchmark artifact changes.

Before-state: `make install` installed six paths (`bin/hyperfart`,
`bin/hyperfart-plot`, `share/man/man1/hyperfart.1`, bash `hyperfart`, zsh
`_hyperfart`, fish `hyperfart.fish`); `grep -c hyperfart-plot doc/hyperfart.1
doc/completions/*` returned 0 for all four pre-existing files;
`./bin/hyperfart-plot --help` listed 29 distinct long options and short option
`-w`, with 0/29 long options and 0/1 short option covered by an installed plot
man page or completion; `test/test_install.sh` checked 6 files and 3 completion
syntaxes; `verify_documentation.py` reported 3 main-binary completions and no
plot documentation check.

Implementation and after-state: the install target now installs 10 files,
adding `$(PREFIX)/share/man/man1/hyperfart-plot.1`,
`$(PREFIX)/share/bash-completion/completions/hyperfart-plot`,
`$(PREFIX)/share/zsh/site-functions/_hyperfart-plot`, and
`$(PREFIX)/share/fish/vendor_completions.d/hyperfart-plot.fish` at mode 0644.
The man page contains `.TH HYPERFART-PLOT 1`, all 8 required sections (`NAME`,
`SYNOPSIS`, `DESCRIPTION`, `OPTIONS`, `EXIT STATUS`, `ENVIRONMENT`, `EXAMPLES`,
`SEE ALSO`), all 29 long options and `-w` with escaped hyphens, defaults,
validation, exit statuses, and opt-in `--reference-metrics` behavior;
ENVIRONMENT states that no environment variables are required for normal
operation. Each of the three completions exposes all 29 long options and `-w`,
option arguments, `--time-unit` values `second` and `millisecond`, `--sort-by`
value `median`, and file completion for input files, `--svg`, and `--html`.
Measured coverage after the change is 29/29 long options and 1/1 short option in
`doc/hyperfart-plot.1` and in each of the three plot completions. `make install`
under a temporary `DESTDIR` exits 0 and installs 10 files; `test/test_install.sh`
verifies all 10 installed files, modes (0755 binaries, 0644 docs), source-byte
equality, repeated-install idempotency for binaries and documentation, and
completion syntax checks for both main and plot completions with fish skipped
only because fish is not installed. `test/verify_documentation.py` preserves the
existing main-binary checks and adds a plot check that runs `hyperfart-plot
--help`, extracts the 29 long options and `-w`, verifies `.TH HYPERFART-PLOT 1`
and the 8 sections, and verifies each option in the plot man page and each plot
completion with the existing boundary-safe matcher and fish normalization.

Gates: `make clean && make build && make test` exited 0 in 75.75 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact,
including `passed: leak audit (11 cases)`, `ok: pty progress rendering, phases,
widths, and visibility`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, ...)`, `passed: python standard-library import gate (20
files, 213 imports: 206 stdlib, 7 local)`, and `ok: differential report
consistency: 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic)`. `./bin/test_plot` exited 0 in 0.00 s (0.0041 s measured)
with 1,609 `ok:` lines. `python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot`
exited 0 in 0.61 s with 86 `ok:` lines. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.06 s with `ok: markdown links and anchors: 7
files, 167 links, 142 anchors`, `ok: option list matches --help: 27 help options,
30 documented options, 3 documented exceptions`, `ok: man page and completions
match --help: 27 long options, 17 short options, 8 man sections, 3 completions`,
`ok: plot man page and completions match --help: 29 long options, 1 short
option, 8 man sections, 3 completions`, and `ok: differential report
consistency: 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic)`. `python3 test/test_probe_definitions.py` exited 0 in 0.04 s;
`python3 test/test_python_imports.py` exited 0 in 0.17 s (20 files, 213 imports:
206 stdlib, 7 local); `python3 test/test_python_imports.py bench` exited 0 in
0.07 s (8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s (2 binaries, 25 product source files); `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.05 s with 10 file checks and bash/zsh syntax
checks for both completion sets plus `skip: fish completion syntax (fish not
installed)`; `bash -n doc/completions/hyperfart-plot.bash` and `zsh -n
doc/completions/hyperfart-plot.zsh` exited 0; `fish -n
doc/completions/hyperfart-plot.fish` was not run because fish is not installed,
which is the existing documented skip condition; `git diff --check` exited 0 in
0.01 s.

Unchanged state and CI expectation: `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` remains 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`;
`STATE.md` remains 1,013 bytes sha256
`f5867d1796c0e692e5c9a8eaf9b6feb57158fed66a3cb5ea01494a1270eafa7e`; all 24
`bench/*.json` hashes are unchanged, including scoreboard `264ac8d...`,
accuracy `b696c5b...`, differential `a257e75...`, and current-tree baseline
`80be620...`. Compatibility counts remain 25 match/extension items, 11
deliberate divergences, and 9 accepted non-goals; F3 remains deferred, F4 and F10
open, F21 closed, and F22 closed. This increment changes documentation,
completion files, install rules, and test gates only; expected CI duration
change is about 0-5 s over the observed 104-317 s job range (post-merge PR #99
Ubuntu jobs 146 s and 142 s), far below the 1,800 s timeout and 1,440 s 80%
threshold. Falsifiers: any of the 29 `hyperfart-plot` long options or `-w`
missing from `doc/hyperfart-plot.1` or any of the three plot completions; any
missing `.TH HYPERFART-PLOT 1` or required section; `make install` installing
fewer or more than 10 files or wrong modes or bytes; any weakened existing
main-binary option, man, completion, link, anchor, probe, or syntax check; any
syntax failure in bash or zsh completions or an undocumented fish skip; any
change to `bin/hyperfart`, `bin/hyperfart-plot`, `STATE.md`, or any `bench/*.json`
hash; or any CI duration exceeding the threshold would refute these claims; no
such mismatch was observed.

## Phase 1 increment 2 record: scoreboard workload and artifact refresh

This increment ran on branch `phase-1-increment-2-scoreboard-workload` from
`main` at `abc72c649655ee10019111e9a6870e687f26dab2`. Changed files:
`bench/scoreboard-linux-x86_64.py`, `bench/scoreboard-linux-x86_64.json`,
`bench/accuracy-linux-x86_64.py`, `bench/accuracy-linux-x86_64.json`, `README.md`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`.
No product source, test, workflow, probe, `STATE.md`, `Makefile`, `doc/`,
shipped binary, or historical artifact changed.

Refreshed starting facts: HEAD was
`abc72c649655ee10019111e9a6870e687f26dab2` on clean `main...origin/main`; the
local branches merged into `main` were `main`,
`phase-1-increment-1-permission-denied-probes`,
`phase-4-increment-1-plot-divergence-guidance`, and
`phase-4-increment-2-user-doc-cleanup`; the three stale merged branches were
deleted with `git branch -d`, leaving local branches `main` and the active
increment branch. `STATE.md` was 511 bytes sha256
`32633169f7c365e8556a3b22f9f75e906ec4a61ba9dc6bc2c32f317610abf053` and
recorded merged PRs #101 through #103 with `Decisions: None` and
`Open findings: None`; F4 is closed, F3 deferred, F10 open, and `STATE.md` was
not edited. The F10 observed facts in `docs/FINDINGS.md` were updated to that
observed `STATE.md`, with F10 kept open. Shipped binaries matched the recorded
baseline: `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`. Prior
artifacts: scoreboard 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential 942,299 bytes sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`, and
baseline 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`.

Defined question and new workload: `full_report_two_commands_r10` asks whether,
on a non-debug multi-command full-style console report with two benchmark
blocks and the comparison and effect-size path, the candidate parent user-space
instruction and external wall advantage hold under the recorded conditions. It
was added to `WORKLOADS` with unique id `full_report_two_commands_r10`, args
`--warmup 1 --runs 10 --style full 'sleep 0.001' 'sleep 0.002'`, and no
export suffix. It fills the gap beyond the ten existing workloads because
`debug_report` uses debug mode with one command and the five export workloads
use `--style none`; none of the existing ten exercises the non-debug
two-command console report, comparison, and effect-size path. Preflight exited 0
for candidate and reference (22 preflight results, `all_exit_zero: true`), both
tools recorded all nine required dimensions as `measured`, two valgrind lackey
traces per tool and workload were recorded with the repeat determinism
comparison, and the row records n=10 scoreboard samples and 1 discarded external
warmup per tool. The recorded preflight exited 0 for all 22 results
(`all_exit_zero: true`), and the measured `full_report_two_commands_r10` row in
canonical artifact `6a41187...` records candidate parent instructions -70.54%
and wall -1.25% versus reference (candidate parent instructions 1,709,712.2 ±
53,036.3 versus reference 5,803,159.5 ± 10,476.2; candidate wall 0.041462079 ±
0.000913284 s versus reference 0.041987672 ± 0.000824312 s; n=10 samples per
tool); the workload is not redundant with `debug_report` or an export row.

Scoreboard command and result: `python3 bench/scoreboard-linux-x86_64.py --output
bench/scoreboard-linux-x86_64.json` ran from `2026-12-30T11:00:10Z` to
`2026-12-30T11:01:52Z` in 101.97 s, exited 0, wrote empty stdout and stderr,
and recorded `failures: []`, `aborted: false`, `abort_reason: null`,
`temporary_directory_removed: true`, `exit_status: 0`, eleven workloads (all
ten existing ids plus `full_report_two_commands_r10`),
`provenance.all_checks_passed: true`, candidate 398,416 bytes sha256
`395e9f09...`, and reference 1,390,536 bytes sha256 `81e263a2...`. The prior
scoreboard duration was 97.20 s and the script global budget is 900 s; the run
finished in 101.97 s with no workload timeout and no budget approach. Host,
toolchain, locale policy, binaries, sampling parameters, and build flags were
unchanged from the current-tree record: Solus 4.9 Serenity,
`Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9 9950X3D 16-Core,
32 logical CPUs, `MemTotal` 195,455,324 kB, `perf_event_paranoid=2`, GNU Fortran
(Solus) 15.2.1 20260604, gcc 15.2.1 20260604, GNU Make 4.4.1, file-5.48,
valgrind-3.28.1, perf 7.3.11, GNU Time 1.10, CPython 3.14.11, and effective
locale `LANG=en_DK.utf8`, `LC_NUMERIC=C`, `LC_ALL` unset. Host load average was
`1.24 1.19 1.10 2/4688 2557` before the run and `1.51 1.29 1.15 2/4825 13374`
after. Per-workload load averages were: `direct_true_r20` `1.24 1.19 1.10
3/4684 2935` to `1.38 1.22 1.11 3/4690 4460`; `direct_sleep005_r10` `1.38 1.22
1.11 3/4690 4460` to `1.34 1.22 1.12 2/4834 5424`; `shell_sleep005_r10` `1.34
1.22 1.12 2/4834 5424` to `1.47 1.27 1.14 2/4822 9721`; `parameter_scan_r2`
`1.47 1.27 1.14 2/4822 9721` to `1.51 1.29 1.14 3/4819 10223`; `export_json`
`1.51 1.29 1.14 3/4819 10223` to `1.51 1.29 1.14 3/4818 10461`; `export_csv`
`1.51 1.29 1.14 3/4818 10461` to `1.51 1.29 1.14 4/4817 10699`;
`export_markdown` `1.51 1.29 1.14 4/4817 10699` to `1.55 1.30 1.15 2/4809
10937`; `export_asciidoc` `1.55 1.30 1.15 2/4809 10937` to `1.55 1.30 1.15
2/4817 11175`; `export_orgmode` `1.55 1.30 1.15 2/4817 11175` to `1.55 1.30
1.15 3/4824 11413`; `debug_report` `1.55 1.30 1.15 3/4824 11413` to `1.55 1.30
1.15 2/4823 11618`; and `full_report_two_commands_r10` `1.55 1.30 1.15 2/4823
11618` to `1.51 1.29 1.15 3/4825 13374`.

New workload row and changed-row deltas. The new row records candidate parent
instructions 1,709,712.2 ± 53,036.3 versus reference 5,803,159.5 ± 10,476.2
(-70.54%) and candidate wall 0.041462079 ± 0.000913284 s versus reference
0.041987672 ± 0.000824312 s (-1.25%). Its candidate parent task-clock is
0.001254507 ± 0.000239813 s versus reference 0.001838735 ± 0.000408800 s, GNU
time peak RSS is 4,374,118.4 ± 1,295.3 B for both tools, parent syscall total is
731 versus 1,073, max fd is 7 versus 10, opened descriptor count is 128 versus
171, child process count is 22 versus 26, and two traces per tool record the
determinism comparison (candidate read 128/127 and write 15/16; reference
`clock_gettime` 135/144, `futex` 12/14, and `ioctl` 45/47; descriptor and child
fields identical). The new workload fills the measured non-debug two-command
console-report gap; its falsifier is a rerun under the recorded conditions with
candidate parent instructions at or above reference or candidate wall at or
above reference on this workload.

Existing-row before/after parent instructions (means with sample SD in
parentheses; percentages are new minus old divided by old) are:

| Workload | Candidate before (SD) | Candidate after (SD) | Δ cand | Reference before (SD) | Reference after (SD) | Δ ref |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 1,389,592.3 (56,253.2) | 1,396,561.6 (30,450.8) | +0.50% | 4,915,994.6 (9,912.4) | 4,916,213.2 (10,510.1) | +0.00% |
| `direct_sleep005_r10` | 1,014,542.2 (45,952.5) | 1,022,488.7 (25,883.9) | +0.78% | 3,080,510.2 (10,614.6) | 3,086,108.0 (6,861.5) | +0.18% |
| `shell_sleep005_r10` | 2,454,181.4 (44,968.4) | 2,384,763.3 (39,860.9) | -2.83% | 13,487,015.7 (33,042.4) | 13,464,278.0 (25,495.5) | -0.17% |
| `parameter_scan_r2` | 996,847.9 (19,453.8) | 993,115.4 (13,748.9) | -0.37% | 1,770,047.8 (6,500.7) | 1,773,123.1 (2,965.9) | +0.17% |
| `export_json` | 675,794.3 (11,342.0) | 674,007.5 (7,342.7) | -0.26% | 763,379.5 (2,992.5) | 762,787.9 (2,612.2) | -0.08% |
| `export_csv` | 540,213.3 (5,876.7) | 540,093.0 (6,891.0) | -0.02% | 724,680.4 (2,943.3) | 725,776.3 (2,301.4) | +0.15% |
| `export_markdown` | 507,140.7 (7,312.0) | 503,756.7 (6,474.1) | -0.67% | 703,320.6 (2,660.9) | 704,453.1 (2,321.8) | +0.16% |
| `export_asciidoc` | 502,160.3 (5,273.0) | 503,959.4 (4,875.9) | +0.36% | 703,723.2 (1,903.8) | 701,615.5 (3,202.6) | -0.30% |
| `export_orgmode` | 506,185.5 (6,622.0) | 504,046.1 (9,261.3) | -0.42% | 702,644.3 (3,213.1) | 702,495.9 (2,758.7) | -0.02% |
| `debug_report` | 964,369.8 (11.3) | 964,364.3 (1.2) | -0.00% | 992,843.3 (195.6) | 992,970.2 (494.3) | +0.01% |

Existing-row before/after external wall time (means with sample SD in seconds)
are:

| Workload | Candidate before (SD) | Candidate after (SD) | Δ cand | Reference before (SD) | Reference after (SD) | Δ ref |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 0.003997640 (0.000227698) | 0.003960196 (0.000166503) | -0.94% | 0.004373893 (0.000306636) | 0.004533928 (0.000332419) | +3.66% |
| `direct_sleep005_r10` | 0.556036494 (0.000198814) | 0.556462416 (0.000646009) | +0.08% | 0.556418645 (0.000252455) | 0.556657532 (0.000375809) | +0.04% |
| `shell_sleep005_r10` | 0.595678789 (0.001600400) | 0.591181919 (0.000755480) | -0.75% | 0.597037503 (0.002060427) | 0.592938433 (0.000809178) | -0.69% |
| `parameter_scan_r2` | 0.062156171 (0.000258568) | 0.062372763 (0.000233325) | +0.35% | 0.062314303 (0.000120887) | 0.063607547 (0.003506796) | +2.08% |
| `export_json` | 0.000683424 (0.000005472) | 0.000676857 (0.000069971) | -0.96% | 0.000729812 (0.000013106) | 0.000728065 (0.000085456) | -0.24% |
| `export_csv` | 0.000666528 (0.000007084) | 0.000782518 (0.000242843) | +17.40% | 0.000723748 (0.000015015) | 0.000706473 (0.000095822) | -2.39% |
| `export_markdown` | 0.000681741 (0.000015566) | 0.000658711 (0.000040816) | -3.38% | 0.000724949 (0.000027428) | 0.000681040 (0.000033470) | -6.06% |
| `export_asciidoc` | 0.000685549 (0.000018702) | 0.000677373 (0.000097166) | -1.19% | 0.000723882 (0.000025258) | 0.000727985 (0.000077764) | +0.57% |
| `export_orgmode` | 0.000674261 (0.000005134) | 0.000680425 (0.000055355) | +0.91% | 0.000725305 (0.000024429) | 0.000744618 (0.000078920) | +2.66% |
| `debug_report` | 0.000441862 (0.000022972) | 0.000464399 (0.000083804) | +5.10% | 0.000517578 (0.000014007) | 0.000531944 (0.000069949) | +2.78% |

After the refresh, candidate parent instructions are below reference on all
eleven workloads; candidate wall is below reference on ten of eleven. The
`export_csv` wall row is above reference at +10.76%: candidate mean 0.000782518
± 0.000242843 s versus reference 0.000706473 ± 0.000095822 s, with one
candidate sample at index 8 of 0.001414945 s; candidate median is 0.000689123 s
versus reference 0.000673538 s (+2.31%), and the candidate mean excluding the
maximum sample is 0.000712248 s (+0.82%). The refreshed GNU time peak-RSS rows
have candidate below reference on seven workloads (ratios 0.8551 to 0.9581),
equal on `direct_sleep005_r10` and `full_report_two_commands_r10` at
4,374,118.4 B each, and above on `parameter_scan_r2` by 1,228.8 B (0.57
candidate SD, 0.71 reference SD) and `shell_sleep005_r10` by 5,734.4 B (0.65
candidate SD, 0.78 reference SD). Export parent syscall counts remain above
reference on all five export rows (`export_json` 126 versus 120; the other four
125 versus 118 each), unchanged from the prior artifact. Existing-row changes
in the parent-instruction and wall columns are run-to-run variance, not
improvement claims.

Refreshed scoreboard artifact: `bench/scoreboard-linux-x86_64.json`, 2,686,532
bytes, sha256 `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`
(previous 2,405,268 bytes, sha256 `264ac8d0...`). The differential
`bench/differential-linux-x86_64.json` (942,299 bytes, sha256 `0b7d0c12...`),
baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json` (173,644 bytes,
sha256 `80be6206...`), and repeat artifacts
`bench/scoreboard-repeat-2-linux-x86_64.json` (2,406,579 bytes, sha256
`d1a9d6b5...`), `bench/scoreboard-repeat-3-linux-x86_64.json` (2,408,274 bytes,
sha256 `96b34bcf...`), `bench/accuracy-repeat-2-linux-x86_64.json` (759,335
bytes, sha256 `f7c999ed...`), and `bench/accuracy-repeat-3-linux-x86_64.json`
(760,542 bytes, sha256 `95702d5c...`) were re-hashed after the scoreboard run
and remain unchanged.

Accuracy command and result: before running accuracy, commit
`5f3a8f12ae1017cc540c0f8718892048013a4f23` recorded the scoreboard script,
refreshed scoreboard artifact, and the only `bench/accuracy-linux-x86_64.py`
change, which set `SCOREBOARD_SHA256` to
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24` and left
candidate and reference constants, checks, and schema unchanged. Then
`PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output
bench/accuracy-linux-x86_64.json` ran from `2026-12-30T11:02:36Z` to
`2026-12-30T11:03:21Z` in 45.24 s and exited 0, with empty stdout and stderr,
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, and `provenance.all_checks_passed: true`;
`PYTHONDONTWRITEBYTECODE=1` prevented an untracked `bench/__pycache__` from
soiling the captured worktree status, and the harness argv remained
`python3 bench/accuracy-linux-x86_64.py --output
bench/accuracy-linux-x86_64.json`. The artifact records
`observed_artifact_sha256` and `expected_artifact_sha256` both
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`,
`artifact_sha256_matches: true`, all six `host_baseline_status.checks` true
(`host_fields_present`, `candidate_provenance_present`,
`reference_provenance_present`, `candidate_sha256_matches`,
`candidate_size_matches`, `scoreboard_provenance_all_checks_passed`),
`satisfies_phase_2_host_baseline_refresh: true`,
`phase3_input.source_artifact_sha256`
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`,
`repo_head_commit_at_run_time`
`5f3a8f12ae1017cc540c0f8718892048013a4f23`, `repo_branch_at_run_time`
`phase-1-increment-2-scoreboard-workload`,
`repo_worktree_status_at_run_time: ""`, and
`repo_worktree_clean_at_run_time: true`. Accuracy host load was `2.76 1.61 1.26
4/4954 13457` before and `4.41 2.22 1.48 4/4909 14566` after. Refreshed accuracy
artifact: `bench/accuracy-linux-x86_64.json`, 760,789 bytes, sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546` (previous
760,301 bytes, sha256 `b696c5b5...`).

Baseline no-refresh evidence: the baseline artifact
`bench/baseline-phase-2-current-tree-linux-x86_64.json` remains 173,644 bytes
sha256 `80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`,
records `failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, candidate 398,416 bytes sha256 `395e9f09...`, reference
1,390,536 bytes sha256 `81e263a2...`, and reference provenance checks
`version_matches_expected: true`, `size_matches_expected: true`,
`sha256_matches_expected: true`, and `source_commit_matches_pin: true`. Because
the binaries are unchanged and the artifact provenance matches them, no
baseline refresh was performed and the baseline artifact was not modified. The
differential artifact also remains 942,299 bytes sha256 `0b7d0c12...`.

Findings changes: added open finding F23 for the refreshed `export_csv` wall
sign flip and candidate outlier, with reproducer pointer, trigger, status, and
closure criterion; F12 remains closed on `export_json` wall and instruction
evidence, and F17's accepted GNU time peak-RSS instrument limit still holds
with updated observed counts; F4 remains closed, F3 deferred, F10 open, and
`STATE.md` unchanged. Historical increment records, historical tables, old
hashes, and closed-finding closure evidence were preserved.

Acceptance gates: `make clean && make build && make test` exited 0 in 79 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit
marker `passed: leak audit (11 cases)`, the PTY marker `ok: pty progress
rendering, phases, widths, and visibility`, the install target marker `passed:
install target checks`, the runtime dependency marker `passed: runtime
dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1)`, the Python import marker `passed: python standard-library
import gate (20 files, 215 imports: 208 stdlib, 7 local)`, and the documentation
marker `ok: differential report consistency: 319 probes (233 match, 83 diverge,
3 unavailable, 0 nondeterministic)`. After the build, `bin/hyperfart` is 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` is 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.06 s with
7 files, 173 links, 149 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; plot 29 long options, 1 short option, 8 man sections, 3
completions; and 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic). `python3 test/test_probe_definitions.py` exited 0 in 0.04 s;
`python3 test/test_python_imports.py` exited 0 in 0.19 s (20 files, 215 imports:
208 stdlib, 7 local); `python3 test/test_python_imports.py bench` exited 0 in
0.07 s (8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s (2 binaries, 25 product source files); `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.05 s with the 10 installed-file mode and byte
checks, bash/zsh completion syntax checks, and `skip: fish completion syntax
(fish not installed)`; and `git diff --check` exited 0 in 0.01
s. Artifact checks confirm new scoreboard and accuracy artifacts have
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, and `provenance.all_checks_passed: true`; accuracy has all six
host-baseline checks true and `phase3_input.source_artifact_sha256`
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`; differential
remains 942,299 bytes sha256 `0b7d0c12...`; baseline remains 173,644 bytes sha256
`80be6206...`; repeat artifacts remain unchanged; and shipped binaries remain
unchanged.

Expected CI change is about 0-5 s because the scoreboard and accuracy scripts
are manual and CI runs only `make clean && make build && make test`; the
observed Ubuntu job duration is 135-149 s against the 1,800 s timeout and
1,440 s 80% threshold, within host variance. No workflow, Makefile, product
source, or test file changed.

Falsifiers: a rerun under the recorded conditions with candidate parent
instructions at or above reference on any of the eleven workloads would refute
the instruction sign statement; a rerun with candidate wall at or above
reference on more rows would narrow the wall statement, and the current
`export_csv` sign and outlier are recorded as F23 rather than hidden; any
baseline provenance mismatch against the unchanged binaries would refute the
no-refresh determination; any accuracy run failing a host-baseline check or
recording a different `phase3_input.source_artifact_sha256` would refute the
accuracy provenance statement; any scoreboard or accuracy failure, abort, or
removed-temporary-directory mismatch would refute the artifact validity
statement. Instrument limits: parent perf counters cover the parent user-space
process only; wall time includes Python spawn and wait overhead; GNU time
peak RSS has the inherited-parent floor; valgrind lackey syscall counts are
static counts with translation and cost distortion; the host is shared and the
record covers Linux x86_64 only; n=10 samples per workload and tool across
eleven workloads, and repeatability statements remain scoped to the unchanged
repeat artifacts and their ten workloads.

## Phase 1 increment 3 export_csv repeat and F23 disposition record

This increment ran on branch `phase-1-increment-3-export-csv-repeat` from `main`
at `0a31b79aaed664a8eaa3f43af9dd981d93ec3f54`. Changed files:
`bench/scoreboard-repeat-4-linux-x86_64.json` (new), `README.md`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`.
No product source, test, workflow, probe, shipped binary, script, canonical
artifact, historical artifact, repeat-2 or repeat-3 artifact, or `STATE.md`
changed.

Baseline verification: `main` was at `0a31b79aaed664a8eaa3f43af9dd981d93ec3f54`
with clean worktree. `STATE.md` was 307 bytes sha256
`f0980ece81a28f3af9dc4a8794b773b209533ab2ece205113fb417621e39cbf1`, recording
merged PR #104 (merge commit `3bbd120af7525e6d36651c957a97614a4b8e0aea`,
reviewed commit `d9cadda27f12f77303c1ae738a22a40fa50c3e05`, review message 1512),
`Decisions: None`, and `Open findings: None`. Shipped binaries were
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`. Canonical
artifacts were scoreboard `bench/scoreboard-linux-x86_64.json` (2,686,532
bytes, sha256
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`), accuracy
`bench/accuracy-linux-x86_64.json` (760,789 bytes, sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`), baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` (173,644 bytes, sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`), and
differential `bench/differential-linux-x86_64.json` (942,299 bytes, sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`). Scripts were
`bench/scoreboard-linux-x86_64.py` sha256
`94ea0d2317f867ba50b75d54e083c0944db01a4336c9b1a8270c0e8568faceab` and
`bench/accuracy-linux-x86_64.py` sha256
`031d0205f96117031fc0e09075197b9ccb5320031517b5449898a45f0cbde164`.
Historical repeat-2 and repeat-3 artifacts were unchanged.
`bench/scoreboard-repeat-4-linux-x86_64.json` was absent before the run.

Defined question: under the recorded shared host, unchanged binaries, and
default scoreboard parameters, does one 11-workload repeat measurement record
candidate `export_csv` wall mean at or below reference without a single-sample
outlier, and thus satisfy the F23 closure condition with the recorded architect
decision?

Command and conditions: the command ran once and was not rerun:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-repeat-4-linux-x86_64.json
```

`PYTHONDONTWRITEBYTECODE=1` prevented an untracked `bench/__pycache__`. The
recorded harness argv is `/usr/bin/python3 bench/scoreboard-linux-x86_64.py
--output bench/scoreboard-repeat-4-linux-x86_64.json`. The script recorded start
`2026-12-30T11:17:51Z`, end `2026-12-30T11:19:33Z`, duration 102.12 s in the
artifact (102.18 s by the wrapper clock), exit code 0, and empty stdout and
stderr. The artifact is `bench/scoreboard-repeat-4-linux-x86_64.json`, 2,685,395
bytes, sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`. It records
`failures: []`, `aborted: false`, `abort_reason: null`,
`temporary_directory_removed: true`, `exit_status: 0`, eleven workloads,
`provenance.all_checks_passed: true`, and 22 preflight results with
`all_exit_zero: true`. Candidate provenance records `bin/hyperfart` 398,416
bytes sha256 `395e9f09...` version `hyperfart 0.1.0`; reference provenance
records 1,390,536 bytes sha256 `81e263a2...`, `hyperfine 2.0.0`, pin
`c5161524980522320c7d3425e714cc0965a869a5`, clean source checkout, and build
`cargo +1.99.1 build --release --locked`. Sampling was n=10 samples and 1
discarded external warmup per workload and tool, 2 valgrind lackey traces per
workload and tool, 11 workloads, 30 s per-invocation timeout, 180 s workload
timeout, and 900 s global budget. All nine required dimensions recorded
`measured` for candidate and reference on all eleven workloads.

Conditions: unchanged shared host Solus 4.9 Serenity,
`Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9 9950X3D 16-Core,
32 logical CPUs, `MemTotal` 195,455,324 kB, `perf_event_paranoid=2`, unchanged
toolchain and locale policy, and build flags `-std=f2023 -Wall -Wextra -I src
-Os`. Host load average recorded in the artifact was
`2.27 3.17 2.71 10/4895 81` before the run and `2.45 3.24 2.80 3/4793 10898`
after. Per-workload load averages were: `direct_true_r20` `3.61 3.43 2.80
7/4884 459` to `3.61 3.43 2.80 3/4873 1984`; `direct_sleep005_r10` `3.61 3.43
2.80 3/4873 1984` to `4.03 3.62 2.89 2/4781 2948`; `shell_sleep005_r10` `4.03
3.62 2.89 2/4781 2948` to `2.77 3.34 2.83 2/4799 7245`; `parameter_scan_r2`
`2.77 3.34 2.83 2/4799 7245` to `2.63 3.30 2.82 2/4792 7747`; `export_json`
`2.63 3.30 2.82 2/4792 7747` to `2.63 3.30 2.82 2/4791 7985`; `export_csv`
`2.63 3.30 2.82 2/4791 7985` to `2.58 3.27 2.81 2/4786 8223`;
`export_markdown` `2.58 3.27 2.81 2/4786 8223` to `2.58 3.27 2.81 2/4786
8461`; `export_asciidoc` `2.58 3.27 2.81 2/4786 8461` to `2.58 3.27 2.81
2/4786 8699`; `export_orgmode` `2.58 3.27 2.81 2/4786 8699` to `2.58 3.27
2.81 2/4785 8937`; `debug_report` `2.58 3.27 2.81 2/4785 8937` to `2.58 3.27
2.81 2/4783 9142`; `full_report_two_commands_r10` `2.58 3.27 2.81 2/4783
9142` to `2.45 3.24 2.80 2/4793 10898`.

New workload `full_report_two_commands_r10` in repeat 4: candidate parent
instructions 1,716,524.0 ± 45,645.9 versus reference 5,839,194.3 ± 9,561.2
(-70.60%), candidate wall 0.041345797 ± 0.000205595 s versus reference
0.042304789 ± 0.000500211 s (-2.27%), candidate parent task-clock 0.0012111175
± 0.0002006858 s versus reference 0.0019487851 ± 0.0002121377 s, and two
valgrind lackey traces per tool. Candidate trace counts differ only in `read`
(128 versus 129; parent totals 731 versus 732) while reference traces are
identical (1,079 each); descriptor high-water and child process counts are
identical across traces for both tools.

`export_csv` wall samples and summary, candidate:

| Tool | Wall samples by index 0 through 9 (s) | Mean (s) | Sample SD (s) | Median (s) | Min (s) | Max (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| candidate | 0.000709417, 0.000651587, 0.000602608, 0.000598488, 0.000623657, 0.000632767, 0.000612818, 0.000700977, 0.000584167, 0.000590678 | 0.0006307164 | 0.0000441449 | 0.0006182375 | 0.000584167 | 0.000709417 |
| reference | 0.000725777, 0.000672147, 0.000756167, 0.000642717, 0.000627258, 0.000662407, 0.000633408, 0.000684847, 0.000659427, 0.000658077 | 0.0006722232 | 0.0000407339 | 0.000660917 | 0.000627258 | 0.000756167 |

The candidate maximum sample is 0.000709417 s, 0.000078701 s above the candidate
mean and 1.78 sample SD above it; the candidate range is 0.000125250 s versus
reference 0.000128909 s. Excluding the maximum candidate sample leaves nine
samples with mean `M` = 0.0006219719 s.

F23 condition values and evaluation: `C` = candidate `export_csv` wall mean =
0.0006307164 s; `R` = reference `export_csv` wall mean = 0.0006722232 s; `M` =
candidate `export_csv` wall mean excluding the maximum candidate sample =
0.0006219719 s. `C <= R` is true (`C - R` = -0.000041508 s, -6.17%), and
`M <= R` is true (`M - R` = -0.000050251 s, -7.48%). Both parts hold, so the
F23 condition holds.

Disposition: the architect decision dated 2026-12-30 accepts the canonical
`6a41187...` `export_csv` wall difference as not reproduced run-to-run variance
under the recorded conditions, and F23 is closed with this repeat-4 evidence,
condition values, and artifact hash. F10 is the remaining open finding. The
canonical scoreboard artifact and its reported row remain unchanged; the record
continues to state plainly that canonical candidate wall is below reference on
ten of eleven workloads with `export_csv` above at +10.76% and one candidate
sample at 0.001414945 s, and that repeat 4 records the `export_csv` row at or
below reference without a single-sample outlier.

Shared ten-row and new-row comparison with canonical artifact `6a41187...`.
These are a second measurement under the recorded conditions, not an improvement
claim; Δ cand and Δ ref are repeat-4 minus canonical divided by canonical, and
Repeat-4 Δ vs reference is candidate minus reference divided by reference in
repeat 4. Parent instructions:

| Workload | Canonical candidate ± SD | Repeat-4 candidate ± SD | Δ cand | Canonical reference ± SD | Repeat-4 reference ± SD | Δ ref | Repeat-4 Δ vs reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 1,396,561.6 ± 30,450.8 | 1,403,732.8 ± 29,183.8 | +0.51% | 4,916,213.2 ± 10,510.1 | 4,947,750.5 ± 10,762.9 | +0.64% | -71.63% |
| `direct_sleep005_r10` | 1,022,488.7 ± 25,883.9 | 1,013,856.3 ± 18,189.6 | -0.84% | 3,086,108.0 ± 6,861.5 | 3,095,591.0 ± 7,027.9 | +0.31% | -67.25% |
| `shell_sleep005_r10` | 2,384,763.3 ± 39,860.9 | 2,458,203.9 ± 64,140.7 | +3.08% | 13,464,278.0 ± 25,495.5 | 13,541,407.2 ± 32,271.3 | +0.57% | -81.85% |
| `parameter_scan_r2` | 993,115.4 ± 13,748.9 | 997,989.9 ± 16,824.1 | +0.49% | 1,773,123.1 ± 2,965.9 | 1,776,002.8 ± 4,956.9 | +0.16% | -43.81% |
| `export_json` | 674,007.5 ± 7,342.7 | 674,539.8 ± 10,909.8 | +0.08% | 762,787.9 ± 2,612.2 | 762,888.0 ± 2,853.4 | +0.01% | -11.58% |
| `export_csv` | 540,093.0 ± 6,891.0 | 545,818.7 ± 5,917.7 | +1.06% | 725,776.3 ± 2,301.4 | 727,481.2 ± 2,594.9 | +0.23% | -24.97% |
| `export_markdown` | 503,756.7 ± 6,474.1 | 505,619.1 ± 7,912.0 | +0.37% | 704,453.1 ± 2,321.8 | 706,290.9 ± 1,772.0 | +0.26% | -28.41% |
| `export_asciidoc` | 503,959.4 ± 4,875.9 | 504,059.3 ± 5,955.0 | +0.02% | 701,615.5 ± 3,202.6 | 703,252.3 ± 2,298.0 | +0.23% | -28.32% |
| `export_orgmode` | 504,046.1 ± 9,261.3 | 505,398.9 ± 7,525.1 | +0.27% | 702,495.9 ± 2,758.7 | 705,300.4 ± 2,825.6 | +0.40% | -28.34% |
| `debug_report` | 964,364.3 ± 1.2 | 964,815.4 ± 11.1 | +0.05% | 992,970.2 ± 494.3 | 993,250.4 ± 411.5 | +0.03% | -2.86% |
| `full_report_two_commands_r10` | 1,709,712.2 ± 53,036.3 | 1,716,524.0 ± 45,645.9 | +0.40% | 5,803,159.5 ± 10,476.2 | 5,839,194.3 ± 9,561.2 | +0.62% | -70.60% |

Wall time:

| Workload | Canonical candidate ± SD (s) | Repeat-4 candidate ± SD (s) | Δ cand | Canonical reference ± SD (s) | Repeat-4 reference ± SD (s) | Δ ref | Repeat-4 Δ vs reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 0.003960196 ± 0.000166503 | 0.004202439 ± 0.000124198 | +6.12% | 0.004533928 ± 0.000332419 | 0.004828890 ± 0.000394752 | +6.51% | -12.97% |
| `direct_sleep005_r10` | 0.556462416 ± 0.000646009 | 0.556798117 ± 0.001125896 | +0.06% | 0.556657532 ± 0.000375809 | 0.558404651 ± 0.005282355 | +0.31% | -0.29% |
| `shell_sleep005_r10` | 0.591181919 ± 0.000755480 | 0.592119719 ± 0.002072609 | +0.16% | 0.592938433 ± 0.000809178 | 0.593205820 ± 0.000896085 | +0.05% | -0.18% |
| `parameter_scan_r2` | 0.062372763 ± 0.000233325 | 0.062530051 ± 0.000179761 | +0.25% | 0.063607547 ± 0.003506796 | 0.062739877 ± 0.000157899 | -1.36% | -0.33% |
| `export_json` | 0.000676857 ± 0.000069971 | 0.000671558 ± 0.000039691 | -0.78% | 0.000728065 ± 0.000085456 | 0.000752485 ± 0.000077535 | +3.35% | -10.75% |
| `export_csv` | 0.000782518 ± 0.000242843 | 0.000630716 ± 0.000044145 | -19.40% | 0.000706473 ± 0.000095822 | 0.000672223 ± 0.000040734 | -4.85% | -6.17% |
| `export_markdown` | 0.000658711 ± 0.000040816 | 0.000650201 ± 0.000038554 | -1.29% | 0.000681040 ± 0.000033470 | 0.000713804 ± 0.000057287 | +4.81% | -8.91% |
| `export_asciidoc` | 0.000677373 ± 0.000097166 | 0.000619055 ± 0.000045632 | -8.61% | 0.000727985 ± 0.000077764 | 0.000723483 ± 0.000136007 | -0.62% | -14.43% |
| `export_orgmode` | 0.000680425 ± 0.000055355 | 0.000643889 ± 0.000040862 | -5.37% | 0.000744618 ± 0.000078920 | 0.000667250 ± 0.000026358 | -10.39% | -3.50% |
| `debug_report` | 0.000464399 ± 0.000083804 | 0.000447718 ± 0.000038185 | -3.59% | 0.000531944 ± 0.000069949 | 0.000520015 ± 0.000048056 | -2.24% | -13.90% |
| `full_report_two_commands_r10` | 0.041462079 ± 0.000913284 | 0.041345797 ± 0.000205595 | -0.28% | 0.041987672 ± 0.000824312 | 0.042304789 ± 0.000500211 | +0.76% | -2.27% |

In repeat 4 candidate parent instructions are below reference on all eleven
workloads and candidate wall is below reference on all eleven workloads;
changes from the canonical artifact column are run-to-run variance in this
second measurement, not improvement claims.

Feasibility sentence correction: in the Phase 1 increment 2 record under
"Defined question and new workload", the unrecorded sentence beginning "The
quick feasibility check on both binaries exited 0 and showed candidate parent
instructions well below reference with low wall variance;" was replaced with a
citation to the recorded preflight (`all_exit_zero: true` over the 22 results)
and the measured `full_report_two_commands_r10` row in canonical artifact
`6a41187...` (candidate parent instructions -70.54% and wall -1.25%, n=10
samples per tool with the recorded sample SDs). No other numbers, hashes, or
historical text in that record changed.

Findings changes: F23 is closed with the repeat-4 artifact hash, condition values
`C`, `R`, and `M`, and the 2026-12-30 architect decision; Scope notes record F10
as the remaining open finding and observe `STATE.md` at 307 bytes sha256
`f0980e...`. The F10 row received only the authorized current-pointer
correction to the observed `STATE.md` facts and open-finding status; its closure
criterion and all other finding rows are unchanged. Live text in
`README.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and
`docs/FINDINGS.md` states F23 closed and F10 the remaining open finding, keeps
the canonical artifact and its +10.76% `export_csv` row unchanged, and keeps
repeat-2 and repeat-3 scoped to their unchanged ten-workload artifacts while
distinguishing the new 11-workload repeat-4 artifact.

Housekeeping: `git branch --merged main` listed `main`,
`phase-1-increment-2-scoreboard-workload`, and the active increment branch;
`git branch -d phase-1-increment-2-scoreboard-workload` deleted the merged
branch (was `d9cadda`), leaving local branches `main` and
`phase-1-increment-3-export-csv-repeat`. No remote branch or remote-tracking
ref was changed.

Acceptance gates: `make clean && make build && make test` exited 0 in 74.87 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit marker
`passed: leak audit (11 cases)`, the PTY marker `ok: pty progress rendering,
phases, widths, and visibility`, the install target marker `passed: install
target checks`, the runtime dependency marker `passed: runtime dependency gate
(2 binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, the
Python import marker `passed: python standard-library import gate (20 files, 215
imports: 208 stdlib, 7 local)`, and the documentation marker `ok: differential
report consistency: 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic)` and `ok: markdown links and anchors: 7 files, 179 links, 155
anchors`. After the build, `bin/hyperfart` is 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` is 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.06 s with 7
files, 179 links, 155 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; plot 29 long options, 1 short option, 8 man sections, 3
completions; and 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic). `python3 test/test_probe_definitions.py` exited 0 in 0.04 s
with `ok: automatic-unit report probes use stable sleep workloads`; `python3
test/test_python_imports.py` exited 0 in 0.19 s (20 files, 215 imports: 208
stdlib, 7 local); `python3 test/test_python_imports.py bench` exited 0 in 0.08 s
(8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s (2 binaries, 25 product source files); `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.05 s with 10 installed-file mode and byte checks,
repeat-install idempotency, bash/zsh completion syntax checks, and `skip: fish
completion syntax (fish not installed)`; and `git diff --check` exited 0 in 0.01
s. New repeat-4 artifact checks: `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, `exit_status: 0`,
`provenance.all_checks_passed: true`, 11 workloads, candidate and reference
provenance matching the unchanged binaries, 22 preflight results with
`all_exit_zero: true`, n=10 samples and 1 discarded warmup per tool, two valgrind
traces per tool and workload, and `check_artifact_structure` returned an empty
error list. Unchanged artifact checks: canonical scoreboard 2,686,532 bytes
sha256 `6a411878...`; canonical accuracy 760,789 bytes sha256 `9aaf1c7e...`;
baseline 173,644 bytes sha256 `80be6206...`; differential 942,299 bytes sha256
`0b7d0c12...`; repeat-2/3 scoreboard and accuracy hashes unchanged; shipped
binaries unchanged; `bench/scoreboard-linux-x86_64.py` and
`bench/accuracy-linux-x86_64.py` hashes unchanged; `STATE.md` unchanged at 307
bytes sha256 `f0980ece...`.

Unchanged hashes after the run: canonical scoreboard 2,686,532 bytes sha256
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`; canonical
accuracy 760,789 bytes sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`; baseline
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`;
differential 942,299 bytes sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`; repeat-2
scoreboard 2,406,579 bytes sha256 `d1a9d6b5...`; repeat-3 scoreboard 2,408,274
bytes sha256 `96b34bcf...`; repeat-2 accuracy 759,335 bytes sha256 `f7c999ed...`;
repeat-3 accuracy 760,542 bytes sha256 `95702d5c...`; shipped binaries
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`; scripts
`bench/scoreboard-linux-x86_64.py` sha256
`94ea0d2317f867ba50b75d54e083c0944db01a4336c9b1a8270c0e8568faceab` and
`bench/accuracy-linux-x86_64.py` sha256
`031d0205f96117031fc0e09075197b9ccb5320031517b5449898a45f0cbde164`; and
`STATE.md` 307 bytes sha256
`f0980ece81a28f3af9dc4a8794b773b209533ab2ece205113fb417621e39cbf1`.

Falsifiers: a repeat-4 artifact with `C > R` or `M > R`, a failed provenance or
structure check, a recorded workload timeout, an abort, a non-empty `failures`
list, or a candidate maximum sample that drives the mean above reference would
refute the F23 closure condition; any changed canonical or historical artifact
hash, binary hash, script hash, or `STATE.md` hash would refute the unchanged
baseline statement. Limits: this is one additional 11-workload scoreboard run on
the same shared Linux x86_64 host with n=10 samples per workload and tool; wall
time includes Python spawn and wait overhead; parent perf counters cover the
parent user-space process only; GNU time peak RSS has the inherited-parent floor;
valgrind lackey syscall counts are static counts with translation and cost
distortion; the comparison with the canonical artifact is a second measurement
under the recorded conditions and supports no general superiority claim.

Expected CI change is about 0 s because the repeat run is manual and no product
source, test, workflow, script, or Makefile change occurred; the observed PR CI
job duration is recorded in the implementer report or left pending with the run
state.

## Phase 1 increment 4 record: differential divergence classification gate

This increment ran on branch `phase-1-increment-4-divergence-classification-gate`
from `main` at `b04ebe683f24bcb6242bf3fda1438d60801d681b`. Changed files:
`test/differential_divergence_classification.json` (new),
`test/verify_documentation.py`, `docs/compatibility.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
workflow, probe script, shipped binary, bench script, canonical artifact,
historical artifact, repeat-2, repeat-3, or repeat-4 artifact, `Makefile`,
`doc/`, `README.md`, `docs/FINDINGS.md`, or `STATE.md` changed.

Baseline verification: `main` was at
`b04ebe683f24bcb6242bf3fda1438d60801d681b` with clean worktree. `STATE.md` was
409 bytes sha256
`73b7ade580e62e83d5150722448fa6f4ed36ab2d961a31bf1a6172c93c1911ae`, recording
merged PR #104 and PR #105, `Decisions: None`, and `Open findings: None`.
Shipped binaries were `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`. Canonical
artifacts were scoreboard `bench/scoreboard-linux-x86_64.json` 2,686,532 bytes
sha256 `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`,
accuracy `bench/accuracy-linux-x86_64.json` 760,789 bytes sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`, repeat-4
`bench/scoreboard-repeat-4-linux-x86_64.json` 2,685,395 bytes sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`, baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`, and
differential `bench/differential-linux-x86_64.json` 942,299 bytes sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`. The
differential report recorded 319 probes: 233 match, 83 diverge, 3 unavailable,
and 0 nondeterministic; the 83 diverging probes by area were cli 24, exits 12,
exports 12, failures 3, guards 1, lifecycle 2, metrics 4, parameters 1, report
17, and runs 7.

Auditor-verified gap: `test/verify_documentation.py` checked differential report
schema, status and area counts, and reference metadata but did not classify
diverging probes; the 83 divergences were recorded only in prose in
`docs/compatibility.md`. The 37 program-identity divergences were described
under CLI and parsing, but `docs/compatibility.md` had no explicit-exception
bullet for them under `## Explicit compatibility exceptions`.
`test/test_probe_definitions.py` checked automatic-unit probe definitions and
the permission-denied probes and did not classify divergences.

Classification mapping: `test/differential_divergence_classification.json` has
schema marker `differential-divergence-classification/v1`, report path
`bench/differential-linux-x86_64.json`, exception source `docs/compatibility.md`,
four class entries, and 83 probe entries. Each class entry records `label`,
`doc_markers`, `owner`, `reproducer`, `trigger`, and `status`. The four classes
and assignment counts are:

| Class | Assignments | Documented marker or markers |
| --- | ---: | --- |
| `program_identity` | 37 | `**Program identity in help, version, usage lines, and the guard example.**` |
| `json_metadata_identity` | 24 | `**JSON metadata identity.**` |
| `retained_console_lines` | 38 | `**Retained confidence interval and Cohen's d in the console report.**` and `**Retained outlier counts in the console report.**` |
| `decimal_parameter_scan` | 1 | `**12-decimal parameter scan range.**` |

The 37 `program_identity` probes are the help, version, usage-line, and guard
group. The 24 `json_metadata_identity` assignments are the 23 `out.json`
file-effect probes plus `export_stdout_json`. The 38 `retained_console_lines`
assignments are the 21 retained-only probes, the 16 non-debug JSON file-effect
probes, and `export_stdout_json`. The 16 non-debug JSON file-effect probes and
`export_stdout_json` map to both `json_metadata_identity` and
`retained_console_lines`; the other probes map to one class. The four mapped
classes cover 83 unique diverging probe IDs with no unknown IDs.

Gate behavior: `check_differential_divergence_classification` in
`test/verify_documentation.py` is called from `main` after
`check_differential_report`. It parses the classification file and the
differential report and fails when the classification file is missing,
unreadable, not a JSON object, or lacks the schema marker, report path,
exception source, `classes` object, or `probes` object; when a `diverge` probe
has no classification entry; when a mapping is empty, non-list, repeats a
class, or names an unknown class; when a mapped probe is absent from the report
or no longer has status `diverge`; when a declared class is unused, lacks a
required field, has a non-string or empty metadata value, or has an empty
`doc_markers` list; and when any class doc marker is absent from
`docs/compatibility.md`. Existing checks and failure paths are unchanged. The
pass line is `ok: differential divergence classification: 83 diverging probes,
4 exception classes`; failures print `FAIL:` lines and return 1 through the
existing failure handling. Temporary mutation checks restored the original
file and confirmed exit 1 naming each fault for a stale match-probe mapping
`cli_double_dash`, an absent probe `not_a_probe`, an unknown class
`bogus_class`, a missing exception marker, a missing `owner` field, and an
unused class.

Fail-on-old-state evidence:

1. With the new check present and
   `test/differential_divergence_classification.json` absent, `python3
   test/verify_documentation.py ./bin/hyperfart` exited 1 in 0.060 s with
   existing checks passing and:
   `FAIL: could not parse test/differential_divergence_classification.json:
   [Errno 2] No such file or directory:
   '/home/hakim/Projects/ai/vibe/hyperfart/test/differential_divergence_classification.json'`
   followed by `failed: 1 check(s) failed`.
2. After adding the mapping, the same command exited 0 in 0.063 s with
   `ok: differential divergence classification: 83 diverging probes, 4
   exception classes`.
3. Removing the `param_scan_decimal_12_places` entry from a temporary working
   copy and running the same command exited 1 with
   `FAIL: class 'decimal_parameter_scan' is declared but not used by any
   probe` and `FAIL: diverging probe 'param_scan_decimal_12_places' has no
   classification mapping`, followed by `failed: 2 check(s) failed`. Restoring
   the entry and rerunning returned exit 0 with the classification pass line
   and left the file sha256
   `62b518fb7cc54921590556f64a0be3b8eabf1cf3e7b2ff3c6efb5f40915c88c9`
   unchanged; no temporary file remains.

Program-identity exception correction: `docs/compatibility.md` adds the
explicit-exception bullet `**Program identity in help, version, usage lines,
and the guard example.**` with scope, rationale, all 37 probe IDs, tests
`test_cli.f90` and `test/cli_tests.sh`, and the falsifier that any help,
version, usage, or guard difference beyond the hyperfart/hyperfine identity
wording described in the scope would refute it. The report summary adds the
live sentence that every `diverge` probe is mapped in
`test/differential_divergence_classification.json` and checked by
`test/verify_documentation.py` against the explicit-exception markers in
`docs/compatibility.md`, and that missing, stale, or unknown mappings fail the
gate. Existing exception bullets and compatibility facts are unchanged.

Acceptance gates: `make clean && make build && make test` exited 0 in 74.38 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit
marker `passed: leak audit (11 cases)`, the PTY marker `ok: pty progress
rendering, phases, widths, and visibility`, the install target marker `passed:
install target checks`, the runtime dependency marker `passed: runtime
dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1)`, the Python import marker `passed: python standard-library
import gate (20 files, 215 imports: 208 stdlib, 7 local)`, the markdown marker
`ok: markdown links and anchors: 7 files, 180 links, 156 anchors`, the
differential marker `ok: differential report consistency: 319 probes (233
match, 83 diverge, 3 unavailable, 0 nondeterministic)`, and the classification
marker `ok: differential divergence classification: 83 diverging probes, 4
exception classes`. After the build, `bin/hyperfart` remained 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remained 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.065 s with
7 files, 180 links, 156 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; plot 29 long options, 1 short option, 8 man sections, 3
completions; 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic); and `differential divergence classification: 83 diverging
probes, 4 exception classes`. `python3 test/test_probe_definitions.py` exited 0
in 0.039 s with `ok: automatic-unit report probes use stable sleep workloads`.
`python3 test/test_python_imports.py` exited 0 in 0.172 s (20 files, 215
imports: 208 stdlib, 7 local); `python3 test/test_python_imports.py bench`
exited 0 in 0.071 s (8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.023 s (2 binaries, 25 product source files); `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.050 s with 10 installed-file mode and byte
checks, repeat-install idempotency, bash and zsh completion syntax checks, and
`skip: fish completion syntax (fish not installed)`; and `git diff --check`
exited 0 in 0.005 s. The documentation gate file changed from 519 to 810 lines
and sha256 `df1edf35ea0ffcc2ae0ffcba9bf52120328e987ab6ab4a7ace5132ef2a6a3240`;
the new classification file is 10,087 bytes sha256
`62b518fb7cc54921590556f64a0be3b8eabf1cf3e7b2ff3c6efb5f40915c88c9`.

Unchanged hashes after the increment: canonical scoreboard 2,686,532 bytes
sha256 `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`;
canonical accuracy 760,789 bytes sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`; repeat-4
scoreboard 2,685,395 bytes sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`; baseline
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`;
differential 942,299 bytes sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215` with 319
probes (233 match, 83 diverge, 3 unavailable, 0 nondeterministic); repeat-2
scoreboard sha256 `d1a9d6b5...`; repeat-3 scoreboard sha256 `96b34bcf...`;
repeat-2 accuracy sha256 `f7c999ed...`; repeat-3 accuracy sha256 `95702d5c...`;
binaries `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`; bench
scripts `bench/scoreboard-linux-x86_64.py` sha256
`94ea0d2317f867ba50b75d54e083c0944db01a4336c9b1a8270c0e8568faceab` and
`bench/accuracy-linux-x86_64.py` sha256
`031d0205f96117031fc0e09075197b9ccb5320031517b5449898a45f0cbde164`; and
`STATE.md` 409 bytes sha256
`73b7ade580e62e83d5150722448fa6f4ed36ab2d961a31bf1a6172c93c1911ae`.

Expected CI change is about 0 to 2 s: the new classification check adds one
small JSON read and mapping validation inside the existing
`test/verify_documentation.py` run, and the local documentation check took
0.065 s. Recent Ubuntu jobs ran 113 to 146 s against the 1,800 s timeout with
the 1,440 s 80% threshold, so the change remains within host variance; the
observed PR CI job duration is recorded in the implementer report or left
pending with the run state.

Findings changes: none. F3 remains deferred with its restore condition, F10
remains open, and F23 remains closed; `docs/FINDINGS.md` was not edited and
`STATE.md` was not edited.

Housekeeping: `git branch --merged main` listed `main`,
`phase-1-increment-3-export-csv-repeat`, and the active increment branch;
`git branch -d phase-1-increment-3-export-csv-repeat` deleted the merged branch
(was `d62c29038f7dea07384c044d3026825d32832db7`), leaving local branches `main`
and `phase-1-increment-4-divergence-classification-gate`. No remote branch or
remote-tracking ref was changed.

Falsifiers: any `diverge` probe without a mapping, any mapped probe absent from
the report or not in status `diverge`, any empty or unknown class mapping, any
unused class, any missing or non-string class metadata, any class marker absent
from `docs/compatibility.md`, or a missing classification file would refute the
gate claim; any changed canonical, historical, repeat, or differential artifact
hash, binary hash, script hash, or `STATE.md` hash would refute the unchanged
baseline statement; and a mapping that does not match the documented
compatibility groups would refute the classification record. Limits: the gate
checks mapping structure and that each class marker is present in
`docs/compatibility.md`; it does not rerun the differential probes or verify
that each probe's runtime output matches its mapped cause, and the `owner`,
`reproducer`, and `trigger` metadata are checked as non-empty strings. The
mapping is derived from the committed differential report and the documented
groups in `docs/compatibility.md`, not from an unrecorded rerun.

## Increment record: hyperfart-plot leak audit coverage and main-state teardown

This increment runs on branch `increment-plot-leak-audit` from `main` at
`5ad5ef94b0e76eb520db673e66ca876f15b52b82`. The changed files are
`test/leak_audit.sh`, `Makefile`, `src/hyperfart_plot.f90`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. `STATE.md`,
`bench/**`, `.github/workflows/ci.yml`, `test/test_hyperfart_plot.py`, and
`test/test_plot.f90` are unchanged; `docs/FINDINGS.md` is unchanged because no
tracked finding was opened or closed.

`test/leak_audit.sh` keeps the 11 `hyperfart` cases and their assertions and
adds 16 generated-fixture `hyperfart-plot` cases: `--version`, `--help`, basic
schema-2 summary, `--histogram`, `--progression`, `--whisker --sort-by median`,
`--percentiles`, `--comparison` across two files with matching command lists,
`--parametrized`, `--svg`, `--html`, invalid option and invalid value exits 2,
missing file, malformed JSON, and unsupported schema exits 1. It fails when a
supplied binary is missing, unreadable, or not executable, or when a fixture
cannot be created. `Makefile` invokes
`sh test/leak_audit.sh ./$(BIN_DIR)/hyperfart ./$(BIN_DIR)/hyperfart-plot` when
valgrind is available.

Red evidence: on the saved pre-increment `bin/hyperfart-plot` (253,784 bytes,
sha256 `42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`),
`sh test/leak_audit.sh ./bin/hyperfart /tmp/hyperfart-plot-baseline` exited 1
with 45 failed assertions over 27 cases. `plot-summary` exited 99 and reported
`definitely lost 1493 bytes in 10 blocks` and `indirectly lost 1026 bytes in 20
blocks`; `plot-comparison` reported 1,693 definitely lost in 10 blocks and 2,054
indirectly lost in 40 blocks; `plot-svg` and `plot-html` reported 1,586 and
1,589 definitely lost in 11 blocks; `plot-missing-file`, `plot-malformed-json`,
and `plot-unsupported-schema` reported 1 byte definitely lost in 1 block and
exit 99. The measured allocation origins were main-program allocatable
variables in `src/hyperfart_plot.f90` and components parsed by
`src/plot_json.f90`.

Green evidence: `src/hyperfart_plot.f90` adds `release_state`, which deallocates
the main-owned allocatable arrays, deferred-length strings, and allocatable
components of `comparison` and `parametrized`; it runs before every
`exit_with_code` and at normal completion.
`sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 8.31 s
with all 27 cases logging `ok` and summary
`passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)`. Falsifier:
any nonzero definite, indirect, or possible loss, newly opened descriptor,
nonzero memcheck error summary, or changed deterministic output or exit status.

Output parity: the saved pre-increment and post-change `bin/hyperfart-plot`
matched on exit status, stdout bytes, and stderr bytes for 16 deterministic cases
(`--version`, `--help`, summary, histogram, progression, whisker sorted,
percentiles, comparison, parametrized, SVG, HTML, invalid option, invalid value,
missing file, malformed JSON, unsupported schema); the SVG (5,729 bytes) and
HTML (5,841 bytes) chart files were byte-identical.

## Phase 1 increment 5 record: repeatability record completion and F24 disposition

This documentation increment ran on branch
`phase-1-increment-5-repeatability-record` at
`1973e4a001994db9f8c5d831b747225722e7a089` with a clean worktree, two prior
artifact commits `f38890c` and `1973e4a0`, and no pull request. Changed files:
`README.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and
`docs/FINDINGS.md`. No scoreboard or accuracy rerun, new artifact, existing
artifact edit, script, source, test, workflow, `Makefile`, `doc/`, `STATE.md`,
or branch deletion occurred. The four new artifacts were committed before this
documentation increment:
`bench/accuracy-repeat-4-linux-x86_64.json`,
`bench/scoreboard-repeat-5-linux-x86_64.json`,
`bench/accuracy-repeat-5-linux-x86_64.json`, and
`bench/scoreboard-repeat-6-linux-x86_64.json`. The canonical artifacts and the
repeat-2, repeat-3, and repeat-4 artifacts remain unchanged.

Commands that produced the four new artifacts:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-repeat-4-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-repeat-5-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-repeat-5-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-repeat-6-linux-x86_64.json
```

`PYTHONDONTWRITEBYTECODE=1` prevented an untracked `bench/__pycache__` from
soiling the worktree status captured by the accuracy script; script argv,
default parameters, and workloads are unchanged. Defined question: under the
recorded shared host, unchanged binaries, and default script parameters, what
are the four-run scoreboard means and signs over the eleven-workload set, what
are the three-run accuracy means and signed-error directions over the
current-hash runs, and does the predeclared wall-flip rule fire on any row?
Variance definitions: across-run variance is the sample variance of the four
full-run scoreboard means (n = 4, divisor 3) or the three full-run accuracy
means (n = 3, divisor 2); cross-run mean, sample standard deviation, minimum,
maximum, and range use those run means. Within-run variance and sample standard
deviation remain the artifact's n = 10 scoreboard values or the invocation and
all-sample values recorded in the accuracy artifact. Four scoreboard runs and
three accuracy runs on one shared Linux x86_64 host under the recorded
conditions do not support a general superiority claim.

Conditions common to the seven artifacts in the cross-run tables: host Solus 4.9
Serenity, `Linux 7.3.8-378.current x86_64 GNU/Linux`, glibc 2.44, AMD Ryzen 9
9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB,
`perf_event_paranoid=2`, and shared-host load per run below. Toolchain: GNU
Fortran (Solus) 15.2.1 20260604, gcc (Solus) 15.2.1 20260604, GNU Make 4.4.1,
file-5.48, valgrind-3.28.1, perf 7.3.11, GNU Time 1.10, and CPython 3.14.11.
Locale: `LANG=en_DK.utf8`, `LC_NUMERIC=C`, `LC_ALL` unset, and other `LC_*`
variables inherited as `da_DK.utf8`. Candidate: `bin/hyperfart`, 398,416 bytes,
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
version `hyperfart 0.1.0`. Reference:
`/tmp/hf-ref-impl/target/release/hyperfine`, 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`hyperfine 2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`, build
`cargo +1.99.1 build --release --locked`. All seven artifacts record
`failures: []`, `aborted: false`, `abort_reason: null`,
`temporary_directory_removed: true`, `exit_status: 0`, and
`provenance.all_checks_passed: true` with 9 provenance checks passed. Both new
scoreboard repeats record eleven workloads including
`full_report_two_commands_r10`, 10 samples per workload and tool, 1 discarded
warmup invocation per workload and tool (warmup list length 2, one per tool), 2
valgrind traces per workload and tool, all nine required dimensions `measured`,
and expected candidate and reference metadata. Both new accuracy repeats record
`phase3_input.source_artifact_sha256`
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`, all six
`host_baseline_status.checks` true,
`satisfies_phase_2_host_baseline_refresh: true`, empty
`repo_worktree_status_at_run_time`, and
`repo_worktree_clean_at_run_time: true`.

### Scoreboard artifacts and conditions

| Artifact | Run | UTC start | UTC end | Duration s | Load before | Load after | `scaling_cur_freq` kHz | Process VmHWM KiB | Bytes | SHA-256 |
| --- | --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: | --- |
| `bench/scoreboard-linux-x86_64.json` | canonical | 2026-12-30T11:00:10Z | 2026-12-30T11:01:52Z | 101.97 | `1.24 1.19 1.10 2/4688 2557` | `1.51 1.29 1.15 2/4825 13374` | 624,194 | 29,464 | 2,686,532 | `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24` |
| `bench/scoreboard-repeat-4-linux-x86_64.json` | repeat 4 | 2026-12-30T11:17:51Z | 2026-12-30T11:19:33Z | 102.12 | `2.27 3.17 2.71 10/4895 81` | `2.45 3.24 2.80 3/4793 10898` | 5,411,477 | 29,552 | 2,685,395 | `823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771` |
| `bench/scoreboard-repeat-5-linux-x86_64.json` | repeat 5 (new) | 2026-12-30T14:02:41Z | 2026-12-30T14:04:23Z | 101.85 | `1.24 1.11 1.00 2/4612 1253` | `1.38 1.18 1.04 3/4632 12088` | 5,345,473 | 29,460 | 2,685,630 | `b6b1cb206ed454fff8c59b8698a987d15e69bb625e781d739a1d8b434357fcba` |
| `bench/scoreboard-repeat-6-linux-x86_64.json` | repeat 6 (new) | 2026-12-30T14:05:48Z | 2026-12-30T14:07:30Z | 101.83 | `1.30 1.17 1.04 2/4623 13252` | `1.47 1.23 1.07 2/4620 24072` | 5,487,013 | 29,532 | 2,687,584 | `f9e3bf815351417958d41e9beb2844764f98fe863ee0f5e7057a9b5be2fba96c` |

### Accuracy artifacts and conditions

| Artifact | Run | UTC start | UTC end | Duration s | Load before | Load after | HEAD | Branch | Bytes | SHA-256 |
| --- | --- | --- | --- | ---: | --- | --- | --- | --- | ---: | --- |
| `bench/accuracy-linux-x86_64.json` | canonical | 2026-12-30T11:02:36Z | 2026-12-30T11:03:21Z | 45.24 | `2.76 1.61 1.26 4/4954 13457` | `4.41 2.22 1.48 4/4909 14566` | `5f3a8f12ae1017cc540c0f8718892048013a4f23` | `phase-1-increment-2-scoreboard-workload` | 760,789 | `9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546` |
| `bench/accuracy-repeat-4-linux-x86_64.json` | repeat 4 (new) | 2026-12-30T14:01:33Z | 2026-12-30T14:02:19Z | 45.22 | `0.99 1.06 0.98 1/4615 90` | `1.13 1.09 0.99 3/4630 1229` | `c90d4e716b6b01100799ec9502bad5a4670fd54b` | `phase-1-increment-5-repeatability-record` | 760,846 | `1c14937f9d27253113c58a26cc60dc1f4defda6e2d88c4fb7c85b9d2242bb078` |
| `bench/accuracy-repeat-5-linux-x86_64.json` | repeat 5 (new) | 2026-12-30T14:04:49Z | 2026-12-30T14:05:34Z | 45.23 | `1.12 1.13 1.02 3/4640 12117` | `1.19 1.15 1.03 2/4619 13229` | `f38890cc13ad99416a3319739055ccfe66a4b39e` | `phase-1-increment-5-repeatability-record` | 760,760 | `d4429d5b4af4c4de9f3a0eed282ca26045ffabb7dbc414f8ec6c4561b9b420b9` |

Accuracy artifacts record `scaling_cur_freq` 5,335,844 kHz (canonical), 5,526,574
kHz (repeat 4), and 5,418,722 kHz (repeat 5), `MemTotal` 195,455,324 kB, and
`SwapTotal` 8,388,604 kB; swap free memory was 16, 19,184, and 0 kB. The
scoreboard artifacts record `scaling_cur_freq` values in the table above.

### Scoreboard parent instructions across four 11-workload runs

Means are parent instructions from `perf stat -j --no-inherit -e
task-clock:u,cycles:u,instructions:u`, parent user-space process only. C is the
canonical artifact, R4 is repeat 4, R5 is repeat 5, and R6 is repeat 6. Δ% is
candidate minus reference divided by the reference mean.

| Workload | Candidate C, R4, R5, R6 | Candidate mean ± SD | Candidate range | Reference C, R4, R5, R6 | Reference mean ± SD | Reference range | Δ% C, R4, R5, R6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 1,396,561.6, 1,403,732.8, 1,385,373.1, 1,384,171.0 | 1,392,459.6 ± 9,360.0 | 19,561.8 | 4,916,213.2, 4,947,750.5, 4,951,733.3, 4,947,244.6 | 4,940,735.4 ± 16,470.9 | 35,520.1 | -71.593%, -71.629%, -72.022%, -72.021% |
| `direct_sleep005_r10` | 1,022,488.7, 1,013,856.3, 1,017,956.3, 1,017,274.2 | 1,017,893.9 ± 3,549.8 | 8,632.4 | 3,086,108.0, 3,095,591.0, 3,100,067.6, 3,099,274.0 | 3,095,260.1 ± 6,405.6 | 13,959.6 | -66.868%, -67.248%, -67.163%, -67.177% |
| `shell_sleep005_r10` | 2,384,763.3, 2,458,203.9, 2,389,508.5, 2,400,989.0 | 2,408,366.2 ± 33,916.2 | 73,440.6 | 13,464,278.0, 13,541,407.2, 13,527,618.9, 13,538,080.8 | 13,517,846.2 ± 36,192.2 | 77,129.2 | -82.288%, -81.847%, -82.336%, -82.265% |
| `parameter_scan_r2` | 993,115.4, 997,989.9, 1,001,611.4, 998,646.6 | 997,840.8 ± 3,522.2 | 8,496.0 | 1,773,123.1, 1,776,002.8, 1,776,070.0, 1,774,745.6 | 1,774,985.4 ± 1,382.9 | 2,946.9 | -43.991%, -43.807%, -43.605%, -43.730% |
| `export_json` | 674,007.5, 674,539.8, 676,143.8, 681,553.6 | 676,561.2 ± 3,449.9 | 7,546.1 | 762,787.9, 762,888.0, 765,368.0, 765,548.9 | 764,148.2 ± 1,515.3 | 2,761.0 | -11.639%, -11.581%, -11.658%, -10.972% |
| `export_csv` | 540,093.0, 545,818.7, 541,667.2, 543,835.9 | 542,853.7 ± 2,502.3 | 5,725.7 | 725,776.3, 727,481.2, 726,783.7, 727,822.5 | 726,965.9 ± 903.3 | 2,046.2 | -25.584%, -24.971%, -25.471%, -25.279% |
| `export_markdown` | 503,756.7, 505,619.1, 507,502.4, 508,292.3 | 506,292.6 ± 2,028.7 | 4,535.6 | 704,453.1, 706,290.9, 704,247.2, 705,446.8 | 705,109.5 ± 945.9 | 2,043.7 | -28.490%, -28.412%, -27.937%, -27.947% |
| `export_asciidoc` | 503,959.4, 504,059.3, 506,049.0, 506,070.1 | 505,034.5 ± 1,184.4 | 2,110.7 | 701,615.5, 703,252.3, 703,327.0, 702,886.1 | 702,770.2 ± 793.6 | 1,711.5 | -28.172%, -28.325%, -28.049%, -28.001% |
| `export_orgmode` | 504,046.1, 505,398.9, 507,439.6, 503,206.7 | 505,022.8 ± 1,847.0 | 4,232.9 | 702,495.9, 705,300.4, 705,828.7, 705,915.4 | 704,885.1 ± 1,615.8 | 3,419.5 | -28.249%, -28.343%, -28.107%, -28.716% |
| `debug_report` | 964,364.3, 964,815.4, 964,813.4, 964,811.2 | 964,701.1 ± 224.5 | 451.1 | 992,970.2, 993,250.4, 993,524.4, 993,330.7 | 993,268.9 ± 230.0 | 554.2 | -2.881%, -2.863%, -2.890%, -2.871% |
| `full_report_two_commands_r10` | 1,709,712.2, 1,716,524.0, 1,705,323.9, 1,705,377.7 | 1,709,234.4 ± 5,276.8 | 11,200.1 | 5,803,159.5, 5,839,194.3, 5,850,859.1, 5,840,523.5 | 5,833,434.1 ± 20,845.6 | 47,699.6 | -70.538%, -70.603%, -70.853%, -70.801% |

Sign consistency for parent instructions: candidate mean is below reference on
11 of 11 workloads in canonical, 11 of 11 in repeat 4, 11 of 11 in repeat 5,
and 11 of 11 in repeat 6 (44 of 44 workload-run pairs under the recorded
conditions). No workload changes parent-instruction sign across the four runs.

### Scoreboard wall time across four 11-workload runs

Wall time is external Python spawn and wait plus the tool and includes Python
overhead. C, R4, R5, and R6 are the four run means in seconds.

| Workload | Candidate C, R4, R5, R6 (s) | Candidate mean ± SD (s) | Candidate range (s) | Reference C, R4, R5, R6 (s) | Reference mean ± SD (s) | Reference range (s) | Δ% C, R4, R5, R6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 0.003960196, 0.004202439, 0.004214714, 0.004245372 | 0.004155680 ± 1.31567e-04 | 2.85176e-04 | 0.004533928, 0.004828890, 0.004430550, 0.004454804 | 0.004562043 ± 1.83292e-04 | 3.98339e-04 | -12.654%, -12.973%, -4.872%, -4.701% |
| `direct_sleep005_r10` | 0.556462416, 0.556798117, 0.556496931, 0.556196031 | 0.556488374 ± 2.46409e-04 | 6.02086e-04 | 0.556657532, 0.558404651, 0.556880878, 0.556792713 | 0.557183944 ± 8.18972e-04 | 1.74712e-03 | -0.035%, -0.288%, -0.069%, -0.107% |
| `shell_sleep005_r10` | 0.591181919, 0.592119719, 0.593151391, 0.590987321 | 0.591860087 ± 9.92725e-04 | 2.16407e-03 | 0.592938433, 0.593205820, 0.592759512, 0.592314289 | 0.592804514 ± 3.74756e-04 | 8.91531e-04 | -0.296%, -0.183%, +0.066%, -0.224% |
| `parameter_scan_r2` | 0.062372763, 0.062530051, 0.062378871, 0.062366614 | 0.062412075 ± 7.88100e-05 | 1.63437e-04 | 0.063607547, 0.062739877, 0.062578619, 0.062664919 | 0.062897741 ± 4.77769e-04 | 1.02893e-03 | -1.941%, -0.334%, -0.319%, -0.476% |
| `export_json` | 0.000676857, 0.000671558, 0.000645629, 0.000632569 | 0.000656653 ± 2.10705e-05 | 4.42877e-05 | 0.000728065, 0.000752485, 0.000677184, 0.000679550 | 0.000709321 ± 3.71193e-05 | 7.53005e-05 | -7.033%, -10.755%, -4.660%, -6.913% |
| `export_csv` | 0.000782518, 0.000630716, 0.000672207, 0.000647387 | 0.000683207 ± 6.83667e-05 | 1.51802e-04 | 0.000706473, 0.000672223, 0.000725825, 0.000717240 | 0.000705440 ± 2.35175e-05 | 5.36018e-05 | +10.764%, -6.175%, -7.387%, -9.739% |
| `export_markdown` | 0.000658711, 0.000650201, 0.000691614, 0.000646925 | 0.000661863 ± 2.04468e-05 | 4.46896e-05 | 0.000681040, 0.000713804, 0.000726916, 0.000660628 | 0.000695597 ± 3.02604e-05 | 6.62876e-05 | -3.279%, -8.910%, -4.856%, -2.074% |
| `export_asciidoc` | 0.000677373, 0.000619055, 0.000685667, 0.000647232 | 0.000657332 ± 3.03957e-05 | 6.66124e-05 | 0.000727985, 0.000723483, 0.000714102, 0.000702202 | 0.000716943 ± 1.14027e-05 | 2.57831e-05 | -6.952%, -14.434%, -3.982%, -7.828% |
| `export_orgmode` | 0.000680425, 0.000643889, 0.000689176, 0.000689245 | 0.000675684 ± 2.15973e-05 | 4.53559e-05 | 0.000744618, 0.000667250, 0.000722476, 0.000683666 | 0.000704503 ± 3.53751e-05 | 7.73679e-05 | -8.621%, -3.501%, -4.609%, +0.816% |
| `debug_report` | 0.000464399, 0.000447718, 0.000483848, 0.000445677 | 0.000460410 ± 1.77332e-05 | 3.81711e-05 | 0.000531944, 0.000520015, 0.000571274, 0.000518339 | 0.000535393 ± 2.46760e-05 | 5.29356e-05 | -12.698%, -13.903%, -15.304%, -14.018% |
| `full_report_two_commands_r10` | 0.041462079, 0.041345797, 0.042478072, 0.041236768 | 0.041630679 ± 5.72371e-04 | 1.24130e-03 | 0.041987672, 0.042304789, 0.043095783, 0.041626068 | 0.042253578 ± 6.26207e-04 | 1.46971e-03 | -1.252%, -2.267%, -1.433%, -0.935% |

Sign consistency for wall time: candidate mean is below reference on 10 of 11
workloads in canonical, 11 of 11 in repeat 4, 10 of 11 in repeat 5, and 10 of
11 in repeat 6 (41 of 44 workload-run pairs under the recorded conditions).
Wall signs are negative in all four runs on eight workloads:
`direct_true_r20`, `direct_sleep005_r10`, `parameter_scan_r2`, `export_json`,
`export_markdown`, `export_asciidoc`, `debug_report`, and
`full_report_two_commands_r10`. Three rows are mixed:
`shell_sleep005_r10`, `export_csv`, and `export_orgmode`. No claim is made that
candidate wall is below reference on all eleven workloads in all four runs.

`shell_sleep005_r10` is negative in canonical, repeat 4, and repeat 6 and
positive in repeat 5 at +0.066%. The repeat-5 candidate mean is 0.593151391 s
versus reference 0.592759512 s; candidate maximum index 8 is 0.596674512 s and
the mean excluding that sample is 0.592759933 s (+0.000071%), while reference
minimum index 5 is 0.590229298 s and the mean excluding that sample is
0.593040647 s (+0.018674%). Both single-extreme checks keep the positive sign,
so the predeclared rule resolves the repeat-5 row; simultaneous removal of both
extremes gives -0.047%, recorded as a sensitivity and not a second flip.

`export_csv` is positive in canonical at +10.764% (candidate mean 0.0007825179 s,
SD 0.0002428427 s, versus reference 0.0007064731 s, SD 0.0000958222 s) and
negative in repeats 4, 5, and 6 (-6.175%, -7.387%, -9.739%). In canonical, the
candidate maximum is index 8 at 0.001414945 s, the candidate mean excluding that
sample is 0.000712248 s (+0.817%), and the reference minimum is index 6 at
0.000652947 s (+9.839% with the reference minimum excluded); excluding both
extremes gives -0.024%. F23's existing closure and 2026-12-30 architect decision
remain unchanged; the canonical artifact and its `export_csv` row remain
unchanged.

`export_orgmode` has observed wall signs `-`, `-`, `-`, `+` across canonical,
repeat 4, repeat 5, and repeat 6 and carries no per-run sign claim. Repeat 6
candidate mean is 0.0006892452 s versus reference 0.0006836661 s (+0.816%). The
four-run candidate mean is 0.000675684 ± 0.0000215973 s versus reference
0.000704503 ± 0.0000353751 s (-4.09%), candidate range is 4.5356e-05 s, and
reference range is 7.7368e-05 s. Removing the candidate maximum changes the
difference to -0.962% and removing the reference minimum changes it to -0.030%.
Both extreme samples are below the 3 SD threshold: the candidate maximum is
1.579 SD above its run mean and the reference minimum is 1.614 SD below its run
mean. The predeclared rule states that a noise-prone wall flip is unresolved
when removing the single most extreme sample in either tool's run changes the
candidate-vs-reference mean sign; both individual checks flip the sign, so the
STOP triggered on `export_orgmode` repeat 6. The STOP was verified, repeat 6
remains valid and is retained, and no repeat 7 was performed. The architect
decision dated 2026-12-30 accepts the mixed sign for the current four-run
record under the no-general-superiority caveat and tracks F24. Repeat 6 is not
treated as invalid, discarded, or excluded; no claim is made that removing
extreme samples preserves the sign.

Extreme-sample details for the three mixed rows:

| Row | Tool | Wall samples by index 0 through 9 (s) | Mean (s) | Sample SD (s) | Min index, value (s) | Max index, value (s) | Mean excluding max (s) | Mean excluding min (s) |
| --- | --- | --- | ---: | ---: | --- | --- | ---: | ---: |
| `export_orgmode` repeat 6 | candidate | 0.000732977, 0.000740396, 0.000711617, 0.000701858, 0.000612098, 0.000615778, 0.000597377, 0.000746787, 0.000798667, 0.000634897 | 0.0006892452 | 6.9294e-05 | 6, 0.000597377 | 8, 0.000798667 | 0.000677087 | 0.000699453 |
| `export_orgmode` repeat 6 | reference | 0.000705957, 0.000667108, 0.000688917, 0.000656557, 0.000631567, 0.000671657, 0.000655657, 0.000709387, 0.000716877, 0.000732977 | 0.0006836661 | 3.2271e-05 | 4, 0.000631567 | 9, 0.000732977 | 0.000678187 | 0.000689455 |
| `shell_sleep005_r10` repeat 5 | candidate | 0.596204711, 0.595397316, 0.592923216, 0.592660908, 0.591940691, 0.591873282, 0.590554328, 0.592494000, 0.596674512, 0.590790948 | 0.593151391 | 2.1838e-03 | 6, 0.590554328 | 8, 0.596674512 | 0.592759933 | 0.593439954 |
| `shell_sleep005_r10` repeat 5 | reference | 0.593788392, 0.593258145, 0.593314274, 0.593575484, 0.594510780, 0.590229298, 0.592425390, 0.592375520, 0.592168402, 0.591949433 | 0.592759512 | 1.2025e-03 | 5, 0.590229298 | 4, 0.594510780 | 0.592564926 | 0.593040647 |
| `export_csv` canonical | candidate | 0.000677087, 0.000875607, 0.000614537, 0.000828006, 0.000830387, 0.000625177, 0.000630407, 0.000627868, 0.001414945, 0.000701158 | 0.0007825179 | 0.0002428427 | 2, 0.000614537 | 8, 0.001414945 | 0.000712248 | 0.000801182 |
| `export_csv` canonical | reference | 0.000689767, 0.000750977, 0.000682227, 0.000966646, 0.000680987, 0.000659307, 0.000652947, 0.000655857, 0.000659928, 0.000666088 | 0.0007064731 | 0.0000958222 | 6, 0.000652947 | 3, 0.000966646 | 0.000677565 | 0.000712420 |

### Accuracy cross-run tables for the three current-hash runs

The three current-hash runs are canonical accuracy (`9aaf1c7e...`), repeat 4
(`1c14937f...`), and repeat 5 (`d4429d5b...`), all bound in provenance to
scoreboard artifact `6a41187...` (11 workloads). C, R4, and R5 label those three
runs. The historical accuracy repeat-2 and repeat-3 artifacts remain scoped to
the old scoreboard hash and their ten-workload set and are not mixed into these
tables.

#### Sleep reported wall means across three current-hash runs

R1, R4, and R5 are the `reported_wall_mean` values in seconds. Signed-error
signs are listed in run order canonical, repeat 4, repeat 5, computed against
each run's recorded true-value mean; `repeat` means all three signs match and
`no repeat` means at least one repeat differs from the canonical sign.

| Case | Tool | Reported mean C, R4, R5 (s) | Cross-run mean ± SD (s) | Range (s) | Signed error vs `end_to_end_true` C, R4, R5 | Signed error vs `sleep_only_true` C, R4, R5 |
| --- | --- | ---: | ---: | ---: | --- | --- |
| direct 0.01 | candidate | 0.010759938, 0.010674137, 0.010718732 | 0.010717602 ± 4.29118e-05 | 8.58012e-05 | +,+,+ (repeat) | +,+,+ (repeat) |
| direct 0.01 | reference | 0.010418315, 0.010429350, 0.010419907 | 0.010422524 ± 5.96493e-06 | 1.10351e-05 | +,+,+ (repeat) | +,+,+ (repeat) |
| direct 0.05 | candidate | 0.050534595, 0.050495139, 0.050759213 | 0.050596316 ± 1.42446e-04 | 2.64074e-04 | +,-,+ (no repeat) | +,+,+ (repeat) |
| direct 0.05 | reference | 0.050496071, 0.050499575, 0.050697895 | 0.050564514 ± 1.15525e-04 | 2.01824e-04 | +,-,+ (no repeat) | +,+,+ (repeat) |
| direct 0.25 | candidate | 0.250753030, 0.250818302, 0.250936393 | 0.250835908 ± 9.29406e-05 | 1.83363e-04 | +,+,+ (repeat) | +,+,+ (repeat) |
| direct 0.25 | reference | 0.250523544, 0.250733903, 0.250713206 | 0.250656884 ± 1.15939e-04 | 2.10359e-04 | -,+,- (no repeat) | +,+,+ (repeat) |
| shell 0.05 | candidate | 0.050447663, 0.050540680, 0.050472282 | 0.050486875 ± 4.81951e-05 | 9.30173e-05 | -,-,+ (no repeat) | +,+,+ (repeat) |
| shell 0.05 | reference | 0.050505514, 0.050454892, 0.050507455 | 0.050489287 ± 2.98026e-05 | 5.25627e-05 | +,-,+ (no repeat) | +,+,+ (repeat) |

Against `sleep_only_true`, all eight sleep case and tool rows have a positive
signed error in all three current-hash runs. Against `end_to_end_true`, the
signs are mixed: direct 0.01 is `+++` for both tools, direct 0.05 is `+-+` for
both tools, direct 0.25 is `+++` for candidate and `-+-` for reference, and
shell 0.05 is `--+` for candidate and `+-+` for reference in canonical, repeat
4, repeat 5 order. No end-to-end repeat claim is made.

#### Sleep true-value summaries across three current-hash runs

| Nominal s | Definition | Mean C, R4, R5 (s) | Cross-run mean ± SD (s) | Range (s) |
| ---: | --- | ---: | ---: | ---: |
| 0.01 | `end_to_end_true` | 0.010392354, 0.010378799, 0.010386810 | 0.010385988 ± 6.81473e-06 | 1.35549e-05 |
| 0.01 | `sleep_only_true` | 0.010049525, 0.010049582, 0.010052971 | 0.010050693 ± 1.97315e-06 | 3.44605e-06 |
| 0.05 | `end_to_end_true` | 0.050493499, 0.050994234, 0.050415080 | 0.050634271 ± 3.14193e-04 | 5.79154e-04 |
| 0.05 | `sleep_only_true` | 0.050056685, 0.050121267, 0.050056974 | 0.050078308 ± 3.72034e-05 | 6.45820e-05 |
| 0.25 | `end_to_end_true` | 0.250604414, 0.250550545, 0.250841612 | 0.250665524 ± 1.54858e-04 | 2.91068e-04 |
| 0.25 | `sleep_only_true` | 0.250040631, 0.250048867, 0.250118972 | 0.250069490 ± 4.30500e-05 | 7.83408e-05 |

The `shell 0.05` case uses the same recorded `end_to_end_true` and
`sleep_only_true` means as `direct 0.05` in all three artifacts.

#### CPU-burn reported means across three current-hash runs

| Metric | Tool | Reported mean C, R4, R5 (s) | Cross-run mean ± SD (s) | Range (s) | Signed error vs true C, R4, R5 |
| --- | --- | ---: | ---: | ---: | --- |
| user CPU | candidate | 0.182021267, 0.184529800, 0.180619400 | 0.182390156 ± 1.98113e-03 | 3.91040e-03 | +,+,+ (repeat) |
| total CPU | candidate | 0.200385600, 0.200346333, 0.200320400 | 0.200350778 ± 3.28264e-05 | 6.52000e-05 | +,+,+ (repeat) |
| user CPU | reference | 0.179456533, 0.183535133, 0.181395933 | 0.181462533 ± 2.04012e-03 | 4.07860e-03 | +,+,+ (repeat) |
| total CPU | reference | 0.200341600, 0.200305533, 0.200319000 | 0.200322044 ± 1.82251e-05 | 3.60667e-05 | +,+,+ (repeat) |

All four CPU-burn rows have a positive signed error relative to the run's true
mean in all three current-hash runs. Total CPU cross-run standard deviation is
smaller than user CPU cross-run standard deviation for both tools.

#### Allocation peak RSS and excess across three current-hash runs

Raw peak is `reported_peak_rss_mean_bytes`; excess is the paired `excess` mean
(raw peak minus paired `alloc 0` baseline). Signed error compares excess with
the recorded allocation size N (8,388,608 B or 33,554,432 B).

| Tool | Size | Raw peak mean C, R4, R5 (B) | Raw cross-run mean ± SD (B) | Raw range (B) | Excess mean C, R4, R5 (B) | Excess cross-run mean ± SD (B) | Excess range (B) | Excess signed error vs N C, R4, R5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| candidate | `alloc_0` | 3,001,002.7, 2,966,869.3, 2,919,082.7 | 2,962,318.2 ± 41,149.2 | 81,920.0 | n/a | n/a | n/a | n/a |
| candidate | `alloc_8MiB` | 10,470,195.2, 10,488,217.6, 10,477,021.9 | 10,478,478.2 ± 9,099.0 | 18,022.4 | 7,469,192.5, 7,521,348.3, 7,557,939.2 | 7,516,160.0 ± 44,600.2 | 88,746.7 | -,-,- (repeat) |
| candidate | `alloc_32MiB` | 35,601,612.8, 35,600,793.6, 35,544,541.9 | 35,582,316.1 ± 32,716.0 | 57,070.9 | 32,600,610.1, 32,633,924.3, 32,625,459.2 | 32,619,997.9 ± 17,315.5 | 33,314.1 | -,-,- (repeat) |
| reference | `alloc_0` | 3,447,466.7, 3,599,018.7, 3,571,712.0 | 3,539,399.1 ± 80,778.1 | 151,552.0 | n/a | n/a | n/a | n/a |
| reference | `alloc_8MiB` | 10,488,217.6, 10,489,582.9, 10,437,700.3 | 10,471,833.6 ± 29,568.2 | 51,882.7 | 7,040,750.9, 6,890,564.3, 6,865,988.3 | 6,932,434.5 ± 94,606.2 | 174,762.7 | -,-,- (repeat) |
| reference | `alloc_32MiB` | 35,608,985.6, 35,587,686.4, 35,618,816.0 | 35,605,162.7 ± 15,913.0 | 31,129.6 | 32,161,518.9, 31,988,667.7, 32,047,104.0 | 32,065,763.6 ± 87,923.4 | 172,851.2 | -,-,- (repeat) |

Excess understates N in all three current-hash runs for both tools and both
allocation sizes, consistent with the recorded `excess.instrument_note`. The
`alloc 0` baseline raw peak varies across runs by 81,920.0 B for candidate and
151,552.0 B for reference.

Breadth and instrument limits retained: the four scoreboard runs and three
accuracy runs cover one shared Linux x86_64 host with full-run means, so they
cannot bound behavior on another host, another load state, macOS, or Windows.
Scoreboard wall time includes Python spawn and wait overhead and tool startup;
perf counters cover the parent tool process in user space only; GNU time peak
RSS has the inherited-parent floor; valgrind lackey syscall counts are static
counts with translation and cost distortion. Accuracy true values inherit the
recorded definitions and limits: external sleep brackets include spawn, exec,
loader, exit, and wait; `sleep_only_true` includes timer slack, overshoot, and
wakeup delay; CPU-burn truth and tool-reported CPU both derive from kernel CPU
accounting and apply no CPU affinity or frequency control; allocation excess
includes code, libraries, stack, heap metadata, page tables, and inherited-parent
floor differences. `scaling_cur_freq`, load averages, and swap free memory
varied across the runs; no CPU frequency, affinity, cache state, swap state, or
`perf_event_paranoid` value was changed. The recorded host load, frequency, and
memory state are conditions, not controlled factors.

Findings changes: F24 is opened for `export_orgmode` wall sign instability with
owner `implementation`, trigger `any scoreboard refresh or export wall-timing
task`, status Open with the 2026-12-30 architect decision accepting the mixed
sign for the current four-run record under the no-general-superiority caveat,
and closure criterion: a future chartered change records candidate
`export_orgmode` wall mean at or below reference in every recorded full
11-workload run under recorded conditions, or a recorded architect decision
closes, bounds, or defers the residual. F10 remains open, F23 remains closed,
and the historical finding rows are unchanged.

Acceptance gates: `make clean && make build && make test` exited 0 in 81 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit marker
`passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)`, the PTY
progress marker `ok: pty progress rendering, phases, widths, and visibility`,
the install target marker `passed: install target checks`, the runtime
dependency marker `passed: runtime dependency gate (2 binaries, 25 product
source files, dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, the Python import marker
`passed: python standard-library import gate (20 files, 215 imports: 208 stdlib,
7 local)`, and the documentation markers `ok: markdown links and anchors: 7
files, 185 links, 161 anchors` and `ok: differential report consistency: 319
probes (233 match, 83 diverge, 3 unavailable, 0 nondeterministic)`. After the
build, `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remains 261,976 bytes sha256
`71c3c7c1cd26aa28aa4f6f9be8f19d2928607f013819e9bb83503efe6e1d614b`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
185 links, 161 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
plot 29 long options, 1 short option, 8 man sections, 3 completions; 319 probes
(233 match, 83 diverge, 3 unavailable, 0 nondeterministic); and classification
83 probes/4 classes. `python3 test/test_python_imports.py bench` exited 0 with 8
files, 124 imports: 117 stdlib, 7 local. `git diff --check` exited 0. All
existing and new artifact hashes, bench script hashes, binary hashes, and
`STATE.md` 307 bytes sha256
`4d054e6085e5134fd0e5c260a7d3ebd4e6c9d633ba15df860ac560a0d851d7a6` remain
unchanged.

Falsifiers: a further full run on the same binaries and host that records
candidate parent instructions at or above reference on any workload would
refute parent-instruction sign consistency under these conditions; a further
full run with a candidate wall sign above reference outside the three
acknowledged mixed rows would narrow the wall statement; a current-hash
accuracy run whose signed-error direction differs from the recorded
`sleep_only_true`, CPU-burn, or allocation excess pattern would narrow those
statements; a repeat-6 artifact that failed provenance or structure checks,
showed an extreme sample above the 3 SD threshold, or was marked invalid would
refute the retention statement. F24 closes only when its recorded closure
criterion is met.

## Phase 1 increment 6 record: 12-workload scoreboard and accuracy refresh

This increment ran on branch `phase-1-increment-6-12-workload-scoreboard` from
`main` at `6624c230bb590fe5a3e39559ccba887c0590faaf` with a clean worktree and
no pull request at run time. Changed files: `bench/scoreboard-linux-x86_64.py`
(appended `direct_sleep010_r20` to `WORKLOADS` after the existing eleven
entries; existing ids, args, descriptions, and order unchanged),
`bench/accuracy-linux-x86_64.py` (`SCOREBOARD_SHA256` only),
`bench/scoreboard-linux-x86_64.json` (refreshed canonical 12-workload
artifact), `bench/accuracy-linux-x86_64.json` (refreshed canonical accuracy
artifact), `README.md`, `docs/measurement.md`,
`docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`. No product source,
test, binary, workflow, Makefile, `doc/`, `STATE.md`, baseline, differential,
leak-audit, profile, or historical repeat artifact changed. The two script and
scoreboard changes were committed first at
`b6b0294e92cc9253e8a68dbcb7296b55d3025332` so the accuracy status capture saw a
clean worktree at that HEAD and branch; docs and the accuracy artifact
followed. The local branch
`phase-1-increment-4-divergence-classification-gate` was left in place; branch
deletion is outside this increment.

Commands:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-linux-x86_64.json
```

Defined question for the new workload: on a non-debug direct default console
report with `sleep 0.01` and 20 internal recorded runs (a longer-running,
higher-sample statistics workload than the existing 10-run non-debug rows),
does the candidate retain lower parent user-space instruction mean and lower
external wall mean than the pinned reference, and what within-run sample
variance and 95% confidence-interval/outlier report does the workload record
under the recorded host, binaries, and sampling conditions? Args are
`["--warmup", "1", "--runs", "20", "sleep 0.01"]` with no export suffix. The
`--metrics all` hardware-counter alternative was rejected because every
direct-mode run already collects all five counters by default and the
permission-denied path is covered by the F4 seccomp probes; a shell-mode
parameter scan was rejected because `shell_sleep005_r10` and
`parameter_scan_r2` already cover those paths separately.

Before-run counter verification: `cat /proc/sys/kernel/perf_event_paranoid`
returned `2`; `./bin/hyperfart --metrics all --runs 1 --style none --export-csv
/tmp/hf-increment6.csv true` exited 0 with 61 columns and nonzero counter means
(`cpu_cycles` 202,178; `instructions` 160,327; `cache_references` 13,075;
`cache_misses` 3,102; `branch_misses` 2,786); the pinned reference under the
same command exited 0 with 61 columns and nonzero means; `./bin/hyperfart
--metrics cpu_cycles --runs 1 true` exited 0 and printed the `CPU cycles`
report; default direct JSON contained all five counters. Hardware counters were
available for the new workload.

Conditions common to both new canonical artifacts: host Solus 4.9 Serenity,
`Linux 7.3.8-378.current x86_64 GNU/Linux`, glibc 2.44, AMD Ryzen 9 9950X3D
16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB,
`perf_event_paranoid=2`; toolchain GNU Fortran (Solus) 15.2.1 20260604, gcc
(Solus) 15.2.1 20260604, GNU Make 4.4.1, file-5.48, valgrind-3.28.1, perf 7.3.11,
GNU Time 1.10, and CPython 3.14.11; effective locale `LANG=en_DK.utf8`,
`LC_NUMERIC=C`, `LC_ALL` unset, other `LC_*` inherited as `da_DK.utf8`;
candidate `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`hyperfine 2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`, build
`cargo +1.99.1 build --release --locked`.

### Scoreboard and accuracy artifacts

| Artifact | Run | UTC start | UTC end | Duration s | Load before | Load after | Bytes | SHA-256 |
| --- | --- | --- | --- | ---: | --- | --- | ---: | --- |
| `bench/scoreboard-linux-x86_64.json` | canonical 12-workload | 2026-12-30T14:39:58Z | 2026-12-30T14:41:57Z | 118.37 | `1.38 1.18 1.25 2/4615 119` | `0.68 0.99 1.17 1/4589 12608` | 2,962,565 | `bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a` |
| `bench/accuracy-linux-x86_64.json` | canonical | 2026-12-30T14:42:18Z | 2026-12-30T14:43:03Z | 45.33 | `0.55 0.94 1.15 1/4609 12671` | `0.47 0.86 1.11 2/4600 13780` | 761,209 | `fc7844eafdd791281f4020e4bf0ae129213f418897d9f98fe60bd78585c6e59f` |

The scoreboard artifact records 12 workloads, 24 preflight entries all exit 0,
10 samples per workload and tool, warmup list length 2 per workload (one per
tool), 2 valgrind traces per tool and workload, all nine required dimensions
`measured` for candidate and reference on every workload, `failures: []`,
`aborted: false`, `abort_reason: null`, `temporary_directory_removed: true`,
`exit_status: 0`, and `provenance.all_checks_passed: true` with 9 provenance
checks passed. Readable `scaling_cur_freq` at capture was 624,194 kHz and
measurement-process VmHWM was 29,572 KiB. Default budgets remain 30 s per
invocation, 180 s per workload, and 900 s total; the run took 118.37 s.

The accuracy artifact records `failures: []`, `aborted: false`,
`abort_reason: null`, `temporary_directory_removed: true`, `exit_status: 0`,
`provenance.all_checks_passed: true`, `phase3_input.source_artifact_sha256`
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`,
`host_baseline_status.expected_artifact_sha256` and
`host_baseline_status.observed_artifact_sha256` equal to that scoreboard hash,
`artifact_sha256_matches: true`, all six `host_baseline_status.checks` true,
`satisfies_phase_2_host_baseline_refresh: true`, empty
`repo_worktree_status_at_run_time`, `repo_worktree_clean_at_run_time: true`,
`repo_head_commit_at_run_time` `b6b0294e92cc9253e8a68dbcb7296b55d3025332`, and
`repo_branch_at_run_time` `phase-1-increment-6-12-workload-scoreboard`.

### Canonical 12-workload results and new workload variance

The full 12-row canonical table is in [Current-tree measurement
record](#current-tree-measurement-record). Under the recorded conditions
candidate mean parent instructions are below reference on all twelve workloads
in `bfb0e620...` and candidate mean wall is below reference on all twelve; the
historical four-run 11-workload `6a41187...`, `823ac135...`, `b6b1cb20...`, and
`f9e3bf81...` records remain unchanged and scoped to their artifacts, with the
mixed wall rows `shell_sleep005_r10`, `export_csv`, and `export_orgmode`. The
new `direct_sleep010_r20` row records candidate parent instructions 1,402,527.9
± 28,980.6 versus reference 5,280,231.4 ± 11,688.2 (-73.44%), candidate wall
0.218812350 ± 0.000681995 s (min 0.217545915 s, max 0.219555467 s, range
0.002009552 s, median 0.2188286245 s) versus reference 0.219530597 ±
0.000682217 s (min 0.218895299 s, max 0.220678933 s, range 0.001783634 s,
median 0.2192662075 s), -0.33%, and per-workload load `0.66 1.00 1.18 1/4593
10984` before and `0.68 0.99 1.17 1/4589 12608` after. The candidate preflight
default report for the 20 internal runs records wall 10.5 ms ± 0.2 ms, min
10.4 ms, max 11.5 ms, `Outliers: Wall Time 1, Memory 6`, and 95% CI [ms]
`10.378975 .. 10.596900`; the reference preflight report records 10.4 ms ± 0.1
ms, min 10.3 ms, max 10.7 ms; both preflight invocations exited 0. The
falsifier is a rerun under the recorded conditions with candidate parent
instructions at or above reference or candidate wall at or above reference on
this workload.

The current canonical `export_orgmode` row records candidate wall 0.000683865
± 0.000030716 s versus reference 0.000819092 ± 0.000293939 s (-16.51%); the
reference distribution includes one sample of 0.001653433 s at index 5
(candidate median 0.000677467 s versus reference median 0.000727312 s,
-6.85%; reference-max-excluded difference -5.85%). The current canonical
`export_csv` row records candidate wall 0.000676754 ± 0.000019681 s versus
reference 0.000725110 ± 0.000013666 s (-6.67%), candidate median 0.000669802 s
versus reference median 0.000721672 s. The current canonical `full_report_two_commands_r10`
row remains in the 12-workload set with unchanged id and args and records
1,695,511.5 ± 37,139.1 versus reference 5,851,698.5 ± 18,988.4 parent
instructions (-71.03%) and wall 0.041699144 ± 0.001763211 s versus reference
0.041786173 ± 0.000438312 s (-0.21%).

Historical scope: `bench/scoreboard-linux-x86_64.json` and
`bench/accuracy-linux-x86_64.json` were refreshed in place; the superseded
canonical hashes `6a41187...` (2,686,532 bytes) and `9aaf1c7e...` (760,789
bytes) and the superseded script hashes `94ea0d23...` and `031d0205...` remain
historical evidence for their recorded artifacts, and no separate 11-workload
archive file was created. The repeat-2 through repeat-6 scoreboard artifacts
and repeat-2 through repeat-5 accuracy artifacts remain unchanged. The
four-run 11-workload scoreboard repeatability record and three-run current-hash
accuracy record remain historical for those unchanged artifacts; the new
canonical 12-workload scoreboard and accuracy runs are single runs, and no new
cross-run repeatability claim is made for the 12-workload set. F24 remains Open:
its existing evidence is the historical 11-workload four-run record, and its
closure criterion requires candidate `export_orgmode` wall mean at or below
reference in every recorded full 11-workload run under recorded conditions or
a recorded architect decision; the canonical path now holds the 12-workload
artifact and `6a41187...` is historical. F23 remains Closed with its repeat-4
evidence and 2026-12-30 architect decision; F10 remains Open. `STATE.md` was
not edited and remains 409 bytes sha256
`3c04d7de992e7816120f4396bedb6275e59b8db20146d995c855dc00bb891ddd`.

Acceptance gates: `make clean && make build && make test` exited 0 in 79.46 s
(start `2026-12-30T14:46:40Z`, end `2026-12-30T14:48:00Z`) with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit marker
`passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)`, the PTY
progress marker `ok: pty progress rendering, phases, widths, and visibility`,
the install target marker `passed: install target checks`, the runtime
dependency marker `passed: runtime dependency gate (2 binaries, 25 product
source files, dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, the Python import marker
`passed: python standard-library import gate (20 files, 215 imports: 208 stdlib,
7 local)`, and the documentation markers `ok: markdown links and anchors: 7
files, 192 links, 168 anchors`, `ok: differential report consistency: 319
probes (233 match, 83 diverge, 3 unavailable, 0 nondeterministic)`, and
`ok: differential divergence classification: 83 diverging probes, 4 exception
classes`. After the build, `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remains 261,976 bytes sha256
`71c3c7c1cd26aa28aa4f6f9be8f19d2928607f013819e9bb83503efe6e1d614b`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
192 links, 168 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
plot 29 long options, 1 short option, 8 man sections, 3 completions; 319 probes
(233 match, 83 diverge, 3 unavailable, 0 nondeterministic); and classification
83 probes/4 classes. `python3 test/test_python_imports.py bench` exited 0 with 8
files, 124 imports: 117 stdlib, 7 local. `git diff --check` exited 0.
