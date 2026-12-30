# hyperfart increment 17 metrics closeout

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

Recorded on 2026-12-17. Final binary: `bin/hyperfart`, size 445144 bytes,
sha256 `2743a8937825db97c314ee2d1d7a6caa5de73afd19683b3fc6ad1a0e18e0fef3`.
`FFLAGS` is `-std=f2023 -Wall -Wextra`; the build is gfortran-only with no C
source file. Raw scoreboard evidence: `bench/raw-scoreboard-10.txt` (336 lines,
14947 bytes, sha256
`ebe8bc23eb9777968f52e01746434984e8b8d2e27d54299eb598a74820fbcdc5`).

This increment replaces `waitpid` with `wait4`, collects user CPU, system CPU,
CPU total, and peak resident memory alongside wall-clock time, adds `--metrics`
selection with default `time_wall_clock,memory_peak_resident`, updates the
report, JSON, CSV, Markdown, README, and tests, and measures the result on the
current machine. Metric semantics follow hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`.

## Rusage layout probe

Probe files were written under `/tmp/opencode/hf17/` (outside the repository).
Commands:

```
gcc -O2 -o probe2 probe2.c && ./probe2
gfortran -std=f2023 -Wall -Wextra -o probe4 probe4.f90 && ./probe4
```

C probe output (Linux x86_64):

```
sizeof(struct rusage) = 144
offsetof ru_utime = 0
offsetof ru_stime = 16
offsetof ru_maxrss = 32
sizeof timeval = 16
user sec=0 usec=78 system sec=0 usec=0 maxrss=564
```

The C probe forks a child that sleeps 50 ms and calls `wait4`. Fortran `bind(c)`
probe output (same layout, `timeval_t` of two `c_long` values followed by 14
`c_long` fields, total 144 bytes):

```
fortran sizeof(rusage_t)=144
fortran sizeof(timeval_t)=16
wait4 rc=580779 status=0
utime_sec=0 utime_usec=79 stime_sec=0 stime_usec=0
maxrss_kib=812 minflt=25 nvcsw=2
maxrss_bytes=831488
```

The Fortran type size 144 agrees with `sizeof(struct rusage)` 144; the `timeval`
members are 16 bytes each at C offsets 0 and 16, and `ru_maxrss` is at offset
32. `ru_maxrss` is in KiB; the probe reports 812 KiB = 831488 bytes on Linux.
The two probes report different `ru_maxrss` values (564 KiB and 812 KiB); this
is consistent with the inherited-parent floor described below, where pages
inherited from the parent at fork count toward the child peak. Both values are
positive and plausible. Falsifier: any layout-size or offset disagreement, or
zero/negative values from `wait4`.

## Environment and provenance

Final session environment block from trial 1:

```
utc_timestamp: 2026-12-17T07:15:44Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  08:15:44 up 2 days, 14:49,  1 user,  load average: 1,53, 2,46, 2,75
hyperfart_binary: ./bin/hyperfart
hyperfart_sha256: 2743a8937825db97c314ee2d1d7a6caa5de73afd19683b3fc6ad1a0e18e0fef3
hyperfart_size_bytes: 445144
hyperfart_library_count: 6
hyperfine_binary: /usr/bin/hyperfine
hyperfine_sha256: 196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d
hyperfine_size_bytes: 1440664
hyperfine_library_count: 4
```

Session end:

```
utc_timestamp_end: 2026-12-17T07:16:06Z
uptime_after:  08:16:06 up 2 days, 14:50,  1 user,  load average: 2,39, 2,59, 2,79
```

The session ran from 07:15:44Z to 07:16:06Z (22 s). One-minute load readings
recorded at trial starts and ends were 1.53, 1.65, 1.65, 2.17, 2.17, and 2.39;
the start-to-end change was +0.86, below the +1 disruption threshold used in
`bench/scoreboard-9.md`. Five-minute load was 2.46 to 2.59 and fifteen-minute
load was 2.75 to 2.79. Maximum trial-mean variation was 8.23% (hyperfine
startup), computed as `(max - min) / min`. The session was not disrupted and
was not rerun; no attempt file exists. Hyperfine printed no first-run warning.
Hyperfart reported `Outliers: 0` for all blocks in trial 1. Trial 2 reported
`Outliers: 0` on both wall blocks and `Outliers: 1` on both memory blocks;
trial 3 reported `Outliers: 0` on both wall blocks, `Outliers: 1` on the
sleep 0.05 memory block, and `Outliers: 0` on the sleep 0.10 memory block.

`make clean && make build && make test` on the final tree exited 0 with 0
compiler warnings, 1240 `ok:` lines, and 0 failures. Counts: `test_statistics`
83, `test_tokenizer` 22, `test_parameters` 91, `test_environment` 37,
`test_shell_syntax` 67, `test_metrics` 139, `test_cli` 481, `test_export` 96,
`test_posix` 84, and `cli_tests.sh` 140. No root `.mod` file exists.

## Sleep 0.05 metric sanity values

Command:

```
./bin/hyperfart --runs 1 --export-json sanity-sleep.json \
  --export-csv sanity-sleep.csv --export-markdown sanity-sleep.md 'sleep 0.05'
