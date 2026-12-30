# hyperfart increment 9 statistical report additions and scoreboard 6

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

This increment adds a two-sided 95% Student t confidence interval on the mean, a
Cohen's d effect-size line for commands after the first, and a stderr warning
when recorded runs are below 10. It also replaces the scoreboard resolution term
with a 1 µs floor and records a fresh scoreboard session on the final binary.
Recorded on 2026-12-16. Final binary: `bin/hyperfart`, size 206216 bytes, sha256
`81e8204a598e04e9ec8dc474f4e427cfea12d098bd52f65b8e07a7a2857d2d75`. Final
`FFLAGS` is `-std=f2023 -Wall -Wextra`. The build remains gfortran-only with no
C source file.

Raw evidence: `bench/raw-scoreboard-6.txt` (282 lines, sha256
`3efae05a9dde09be575a8832cc743b0016e43a767bbb8e9e3bb4b88d5c0700b9`). Earlier
raw captures, `bench/scoreboard.sh`, `bench/control-sleep.sh`, and
`bench/ref_timer.c` are unchanged. The only additive amendment to
`bench/scoreboard-5.md` is the resolution note in its Rule amendment section;
its measured numbers are unchanged.

## Environment and provenance

Final session environment block from trial 1:

```
utc_timestamp: 2026-12-16T22:23:08Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  23:23:08 up 2 days,  5:57,  1 user,  load average: 1,23, 2,10, 2,59
hyperfart_binary: ./bin/hyperfart
hyperfart_sha256: 81e8204a598e04e9ec8dc474f4e427cfea12d098bd52f65b8e07a7a2857d2d75
hyperfart_size_bytes: 206216
hyperfart_library_count: 6
hyperfine_binary: /usr/bin/hyperfine
hyperfine_sha256: 196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d
hyperfine_size_bytes: 1440664
hyperfine_library_count: 4
```

Final session end:

```
utc_timestamp_end: 2026-12-16T22:23:30Z
uptime_after:  23:23:30 up 2 days,  5:57,  1 user,  load average: 1,30, 2,06, 2,57
```

The session ran from 22:23:08Z to 22:23:30Z. One-minute load averages were
1.23, 1.36, 1.36, 1.33, 1.33, and 1.30; start-to-end rise was 0.07, below 1.
Five-minute load was 2.06 to 2.10 and fifteen-minute load 2.57 to 2.59. Maximum
trial-mean variation was 17.0% (hyperfart startup); all other blocks were at or
below 11.1%. The session was not disrupted and was not rerun. Hyperfine printed
no first-run warning in this capture.

`make clean`, `make build`, and `make test` on the final tree exited 0 with 0
compiler warnings, 465 `ok:` lines, and 0 failures. Counts: `test_statistics`
80, `test_tokenizer` 22, `test_shell_syntax` 67, `test_cli` 152, `test_export`
43, `test_posix` 33, `cli_tests.sh` 68. The final rebuild reproduced the hash
and size recorded in `bench/raw-scoreboard-6.txt`.

## Amended scoreboard decision rule

The resolution rule is replaced as follows:

> Declare a difference only when trial ranges do not overlap, the median
> difference exceeds both spreads, and the margin above each spread is at least
> 1 µs, the minimum timing and report resolution.

Applying the 1 µs floor to earlier decisions changes none:

- Scoreboard 4 sleep 0.05: margin was 0.004 µs below the hyperfine spread,
  below 1 µs, so the comparison remains inconclusive.
- Scoreboard 4 overhead comparison had margin 1.3 ms and stayed declared;
  startup and sleep 0.10 comparisons overlapped or stayed below spreads; the
  shell validation hyperfart `-S` versus direct row had margin 13 µs and stayed
  declared.
- Scoreboard 5 rows: hyperfart `-S` versus direct margin 9 µs stays declared;
  hyperfine `-S` versus direct margin -7.47852 µs stays not declared; the
  overlap rows stay no difference; residual versus spawn margins of 377 to 388
  µs stay declared.
- Scoreboard 5 recorded no full-scoreboard timing claims for its binary; the
  fresh session below records new full-scoreboard numbers for
  `81e8204a...`.

No earlier document or measured number was edited.

## Fresh scoreboard session

### Overhead

Section 3 values are hyperfine `Wall Time` means for the two overhead commands,
in milliseconds.

| tool | trial 1 [ms] | trial 2 [ms] | trial 3 [ms] | median [ms] | spread [ms] | range [ms] | overlap with hyperfine |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 8.0 | 8.6 | 8.5 | 8.5 | 0.6 | 8.0-8.6 | no |
| hyperfine | 10.0 | 10.6 | 10.8 | 10.6 | 0.8 | 10.0-10.8 | no |

