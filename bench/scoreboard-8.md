# hyperfart increment 11 measurement refresh, EINTR test, sort decision, sleep 0.10 repeat

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

Recorded on 2026-12-16 UTC and 2026-12-17 local. Final binary: `bin/hyperfart`,
size 344024 bytes, sha256
`3782e88b9825f5363677883b7b72643c49949659905b12757ed2c4f973c9feea`. Final
`FFLAGS` is `-std=f2023 -Wall -Wextra`. The build remains gfortran-only with no
C source file.

Raw evidence:

- `bench/raw-scoreboard-8.txt`: 282 lines, sha256
  `2601637c6504f962c029eb7b68c74901351558a00c7ad0e09acc535fcc52b7fe`.
- `bench/raw-sleep010-check-2.txt`: 190 lines, sha256
  `ae56d82946e3e8d30b4382e877352b957207bc31a50c9d0fefc0acc80d7c5474`.
- `bench/raw-sort-probe.txt`: 138 lines, sha256
  `e8d898e2702b0cc3fcc96d6fcb220376acb32bdc1d808c6b3427831dddd4e587`.

Changed files: `test/test_posix.f90`, `test/test_statistics.f90`,
`src/statistics.f90`, `bench/sleep010-check.sh`, and `Makefile` (the Fortran
test compile rules pass `-J $(TEST_MOD_DIR)` beside `-I $(TEST_MOD_DIR)` so
test modules are written into `build-test/mod`, not the repository root). New files:
`bench/raw-sort-probe.txt`, `bench/raw-scoreboard-8.txt`,
`bench/raw-sleep010-check-2.txt`, `bench/scoreboard-8.md`. All earlier raw
captures, `bench/scoreboard.sh`, `bench/control-sleep.sh`,
`bench/shell-validation.sh`, `bench/ref_timer.c`, and earlier scoreboard
documents are byte-identical to the baseline. `bench/sleep010-check.sh`
accepts an optional trial count via `TRIALS` (default 3); no command, run
count, warmup count, or order rule changed.

`make clean`, `make build`, and `make test` on the final tree exited 0 with 0
compiler warnings, 709 `ok:` lines, and 0 failures. Counts: `test_statistics`
83, `test_tokenizer` 22, `test_parameters` 91, `test_shell_syntax` 67,
`test_cli` 267, `test_export` 56, `test_posix` 42, `cli_tests.sh` 81. The
baseline tree before changes had 697 `ok:` lines with 0 warnings and binary
`dad667879370b05485b47232e47a9c5d9d4068f983c11ad398fe3fc38f0bec62` (339928
bytes).

## Environment and provenance

Final scoreboard session environment block from trial 1:

```
utc_timestamp: 2026-12-16T23:01:40Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  00:01:40 up 2 days,  6:35,  1 user,  load average: 0,63, 0,64, 1,26
hyperfart_binary: ./bin/hyperfart
hyperfart_sha256: 3782e88b9825f5363677883b7b72643c49949659905b12757ed2c4f973c9feea
hyperfart_size_bytes: 344024
hyperfart_library_count: 6
hyperfine_binary: /usr/bin/hyperfine
hyperfine_sha256: 196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d
hyperfine_size_bytes: 1440664
hyperfine_library_count: 4
```

Final scoreboard session end:

```
utc_timestamp_end: 2026-12-16T23:02:01Z
uptime_after:  00:02:01 up 2 days,  6:36,  1 user,  load average: 0,48, 0,61, 1,23
```

The scoreboard session ran from 23:01:40Z to 23:02:01Z. One-minute load
readings were 0.63, 0.53, 0.53, 0.57, 0.57, and 0.48; the start-to-end change
was -0.15, below the +1 disruption threshold. Five-minute load was 0.61 to
0.64 and fifteen-minute load was 1.23 to 1.26. Maximum trial-mean variation
was 3.53% (hyperfart overhead); all other blocks were at or below 3.21%. The
session was not disrupted and was not rerun; no attempt1 file exists.
Hyperfine printed no first-run warning in this capture. Hyperfart reported
`Outliers: 3` for sleep 0.10 trial 2 and 0 elsewhere.

