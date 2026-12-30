# hyperfart increment 14 final scoreboard refresh and freeze

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

Recorded on 2026-12-17. Final binary: `bin/hyperfart`, size 424008 bytes,
sha256 `130a9c411f15ddffae8720b81b781ab639e04ed0f3a1a291a87b2ae1ec7ecb24`.
Final `FFLAGS` is `-std=f2023 -Wall -Wextra`. The build remains gfortran-only
with no C source file.

Raw evidence: `bench/raw-scoreboard-9.txt` (282 lines, sha256
`aa79976cbc29824d10044ce3c6fc01aa7fd245447fb89b69e177d52654fe41fa`). Earlier
raw captures, benchmark scripts, and earlier scoreboard documents are
byte-identical to the increment 13 tree. `bench/scoreboard.sh` is unchanged.
`README.md` (sha256
`b4843cc6cefd867ff550ecc8ade89ffcc8ad31be400018c907037ba3e092bd89`) has one
new sentence in the lifecycle section: on a benchmark, prepare, setup, or
conclude failure, hyperfart exits 1 before running cleanup and writes no report
or export file. No other README change and no source or test change occurred in
this increment.

## Environment and provenance

Final session environment block from trial 1:

```
utc_timestamp: 2026-12-17T00:06:41Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  01:06:41 up 2 days,  7:40,  1 user,  load average: 1,35, 1,47, 1,14
hyperfart_binary: ./bin/hyperfart
hyperfart_sha256: 130a9c411f15ddffae8720b81b781ab639e04ed0f3a1a291a87b2ae1ec7ecb24
hyperfart_size_bytes: 424008
hyperfart_library_count: 6
hyperfine_binary: /usr/bin/hyperfine
hyperfine_sha256: 196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d
hyperfine_size_bytes: 1440664
hyperfine_library_count: 4
```

Session end:

```
utc_timestamp_end: 2026-12-17T00:07:03Z
uptime_after:  01:07:03 up 2 days,  7:41,  1 user,  load average: 1,39, 1,48, 1,15
```

The session ran from 00:06:41Z to 00:07:03Z. One-minute load readings were
1.35, 1.40, 1.40, 1.37, 1.37, and 1.39; the start-to-end change was +0.04,
below the +1 disruption threshold. Five-minute load was 1.47 to 1.48 and
fifteen-minute load was 1.14 to 1.15. Maximum trial-mean variation was 14.81%
(hyperfart overhead); all other blocks were at or below 7.49%. The session was
not disrupted and was not rerun; no attempt1 file exists. Hyperfine printed no
first-run warning. Hyperfart reported `Outliers: 2` for sleep 0.05 trial 1,
`Outliers: 1` for sleep 0.05 trial 2, and 0 in all other blocks.

`make clean`, `make build`, and `make test` on the final tree exited 0 with 0
compiler warnings, 989 `ok:` lines, and 0 failures. Counts: `test_statistics`
83, `test_tokenizer` 22, `test_parameters` 91, `test_environment` 37,
`test_shell_syntax` 67, `test_cli` 445, `test_export` 62, `test_posix` 67,
`cli_tests.sh` 115. No root `.mod` file exists.

## Fresh scoreboard session

The final binary `130a9c41...` (424008 bytes) differs from the scoreboard 8
binary `3782e88b...` (344024 bytes): this increment adds lifecycle options and
the environment and failure options from increment 12. Scoreboard 8 and earlier
timing claims belong to their own binaries and are compared below as
cross-session values.

### Overhead

Section 3 values are hyperfine `Wall Time` means for the two overhead
commands, in milliseconds.

| tool | trial 1 [ms] | trial 2 [ms] | trial 3 [ms] | median [ms] | spread [ms] | range [ms] | overlap with hyperfine |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 9.3 | 8.2 | 8.1 | 8.2 | 1.2 | 8.1-9.3 | no |
| hyperfine | 10.7 | 10.2 | 10.1 | 10.2 | 0.6 | 10.1-10.7 | no |

