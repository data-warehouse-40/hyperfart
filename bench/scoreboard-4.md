# hyperfart increment 7 scoreboard and shell validation

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

This increment adds shell execution with 50-run startup calibration, moves JSON
`metadata.start_time` to the session start, and re-runs the scoreboard and the
shell validation on the new binary. Recorded on 2026-12-16. Final binary:
`bin/hyperfart`, size 185008 bytes, sha256
`bd37e24c4722b9bdc23291e553348cce9e49af7859f8ff4b20844a21b15a2923`. Final
`FFLAGS` is `-std=f2023 -Wall -Wextra`. The build remains gfortran-only with no
C source file.

Raw evidence:

- selected scoreboard session: `bench/raw-scoreboard-4.txt` (278 lines, sha256
  `ba4d6210562f46f57c6bdfff589453387ef8c0b15c3bee80673c1e194f5cdb01`)
- shell validation session: `bench/raw-shell-validation.txt` (162 lines, sha256
  `16fd8c5fdd298ef4a11569f3f68abb8481cd2892f5b71c73f89b81a296feb9b3`)
- earlier raw captures and earlier scoreboard documents were not modified

## Environment and provenance

Selected scoreboard session environment block from trial 1:

```
utc_timestamp: 2026-12-16T21:28:55Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  22:28:55 up 2 days,  5:02,  1 user,  load average: 1,02, 1,40, 1,10
hyperfart_binary: ./bin/hyperfart
hyperfart_sha256: bd37e24c4722b9bdc23291e553348cce9e49af7859f8ff4b20844a21b15a2923
hyperfart_size_bytes: 185008
hyperfart_library_count: 6
hyperfine_binary: /usr/bin/hyperfine
hyperfine_sha256: 196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d
hyperfine_size_bytes: 1440664
hyperfine_library_count: 4
```

Selected scoreboard session end:

```
utc_timestamp_end: 2026-12-16T21:29:17Z
uptime_after:  22:29:17 up 2 days,  5:03,  1 user,  load average: 0,88, 1,34, 1,09
```

The scoreboard session ran from `21:28:55Z` to `21:29:17Z`. One-minute load
averages during the session were 0.88 to 1.02 (start 1.02, end 0.88). Maximum
trial-mean variation within any scoreboard block was 13.1% (hyperfart startup);
all other blocks were at or below 7.1%. The first scoreboard attempt was
disrupted: hyperfart startup trial means were 370.6, 303.4, and 312.6 µs, a
spread of 67.2 µs or 21.5% of the median, above the 20% limit. Its raw output is
preserved in the repository at
`bench/raw-scoreboard-4-attempt1.txt` (sha256
`0a3460290f052449d5602258a69240a7ff275186aa444b4a28197b25451fcbad`). Per the
protocol the session was rerun once; the rerun was not disrupted and is
selected as `bench/raw-scoreboard-4.txt`.

The shell validation session ran from `21:26:36Z` to `21:27:03Z`. One-minute
load averages were 1.65 to 1.89 (start 1.89, end 1.65); the largest within-session
rise was 0.02. Maximum trial-mean variation was 7.3% (the `/bin/sh -c true`
reference); all four sleep blocks were at or below 0.20%. No validation session
was rerun.

Tool versions are gfortran 15.2.1 and hyperfine 2.0.0. `make clean` then
`make build` then `make test` on the final tree exited 0 with 0 warnings, 323
`ok:` lines, and 0 failures. The new integration checks include the 53-line
shell wrapper calibration log (50 calls of `-c `, one warmup call, two recorded
calls), balanced/unbalanced shell command handling, the `-N` literal-argument
check, calibration failure, shell-mode JSON export, and the `start_time` capture
point. A latent `format_number` bug for exponent zero (a value of 1.0 or greater
emitted a missing exponent digit and invalid JSON) was fixed in `src/export.f90`
with a unit check because the required `sleep 1` `start_time` integration check
parses the JSON export.

## Fresh scoreboard session

### Overhead

Section 3 values are hyperfine `Wall Time` means for the two tool-overhead
commands, in milliseconds.