The five-trial sleep check ran from 23:02:24Z to 23:02:46Z, on the same
binary and machine. Its one-minute load readings were 0.42, 0.47, 0.47, 0.43,
0.43, 0.40, 0.40, 0.37, 0.37, and 0.34; the start-to-end change was -0.08,
five-minute load was 0.55 to 0.59, and fifteen-minute load was 1.18 to 1.21.
Maximum trial-mean variation was 0.155% (hyperfart) and 0.148% (hyperfine).
The check was not disrupted and was not rerun. Hyperfart reported `Outliers: 2`
in trial 4 and 0 in trials 1, 2, 3, and 5.

## Waitpid EINTR runtime test

Probe source: `/tmp/opencode/eintr_probe.f90`. Probe compile command:

```
cd /tmp/opencode && gfortran -std=f2023 -Wall -Wextra -I /home/hakim/Projects/ai/vibe/hyperfart/build/mod eintr_probe.f90 /home/hakim/Projects/ai/vibe/hyperfart/build/tokenizer.o /home/hakim/Projects/ai/vibe/hyperfart/build/posix.o -o eintr_probe
```

The compile exited 0 with 0 warnings. The probe declares `c_signal` as
`signal`, `c_siginterrupt` as `siginterrupt`, and `c_ualarm` as `ualarm`
through `bind(c)`, installs a module `alarm_handler(sig) bind(c)` with
`c_funloc`, calls `siginterrupt(14, 1)` to clear `SA_RESTART`, starts
`ualarm(20000, 20000)` (repeating every 20 ms), and runs a prepared
`sleep 0.2` through `prepare_command` and `run_prepared_command`. It cancels
the timer with `ualarm(0, 0)` and restores the default handler with
`signal(14, c_null_funptr)`.

Measured probe output (exit 0):

```
alarm_count=10
last_signal=14
status=0
message=
elapsed=    0.200468
PROBE PASS
```

Mechanism control: `/tmp/opencode/no_retry_probe.f90` was linked against
`/tmp/opencode/posix_noretry.f90`, a copy of `src/posix.f90` in which the
`waitpid` EINTR retry loop is replaced by one `waitpid` call whose diagnostic
reports errno. The control output was:

```
alarm_count=1
last_signal=14
status=1
message=waitpid failed errno=4
elapsed=    0.020045
PROBE FAIL
```

Derived: with `siginterrupt(14, 1)`, SIGALRM delivered during `waitpid`
returns EINTR (errno 4); without the retry loop the call fails at the first
20 ms signal with `waitpid failed`, and with the existing retry loop the
prepared `sleep 0.2` exits 0 after 10 handler invocations. The control is
the mechanism trace that the retry branch ran. Falsifier: a no-retry control
that returned status 0, or a retrying run that completed before any alarm or
returned a nonzero status.

Test added to `test/test_posix.f90` under a module `test_posix_alarm_mod`
and the existing program. It installs `alarm_handler`, clears `SA_RESTART`
with `siginterrupt(14, 1)`, starts `ualarm(20000, 20000)`, runs the prepared
`sleep 0.2`, cancels the timer, records elapsed time, restores
`signal(14, c_null_funptr)`, and checks: tokenize and prepare status 0,
`siginterrupt` returns 0, both `monotonic_seconds` calls succeed, prepared
run status 0, message empty, `alarm_count >= 1`, and elapsed `>= 0.15 s`.
These are 9 new checks; `test_posix` rose from 33 to 42 `ok:` lines and no
existing check changed. The test compile rule passes `-J $(TEST_MOD_DIR)`,
so `test_posix_alarm_mod.mod` is written into `build-test/mod` and removed by
`make clean`; `find . -maxdepth 1 -name '*.mod'` is empty after
`make clean && make test`.

## Sort decision

The probe source, compile and run commands, and both runs are recorded in
`bench/raw-sort-probe.txt`. The probe uses `system_clock` (measured rate
1000 Hz, 1 ms resolution) on a deterministic LCG array of positive real64
values in [1, 101). Times are in seconds, each run measured on the baseline
insertion sort:

| N | median [s] | count_outliers [s] | combined [s] | run |
|---:|---:|---:|---:|---:|
| 10000 | 0.032 | 0.048 | 0.080 | 1 |
| 10000 | 0.023 | 0.046 | 0.069 | 2 |
| 20000 | 0.092 | 0.188 | 0.280 | 1 |
| 20000 | 0.093 | 0.206 | 0.299 | 2 |
| 50000 | 0.586 | 1.159 | 1.745 | 1 |
| 50000 | 0.576 | 1.152 | 1.728 | 2 |

