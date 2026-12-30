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
reference binary and the current canonical 12-workload scoreboard run
(`bench/scoreboard-linux-x86_64.json`, sha256 `bfb0e620...`) records lower
parent user-space instruction counts on all twelve workloads and lower wall
time on all twelve. The historical four-run 11-workload scoreboard record
(`6a41187...`, `823ac135...`,
`b6b1cb206ed454fff8c59b8698a987d15e69bb625e781d739a1d8b434357fcba`,
`f9e3bf815351417958d41e9beb2844764f98fe863ee0f5e7057a9b5be2fba96c`)
has mixed wall
signs on `shell_sleep005_r10`, `export_csv`, and `export_orgmode`; the
2026-12-30 architect decisions close F23 for the historical `export_csv`
outlier and close F24 for `export_orgmode` wall sign instability through the
recorded architect-decision path on the Phase 1 increment 22 paired wall
experiment (`bench/orgmode-wall-f24-linux-x86_64.json`, pooled -3.92%, block
signs `-`, `-`, `-`, repeat 6 retained at +0.816%, historical four-run record
and canonical artifacts unchanged). The record
covers those binaries, workloads, host, and conditions only and does not
support a general superiority claim across hosts, workloads, or platforms; the
recorded results and limits are in [Measured record](#measured-record) and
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
binary set, `bin/hyperfart` plus `bin/hyperfart-plot` (298,872 bytes, sha256
`436257fb11066b48d7fc4d5560f4673b7e905f6a6970f9bb0993af6c3486a2c6`), is
697,288 bytes, 50.15% of the reference binary size; this second comparison sums
two candidate binaries against the reference binary alone.

The canonical scoreboard artifact `bench/scoreboard-linux-x86_64.json`
(2,962,565 bytes, sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`,
`provenance.all_checks_passed: true`) records twelve workloads with n=10 samples
and 1 discarded warmup per workload and tool, alternating candidate-first on
even sample indexes and reference-first on odd sample indexes. The recorded
command is `PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py
--output bench/scoreboard-linux-x86_64.json`, which exited 0 in 118.37 s
(start `2026-12-30T14:39:58Z`, end `2026-12-30T14:41:57Z`). The measurement
host is shared: Solus 4.9 / `Linux 7.3.8-378.current x86_64` / AMD Ryzen 9
9950X3D 16-Core with 32 logical CPUs / 195,455,324 kB RAM / glibc 2.44 /
`perf_event_paranoid=2`; load average was `1.38 1.18 1.25 2/4615 119` before
and `0.68 0.99 1.17 1/4589 12608` after the run, with readable
`scaling_cur_freq` 624,194 kHz and measurement-process VmHWM 29,572 KiB.
Toolchain: GNU Fortran (Solus) 15.2.1 20260604, gcc (Solus) 15.2.1 20260604,
GNU Make 4.4.1, file-5.48, valgrind-3.28.1, perf 7.3.11, GNU Time 1.10, and
CPython 3.14.11. Effective locale was `LANG=en_DK.utf8`, `LC_NUMERIC=C`,
`LC_ALL` unset, with other `LC_*` variables inherited as `da_DK.utf8`.
Per-workload load averages and workload commands are in the artifact and the
[current-tree measurement
record](docs/measurement.md#current-tree-measurement-record).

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

SD is the sample standard deviation with divisor n - 1. Parent instructions come
from `perf stat -j --no-inherit -e task-clock:u,cycles:u,instructions:u` and
cover the parent tool process in user space only. Wall time is the external
Python spawn and wait plus the tool and includes Python overhead. Percentages
are candidate minus reference divided by the reference mean. In current
canonical artifact `bfb0e620...`, candidate mean parent instructions are below
reference on all twelve workloads under the recorded conditions, ranging from
-2.92% on `debug_report` to -82.09% on `shell_sleep005_r10`. Candidate mean
wall is below reference on all twelve workloads in that artifact, ranging from
-0.06% on `direct_sleep005_r10` to -18.62% on `debug_report`.

The historical 11-workload scoreboard artifact `6a41187...`
(`bench/scoreboard-linux-x86_64.json` at 2,686,532 bytes, sha256
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`) recorded
candidate mean parent instructions below reference on all eleven workloads and
candidate mean wall below reference on ten of the eleven, with `export_csv`
above at +10.76% (candidate 0.000782518 ± 0.000242843 s, reference 0.000706473
± 0.000095822 s, dominated by one candidate sample of 0.001414945 s; median
candidate 0.000689123 s versus reference 0.000673538 s, +2.31%; excluding the
maximum candidate sample the mean is 0.000712248 s, +0.82%). Repeat 4
(`bench/scoreboard-repeat-4-linux-x86_64.json`, 2,685,395 bytes, sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`) recorded
the historical 11-workload set once under the recorded conditions: candidate
`export_csv` wall mean 0.000630716 ± 0.000044145 s versus reference
0.000672223 ± 0.000040734 s (-6.17%), with no single-sample outlier (candidate
maximum 0.000709417 s, 1.78 sample standard deviations above the mean;
candidate mean excluding the maximum 0.000621972 s, below reference). The
architect decision dated 2026-12-30 accepts the historical `6a41187...`
`export_csv` wall difference as not reproduced run-to-run variance under the
recorded conditions and closes F23; the historical `6a41187...` artifact and
its `export_csv` row remain unchanged. The four historical 11-workload
scoreboard runs are `6a41187...`, repeat 4 `823ac135...`, repeat 5
`b6b1cb206ed454fff8c59b8698a987d15e69bb625e781d739a1d8b434357fcba`
(`bench/scoreboard-repeat-5-linux-x86_64.json`, 2,685,630 bytes), and repeat 6
`f9e3bf815351417958d41e9beb2844764f98fe863ee0f5e7057a9b5be2fba96c`
(`bench/scoreboard-repeat-6-linux-x86_64.json`, 2,687,584 bytes),
recorded in the [Phase 1 increment 5
record](docs/measurement.md#phase-1-increment-5-record-repeatability-record-completion-and-f24-disposition).
Candidate mean parent instructions are below reference on all eleven workloads
in each of the four runs (44 of 44 workload-run pairs). Candidate mean wall is
below reference in all four runs on eight workloads; three rows are mixed:
`shell_sleep005_r10`, `export_csv`, and `export_orgmode`.
`shell_sleep005_r10` is negative in historical canonical, repeat 4, and repeat
6 and positive in repeat 5 at +0.066% (candidate 0.593151391 s versus reference
0.592759512 s), resolved by the predeclared single-extreme rule with
candidate-max-excluded +0.000071% and reference-min-excluded +0.018674% both
keeping the positive sign. `export_csv` is positive in historical canonical at
+10.764% and negative in repeats 4, 5, and 6 (-6.175%, -7.387%, -9.739%); F23's
closure and 2026-12-30 architect decision are unchanged. `export_orgmode` has
observed wall signs `-`, `-`, `-`, `+` across historical canonical, repeat 4,
repeat 5, and repeat 6 and carries no per-run sign claim: repeat-6 candidate
mean is 0.0006892452 s versus reference 0.0006836661 s (+0.816%), the historical
four-run candidate mean is 0.000675684 ± 0.0000215973 s versus reference
0.000704503 ± 0.0000353751 s (-4.09%), candidate range is 4.5356e-05 s and
reference range 7.7368e-05 s, removing the candidate maximum changes the
difference to -0.962% and removing the reference minimum changes it to -0.030%,
and both extreme samples are below the 3 SD threshold (1.579 SD and 1.614 SD).
The 2026-12-30 architect decision accepts the mixed `export_orgmode` sign for
the historical four-run record under the no-general-superiority caveat; repeat 6
remains valid and is retained. F24 is closed through the recorded
architect-decision path on the Phase 1 increment 22 paired wall experiment
(`bench/orgmode-wall-f24-linux-x86_64.json`, 283,829 bytes, sha256
`af9c396796b7e4eb1f9bec7f7e4facc5afc0f7f5897b64356b13a7d7cb37171b`, pooled
candidate wall 0.000624848 ± 0.000070506 s versus reference 0.000650367 ±
0.000049744 s, -3.92%, block signs `-`, `-`, `-`, paired differences 65
negative, 25 positive, and 0 zero, repeat 6 retained at +0.816%, historical
four-run record and canonical artifacts unchanged), not the historical
every-recorded-full-11-workload-run clause; no per-run sign or general
superiority claim is made. Falsifier: a later valid repeat under the recorded
conditions with pooled candidate wall above reference by more than +1.0%, or all
blocks positive with candidate median above reference, refutes the
bounded-residual closure. These four-run statements are scoped to the four
unchanged historical
11-workload artifacts; the current canonical 12-workload artifact `bfb0e620...`
is a single run and is not one of those four. The older three-run ten-workload
scoreboard repeat record comprises the historical 10-workload canonical artifact
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb` (2,405,268
bytes), repeat 2 `bench/scoreboard-repeat-2-linux-x86_64.json` (2,406,579 bytes,
sha256 `d1a9d6b5d3bcbb03b281ce6f06e4b23524c3d8b3fd55bbd3242534a411379411`), and
repeat 3 `bench/scoreboard-repeat-3-linux-x86_64.json` (2,408,274 bytes, sha256
`96b34bcf6c72b4e4bd82b743ca86187775ef8489074de111807f73e7fb7c24da`); these are
historical and are not mixed into the historical 11-workload or current
12-workload tables. Wall differences on the fixed-duration sleep
(`direct_sleep005_r10`, `shell_sleep005_r10`) and parameter-scan
(`parameter_scan_r2`) workloads are small relative to the fixed workload
duration or within the recorded run-to-run wall variation; wall time includes
Python spawn and wait overhead. F10 and F25 are the open
findings; F24 is closed by the recorded architect decision on the Phase 1
increment 22 `export_orgmode` paired wall experiment, F26 is closed by the
measured landing of `-Oz` on the four plot production objects with the selected
`-fno-asynchronous-unwind-tables` flag (`bin/hyperfart-plot` 298,872 bytes,
sha256 `436257fb...`, deterministic and warning-clean; `-flto` rejected for its
`lto-wrapper` warning), and F27 is closed with the
recorded write and close failure fix. F3 is deferred with its restore condition. The current
canonical scoreboard artifact is single-host, single-run, and 12-workload; the
historical repeatability evidence is single-host, four-run 11-workload
scoreboard and three-run accuracy; none is a general speed claim.

The new workload `direct_sleep010_r20` asks whether, on a non-debug direct
default console report with `sleep 0.01` and 20 internal recorded runs (a
longer-running, higher-sample statistics workload than the existing 10-run
non-debug rows), the candidate retains lower parent user-space instruction mean
and lower external wall mean than the pinned reference, and what within-run
sample variance and 95% confidence-interval/outlier report the workload records
under the recorded host, binaries, and sampling conditions. It runs `--warmup 1
--runs 20 'sleep 0.01'` with n=10 external scoreboard samples and 1 discarded
external warmup per tool. Candidate parent instructions are 1,402,527.9 ±
28,980.6 versus reference 5,280,231.4 ± 11,688.2 (-73.44%); candidate wall is
0.218812350 ± 0.000681995 s versus reference 0.219530597 ± 0.000682217 s
(-0.33%), with candidate range 0.002009552 s and reference range 0.001783634 s.
Per-workload load was `0.66 1.00 1.18 1/4593 10984` before and `0.68 0.99 1.17
1/4589 12608` after. The candidate preflight default report for the 20 internal
runs records wall 10.5 ms ± 0.2 ms, min 10.4 ms, max 11.5 ms, `Outliers: Wall
Time 1, Memory 6`, and 95% CI [ms] `10.378975 .. 10.596900`; the reference
preflight report records 10.4 ms ± 0.1 ms, min 10.3 ms, max 10.7 ms. The
falsifier is a rerun under the recorded conditions with candidate parent
instructions at or above reference or candidate wall at or above reference on
this workload. The row covers a longer direct default console report with 20
internal runs and its captured outlier and 95% CI output; the record remains
single-host, Linux x86_64, ten external samples, and wall includes Python spawn
and wait overhead.

The earlier Phase 1 increment 2 workload `full_report_two_commands_r10`
remains in the 12-workload set with unchanged id and args (`--warmup 1 --runs
10 --style full 'sleep 0.001' 'sleep 0.002'`); its canonical row values are
refreshed from the new run (1,695,511.5 ± 37,139.1 versus reference 5,851,698.5
± 18,988.4 parent instructions, -71.03%; wall 0.041699144 ± 0.001763211 s
versus reference 0.041786173 ± 0.000438312 s, -0.21%), and the historical
11-workload artifacts that mention its earlier values remain historical.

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
[Findings](docs/FINDINGS.md), the [F12 closure
record](docs/measurement.md#decimal-formatting-redesign-and-scoreboard-refresh),
the [F13 closure
record](docs/measurement.md#debug-report-iteration-environment-skip-and-artifact-refresh),
and the [current-tree measurement
record](docs/measurement.md#current-tree-measurement-record); the historical
F12 and F13 records remain in [Measurement](docs/measurement.md).

The current-tree accuracy suite artifact `bench/accuracy-linux-x86_64.json`
(856,927 bytes, sha256
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`) matches
candidate `395e9f09...` and scoreboard `bfb0e620...` in its provenance, with
`host_baseline_status.satisfies_phase_2_host_baseline_refresh: true`; its
conditions, cases, and instrument limits are in [Accuracy
suite](docs/measurement.md#accuracy-suite), and no accuracy superiority claim
beyond that record is made. This canonical accuracy run was executed on a clean
worktree at HEAD `1eefe24210431878f17f3739388878d2d3666c88` on branch
`phase-1-increment-7-accuracy-clock-resolution-short-sleep`; it is a single run
and no cross-run repeatability claim is made for the current accuracy artifact.
The run records `clock_getres` resolutions of 1 ns for `CLOCK_MONOTONIC` and 1
ns for `CLOCK_PROCESS_CPUTIME_ID`. For the direct `sleep 0.002` case the external
bracket true value is 0.002375746 ± 0.000058567 s (min 0.002298112 s, max
0.002493901 s, 20 runs) and the helper sleep-only true value is 0.002052350 ±
0.000003077 s (min 0.002039553 s, max 0.002054842 s). Candidate tool-reported
wall mean is 0.002809893 s (+18.27% against the external bracket and +36.91%
against sleep-only), with one first-sample candidate outlier of 0.015561724 s in
invocation 0; reference wall mean is 0.002354922 s (-0.88% and +14.74%).
The candidate direct 0.002 s first-sample outlier and precision anomaly are
tracked as open finding F25.
Historical accuracy repeatability covers three unchanged full runs bound to scoreboard
hash `6a41187...`: historical canonical accuracy
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`, repeat 4
`1c14937f9d27253113c58a26cc60dc1f4defda6e2d88c4fb7c85b9d2242bb078`
(`bench/accuracy-repeat-4-linux-x86_64.json`, 760,846 bytes), and repeat 5
`d4429d5b4af4c4de9f3a0eed282ca26045ffabb7dbc414f8ec6c4561b9b420b9`
(`bench/accuracy-repeat-5-linux-x86_64.json`, 760,760 bytes), recorded in the
[Phase 1 increment 5
record](docs/measurement.md#phase-1-increment-5-record-repeatability-record-completion-and-f24-disposition).
The older accuracy repeat-2 and repeat-3 artifacts,
`bench/accuracy-repeat-2-linux-x86_64.json` (759,335 bytes, sha256
`f7c999ed9c751f6ba405c899ac2641dfa48134ef119cfd70a7511c76e321bcb2`) and
`bench/accuracy-repeat-3-linux-x86_64.json` (760,542 bytes, sha256
`95702d5c6f57ee4d60cd0c7becbf742ffa6c2c6f798de97f6793e9ae51e7d660`), remain
historical ten-workload/old-hash records bound to old scoreboard `264ac8d0...`,
and are not mixed into current-hash tables.
Across those three historical runs bound to `6a41187...`, signed error against
`sleep_only_true` is positive in all eight sleep case and tool rows, CPU-burn
signed error is positive in all four user and total rows, and allocation excess
is below N (negative signed error) in all rows for both tools and both
allocation sizes. End-to-end sleep signed-error directions are mixed in those
three historical runs: `direct 0.01` is `+++` for both tools, `direct 0.05` is
`+-+` for both tools, `direct 0.25` is `+++` for candidate and `-+-` for
reference, and `shell 0.05` is `--+` for candidate and `+-+` for reference, in
historical canonical, repeat 4, repeat 5 order; no end-to-end repeat claim is
made. The current differential report
`bench/differential-linux-x86_64.json` (964,457 bytes, sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8`) records
333 probes: 236 match, 94 diverge, 3 unavailable, and 0 nondeterministic.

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
charts, write a self-contained SVG or HTML histogram, progression, whisker,
comparison, or parametrized errorbar chart, or write a deterministic
machine-readable summary JSON document with `--summary-json FILE`, and selects
multiple metrics in one invocation by repeating `--metric NAME`; see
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
./bin/hyperfart-plot --metric time_wall_clock --metric memory_peak_resident results.json
./bin/hyperfart-plot --reference-metrics --metric memory_peak_resident results.json
./bin/hyperfart-plot --reference-metrics --histogram --svg memory.svg results.json
./bin/hyperfart-plot --time-unit millisecond results.json
./bin/hyperfart-plot --percentiles results.json
./bin/hyperfart-plot --summary-json summary.json results.json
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
