# hyperfart

hyperfart benchmarks commands by direct exec, or through a shell when a shell
option is selected. For each command it runs a configurable number of unrecorded
warmup runs and a fixed number of recorded runs. Each recorded run measures
wall-clock time with `CLOCK_MONOTONIC` and collects child resource usage with
`wait4`: user CPU time, system CPU time, CPU total (user plus system), and peak
resident memory. It reports mean, sample standard deviation, median, min, max,
outlier count, and a 95% confidence interval for the primary metric. The
default metric selection is wall-clock time and peak resident memory. In shell
mode it calibrates shell startup over 50 empty commands and subtracts the mean
wall, user, and system times from each recorded run, clamped at zero; memory is
not calibrated.

## Build and test

The build targets Linux with glibc on x86-64 or AArch64 and macOS on x86-64 or
arm64. It uses GNU Fortran with Fortran 2023 support, Make, and Python 3 for the
tests. The build was tested with GNU Fortran (Solus) 15.2.1 20260604 on Linux
and Homebrew GNU Fortran 16.2.0 on macOS. On macOS, install the Xcode command
line tools and a GNU Fortran compiler, for example with `brew install gcc`.

```
make build
make test
```

`make build` writes `bin/hyperfart` using `-std=f2023 -Wall -Wextra -I src`.
`make test` compiles the modules and test programs with `-fcheck=all` added and
runs the unit and integration checks; it uses the python3 standard library for
the export checks. `make clean` removes `build`, `build-test`, and `bin`.

## Usage

```
hyperfart [OPTIONS] COMMAND...
```

- `-r N`, `--runs N`, `--runs=N`: number of recorded runs; default 10; N must
  be at least 1.
- `-w N`, `--warmup N`, `--warmup=N`: unrecorded warmup runs; default 0; N must
  be non-negative.
- `-n NAME`, `--command-name NAME`, `--command-name=NAME`: name for a
  benchmark. Repeatable; the value may be empty and may contain `{name}`
  placeholders substituted from the current benchmark's parameters. With
  parameter options, one name applies to every expanded benchmark, or the
  count must equal the expanded count; other counts are usage errors (exit 2).
  Without parameter options, names apply to positional commands in order and
  later commands stay unnamed; more names than commands is a usage error
  (exit 2). The display name is the substituted name, or the substituted
  command when no name was given, followed by the unused-parameter suffix.
  Report `Command:` lines and Markdown command cells use the display name.
  CSV uses the substituted name as the first column when present, otherwise
  the substituted command; JSON keeps the substituted command line in
  `command` and adds `name` after it only when the name differs from the
  command. Runs without `--command-name` produce the same output as before.
  Name counts, positional assignment, and placeholder substitution follow
  hyperfine 2.0.0 (`src/command.rs`, commit
  `c5161524980522320c7d3425e714cc0965a869a5`).
- `-p CMD`, `--prepare CMD`, `--prepare=CMD`: shell command to run before each warmup run and
  each recorded run, never timed with the benchmark. Repeatable; the number of
  values must be 1 or equal the number of expanded benchmarks. Uses the selected
  shell in shell mode and `sh` in direct mode or `--shell=none`. A failure
  prints `hyperfart: preparation command '<substituted text>' failed: <reason>`
  on stderr and exits 1 with no report or export. Prepare commands always raise
  on failure, even with `--ignore-failure`.
- `-s CMD`, `--setup CMD`, `--setup=CMD`: shell command to run once per expanded benchmark,
  before its warmup runs and before any prepare command for that benchmark.
  Accepts one non-empty value in separate-value or `--setup=` form; repeating
  the option is a usage error (exit 2). `{name}` placeholders are
  substituted from the current benchmark's parameters. The command always runs
  through a shell: the selected shell in shell mode, or `sh` in direct mode or
  `--shell=none`. Its output is inherited and it is not timed. `--env`
  overrides for the benchmark are active. A failure prints `hyperfart: setup
  command '<substituted text>' failed: <reason>` on stderr and exits 1 with no
  report or export; `--ignore-failure` does not apply.
- `-C CMD`, `--conclude CMD`, `--conclude=CMD`: shell command to run after every warmup run and
  after every recorded run for the current expanded benchmark, outside the
  recorded timer bracket. Accepts non-empty values in separate-value or
  `--conclude=` form and is repeatable; the count must be 1 or equal the number
  of expanded benchmarks after parameter expansion, otherwise usage error
  (exit 2). Parameter substitution, the always-shell rule, inherited output,
  active `--env` overrides, and failure semantics match `--setup`; a failure
  prints `hyperfart: conclusion command '<substituted text>' failed: <reason>`
  and exits 1 with no report or export, and is not ignored by `--ignore-failure`.
