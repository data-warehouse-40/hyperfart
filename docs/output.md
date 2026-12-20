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

Each command prints a `Command:` line followed by one block per selected metric
in selection order, with blank lines between blocks and commands. The recorded
run count is the actual automatic or bounded count for that command; statistics,
confidence intervals, Cohen's d, outlier counts, the report, and exports all use
that count without a layout or schema change. The default selection prints wall
time and memory:

```text
Command: sleep 0.05
Wall Time [s]:
Mean [s]: 0.050123
Std. Dev. [s]: 0.000456
Median [s]: 0.050100
Min [s]: 0.049900
Max [s]: 0.050700
Outliers: 0
95% CI [s]: 0.050000 .. 0.050246

Memory Peak Resident [B]:
Mean [B]: 4345856
Std. Dev. [B]: 14482
Median [B]: 4345856
Min [B]: 4329472
Max [B]: 4349952
Outliers: 0
```

Block headings use `Wall Time`, `CPU Time`, `User Time`, `System Time`, or
`Memory Peak Resident`, followed by the selected unit symbol in brackets. With
no suffix, time uses `s` and memory uses `B`. Time values print six decimal
places in the selected unit. Memory values in `B` are rounded to whole bytes;
other memory units print three decimal places.

Counter blocks use `CPU cycles`, `Instructions`, `Cache references`,
`Cache misses`, and `Branch misses`. With no explicit counter suffix, the
report selects the largest counter unit whose scale does not exceed the
absolute mean (`B`, `M`, `k`, or `count`); zero selects `count`. Counter values
print one decimal place in the selected unit, and an explicit suffix divides by
its scale and prints its symbol. Confidence interval bounds use the primary
metric's unit and precision. Outliers are counted per metric. When a counter is
incomplete under `--metrics all`, its block is omitted. An explicit unavailable
counter fails after the first recorded run before the report is printed. The
block layout, confidence interval, Cohen's d, and outlier lines remain
hyperfart's layout; the reference table layout remains for increment 5.

The `Command:` line uses the display name, including a substituted command
name, an environment prefix when no explicit name was given, and the
unused-parameter suffix when present. The primary metric block alone has the
95% confidence interval. For commands after the first it also has the
effect-size line, for example:

```text
Effect size vs first (Cohen's d): +4.09
```