Measured total wall of `./bin/hyperfart --runs 20000 'true'` on the baseline
binary, bracketed with `date +%s%N`: 3.349184534 s (exit 0, stderr empty,
load 0.28-0.34). Five percent of that wall is 0.1674592267 s.

Decision rule fixed before measuring: replace insertion sort if the probe's
combined median + count_outliers time at N = 20000 is at least 5% of the
measured total wall, or at least 0.1 s. Derived: observed 0.280 s and
0.299 s exceed 0.1674592267 s and 0.1 s, so the rule triggered replacement.

`src/statistics.f90` `sort_ascending` now is a bottom-up pure stable merge
sort with an allocatable `work(n)` array. It orders values ascending and
takes the left run first when values are equal. The probe re-run against the
new objects gives (both runs identical):

| N | median [s] | count_outliers [s] | combined [s] |
|---:|---:|---:|---:|
| 10000 | 0.001 | 0.002 | 0.003 |
| 20000 | 0.001 | 0.004 | 0.005 |
| 50000 | 0.004 | 0.009 | 0.013 |

The median values (50.533985136, 50.517291738, 50.796783528) and outlier
counts (0) are identical before and after at all three sizes. The post-change
times are at or near the 1 ms clock resolution; at N = 20000 the measured
combined time falls from 0.280 s to 0.005 s, about 56 times lower. A test in
`test/test_statistics.f90` uses 600 deterministic LCG values with two
extreme values, an internal insertion-sort reference, and checks reference
outliers >= 1, median equality, and outlier-count equality; 3 new checks,
`test_statistics` rose from 80 to 83 `ok:` lines, and all existing vectors
pass unchanged.

## Fresh scoreboard session

The final binary `3782e88b...` (344024 bytes) differs from the scoreboard 6
binary `81e8204a...` (206216 bytes): this increment replaces the median sort
in `src/statistics.f90`. Scoreboard 6 and earlier timing claims belong to
their own binaries and are compared below as cross-session values.

### Overhead

Section 3 values are hyperfine `Wall Time` means for the two overhead
commands, in milliseconds.

| tool | trial 1 [ms] | trial 2 [ms] | trial 3 [ms] | median [ms] | spread [ms] | range [ms] | overlap with hyperfine |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 8.7 | 8.8 | 8.5 | 8.7 | 0.3 | 8.5-8.8 | no |
| hyperfine | 11.1 | 11.2 | 11.2 | 11.2 | 0.1 | 11.1-11.2 | no |

Derived: ranges do not overlap; median difference hyperfine minus hyperfart
is +2.5 ms (hyperfart lower). It exceeds the hyperfart spread 0.3 ms by
2.2 ms and the hyperfine spread 0.1 ms by 2.4 ms; minimum margin 2.2 ms is
at least 1 µs. The amended rule declares a measurable difference with
hyperfart lower. Falsifier: overlapping ranges, a median difference not
exceeding both spreads, or a margin below 1 µs would remove the declaration.
This is total tool wall time as implemented and does not isolate spawn cost.

### Startup

Section 2 values are hyperfine `Wall Time` means for `--version`, in
microseconds.

| tool | trial 1 [µs] | trial 2 [µs] | trial 3 [µs] | median [µs] | spread [µs] | range [µs] | overlap with hyperfine |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 315.2 | 305.4 | 311.9 | 311.9 | 9.8 | 305.4-315.2 | yes |
| hyperfine | 317.7 | 314.2 | 322.2 | 317.7 | 8.0 | 314.2-322.2 | yes |

Derived: ranges overlap from 314.2 to 315.2 µs; median difference is
+5.8 µs. No difference is declared. Falsifier: non-overlapping ranges with a
median difference exceeding both spreads by at least 1 µs would declare one.

### Known-duration statistics

Means are reported means in seconds, 20 runs after 2 warmup. Hyperfine values
use exact CSV means; hyperfart values have 6 decimals.

| workload | tool | trials 1-3 mean [s] | median [s] | spread [s] | range [s] | overlap with hyperfine |
|---|---|---|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.050496, 0.050464, 0.050433 | 0.050464 | 0.000063 | 0.050433-0.050496 | no |
| sleep 0.05 | hyperfine | 0.0504993344, 0.05062946675, 0.05055319905 | 0.05055319905 | 0.00013013235 | 0.0504993344-0.05062946675 | no |
| sleep 0.10 | hyperfart | 0.100555, 0.100484, 0.100553 | 0.100553 | 0.000071 | 0.100484-0.100555 | yes |
| sleep 0.10 | hyperfine | 0.10055575845, 0.100529614, 0.1006633788 | 0.10055575845 | 0.0001337648 | 0.100529614-0.1006633788 | yes |