Derived: ranges do not overlap; median difference hyperfine minus hyperfart
is +2.0 ms (hyperfart lower). It exceeds the hyperfart spread 1.2 ms by
0.8 ms and the hyperfine spread 0.6 ms by 1.4 ms; minimum margin 0.8 ms is at
least 1 µs. The amended rule declares a measurable difference with hyperfart
lower. Falsifier: overlapping ranges, a median difference not exceeding both
spreads, or a margin below 1 µs would remove the declaration. This is total
tool wall time as implemented and does not isolate spawn cost.

### Startup

Section 2 values are hyperfine `Wall Time` means for `--version`, in
microseconds.

| tool | trial 1 [µs] | trial 2 [µs] | trial 3 [µs] | median [µs] | spread [µs] | range [µs] | overlap with hyperfine |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 326.2 | 306.8 | 307.4 | 307.4 | 19.4 | 306.8-326.2 | yes |
| hyperfine | 340.3 | 316.6 | 321.8 | 321.8 | 23.7 | 316.6-340.3 | yes |

Derived: ranges overlap from 316.6 to 326.2 µs; median difference is
+14.4 µs. No difference is declared. Falsifier: non-overlapping ranges with a
median difference exceeding both spreads by at least 1 µs would declare one.

### Known-duration statistics

Means are reported means in seconds, 20 runs after 2 warmup. Hyperfine values
use exact CSV means; hyperfart values have 6 decimals.

| workload | tool | trials 1-3 mean [s] | median [s] | spread [s] | range [s] | overlap with hyperfine |
|---|---|---|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.050485, 0.050448, 0.050459 | 0.050459 | 0.000037 | 0.050448-0.050485 | no |
| sleep 0.05 | hyperfine | 0.0505079821, 0.05053321915, 0.0505010079 | 0.0505079821 | 0.00003221125 | 0.0505010079-0.05053321915 | no |
| sleep 0.10 | hyperfart | 0.100424, 0.100465, 0.100485 | 0.100465 | 0.000061 | 0.100424-0.100485 | yes |
| sleep 0.10 | hyperfine | 0.10047886845, 0.1004945976, 0.1005293053 | 0.1004945976 | 0.00005043685 | 0.10047886845-0.1005293053 | yes |

Derived for sleep 0.05: ranges do not overlap; hyperfart maximum 0.050485 is
16.0079 µs below hyperfine minimum 0.0505010079. Median difference is
+48.9821 µs (hyperfine higher, hyperfart lower). It exceeds the hyperfart
spread 37 µs by 11.9821 µs and the hyperfine spread 32.21125 µs by
16.77085 µs; minimum margin 11.9821 µs is at least 1 µs. The amended rule
declares a measurable difference with hyperfart lower by 48.9821 µs.
Falsifier: overlapping ranges, a median difference not exceeding both spreads,
or a margin below 1 µs would remove the declaration.

Derived for sleep 0.10: ranges overlap from 0.10047886845 to 0.100485
(6.13155 µs); median difference is +29.5976 µs. No difference is declared.
Falsifier: non-overlapping ranges with a median difference exceeding both
spreads by at least 1 µs would declare one.

### Comparison with scoreboard 8 and earlier claims

Scoreboard 8 (`3782e88b...`, 344024 bytes) comparison:

| comparison | scoreboard 8 median [range] | scoreboard 9 median [range] | overlap | difference | amended-rule result |
|---|---|---|---:|---:|---|
| overhead hyperfart [ms] | 8.7 [8.5-8.8] | 8.2 [8.1-9.3] | yes | -0.5 ms | no session shift |
| overhead hyperfine [ms] | 11.2 [11.1-11.2] | 10.2 [10.1-10.7] | no | -1.0 ms | declared lower (margin 0.4 ms above new spread 0.6 ms, 0.9 ms above old spread 0.1 ms) |
| startup hyperfart [µs] | 311.9 [305.4-315.2] | 307.4 [306.8-326.2] | yes | -4.5 µs | no shift |
| startup hyperfine [µs] | 317.7 [314.2-322.2] | 321.8 [316.6-340.3] | yes | +4.1 µs | no shift |
| sleep 0.05 hyperfart [s] | 0.050464 [0.050433-0.050496] | 0.050459 [0.050448-0.050485] | yes | -5 µs | no shift |
| sleep 0.05 hyperfine [s] | 0.050553199 [0.050499334-0.050629467] | 0.050507982 [0.050501008-0.050533219] | yes | -45.22 µs | no shift |
| sleep 0.10 hyperfart [s] | 0.100553 [0.100484-0.100555] | 0.100465 [0.100424-0.100485] | yes | -88 µs | no shift |
| sleep 0.10 hyperfine [s] | 0.100555758 [0.100529614-0.100663379] | 0.100494598 [0.100478868-0.100529305] | no | -61.16 µs | no shift (difference below old spread 133.76 µs) |