| tool | trial 1 [ms] | trial 2 [ms] | trial 3 [ms] | median [ms] | spread [ms] | range [ms] | overlap with other tool |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 8.6 | 8.6 | 9.2 | 8.6 | 0.6 | 8.6-9.2 | no |
| hyperfine | 10.9 | 11.4 | 11.4 | 11.4 | 0.5 | 10.9-11.4 | no |

Derived: ranges do not overlap; the median difference is 2.8 ms (hyperfart
lower), exceeding both spreads (0.6 ms and 0.5 ms). Under the overlap rule this
is a measurable difference in section 3 total tool wall time, with hyperfart
lower. Falsifier: overlapping ranges or a median difference not exceeding both
spreads would refute the difference. The measurement is total wall time as
implemented and includes hyperfine's `wait4` collection; it does not isolate
spawn cost.

### Startup

Section 2 values are hyperfine `Wall Time` means for `--version`, in
microseconds.

| tool | trial 1 [µs] | trial 2 [µs] | trial 3 [µs] | median [µs] | spread [µs] | range [µs] | overlap with other tool |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 310.9 | 296.0 | 336.6 | 310.9 | 40.6 | 296.0-336.6 | yes |
| hyperfine | 326.7 | 322.8 | 346.0 | 326.7 | 23.2 | 322.8-346.0 | yes |

Derived: ranges overlap; the median difference is 15.8 µs (hyperfart lower),
which is smaller than the hyperfart spread 40.6 µs. Conclusion: no measurable
difference in startup under the overlap rule. Falsifier: non-overlapping ranges
with a median difference exceeding both spreads would establish a difference.
Hyperfine printed one first-run warning in trial 1 section 2 (first run
410.8 µs); no table field was missing.

### Known-duration statistics

Means are reported means in seconds, 20 runs after 2 warmup. Hyperfine values in
this table are rounded to 6 decimals; the exact CSV means are in the raw
capture and are used for the derived spreads below.

| workload | tool | trial 1 mean [s] | trial 2 mean [s] | trial 3 mean [s] | median [s] | spread [s] | range [s] | overlap with other tool |
|---|---|---:|---:|---:|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.050487 | 0.050490 | 0.050432 | 0.050487 | 0.000058 | 0.050432-0.050490 | no |
| sleep 0.05 | hyperfine | 0.050532987 | 0.050608942 | 0.050562959 | 0.050562959 | 0.000075955 | 0.050532987-0.050608942 | no |
| sleep 0.10 | hyperfart | 0.100587 | 0.100578 | 0.100623 | 0.100587 | 0.000045 | 0.100578-0.100623 | yes |
| sleep 0.10 | hyperfine | 0.100624305 | 0.100583213 | 0.100632112 | 0.100624305 | 0.000048899 | 0.100583213-0.100632112 | yes |

Derived for sleep 0.05: ranges do not overlap; the hyperfine minus hyperfart
median difference is 0.00007595895 s (75.959 µs). This exceeds the hyperfart
spread 58.0 µs and the hyperfine spread 75.955 µs by 0.004 µs. The 0.004 µs
margin is smaller than the 1 µs resolution of the hyperfart reported mean and
the spread values derived from those means; under the literal both-spread rule
the difference clears by that margin, and under the report resolution no
difference is established. Falsifier: overlapping ranges or a median difference
not exceeding both spreads would refute a difference; a rerun that widens the
hyperfine trial spread by more than 0.004 µs would remove the literal clearance.

Derived for sleep 0.10: ranges overlap; the hyperfine minus hyperfart median
difference is 37.305 µs, smaller than both spreads (45.0 µs and 48.899 µs).
Conclusion: no measurable difference between the tools for sleep 0.10.
Falsifier: non-overlapping ranges with a median difference exceeding both
spreads. Hyperfine reports no outlier count; hyperfart reported `Outliers: 0`
for all six blocks in this session.

Full reported statistics by trial (hyperfart 6 decimals; hyperfine CSV rounded
to 6 decimals; exact CSV rows are in the raw capture):