- `-c CMD`, `--cleanup CMD`, `--cleanup=CMD`: shell command to run once per expanded benchmark
  after all of its recorded runs and before restoring `--env` overrides and
  before export or report output. Accepts one non-empty value in separate-value
  or `--cleanup=` form; repeat is a usage error (exit 2). Parameter
  substitution, the always-shell rule, inherited output, active `--env`
  overrides, and failure semantics match `--setup`; a failure prints `hyperfart:
  cleanup command '<substituted text>' failed: <reason>` and exits 1 with no
  report or export, and is not ignored by `--ignore-failure`.
- `--env VALUE`, `--env=VALUE`: environment overrides for the benchmark commands and their
  prepare commands. Repeatable; each value is split into words with the same
  shell-like quoting as direct commands, and each word splits at its first `=`
  into `NAME=VALUE`. `NAME` must be non-empty and match
  `[A-Za-z_][A-Za-z0-9_]*`; `VALUE` may be empty and may contain `=`.
  Duplicate names within one value keep the last assignment. Occurrences must
  be 1 or equal the number of expanded benchmark commands; one occurrence
  applies to all commands. `{name}` placeholders in values are substituted from
  the current benchmark's parameters without rescanning. Overrides are applied
  before preparing and running each command, so both the prepare command and
  the benchmark child see them; variables not overridden are inherited
  unchanged, and each overridden name is restored to its previous value or
  absence before the next command. `--env ''` and `--env=` are valid and apply
  no overrides. Invalid assignment syntax, missing values, invalid names, and
  occurrence count mismatches are usage errors (exit 2). Overrides are applied
  process-wide for the duration of each expanded benchmark and restored before
  the next.
- `-i`, `--ignore-failure`, `--ignore-failure=MODE`, `-i=MODE`: accept failing
  benchmark runs. Without a value or with `--ignore-failure=all-non-zero` (or
  `-i=all-non-zero`), all non-zero exit codes and signal terminations are
  ignored; `MODE` may also be a comma-separated list of decimal exit codes in
  0..255 (for example `--ignore-failure=1,2`) with no empty elements and no
  spaces. Under a specific-code list a signaled child still fails. The option
  may appear once; a repeated option is a usage error (exit 2), as is an
  invalid or out-of-range mode. Only the equals form carries a mode value;
  `-i` or `--ignore-failure` followed by a separate token treats that token as
  a command. Ignored failures still produce recorded measurements and appear
  in JSON with the actual `exit_code` (or `null` for a signal termination).
  Prepare commands are not affected. Spawn and wait errors always fail. After
  a command with ignored recorded failures, hyperfart prints one warning on
  stderr: `hyperfart: warning: ignored <K> failing run for command '<display
  text>'` for K = 1 and `failing runs` for other K; the warning does not change
  exit status. Without `--ignore-failure`, a non-zero child exit or signal
  remains a runtime error (exit 1).
- `--show-output`: accepted boolean compatibility flag. hyperfart inherits
  child stdout and stderr on every run already, so this flag is a no-op; see
  the divergence note under Export and Divergences. Repeating the flag is
  harmless; the equals form is rejected.
- `--metrics LIST`, `--metrics=LIST`: metrics to print in the report and to
  export to CSV and Markdown. `LIST` is a preset `default`
  (`time_wall_clock,memory_peak_resident`), `time`
  (`time_wall_clock,time_cpu,time_user,time_system`), or `all`
  (`time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident`), or a
  comma-separated list of `metric` or `metric:unit` elements. Supported metric
  names are `time_wall_clock`, `time_cpu`, `time_user`, `time_system`, and
  `memory_peak_resident`. Selection order is preserved and the first metric is
  the primary metric. Time units are `ns` (1e-9), `µs` or `us` (1e-6; ASCII
  `us` is stored and printed as `µs`), `ms` (1e-3), `s` (1), `min` (60), and
  `h` (3600). Memory units are `B` (1), `kB` (1e3), `MB` (1e6), `GB` (1e9),
  `TB` (1e12), `KiB` (1024), `MiB` (1048576), `GiB` (1073741824), and `TiB`
  (1099511627776). Units are case-sensitive and must match the metric kind:
  time units on a memory metric, memory units on a time metric, empty units,
  unknown units, presets with a unit, duplicates (including the same metric
  with different units), empty elements, unknown names, and presets combined
  with names or repeated are rejected. Missing values, empty values, invalid
  selections, and repeated `--metrics` options are usage errors (exit 2) whose
  message names the allowed metrics. The default when `--metrics` is absent is
  `default`.
  Unit suffixes affect each output as follows. CSV writes the selected unit
  symbol in the unit column and divides values by the unit scale at full
  precision; omitted suffixes use base units (`s` and `B`). The report uses the
  selected unit symbol in block headers and labels and converts values to that
  unit: time values print six decimal places regardless of unit, memory values
  print as bytes with zero decimal places for `B` and three decimal places for
  other memory units, and CI bounds are converted and printed with the same
  precision. Statistics, CI computation, and Cohen's d use raw values. Markdown
  uses the primary metric's explicit unit when given, otherwise its automatic
  unit selection; its precision remains three decimal places for `s` and one
  decimal place otherwise, and memory factor directions remain `less`/`more`.
  JSON always uses canonical seconds (`unit: "second"`) and bytes
  (`unit: "byte"`) with canonical values, regardless of unit suffix.
