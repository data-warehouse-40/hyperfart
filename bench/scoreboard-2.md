# hyperfart per-run overhead scoreboard 2

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

Errata (increment 5): see the errata section below; the sleep and overhead
comparisons in this document used an empty child environment and are
superseded by `bench/scoreboard-3.md`.

This increment tests three changes to hyperfart on the scoreboard 1 protocol:
variant B hoists argv marshaling out of the run loop, variant C replaces
`fork` + `execvp` with `posix_spawnp` and adds a `waitpid` EINTR retry, and
variant D compares compiler flag sets on the adopted functional state. The
script keeps the scoreboard 1 measurement commands, workloads, run counts, and
warmup counts unchanged and adds `sha256sum` lines to section 1.

Recorded on 2026-12-16. Final adopted tree: variant C with
`FFLAGS = -std=f2023 -Wall -Wextra`. Final raw session output is
`bench/raw-scoreboard-2.txt` (trials 1 to 3, 276 lines). Baseline raw output is
`bench/raw-scoreboard-1.txt` (copied from the scoreboard 1 capture).

## Errata (increment 5)

- Binaries `1bdb08ddb3dea94d4df8a18e96f1069307926cb30dbf4578f99608fcb8c335d7`
  and `c94ba3dd8a872c56c176fb8bb4e45751731a4a6a0189a07739ebc964fb61c7eb`
  ran child processes with an empty environment because the Fortran `environ`
  declaration defined a zero-initialized symbol. This violated the increment 3
  requirement that children inherit the environment.
- The sleep reported-mean comparisons, the final-session sleep tables, and the
  direct final-session overhead comparison added in increment 4 are confounded
  by the empty-environment child startup; they are superseded by
  `bench/scoreboard-3.md`.
- The B to C overhead improvement remains partly confounded and is re-measured
  in `bench/scoreboard-3.md`.
- `bench/raw-control-sleep.txt` and the increment 4 stop conclusion
  ("hyperfart under-measuring") are retracted: the reference harness and
  hyperfine used the full environment, hyperfart used an empty one.

## Environment

Final session environment block from trial 1. Static fields repeat in trials 2
and 3 with their own timestamps, uptime lines, and `ldd` load addresses.

```
utc_timestamp: 2026-12-16T20:16:30Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  21:16:30 up 2 days,  3:50,  1 user,  load average: 0,24, 0,50, 0,78
hyperfart_binary: ./bin/hyperfart
hyperfart_sha256: 1bdb08ddb3dea94d4df8a18e96f1069307926cb30dbf4578f99608fcb8c335d7
hyperfart_size_bytes: 86296
hyperfart_library_count: 6
hyperfart_ldd:
	linux-vdso.so.1 (0x00007f8a748e3000)
	libgfortran.so.5 => /usr/lib/libgfortran.so.5 (0x00007f8a74000000)
	libm.so.6 => /usr/lib/glibc-hwcaps/x86-64-v3/libm.so.6 (0x00007f8a747b2000)
	libgcc_s.so.1 => /usr/lib/libgcc_s.so.1 (0x00007f8a73fce000)
	libc.so.6 => /usr/lib/glibc-hwcaps/x86-64-v3/libc.so.6 (0x00007f8a73c00000)
	/usr/lib64/ld-linux-x86-64.so.2 (0x00007f8a748e5000)
hyperfine_binary: /usr/bin/hyperfine
hyperfine_sha256: 196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d
hyperfine_size_bytes: 1440664
hyperfine_library_count: 4
hyperfine_ldd:
	linux-vdso.so.1 (0x00007fc028a20000)
	libgcc_s.so.1 => /usr/lib/libgcc_s.so.1 (0x00007fc028863000)
	libc.so.6 => /usr/lib/glibc-hwcaps/x86-64-v3/libc.so.6 (0x00007fc028600000)
	/usr/lib64/ld-linux-x86-64.so.2 (0x00007fc028a22000)
```

Final session end:

```
utc_timestamp_end: 2026-12-16T20:16:51Z
uptime_after:  21:16:51 up 2 days,  3:50,  1 user,  load average: 0,23, 0,49, 0,77
```

## Provenance and conditions