Derived: scoreboard 8 declared overhead hyperfart lower by 2.5 ms, startup no
difference, sleep 0.05 no difference, and sleep 0.10 no difference. Those four
within-session claims keep the same direction or no-difference outcome in
scoreboard 9 except sleep 0.05, which is now declared hyperfart lower by
48.9821 µs. Against scoreboard 6 (`81e8204a...`), sleep 0.10 was declared
hyperfart lower by 77.18715 µs; that declaration did not reproduce in
scoreboard 8 (+2.75845 µs, overlapping ranges) or in the five-trial alternating
check (+17.17195 µs, overlapping ranges), and it does not reproduce in
scoreboard 9 (+29.5976 µs, overlapping ranges). The hypothesis that the
scoreboard 6 sleep 0.10 difference came from session load or trial variance
remains standing and is not refuted. Falsifier: a non-overlapping 77 µs-scale
difference persisting across alternating trials and sessions; none was
observed. Per-tool against scoreboard 6 under the amended rule: sleep 0.05
ranges overlap for both tools (hyperfart -50 µs, hyperfine -3.72 µs), so no
shift; hyperfart sleep 0.10 ranges do not overlap but its -46 µs difference is
below the new spread 61 µs, so no shift; hyperfine sleep 0.10 ranges do not
overlap and its -93.59 µs difference exceeds the old spread 48.31 µs and the
new spread 50.44 µs (minimum margin 43.15 µs), so hyperfine sleep 0.10 is
declared lower than scoreboard 6 by 93.59 µs. Overhead and startup per-tool
ranges overlap with scoreboard 6, and the scoreboard 6 overhead declaration
(2.1 ms hyperfart lower) persists at 2.0 ms in scoreboard 9.

Footprint: measured 424008 bytes is 0.2943143 times hyperfine's 1440664 bytes
(29.43% of hyperfine; hyperfine is 3.3977 times larger). Against scoreboard 8's
344024 bytes it is 1.23250 times larger (+79984 bytes, +23.25%); against
scoreboard 6's 206216 bytes it is 2.05614 times larger (+217792 bytes,
+105.61%). Falsifier for a claim that binary size caused a timing change: a
measurable startup difference; startup ranges overlap with scoreboard 8
(hf -4.5 µs, hfn +4.1 µs) despite the 79984-byte growth, and no startup
difference is declared.

## Closing state

Implemented, verified by the 989 checks on this binary:

- Direct mode without a shell and shell mode through `sh`, an explicit shell
  option, or `--shell=none`; direct-mode shell syntax guard; shell startup
  calibration with 50 empty commands and clamped subtraction.
- Prepare, setup, conclude, and cleanup lifecycle commands with parameter
  substitution, selected-shell or `sh` execution, active `--env` overrides,
  inherited output, untimed lifecycle execution, and abort-before-cleanup
  failure behavior.
- Parameter scan `-P`/`-D` and parameter lists `-L` with reference expansion
  order; `--env` assignments; `--ignore-failure`/`-i`; `--show-output` accepted
  as a documented no-op.
- Wall-clock JSON, CSV, and Markdown exports with the hyperfine-compatible
  schema; percent confidence interval and Cohen's d report lines; low-run
  warning; JSON per-measurement exit codes including `null` for signals.
- EINTR runtime test for the waitpid retry; deterministic O(n log n) median
  sort with identical results and probe timings recorded in
  `bench/raw-sort-probe.txt`.

