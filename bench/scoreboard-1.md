# hyperfart baseline scoreboard 1

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

Comparison of hyperfart 0.1.0 and hyperfine 2.0.0 on one machine, recorded on
2026-12-16 from `19:56:55Z` to `19:57:17Z`. The script ran three trials; each
trial executed sections 1 to 4 in order in one shell process. Raw script output
is captured at `bench/raw-scoreboard-1.txt`. The session took
22 seconds and completed with exit status 0. The load average rule did not
trigger a rerun: derived from the uptime lines, the 1-minute load average was
0.45 at trial 1 start, 0.41 at trial 1 end, 0.58 at trial 3 start, and 0.61 at
session end, a rise of 0.16 (threshold: more than 1). Derived from the trial
means: the largest trial-to-trial variation was 13.4% (overhead, hyperfart
trial 3 at 11.2 ms versus trial 2 at 12.7 ms, relative to the trial 3 value),
below the 20% stop threshold.

## Environment

Environment block from the recorded trial 1 output. Trials 2 and 3 repeat the
same static fields with their own timestamps, uptime lines, and ldd load
addresses. The session end line is included after the block.

```
utc_timestamp: 2026-12-16T19:56:55Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  20:56:55 up 2 days,  3:30,  1 user,  load average: 0,45, 0,80, 1,11
hyperfart_binary: ./bin/hyperfart
hyperfart_size_bytes: 81544
hyperfart_library_count: 6
hyperfart_ldd:
	linux-vdso.so.1 (0x00007efcd5d06000)
	libgfortran.so.5 => /usr/lib/libgfortran.so.5 (0x00007efcd5400000)
	libm.so.6 => /usr/lib/glibc-hwcaps/x86-64-v3/libm.so.6 (0x00007efcd5bd6000)
	libgcc_s.so.1 => /usr/lib/libgcc_s.so.1 (0x00007efcd53ce000)
	libc.so.6 => /usr/lib/glibc-hwcaps/x86-64-v3/libc.so.6 (0x00007efcd5000000)
	/usr/lib64/ld-linux-x86-64.so.2 (0x00007efcd5d08000)
hyperfine_binary: /usr/bin/hyperfine
hyperfine_size_bytes: 1440664
hyperfine_library_count: 4
hyperfine_ldd:
	linux-vdso.so.1 (0x00007fd44db81000)
	libgcc_s.so.1 => /usr/lib/libgcc_s.so.1 (0x00007fd44d9c4000)
	libc.so.6 => /usr/lib/glibc-hwcaps/x86-64-v3/libc.so.6 (0x00007fd44d600000)
	/usr/lib64/ld-linux-x86-64.so.2 (0x00007fd44db83000)
```

Session end check (recorded trial 3 environment end):

```
utc_timestamp_end: 2026-12-16T19:57:17Z
uptime_after:  20:57:17 up 2 days,  3:31,  1 user,  load average: 0,61, 0,81, 1,10
```

### Binary footprint

Measured values from section 1. Binary size and `ldd` line count are identical
in all three trial blocks, so the trial values are the same repeated
measurements.

| metric | tool | trial 1 | trial 2 | trial 3 | median | spread |
|---|---:|---:|---:|---:|---:|---:|
| binary size [bytes] | hyperfart | 81544 | 81544 | 81544 | 81544 | 0 |
| binary size [bytes] | hyperfine | 1440664 | 1440664 | 1440664 | 1440664 | 0 |
| `ldd` line count | hyperfart | 6 | 6 | 6 | 6 | 0 |
| `ldd` line count | hyperfine | 4 | 4 | 4 | 4 | 0 |

The `ldd` line count includes `linux-vdso.so.1` and the dynamic loader.
Excluding those two entries, hyperfart links 4 shared objects
(`libgfortran.so.5`, `libm.so.6`, `libgcc_s.so.1`, `libc.so.6`) and hyperfine
links 2 (`libgcc_s.so.1`, `libc.so.6`). Derived: `1440664 / 81544 = 17.67`, so
the hyperfine binary is about 17.7 times the byte size of the hyperfart binary.
Derived: the hyperfine binary has 2 fewer `ldd` lines and 2 fewer named shared
objects.