All sessions used the same machine, `hyperfine 2.0.0`
(`/usr/bin/hyperfine`, sha256
`196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d`),
`gfortran` 15.2.1, and the same script commands. The baseline binary hash was
measured at the start of this increment; the baseline raw file predates the
added sha256 output lines in the script. Each session was 21 to 22 seconds long.
No session had a 1-minute load average rise above 1, and no trial-level mean
varied by more than 20% across the three trials of a configuration.

| stage | functional state and FFLAGS | hyperfart sha256 | size [bytes] | build warnings | `make test` | session UTC | 1-min load range |
|---|---|---|---:|---:|---|---|---|
| baseline | fork/execvp, marshal per run; `-std=f2023 -Wall -Wextra` | `760c7df4a5762a5cebb94985e40f674836f37a09f5a72f2159172088a9dca3e0` | 81544 | 0 | exit 0, 148 `ok:`, 0 failures | 19:56:55–19:57:17 | 0.41–0.61 |
| B | hoisted marshaling, fork/execvp; `-std=f2023 -Wall -Wextra` | `cfadb0da5f012a3caf5dace49c05263bb82981f349115b9b52c1c8e068141a21` | 86224 | 0 | exit 0, 148 `ok:`, 0 failures | 20:11:34–20:11:55 | 0.58–0.75 |
| C | hoisted marshaling, `posix_spawnp`, EINTR retry; `-std=f2023 -Wall -Wextra` | `1bdb08ddb3dea94d4df8a18e96f1069307926cb30dbf4578f99608fcb8c335d7` | 86296 | 0 | exit 0, 160 `ok:`, 0 failures | 20:12:49–20:13:10 | 0.29–0.34 |
| D: current flags | C with `-std=f2023 -Wall -Wextra` | `1bdb08ddb3dea94d4df8a18e96f1069307926cb30dbf4578f99608fcb8c335d7` | 86296 | 0 | exit 0, 160 `ok:`, 0 failures | 20:13:32–20:13:54 | 0.16–0.23 |
| D: `-O2` | C with `-O2` added | `6123516367dc608e836b2b8103ed298c1d1184c9ff0094c9ad278d6b4013b10a` | 57280 | 1 | exit 0, 160 `ok:`, 0 failures | 20:14:04–20:14:25 | 0.28–0.40 |
| D: `-O3` | C with `-O3` replacing `-O2` | `c50b3f4cd0de97d8c79026b86128a2b6ba75b38a43c21b0cd1e8c34aaace9415` | 65496 | 1 | exit 0, 160 `ok:`, 0 failures | 20:14:55–20:15:17 | 0.47–0.55 |
| D: `-O3 -flto` | C with `-O3 -flto` | `29ce182bf7a41ebe3dbd3bc20dc216be0107f89f5e15ad00b5593722327eeef0` | 49584 | 1 | exit 0, 160 `ok:`, 0 failures | 20:15:27–20:15:48 | 0.33–0.55 |
| D: `-O3 -flto -march=native` | C with `-O3 -flto -march=native` | `2ba171ebe48e5f8620a0d3ee2a001d220585b3d14acbb7c1755f8bfad46e02a6` | 53680 | 1 | exit 0, 160 `ok:`, 0 failures | 20:15:58–20:16:19 | 0.28–0.43 |
| final | C with `-std=f2023 -Wall -Wextra` | `1bdb08ddb3dea94d4df8a18e96f1069307926cb30dbf4578f99608fcb8c335d7` | 86296 | 0 | exit 0, 160 `ok:`, 0 failures | 20:16:30–20:16:51 | 0.23–0.30 |

Stage raw captures: baseline `bench/raw-scoreboard-1.txt`; B
`bench/raw-scoreboard-inc3-B.txt`; C `bench/raw-scoreboard-inc3-C.txt`; D
current `bench/raw-scoreboard-inc3-D-current.txt`; D `-O2`
`bench/raw-scoreboard-inc3-D-O2.txt`; D `-O3`
`bench/raw-scoreboard-inc3-D-O3.txt`; D `-O3 -flto`
`bench/raw-scoreboard-inc3-D-O3flto.txt`; D `-O3 -flto -march=native`
`bench/raw-scoreboard-inc3-D-O3fltonative.txt`; final
`bench/raw-scoreboard-2.txt`.