| workload | tool | trial | mean [s] | stddev [s] | median [s] | min [s] | max [s] | outliers |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| sleep 0.05 | hyperfart | 1 | 0.050487 | 0.000084 | 0.050459 | 0.050403 | 0.050681 | 0 |
| sleep 0.05 | hyperfart | 2 | 0.050490 | 0.000092 | 0.050461 | 0.050379 | 0.050697 | 0 |
| sleep 0.05 | hyperfart | 3 | 0.050432 | 0.000070 | 0.050417 | 0.050349 | 0.050628 | 0 |
| sleep 0.05 | hyperfine | 1 | 0.050533 | 0.000094 | 0.050518 | 0.050413 | 0.050747 | - |
| sleep 0.05 | hyperfine | 2 | 0.050609 | 0.000104 | 0.050644 | 0.050448 | 0.050810 | - |
| sleep 0.05 | hyperfine | 3 | 0.050563 | 0.000065 | 0.050541 | 0.050506 | 0.050729 | - |
| sleep 0.10 | hyperfart | 1 | 0.100587 | 0.000123 | 0.100559 | 0.100401 | 0.100836 | 0 |
| sleep 0.10 | hyperfart | 2 | 0.100578 | 0.000088 | 0.100587 | 0.100411 | 0.100774 | 0 |
| sleep 0.10 | hyperfart | 3 | 0.100623 | 0.000074 | 0.100623 | 0.100490 | 0.100769 | 0 |
| sleep 0.10 | hyperfine | 1 | 0.100624 | 0.000066 | 0.100616 | 0.100540 | 0.100789 | - |
| sleep 0.10 | hyperfine | 2 | 0.100583 | 0.000123 | 0.100557 | 0.100410 | 0.100872 | - |
| sleep 0.10 | hyperfine | 3 | 0.100632 | 0.000109 | 0.100684 | 0.100438 | 0.100803 | - |

Measured lower bounds: the lowest sleep 0.05 minimum is 0.050349 s (hyperfart
trial 3), exceeding 0.05 s by 0.000349 s; the lowest sleep 0.10 minimum is
0.100401 s (hyperfart trial 1), exceeding 0.10 s by 0.000401 s. Derived: the
reported values are consistent with the bound that the sleep command cannot
finish in less than the requested duration plus spawn time. A reported minimum
below the requested duration would refute consistency with the bound; this
agreement does not prove timer accuracy.

### Against scoreboard 3 (`5ab7e7c6`)

Scoreboard 3 final medians and ranges are from `bench/scoreboard-3.md`; the
binary there was 86312 bytes, sha256
`5ab7e7c6c4da6b7b62c8d945ef32b7738cfb4f725e7489b006b2f8ff30afe3e8`.

| comparison | scoreboard 3 median [range] | scoreboard 4 median [range] | overlap | median difference | rule result |
|---|---|---|---:|---:|---|
| overhead hyperfart [ms] | 8.7 [8.0-8.7] | 8.6 [8.6-9.2] | yes | -0.1 | no measurable difference (diff < new spread 0.6) |
| overhead hyperfine [ms] | 11.1 [10.2-11.3] | 11.4 [10.9-11.4] | yes | +0.3 | no measurable difference (diff < new spread 0.5) |
| startup hyperfart [µs] | 308.9 [300.6-309.3] | 310.9 [296.0-336.6] | yes | +2.0 | no measurable difference (overlap) |
| startup hyperfine [µs] | 315.5 [311.7-316.2] | 326.7 [322.8-346.0] | no | +11.2 | no measurable difference (diff < new spread 23.2) |
| sleep 0.05 mean hyperfart [s] | 0.050466 [0.050437-0.050629] | 0.050487 [0.050432-0.050490] | yes | +21 µs | no measurable difference (diff < new spread 58) |
| sleep 0.05 mean hyperfine [s] | 0.050534 [0.050501-0.050687] | 0.050563 [0.050533-0.050609] | yes | +29 µs | no measurable difference (diff < new spread 76) |
| sleep 0.10 mean hyperfart [s] | 0.100547 [0.100464-0.100706] | 0.100587 [0.100578-0.100623] | yes | +40 µs | no measurable difference (diff < new spread 45) |
| sleep 0.10 mean hyperfine [s] | 0.100646 [0.100609-0.100662] | 0.100624 [0.100583-0.100632] | yes | -22 µs | no measurable difference (overlap) |