```

Measured report and JSON values (one recorded run):

```
Mean [s]: 0.050438
Mean [B]: 4341760
wall 0.05043810800998472
cpu 0.000355
user 0.000355
system 0.0
memory_bytes 4341760.0
exit_code 0
```

Derived: wall is about 0.050 s, CPU total is positive (0.000355 s) and equals
user plus system, and peak resident memory is positive (4341760 bytes). The
report prints the same values rounded to six decimals (wall) and integer bytes
(memory). Falsifier: a wall mean far from 0.050 s, non-positive CPU or memory,
or CPU total differing from user plus system.

## Fresh scoreboard session

The final binary `2743a893...` (445144 bytes) differs from the scoreboard 9
binary `130a9c41...` (424008 bytes): this increment adds `wait4` rusage
collection, five metrics, `--metrics`, and the default memory report block.

### Overhead

Section 3 values are hyperfine `Wall Time` means for the two overhead commands
in milliseconds. The hyperfart command is `./bin/hyperfart --runs 50 /bin/true`;
it now computes five metric summaries and prints wall and memory blocks.

| tool | trial 1 [ms] | trial 2 [ms] | trial 3 [ms] | median [ms] | spread [ms] | range [ms] | overlap with hyperfine |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 8.3 | 8.3 | 8.3 | 8.3 | 0.0 | 8.3-8.3 | no |
| hyperfine | 10.3 | 10.6 | 10.2 | 10.3 | 0.4 | 10.2-10.6 | no |

Derived: ranges do not overlap; median difference hyperfine minus hyperfart is
+2.0 ms (hyperfart lower). It exceeds the hyperfart spread 0.0 ms by 2.0 ms
and the hyperfine spread 0.4 ms by 1.6 ms; minimum margin 1.6 ms is at least
1 µs. The amended rule declares a measurable difference with hyperfart lower.
Falsifier: overlapping ranges, a median difference not exceeding both spreads,
or a margin below 1 µs would remove the declaration. This is total tool wall
time as implemented and does not isolate spawn or `wait4` cost.

### Startup

Section 2 values are hyperfine `Wall Time` means for `--version`, in
microseconds.

| tool | trial 1 [µs] | trial 2 [µs] | trial 3 [µs] | median [µs] | spread [µs] | range [µs] | overlap with hyperfine |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 329.4 | 308.1 | 306.6 | 308.1 | 22.8 | 306.6-329.4 | yes |
| hyperfine | 335.3 | 318.4 | 309.8 | 318.4 | 25.5 | 309.8-335.3 | yes |

Derived: ranges overlap from 309.8 to 329.4 µs; median difference is
+10.3 µs. No difference is declared. Falsifier: non-overlapping ranges with a
median difference exceeding both spreads by at least 1 µs would declare one.

### Known-duration statistics

Means are reported means in seconds, 20 runs after 2 warmup. Hyperfine values
use exact CSV means; hyperfart values have 6 decimals. Hyperfart reports now
include a memory block; the memory means in trials 1-3 were 4345446, 4339098,
and 4337459 bytes for sleep 0.05 and 4347494, 4343194, and 4347904 bytes for
sleep 0.10, all positive.

| workload | tool | trials 1-3 mean [s] | median [s] | spread [s] | range [s] | overlap with hyperfine |
|---|---|---|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.050446, 0.050415, 0.050441 | 0.050441 | 0.000031 | 0.050415-0.050446 | no |
| sleep 0.05 | hyperfine | 0.05049165335, 0.050563095, 0.05048029795 | 0.05049165335 | 0.00008279705 | 0.05048029795-0.050563095 | no |
| sleep 0.10 | hyperfart | 0.100455, 0.100515, 0.100442 | 0.100455 | 0.000073 | 0.100442-0.100515 | no |
| sleep 0.10 | hyperfine | 0.1005220478, 0.10054695525, 0.10056731255 | 0.10054695525 | 0.00004526475 | 0.1005220478-0.10056731255 | no |

Derived for sleep 0.05: ranges do not overlap; hyperfart maximum 0.050446 is
34.29795 µs below hyperfine minimum 0.05048029795. Median difference is
+50.65335 µs (hyperfine higher). It exceeds the hyperfart spread 31 µs by
19.65335 µs but does not exceed the hyperfine spread 82.79705 µs (margin
-32.1437 µs). The amended rule requires the median difference to exceed both
spreads, so no difference is declared. Falsifier: the second spread condition
fails; overlapping ranges or a margin below 1 µs would also remove a
declaration.

Derived for sleep 0.10: ranges do not overlap; hyperfart maximum 0.100515 is
7.0478 µs below hyperfine minimum 0.1005220478. Median difference is
+91.95525 µs (hyperfine higher). It exceeds the hyperfart spread 73 µs by
18.95525 µs and the hyperfine spread 45.26475 µs by 46.6905 µs; minimum margin
18.95525 µs is at least 1 µs. The amended rule declares a measurable difference
with hyperfart lower by 91.95525 µs. This is a within-session measured
difference for this binary and these workloads; it does not isolate a cause.
Falsifier: overlapping ranges, a median difference not exceeding both spreads,
or a margin below 1 µs would remove the declaration.

### Comparison with scoreboard 9

Scoreboard 9 (`130a9c41...`, 424008 bytes) comparison:

| comparison | scoreboard 9 median [range] | scoreboard 10 median [range] | overlap | difference | amended-rule result |
|---|---|---|---|---|---:|---|
| overhead hyperfart [ms] | 8.2 [8.1-9.3] | 8.3 [8.3-8.3] | yes | +0.1 ms | no shift |
| overhead hyperfine [ms] | 10.2 [10.1-10.7] | 10.3 [10.2-10.6] | yes | +0.1 ms | no shift |
| startup hyperfart [µs] | 307.4 [306.8-326.2] | 308.1 [306.6-329.4] | yes | +0.7 µs | no shift |
| startup hyperfine [µs] | 321.8 [316.6-340.3] | 318.4 [309.8-335.3] | yes | -3.4 µs | no shift |
| sleep 0.05 hyperfart [s] | 0.050459 [0.050448-0.050485] | 0.050441 [0.050415-0.050446] | no | -18 µs | no shift (margin below both spreads 31 and 37 µs) |
| sleep 0.05 hyperfine [s] | 0.050507982 [0.050501008-0.050533219] | 0.05049165335 [0.05048029795-0.050563095] | yes | -16.32865 µs | no shift |
| sleep 0.10 hyperfart [s] | 0.100465 [0.100424-0.100485] | 0.100455 [0.100442-0.100515] | yes | -10 µs | no shift |
| sleep 0.10 hyperfine [s] | 0.100494598 [0.100478868-0.100529305] | 0.10054695525 [0.1005220478-0.10056731255] | yes | +52.35725 µs | no shift (ranges overlap by 7.2572 µs) |

Derived: no row shifts under the amended rule. The sleep 0.05 hyperfart ranges
do not overlap, but the 18 µs median difference does not exceed the new spread
31 µs or the old spread 37 µs. The sleep 0.10 hyperfine difference exceeds both
spreads (old 50.43685 µs, new 45.26475 µs) but its ranges overlap, so the
non-overlap condition fails. Overhead and startup rows overlap. Falsifier:
non-overlapping ranges with a median difference exceeding both spreads by at
least 1 µs; rows with overlap are recorded as no shift.

Footprint: measured 445144 bytes is 0.3089853 times hyperfine's 1440664 bytes
(30.90% of hyperfine; hyperfine is 3.2364 times larger). Against scoreboard 9's
424008 bytes it is 1.049848 times larger (+21136 bytes, +4.98%); against the
increment 16 baseline's 397024 bytes it is 1.121202 times larger (+48120 bytes,
+12.12%). Falsifier for a claim that binary size caused a timing change: a
measurable startup difference; startup ranges overlap with scoreboard 9
(hyperfart +0.7 µs, hyperfine -3.4 µs) and no startup difference is declared.

## Added wait4 cost and default memory report

The `waitpid` to `wait4` replacement and the five-metric summary computation
are not isolated by the scoreboard session. Measured total overhead is 8.3 ms
median for hyperfart versus 10.3 ms for hyperfine, with hyperfart declared lower
by 2.0 ms; compared with scoreboard 9's 8.2 ms hyperfart overhead, the ranges
overlap and no shift is declared. The default report now prints a
`Memory Peak Resident [B]` block after the wall block, adding 9 lines per
command block (heading, 6 metric lines, and a separating blank line; the
scoreboard raw file is 336 lines versus 282 lines in scoreboard 9 across the six
hyperfart reports, +54 lines). Wall labels and values remain the same when wall
is the primary metric.

Hypothesis: the `wait4` syscall cost is comparable to `waitpid`, and the added
five-metric statistics, outlier counts, and memory report output are absorbed
within the measured overhead spread. Test that would settle the cost: a
microbenchmark comparing `wait4` and `waitpid` on the same workload, or a
same-session comparison against the increment 16 binary. Neither was run in
this increment; the scoreboard records only the total tool overhead of the
final binary.

## Conclusions

- Measured (probe): Linux x86_64 `struct rusage` is 144 bytes with `ru_utime`
  at offset 0, `ru_stime` at 16, and `ru_maxrss` at 32; the Fortran `bind(c)`
  `rusage_t` is 144 bytes and `wait4` returned user 79 µs, system 0 µs, and
  `ru_maxrss` 812 KiB = 831488 bytes for a 50 ms sleep child. Falsifier: a
  layout-size or offset disagreement, or zero or negative wait4 values.
- Measured (sleep 0.05 sanity): wall 0.050438108 s, CPU total 0.000355 s (user
  0.000355, system 0.0), memory 4341760 bytes, exit_code 0. Falsifier: a wall
  mean far from 0.050 s, non-positive CPU or memory, or CPU total not equal to
  user plus system.
- Measured (fresh scoreboard): overhead 8.3 ms hyperfart versus 10.3 ms
  hyperfine, non-overlapping, difference 2.0 ms, minimum margin 1.6 ms above
  spreads, declared with hyperfart lower. Startup ranges overlap, difference
  +10.3 µs, no difference. Sleep 0.05 ranges do not overlap, difference
  +50.65335 µs, but the difference does not exceed the hyperfine spread
  82.79705 µs, so no difference. Sleep 0.10 ranges do not overlap, difference
  +91.95525 µs, minimum margin 18.95525 µs above spreads, declared hyperfine
  higher (hyperfart lower). Falsifier for each declaration: overlapping ranges,
  a median difference not exceeding both spreads, or a margin below 1 µs.
- Derived (cross-session): no scoreboard 9 row shifts under the amended rule;
  the sleep 0.05 hyperfart row has non-overlapping ranges but a difference
  below both spreads, and the sleep 0.10 hyperfine row exceeds both spreads but
  has overlapping ranges. Falsifier: non-overlapping ranges with a difference
  exceeding both spreads by at least 1 µs; the table records overlap and spread
  conditions where no shift is declared.
- Hypothesis (standing): total overhead of 8.3 ms contains the `wait4` call,
  five-metric statistics, and extra report output without a measurable shift
  from scoreboard 9. Test: isolate `wait4` versus `waitpid` and compare the
  increment 16 binary in the same session; neither was done.
- Measured (gates): `make clean && make build && make test` exited 0 with 0
  compiler warnings, 1240 `ok:` lines, 0 failures, and no root `.mod`.
  Falsifier: a warning, a failure, or a root `.mod`.

## Limits

- One shared machine and kernel (`Linux 7.3.8-378.current x86_64`, AMD Ryzen
  9 9950X3D, 32 logical CPUs) with background desktop processes. Scoreboard 10
  one-minute load was 1.53-2.39; scoreboard 9 load was 1.35-1.40. Cross-session
  comparisons include machine-state and binary differences.
- The scoreboard uses three trials, 20 runs, and 2 warmup; spreads are coarse
  and comparisons use reported trial means only. Hyperfine startup and overhead
  means are read from displayed tables (0.1 µs and 0.1 ms precision);
  hyperfine sleep means use full CSV rows. The amended rule declares a
  difference only when trial ranges do not overlap, the median difference
  exceeds both spreads, and the margin above each spread is at least 1 µs.
- Timing claims are attached to final binary `2743a893...` (445144 bytes); the
  increment 16 baseline binary was not kept for a same-session `wait4` versus
  `waitpid` comparison.
- Child peak resident memory is Linux `wait4` `ru_maxrss * 1024` bytes. It
  includes descendants the child waited for and has an inherited-parent floor:
  pages inherited from the hyperfart process at spawn count toward the child
  peak until `exec`. Memory is not calibrated in shell mode. Hardware counters
  are not implemented.
- The sleep 0.05 sanity values come from one recorded run; the scoreboard
  sleep means come from three trials of 20 runs each.