Derived: ranges do not overlap; median difference is -2.1 ms (hyperfart lower);
it exceeds the hyperfart spread 0.6 ms by 1.5 ms and the hyperfine spread 0.8 ms
by 1.3 ms. Margin 1.3 ms is at least 1 µs. The amended rule declares a
measurable difference with hyperfart lower. Falsifier: overlapping ranges, a
median difference not exceeding both spreads, or a margin below 1 µs would
remove the declaration. This is total tool wall time as implemented and does not
isolate spawn cost.

Against scoreboard 4 (`bd37e24c...`, 185008 bytes): hyperfart median 8.6 ms
range 8.6-9.2 overlaps the new 8.0-8.6 range at 8.6, difference -0.1 ms, no
measurable session shift. Hyperfine median 11.4 ms range 10.9-11.4 does not
overlap the new 10.0-10.8 range, difference -0.8 ms; the difference equals the
new hyperfine spread 0.8 ms and does not exceed it, so no measurable session
shift is declared. The earlier hyperfart-lower overhead claim against hyperfine
persists.

### Startup

Section 2 values are hyperfine `Wall Time` means for `--version`, in
microseconds.

| tool | trial 1 [µs] | trial 2 [µs] | trial 3 [µs] | median [µs] | spread [µs] | range [µs] | overlap with hyperfine |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 291.3 | 303.0 | 342.9 | 303.0 | 51.6 | 291.3-342.9 | yes |
| hyperfine | 307.7 | 344.9 | 334.7 | 334.7 | 37.2 | 307.7-344.9 | yes |

Derived: ranges overlap from 307.7 to 342.9 µs; median difference is -31.7 µs.
No difference is declared. Falsifier: non-overlapping ranges with a median
difference exceeding both spreads by at least 1 µs would declare one.

Against scoreboard 4: hyperfart median 310.9 µs range 296.0-336.6 overlaps;
difference -7.9 µs. Hyperfine median 326.7 µs range 322.8-346.0 overlaps;
difference +8.0 µs. No measurable startup shift against scoreboard 4; the
earlier no-difference startup claim persists.

### Known-duration statistics

Means are reported means in seconds, 20 runs after 2 warmup. Hyperfine values
use exact CSV means; hyperfart values have 6 decimals.

| workload | tool | trials 1-3 mean [s] | median [s] | spread [s] | range [s] | overlap with hyperfine |
|---|---|---|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.050447, 0.050512, 0.050509 | 0.050509 | 0.000065 | 0.050447-0.050512 | yes |
| sleep 0.05 | hyperfine | 0.05051169735, 0.05050945825, 0.05055367350 | 0.05051169735 | 0.00004421525 | 0.05050945825-0.05055367350 | yes |
| sleep 0.10 | hyperfart | 0.100508, 0.100522, 0.100511 | 0.100511 | 0.000014 | 0.100508-0.100522 | no |
| sleep 0.10 | hyperfine | 0.10058818715, 0.10056675815, 0.10061506685 | 0.10058818715 | 0.00004830870 | 0.10056675815-0.10061506685 | no |

Derived for sleep 0.05: ranges overlap from 0.05050945825 to 0.050512 s; median
difference is -2.69735 µs. No difference is declared. Falsifier:
non-overlapping ranges with a median difference exceeding both spreads by at
least 1 µs. Scoreboard 4 sleep 0.05 was inconclusive at a 0.004 µs margin; this
session overlaps and declares no difference.

Derived for sleep 0.10: ranges do not overlap; hyperfine minus hyperfart median
difference is -77.18715 µs (hyperfart lower). It exceeds the hyperfart spread
14.0 µs by 63.18715 µs and the hyperfine spread 48.30870 µs by 28.87845 µs;
the margin 28.87845 µs is at least 1 µs. The amended rule declares a measurable
difference with hyperfart lower by 77.18715 µs. Falsifier: overlapping ranges,
a difference not exceeding both spreads, or a margin below 1 µs would remove
the declaration. This differs from scoreboard 4, where sleep 0.10 ranges
overlapped and no difference was declared.

Against scoreboard 4:

| comparison | scoreboard 4 median [range] | scoreboard 6 median [range] | overlap | difference | amended-rule result |
|---|---|---|---|---:|---|
| overhead hyperfart [ms] | 8.6 [8.6-9.2] | 8.5 [8.0-8.6] | yes | -0.1 ms | no session shift |
| overhead hyperfine [ms] | 11.4 [10.9-11.4] | 10.6 [10.0-10.8] | no | -0.8 ms | no shift (difference equals new spread 0.8 ms) |
| startup hyperfart [µs] | 310.9 [296.0-336.6] | 303.0 [291.3-342.9] | yes | -7.9 µs | no shift |
| startup hyperfine [µs] | 326.7 [322.8-346.0] | 334.7 [307.7-344.9] | yes | +8.0 µs | no shift |
| sleep 0.05 hyperfart [s] | 0.050487 [0.050432-0.050490] | 0.050509 [0.050447-0.050512] | yes | +22 µs | no shift |
| sleep 0.05 hyperfine [s] | 0.050562959 [0.050532987-0.050608942] | 0.050511697 [0.050509458-0.050553674] | yes | -51.3 µs | no shift |
| sleep 0.10 hyperfart [s] | 0.100587 [0.100578-0.100623] | 0.100511 [0.100508-0.100522] | no | -76 µs | declared lower (margin 31 µs at 1 µs floor) |
| sleep 0.10 hyperfine [s] | 0.100624305 [0.100583213-0.100632112] | 0.100588187 [0.100566758-0.100615067] | yes | -36.1 µs | no shift |

Hyperfart sleep 0.10 is 76 µs lower than in scoreboard 4 with non-overlapping
ranges and a 31 µs margin above both spreads (14 µs and 45 µs); the scoreboard 6
sleep 0.10 comparison against hyperfine is therefore declared. Hyperfine sleep
0.10 overlaps scoreboard 4, so the change is on the hyperfart side in this
session. Hypothesis: the shift comes from session and load differences (load
1.23-1.36 here versus 0.88-1.02 in scoreboard 4) or normal trial variance, not
from the new report code, because the timed loop and clock calls did not change
and startup overlapped. Test that would settle it: repeat the scoreboard session
under matched load, or run both binaries in alternating pairs; if the sleep 0.10
gap persists with matched startup, this hypothesis is refuted.

Footprint: 206216 bytes is 0.1431396 times hyperfine's 1440664 bytes (14.31% of
hyperfine; hyperfine is 6.986 times larger). Against scoreboard 4's 185008 bytes
it is 1.1146 times larger (+21208 bytes, +11.46%); against scoreboard 5's
201768 bytes it is 1.0220 times larger (+4448 bytes, +2.20%). Falsifier for a
claim that binary size caused a timing change: a measurable startup difference;
startup ranges overlap with scoreboard 4 and differ by -7.9 µs.

## Report additions and formula attribution

Example report block from the final binary (`--runs 10 --warmup 1 'sleep 0.02'
'sleep 0.04'`, stderr empty):

```
Command: sleep 0.02
Mean [s]: 0.020355
Std. Dev. [s]: 0.000040
Median [s]: 0.020345
Min [s]: 0.020328
Max [s]: 0.020463
Outliers: 0
95% CI [s]: 0.020326 .. 0.020383

Command: sleep 0.04
Mean [s]: 0.040438
Std. Dev. [s]: 0.000117
Median [s]: 0.040393
Min [s]: 0.040353
Max [s]: 0.040723
Outliers: 0
95% CI [s]: 0.040354 .. 0.040521
Effect size vs first (Cohen's d): +230.63
```

Warning example (`--runs 3 'true'`; stderr line, exit status 0, stdout report
unchanged in layout):

```
hyperfart: warning: only 3 recorded runs; outlier detection may be unreliable below 10 runs
```

Statistical definitions and attribution:

- Confidence interval: two-sided 95% Student t interval on the mean,
  `mean +/- t_critical_95(n - 1) * sample_stddev / sqrt(n)`. `t_critical_95`
  uses a standard two-sided 95% Student t quantile table for df 1 to 30
  and the Cornish-Fisher expansion above 30 with z = 1.959963984540054:
  `t = z + (z^3 + z)/(4*df) + (5*z^5 + 16*z^3 + 3*z)/(96*df^2)`. The interval
  prints `N/A` for fewer than 2 recorded runs and is not clamped to zero. Unit
  tests cover all 30 table entries and df 40, 60, and 120 published values
  within 1e-3; CI fixture [0.09, 0.10, 0.14] matches the expected half-width
  within 1e-9, with symmetric bounds around 0.11, plus n = 1 invalid and n = 2
  df = 1 cases.
- Cohen's d: for each command after the first,
  `d = (mean_current - mean_first) / sqrt(pooled_variance)` with
  `pooled_variance = ((n1 - 1)*s1^2 + (n2 - 1)*s2^2)/(n1 + n2 - 2)` using
  sample standard deviations. Positive d means the current command is slower
  than the first. The line prints `N/A` when either sample has fewer than 2
  runs or pooled variance is at most zero. The first command has no effect
  line. Fixture command [2.0, 3.0, 4.0] against reference [0.09, 0.10, 0.14]
  gives pooled variance 0.50035 and d = 2.89 / sqrt(0.50035) within 1e-9;
  reversed fixture is negative; size-1 and constant-sample cases are invalid.
