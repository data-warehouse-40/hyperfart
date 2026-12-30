# hyperfart increment 18 pre-publication validation

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

Recorded on 2026-12-17. This increment makes no production, test, Makefile, or
README changes. It resolves the two open measurement findings with controlled
sessions and restates the memory metric semantics in one document.

Current binary: `bin/hyperfart`, size 445144 bytes, sha256
`2743a8937825db97c314ee2d1d7a6caa5de73afd19683b3fc6ad1a0e18e0fef3`.
Previous binary: `/tmp/opencode/hyperfart-130a9c41`, size 424008 bytes, sha256
`130a9c411f15ddffae8720b81b781ab639e04ed0f3a1a291a87b2ae1ec7ecb24`.
Both hashes were verified at the start of the tool comparison. Hyperfine is
2.0.0 (`/usr/bin/hyperfine`, size 1440664 bytes, sha256
`196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d`).
Metric semantics follow hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`.

## Artifacts and provenance

| artifact | size | sha256 |
|---|---:|---|
| `bench/raw-sleep010-check-3.txt` | 23500 | `e9dc14afb333e6ed38b4d35d52a3fd1a5af13c1de2f6eee53c3e7cfa3d9c2496` |
| `bench/raw-wait4-cost.txt` | 8795 | `407ae1594f8ab9f15da899b61a1567077b84c4facd484e78e27133a98afec690` |
| `bench/wait4-cost-check.sh` | 3737 | `7401f08dfcaba66678a9f267bbde9e8b4fd9598cde02c2901da629ae81fbcef4` |
| `bench/sleep010-check.sh` (unchanged) | 2667 | `e822df8097c1388c878b5d4e7c421bce8538c3491681bcebd6d170a423441fe0` |
| `/tmp/opencode/wait4-microbench.c` | 3082 | `1335bb491e92863d1afa8659405a428262063a319ba8b80f03abe144929d5aa7` |
| `/tmp/opencode/wait4-microbench-output.txt` | 734 | `5809c70c203857006732eebab5a4fc05fdff3d35d14a77b351c220a25b17ada0` |

Machine and toolchain for both sessions: Linux 7.3.8-378.current x86_64, AMD
Ryzen 9 9950X3D 16-Core Processor, nproc 32, GNU Fortran (Solus) 15.2.1
20260604, gcc (Solus) 15.2.1 20260604. The sleep check ran from
2026-12-17T07:48:46Z to 2026-12-17T07:49:35Z; the wait4 tool comparison ran
from 2026-12-17T07:52:08Z to 2026-12-17T07:52:10Z. Earlier raw captures,
scripts, documents, source, tests, Makefile, and README files are unchanged;
their hashes match the increment 17 values.

## Sleep 0.10 11-trial alternating check

Command, with protocol unchanged (20 runs, 2 warmup, alternating order,
hyperfine CSV):

```
TRIALS=11 ./bench/sleep010-check.sh > bench/raw-sleep010-check-3.txt 2>&1
```

Session timestamps: first trial `2026-12-17T07:48:46Z`, last trial end
`2026-12-17T07:49:35Z`. One-minute load before each trial was 0.50, 0.45,
0.42, 0.38, 0.35, 0.41, 0.37, 0.34, 0.34, 0.31, and 0.29; after trial 11 it was
0.27. Start-to-end load change was -0.23. The maximum within-trial load rise
was +0.06 (trial 5). Trial-mean variation was 0.197% for hyperfart and 0.230%
for hyperfine, computed as `(max - min) / min`. Both disruption tests stayed
below threshold (load rise above 1, variation above 20%), so the session was
not rerun and no attempt file exists.

Eleven trial means in seconds; `difference` is hyperfine minus hyperfart in
microseconds:

| trial | order | hyperfart mean [s] | hyperfine mean [s] | difference [µs] |
|---:|---|---:|---:|---:|
| 1 | hyperfart then hyperfine | 0.100547 | 0.10075382 | +206.820 |
| 2 | hyperfine then hyperfart | 0.100629 | 0.1006349335 | +5.934 |
| 3 | hyperfart then hyperfine | 0.100579 | 0.1007164007 | +137.401 |
| 4 | hyperfine then hyperfart | 0.100583 | 0.1006670536 | +84.054 |
| 5 | hyperfart then hyperfine | 0.100550 | 0.1007256494 | +175.649 |
| 6 | hyperfine then hyperfart | 0.100506 | 0.1005965895 | +90.590 |
| 7 | hyperfart then hyperfine | 0.100489 | 0.1005222502 | +33.250 |
| 8 | hyperfine then hyperfart | 0.100494 | 0.1006334017 | +139.402 |
| 9 | hyperfart then hyperfine | 0.100556 | 0.10053828735 | -17.713 |
| 10 | hyperfine then hyperfart | 0.100431 | 0.1005954656 | +164.466 |
| 11 | hyperfart then hyperfine | 0.100535 | 0.10059761315 | +62.613 |

Summary statistics:

| tool | median [s] | spread [s] | range [s] |
|---|---:|---:|---|
| hyperfart | 0.100547 | 0.000198 | 0.100431-0.100629 |
| hyperfine | 0.1006334017 | 0.0002315697 | 0.1005222502-0.1007538199 |

Derived with the amended rule: ranges overlap from 0.1005222502 to 0.100629
(106.7498 µs of overlap). Median difference is +86.4017 µs (hyperfine higher).
It is below the hyperfart spread 198 µs and the hyperfine spread 231.5697 µs.
No difference is declared. Falsifier: non-overlapping ranges with a median
difference exceeding both spreads and a margin of at least 1 µs above each
spread would declare one; overlap fails the first condition and the spreads
fail the second.

Cross-session comparison of sleep 0.10 (all values seconds; difference is
hyperfine minus hyperfart):

| session | hyperfart median [range] | hyperfine median [range] | difference | overlap | result |
|---|---|---|---|---|---:|---|
| scoreboard 6 | 0.100511 [0.100508-0.100522] | 0.10058818715 [0.10056675815-0.10061506685] | +77.187 µs | no | declared hyperfart lower (margin 28.878 µs) |
| scoreboard 8 | 0.100553 [0.100484-0.100555] | 0.10055575845 [0.100529614-0.1006633788] | +2.758 µs | yes | no difference |
| scoreboard 9 | 0.100465 [0.100424-0.100485] | 0.1004945976 [0.10047886845-0.1005293053] | +29.598 µs | yes | no difference |
| scoreboard 10 | 0.100455 [0.100442-0.100515] | 0.10054695525 [0.1005220478-0.10056731255] | +91.955 µs | no | declared hyperfart lower (margin 18.955 µs) |
| first alternating check (3 trials) | 0.100508 [0.100481-0.100532] | 0.100541929 [0.100530414-0.100545344] | +33.929 µs | yes | no difference |
| second alternating check (5 trials) | 0.100554 [0.100479-0.100635] | 0.10057117195 [0.10055250655-0.10070122395] | +17.172 µs | yes | no difference |
| this check (11 trials) | 0.100547 [0.100431-0.100629] | 0.1006334017 [0.1005222502-0.1007538199] | +86.402 µs | yes | no difference |

Conclusions recorded for this session: the 11-trial alternating check declares
no difference, and its ranges overlap by 106.75 µs. Sleep 0.10 outcome and
magnitude vary by session across declarations, overlaps, and negative trial
differences. Sleep 0.10 timing differences are session-mobile, and no
persistent capability claim for sleep 0.10 is supported either way. Falsifier
for that conclusion: a difference that reproduces with non-overlapping ranges
and a median difference exceeding both spreads across repeated
load-matched/alternating sessions. The scoreboard 6 77.187 µs declaration did
not reproduce in scoreboards 8, 9, 10, the 3-trial check, the 5-trial check, or
this 11-trial check.

## wait4 and waitpid microbenchmark

Temporary probe source path: `/tmp/opencode/wait4-microbench.c`. Compile and
run commands:

```
cd /tmp/opencode
gcc -O2 -Wall -Wextra -o wait4-microbench wait4-microbench.c
./wait4-microbench | tee wait4-microbench-output.txt
```

The probe calls `posix_spawnp` for `/bin/true` 5000 times per mode, once with
`waitpid(pid, &status, 0)` and once with `wait4(pid, &status, 0, &rusage)`,
alternating mode order over three pairs. Full output:

```
wait4/waitpid microbenchmark: posix_spawnp /bin/true, N=5000 per mode, 3 alternating pairs
pair 1 order waitpid,wait4
pair 1 waitpid_wall_s=0.732110 waitpid_us_per_child=146.4220 wait4_wall_s=0.736362 wait4_us_per_child=147.2723 difference_wait4_minus_waitpid_us=0.8503 wait4_rusage_checksum=14940000.678
pair 2 order wait4,waitpid
pair 2 waitpid_wall_s=0.732977 waitpid_us_per_child=146.5955 wait4_wall_s=0.729544 wait4_us_per_child=145.9087 difference_wait4_minus_waitpid_us=-0.6868 wait4_rusage_checksum=14940000.673
pair 3 order waitpid,wait4
pair 3 waitpid_wall_s=0.732308 waitpid_us_per_child=146.4616 wait4_wall_s=0.733663 wait4_us_per_child=146.7326 difference_wait4_minus_waitpid_us=0.2710 wait4_rusage_checksum=14940000.677
```

| pair | order | waitpid per child [µs] | wait4 per child [µs] | wait4 minus waitpid [µs] |
|---:|---|---:|---:|---:|
| 1 | waitpid, wait4 | 146.4220 | 147.2723 | +0.8503 |
| 2 | wait4, waitpid | 146.5955 | 145.9087 | -0.6868 |
| 3 | waitpid, wait4 | 146.4616 | 146.7326 | +0.2710 |

Derived: per-child difference median is +0.2710 µs, mean is +0.1448 µs, over
three pairs with spread 1.5371 µs (range -0.6868 to +0.8503 µs). The
`wait4_rusage_checksum` is constant at about 14940000.67 across pairs, which
shows the `rusage` values were read and accumulated. The differences are
sub-microsecond and do not change by orders of magnitude across pairs. For 50
children per hyperfart invocation the median extrapolates to 13.55 µs
(0.01355 ms), within the outer tool-comparison spreads below. Hypothesis: the
`wait4` call adds about 0.3 µs per child relative to `waitpid` on this machine;
the 3-pair spread includes noise from scheduler and spawn timing. Test that
would tighten it: more pairs or per-iteration alternating timestamps; not run
in this increment. Falsifier: a repeat showing an order-of-magnitude or
multi-microsecond change larger than the pair spread.

## Same-session old/new tool comparison

Script: `bench/wait4-cost-check.sh` (sha256 `7401f08d...`). It verifies both
binaries by sha256 and size before measuring, invokes hyperfine three times
with `--warmup 0 --runs 20 --export-csv`, rotates the three configurations as
A B C, C B A, B A C, prints the environment, each trial's hyperfine table and
CSV rows, and timestamps. Configurations:

- A: `$OLD --runs 50 /bin/true` (waitpid, wall-only report, old binary).
- B: `$NEW --runs 50 /bin/true` (wait4, five-metric stats, default wall plus
  memory report).
- C: `$NEW --metrics time_wall_clock --runs 50 /bin/true` (wait4, five-metric
  stats, wall-only report).

Command:

```
./bench/wait4-cost-check.sh > bench/raw-wait4-cost.txt 2>&1
```

Session timestamps: `2026-12-17T07:52:08Z` to `2026-12-17T07:52:10Z`.
One-minute load was 0.39 before the run and 0.39 after the run. Trial
timestamps and loads were stable; trial-mean variation was A 3.24%, B 3.37%,
and C 1.86%, all below 20%; load rise was 0.00. The disruption rule did not
trigger, so the session was not rerun and no attempt file exists.

Trial CSV means in seconds:

| trial | order | A: old wall-only [s] | B: new default [s] | C: new wall-only [s] |
|---:|---|---:|---:|---:|
| 1 | A B C | 0.0087347504 | 0.0087942353 | 0.00873486285 |
| 2 | C B A | 0.00847877355 | 0.0085075434 | 0.00859686165 |
| 3 | B A C | 0.00875352635 | 0.0086776101 | 0.00875706835 |

Summary statistics:

| configuration | median [ms] | spread [ms] | range [ms] |
|---|---:|---:|---|
| A: old wall-only, waitpid | 8.7347504 | 0.2747528 | 8.47877355-8.75352635 |
| B: new default, wait4 + five metrics + memory report | 8.6776101 | 0.2866919 | 8.5075434-8.7942353 |
| C: new wall-only, wait4 + five metrics | 8.73486285 | 0.1602067 | 8.59686165-8.75706835 |

Derived comparisons with the amended rule (difference in ms; ranges in
milliseconds):

| comparison | median difference [ms] | ranges overlap | spreads [ms] | margin above larger spread [ms] | amended-rule result |
|---|---:|---|---:|---:|---|
| B minus A (wait4 + five metrics + memory report) | -0.0571403 | yes | 0.2866919, 0.2747528 | -0.2295516 | no difference declared |
| C minus A (wait4 + five metrics, wall-only report) | +0.00011245 | yes | 0.1602067, 0.2747528 | -0.27464035 | no difference declared |
| B minus C (memory report block output cost) | -0.05725275 | yes | 0.2866919, 0.1602067 | -0.22943915 | no difference declared |

Derived: none of the three comparisons clears the amended rule because all
three pairs of ranges overlap and all median differences are below 0.06 ms,
while the spreads are 0.16 to 0.29 ms. Under this protocol and session, the
new default memory report and the wait4-plus-five-metric-statistics path have
no measurable cost relative to the old binary or to the wall-only new
configuration. The microbenchmark supports a wait4 cost near 0.27 µs per
child, which extrapolates to about 0.014 ms per 50-run invocation, far below
the 0.16 to 0.29 ms trial spreads. The outer hyperfine tables display 0.1 ms
precision; the CSV column has full precision, but the trial-to-trial spread
still bounds detectability at roughly a few tenths of a millisecond. Falsifier
for the no-cost conclusion: non-overlapping ranges with a median difference
exceeding both spreads and a margin of at least 1 µs, or a repeat showing a
cost larger than the trial spread; neither was observed.

## Memory metric semantics restatement

- On Linux, `wait4` fills `struct rusage` with `ru_utime`, `ru_stime`, and
  `ru_maxrss`. `ru_utime` and `ru_stime` are converted as
  `tv_sec + tv_usec * 1e-6`; `time_cpu` is `time_user + time_system`.
- `ru_maxrss` on Linux is in KiB; the `memory_peak_resident` metric is
  `ru_maxrss * 1024` bytes. This follows hyperfine 2.0.0's measurement
  semantics (commit `c5161524980522320c7d3425e714cc0965a869a5`,
  `src/timer/unix_timer.rs`, `src/benchmark/measurement.rs`).
- `ru_maxrss` includes resident memory accumulated by descendants that the
  child waited for, because the kernel accounts waited-for descendants in the
  child's rusage.
- `ru_maxrss` has an inherited-parent floor: the child is created from the
  hyperfart process, and resident pages inherited at spawn count toward the
  child peak until `exec` replaces the address space. Small commands can
  therefore report a peak dominated by the parent's resident set rather than
  by the command's own allocations.
- In shell mode, calibration over 50 empty shell runs subtracts the mean wall,
  user, and system times, clamped at zero, and recomputes CPU total as
  adjusted user plus adjusted system. Memory is not calibrated and uses the
  recorded `wait4` value directly.
- In the console report, memory values print in bytes with zero decimal places;
  the underlying real64 value is rounded to an integer for display (for
  example `Mean [B]: 4345856`). The 95% CI line uses the same rounded byte
  format for a memory primary metric. In JSON and CSV exports, memory values
  are emitted with full real64 formatting precision in bytes and unit
  `byte` (JSON) or `B` (CSV); Markdown selects binary units `B`, `KiB`, `MiB`,
  `GiB`, or `TiB` from the first nonzero primary mean and prints one decimal.

## Gates and file checks

`make clean && make build && make test` on the final tree exited 0 with 0
compiler warnings, 1240 `ok:` lines, 0 failures, and no root `.mod` file. The
binary remains `2743a893...`, size 445144 bytes. The old binary
`/tmp/opencode/hyperfart-130a9c41` remains `130a9c41...`, size 424008 bytes.
Only the four new allowed artifacts were created:
`bench/wait4-cost-check.sh`, `bench/raw-sleep010-check-3.txt`,
`bench/raw-wait4-cost.txt`, and this document `bench/validation-18.md`.
Production source, tests, Makefile, README, earlier raw captures, earlier
scripts, and earlier documents were not modified.

## Limits

- Both experiments ran on one shared machine under background desktop
  processes; load differed between the sleep check (one-minute 0.50 to 0.27)
  and the tool comparison (0.39 to 0.39). Results are attached to these
  sessions and these binary hashes.
- The sleep check uses 11 trials of 20 runs after 2 warmup; the tool comparison
  uses 3 trials of 20 outer runs after 0 warmup. Spreads are coarse, and the
  outer hyperfine display shows 0.1 ms while the CSV carries full precision.
- The old binary is a verified copy in `/tmp/opencode`, not a repository
  artifact rebuilt from source; its hash and size were checked at script start.
  The comparison measures the old binary as built, not the current source with
  waitpid restored.
- The memory report block changes output length and formatting work, while the
  C configuration keeps five-metric statistics but prints one metric block;
  the B minus C comparison isolates the report-output difference within the
  same trial protocol, not the statistics computation itself.
- The wait4/waitpid microbenchmark measures `posix_spawnp` of `/bin/true` plus
  one wait call over 5000 iterations and three alternating pairs. It does not
  include hyperfart's five-metric statistics, formatting, or reporting work.
- The memory semantics restatement describes Linux `wait4` behavior. Other
  platforms are out of scope for this increment; the build targets Unix/Linux
  and the README already states the inherited-parent floor and shell-mode
  memory caveat.