The [statistics reference](measurement.md#statistics) gives the formulas,
warnings, and cases where these lines show `N/A`. CI and effect size are
report-only and do not add fields to exports.

## Export

`--export-json FILE`, `--export-csv FILE`, and `--export-markdown FILE` accept
the long equals form, for example `--export-json=FILE`. Different export
options may be given together, but each option may appear only once. A missing
value, or `-` for stdout, is a usage error. An empty path is accepted at parse
time and fails during option handling with exit 1 and the reference create
diagnostic.

Configured export files are created and truncated in JSON, CSV, Markdown order
during option handling, after the shell-syntax guard and option validation,
before direct-mode tokenization and empty-command validation, and before
calibration and benchmark runs. A guard failure creates no export file; a
direct-mode tokenization or empty-command failure exits 1 and leaves the
configured export files created and empty.
A create failure prints `Error: Could not create export file '<path>': <system
error> (os error <n>)` and exits 1, leaving earlier created files truncated.
A write or close failure prints `Error: Failed to export results to '<path>':
<system error> (os error <n>)` and exits 1; reports for completed commands have
already been printed. In this increment the files are written once after all
commands complete. Rewriting them after each completed benchmark is deferred to
increment 3b, so a failure in a later command leaves the export files empty
rather than partially written. This differs from hyperfine's intermediate
writes; see [compatibility](compatibility.md#exports). A cleanup failure leaves
the printed report and empty export files. Ignored failures are exported with
their actual exit code; a signal termination exports `128 + signal` (for example
`137` for SIGKILL and `143` for SIGTERM). No export is written to standard
output.

`metadata.start_time` records the session start, captured after option parsing
and the shell-syntax guard and before shell calibration or any benchmark run;
it is not the export write time. The formats follow hyperfine 2.0.0 for the ten
metrics and counter fields (commit
`c5161524980522320c7d3425e714cc0965a869a5`, `src/metric.rs`, `src/export/*`),
with the divergences recorded in [compatibility](compatibility.md):
`hyperfart_version` metadata identity, JSON summary ordering, numeric export
notation, and Markdown metric labels remain for later increments. The
start-time capture point matches hyperfine 2.0.0, which builds metadata before
the scheduler runs (`src/export/json/metadata.rs:11-19`).

### JSON

`schema_version` is 2. The top-level keys are `schema_version`, `metadata`,
`primary_metric`, and `results`. `primary_metric` is the first selected metric
name (`time_wall_clock` by default). Metadata contains `hyperfart_version`
(`0.1.0`), `start_time` as a UTC RFC 3339 timestamp with seconds, and `platform`
with `os` and `architecture` from `uname`.

JSON includes all collected metrics regardless of `--metrics` selection. Direct
Linux runs collect the five time and memory metrics plus the five hardware
counters when hardware permissions allow; shell runs collect the five time and
memory metrics; macOS direct runs report `cpu_cycles` and `instructions` when
the system returns nonzero values. Each result contains:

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
  literal, not scientific notation, and an absent counter is omitted for that
  run.
- `parameters` when non-empty, an object with sorted parameter names and
  `{"value": "<string>"}` for each.
- `environment` when non-empty, an object of substituted `--env` assignments
  sorted by name. It is omitted when there are no overrides and appears after
  `parameters` (when present) and before `summary`.
- `summary`, containing the five base metrics in the same order followed by
  each counter that is present in every recorded run. Base metric entries have
  `unit`, `count`, `mean`, `stddev`, `median`, `min`, and `max`. Counter summary
  entries omit `unit` and have `count`, `mean`, `stddev`, `median`, `min`, and
  `max`. `count` is the command's actual recorded run count, and `stddev` is
  null when count is 1. Summary ordering remains hyperfart's
  measurement order rather than hyperfine's alphabetical key order, and
  summary statistics keep the existing scientific notation until increment 3b.

The file uses two-space indentation, LF line endings, and a final newline.

### CSV

The header begins with `command`, followed for each selected metric in selection
order by `<metric>_unit,<metric>_mean,<metric>_stddev,<metric>_median,<metric>_min,<metric>_max`.
The first column is the base display name: the substituted explicit name when
one was given (with no environment prefix), otherwise the substituted
environment-prefixed command line when `--env` overrides exist, or the
substituted command line. It never includes the unused-parameter suffix. A unit
suffix selects the symbol and divides numeric values by its scale at full
real64 round-trip precision; without a suffix the units are `s` for time, `B`
for memory, and `count` for counters. A selected metric that is unavailable in
every result (`--metrics all` with skipped counters) is omitted from the
header and rows. A metric available in at least one result stays in the header;
a command missing that metric keeps its unit field and emits empty statistic
fields. CSV counter columns follow the same `_unit` through `_max` layout in
selection order.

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

### Markdown

Only the primary metric is exported. The table header is
`| Command | Mean <Label> [<unit>] | Change | Factor |` with divider
`|:---|---:|---:|:---|`. Labels match the console report. The command cell uses
the display name, including the environment prefix when present and the
unused-parameter suffix when present. It escapes `|` as `\|` and uses a
backtick delimiter one longer than the longest backtick run in the command.

An explicit primary-metric unit is used when given. Otherwise the first nonzero
primary mean selects the largest unit whose scale does not exceed its absolute
value: `ns`, `µs`, `ms`, `s`, `min`, or `h` for time; `B`, `KiB`, `MiB`, `GiB`,
or `TiB` for memory; `count`, `k`, `M`, or `B` for counters. Values below the
smallest scale use `ns`, `B`, or `count`; a zero list uses `s`, `B`, or
`count`, respectively. Values are divided by the unit scale and print three
decimal places for `s`, one decimal place otherwise. Standard deviation is
omitted when count is 1. Counter labels use the counter labels listed above.
If the primary metric is unavailable in a result, the reference Markdown
export fails with `Metric '<name>' is unavailable for '<name>'`; CLI execution
rejects explicit unavailable counters after collection and `--metrics all`
uses wall time as primary, so this path is not reached through normal CLI use.

For commands after the first, Change is `100 * (mean / reference_mean - 1)` as
a signed one-decimal percent, `0.0%` when rounded to zero, or `N/A` when the
reference mean is zero. Factor is `(N.Nx faster)` or `(N.Nx slower)` for time,
and `(N.Nx less)` or `(N.Nx more)` for memory and counters, only when the
reference mean is positive and the ratio is at least 1.3 or at most 0.7. An
infinite ratio uses `∞`.