Derived: no scoreboard 4 block against scoreboard 3 clears the overlap rule, so
no measurable session shift is detected for any overhead, startup, or sleep
mean. Earlier claims did not change with the larger binary:

- The overhead claim that hyperfart is lower by a measurable amount persists
  (2.8 ms here versus 2.4 ms in scoreboard 3, both non-overlapping and greater
  than both spreads). Falsifier: overlapping ranges or a median difference not
  exceeding both spreads.
- The startup claim of no measurable difference persists (overlapping ranges,
  difference 15.8 µs below the hyperfart spread 40.6 µs). Falsifier:
  non-overlapping ranges with a difference exceeding both spreads.
- The sleep 0.10 claim of no measurable difference persists (overlapping ranges,
  difference 37.3 µs inside both spreads). The sleep 0.05 ranges separate in
  this session, and the median difference exceeds the hyperfine spread by
  0.004 µs, below the 1 µs report resolution; the conclusion of no established
  difference at report resolution is unchanged, and both tools overlap their
  scoreboard 3 ranges with differences smaller than the spreads. Falsifier for
  the earlier claim: a difference exceeding both spreads by a margin larger than
  report resolution with non-overlapping ranges; the observed margin is 0.004 µs.
- Footprint: 185008 bytes is 0.1284 times hyperfine's 1440664 bytes (12.84% of
  hyperfine, which is 7.79 times larger). The audited baseline binary was 172304
  bytes, so this increment adds 12704 bytes (+7.37%); against hyperfine the
  audited baseline ratio was 0.1196. The scoreboard 3 binary was 86312 bytes,
  which is 0.0599 times hyperfine; the current binary is 2.143 times the
  scoreboard 3 size. Falsifier for any claim that binary size drove the measured
  timing: a measurable startup increase versus scoreboard 3; the measured
  startup difference is +2.0 µs with overlapping ranges.

## Shell validation

Correction (increment 8): the hyperfine-involving rows in this section used
hyperfine's displayed table means at 0.1 ms precision. `bench/scoreboard-5.md`
re-evaluates those rows with full-precision hyperfine CSV means from
`bench/raw-shell-validation-2.txt`. The measured numbers in this document are
unchanged.

Raw file: `bench/raw-shell-validation.txt`, trials 1 to 3, `21:26:36Z` to
`21:27:03Z`; one-minute load 1.65 to 1.89 (start 1.89, end 1.65); maximum
trial-mean variation 7.3% (spawn reference), at or below 0.20% for the four
sleep blocks. No disruption occurred and the session was not rerun. Each trial
ran five blocks in fixed order: hyperfart direct, hyperfart `-S`, hyperfine
direct, hyperfine `-S`, and hyperfine `/bin/sh -c true`, each with 20 runs and
2 warmup. The `/bin/sh -c true` block is an external shell-spawn reference; it
uses hyperfine's timer and a `true` command, not hyperfart's internal 50-run
`-c ""` calibration.

Measured per-trial reported means in seconds. Hyperfart means have 6 decimals
from the report. Hyperfine means are read from the displayed table at its
display precision (0.1 ms for the sleep blocks, 0.1 µs for the spawn reference);
the displayed tables are in the raw capture.

| configuration | trial 1 [s] | trial 2 [s] | trial 3 [s] | median [s] | spread [s] | range [s] |
|---|---:|---:|---:|---:|---:|---|
| hyperfart direct | 0.100477 | 0.100495 | 0.100473 | 0.100477 | 0.000022 | 0.100473-0.100495 |
| hyperfart `-S` | 0.100599 | 0.100635 | 0.100526 | 0.100599 | 0.000109 | 0.100526-0.100635 |
| hyperfine direct | 0.1006 | 0.1006 | 0.1005 | 0.1006 | 0.0001 | 0.1005-0.1006 |
| hyperfine `-S` | 0.1007 | 0.1005 | 0.1005 | 0.1005 | 0.0002 | 0.1005-0.1007 |
| hyperfine `/bin/sh -c true` | 0.0006146 | 0.0006414 | 0.0005966 | 0.0006146 | 0.0000448 | 0.0005966-0.0006414 |