## Method and probes

Variant B added `prepared_command_t` in `src/posix.f90`: a target C-string
buffer, a null-terminated `cargv` array, and the program path pointer built
once by `prepare_command`. `src/main.f90` prepares once per command before the
warmup loop, calls `run_prepared_command` in warmup and recorded loops, starts
the timer immediately before that call, stops it immediately after, and calls
`release_command` after the recorded runs. `spawn_command` remains as a wrapper
for existing tests and prepares and releases around one run.

Variant C replaced `fork`, `execvp`, and `_exit` with a `bind(c)` interface to
`posix_spawnp` and a `bind(c)` variable `environ`. The child inherits stdout,
stderr, stdin, and the environment; `file_actions` and `attrp` are
`c_null_ptr`. A missing executable fails in the parent with the numeric errno
in the message. The EINTR retry calls `c_waitpid`, and when the return is `-1`
reads errno through a `bind(c)` interface to `__errno_location` converted with
`c_f_pointer`; it retries only when errno equals `4` (`EINTR`).

Probe before wiring C: a temporary Fortran program using `bind(c)` for
`environ`, `posix_spawnp`, and `__errno_location` compiled with
`gfortran -std=f2023 -Wall -Wextra` with 0 warnings and printed `spawn true
rc=0`, `wait rc=<pid> status=0`, and `spawn missing rc=2`. No C shim was
needed. The EINTR retry branch was not exercised at runtime in any test or
session; all `waitpid` calls returned the child pid on the first call.

## Overhead by stage

Units are milliseconds. Each value is the hyperfine `Wall Time` mean for the
section 3 command (`<tool> --runs 50 /bin/true` for hyperfart, or
`hyperfine --runs 50 --warmup 0 /bin/true` for hyperfine) over 20 outer runs
with 0 warmup. The overlap columns apply to the hyperfart row; hyperfine is the
measuring instrument and the measured reference subject. "Previous stage" is
the immediately preceding row in this sequence: baseline, B, C, D current,
D flag sets, final.

### Baseline

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---:|---:|---|---|---|
| hyperfart | 12.5 | 12.7 | 11.2 | 12.5 | 1.5 | 11.2–12.7 | yes (same) | n/a |
| hyperfine | 11.2 | 11.2 | 10.1 | 11.2 | 1.1 | 10.1–11.2 | reference | n/a |

Derived: the baseline hyperfart range [11.2, 12.7] overlaps the B range
[12.5, 12.5] and does not overlap the C range [8.0, 8.3].

### Variant B: hoisted marshaling

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---:|---:|---|---|---|
| hyperfart | 12.5 | 12.5 | 12.5 | 12.5 | 0.0 | 12.5–12.5 | yes | yes (baseline) |
| hyperfine | 11.0 | 11.1 | 11.1 | 11.1 | 0.1 | 11.0–11.1 | reference | reference |

Build: 0 warnings; `make test` exit 0 with 148 `ok:` and 0 failures. Decision:
B is adopted because tests pass and overhead is not measurably worse than
baseline. Derived: median difference versus baseline is 0.0 ms, ranges overlap,
and the difference does not exceed either spread. The hypothesis that hoisting
alone lowers per-run overhead is not supported by these trials; the
no-measurable-difference statement is falsified by non-overlapping trial ranges
with a median difference exceeding both spreads.

### Variant C: `posix_spawnp` and EINTR retry

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---:|---:|---|---|---|
| hyperfart | 8.3 | 8.1 | 8.0 | 8.1 | 0.3 | 8.0–8.3 | no | no (B) |
| hyperfine | 11.3 | 10.9 | 11.0 | 11.0 | 0.4 | 10.9–11.3 | reference | reference |