- `-P VAR MIN MAX`, `--parameter-scan VAR MIN MAX`: benchmark each value in
  MIN..MAX (inclusive), replacing `{VAR}` in command and prepare text. Consumes
  three separate values. Integer scan when MIN, MAX, and step (default 1) parse
  as base-10 integers; otherwise decimal scan requiring `-D`. Rejects empty
  ranges, non-positive steps, more than 100000 values, and malformed numbers.
- `-D DELTA`, `--parameter-step-size DELTA`: positive step for `-P`; requires
  `-P` and conflicts with `-L`.
- `-L VAR VALUES`, `--parameter-list VAR VALUES`: comma-separated values for
  `{VAR}`, repeatable for a Cartesian product. `\,` becomes a comma and `\\` a
  backslash; other backslash pairs keep both characters; empty tokens are
  allowed. Duplicate variable names and empty names are usage errors. Conflicts
  with `-P` and `-D`.
- `-S`, `--shell=default`: run commands through the default shell, `sh` on
  Unix, resolved through `PATH`.
- `-N`, `--shell=none`: run commands directly without a shell; this is the
  default.
- `--shell SHELL`, `--shell=SHELL`: run commands through the custom shell
  command line `SHELL`. The value is split with the same shell-like quoting as
  commands. `default` selects `sh` and `none` selects direct execution. Missing
  values, empty or whitespace-only values, and values whose first token is empty
  are usage errors (exit 2). More than one shell selector (any two of `-S`,
  `-N`, and `--shell`, including repeated copies of the same selector) is a
  usage error (exit 2).
- `--help`: print usage and exit 0.
- `--version`: print `hyperfart 0.1.0` and exit 0.
- `--export-json FILE`, `--export-json=FILE`: write a JSON export to FILE.
- `--export-csv FILE`, `--export-csv=FILE`: write a CSV export to FILE.
- `--export-markdown FILE`, `--export-markdown=FILE`: write a Markdown export to FILE.

Environment overrides, failure policies, `--show-output`, and the lifecycle
options follow hyperfine 2.0.0 semantics (commit
`c5161524980522320c7d3425e714cc0965a869a5`, `src/cli.rs`, `src/command.rs`,
`src/benchmark/mod.rs`, `src/benchmark/executor.rs`), implemented in Fortran.
hyperfart differs on child output because it inherits child stdout and stderr
on every run instead of suppressing them by default.

Lifecycle execution order for each expanded benchmark is: apply its `--env`
overrides, run `--setup` once, then for each warmup run execute prepare (if
any), the benchmark command, and `--conclude` (if any), then for each recorded
run execute prepare (if any), the timed benchmark command, and `--conclude`
(if any), then run `--cleanup` once, restore the environment, and continue to
the next expanded benchmark. Only the benchmark command itself is inside the
recorded timer bracket; prepare, setup, conclude, cleanup, and shell
calibration are untimed. Lifecycle commands always run through a shell and see
the command's parameters and `--env` overrides. They are not affected by
`--ignore-failure`. On a benchmark, prepare, setup, or conclude failure,
hyperfart exits 1 before running cleanup and writes no report or export file.
Not covered: per-lifecycle environment
option counts (the single `--env` occurrence rule applies to expanded
benchmarks and lifecycle commands), multiple setup or cleanup values, and
output suppression.