Calibration semantics, derived from `src/main.f90` and attributed to hyperfine
2.0.0 (commit `c5161524980522320c7d3425e714cc0965a869a5`,
`src/benchmark/executor.rs`): shell mode runs `<shell argv...> -c ""` 50 times
with the recorded-run timer, takes the mean `shell_startup`, and stores
`adjusted = max(0, raw - shell_startup)` for each recorded shell run. The mean
empty-command shell spawn time is subtracted by construction. Warmup runs use
the shell and are not recorded.

Derived comparisons under the overlap rule:

| comparison | first median [s] | second median [s] | median difference | ranges overlap | spreads [s] | rule result |
|---|---:|---:|---:|---|---|---|
| hyperfart `-S` vs hyperfart direct | 0.100599 | 0.100477 | +122 µs | no | 0.000109 / 0.000022 | measurable positive difference (exceeds both spreads by 13 µs above the `-S` spread) |
| hyperfart `-S` vs hyperfine `-S` | 0.100599 | 0.100500 | +99 µs | yes | 0.000109 / 0.000200 | no measurable difference |
| hyperfart direct vs hyperfine direct | 0.100477 | 0.100600 | -123 µs | no | 0.000022 / 0.000100 | measurable lower hyperfart direct in this session |
| hyperfine `-S` vs hyperfine direct | 0.100500 | 0.100600 | -100 µs | yes | 0.000200 / 0.000100 | no measurable difference |

Per-trial differences for hyperfart `-S` minus hyperfart direct are +122, +140,
and +53 µs (median +122 µs). Per-trial differences for hyperfart `-S` minus
hyperfine `-S` are -101, +135, and +26 µs.

Residual against the measured shell spawn time, derived: the hyperfart `-S`
minus direct residual median is 122 µs (per-trial range 53 to 140 µs). The
hyperfine `/bin/sh -c true` spawn reference median is 614.6 µs (range 596.6 to
641.4 µs). The residual median is 0.199 times the spawn reference median, and
the largest per-trial residual 140 µs is 456.6 µs below the smallest spawn
reference trial 596.6 µs. Calibration subtracts the mean empty-command spawn
time by construction; the measurements show a remaining positive residual of
about 0.12 ms, which is much smaller than the 0.6 ms external spawn reference
and does not overlap its trial range.

Measured and derived conclusion: shell startup correction reduces the external
spawn-scale overhead to a residual of about 0.12 ms; hyperfart `-S` and hyperfine
`-S` overlap and show no measurable difference, and hyperfine's own direct and
`-S` means overlap. The hyperfart direct and `-S` ranges do not overlap and the
122 µs median difference exceeds both spreads (22 and 109 µs), so under the
overlap rule this session finds a positive residual rather than overlap
agreement between hyperfart direct and hyperfart `-S`. Falsifier for the
corrected-overhead claim: a residual exceeding the measured spawn reference by
more than trial spreads; the observed residual is 0.20 times the spawn median.
Falsifier for the direct-versus-`-S` result: overlapping ranges or a median
difference not exceeding both spreads; with three trials this result is close
to the spread boundary (13 µs above the `-S` spread) and a repeat could reverse
it if spreads widen.

Hypothesis for the 122 µs residual: shell startup for `-c "sleep 0.1"` differs
from the calibrated `-c ""` mean, through the cost of forking or execing
`sleep` inside the shell plus session variance; the external `/bin/sh -c true`
reference also differs from `-c ""` by command and timer. Test that would
settle it: run `sh -c ""` and `sh -c "sleep 0"` under the same timer and compare
with the raw shell run minus the direct run; if the residual stays when the
empty-command and command startup costs match, this explanation is refuted.
The external reference shares `posix_spawnp` with hyperfart only in the spawn
mechanism; it cannot see hyperfart's internal 50-run calibration mean.

## Conclusions

