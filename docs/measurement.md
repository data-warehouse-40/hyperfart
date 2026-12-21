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