Each positional argument is one command. In direct mode hyperfart splits the
argument into argv using shell-like quoting: whitespace separates words, single
quotes are literal, double quotes group text, and backslash escapes the next
character outside single quotes. An empty quoted word produces an empty argument.
No shell is invoked. In shell mode the positional argument is passed unchanged
as a single argument to the selected shell; hyperfart does not tokenize it, so
unbalanced quotes, operators, and shell syntax reach the shell verbatim. A
whitespace-only or empty command text is a usage error (exit 2) in both modes.
Options with a single value accept either a separate value or `--option=VALUE`
for `--runs`, `--warmup`, `--prepare`, `--setup`, `--conclude`, `--cleanup`,
`--env`, `--command-name`, `--export-json`, `--export-csv`,
`--export-markdown`, `--shell`, and `--metrics`. Short options, including `-n`,
require separate values; combined short options such as `-r5` and short equals
forms such as `-r=5` are rejected. The parameter options accept only separate
values; `--parameter-scan=...`, `--parameter-step-size=...`, and
`--parameter-list=...` are rejected, as is the boolean equals form
`--show-output=...`. Empty `--prepare=`, `--setup=`, `--conclude=`,
`--cleanup=`, and export file values are rejected like their separate-value
forms; `--env=` and `--command-name=` accept empty values. Missing, duplicate,
and conflicting value behavior is unchanged from the separate-value forms.

Commands run sequentially in argument order. Each command completes its
warmup runs before its recorded runs start. A recorded run is timed from
immediately before `posix_spawnp` until `wait4` returns. The child inherits
stdin, stdout, stderr, and the environment (modified by `--env` overrides as
described above); the environment pointer is resolved with
`dlsym(RTLD_DEFAULT, "environ")` on Linux/glibc and `_NSGetEnviron()` on macOS.
A spawn failure, a non-zero
child exit, or a signal termination stops the run with a diagnostic on stderr
and exit status 1 and no report is printed for a failed run, unless the exit
is accepted by `--ignore-failure`; spawn and wait failures are never ignored.
`wait4` fills a `struct rusage` for each reaped child: `ru_utime` and
`ru_stime` are converted as `tv_sec + tv_usec * 1e-6`, `time_cpu` is
`time_user + time_system`, and `ru_maxrss` is multiplied by 1024 on Linux and
used as bytes on macOS. Resource usage accumulated by descendants that the child
waited for is included in the child's `wait4` values. On macOS,
`CLOCK_MONOTONIC` includes time spent asleep; on Linux it excludes suspend time.

Exit status is 0 on success, 1 on runtime error, and 2 on usage error.

## Direct-mode shell syntax guard

When no shell selector was given, direct mode checks each command before the
start epoch, calibration, or any benchmark run. It rejects a command whose first
token starts with a variable assignment (an ASCII letter or underscore followed
by ASCII alphanumerics or underscores and `=`) and a command containing an
unquoted standalone shell operator from `&&`, `||`, `|`, `;`, `>`, `>>`, `<`.
The first offending command in input order exits 2 with a diagnostic on stderr;
no benchmark run, calibration, export file, or report occurs. Quoted, escaped,
and attached operators such as `"&&"`, `\&\&`, and `hello>out` pass the guard.

```
hyperfart: command 'rm -rf cache/ && ./my_command' contains unquoted shell syntax ('&&')
Explicitly choose how to execute it:
  -S / --shell=default  Interpret shell syntax.
  -N / --shell=none     Run directly, passing '&&' as a literal argument.
```

```
hyperfart: cannot run 'A=1 echo hi' directly because it starts with a variable assignment
Use -S / --shell=default to run it in a shell.
```

Explicit `-N` or `--shell=none` bypasses the guard and passes the text as
literal argv, matching hyperfine 2.0.0. Shell modes execute shell syntax
normally, and `--help` and `--version` are handled before the guard. The scanner
follows hyperfine 2.0.0 (`src/shell_syntax.rs`, `src/main.rs`, commit
`c5161524980522320c7d3425e714cc0965a869a5`). hyperfine reports these guard
failures with exit 1; hyperfart uses exit 2 for usage errors.

## Parameters and preparation

Each positional command is a template when parameter options are used. A
placeholder `{name}` is substituted with the current value in one left-to-right
pass; substituted text is not rescanned. A parameter is used when `{name}`
appears literally in the original command template. Unused parameters append a
suffix ` (name = value, ...)` in definition order to the display name, the
report `Command:` line, and the Markdown command cell. The display name is the
substituted `--command-name` value when given, otherwise the substituted
command line. CSV uses the substituted command name as its first column when a
name is present, otherwise the substituted command line; JSON and CSV
`command` fields hold the substituted command line without the suffix, and
JSON emits a separate `name` field only when a name differs from the command.

