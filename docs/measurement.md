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

The audit records 47 cases in `bench/leak-audit-linux-x86_64.json`. Each case
uses the production binary for the leak summary and descriptor count and the
debug build for attribution. Every audited case reports 0 bytes in 0 blocks for
definitely lost, indirectly lost, and possibly lost, and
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

`test/leak_audit.sh` runs 11 representative cases when `command -v valgrind`
succeeds and is invoked from `make test`. The script checks 0 bytes in 0 blocks
for definitely lost, indirectly lost, and possibly lost, no new descriptor,
the expected exit code, and `ERROR SUMMARY: 0 errors`. On ubuntu-latest,
`.github/workflows/ci.yml` installs valgrind with the compiler and python
packages, so `make test` runs the 11-case gate on Linux CI. On macos-26,
valgrind is absent; `make test` prints
`skip: leak audit (valgrind not installed)` and still runs the platform-neutral
tests. CI runs `50717706660` (push) and `50717712482` (pull_request) at commit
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

### Baseline profile on the current tree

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