Build: 0 warnings; `make test` exit 0 with 160 `ok:` and 0 failures.
Decision: C is adopted. Derived: median difference versus B is 4.4 ms lower
(8.1 versus 12.5 ms), ranges do not overlap, and 4.4 ms exceeds both spreads
(0.3 ms and 0.0 ms). The hypothesis that `posix_spawnp` lowers per-run overhead
is supported by these trials. Falsifier: overlapping trial ranges or a median
difference not exceeding both spreads would refute the improvement.
`/nonexistent-hyperfart-command` exits 1 with
`hyperfart: command "/nonexistent-hyperfart-command" failed: posix_spawnp failed with errno 2`;
the CLI integration test requires exit 1 and non-empty stderr and passes
unchanged.

### Variant D: compiler flag sets

Each flag set changed only `FFLAGS` in `Makefile` on the adopted C functional
state. All four optimizing sets had 1 compiler warning:

```
src/posix.f90:165: Warning: Impure function 'current_errno' at (1) might not be evaluated [-Wfunction-elimination]
```

Their test runs exited 0 with 160 `ok:` and 0 failures, with the same warning
in the test build. Each flag set is rejected because the adoption rule requires
0 warnings and because overhead does not clear the overlap rule against the
current-flags variant.

#### Current flags: `-std=f2023 -Wall -Wextra`

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---:|---:|---|---|---|
| hyperfart | 8.2 | 8.2 | 8.0 | 8.2 | 0.2 | 8.0–8.2 | no | yes (C) |
| hyperfine | 11.0 | 11.0 | 10.9 | 11.0 | 0.1 | 10.9–11.0 | reference | reference |

Build: 0 warnings; `make test` exit 0 with 160 `ok:` and 0 failures; size
86296 bytes. This is the reference for the flag comparison. Derived: versus C,
median difference is 0.1 ms, ranges overlap, and the difference is smaller
than both spreads (0.2 ms and 0.3 ms), so no measurable difference.

#### `-O2`

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---:|---:|---|---|---|
| hyperfart | 8.1 | 8.2 | 8.2 | 8.2 | 0.1 | 8.1–8.2 | no | yes (D current) |
| hyperfine | 11.0 | 11.1 | 11.2 | 11.1 | 0.2 | 11.0–11.2 | reference | reference |

Build: 1 warning; `make test` exit 0 with 160 `ok:` and 0 failures; size 57280
bytes. Rejected: warning count is not 0, ranges overlap the current-flags
variant, and the median difference is 0.0 ms (not exceeding spreads 0.2 ms and
0.1 ms).

#### `-O3`

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---:|---:|---|---|---|
| hyperfart | 8.1 | 8.0 | 8.1 | 8.1 | 0.1 | 8.0–8.1 | no | yes (D `-O2`) |
| hyperfine | 11.0 | 10.8 | 10.9 | 10.9 | 0.2 | 10.8–11.0 | reference | reference |

Build: 1 warning; `make test` exit 0 with 160 `ok:` and 0 failures; size 65496
bytes. Rejected: warning count is not 0, ranges overlap the current-flags
variant, and the median difference is 0.1 ms lower (not exceeding spreads
0.2 ms and 0.1 ms).

#### `-O3 -flto`

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---:|---:|---|---|---|
| hyperfart | 8.1 | 8.1 | 8.1 | 8.1 | 0.0 | 8.1–8.1 | no | yes (D `-O3`) |
| hyperfine | 11.0 | 11.0 | 11.1 | 11.0 | 0.1 | 11.0–11.1 | reference | reference |

Build: 1 warning; `make test` exit 0 with 160 `ok:` and 0 failures; size 49584
bytes. Rejected: warning count is not 0, ranges overlap the current-flags
variant, and the median difference is 0.1 ms lower (not exceeding spreads
0.2 ms and 0.0 ms).

#### `-O3 -flto -march=native`

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---|---|---|
| hyperfart | 8.2 | 8.1 | 8.0 | 8.1 | 0.2 | 8.0–8.2 | no | yes (D `-O3 -flto`) |
| hyperfine | 11.1 | 11.1 | 10.9 | 11.1 | 0.2 | 10.9–11.1 | reference | reference |

Build: 1 warning; `make test` exit 0 with 160 `ok:` and 0 failures; size 53680
bytes. Rejected: warning count is not 0, ranges overlap the current-flags
variant, and the median difference is 0.1 ms lower (not exceeding spreads
0.2 ms and 0.2 ms).