Expansion order for `-L` puts positional commands in input order innermost, then
parameter lists in CLI order with the last list outermost. For the reference
test with commands `c0` = `echo {par1} {par2}` and `c1` = `printf '%s\n'
{par1} {par2}`, `-L par1 a,b -L par2 z,y` expands in order to `c0(a,z)`,
`c1(a,z)`, `c0(b,z)`, `c1(b,z)`, `c0(a,y)`, `c1(a,y)`, `c0(b,y)`, `c1(b,y)`.
For `-P`, each ascending range value iterates all positional commands in input
order. Direct-mode tokenization
and the shell-syntax guard check each expanded substituted command line in
order; shell mode passes substituted raw text to the selected shell.

A prepare command runs before each warmup run and each recorded run, not during
the timed bracket, and its placeholders are substituted from the current
benchmark's parameters. Prepare commands always run through a shell: the
selected shell in shell mode, or `sh` in direct mode or `--shell=none`.
The number of prepare values must be 1 or equal the number of expanded
benchmarks. This follows hyperfine 2.0.0 parameter and prepare semantics (commit
`c5161524980522320c7d3425e714cc0965a869a5`, `src/parameter/*`, `src/command.rs`,
`src/benchmark/mod.rs`).

## Shell mode

In shell mode each warmup run and each recorded run executes
`<shell argv...> -c <command text>`. Warmup runs use the selected shell as well.
The shell program is resolved through `PATH` by `posix_spawnp`.

Before any warmup or benchmarked run, shell mode calibrates shell startup time
with 50 runs of `<shell argv...> -c ""`, timed from immediately before
`posix_spawnp` until `wait4` returns, the same bracket used for recorded runs.
The mean of the 50 measurements gives `shell_startup` for wall time and
similarly the mean user and system CPU times. Each recorded shell-mode run
subtracts the wall mean from its measured wall time, the user mean from its
measured user time, and the system mean from its measured system time, clamping
each result at zero: `adjusted = max(0, raw - calibration_mean)`. CPU total is
then `adjusted_user + adjusted_system`, and peak resident memory is not
calibrated. Samples, the report, statistics, outlier detection, and all exports
use adjusted values. Warmup runs are not recorded and are not adjusted. A
calibration spawn failure or non-zero exit prints `hyperfart: shell calibration
failed: <reason>` on stderr and exits 1. A calibration count of 50 empty
commands, mean subtraction, and the zero clamp follow hyperfine 2.0.0 (commit
`c5161524980522320c7d3425e714cc0965a869a5`, `src/benchmark/executor.rs`).

## Export

`--export-json FILE`, `--export-csv FILE`, and `--export-markdown FILE` write
results after all commands finish successfully. `metadata.start_time` records
the session start: it is captured after option parsing and before shell
calibration or any benchmark run, and is not the time the export file is
written. Several different export options may be given together. Each option
takes a separate non-empty value; `-`, missing values, and repeated options are
usage errors. Export files are overwritten (truncated). A file open, write, or
close failure prints `hyperfart: cannot write export file "<path>"
(iostat=<n>)` on stderr and exits 1. A failing command exits 1 before any export
file is created or modified. Under `--ignore-failure`, ignored failing runs are
exported with their actual `exit_code` (or `null` for signal termination). No
export is written to standard output.

The formats follow hyperfine 2.0.0 for the five CPU and memory metrics (commit
`c5161524980522320c7d3425e714cc0965a869a5`, `src/metric.rs`,
`src/export/*`):