Derived for sleep 0.05: ranges do not overlap; hyperfart maximum 0.050496 is
3.3344 µs below hyperfine minimum 0.0504993344. Median difference is
+89.19905 µs. It exceeds the hyperfart spread 63 µs by 26.19905 µs but is
40.9333 µs smaller than the hyperfine spread 130.13235 µs. The amended rule
requires the difference to exceed both spreads, so no difference is
declared. Falsifier: a difference exceeding both spreads with margin at
least 1 µs would declare one.

Derived for sleep 0.10: ranges overlap from 0.100529614 to 0.100555
(25.386 µs); median difference is +2.75845 µs. No difference is declared.
Falsifier: non-overlapping ranges with a median difference exceeding both
spreads by at least 1 µs would declare one.

### Comparison with scoreboard 6 and earlier claims

Scoreboard 6 (`81e8204a...`, 206216 bytes) comparison:

| comparison | scoreboard 6 median [range] | scoreboard 8 median [range] | overlap | difference | amended-rule result |
|---|---|---|---:|---:|---|
| overhead hyperfart [ms] | 8.5 [8.0-8.6] | 8.7 [8.5-8.8] | yes | +0.2 ms | no session shift |
| overhead hyperfine [ms] | 10.6 [10.0-10.8] | 11.2 [11.1-11.2] | no | +0.6 ms | no shift (difference below old spread 0.8 ms) |
| startup hyperfart [µs] | 303.0 [291.3-342.9] | 311.9 [305.4-315.2] | yes | +8.9 µs | no shift |
| startup hyperfine [µs] | 334.7 [307.7-344.9] | 317.7 [314.2-322.2] | yes | -17.0 µs | no shift |
| sleep 0.05 hyperfart [s] | 0.050509 [0.050447-0.050512] | 0.050464 [0.050433-0.050496] | yes | -45 µs | no shift |
| sleep 0.05 hyperfine [s] | 0.050511697 [0.050509458-0.050553674] | 0.050553199 [0.050499334-0.050629467] | yes | +41.50 µs | no shift |
| sleep 0.10 hyperfart [s] | 0.100511 [0.100508-0.100522] | 0.100553 [0.100484-0.100555] | yes | +42 µs | no shift |
| sleep 0.10 hyperfine [s] | 0.100588187 [0.100566758-0.100615067] | 0.100555758 [0.100529614-0.100663379] | yes | -32.43 µs | no shift |

Derived: every scoreboard 6 versus scoreboard 8 per-tool comparison either
overlaps or has a difference below a spread, so no per-tool session shift is
declared. Scoreboard 6 declared an overhead difference of 2.1 ms hyperfart
lower and a sleep 0.10 difference of 77.18715 µs hyperfart lower. The
overhead claim persists in direction and is declared at 2.5 ms in this
session. The sleep 0.10 claim does not reproduce in this fresh session: the
difference is +2.75845 µs with overlapping ranges, and neither tool's range
is shifted from scoreboard 6 under the amended rule. Scoreboard 6 and
scoreboard 7 startup and sleep 0.05 no-difference claims persist.

### Footprint

Measured: 344024 bytes is 0.2387954 times hyperfine's 1440664 bytes (23.88%
of hyperfine; hyperfine is 4.1877 times larger). Against scoreboard 6's
206216 bytes it is 1.66827 times larger (+137808 bytes, +66.83%); against
scoreboard 7's 339928 bytes it is 1.01205 times larger (+4096 bytes, +1.20%).
Falsifier for a claim that binary size caused a timing change: a measurable
startup difference; startup ranges overlap with scoreboard 6 and differ by
+8.9 µs.

## Sleep 0.10 five-trial alternating check

Protocol: 5 trials, 20 runs, 2 warmup, alternating block order. Odd trials
run hyperfart first then hyperfine; even trials run hyperfine first then
hyperfart. Both tools run `sleep 0.10`; hyperfine exports CSV. Raw file:
`bench/raw-sleep010-check-2.txt`, session 23:02:24Z to 23:02:46Z, final
binary `3782e88b...`, 344024 bytes.