## Commands and method

Session invocation:

```
HYPERFART=./bin/hyperfart HYPERFINE=$(command -v hyperfine) sh bench/scoreboard.sh \
  > /tmp/opencode/hyperfart-scoreboard-1-raw.txt 2>&1
```

`hyperfine --version` printed `hyperfine 2.0.0` before the session. The flags
used were checked with `hyperfine --help` before the session: `--warmup`,
`--runs`, and `--export-csv` are listed, and `--shell` defaults to `none`, so
both command strings ran by direct exec without a shell. `--warmup 0` was
accepted by hyperfine during the session. The permitted `--warmup 1` substitute
was not used.

Section 2 passed the command strings `./bin/hyperfart --version` and
`/usr/bin/hyperfine --version` to `hyperfine --warmup 10 --runs 50`. Section 3
passed `./bin/hyperfart --runs 50 /bin/true` and
`/usr/bin/hyperfine --runs 50 --warmup 0 /bin/true` to
`hyperfine --warmup 0 --runs 20`. Section 4 ran each tool separately with
`--runs 20 --warmup 2` for `sleep 0.05` and `sleep 0.10`; hyperfine received
`--export-csv` to a file under the script's `mktemp -d` directory, which the
`trap` removed at exit.

The instrument for sections 2 and 3 is hyperfine 2.0.0. Section 2 and section 3
trial values are the `Wall Time` mean printed by hyperfine, at its displayed
precision (0.1 µs for startup, 0.1 ms for overhead). Section 4 hyperfart values
are its report fields (6 decimal places in seconds); hyperfine mean, stddev,
min, and max are from its table and CSV, and median is from the CSV because the
default table omits median.

## Axis results

### Startup

Measured `Wall Time` mean of 50 runs after 10 warmup runs, in microseconds.

| tool | trial 1 [µs] | trial 2 [µs] | trial 3 [µs] | median [µs] | spread [µs] | trial range [µs] |
|---|---:|---:|---:|---:|---:|---:|
| hyperfart | 324.9 | 305.8 | 304.0 | 305.8 | 20.9 | 304.0 to 324.9 |
| hyperfine | 318.6 | 317.4 | 324.0 | 318.6 | 6.6 | 317.4 to 324.0 |

Trial ranges overlap yes: the overlap interval is 317.4 µs to 324.0 µs.
Derived: the hyperfart median is 12.8 µs lower than the hyperfine median; that
difference is smaller than the hyperfart trial spread (20.9 µs) and larger than
the hyperfine trial spread (6.6 µs).

Conclusion: no measurable difference in startup under these conditions
(derived from the measured trial means and the overlap rule). The trial range
overlap is the observed outcome; a difference claim is refuted by overlapping
trial ranges. The no-measurable-difference statement would be falsified by a
session under the same conditions whose ranges do not overlap and whose median
difference exceeds both spreads.

### Tool overhead

Measured `Wall Time` mean for each tool benchmarking 50 recorded runs of
`/bin/true` with no warmup, in milliseconds. Each trial value is the mean over
the outer 20 runs.

| tool | trial 1 [ms] | trial 2 [ms] | trial 3 [ms] | median [ms] | spread [ms] | trial range [ms] |
|---|---:|---:|---:|---:|---:|---:|
| hyperfart | 12.5 | 12.7 | 11.2 | 12.5 | 1.5 | 11.2 to 12.7 |
| hyperfine | 11.2 | 11.2 | 10.1 | 11.2 | 1.1 | 10.1 to 11.2 |

Trial ranges overlap yes at the printed resolution: the ranges meet at 11.2 ms
(hyperfart trial 3 and hyperfine trials 1 and 2). Derived: the hyperfart median
is 1.3 ms higher than the hyperfine median; that difference is smaller than the
hyperfart trial spread (1.5 ms). Measured: the hyperfart trial mean is higher
than the hyperfine trial mean in each of the three trials (by 1.3 ms, 1.5 ms,
and 1.1 ms).

Conclusion: no measurable difference in tool overhead under these conditions
(derived from the measured trial means and the overlap and spread rules). The
observed direction in all three trials is recorded as measured; it is not a
win because the ranges meet and the difference is smaller than the hyperfart
spread. The difference claim is refuted if trial ranges overlap; the
no-measurable-difference statement would be falsified by a session under the
same conditions whose ranges do not overlap and whose median difference exceeds
both spreads.