- JSON: `schema_version` is 2; top-level keys are `schema_version`, `metadata`,
  `primary_metric` (the first selected metric name; `time_wall_clock` under the
  default selection), and `results`. Metadata has `hyperfart_version`
  (`0.1.0`), `start_time` as a UTC RFC 3339 timestamp with seconds, and
  `platform` with `os` and `architecture` from `uname`. The `start_time`
  capture point matches hyperfine 2.0.0, which builds metadata before the
  scheduler runs (`src/export/json/metadata.rs:11-19`). JSON ignores the
  `--metrics` selection for content and always uses canonical units: every
  result has `command`, a `name` field after `command` only when a command name
  differs from the substituted command line, `measurements` with one entry per
  run in order, `parameters` when parameters are non-empty (an object with
  sorted parameter names, each `{"value": "<string>"}`), and a `summary`. Every
  measurement contains all
  five metrics in the fixed order `time_wall_clock`, `time_cpu`, `time_user`,
  `time_system`, `memory_peak_resident`, plus `exit_code` (the run's exit code,
  or `null` when the child was terminated by a signal). Time metrics have
  `{value: seconds, unit: "second"}`; `memory_peak_resident` has
  `{value: bytes, unit: "byte"}`. Every summary contains all five metrics in
  the same fixed order, each with `unit`, `count`, `mean`, `stddev`, `median`,
  `min`, and `max`. `stddev` is null when count is 1. Unit suffixes on
  `--metrics` do not change JSON units or values. The file uses two-space
  indentation, LF line endings, and a final newline.
- CSV: the header is `command`, then for each selected metric in selection
  order `<metric>_unit,<metric>_mean,<metric>_stddev,<metric>_median,<metric>_min,<metric>_max`.
  The first column is the substituted command name when `--command-name` was
  given, otherwise the substituted command line. The unit symbol is the
  selected suffix when present and otherwise `s` for time metrics and `B` for
  memory metrics; numeric fields are canonical values divided by that unit's
  scale at full precision. An omitted suffix uses base units (seconds and
  bytes). The default selection gives the header
  `command,time_wall_clock_unit,time_wall_clock_mean,time_wall_clock_stddev,time_wall_clock_median,time_wall_clock_min,time_wall_clock_max,memory_peak_resident_unit,memory_peak_resident_mean,memory_peak_resident_stddev,memory_peak_resident_median,memory_peak_resident_min,memory_peak_resident_max`,
  which matches hyperfine 2.0.0's default wall-clock plus memory header. When
  parameters are present, columns `parameter_<name>` follow in sorted name
  order. There is one row per command in input order, LF line endings, and a
  final newline. Fields are bare unless they
  contain a comma, double quote, CR, or LF; quoted fields double internal
  quotes. The stddev field is empty when count is 1.
- Markdown: only the primary metric is exported. The table header is
  `| Command | Mean <Label> [<unit>] | Change | Factor |` with divider
  `|:---|---:|---:|:---|`, where `<Label>` is `Wall Time`, `CPU Time`,
  `User Time`, `System Time`, or `Memory Peak Resident`. The command cell uses
  the display text, including the command name and unused-parameter suffix
  when present. The unit is the primary metric's explicit `:unit` suffix when
  given; otherwise the first nonzero primary mean chooses it as follows. Time
  units are `ns`, `µs`, `ms`, `s`, `min`, and `h`, using the largest unit with
  absolute mean at least its scale from `ns` upward (a zero list uses `s`).
  Memory units are binary `B`, `KiB`, `MiB`, `GiB`, and `TiB`, using the
  largest unit with absolute mean at least its scale (a zero list uses `B`).
  Values are divided by the unit scale and use three decimal places for `s`
  and one decimal place otherwise, including memory units. A command cell
  escapes `|` as `\|` and is wrapped in backticks with a delimiter one longer
  than its longest backtick run. For commands after the first, Change is
  `100 * (mean / reference_mean - 1)` as a signed one-decimal percent (`0.0%`
  when rounded to zero, `N/A` when the reference mean is 0), using the primary
  metric means. Factor is `(N.Nx faster)` or `(N.Nx slower)` for time metrics
  and `(N.Nx less)` or `(N.Nx more)` for memory metrics, only when the
  reference mean is greater than 0 and the ratio is at least 1.3 or at most
  0.7 (`∞` for an infinite ratio). The standard deviation is omitted when
  count is 1.

Compatibility profile and divergences from hyperfine exports:

- JSON metadata uses `hyperfart_version` in place of hyperfine's
  `hyperfine_version`. The five shared metrics use the same names, units,
  measurement structure, and summary fields as hyperfine 2.0.0; `primary_metric`
  is the first selected metric, matching hyperfine.
- CSV numeric fields use normalized scientific notation (for example
  `5.0462653511203825e1`) at full real64 round-trip precision, while
  hyperfine 2.0.0 emits decimal notation. The numeric values and units are
  equivalent. This formatting is a deliberate choice; CSV output does not
  provide byte-for-byte parity with hyperfine.
- Hardware counters are not implemented, so JSON omits `cpu_cycles`,
  `instructions`, `cache_references`, `cache_misses`, and `branch_misses`, and
  CSV cannot select them. The default CSV header matches hyperfine's default
  wall-clock plus memory columns because hyperfine's default selection contains
  only those two of the five supported metrics.