Reported trial means in seconds:

| tool | trial | position | mean [s] | stddev [s] | min [s] | max [s] | outliers |
|---|---:|---|---:|---:|---:|---:|---:|
| hyperfart | 1 | A (first) | 0.100554 | 0.000061 | 0.100477 | 0.100672 | 0 |
| hyperfine | 1 | B (second) | 0.10063950215 | 0.00007905358 | 0.100483771 | 0.10083111 | n/a |
| hyperfine | 2 | A (first) | 0.10070122395 | 0.00008681256 | 0.100577011 | 0.10091299 | n/a |
| hyperfart | 2 | B (second) | 0.100568 | 0.000088 | 0.100455 | 0.100768 | 0 |
| hyperfart | 3 | A (first) | 0.100635 | 0.000082 | 0.100463 | 0.100787 | 0 |
| hyperfine | 3 | B (second) | 0.10056425105 | 0.00006934406 | 0.100470121 | 0.100707661 | n/a |
| hyperfine | 4 | A (first) | 0.10055250655 | 0.00005098897 | 0.100482781 | 0.100731281 | n/a |
| hyperfart | 4 | B (second) | 0.100497 | 0.000114 | 0.100400 | 0.100827 | 2 |
| hyperfart | 5 | A (first) | 0.100479 | 0.000068 | 0.100381 | 0.100725 | 0 |
| hyperfine | 5 | B (second) | 0.10057117195 | 0.00008129309 | 0.100510081 | 0.10081053 | n/a |

Summary and amended-rule check:

| tool | trial means [s] | median [s] | spread [s] | range [s] |
|---|---|---|---:|---:|---|
| hyperfart | 0.100554, 0.100568, 0.100635, 0.100497, 0.100479 | 0.100554 | 0.000156 | 0.100479-0.100635 |
| hyperfine | 0.10063950215, 0.10070122395, 0.10056425105, 0.10055250655, 0.10057117195 | 0.10057117195 | 0.0001487174 | 0.10055250655-0.10070122395 |

Derived: ranges overlap from 0.10055250655 to 0.100635 (82.49345 µs). The
hyperfine minus hyperfart median difference is +17.17195 µs (hyperfine
higher, hyperfart lower). Because the ranges overlap, the amended rule
declares no difference. Falsifier: non-overlapping ranges with a median
difference exceeding both spreads by at least 1 µs would declare one.

Comparison with scoreboard 6 and the first alternating check:

| session | hyperfart median [range] [s] | hyperfine median [range] [s] | difference | overlap | rule result |
|---|---|---|---|---|---|
| scoreboard 6 | 0.100511 [0.100508-0.100522] | 0.10058818715 [0.10056675815-0.10061506685] | +77.187 µs | no | declared hyperfart lower by 77.187 µs (margin 28.878 µs) |
| first alternating check (3 trials) | 0.100508 [0.100481-0.100532] | 0.100541929 [0.100530414-0.100545344] | +33.929 µs | yes | no difference declared |
| this alternating check (5 trials) | 0.100554 [0.100479-0.100635] | 0.10057117195 [0.10055250655-0.10070122395] | +17.172 µs | yes | no difference declared |

Against scoreboard 6 per tool: hyperfart new range 0.100479-0.100635
overlaps scoreboard 6's 0.100508-0.100522, median difference +43 µs, no
shift. Hyperfine new range 0.10055250655-0.10070122395 overlaps scoreboard
6's 0.10056675815-0.10061506685, median difference -17.015 µs, no shift.
Measured and derived conclusion: the scoreboard 6 77.187 µs hyperfart-lower
difference does not persist in the five-trial alternating check or in the
fresh scoreboard session. The three estimates keep the same sign but the
magnitude falls from +77.187 µs to +33.929 µs to +17.172 µs, with overlap in
both later checks. Falsifier for the hypothesis that the scoreboard 6 shift
was session or trial variance: a non-overlapping 77 µs-scale difference
persisting across alternating trials and sessions; none was observed.

Hypothesis outcome: the session-variance hypothesis stands and is not
refuted. This check is not a controlled matched-load test: one-minute load
was 0.34-0.47 here, 5.67-6.24 in the first alternating check, and 1.23-1.36
in scoreboard 6, and the binary changed from `81e8204a...` to `3782e88b...`.
A test that would settle the cause is to alternate the two binaries or run
both under matched load; a non-overlapping 77 µs difference returning with
matched load and startup would refute the session-variance explanation.