### Final session

| tool | trial 1 | trial 2 | trial 3 | median | spread | trial range | overlap vs baseline | overlap vs previous stage |
|---|---:|---:|---:|---:|---:|---|---|---|
| hyperfart | 8.2 | 8.1 | 8.1 | 8.1 | 0.1 | 8.1–8.2 | no | yes (D `-O3 -flto -march=native`) |
| hyperfine | 11.1 | 11.2 | 11.1 | 11.1 | 0.1 | 11.1–11.2 | reference | reference |

Final build: 0 warnings; `make test` exit 0 with 160 `ok:` and 0 failures; size
86296 bytes; binary hash identical to C and D current
(`1bdb08ddb3dea94d4df8a18e96f1069307926cb30dbf4578f99608fcb8c335d7`). Derived:
final overhead versus D current has overlapping ranges and a 0.1 ms median
difference, smaller than the 0.2 ms D current spread; no measurable difference.
Falsifier: non-overlapping ranges with median difference exceeding both spreads
would show a session difference.

## Final build: startup results

Startup section values are the hyperfine `Wall Time` mean for 50 runs after 10
warmup runs, in microseconds.

| tool | trial 1 [µs] | trial 2 [µs] | trial 3 [µs] | median [µs] | spread [µs] | trial range [µs] | overlap with other tool |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 305.5 | 298.9 | 296.9 | 298.9 | 8.6 | 296.9–305.5 | no |
| hyperfine | 310.4 | 311.6 | 314.3 | 311.6 | 3.9 | 310.4–314.3 | no |

Measured: in the final session the ranges do not overlap and the median
difference is 12.7 µs (hyperfart lower), exceeding both spreads (8.6 µs and
3.9 µs). Derived: under the scoreboard rule this is a measurable startup
difference in the final session, with hyperfart lower. Against scoreboard 1,
the final hyperfart range [296.9, 305.5] overlaps the baseline hyperfart range
[304.0, 324.9] (overlap 304.0–305.5 µs), and the 6.9 µs median difference is
smaller than the baseline spread 20.9 µs; final hyperfart startup is not
measurably different from scoreboard 1 under the rule. The hyperfine binary
hash is identical across sessions, yet its final startup range [310.4, 314.3]
does not overlap its baseline range [318.6, 324.0] and the 7.0 µs median
difference exceeds both spreads (6.6 µs and 3.9 µs); this is recorded as
measured cross-session instrument variation. Baseline tool comparison had
overlapping ranges (no measurable difference); the final tool comparison does
not. Falsifier: overlapping trial ranges would refute each difference claim;
the no-difference claim for final versus baseline hyperfart is refuted by
non-overlapping ranges with median difference exceeding both spreads.

## Final build: sleep workload results

Trial value is the reported mean in seconds. Hyperfine trial means are rounded
to 6 decimal places in this table; hyperfine median and spread come from
full-precision CSV values and are rounded to 6 decimal places.

| workload | tool | trial 1 [s] | trial 2 [s] | trial 3 [s] | median [s] | spread [s] | trial range [s] | overlap with other tool |
|---|---|---:|---:|---:|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.050336 | 0.050340 | 0.050326 | 0.050336 | 0.000014 | 0.050326–0.050340 | no |
| sleep 0.05 | hyperfine | 0.050532 | 0.050560 | 0.050533 | 0.050533 | 0.000029 | 0.050532–0.050560 | no |
| sleep 0.10 | hyperfart | 0.100421 | 0.100486 | 0.100327 | 0.100421 | 0.000159 | 0.100327–0.100486 | no |
| sleep 0.10 | hyperfine | 0.100625 | 0.100596 | 0.100537 | 0.100596 | 0.000088 | 0.100537–0.100625 | no |

Measured and derived: for sleep 0.05 the median difference is 0.000197 s
(197 µs, hyperfart lower), ranges do not overlap, and the difference exceeds
both spreads (14 µs and 29 µs); for sleep 0.10 the median difference is
0.000175 s (175 µs, hyperfart lower), ranges do not overlap, and the difference
exceeds both spreads (159 µs and 88 µs). Under the scoreboard rule this is a
measurable difference in reported mean between the tools in the final session,
with hyperfart lower for both workloads. Falsifier: overlapping trial ranges or
a median difference not exceeding both spreads would refute the difference.

