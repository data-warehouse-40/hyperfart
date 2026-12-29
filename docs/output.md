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
are an accepted compatibility limit by the 2026-12-29 architect decision
(F20 closed), recorded under explicit compatibility exceptions in
`docs/compatibility.md` and in F20 in `docs/FINDINGS.md`; see the Phase 1 F20
decision record in `docs/measurement.md`. Progress is cleared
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
macOS direct runs report `cpu_cycles` and `instructions` when the system
returns nonzero values. Each result contains:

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