## Conclusions

- Measured (build and tests): `make clean`, `make build`, and `make test`
  exit 0 with 0 compiler warnings, 709 `ok:` lines, and 0 failures; all 697
  prior checks remain, with 9 new EINTR checks and 3 new statistics checks.
  Falsifier: a failing check, a compiler warning, or a missing prior check.
- Measured and derived (EINTR): the prepared `sleep 0.2` under repeating
  20 ms SIGALRM with `siginterrupt(14, 1)` returns status 0, empty message,
  10 handler invocations, and elapsed 0.200468 s; the no-retry control fails
  at the first signal with `waitpid failed errno=4`. Falsifier: a status 0
  no-retry control or a nonzero retrying run before the first alarm.
- Measured and derived (sort): the baseline insertion-sort probe at
  N = 20000 took 0.280 s and 0.299 s combined, above the 5% wall threshold
  0.1674592267 s and the 0.1 s threshold; the merge sort gives 0.005 s with
  identical medians and outlier counts. Falsifier: probe time below both
  thresholds, or a changed median or outlier result on any existing or new
  vector.
- Derived and measured (fresh scoreboard): overhead is 8.7 ms hyperfart
  versus 11.2 ms hyperfine, non-overlapping, difference 2.5 ms, margin
  2.2 ms above spreads, declared with hyperfart lower. Startup ranges
  overlap, difference +5.8 µs, no difference. Sleep 0.05 ranges do not
  overlap but the +89.199 µs difference is below the hyperfine spread
  130.132 µs, so no difference. Sleep 0.10 ranges overlap, difference
  +2.758 µs, no difference. Falsifier for each declaration: overlapping
  ranges, a median difference not exceeding both spreads, or a margin below
  1 µs.
- Hypothesis (standing): the scoreboard 6 sleep 0.10 shift came from session
  load or trial variance; it is not refuted because the shift does not
  persist in the fresh scoreboard (+2.758 µs, overlapping) or the five-trial
  alternating check (+17.172 µs, overlapping). Test: alternate the two
  binaries or repeat under matched load; persistence of a non-overlapping
  77 µs difference would refute it.

## Limits

- One shared machine and kernel (`Linux 7.3.8-378.current x86_64`, AMD Ryzen
  9 9950X3D, 32 logical CPUs) with warm caches and background desktop
  processes. Scoreboard session one-minute load was 0.48-0.63; sleep check
  load was 0.34-0.47; scoreboard 6 load was 1.23-1.36 and the first
  alternating check load was 5.67-6.24. Cross-session comparisons include
  machine-state and binary differences.
- The scoreboard uses three trials, 20 runs, and 2 warmup; the sleep check
  uses five trials, 20 runs, and 2 warmup. Spreads are coarse and comparisons
  use reported trial means only. Hyperfine startup and overhead means are
  read from displayed tables (0.1 µs and 0.1 ms precision); hyperfine sleep
  means use full CSV rows.
- The amended rule requires non-overlapping trial ranges, a median
  difference exceeding both spreads, and a margin of at least 1 µs.
- The EINTR test uses SIGALRM with a repeating 20 ms `ualarm` and
  `siginterrupt(14, 1)` on single-threaded Linux/glibc; the handler writes a
  module integer from signal context. Async-signal-safety of the test handler
  is not claimed beyond this test, and no macOS or BSD claim is made. The
  test module is compiled with `-J $(TEST_MOD_DIR)`, so its `.mod` file lands
  in `build-test/mod` and `make clean` removes it.
- The sort probe uses `system_clock` at 1000 Hz (1 ms resolution), so
  post-change times of 0.003-0.013 s are near the resolution floor and the
  improvement ratio is a lower bound. Sort scope is `sort_ascending`, used by
  `median`, which affects median and outlier calculations only; other arrays
  and algorithms are unaffected.
- The final binary differs from scoreboard 6's binary (`81e8204a...`,
  206216 bytes) and scoreboard 7's binary (`dad66787...`, 339928 bytes).
  Scoreboard 6 timing claims remain attached to `81e8204a...`; the sleep
  0.10 comparison across binaries also carries the sort-code difference as a
  confound, though the timed loop and 20-run report path are otherwise
  unchanged.