Against scoreboard 1 for hyperfart: sleep 0.05 final range [0.050326, 0.050340]
does not overlap baseline [0.050538, 0.050715], and the 0.000306 s median
difference exceeds both spreads (0.000177 s and 0.000014 s); sleep 0.10 final
range [0.100327, 0.100486] does not overlap baseline [0.100524, 0.100808], but
the 0.000124 s median difference is smaller than the baseline spread 0.000284 s,
so it does not clear both criteria and is reported as no measurable difference
by the rule (direction lower). Hyperfine sleep ranges overlap baseline hyperfine
ranges for both workloads, with median differences 0.000006 s and 0.000050 s
smaller than the spreads, so hyperfine has no measurable change across sessions.

#### Reported statistics by trial

Hyperfart values are from its report blocks. Hyperfine values are from its CSV
and table, rounded to 6 decimal places for display; exact CSV rows are in the
appendix. Hyperfine reports no outlier count.

| workload | tool | trial | mean [s] | stddev [s] | median [s] | min [s] | max [s] | outliers |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| sleep 0.05 | hyperfart | 1 | 0.050336 | 0.000040 | 0.050330 | 0.050281 | 0.050422 | 0 |
| sleep 0.05 | hyperfart | 2 | 0.050340 | 0.000035 | 0.050330 | 0.050294 | 0.050415 | 0 |
| sleep 0.05 | hyperfart | 3 | 0.050326 | 0.000053 | 0.050311 | 0.050282 | 0.050537 | 1 |
| sleep 0.05 | hyperfine | 1 | 0.050532 | 0.000071 | 0.050537 | 0.050401 | 0.050708 | - |
| sleep 0.05 | hyperfine | 2 | 0.050560 | 0.000103 | 0.050533 | 0.050436 | 0.050932 | - |
| sleep 0.05 | hyperfine | 3 | 0.050533 | 0.000059 | 0.050520 | 0.050409 | 0.050674 | - |
| sleep 0.10 | hyperfart | 1 | 0.100421 | 0.000064 | 0.100401 | 0.100340 | 0.100568 | 0 |
| sleep 0.10 | hyperfart | 2 | 0.100486 | 0.000148 | 0.100449 | 0.100299 | 0.100768 | 0 |
| sleep 0.10 | hyperfart | 3 | 0.100327 | 0.000050 | 0.100310 | 0.100282 | 0.100516 | 1 |
| sleep 0.10 | hyperfine | 1 | 0.100625 | 0.000138 | 0.100593 | 0.100493 | 0.100917 | - |
| sleep 0.10 | hyperfine | 2 | 0.100596 | 0.000073 | 0.100597 | 0.100455 | 0.100716 | - |
| sleep 0.10 | hyperfine | 3 | 0.100537 | 0.000094 | 0.100510 | 0.100472 | 0.100910 | - |

Measured: the lowest reported minimum in final sleep 0.05 is 0.050281 s
(hyperfart trial 1), which exceeds 0.05 s by 0.000281 s; the lowest reported
minimum in final sleep 0.10 is 0.100282 s (hyperfart trial 3), which exceeds
0.10 s by 0.000282 s. Derived: the reported values are consistent with the bound
that the sleep command cannot finish in less than the requested duration plus
spawn time. Agreement between the tools and with the bound is evidence on this
machine for these conditions and does not prove timer accuracy. A reported
value below the requested duration would refute consistency with the bound on
this machine; testing timer accuracy requires an independent reference clock or
external measurement. Falsifier for the difference claims is stated above.

Measured: hyperfart reports `Outliers: 1` for sleep 0.05 trial 3 and sleep 0.10
trial 3, and `Outliers: 0` for the other four blocks. Recorded as measured
without source tuning.

## Conclusions