- Low-run warning: when recorded runs are below 10, after help/version and the
  shell-syntax guard and before calibration or benchmarks, hyperfart prints
  `hyperfart: warning: only <N> recorded runs; outlier detection may be
  unreliable below 10 runs` on stderr. It changes no stdout, report, export, or
  exit status. Help, version, usage errors, and guard failures do not print it.
  The 10-run threshold is tool policy: the default run count and a conservative
  minimum for median/MAD outlier detection, not a universal statistical law.
  Integration checks cover 1 and 9 runs (warning present, N/A CI and effect for
  1), 10 runs (no warning, numeric CI and positive d, symmetry within 2e-6),
  `--runs 1 --help` (no warning), and guard failure with `--runs 1` (exit 2,
  four guard lines, no warning).
- Previously matched mean, median, sample standard deviation, outlier count, and
  wall-clock timer remain attributed to hyperfine 2.0.0 (commit
  `c5161524980522320c7d3425e714cc0965a869a5`). The confidence interval,
  Cornish-Fisher expansion, and Cohen's d are report-only additions in
  hyperfart; exports remain the hyperfine-compatible wall-clock schema with no
  CI or effect-size fields. `test/test_export.f90` and the exact JSON/CSV key
  checks in `test/cli_tests.sh` are unchanged and pass.

## Conclusions

- Measured (build and tests): `make clean`, `make build`, and `make test` exit
  0 with 0 compiler warnings, 465 `ok:` lines, and 0 failures. The CI and
  Cohen's d fixtures and invalids pass; the t table and expansion match the
  listed published values; warning checks pass for 1, 9, 10 runs, `--help`, and
  guard failure. Falsifier: a failing fixture, a warning on an excluded path, or
  a changed export schema key.
- Derived and measured (fresh scoreboard): overhead is 8.5 ms hyperfart versus
  10.6 ms hyperfine, non-overlapping, difference 2.1 ms, margin 1.3 ms above
  spreads, declared with hyperfart lower. Startup ranges overlap, difference
  -31.7 µs, no difference. Sleep 0.05 ranges overlap, difference -2.697 µs, no
  difference. Sleep 0.10 ranges do not overlap, difference -77.187 µs
  (hyperfart lower), margin 28.878 µs, declared. Hyperfart sleep 0.10 is also
  lower than scoreboard 4 by 76 µs with margin 31 µs, declared; hyperfine sleep
  0.10 overlaps scoreboard 4. Falsifier for each declaration: overlapping
  ranges, a median difference not exceeding both spreads, or a margin below
  1 µs.
- Derived (rule amendment): no prior scoreboard 4 or scoreboard 5 decision
  changes with the 1 µs floor. Scoreboard 4 sleep 0.05 stays inconclusive at
  0.004 µs; scoreboard 5 margins are 9 µs or negative/overlapping. Falsifier: a
  prior decision with a positive margin below 1 µs; none is present.
- Hypothesis (unsettled): the scoreboard 6 hyperfart sleep 0.10 shift against
  both hyperfine and scoreboard 4 comes from session load or trial variance,
  because the timed loop did not change and startup overlapped. Test: matched
  load or alternating pairs of the two binaries; persistence with matched
  startup would refute the session-variance explanation.

## Limits

- Measurements use one shared machine and kernel (`Linux 7.3.8-378.current
  x86_64`, AMD Ryzen 9 9950X3D, 32 logical CPUs) with warm caches and the fixed
  protocol: 3 trials, 20 runs, 2 warmup, unchanged `bench/scoreboard.sh`.
  Background desktop processes were present; load was 1.23-1.36 one-minute and
  2.06-2.10 five-minute in this session, higher than scoreboard 4, so
  cross-session comparisons include machine-state differences.
- Three trials give coarse spread estimates; a margin near a spread or below the
  1 µs floor is not declared. Hyperfine startup and overhead means are read from
  displayed tables (0.1 µs and 0.1 ms precision); hyperfine sleep means use full
  CSV rows.
- The confidence interval assumes approximately normal run times and treats
  recorded runs as independent samples. Neither assumption is tested by
  hyperfart; outlier runs or serial correlation can make the interval inaccurate.
- Cohen's d uses the pooled sample standard deviation and is report-only. It is
  undefined (prints `N/A`) when either sample has fewer than 2 runs or pooled
  variance is zero, and no confidence interval is reported for d.
- The report additions and low-run warning do not alter exports, which remain
  the hyperfine-compatible wall-clock schema; no CI or effect fields are
  exported. Shell mode reports use the same adjusted samples as before, and
  shell calibration was not re-measured in this scoreboard session.
- Linux/glibc `dlsym(RTLD_DEFAULT, "environ")` and `__errno_location` remain the
  platform assumptions; the EINTR retry branch was not exercised at runtime. No
  macOS or BSD claim is made.