Not implemented: `--command-name`, `--style`, `--output`/`--input`,
non-wall-clock metrics, Windows shell handling, and output suppression by
default (hyperfart always inherits child output; `--show-output` is a no-op).
Lifecycle commands accept one setup and one cleanup value, repeatable conclude
values with the 1-or-N count rule, and no equals forms.

Measured on binary `130a9c41...` (424008 bytes): 989 `ok:` lines, 0 failures,
0 compiler warnings; overhead 8.2 ms hyperfart versus 10.2 ms hyperfine,
declared hyperfart lower by 2.0 ms; startup no difference (overlap); sleep 0.05
declared hyperfart lower by 48.9821 µs; sleep 0.10 no difference (overlap).
Earlier measured claims remain attached to their binaries: scoreboard 8 to
`3782e88b...` and scoreboard 6 to `81e8204a...`.

## Conclusions

- Measured (build and tests): `make clean`, `make build`, and `make test` exit
  0 with 0 compiler warnings, 989 `ok:` lines, and 0 failures; final binary
  hash and size are unchanged from the increment 13 binary. Falsifier: a
  failing check, a compiler warning, a changed binary hash, or a root `.mod`.
- Derived and measured (fresh scoreboard): overhead is 8.2 ms hyperfart versus
  10.2 ms hyperfine, non-overlapping, difference 2.0 ms, minimum margin
  0.8 ms above spreads, declared with hyperfart lower. Startup ranges overlap,
  difference +14.4 µs, no difference. Sleep 0.05 ranges do not overlap,
  difference +48.9821 µs, minimum margin 11.9821 µs above spreads, declared
  hyperfine higher (hyperfart lower). Sleep 0.10 ranges overlap, difference
  +29.5976 µs, no difference. Falsifier for each declaration: overlapping
  ranges, a median difference not exceeding both spreads, or a margin below
  1 µs.
- Derived (cross-session): against scoreboard 8, overhead hyperfine shifts
  lower by 1.0 ms under the amended rule, overhead hyperfart and both startup
  and sleep rows do not shift or overlap, and sleep 0.05 changes from no
  difference to a declared hyperfart-lower difference within this session.
  Falsifier: non-overlapping ranges with a difference exceeding both spreads
  by at least 1 µs; the table records overlap where no shift is declared.
- Hypothesis (standing): the scoreboard 6 sleep 0.10 difference came from
  session load or trial variance; scoreboard 8, the five-trial alternating
  check, and scoreboard 9 all fail to reproduce it. Test that would settle the
  cause: alternate the two binaries or run under matched load; persistence of a
  non-overlapping 77 µs difference would refute the session-variance
  explanation.
- Measured (README): the lifecycle section now states that a benchmark,
  prepare, setup, or conclude failure exits 1 before running cleanup and
  writes no report or export file; no other README edit was made. Falsifier:
  an unexpected README change outside that sentence.

## Limits

- One shared machine and kernel (`Linux 7.3.8-378.current x86_64`, AMD Ryzen
  9 9950X3D, 32 logical CPUs) with warm caches and background desktop
  processes. Scoreboard 9 one-minute load was 1.35-1.40; scoreboard 8 load was
  0.48-0.63; scoreboard 6 load was 1.23-1.36; the five-trial alternating check
  load was 0.34-0.47. Cross-session comparisons include machine-state and
  binary differences.
- The scoreboard uses three trials, 20 runs, and 2 warmup; spreads are coarse
  and comparisons use reported trial means only. Hyperfine startup and
  overhead means are read from displayed tables (0.1 µs and 0.1 ms precision);
  hyperfine sleep means use full CSV rows. The amended rule declares a
  difference only when trial ranges do not overlap, the median difference
  exceeds both spreads, and the margin above each spread is at least 1 µs.
- The final binary differs from scoreboard 8's binary (`3782e88b...`, 344024
  bytes) and scoreboard 6's binary (`81e8204a...`, 206216 bytes). Scoreboard 8
  timing claims remain attached to `3782e88b...`; the binary growth includes
  the increment 12 and 13 code, and startup overlap is the falsifier test for a
  binary-size timing effect.
- No feature or source change occurred in this increment; lifecycle, env,
  ignore-failure, export, and EINTR behaviors are those tested by the 989
  checks on this binary.