- **Measured:** builds and tests: baseline 0 warnings, 148 `ok:`; B 0 warnings,
  148 `ok:`; C 0 warnings, 160 `ok:`; D current and final 0 warnings, 160 `ok:`;
  each optimizing flag set 1 warning, test exit 0 with 160 `ok:`. All reported
  sessions exited 0; no session had a load rise above 1 or trial-level mean
  variation above 20%. The separate `__errno_location`, `environ`, and
  `posix_spawnp` probe compiled under `-std=f2023 -Wall -Wextra` with 0
  warnings and returned success on `/bin/true` and errno 2 on a missing path.
  Falsifier: a build warning, a failing test, a non-zero session exit, or a
  load rise above 1 would refute these gate statements.
- **Derived (B):** hoisting alone gives no measurable overhead difference from
  baseline (12.5 ms median both; ranges overlap; difference 0.0 ms). B is adopted
  because it is not measurably worse and tests pass. Falsifier for a hoisting
  improvement claim: non-overlapping ranges with median difference exceeding
  both spreads; the observed overlap refutes it.
- **Derived (C):** `posix_spawnp` with hoisting gives a measurable lower
  overhead than B: median 8.1 versus 12.5 ms, non-overlapping ranges, difference
  4.4 ms exceeding both spreads (0.3 ms and 0.0 ms). C is adopted. Falsifier:
  overlapping ranges or difference not exceeding both spreads would refute the
  improvement. The missing-executable diagnostic changed from a child exit
  status 127 to parent errno 2; tests pass unchanged.
- **Derived (D flag sets):** all four optimizing flag sets reduce binary size
  (57280, 65496, 49584, 53680 bytes versus 86296 bytes for current flags) and
  have 1 compiler warning. All overlap the current-flags overhead range with
  median differences of 0.0 to 0.1 ms, not exceeding the 0.2 ms current spread,
  so no flag set clears the overlap rule. Current flags are kept. Falsifier: a
  flag set with 0 warnings, passing tests, non-overlapping lower overhead, and
  median difference exceeding both spreads would be adopted; none was observed.
- **Measured + derived (final startup and sleep):** final session startup and
  sleep reported means differ from the final-session hyperfine values under the
  overlap rule as stated in the sections above. Final hyperfart startup is not
  measurably different from scoreboard 1; final hyperfine startup differs across
  sessions despite an identical binary hash; final hyperfart sleep 0.05 is
  lower than scoreboard 1 and sleep 0.10 does not clear both-spread rule.
  Falsifier: overlapping trial ranges or a median difference not exceeding both
  spreads would refute the stated per-comparison differences; a reported
  minimum below the requested duration would refute consistency with the bound.
- **Measured + derived (direct final-session overhead comparison):** in the
  final session, hyperfart overhead median is 8.1 ms with trial range
  8.1–8.2 ms and hyperfine overhead median is 11.1 ms with trial range
  11.1–11.2 ms. The trial ranges do not overlap and the 3.0 ms median difference
  exceeds both spreads (0.1 ms each). This compares total tool wall time as
  implemented, including hyperfine's `wait4` collection and the differences in
  what each timer brackets, and does not isolate spawn cost. Falsifier:
  overlapping trial ranges or a median difference not exceeding both spreads
  would refute the difference; a controlled spawn-cost comparison would be
  needed to attribute it to spawn work.
- **Hypothesis (untested):** the final sleep reported-mean difference between
  the tools (hyperfart lower by 175 to 197 µs) and the section 3 overhead
  difference are consistent with differences in per-run spawn and wait
  instrumentation (hyperfine calls `wait4` with rusage on every run and
  constructs its command per run outside its timer; hyperfart uses
  `posix_spawnp` and `waitpid` with command marshaling outside the timer). This
  explanation is a hypothesis; the test would isolate spawn and wait syscalls
  with an independent timer or syscall trace. It was not tested in this
  increment. Falsifier: if the difference persists when spawn and wait
  instrumentation are held equal, this explanation is refuted.
- **Hypothesis (untested):** the lack of measurable overhead improvement from
  `-O2`, `-O3`, and LTO despite smaller binaries is consistent with per-run
  cost being dominated by process creation and filesystem lookup rather than
  hyperfart's own user-mode instructions under these conditions. The test
  would compare user CPU time or profile the spawn path; memory and CPU metrics
  were not measured. Falsifier: a user-CPU or spawn-path measurement that shows
  hyperfart user-mode work dominating the per-run cost would refute it.