- `--metrics` accepts the presets `default`, `time`, and `all` or a
  comma-separated list of `metric` or `metric:unit` elements for the five
  supported names. Per-metric unit suffixes follow hyperfine 2.0.0 unit tables
  and canonical symbol rules; invalid or mismatched units, empty units, presets
  carrying units, and duplicate metrics with different units are rejected as
  usage errors (exit 2). Helpers such as `cpu_cycles` are rejected as unknown
  metrics because hardware counters are not implemented.
- There are no `--unit`, exports to stdout (`-`), AsciiDoc, or org-mode output.
  Exports are written only after all commands succeed.
- Command strings and platform strings are assumed to be UTF-8; JSON escaping
  passes bytes above 0x7F through unchanged and escapes control bytes below
  0x20.

Memory caveat: Linux `wait4` reports `ru_maxrss` in KiB and hyperfart multiplies
it by 1024 for bytes; macOS reports it in bytes. On Linux the value includes
resident memory of descendants that the child waited for. It also has an
inherited-parent floor: pages inherited from the hyperfart process at spawn
count toward the child's peak until `exec` replaces the address space, so small
commands can report a peak dominated by the parent's resident set. Memory is not
calibrated in shell mode.

## Report

Each command prints a `Command:` line followed by one block per selected metric
in selection order, with a blank line between metric blocks and between
commands. The default selection prints wall time and memory:

```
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

Each metric block heading is `<Label> [<unit>]` where `<Label>` is `Wall Time`,
`CPU Time`, `User Time`, `System Time`, or `Memory Peak Resident` and `<unit>`
is the selected unit suffix, or `s` for time metrics and `B` for memory metrics
when no suffix was given. Time values print six decimal places in seconds;
memory values print in bytes with zero decimal places. The `Command:` line uses
the display name, including a substituted `--command-name` and unused-parameter
suffix when present. Outlier count is computed per metric.
The `95% CI` line is printed for the primary metric only and uses the primary
metric's selected unit and formatting. A command after the first also prints
an effect-size line in its primary metric block. When a metric selection carries
a unit suffix, block headers, labels, and values use the selected unit symbol:
time values print six decimal places for every time unit, memory `B` values
print zero decimal places, other memory units print three decimal places, and
CI bounds are converted and printed with the same precision as values. CI and
Cohen's d are computed from raw canonical values, so units change only display
values, never statistics. A selection without unit suffixes prints the same
report as before.

```
Command: sleep 0.10
Wall Time [s]:
Mean [s]: 0.100200
Std. Dev. [s]: 0.000300
Median [s]: 0.100200
Min [s]: 0.099900
Max [s]: 0.100500
Outliers: 0
95% CI [s]: 0.099700 .. 0.100700
Effect size vs first (Cohen's d): +4.09

Memory Peak Resident [B]:
Mean [B]: 4347000
Std. Dev. [B]: 12000
Median [B]: 4347000
Min [B]: 4341000
Max [B]: 4353000
Outliers: 0
```

Statistics and outlier detection follow hyperfine 2.0.0 (commit
`c5161524980522320c7d3425e714cc0965a869a5`, `src/quantity/statistics.rs`,
`src/outlier_detection.rs`, `src/timer/unix_timer.rs`, and
`src/benchmark/measurement.rs`):

- Mean is the sum of the samples divided by n.
- Median sorts a copy and averages the two middle values when n is even.
- Standard deviation is the sample deviation with divisor n - 1, computed in
  two passes around the mean (`src/quantity/statistics.rs:104-116`).
- Outliers are points whose modified z-score `(x - median) / MAD` has absolute
  value greater than `1.4826 * 10.0`, where MAD is the median of
  `abs(x - median)` and is replaced by `epsilon(1.0_real64)` when it is zero
  (`src/outlier_detection.rs:11,26`, `src/quantity/statistics.rs:130-147`).
- Wall-clock time is monotonic elapsed seconds converted as
  `tv_sec + tv_nsec * 1e-9` (`src/timer/wall_clock_timer.rs:16-21`).
- CPU time, user time, system time, and peak resident memory come from `wait4`
  `struct rusage` values (`src/timer/unix_timer.rs`,
  `src/benchmark/measurement.rs`): `ru_utime` and `ru_stime` are converted as
  `tv_sec + tv_usec * 1e-6`, `time_cpu` is their sum, and Linux `ru_maxrss` is
  converted from KiB to bytes by multiplying by 1024; macOS `ru_maxrss` is
  already in bytes.

Statistical additions in the console report:

- `95% CI [s]:` (or the primary metric's unit) is a two-sided 95% Student t
  confidence interval on the mean, `mean +/- t_critical_95(n - 1) *
  sample_stddev / sqrt(n)`, computed from the primary metric's reported samples
  (adjusted values in shell mode). Quantiles come from a standard two-sided 95%
  Student t table for df 1 to 30 and the Cornish-Fisher expansion above 30:
  with `z = 1.959963984540054`, `t = z + (z^3 + z)/(4*df) + (5*z^5 + 16*z^3 +
  3*z)/(96*df^2)`. The interval prints `N/A` for fewer than 2 recorded runs and
  is not clamped to zero.
- `Effect size vs first (Cohen's d):` is printed for each command after the
  first in the primary metric block: `d = (mean_current - mean_first) /
  sqrt(pooled_variance)`, where `pooled_variance = ((n1 - 1)*s1^2 + (n2 -
  1)*s2^2)/(n1 + n2 - 2)` uses sample standard deviations. Positive d means the
  current command has a higher primary metric value than the first command
  (slower for time metrics, more memory for `memory_peak_resident`). The line
  prints `N/A` when either sample has fewer than 2 runs or the pooled variance
  is zero. The first command prints no effect line. This line is report-only;
  exports keep the hyperfine-compatible schema with no confidence-interval or
  effect-size fields.
- When `--runs` is below 10, hyperfart prints one warning line on stderr after
  help/version handling and the shell-syntax guard, before calibration or
  benchmarks: `hyperfart: warning: only <N> recorded run; outlier detection may
  be unreliable below 10 runs` for N = 1, with `recorded runs` for other values
  of N. The warning does not change stdout, report
  content, exports, or exit status. Help, version, usage errors, and guard
  failures do not print it. The 10-run threshold is tool policy: it matches the
  default run count and is a conservative minimum for the median/MAD outlier
  count, not a universal statistical law.
- Scoreboard comparison rule: a difference is declared only when trial ranges do
  not overlap, the median difference exceeds both spreads, and the margin above
  each spread is at least 1 µs, the minimum timing and report resolution.

## Divergences from hyperfine

- `--runs` defaults to 10. hyperfine estimates the run count automatically
  when it is not given.
- The default warmup count is 0.
- Sample standard deviation is reported as 0 when n = 1. hyperfine divides by
  n - 1 without a guard.
- The direct-mode shell-syntax guard follows hyperfine 2.0.0 for leading
  variable assignments and unquoted standalone operators. hyperfart uses its
  own diagnostic wording, exits 2 where hyperfine exits 1, and its diagnostic
  does not mention `--env` even though `--env` is implemented. Explicit `-N`
  and `--shell=none` bypass the guard, matching hyperfine.
- `--show-output` is accepted as a compatibility no-op. hyperfart inherits
  child stdout and stderr on every run, whereas hyperfine 2.0.0 suppresses
  child output by default and inherits it only with `--show-output` or
  `--output=inherit`. No output-suppression option is implemented.
- Windows `cmd.exe` shell handling is not implemented; the default shell is
  `sh` on Unix.
- `--output`, `--input`, hardware-counter metrics (CPU
  cycles, instructions, cache references, cache misses, branch misses),
  progress display, color, and signal handling are not implemented.
- `--metrics` accepts presets and supported metric names with optional unit
  suffixes. Invalid metric selections and units use exit 2 (usage error) where
  hyperfine reports an error with exit 1.
- Single-value long options accept `--option=value`; the parameter options
  `--parameter-scan=...`, `--parameter-step-size=...`, and
  `--parameter-list=...` still require separate values. Short options,
  including `-n`, require separate values. Prepare commands always run through
  a shell, with `sh` as the fallback in direct mode or `--shell=none`.
- Export support covers the five CPU and memory metrics, writes only to files,
  and has no AsciiDoc, org-mode, or parameter-related divergences beyond the
  subset described above.
- A command that begins with `-` is parsed as an option, and `--` is not
  implemented.

## License

hyperfart is dual-licensed under the MIT License or the Apache License 2.0,
at your option (SPDX: `MIT OR Apache-2.0`). This is the same dual-license
choice as hyperfine. The license texts are in [LICENSE-MIT](LICENSE-MIT) and
[LICENSE-APACHE](LICENSE-APACHE). The source repository is
https://github.com/data-warehouse-40/hyperfart.
