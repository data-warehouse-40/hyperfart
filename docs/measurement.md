# Measurement

## Timing

Recorded wall time is elapsed `CLOCK_MONOTONIC` time in seconds, with clock
readings converted as `tv_sec + tv_nsec * 1e-9`. `src/main.f90` takes readings
around `run_prepared_command`. This bracket includes `posix_spawnp` and `wait4`,
as well as work in `src/posix.f90` such as stream flushes, resource conversion,
and wait-status decoding. Command preparation occurs outside the bracket, as do
the lifecycle commands described in [usage](usage.md#lifecycle-and-environment).
On macOS `CLOCK_MONOTONIC` includes time spent asleep; on Linux it excludes
suspend time.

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
  two passes around the mean (`src/quantity/statistics.rs:104-116`). hyperfart
  reports 0 for one sample; JSON uses null and CSV an empty field.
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
  it reports an unusually high value for the primary metric and its name.

No low-run warning is printed for explicit `--runs N` below 10, automatic
selection, or bounded `--min-runs`/`--max-runs` selections. Warnings change
neither output data nor exit status. Help, version, usage errors, and guard
failures print no benchmark warnings. `--style none` suppresses the console
report but keeps warnings on stderr. The differential harness removes the
timing-dependent initial-run outlier warning lines from both observations; the
other warnings are compared directly.

The historical scoreboard comparison rule declares a difference only when
trial ranges do not overlap, the median difference exceeds both spreads, and
the margin above each spread is at least 1 µs. This is the rule used in
[`bench/scoreboard-6.md`](../bench/scoreboard-6.md), rather than a runtime
comparison performed by hyperfart.