## Rejected variants and flag sets

- B is not rejected; it is the intermediate adopted state and is superseded by
  C on the overhead axis.
- C is adopted as the final functional state.
- Rejected flag sets, all with 1 compiler warning and no overlap-rule win against
  D current: `-O2` (8.2 ms median, spread 0.1 ms, 57280 bytes); `-O3` (8.1 ms
  median, spread 0.1 ms, 65496 bytes); `-O3 -flto` (8.1 ms median, spread
  0.0 ms, 49584 bytes); `-O3 -flto -march=native` (8.1 ms median, spread
  0.2 ms, 53680 bytes). Their raw captures are at the repository paths
  listed above; none was discarded or overwritten.

## Limits

- The measurements use the same machine and conditions as scoreboard 1:
  Linux 7.3.8-378.current x86_64, AMD Ryzen 9 9950X3D, 32 logical CPUs, warm
  caches (10 startup warmups, 2 sleep warmups), 3 trials of 20 outer runs of 50
  inner runs or 20 sleep runs, and 21 to 22 second sessions. Results do not
  cover other machines, kernels, cold caches, shell mode, or larger run counts.
- Hyperfine's `wait4` collection of CPU time and peak RSS is part of its
  implementation and cannot be switched off; the overhead comparison is
  as-implemented and does not isolate spawn cost.
- Startup and overhead used hyperfine 2.0.0 as both instrument and measured
  subject. Hyperfine trial values are read from its printed table at displayed
  precision (0.1 µs for startup, 0.1 ms for overhead).
- Hyperfine constructs its `Command` per run outside its timer; hyperfart now
  builds its prepared command once per command before the warmup loop, outside
  its timer. The baseline hyperfart built argv inside the timer on every run.
  The B versus baseline comparison isolates hoisting; the C versus B comparison
  combines `posix_spawnp` with the already-hoisted marshaling.
- The errno access uses the glibc `__errno_location` binding verified in the
  probe; it requires the platform's dynamic libc symbol and is not portable to
  non-glibc targets. No test or session sent a signal during `waitpid`; the
  EINTR retry branch was not exercised at runtime.
- No `src/statistics.f90`, `src/outliers.f90`, `src/tokenizer.f90`,
  `src/cli.f90`, or `src/report.f90` change was made; insertion sort remains
  deferred. CLI flags, report format, exit codes, and usage text are unchanged.
- Binary sizes are on-disk ELF byte sizes; they do not measure resident memory
  or library load cost. Flag sets were compared in single sessions; the 0.1 ms
  differences are at the printed precision and inside trial spreads.

## Appendix: final session raw hyperfine CSV rows

Each row is verbatim from the final `--export-csv` file for that section 4 run.

```
sleep 0.05 trial 1: sleep 0.05,s,0.050531654450000005,0.00007104679820147784,0.050537243,0.050400997,0.050707607,B,4342579.2,18201.80939993546,4347904,4272128,4354048
sleep 0.05 trial 2: sleep 0.05,s,0.05056043315000001,0.00010301990115929623,0.0505328565,0.050436357,0.050931986000000005,B,4335820.8,55009.41563960232,4349952,4108288,4374528
sleep 0.05 trial 3: sleep 0.05,s,0.05053289835000001,0.00005944748246564011,0.050520205000000006,0.050408555,0.050673845,B,4329267.2,51218.967434052465,4343808,4120576,4354048
sleep 0.10 trial 1: sleep 0.10,s,0.10062542070000002,0.00013768572927737245,0.10059340900000001,0.100493284,0.100917194,B,4347289.6,4655.956302923903,4347904,4333568,4354048
sleep 0.10 trial 2: sleep 0.10,s,0.10059586825000003,0.00007307892939315614,0.10059662650000001,0.100454602,0.100715732,B,4323737.6,71754.18236583474,4347904,4112384,4354048
sleep 0.10 trial 3: sleep 0.10,s,0.1005370958,0.00009401859166681035,0.10050986950000002,0.10047227,0.100909779,B,4347084.8,4427.510855881367,4345856,4333568,4354048
```