### Known-duration statistics

Trial value below is the reported mean for each tool, in seconds. Hyperfine
trial means are rounded to 6 decimal places in this table; hyperfine median and
spread are derived from the full-precision CSV values and then rounded to 6
decimal places.

| workload | tool | trial 1 [s] | trial 2 [s] | trial 3 [s] | median [s] | spread [s] | trial range [s] | overlap with other tool |
|---|---|---:|---:|---:|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.050642 | 0.050715 | 0.050538 | 0.050642 | 0.000177 | 0.050538 to 0.050715 | yes |
| sleep 0.05 | hyperfine | 0.050559 | 0.050527 | 0.050502 | 0.050527 | 0.000057 | 0.050502 to 0.050559 | yes |
| sleep 0.10 | hyperfart | 0.100808 | 0.100545 | 0.100524 | 0.100545 | 0.000284 | 0.100524 to 0.100808 | yes |
| sleep 0.10 | hyperfine | 0.100659 | 0.100536 | 0.100546 | 0.100546 | 0.000122 | 0.100536 to 0.100659 | yes |

Overlap intervals: for sleep 0.05, 0.050538 s to 0.050559 s; for sleep 0.10,
0.100536 s to 0.100659 s. Derived: median differences are 0.000115 s for
sleep 0.05 (hyperfart higher) and 0.000001 s for sleep 0.10 (hyperfart lower),
both smaller than the hyperfart trial spreads (0.000177 s and 0.000284 s).
Conclusion: no measurable difference in reported mean between the tools under
these conditions (derived from the measured trial means and the overlap and
spread rules). The difference claim is refuted by overlapping trial ranges; the
no-measurable-difference statement would be falsified by a session under the
same conditions whose ranges do not overlap and whose median difference exceeds
both spreads.

#### Reported statistics by trial

Hyperfart values are from its report block. Hyperfine values are from its CSV
for median and from its CSV (consistent with its table) for the other fields;
values are rounded to 6 decimal places for display, with exact CSV values in
the appendix. Hyperfine reports no outlier count in this invocation.

| workload | tool | trial | mean [s] | stddev [s] | median [s] | min [s] | max [s] | outliers |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| sleep 0.05 | hyperfart | 1 | 0.050642 | 0.000109 | 0.050596 | 0.050517 | 0.050885 | 0 |
| sleep 0.05 | hyperfart | 2 | 0.050715 | 0.000108 | 0.050746 | 0.050515 | 0.050862 | 0 |
| sleep 0.05 | hyperfart | 3 | 0.050538 | 0.000080 | 0.050509 | 0.050483 | 0.050832 | 1 |
| sleep 0.05 | hyperfine | 1 | 0.050559 | 0.000082 | 0.050534 | 0.050468 | 0.050774 | - |
| sleep 0.05 | hyperfine | 2 | 0.050527 | 0.000096 | 0.050500 | 0.050457 | 0.050915 | - |
| sleep 0.05 | hyperfine | 3 | 0.050502 | 0.000048 | 0.050493 | 0.050437 | 0.050680 | - |
| sleep 0.10 | hyperfart | 1 | 0.100808 | 0.000118 | 0.100856 | 0.100568 | 0.100938 | 0 |
| sleep 0.10 | hyperfart | 2 | 0.100545 | 0.000033 | 0.100532 | 0.100509 | 0.100623 | 0 |
| sleep 0.10 | hyperfart | 3 | 0.100524 | 0.000036 | 0.100524 | 0.100454 | 0.100602 | 0 |
| sleep 0.10 | hyperfine | 1 | 0.100659 | 0.000131 | 0.100665 | 0.100429 | 0.100928 | - |
| sleep 0.10 | hyperfine | 2 | 0.100536 | 0.000077 | 0.100514 | 0.100483 | 0.100830 | - |
| sleep 0.10 | hyperfine | 3 | 0.100546 | 0.000096 | 0.100514 | 0.100479 | 0.100868 | - |