- Measured (build and tests): `make clean`, `make build`, and `make test` on the
  final tree exited 0 with 0 warnings, 323 `ok:` lines, and 0 failures. The
  wrapper log check recorded 53 shell invocations (50 `-c ` calibration calls,
  one warmup, two recorded); shell syntax and arithmetic executed; `-N` and
  `--shell none` passed shell syntax as literal arguments; a missing shell
  printed `shell calibration failed` and exited 1; shell-mode JSON export and
  the `start_time` capture check passed. Falsifier: a warning, failing check, or
  wrapper line count other than 53.
- Measured and derived (scoreboard): overhead is 8.6 ms hyperfart versus
  11.4 ms hyperfine (non-overlapping, difference 2.8 ms exceeding spreads 0.6
  and 0.5 ms); startup ranges overlap and show no measurable difference (15.8 µs
  difference inside spread 40.6 µs); sleep 0.10 ranges overlap with no
  measurable difference (37.3 µs inside spreads). Sleep 0.05 ranges separate but
  the median difference exceeds the hyperfine spread by 0.004 µs, below the 1 µs
  report resolution, so no difference is established at resolution. No
  scoreboard 4 block shows a measurable shift against scoreboard 3. Footprint is
  185008 bytes, 0.1284 of hyperfine's 1440664 bytes. Falsifier for each
  no-difference claim: non-overlapping ranges with a median difference exceeding
  both spreads by more than report resolution.
- Measured and derived (shell validation): the residual of hyperfart `-S` over
  direct is 122 µs median (per-trial 53 to 140 µs), 0.199 times the 614.6 µs
  external spawn reference; hyperfart `-S` and hyperfine `-S` show no measurable
  difference, while hyperfart direct and `-S` ranges do not overlap and the
  difference exceeds both spreads by 13 µs above the `-S` spread. Falsifier for
  the overhead correction: residual above the spawn reference by more than
  spreads. Falsifier for direct-versus-`-S` agreement: overlapping ranges or a
  median difference not exceeding both spreads.
- Hypothesis (unsettled): the 122 µs residual reflects the difference between
  shell startup for an empty command and for `-c "sleep 0.1"`, plus session
  variance. The test described in the shell validation section would refute it.

## Limits

- Measurements use one machine and kernel (`Linux 7.3.8-378.current x86_64`,
  AMD Ryzen 9 9950X3D, 32 logical CPUs) with warm caches and the fixed protocol:
  3 trials, 20 runs, 2 warmup for the scoreboard sleep blocks and shell
  validation; scoreboard startup and overhead blocks use the unchanged
  `bench/scoreboard.sh` run counts.
- Shell calibration uses 50 runs of `<shell argv...> -c ""` and defaults to `sh`
  on Unix. Custom shell command lines and `--shell VALUE` are covered by unit
  and integration tests, not by the shell validation session.
- Adjusted times are clamped at zero. No validation block approached the clamp
  because sleep 0.1 is far above the shell spawn time; the unit checks cover
  positive residual, exact zero, and negative residual clamping.
- The internal 50-run calibration mean is not exposed in output, so comparison
  uses the external hyperfine `/bin/sh -c true` reference, which has a different
  command and timer. The instrument cannot see the calibration measurement
  distribution or the exact empty-command startup cost.
- Direct mode does not detect unquoted shell operators or leading assignments
  and passes them literally; shell syntax is interpreted only with a shell
  option. Windows `cmd.exe` shell handling is not implemented.
- The environment pointer relies on Linux/glibc `dlsym(RTLD_DEFAULT, "environ")`;
  the `__errno_location` EINTR retry branch in `waitpid` was not exercised at
  runtime. No macOS or BSD claim is made.
- The first scoreboard attempt was disrupted by startup trial-mean variation
  21.5% and the session was rerun once; the selected rerun had maximum
  variation 13.1%. The validation session had no disruption. Background desktop
  processes (including firefox and opencode) were present; absolute one-minute
  load was 1.65 to 1.89 for validation and 0.88 to 1.02 for scoreboard, so
  cross-session comparisons include machine-state differences.
- Shell validation hyperfine means are read at table display precision (0.1 ms
  for sleep, 0.1 µs for the spawn reference); scoreboard hyperfine means use the
  exact CSV rows in the raw capture.
