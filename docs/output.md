# Output

## Units

`--metrics` accepts the following case-sensitive units, matched to the metric
kind. ASCII `us` is stored and printed as `µs`.

| Time unit | Seconds | Memory unit | Bytes |
| --- | ---: | --- | ---: |
| `ns` | 1e-9 | `B` | 1 |
| `µs`, `us` | 1e-6 | `kB` | 1e3 |
| `ms` | 1e-3 | `MB` | 1e6 |
| `s` | 1 | `GB` | 1e9 |
| `min` | 60 | `TB` | 1e12 |
| `h` | 3600 | `KiB` | 1024 |
| | | `MiB` | 1048576 |
| | | `GiB` | 1073741824 |
| | | `TiB` | 1099511627776 |

See the [option reference](usage.md#options) for selections and restrictions.
Statistics and Cohen's d use canonical values; unit suffixes affect display and
CSV scaling, not the underlying calculation. JSON uses seconds and bytes
regardless of the suffix.

## Report

Each command prints a `Benchmark N:` heading followed by a table with one row
per selected metric in selection order, then the retained outlier, confidence
interval, and effect-size lines described below. The recorded run count is the
actual automatic or bounded count for that command; statistics, confidence
intervals, Cohen's d, outlier counts, the report, and exports all use that
count without a layout or schema change. The default selection prints wall
time and memory:

```text
Benchmark 1: sleep 0.05 (10 runs)
                mean     ±       σ          min     …     max
  Wall Time     50.1 ms  ±     0.5 ms      49.9 ms  …    50.7 ms
  Memory         3.5 MiB ±     0.5 MiB      3.0 MiB …     4.0 MiB
Outliers: Wall Time 0, Memory 0
95% CI [ms]: 49.500000 .. 50.700000
```

The heading uses the display name, including a substituted command name, an
environment prefix when no explicit name was given, and the unused-parameter
suffix when present. Multiple-run tables have the `mean`, `±`, `σ`, `min`, `…`,
`max` header and show mean, sample standard deviation, minimum, and maximum.
Single-run tables use the `Value` header, show one value per metric, and
omit the standard-deviation column. For commands after the first, each row
also shows `Change` and `Factor` values after the value or `max` columns;
`Change` is `100 * (mean / reference_mean - 1)` as a signed
one-decimal percent, `0.0%` when rounded to zero, or `N/A` when the reference
mean is zero. `Factor` is `(N.Nx faster)` or `(N.Nx slower)` for time and
`(N.Nx less)` or `(N.Nx more)` for memory and counters, only when the reference
mean is positive and the ratio is at least 1.3 or at most 0.7; an infinite
ratio uses `∞`. Table rows print three decimal places for unit `s` and one
decimal place for every other unit. A line containing one space follows each
command report.

Row labels are `Wall Time`, `CPU time`, `User time`, `System time`, `Memory`,
`CPU cycles`, `Instructions`, `Cache references`, `Cache misses`, and `Branch
misses`. With no explicit suffix, each row selects an automatic unit from the
metric mean: time uses `ns`, `µs`, `ms`, `s`, `min`, or `h`; memory uses `B`,
`KiB`, `MiB`, `GiB`, or `TiB`; counters use `count`, `k`, `M`, or `B`; zero
selects `s`, `B`, or `count`. For compared rows, unit selection uses the first
command's mean when that metric is present and nonzero, otherwise the current
mean. An explicit suffix divides by its scale and prints its symbol. When a
counter is incomplete under `--metrics all`, its row is omitted. An explicit
unavailable counter fails after the first recorded run before the report is
printed.

The table layout, labels, units, colors, and comparison columns follow
hyperfine 2.0.0. The console report additionally retains three lines that the
reference table does not print:

- `Outliers: <label> <count>[, <label> <count>...]` immediately after the table
  rows, with one integer count per complete selected metric in selection order
  and the labels above (including labels with spaces). For example,
  `Outliers: Wall Time 0, Memory 0`.
- `95% CI [<unit>]: <lower> .. <upper>` for the primary metric immediately
  after the `Outliers:` line, using the primary metric's unit and canonical
  precision (six decimals for time, three decimals for scaled memory, whole
  bytes for memory in `B`, and one decimal for counters). A single recorded run
  prints `N/A`.
- `Effect size vs first (Cohen's d): [+-]<value>` or `N/A` after the CI line for
  commands after the first, for example `Effect size vs first (Cohen's d):
  +4.09` or `-0.10`.

The [statistics reference](measurement.md#statistics) gives the formulas and
cases where these lines show `N/A`. The `Outliers:`, `95% CI`, and Cohen's d
lines are console-report-only and do not add fields to exports. Their scope is
an explicit compatibility exception described in
[compatibility](compatibility.md#explicit-compatibility-exceptions).

### Styles, colors, and compact layout

Output style selection follows [--style](usage.md#options). `basic` and
`nocolor` print no ANSI escapes, while explicit `full` and `color` emit ANSI
colors even when stdout is not a TTY; `none` suppresses the report on stdout.
When colors are enabled, the `Benchmark N` title is bold, the display name is
bold white, the run count is dim, header and value cells use green for mean and
standard deviation, cyan for min, and magenta for max, a negative `Change` is
green and a positive `Change` is red, and the first data row is bold. Warning
lines use the yellow warning prefix when warning colors are enabled; `--style
none` keeps warnings on stderr with colors determined by `CLICOLOR`,
`CLICOLOR_FORCE`, `NO_COLOR`, and TTY state. Post-parse validation and runtime
failures exit 1 with a red `Error:` prefix (`\x1b[31mError:\x1b[0m `) when
the effective style enables output colors: `full` and `color` always enable
it, `basic` and `nocolor` disable it, and `none` follows the same
`CLICOLOR`/`CLICOLOR_FORCE`/`NO_COLOR`/TTY rule as warnings. The reference's
pre-style `EmptyRunsRange` and `UnknownOutputPolicy` errors keep a plain
`Error: ` prefix, and exit-2 `error:` parse blocks are uncolored. Evidence:
`diagnostics_error_prefix_full` matches the pinned reference, and
`test/cli_tests.sh` pins the exact prefix bytes across style and error cases.

On a stdout TTY whose width is known to be below 110 columns, the report uses
the compact layout: metric labels carry the unit in brackets (`Wall Time
[ms]`, `Memory [MiB]`, `CPU cycles [k]`) and value cells omit the unit suffix,
with tighter column spacing. A count unit is omitted from value cells in both
layouts.

Interactive progress is drawn on stderr when the effective style is `full` or
`nocolor` and stderr is a TTY. `basic`, `color`, and `none` draw no progress,
and non-TTY stderr draws no progress. Explicit `full` and `nocolor` still draw
progress when stdout is not a TTY; `auto` and an unset style resolve to `basic`
when stdout is not a TTY or any command output policy is `inherit`, which
hides progress.

The default template is `" {spinner} {msg:<30} {wide_bar} ETA {eta_precise} "`
and the initial template is `" {spinner} Initial run: {elapsed:<17} {wide_bar}
ETA {eta_precise} "`. The spinner cycles through the ten braille glyphs
`⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏` on 80 ms steady ticks. The wide bar uses
`max(0, terminal_width - 48)` cells, with `floor(fraction * bar_width)` cells
drawn as `█` and the remainder as `░`; terminal width zero falls back to 80
columns, and the width is queried for each draw. A live mid-run resize changes
subsequent frames; each clear uses the row count of the previous frame at the
width at which it was drawn. The measured 80-to-40-column resize reproducer
(`progress_resize_stderr_tty_w80_to_w40`) matches the reference: the wide
32-cell-bar frame is cleared with two rows (`\x1b[1A` plus two clears), then
width-40 frames with no bar are cleared with three rows (`\x1b[2A` plus three
clears), and both binaries exit 0. ETA and elapsed values use
`HH:MM:SS`, or `Nd HH:MM:SS` for durations of a day or more. The ETA estimator
is a 16-slot rolling average of step durations updated on position draws.

Warmup and benchmark bars carry the `Benchmark N: <display name>` header, bold
for `Benchmark N` and bold white for the display name in `full`, and plain text
in `nocolor`. The calibration bar has no header and shows `Measuring shell
spawning time`. Warmup shows `Performing warmup runs`, the initial preparation
phase shows `Running preparation command`, the initial run shows `Initial run`
with the elapsed time, and subsequent states show `Current estimate: <value>`
with the primary metric value in the report unit; the estimate is green in
`full` and plain in `nocolor`.

Each draw clears the previous logical rows using `\r\x1b[2K` for one row and
the cursor-up, clear-line, cursor-down sequence for wrapped rows, where the
row count sums `ceil(display_width(line) / terminal_width)` over the header
and template lines. Display width strips ANSI escape sequences and uses the
Unicode display-width core in `src/display_width.f90`: East Asian
Wide/Fullwidth scalars count 2, combining and zero-width marks count 0, and
wide emoji ZWJ clusters count their width-2 base. The 40-column PTY reference
row clears for 26 CJK, 25 `a\u0301` pairs, and five family-ZWJ sequences match
(four, three, and three rows); see `docs/measurement.md`. Residual unported
sequence rules (CRLF, VS16 and emoji presentation, keycaps and emoji
modifiers, punctuation variation selectors, script ligatures, `Prepend`
characters outside the five prepended marks, and unassigned-property edges)
are an accepted compatibility limit recorded under [explicit compatibility
exceptions](compatibility.md#explicit-compatibility-exceptions). Progress is
cleared
before reports, warnings, exports, and error messages on both success and
failure, with no residual progress text. Live ETA, elapsed, and estimate
values and spinner tick timing or frame counts depend on scheduling; the
differential probes normalize those values.

## Export

`--export-asciidoc FILE`, `--export-json FILE`, `--export-csv FILE`,
`--export-markdown FILE`, and `--export-orgmode FILE` each accept the long
equals form, for example `--export-json=FILE`. Different export options may be
given together, but each option may appear only once. A missing value exits 2.
An empty path is accepted at parse time and fails during option handling with
exit 1 and the reference create diagnostic. Every export option accepts `-` as
the standard-output target; `-` does not create a file named `-`.

Configured file exporters are created and truncated in AsciiDoc, JSON, CSV,
Markdown, org-mode order during option handling, after the shell-syntax guard
and option validation, before direct-mode tokenization and empty-command
validation, calibration, and benchmark runs. A guard failure creates no export
file; a direct-mode tokenization or empty-command failure exits 1 and leaves
the configured export files created and empty. A create failure prints
`Error: Could not create export file '<path>': <system error> (os error <n>)`
and exits 1, leaving earlier created files truncated. A write or close failure
prints `Error: Failed to export results to '<path>': <system error> (os error
<n>)` and exits 1; reports for completed commands have already been printed.

After each completed benchmark, hyperfart truncates and rewrites every
configured file exporter with the accumulated results of all benchmarks
completed so far, in AsciiDoc, JSON, CSV, Markdown, org-mode order. The
reference calls the same intermediate write after each benchmark; this also
applies in debug mode. A failed command does not write for that command. A
failure before the first benchmark leaves the files created and empty; a setup,
prepare, conclude, benchmark, or cleanup failure on the first benchmark also
leaves them empty; a failure in a later command leaves the completed results of
earlier benchmarks in the files. A successful multi-command run ends with
complete files. Ignored failures are exported with their actual exit code; a
signal termination exports `128 + signal` (for example `137` for SIGKILL and
`143` for SIGTERM).

Standard-output exporters emit only after the final benchmark completes, in
AsciiDoc, JSON, CSV, Markdown, org-mode order, even when file exporters are
also configured. They emit nothing when any command fails. For each stdout
exporter hyperfart writes one empty line, then the serialized content, then a
newline, so each block is preceded by one blank line and ends with an extra
trailing newline (the content already ends with a newline). Multiple stdout
exporters emit their blocks sequentially in the same order. A write failure on
standard output surfaces an error through the existing export error handling.

`metadata.start_time` records the session start, captured after option parsing
and the shell-syntax guard and before shell calibration or any benchmark run;
it is not the export write time. The formats follow hyperfine 2.0.0 for the ten
metrics, counter fields, summary ordering, and numeric notation (commit
`c5161524980522320c7d3425e714cc0965a869a5`, `src/metric.rs`, `src/export/*`),
with the explicit exception that metadata uses `hyperfart_version` (`0.1.0`)
instead of `hyperfine_version` (`2.0.0`); see
[compatibility](compatibility.md#exports). The start-time capture point matches
hyperfine 2.0.0, which builds metadata before the scheduler runs
(`src/export/json/metadata.rs:11-19`). Export markup labels match the console
report labels described above; the console report additionally retains the
`Outliers:`, `95% CI`, and Cohen's d lines.

### JSON

`schema_version` is 2. The top-level keys are `schema_version`, `metadata`,
`primary_metric`, and `results`. `primary_metric` is the first selected metric
name (`time_wall_clock` by default). Metadata contains `hyperfart_version`
(`0.1.0`), `start_time` as a UTC RFC 3339 timestamp with seconds, and `platform`
with `os` and `architecture` from `uname`.

JSON includes all collected metrics regardless of `--metrics` selection. Direct
Linux runs collect the five time and memory metrics plus the five hardware
counters when hardware permissions allow; shell runs collect the five time and
memory metrics; debug-mode mock runs report the five time and memory metrics
with zero CPU, user, system, and peak resident memory values and no counters;
the retained macOS direct path reports `cpu_cycles` and `instructions` when
the system returns nonzero values, is measured by the committed attempt 2
report `bench/differential-macos-arm64.json` (333 probes: 228 match, 92
diverge, 7 unavailable, 6 nondeterministic; 5 Linux-only probes and the cache
and branch counters are unavailable on macOS, and the 6 nondeterministic probes
are accepted as a single-run timing-variance limit), and is retained,
unsupported, and not built in required CI. Each result contains:

- `command`, the substituted command line; `name` follows only when the base
  display name differs from the command line. The base name is the substituted
  explicit name when `-n` was given (with no environment prefix), otherwise the
  substituted environment assignments in `--env` order formatted as
  `NAME=<shell-quoted value>` joined by spaces and followed by a space and the
  substituted command line, or the substituted command line when there are no
  overrides.
- `measurements`, one entry per recorded run in order. Each has
  `time_wall_clock`, `time_cpu`, `time_user`, `time_system`, and
  `memory_peak_resident` in that order, then any collected counters in the
  order `cpu_cycles`, `instructions`, `cache_references`, `cache_misses`,
  `branch_misses`, plus `exit_code`. Exit codes are numeric; a signal
  termination records `128 + signal`, matching hyperfine 2.0.0
  (`src/util/exit_code.rs`). Time metrics are `{value: seconds, unit:
  "second"}` and memory is `{value: bytes, unit: "byte"}`. Counter entries are
  `{"value": <integer>}` with no `unit`; the measurement value is an integer
  literal, not a floating-point token, and an absent counter is omitted for
  that run.
- `parameters` when non-empty, an object with sorted parameter names and
  `{"value": "<string>"}` for each.
- `environment` when non-empty, an object of substituted `--env` assignments
  sorted by name. It is omitted when there are no overrides and appears after
  `parameters` (when present) and before `summary`.
- `summary`, an object whose keys are sorted alphabetically by metric name:
  `branch_misses`, `cache_misses`, `cache_references`, `cpu_cycles`,
  `instructions`, `memory_peak_resident`, `time_cpu`, `time_system`,
  `time_user`, `time_wall_clock`. A metric is included when it has a complete
  summary across every recorded run of that command, regardless of `--metrics`
  selection; a counter or memory metric missing from any run is omitted. Time
  metrics are always complete in hyperfart's storage. Base metric entries have
  `unit` (`second` or `byte`), `count`, `mean`, `stddev`, `median`, `min`, and
  `max`; counter entries omit `unit` and have `count`, `mean`, `stddev`,
  `median`, `min`, and `max`. `count` is the command's actual recorded run
  count, and `stddev` is null when count is 1.

For finite binary64 values, JSON numbers use the reference serde_json/ryu
notation: shortest decimal representation that round-trips to the same
binary64 value, retained `.0` for integral floating-point values (`0.0`,
`123.0`, `216813.0`), no trailing zeros for non-integral decimals (`0.123`,
`0.000332658`), and scientific notation only at ryu's extreme exponents (for
example `1e-7` and `1e+16`). Negative zero prints as `-0.0` with its sign bit
preserved, and the smallest subnormal prints as `5e-324`. Counter measurement
`value` fields remain integer literals (`216813`). Summary statistics,
including counter summaries, are floating-point values and use the same ryu
notation. In debug mode, `--debug-mode -r 1 'sleep -0.0'` emits measurement
`-0.0`, summary mean `0.0`, and summary median/min/max `-0.0`;
`--debug-mode -r 1 'sleep 5e-324'` emits `5e-324` for the measurement and
summary statistics. The file uses two-space indentation, LF line endings, and
a final newline.

### CSV

The header begins with `command`, followed for each selected metric in selection
order by `<metric>_unit,<metric>_mean,<metric>_stddev,<metric>_median,<metric>_min,<metric>_max`.
The first column is the base display name: the substituted explicit name when
one was given (with no environment prefix), otherwise the substituted
environment-prefixed command line when `--env` overrides exist, or the
substituted command line. It never includes the unused-parameter suffix. A unit
suffix selects the symbol and divides numeric values by its scale; without a
suffix the units are `s` for time, `B` for memory, and `count` for counters.
For finite binary64 values, CSV numeric fields use Rust `f64` Display
notation: shortest round-trip decimal with no scientific exponent, positive
zero prints `0`, negative zero prints `-0` with its sign bit preserved,
nonzero integral values print without a decimal point (`123`, `1024`), and
non-integral values print at full round-trip precision (`0.123`). The smallest
subnormal prints as `0.` followed by 323 zeros and `5`. In debug mode,
`--debug-mode -r 1 'sleep -0.0'` emits mean `0` and median/min/max `-0`, and
`--debug-mode -r 1 'sleep 5e-324'` emits the 326-character decimal field for
the measurement and summary statistics. A selected metric that is unavailable
in every result (`--metrics all` with skipped counters) is omitted from the
header and rows. A metric available in at least one result stays in the
header; a command missing that metric keeps its unit field and emits empty
statistic fields. CSV counter columns follow the same `_unit` through `_max`
layout in selection order.

The default header matches hyperfine 2.0.0's default wall-clock plus memory
header:

```text
command,time_wall_clock_unit,time_wall_clock_mean,time_wall_clock_stddev,time_wall_clock_median,time_wall_clock_min,time_wall_clock_max,memory_peak_resident_unit,memory_peak_resident_mean,memory_peak_resident_stddev,memory_peak_resident_median,memory_peak_resident_min,memory_peak_resident_max
```

When parameters are present, `parameter_<name>` columns follow in sorted name
order. There is one row per expanded command in execution order. Fields are
bare unless they contain a comma, double quote, CR, or LF; quoted fields double
internal quotes. The stddev field is empty when count is 1. Lines end in LF,
including the final line.

### Markup exports

Markdown, AsciiDoc, and org-mode export only the primary metric, which is the
first selected metric. Labels are `Wall Time`, `CPU time`, `User time`,
`System time`, `Memory`, `CPU cycles`, `Instructions`, `Cache references`,
`Cache misses`, and `Branch misses`, matching the console report labels. The
command cell uses the display name, including the
environment prefix and unused-parameter suffix when present. Before wrapping,
`|` is escaped as `\|` in all three formats.

An explicit primary-metric unit is used when given. Otherwise the first nonzero
primary mean selects the largest unit whose scale does not exceed its absolute
value: `ns`, `µs`, `ms`, `s`, `min`, or `h` for time; `B`, `KiB`, `MiB`, `GiB`,
or `TiB` for memory; `count`, `k`, `M`, or `B` for counters. Values below the
smallest scale use `ns`, `B`, or `count`; a zero list uses `s`, `B`, or
`count`, respectively. Values are divided by the unit scale and print three
decimal places for `s`, one decimal place otherwise. Standard deviation is
omitted when count is 1.

For commands after the first, Change is `100 * (mean / reference_mean - 1)` as
a signed one-decimal percent, `0.0%` when rounded to zero, or `N/A` when the
reference mean is zero. Factor is `(N.Nx faster)` or `(N.Nx slower)` for time,
and `(N.Nx less)` or `(N.Nx more)` for memory and counters, only when the
reference mean is positive and the ratio is at least 1.3 or at most 0.7. An
infinite ratio uses `∞`. If the primary metric is unavailable in a result, the
reference markup export fails with `Metric '<metric>' is unavailable for
'<name>'`, where `<name>` is the result's explicit name when present and its
command line otherwise; CLI execution rejects explicit unavailable counters
after collection and `--metrics all` uses wall time as primary, so this path is
not reached through normal CLI use.

Markdown uses `| Command | Mean <Label> [<unit>] | Change | Factor |` with
divider `|:---|---:|---:|:---|` and rows `| <command> | <mean> ± <stddev> |
<change> | <factor> |`. The command cell is wrapped in backticks; when the
escaped command contains backticks, the delimiter is one backtick longer than
the longest backtick run and pads the content with one space on each side, for
example `` echo `uname` `` or ```` echo ``` ````.

AsciiDoc emits the four-column alignment `[cols="<,>,>,<"]`, a `|===` header
marker, one cell line per column with `| ` before non-empty cells and a bare
`|` for empty cells, a blank line before each row, and a closing `|===` line.
A single-command, multi-run table with an automatic microsecond unit is:

```text
[cols="<,>,>,<"]
|===
| Command
| Mean Wall Time [µs]
| Change
| Factor

| `true`
| 123.0 ± 0.0
|
|
|===
```

Org-mode emits a header row joined with the reference two-space cell spacing,
a `|--+--+--+--|` divider, and data rows with commands wrapped in `=`
characters:

```text
| Command  |  Mean Wall Time [µs] |  Change |  Factor |
|--+--+--+--|
| =true=  |  123.0 ± 0.0 |   |   |
```

## For agents

This section states the agent-facing contract for `bin/hyperfart` and
`bin/hyperfart-plot`. Claims below are verified against those binaries, their
source, and the named tests; the examples were captured on Linux x86_64. The
[option reference](usage.md#options) and [lifecycle
reference](usage.md#lifecycle-and-environment) remain the complete CLI
reference.

### Non-interactive invocation and defaults

Benchmark runs do not prompt for input. `--style none` suppresses the console
report on stdout while warnings remain on stderr and exports still run.
`--show-output` conflicts with `--style`, so a run that uses `--style none`
cannot inherit child output. The default child output policy is `null`
(stdout and stderr discarded); `--output` selects another policy per
benchmark. When stdout is not a TTY, `auto` and an unset `--style` resolve to
`basic`, so reports contain no ANSI escapes. Explicit `full` and `color` emit
colors even when stdout is not a TTY.

Interactive progress is drawn on stderr only when the effective style is
`full` or `nocolor` and stderr is a TTY; `basic`, `color`, `none`, and non-TTY
stderr draw no progress (`src/progress.f90`, `progress_style_visible`;
`src/main.f90`; `test/test_progress.f90`; `test/cli_tests.sh`).
`test/test_progress.f90` pins row counts and clearing; `docs/usage.md`
documents the TTY conditions.

`--runs N` records exactly N runs. `--warmup N` runs N unrecorded warmup runs,
default 0. Without `--runs`, automatic selection uses a minimum of 10 recorded
runs, an unbounded maximum, and a 3.0 s minimum benchmarking time
(`docs/usage.md#options`, `src/main.f90`, `parse_cli`). Use explicit `--runs`
and `--warmup` when an agent needs a predictable run count and bounded wall
time. A debug-mode run of `--debug-mode --style none --warmup 0 --export-json
counts.json 'sleep 0.4'` selected 10 measurements; `--debug-mode --style none
--warmup 1 --runs 2` produced 2 measurements.

For each expanded benchmark, `--setup` runs once before warmup. `--prepare`
runs before each warmup and recorded run, outside the timer bracket.
`--conclude` runs after each warmup and recorded run, outside the bracket.
`--cleanup` runs once after the recorded runs. Warmup runs receive
`HYPERFINE_ITERATION` values `warmup-0`, `warmup-1`, ...; recorded runs receive
`0`, `1`, .... The prepare and conclude commands for a run receive the same
value as that run's benchmark child; setup and cleanup see the inherited or
`--env` value instead. Numbering restarts for each expanded benchmark
(`src/main.f90` `run_warmup_phase`, `measure_initial_run`, `collect_run_samples`;
`test/test_iteration.py`, which passed with all lifecycle, expanded, failure,
and decimal-boundary cases).

On success, `--style none` produces empty stdout unless a stdout exporter (`-`)
is configured, and warnings appear on stderr. File exporters are created or
truncated during option handling after the shell-syntax guard and validation,
and are rewritten after each completed benchmark. In a two-command run with
`--export-json live.json true "cp live.json snapshot.json"`, command 2's copy
held only the first result while the final `live.json` held both results.

### `--export-json` schema version 2

`src/export.f90` (`write_json_export`, `append_json_header`,
`append_json_measurement`, `append_json_result_end`), `test/test_export.f90`,
`test/test_export_roundtrip.py`, and `test/cli_tests.sh` define the schema.
Top-level keys are emitted in this order:

1. `schema_version`: integer `2`.
2. `metadata`: `hyperfart_version` (`0.1.0`), `start_time` (UTC RFC 3339 with
   seconds, captured at session start), and `platform` with `os` and
   `architecture` from `uname`.
3. `primary_metric`: the first selected metric name (`time_wall_clock` by
   default).
4. `results`: array in expanded command order; each result has `command`,
   optional `name` (only when the base display name differs from the command
   line), `measurements`, optional sorted `parameters` (each
   `{"value": "<string>"}`), optional sorted `environment` (name to string),
   and sorted `summary`.

`measurements` entries use this metric order:
`time_wall_clock`, `time_cpu`, `time_user`, `time_system`,
`memory_peak_resident`, then any present counters in the order `cpu_cycles`,
`instructions`, `cache_references`, `cache_misses`, `branch_misses`, followed
by numeric `exit_code`. Time metrics are `{"value": seconds, "unit": "second"}`
and memory is `{"value": bytes, "unit": "byte"}`. Counters are
`{"value": <integer>}` with no `unit` and are omitted when the counter is
absent for that run. A signal termination records `128 + signal` (for example
`143` for SIGTERM); `test/test_signals_exit_codes.py` and
`test/cli_tests.sh` cover ignored signals and JSON exit codes.

`summary` keys are sorted alphabetically: `branch_misses`, `cache_misses`,
`cache_references`, `cpu_cycles`, `instructions`, `memory_peak_resident`,
`time_cpu`, `time_system`, `time_user`, `time_wall_clock`. A metric appears
only when it is complete across every recorded run. Base metric entries have
`unit`, `count`, `mean`, `stddev`, `median`, `min`, and `max`; counter entries
omit `unit`. `count` is the command's recorded run count and `stddev` is `null`
when count is 1.

Output uses two-space indentation, LF line endings, and one trailing newline.
For identical benchmark results and options, serialization is deterministic;
across real invocations measured values, counter availability, and
`metadata.start_time` vary. `--export-json -` writes one leading blank line,
the serialized content, and one extra trailing newline, so stdout starts with
`\n{` and ends with `}\n\n` (`write_stdout_text` in `src/export.f90`). File
exporters are rewritten after each completed benchmark; stdout exporters emit
only after the final benchmark, emit nothing when any command fails, and emit
blocks in AsciiDoc, JSON, CSV, Markdown, org-mode order when multiple stdout
exporters are configured (`src/main.f90` `write_export_set`).

A schema-2 example captured from `./bin/hyperfart --style none --warmup 0
--runs 1 --export-json true.json true` is below. `start_time`, measurement
values, and counter values vary per invocation; counter fields are absent in
shell mode and depend on platform, mode, and hardware-counter permissions.

```json
{
  "schema_version": 2,
  "metadata": {
    "hyperfart_version": "0.1.0",
    "start_time": "2026-12-30T21:57:17Z",
    "platform": {
      "os": "Linux",
      "architecture": "x86_64"
    }
  },
  "primary_metric": "time_wall_clock",
  "results": [
    {
      "command": "true",
      "measurements": [
        {
          "time_wall_clock": {
            "value": 0.0163932079449296,
            "unit": "second"
          },
          "time_cpu": {
            "value": 0.00019099999999999998,
            "unit": "second"
          },
          "time_user": {
            "value": 0.00019099999999999998,
            "unit": "second"
          },
          "time_system": {
            "value": 0.0,
            "unit": "second"
          },
          "memory_peak_resident": {
            "value": 2949120.0,
            "unit": "byte"
          },
          "cpu_cycles": {
            "value": 201074
          },
          "instructions": {
            "value": 160328
          },
          "cache_references": {
            "value": 14056
          },
          "cache_misses": {
            "value": 3057
          },
          "branch_misses": {
            "value": 2786
          },
          "exit_code": 0
        }
      ],
      "summary": {
        "branch_misses": {
          "count": 1,
          "mean": 2786.0,
          "stddev": null,
          "median": 2786.0,
          "min": 2786.0,
          "max": 2786.0
        },
        "cache_misses": {
          "count": 1,
          "mean": 3057.0,
          "stddev": null,
          "median": 3057.0,
          "min": 3057.0,
          "max": 3057.0
        },
        "cache_references": {
          "count": 1,
          "mean": 14056.0,
          "stddev": null,
          "median": 14056.0,
          "min": 14056.0,
          "max": 14056.0
        },
        "cpu_cycles": {
          "count": 1,
          "mean": 201074.0,
          "stddev": null,
          "median": 201074.0,
          "min": 201074.0,
          "max": 201074.0
        },
        "instructions": {
          "count": 1,
          "mean": 160328.0,
          "stddev": null,
          "median": 160328.0,
          "min": 160328.0,
          "max": 160328.0
        },
        "memory_peak_resident": {
          "unit": "byte",
          "count": 1,
          "mean": 2949120.0,
          "stddev": null,
          "median": 2949120.0,
          "min": 2949120.0,
          "max": 2949120.0
        },
        "time_cpu": {
          "unit": "second",
          "count": 1,
          "mean": 0.00019099999999999998,
          "stddev": null,
          "median": 0.00019099999999999998,
          "min": 0.00019099999999999998,
          "max": 0.00019099999999999998
        },
        "time_system": {
          "unit": "second",
          "count": 1,
          "mean": 0.0,
          "stddev": null,
          "median": 0.0,
          "min": 0.0,
          "max": 0.0
        },
        "time_user": {
          "unit": "second",
          "count": 1,
          "mean": 0.00019099999999999998,
          "stddev": null,
          "median": 0.00019099999999999998,
          "min": 0.00019099999999999998,
          "max": 0.00019099999999999998
        },
        "time_wall_clock": {
          "unit": "second",
          "count": 1,
          "mean": 0.0163932079449296,
          "stddev": null,
          "median": 0.0163932079449296,
          "min": 0.0163932079449296,
          "max": 0.0163932079449296
        }
      }
    }
  ]
}
```

### `hyperfart-plot --summary-json` schema

`--summary-json FILE` writes a deterministic summary document after input
parsing, validation, and any requested chart output (`src/hyperfart_plot.f90`;
`src/plot_render.f90` `json_summary_document`; `test/test_hyperfart_plot.py`).
Top-level keys are fixed in this order: `schema` (`hyperfart-plot-summary/v1`),
`tool` (`hyperfart-plot`), `tool_version` (`0.1.0`), `files`, then optional
`comparison` when `--comparison` is set and optional `parametrized` when
`--parametrized` is set.

A file entry has keys `path`, `schema_version`, `version_provider`, `version`,
`metric`, `metric_label`, and `commands`. A command entry has keys `index`,
`display_name`, `count`, `mean`, `stddev`, `median`, `min`, `max`,
`ci95_lower`, `ci95_upper`, `outliers`, `percentiles`, `welch`, and `cohens_d`.
`percentiles` has `p05`, `p25`, `p75`, `p95`, `iqr`. `welch` is
`{"t": ..., "df": ..., "p": ...}` or `null`; `cohens_d` is a number or `null`.
The first command has `welch` and `cohens_d` `null`. Non-finite optional values
emit `null`, never `NaN` or `Infinity` (`json_optional_number` and the tests at
`test/test_hyperfart_plot.py` summary cases).

`comparison` has keys `metric`, `metric_label`, `commands`, and `files`; each
file item has `path`, `label`, and `means`. `parametrized` has keys `metric`,
`metric_label`, `parameter_name`, and `files`; each file item has `path`,
`label`, and `points`; each point has `display_name`, `parameter`, `mean`, and
`stddev`. Repeated `--metric` values produce file-major, metric-major entries
(file 1 metric 1, file 1 metric 2, file 2 metric 1, ...), as asserted by the
multi-metric summary test.

Finite real numbers use 17-significant-digit scientific notation matching
`-?\d\.\d{16}E[+-]\d{3}` (`json_number`). JSON strings are escaped with
`json_escape`; the adversarial-input test covers quotes, backslashes, control
characters, Unicode escapes, and raw non-ASCII bytes. Summary JSON contains no
timestamps, host metadata, or random data; repeated runs on the same input
files are byte-identical (compared in `test/test_hyperfart_plot.py` and in a
direct `cmp` of two summary files).

The summary file is written after input parsing, validation, and requested
chart output. Open, write, and close failures exit 1 with an uppercase
`Error:` diagnostic; the open message is `Error: could not open file '<path>'
for writing`, and write/close messages use `Error: could not write <kind> file
'<path>'` or `Error: could not close <kind> file '<path>'` with `<kind>` one of
`SVG`, `HTML`, or `summary JSON` (`src/hyperfart_plot.f90` `write_chart_file`).
A failure before the summary write creates no summary file. On success the
terminal summary still prints on stdout unless stdout is redirected.

A valid example captured from `./bin/hyperfart-plot --summary-json summary.json
plot-input.json` is below. Paths and computed values vary with its input.

```json
{
  "schema": "hyperfart-plot-summary/v1",
  "tool": "hyperfart-plot",
  "tool_version": "0.1.0",
  "files": [
    {
      "path": "/tmp/hf-agent-audit.9vRdzU/plot-input.json",
      "schema_version": 2,
      "version_provider": "hyperfart",
      "version": "0.1.0",
      "metric": "time_wall_clock",
      "metric_label": "time_wall_clock",
      "commands": [
        {
          "index": 1,
          "display_name": "true",
          "count": 1,
          "mean": 1.6393207944929600E-002,
          "stddev": 0.0000000000000000E+000,
          "median": 1.6393207944929600E-002,
          "min": 1.6393207944929600E-002,
          "max": 1.6393207944929600E-002,
          "ci95_lower": null,
          "ci95_upper": null,
          "outliers": 0,
          "percentiles": {
            "p05": 1.6393207944929600E-002,
            "p25": 1.6393207944929600E-002,
            "p75": 1.6393207944929600E-002,
            "p95": 1.6393207944929600E-002,
            "iqr": 0.0000000000000000E+000
          },
          "welch": null,
          "cohens_d": null
        }
      ]
    }
  ]
}
```

### Exit codes and error shapes

Both binaries use exit status 0 for success, `--help`, and `--version`; 1 for
post-parse validation, guard, runtime, file, export, and plot output errors;
and 2 for parse, syntax, missing-value, repeated-option, conflict, and
invalid-option errors.

Exit 1 errors print `Error: <message>` on stderr. The prefix is red
(`\x1b[31mError:\x1b[0m `) only when the effective style enables output colors:
`full` and `color` enable it, `basic` and `nocolor` disable it, and `none`
follows `CLICOLOR`, `CLICOLOR_FORCE`, `NO_COLOR`, and TTY state. The pre-style
`EmptyRunsRange` and `UnknownOutputPolicy` errors keep a plain `Error: `
prefix and exit-2 parse blocks are uncolored (`src/main.f90`,
`src/cli.f90`; exact prefix bytes in `test/cli_tests.sh`). `hyperfart` can
have printed earlier command reports on stdout before a later failure;
`hyperfart-plot` exit 1 leaves stdout empty and writes no summary. Errors are
plain text on stderr, not JSON objects.

Exit 2 errors print lowercase `error: <message>` on stderr with empty stdout.
`hyperfart-plot` prints a `Usage:` line for every exit-2 error. `hyperfart`
prints a `Usage:` line for usage-bearing clap errors such as unknown options,
repeated options, conflicts, and missing commands; value-validation and
missing-value errors instead print `For more information, try '--help'.`
without a `Usage:` line, as observed for `--runs 0` and `--style foo`.
Rejected chart or summary outputs create no target file because parsing and
validation run before output writes.

Agents should branch on process exit status and stderr prefix (`error:` for
exit 2, `Error:` for exit 1). A benchmark command failure is reported through
the process exit status and diagnostic, and through the JSON measurement
`exit_code` and `128 + signal` for signals. With `--ignore-failure`, accepted
recorded failures produce a warning on stderr, record the actual exit code in
JSON, and leave exit status 0; tool failures still exit nonzero. A lifecycle
failure, spawn error, or unaccepted benchmark failure is a tool failure.

Verified examples, with `$tmp` representing a temporary directory:

Successful file export (exit 0, empty stdout, empty stderr; file contents are
the schema example above):

```sh
./bin/hyperfart --style none --runs 1 --warmup 0 --export-json "$tmp/true.json" true
```

Stdout export (exit 0, empty stderr; stdout begins with `\n{` and ends with
`}\n\n`):

```sh
./bin/hyperfart --style none --runs 1 --warmup 0 --export-json - true
```

Exit-2 parse errors (stdout empty):

```text
$ ./bin/hyperfart --style none --runs 0 true
exit 2
error: invalid value '0' for '--runs <NUM>': 0 is not in 1..18446744073709551615

For more information, try '--help'.
```

```text
$ ./bin/hyperfart --style none --runs 1 --runs 2 true
exit 2
error: the argument '--runs <NUM>' cannot be used multiple times

Usage: hyperfart [OPTIONS] <command>...

For more information, try '--help'.
```

Child command failure (exit 1, empty stdout):

```text
$ ./bin/hyperfart --style none --runs 1 --warmup 0 false
exit 1
Error: Command 'false' terminated with non-zero exit code 1 in the first benchmark run. Use the '-i'/'--ignore-failure' option if you want to ignore this. Alternatively, use the '--show-output' option to debug what went wrong.
```

Ignored child failure (exit 0, empty stdout; stderr begins with a line
containing one space followed by the warning line):

```text
$ ./bin/hyperfart --style none --runs 1 --warmup 0 -i false
exit 0
stderr: a line containing one space, then:
  Warning: Ignoring non-zero exit code.
```

Plot summary success (exit 0, empty stderr; terminal summary on stdout; summary
file written):

```sh
./bin/hyperfart-plot --summary-json "$tmp/summary.json" "$tmp/input.json"
```

Plot exit-2 invalid option (empty stdout):

```text
$ ./bin/hyperfart-plot --bogus "$tmp/input.json"
exit 2
error: unknown option '--bogus'
Usage: hyperfart-plot [--metric NAME] [--time-unit second|millisecond] [--bins N] [--min VALUE] [--max VALUE] [--histogram] [--log-count] [--progression] [-w N] [--moving-average-width N] [--no-moving-average] [--whisker] [--sort-by median] [--comparison] [--parametrized] [--log-x] [--log-y|--log-time] [--labels TEXT] [--benchmark-names TEXT] [--titles TEXT] [--reference-metrics] [--percentiles] [--title TEXT] [--summary-json FILE] [--svg FILE] [--html FILE] [--help] [--version] FILE...
```

Plot exit-1 invalid input (empty stdout, no summary file):

```text
$ ./bin/hyperfart-plot --summary-json "$tmp/should-not-exist.json" "$tmp/bad.json"
exit 1
Error: /tmp/hf-agent-audit.9vRdzU/bad.json: JSON syntax error at byte 1: invalid literal
```

For the F27 full-device paths with a schema-2 input fixture, all three commands
exit 1 with empty stdout and these exact stderr lines:

| Command | stderr |
| --- | --- |
| `./bin/hyperfart-plot --svg /dev/full "$tmp/input.json"` | `Error: could not write SVG file '/dev/full'` |
| `./bin/hyperfart-plot --html /dev/full "$tmp/input.json"` | `Error: could not write HTML file '/dev/full'` |
| `./bin/hyperfart-plot --summary-json /dev/full "$tmp/input.json"` | `Error: could not write summary JSON file '/dev/full'` |

`./bin/hyperfart-plot --svg /dev/full --summary-json "$tmp/summary.json"
"$tmp/input.json"` exits 1 with empty stdout, the SVG write diagnostic, and no
summary file. Open failures print `Error: could not open file '<path>' for
writing`; close failures print `Error: could not close <kind> file '<path>'`
with the same `<kind>` values, differing only by operation
(`src/hyperfart_plot.f90` `write_chart_file`; `test/test_hyperfart_plot.py`
F27 block).