Measured: for sleep 0.05, the lowest reported minimum across both tools and all
three trials is 0.050437 s (hyperfine trial 3), which exceeds the 0.05 s
duration by 0.000437 s. For sleep 0.10, the lowest reported minimum is
0.100429 s (hyperfine trial 1), which exceeds the 0.10 s duration by 0.000429 s.
Derived: the reported values are consistent with the bound that `sleep 0.05`
and `sleep 0.10` cannot finish in less than the requested duration plus spawn
time. Agreement between the two tools, the reported minimums, and the bound is
evidence on this machine for these conditions and does not prove timer
accuracy. A reported value below the requested duration would refute
consistency with the bound on this machine; testing timer accuracy requires an
independent reference clock or external measurement.

Measured: one hyperfart report block (sleep 0.05, trial 3) reports
`Outliers: 1`; the other five hyperfart report blocks report `Outliers: 0`.
Recorded as measured without source tuning or further investigation.

## Limits

- The measurements cover this machine only: Linux 7.3.8-378.current x86_64,
  AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs reported by `nproc`.
  Results on other machines, kernels, or CPU governors are not measured.
- Caches were warm: startup used 10 warmup runs and section 4 used 2 warmup
  runs. Cold caches and `--prepare` were not measured.
- Hyperfine 2.0.0 defaults to `--shell=none`; shell mode, `--shell`, and
  command-line parsing through a shell were not measured.
- Run counts were fixed and small (50 startup runs, 20 outer runs of 50 inner
  runs, 20 recorded sleep runs per trial, 3 trials). Large `--runs`, long
  sessions, and thermal drift beyond the 22-second session were not measured.
- Memory figures printed by hyperfine were not analyzed. CPU time, user and
  system time, hardware counters, and RSS behavior beyond the printed table
  were not measured.
- Binary footprint is on-disk ELF byte size and `ldd` line count; it does not
  include resident memory, page-cache footprint, distribution package size, or
  the separate cost of loading shared libraries at startup.
- Startup and overhead trial values are read from hyperfine's printed table at
  its displayed precision; no raw per-run data or CSV export was requested for
  those sections. Trial medians and spreads are derived from those printed
  trial means.
- The trial-level means varied by less than 20% across trials of the same
  configuration; within-run standard deviation estimates were not used as trial
  values and varied more across trials, which is expected at 20 samples per
  run.
- No `src/`, `test/`, `Makefile`, or `README.md` change was made in this
  increment.
- Hyperfine collects CPU time and peak RSS through `wait4` on every run
  regardless of `--metrics`, so the overhead comparison is as-implemented and
  does not isolate spawn cost.
- Startup and overhead used hyperfine 2.0.0 as both instrument and measured
  subject.

## Appendix: raw hyperfine CSV rows

Each row is verbatim from the `--export-csv` file for that section 4 run.

```
sleep 0.05 trial 1: sleep 0.05,s,0.05055942750000001,0.00008243495198448394,0.050533788,0.050467908000000006,0.050773717,B,4331520,54087.12105093917,4345856,4108288,4354048
sleep 0.05 trial 2: sleep 0.05,s,0.05052746320000001,0.00009588755778108612,0.050500058,0.050456618,0.050914506000000005,B,4345241.6,10057.283542419967,4345856,4304896,4354048
sleep 0.05 trial 3: sleep 0.05,s,0.05050249875,0.00004790485929299412,0.050493313,0.050436628000000004,0.050679987,B,4337664,49277.59392622467,4349952,4128768,4354048
sleep 0.10 trial 1: sleep 0.10,s,0.10065870285000003,0.00013140596535897363,0.10066493700000001,0.10042919800000001,0.10092846600000001,B,4332748.8,56609.4060936315,4347904,4096000,4354048
sleep 0.10 trial 2: sleep 0.10,s,0.10053631040000002,0.00007687721052322121,0.100514322,0.100483467,0.10082956600000001,B,4335206.4,50470.89453953684,4347904,4124672,4354048
sleep 0.10 trial 3: sleep 0.10,s,0.10054646424999998,0.00009563553568675352,0.1005139575,0.10047897800000001,0.10086834600000001,B,4323328,57674.117460452784,4345856,4116480,4354048
```
