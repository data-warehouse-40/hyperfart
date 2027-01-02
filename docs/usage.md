# Usage

```text
hyperfart [OPTIONS] <command>...
```

Each positional argument is one command. Commands run sequentially in expanded
order; each command completes its warmup runs before its recorded runs. `--`
ends option parsing, so commands beginning with `-` can follow it.

CLI parsing follows hyperfine 2.0.0 (commit
`c5161524980522320c7d3425e714cc0965a869a5`) for all accepted options. Parse,
syntax, missing-value, repeated-option, and conflict errors exit 2 with an
`error:` diagnostic and a usage line. Post-parse validation, shell parsing,
parameter, environment, metrics, export-path, guard, and runtime errors exit 1
with an `Error:` diagnostic. When the effective style enables output colors,
that prefix is red (`\x1b[31mError:\x1b[0m`); the reference's pre-style
`EmptyRunsRange` and `UnknownOutputPolicy` errors keep the plain `Error:`
prefix, and exit-2 parse errors keep the plain lowercase `error:` block.
Diagnostics use `hyperfart` as the program name. `--style` parses and selects
the console output style as described under Options. The machine-readable
schemas, exit-code shapes, and verified agent-facing examples are collected in
[output for agents](output.md#for-agents).

## Options

- `-w N`, `--warmup N`, `--warmup=N`, `-wN`, `-w=N`: unrecorded warmup runs,
  default 0; N must be non-negative. Repeating the option is a parse error.
- `-m N`, `--min-runs N`, `--min-runs=N`, `-mN`, `-m=N`: minimum recorded runs,
  default 10; N must be at least 1. Repeating the option is a parse error.
- `-M N`, `--max-runs N`, `--max-runs=N`, `-MN`, `-M=N`: maximum recorded runs,
  default unbounded; N must be at least 1. Repeating the option is a parse
  error. `-M X` alone lowers the default minimum to `min(10, X)`.
- `-r N`, `--runs N`, `--runs=N`, `-rN`, `-r=N`: perform exactly N recorded
  runs; N must be at least 1. `-r` conflicts with `-m` and `-M` at parse time
  with exit 2 and the reference conflict wording; `-r N` sets the minimum and
  maximum both to N. Repeating the option is a parse error. Without `-r`,
  hyperfart selects the recorded run count automatically with the bounds below.
  No low-run warning is printed for explicit, automatic, or bounded
  selections.
- Run bounds: `-m M` alone keeps the maximum unbounded; `-m M` and `-M X` are
  accepted when `min <= max`; `min > max` exits 1 after parsing with `Error:
  Conflicting requirements for the number of runs (empty range, min is larger
  than max)`. With no `-r`, `-m`, or `-M`, the minimum is 10 and the maximum is
  unbounded. Warmup runs are excluded from recorded counts and from automatic
  selection.
- Automatic selection follows hyperfine 2.0.0 (`src/benchmark/mod.rs` at the
  pinned commit). After warmups, hyperfart runs the initial recorded run at
  iteration `0`, with its preparation and conclusion, and records it as
  measurement 0. It measures the preparation and conclusion wall times as
  `wall + executor overhead` and computes
  `floor(min_benchmarking_time / (initial_wall + executor_overhead +
  preparation_overhead + conclusion_overhead))`. For shell mode the calibrated
  shell startup time is the executor overhead and preparation/conclusion wall
  times keep the shell adjustment; for direct mode executor overhead is zero;
  for debug mode a custom `--shell sleep <seconds>` value is the executor
  overhead. The count is `clamp(max(ratio, min), max)` and the remaining
  `count - 1` recorded runs use iterations `1..count-1`. A ratio that is
  negative, NaN, or infinite uses the reference float-to-integer saturation
  behavior; use `-M` with edge `--min-benchmarking-time` values to keep runs
  bounded. The selected count applies to statistics, confidence intervals,
  Cohen's d, outliers, the report, and all exports.
- Hidden `--min-benchmarking-time <seconds>`, `--min-benchmarking-time=<seconds>`:
  minimum benchmarking time in seconds, default 3.0. The option is hidden from
  help. Accepts separate and equals forms; missing or repeated values exit 2
  with the reference diagnostics. The value is parsed as a floating-point
  literal with the reference `Error: Could not read numeric floating point
  argument to '--min-benchmarking-time': <reason>` (exit 1); empty input uses
  `cannot parse float from empty string` and malformed input uses
  `invalid float literal`. Negative values, zero, NaN, and infinity are
  accepted as parsed, with no additional validation, and follow the formula's
  float-to-integer behavior: negative and NaN become zero and infinity
  saturates before min/max clamping.
- Hidden `--debug-mode`: boolean mock-executor flag, hidden from help and
  rejected with exit 2 when given a value or repeated. It conflicts with `-S`
  and `-N` as parse errors (exit 2) with the reference conflict wording, and
  does not conflict with a custom `--shell`. In debug mode every benchmark and
  lifecycle command must be of the form `sleep <seconds>` (the reference trims
  repeated leading `sleep ` prefixes and parses the remainder as a float). No
  child process is launched, no calibration runs or child input/output files
  are opened, and no hardware counters are collected. Each mock measurement has
  wall time equal to the parsed `<seconds>`, CPU/user/system times 0, peak
  memory 0 bytes present, exit code 0, and no counter fields. Output file
  policies do not create or truncate child output files; configured export
  files are still created and truncated during option handling. Pre-run metric
  availability checks are skipped as in the reference mock executor, while the
  post-collection explicit-counter check still fails with `Metric '<name>' is
  unavailable for '<command>'. Check platform support and hardware-counter
  permissions.` `--metrics all` treats debug with a custom `--shell` as
  shell-enabled (five base metrics) and debug without `--shell` as direct (ten
  metrics on Linux), then omits counters absent from all results. Invalid
  non-`sleep` commands or invalid custom `--shell` overhead strings exit 1 with
  an `Error: Invalid --debug-mode ...` diagnostic; the reference panics with
  exit 101 on those invalid inputs.
- `-n NAME`, `--command-name NAME`, `--command-name=NAME`, `-nNAME`,
  `-n=NAME`: repeatable benchmark name. NAME may be empty and may contain
  parameter placeholders. With parameter options, one name applies to every
  expanded benchmark, or the name count must equal the expanded count. Without
  parameter options, names apply to positional commands in order; later
  commands remain unnamed. More names than commands or an invalid expanded
  count exits 1. With a name, the base display name is the substituted name and
  has no environment prefix. Without a name, the base display name is the
  substituted command line, prefixed by the substituted `--env` assignments as
  `NAME=<shell-quoted value>` in `--env` order when any exist. The console
  report and AsciiDoc, Markdown, and org-mode exports append any
  unused-parameter suffix to the base name. See [output](output.md) for how
  names appear in each format.
- `-p CMD`, `--prepare CMD`, `--prepare=CMD`, `-pCMD`, `-p=CMD`: run a shell
  command before each warmup and recorded run, outside the timer bracket.
  Repeatable; supply one value or one per expanded benchmark. Failure stops with
  exit 1 and the reference `The preparation command failed: ...` diagnostic,
  without a report; configured export files remain empty for a failure on the
  first benchmark, or hold the completed results of earlier benchmarks.
- `-s CMD`, `--setup CMD`, `--setup=CMD`, `-sCMD`, `-s=CMD`: run one shell
  command once per expanded benchmark, before warmup and prepare.
  Repeating the option is a parse error. Failure exits 1 with the reference
  `The setup command failed: ...` diagnostic, without a report; configured
  export files remain empty for a failure on the first benchmark, or hold the
  completed results of earlier benchmarks.
- `-C CMD`, `--conclude CMD`, `--conclude=CMD`, `-CCMD`, `-C=CMD`: run a shell
  command after each warmup and recorded run, outside the timer bracket.
  Repeatable; supply one value or one per expanded benchmark. Failure exits 1
  with the reference `The conclusion command failed: ...` diagnostic, without a
  report; configured export files remain empty for a failure on the first
  benchmark, or hold the completed results of earlier benchmarks.
- `-c CMD`, `--cleanup CMD`, `--cleanup=CMD`, `-cCMD`, `-c=CMD`: run one shell
  command once per expanded benchmark after recorded runs and before restoring
  the environment. Repeating the option is a parse error. The command's report
  is printed after its recorded runs and before cleanup. Failure exits 1 with
  the reference `The cleanup command failed: ...` diagnostic, leaving the
  printed report and the export files with the results of earlier completed
  benchmarks (or empty files from option handling when the first benchmark's
  cleanup fails).
- `--env VALUE`, `--env=VALUE`: repeatable environment overrides. Each value is
  split into words using direct-command quoting; each word splits at its first
  `=` into `NAME=VALUE`. NAME must match `[A-Za-z_][A-Za-z0-9_]*`; VALUE may be
  empty and contain `=`. Duplicate names within one value keep the last
  assignment. Supply one occurrence for all expanded benchmarks or one per
  expanded benchmark. Parameter placeholders in values are substituted without
  rescanning; a placeholder in any raw `--env` value marks that parameter as
  used for the unused-parameter suffix. Substituted assignments prefix the
  display name when no explicit `--command-name` is given, with values quoted
  using the reference shell-quoting rules (`''` for empty values, single
  quotes around values containing spaces or shell-special characters, and
  embedded single quotes written as `'\''`). `--env ''` and `--env=` apply no
  overrides. Missing values exit 2; invalid assignments, invalid names, and
  count mismatches exit 1 with the reference diagnostics.
- `-i`, `--ignore-failure`, `--ignore-failure=MODE`, `-i=MODE`: accept failing
  benchmark runs. With no value, with an empty value (`--ignore-failure=`,
  `-i=`), or with `all-non-zero`, non-zero exit codes and signal terminations
  are ignored. MODE may instead be a comma-separated list of decimal integers;
  whitespace around each code is trimmed, and codes outside 0..255 are parsed
  as 32-bit signed integers. Signals count as their shell-style code
  `128 + signal`, so a listed specific code such as `137` accepts SIGKILL. The
  option may appear once; repeats are parse errors. Only the equals form carries
  a mode; a separate token after `-i` is treated as a command. Invalid modes
  exit 1 with `Could not read numeric integer argument to '--ignore-failure':
  <reason>`. Spawn and wait errors and lifecycle command failures are never
  ignored. Ignored recorded failures remain in measurements. When a command has
  at least one ignored recorded failure, hyperfart prints
  `  Warning: Ignoring non-zero exit code.` once per command on stderr after
  the report and before cleanup; ignored warmup failures alone do not produce
  this warning. JSON records the actual exit code, or `128 + signal` for a
  signal. The warning does not change the exit status.
- `--show-output`: inherit child stdout and stderr instead of suppressing them.
  It sets the output policy to `inherit` for all commands. Repeating the flag
  is a parse error; the equals form is rejected. It conflicts with `--output`
  and `--style` in either order, and the conflict is a parse error with exit 2
  and the reference `cannot be used with` wording.
- `--style TYPE`, `--style=TYPE`: console output style. TYPE is one of `auto`,
  `basic`, `full`, `nocolor`, `color`, or `none`; the default is `auto`.
  Missing or empty values and invalid values exit 2 with
  `error: invalid value '<value>' for '--style <TYPE>'` or
  `error: a value is required for '--style <TYPE>' but none was supplied`,
  followed by `  [possible values: auto, basic, full, nocolor, color, none]`
  and no usage line. Repeating the option exits 2 with the reference repeated
  argument wording and a usage line. `--style` conflicts with `--show-output`
  in either order at parse time with exit 2; `--output inherit` is accepted
  with `--style`. Explicit `basic`, `full`, `nocolor`, `color`, and `none`
  values apply regardless of terminal detection: `basic` and `nocolor` print a
  plain report, `full` and `color` emit ANSI colors even when stdout is not a
  TTY, and `none` suppresses the console report on stdout while warnings
  remain on stderr and stdout exports still emit. `auto` and an unset `--style`
  resolve to `basic` when stdout is not a TTY or any command output policy is
  `inherit` (including `--output inherit`); otherwise they resolve to `nocolor`
  when `TERM` is absent, `unknown`, or `dumb`, or `NO_COLOR` is set to a
  non-empty value; otherwise they resolve to `full`. On a TTY narrower than
  110 columns when the terminal width is available, the report uses the compact
  layout in [output](output.md#report). A line containing one space precedes
  each warning block; warning lines start with two spaces and `Warning: `, and
  `Warning` is yellow when the effective style enables warning colors
  (`full`/`color` enable them, `basic`/`nocolor` disable them, and `none`
  honors `CLICOLOR`, `CLICOLOR_FORCE`, `NO_COLOR`, and TTY state). The same
  rule colors the `Error:` prefix on post-parse validation and runtime
  failures; pre-style `EmptyRunsRange` and `UnknownOutputPolicy` errors remain
  plain. Interactive
  progress is drawn on stderr when the effective style is `full` or `nocolor`
  and stderr is a TTY; `basic`, `color`, `none`, and non-TTY stderr show no
  progress, while explicit `full` or `nocolor` still shows progress when
  stdout is not a TTY. Progress uses the reference templates, braille spinner
  ticks, bar width, colors, ETA and elapsed format, phase messages, terminal
  width wrapping, and clearing behavior. The terminal width is queried for
  each draw, so a mid-run terminal resize changes subsequent frames and each
  clear uses the row count of the previous frame at its drawn width. Display
  width strips ANSI escape sequences and uses the Unicode display-width core
  for East Asian wide and fullwidth characters, combining marks, and wide
  emoji ZWJ clusters, matching reference clear-row counts for the documented
  40-column cases. Residual unported Unicode sequence rules are an accepted
  compatibility limit recorded under [explicit compatibility
  exceptions](compatibility.md#explicit-compatibility-exceptions); the
  display-width notes are in [output](output.md#styles-colors-and-compact-layout).
- `--output WHERE`, `--output=WHERE`: child output policy. `null` redirects
  stdout and stderr to `/dev/null` (the default), `pipe` feeds stdout through a
  pipe that hyperfart drains and discards while stderr goes to `/dev/null`,
  `inherit` leaves stdout and stderr inherited, and a file path with more than
  one path component (`./foo`, `dir/foo`, `/tmp/foo`) writes stdout to that
  file while stderr goes to `/dev/null`. The file is opened and truncated
  separately for each child launch, so every launch replaces the previous
  content. A single-component path such as `foo` exits 1 with
  `Unknown output policy 'foo'. Use './foo' to output to a file named 'foo'.`
  The option is repeatable per command: one value applies to all commands, or
  N values must equal the expanded command count; a mismatch exits 1 with the
  reference count diagnostic. The policy applies to benchmark, warmup, setup,
  prepare, conclude, and cleanup launches. Shell calibration always uses
  `null` output. A file-open failure at launch exits 1 with the raw system
  error (`Error: No such file or directory (os error 2)`) for benchmark and
  warmup launches. Setup, prepare, conclude, and cleanup launches wrap it as
  `Error: The <kind> command failed: <system error> (os error <n>) Append ' || true' to the command if this failure can be ignored.`,
  where `<kind>` is `setup`, `preparation`, `conclusion`, or `cleanup`.
- `--input WHERE`, `--input=WHERE`: child input source. `null` reads from
  `/dev/null` (the default); any other value must name an existing path and is
  opened for each child launch so every run reads from the start. A missing
  path exits 1 with
  `The file '<path>' specified as '--input' does not exist`. Missing values
  exit 2; repeating `--input` exits 2 with the reference repeated-argument
  wording. Parent descriptors are closed after each spawn.
- `--metrics LIST`, `--metrics=LIST`: select metrics for the report, CSV, and
  markup exports (AsciiDoc, Markdown, and org-mode). Presets are `default`
  (wall clock and memory), `time` (wall clock, CPU, user, system), and `all`
  (available metrics for the selected execution mode and platform). Otherwise
  supply a comma-separated list of `metric` or `metric:unit` elements. The
  metric names are `time_wall_clock`, `time_cpu`, `time_user`, `time_system`,
  `memory_peak_resident`, `cpu_cycles`, `instructions`, `cache_references`,
  `cache_misses`, and `branch_misses`.
  Order is preserved and the first metric is primary. Units are listed in
  [output](output.md#units); time units apply to time metrics, memory units to
  memory, and `count`, `k`, `M`, `B` to counters, with cross-kind units
  rejected. Unknown names, duplicate metrics, invalid or mismatched units,
  presets with units or combined with other selections, and empty values exit 1
  with the reference `Unknown metric`/`Unit ...`/`Metric ... was selected more
  than once` diagnostics. A missing value or repeated `--metrics` exits 2.

  Hardware counters are collected only for recorded direct-mode benchmark runs
  on Linux x86_64/AArch64, the supported platform. macOS support code is
  retained, macOS is unsupported and not built in required CI, and macOS
  behavior is measured by the committed attempt 2 report
  `bench/differential-macos-arm64.json` (333 probes: 228 match, 92 diverge, 7
  unavailable, 6 nondeterministic; the 5 Linux-only probes are unavailable on
  macOS, the cache and branch counters are unavailable on macOS, and the 6
  nondeterministic probes are accepted as a single-run timing-variance limit
  under the attempt 2 host conditions). Counters are not collected for warmup
  runs, lifecycle commands, shell calibration, or shell-mode benchmarks. Before
  any guard, export, or calibration action, explicit counter selections are
  rejected with exit 1 when unavailable:
  `Metric '<name>' is unavailable when a shell is enabled` with a shell,
  `Metric '<name>' is unavailable on this platform` on an unsupported platform,
  and `Metric '<name>' is unavailable on macOS` for the three cache and branch
  counters on macOS. The macOS `cpu_cycles` and `instructions` probes match in
  that report; the retained macOS code is not built in required CI.

  `--metrics all` filters by platform and execution mode and sets the
  skip-unavailable behavior: direct Linux selects all ten metrics, shell mode
  selects the five time and memory metrics, and direct macOS selects the five
  time and memory metrics plus `cpu_cycles` and `instructions`. Hidden
  `--debug-mode` with a custom `--shell` uses shell-enabled filtering; debug
  without `--shell` uses direct filtering, and absent counters are omitted
  after mock measurements. Linux direct runs attempt all five counters for
  every recorded run, including the initial and auto-selected recorded runs,
  even when the selected metrics are only time and memory, because JSON
  includes all collected metrics. If hardware permissions or hardware support
  prevent a counter from being collected, an explicit selection exits 1
  immediately after the first recorded run with `Metric '<name>' is unavailable
  for '<command line>'. Check platform support and hardware-counter
  permissions.` Under `--metrics all`, the unavailable metric is marked
  incomplete and omitted from the report, from CSV columns when unavailable
  across all results, from primary selection in the AsciiDoc, Markdown, and
  org-mode exports (wall clock remains the primary metric), and from JSON
  measurements and summary entries where the reference omits it.
  Permission-denied collection is probed on Linux under a seccomp BPF filter
  that returns EACCES for `perf_event_open`; kernel-side capability, cgroup,
  and paranoid checks are not exercised.
- `-P VAR MIN MAX`, `--parameter-scan VAR MIN MAX`: scan the inclusive range,
  replacing `{VAR}` in command and lifecycle text. Parameter options take
  separate values; attached or equals forms produce the reference clap
  multi-value error with exit 2. Integer scan applies when MIN, MAX, and step
  (default 1) parse as base-10 integers; otherwise a decimal scan requires `-D`.
  VAR may be empty, in which case unused-value display uses the `( = value)`
  suffix. Empty ranges, non-positive steps, more than 100000 values, malformed
  numbers, and numeric range errors exit 1 with the reference diagnostics.
  Scan output values preserve the input decimal scale. Only one scan is allowed;
  conflicts and `-D` without `-P` are parse errors with exit 2. A decimal scan
  without `-D` exits 1 with the reference step-size diagnostic.
- `-D DELTA`, `--parameter-step-size DELTA`, `--parameter-step-size=DELTA`,
  `-DDELTA`, `-D=DELTA`: positive scan step; requires `-P`, conflicts with `-L`,
  and may appear once. Empty, malformed, zero, and negative steps given as an
  attached or equals value (for example `-D=-1` or `-D-1`) exit 1 with the
  reference parameter diagnostics; a separate negative token such as `-D -1`
  is a parse error with exit 2 because the leading `-` starts an option.
- `-L VAR VALUES`, `--parameter-list VAR VALUES`: comma-separated values for
  `{VAR}`; repeat for a Cartesian product. `\,` becomes a comma, `\\` becomes
  a backslash, and other backslash pairs keep both characters. Empty tokens and
  empty variable names are accepted. Repeating a non-empty or empty variable
  name exits 1 with `Error: Duplicate parameter names: <names>`. Conflicts with
  `-P` and `-D` are parse errors with exit 2.
- `-S`, `--shell=default`: run through `sh` resolved via `PATH`.
- `-N`, `--shell=none`: run directly without a shell; this is the default.
- `--shell SHELL`, `--shell=SHELL`: use a custom shell command line, split with
  the same quoting as direct commands. `default` selects `sh`, and `none`
  selects direct execution. Repeating `--shell` is accepted and the last value
  wins. Empty, whitespace-only, empty first token, and unterminated values exit
  1 with the reference `--shell` diagnostics. `-S`/`-N` combined with each other
  or `--shell`, or repeated `-S`/`-N`, are parse errors with exit 2.
- `-h`, `--help`: print help and exit 0. The help uses hyperfart identity and
  lists the accepted options, including `--style <TYPE>` between
  `--ignore-failure` and `--export-asciidoc` and all five export options. The
  possible values list is omitted from help, and hidden
  `--min-benchmarking-time` and `--debug-mode` remain omitted.
- `-V`, `--version`: print `hyperfart 0.1.0` and exit 0.
- `--export-asciidoc FILE`, `--export-asciidoc=FILE`: write an AsciiDoc table
  to FILE.
- `--export-json FILE`, `--export-json=FILE`: write JSON to FILE.
- `--export-csv FILE`, `--export-csv=FILE`: write CSV to FILE.
- `--export-markdown FILE`, `--export-markdown=FILE`: write a Markdown table
  to FILE.
- `--export-orgmode FILE`, `--export-orgmode=FILE`: write an Emacs org-mode
  table to FILE.
  All five export options accept an empty path at parse time; an empty path
  fails before benchmarking with exit 1 and the reference create diagnostic.
  A target of `-` writes to standard output for every export format and does
  not create a file named `-`. Repeating an export option is a parse error, and
  a missing value exits 2. Configured file targets are created and truncated in
  AsciiDoc, JSON, CSV, Markdown, org-mode order during option handling after the
  shell-syntax guard and option validation, before direct-mode tokenization and
  empty-command validation, calibration, and benchmark runs; a guard failure
  creates no file, while a direct-mode tokenization or empty-command failure
  exits 1 after creating the configured files empty. After each completed
  benchmark, hyperfart truncates and rewrites every configured file exporter
  with the results accumulated so far. A failed command does not write for that
  command, so a later failure leaves the completed results of earlier
  benchmarks in the files, while a failure before the first benchmark leaves
  empty files and a cleanup failure on the first benchmark leaves the files
  from option handling. Standard-output exporters emit only after the final
  benchmark completes, in the same AsciiDoc, JSON, CSV, Markdown, org-mode
  order, and emit nothing if any command fails. See
  [export behavior](output.md#export) for formats, placement, and failures.
- Removed `--reference` option: recognized only to return the reference removal
  guidance as a parse error with exit 2.

Single-value long options accept either separate values or the long equals
form. Single-value short options accept attached values and short equals forms,
with a leading `=` stripped (`-r1`, `-r=1`, `-w0`, `-nfoo`, `-n=foo`,
`-ptrue`). Parameter-scan and parameter-list take separate values; attached or
equals forms produce the reference multi-value error. `-i=MODE` accepts an
empty or code-list mode, and a separate token after `-i` is a command.
`--show-output=...` is rejected. Repeated single-value options are parse errors,
except repeated `--shell`, which uses the last value. `--prepare`, `--conclude`,
`--env`, `--command-name`, and `-L` are repeatable.

## Execution modes

In direct mode hyperfart splits each command into argv: whitespace separates
words, single quotes preserve enclosed text literally, double quotes group text,
and backslash escapes the next character outside single quotes. An empty quoted
word produces an empty argument. No shell is invoked. In shell mode the command
text is passed unchanged to `<shell argv...> -c <command text>`, including
unbalanced quotes, operators, and shell syntax.

An empty command argument (`''`) is a parse error with exit 2. A whitespace-only
command is accepted at parse time: direct mode fails at runtime with exit 1 and
`Error: Can not execute empty command`; shell mode passes the whitespace text to
the shell. An unterminated direct quote fails before benchmarking with exit 1
and `Error: Failed to parse command '<text>': missing closing quote`. Both
direct-mode validation failures occur after export file creation, so configured
export files exist and are empty. Shell mode passes unbalanced quotes to the
shell.

Benchmark, warmup, prepare, setup, conclude, and cleanup children use the
command's input and output policies. `--input null` gives the child
`/dev/null`; `--input FILE` reopens the file per launch. `--output null`
suppresses stdout and stderr; `--output inherit` inherits both; `--output pipe`
captures stdout in a pipe drained before `wait4` and sends stderr to
`/dev/null`; `--output FILE` opens and truncates the file per launch for stdout
and sends stderr to `/dev/null`. The defaults are `--input null` and
`--output null`; `--show-output` selects `inherit`. Shell calibration uses
`null` output even when commands inherit output, uses the configured input
policy, and still receives the randomized offset below. Children inherit the
environment, subject to `--env` overrides, the per-run `HYPERFINE_ITERATION`
value, and the per-launch randomized offset described below. The environment
pointer is resolved with `dlsym(RTLD_DEFAULT, "environ")` on Linux/glibc and
`_NSGetEnviron()` on macOS.
See [measurement](measurement.md) for the timer bracket and shell calibration.
Hardware counters are collected only around recorded direct-mode benchmark
launches, including the initial run and every auto-selected recorded run:
warmup runs, prepare, setup, conclude, cleanup, shell calibration, shell-mode
benchmarks, and debug-mode mock runs do not collect counters. Linux uses
`perf_event_open` with five hardware events grouped under one leader and read
raw 64-bit counts after `wait4`; macOS uses `waitid` with `WNOWAIT` and
`proc_pid_rusage` before `wait4`, reports only nonzero cycle and instruction
counts, and links the system `libproc` library.

### Direct-mode shell syntax guard

When no shell selector was given, direct mode checks each expanded command
before the start epoch, calibration, or any benchmark run. It rejects a first
token starting with a variable assignment (an ASCII letter or underscore,
followed by ASCII alphanumerics or underscores and `=`) and unquoted standalone
operators `&&`, `||`, `|`, `;`, `>`, `>>`, and `<`. The first offending command
exits 1 with a reference diagnostic; no run, calibration, export, or report
occurs. Quoted, escaped, and attached operators such as `"&&"`, `\&\&`, and
`hello>out` pass the guard.

```text
Error: Command 'rm -rf cache/ && ./my_command' contains unquoted shell syntax ('&&').
Explicitly choose how to execute it:
  -S / --shell=default  Interpret shell syntax.
  -N / --shell=none     Run directly, passing '&&' as a literal argument.
```

```text
Error: Cannot run 'A=1 echo hi' directly because it starts with a variable assignment.
Use the --env option to set environment variables, for example:

  hyperfart --env 'OMP_NUM_THREADS=8 CFLAGS="-O3 -march=native"' 'my_command'

Alternatively, use -S / --shell=default to run the command in a shell.
```

Explicit `-N` or `--shell=none` bypasses the guard and passes the text as
literal argv. Shell modes execute shell syntax normally. Help and version are
handled before the guard. The scanner follows hyperfine 2.0.0
(`src/shell_syntax.rs`, `src/main.rs`, commit
`c5161524980522320c7d3425e714cc0965a869a5`); the exit status and wording match
the reference with `hyperfart` as the program name.

## Lifecycle and environment

For each expanded benchmark, hyperfart applies its `--env` overrides, runs
setup once, then runs prepare, benchmark, and conclude for each warmup and
recorded run. It then runs cleanup once and restores the environment before the
next benchmark. Absent lifecycle commands are skipped. The timer brackets the
benchmark execution routine; setup, prepare, conclude, cleanup, and shell
calibration are outside recorded runs. The
[measurement reference](measurement.md#timing) describes the bracket.

Lifecycle commands use the selected shell in shell mode, or `sh` in direct
mode. Empty lifecycle values are accepted and run as an empty shell command.
Lifecycle commands follow the command's output policy and the configured input
policy, see parameter substitutions and the benchmark's `--env` overrides, and
are not affected by `--ignore-failure`. Each command's report is printed after
its recorded runs and before its cleanup command, with confidence intervals and
Cohen's d computed when that command completes. A setup, prepare, conclude, or
benchmark failure exits 1 before that command's report; configured export files
already exist from option handling and contain the completed results of earlier
benchmarks, or are empty when the failure occurs on the first benchmark. A
cleanup failure exits 1 leaving the printed report and the export files with
the results of earlier completed benchmarks, or empty on the first benchmark.
A later command failure leaves earlier commands' reports printed and their
results exported. `--setup` and `--cleanup` accept one value each, and
`--env` follows the per-benchmark count rule above.
Failure diagnostics include the lifecycle kind, substituted command, exit
status or signal cause, and the reference hint including `Append ' || true' to
the command if this failure can be ignored.`

Overrides are process-wide for the duration of each expanded benchmark.
Variables not overridden are inherited unchanged except for
`HYPERFINE_ITERATION` during runs. Before the next benchmark, each overridden
name is restored to its previous value or absence.

For each expanded benchmark, warmup runs set `HYPERFINE_ITERATION` to
`warmup-0`, `warmup-1`, and so on. Recorded runs set it to `0`, `1`, and so on.
The prepare command, benchmark child, and conclude command for a run receive the
same value. This per-run value overrides both an inherited value and an `--env`
assignment. Setup and cleanup see the inherited value or the benchmark's
`--env` assignment, including an absent or empty value. Numbering restarts for
each expanded benchmark. These phase values follow hyperfine 2.0.0 at commit
`c5161524980522320c7d3425e714cc0965a869a5`,
[`src/benchmark/executor.rs`](https://github.com/sharkdp/hyperfine/blob/c5161524980522320c7d3425e714cc0965a869a5/src/benchmark/executor.rs)
and `src/benchmark/mod.rs`.

Every child launch sets `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` to a fresh
string of `X` characters whose length is in `0..4095`. This covers setup,
prepare, conclude, cleanup, benchmark, and warmup launches in direct and shell
modes, plus all 50 shell calibration launches in shell mode. The value
overrides inherited and `--env` assignments for that launch and does not
remain changed in the parent environment after the launch. The length comes
from two bytes read from `/dev/urandom` with rejection sampling; if that device
cannot be read, hyperfart falls back to a time and process-id mix. The
reference is
`src/util/randomized_environment_offset.rs` and `src/benchmark/executor.rs` at
the pinned commit (Mytkowicz, 2009, "Producing Wrong Data Without Doing
Anything Obviously Wrong!").

## Parameters and preparation

With parameter options, each positional command is a template. A placeholder
`{name}` is substituted left to right in one pass; substituted text is not
rescanned. A parameter is used when its placeholder appears literally in the
original command template or in any raw `--env` value template before
substitution. Unused parameters append ` (name = value, ...)` in definition
order to the display name; an empty parameter name produces the reference
suffix form ` ( = value)`. The base display name is the environment-prefixed
substituted command when `--env` assignments exist and no explicit name was
given, or the substituted explicit name otherwise. CSV uses the base name;
console and markup exports use the base name plus the unused suffix; JSON marks
`name` only when the base name differs from `command` and includes the sorted
substituted `environment` object. Names and lifecycle command text also receive
substitutions; see [output](output.md) for name and parameter fields.

For `-L`, positional commands are innermost in input order, followed by
parameter lists in CLI order with the last list outermost. With commands `c0` =
`echo {par1} {par2}` and `c1` = `printf '%s\n' {par1} {par2}`, the options
`-L par1 a,b -L par2 z,y` produce `c0(a,z)`, `c1(a,z)`, `c0(b,z)`, `c1(b,z)`,
`c0(a,y)`, `c1(a,y)`, `c0(b,y)`, `c1(b,y)`. For `-P`, each ascending value
iterates all positional commands in input order. Direct-mode tokenization and
the shell-syntax guard check each substituted command in order; shell mode
passes substituted raw text to the shell.

Hyperfart accepts the 12-decimal scan range
`-P d 0.123456789012 0.123456789013 -D 0.000000000001`, while the reference
rejects it with `Parameter range is too large`. This is the documented
compatibility exception in [compatibility](compatibility.md#explicit-compatibility-exceptions).

Name assignment, parameter and prepare semantics follow hyperfine 2.0.0
(commit `c5161524980522320c7d3425e714cc0965a869a5`, `src/parameter/*`,
`src/command.rs`, `src/benchmark/mod.rs`).

## Failure behavior

Exit status is 0 on success, 1 on post-parse validation, guard, and runtime
errors, and 2 on parse, syntax, missing-value, repeated-option, and conflict
errors. A spawn or wait failure, unaccepted non-zero child exit, or signal
termination stops execution with an `Error:` diagnostic on stderr. Benchmark
failures state the substituted command, exit code or signal cause, phase such
as `the first benchmark run` or `warmup iteration 1`, and the reference
ignore-failure and show-output hints. Reports are printed per command after its
recorded runs and before cleanup, so a failure in a later command or in cleanup
leaves earlier reports printed. Configured export files are created and
truncated during option handling and rewritten after each completed benchmark,
so a failure before the first benchmark leaves them empty, a cleanup failure on
the first benchmark leaves them empty, and a later failure leaves the completed
results of earlier benchmarks; a guard failure creates none. See
`--ignore-failure` above for accepted benchmark failures. Warnings follow the
reference policy: a fast-shell warning when the wall-clock metric is selected
in shell mode outside debug mode and the minimum wall time is below 5 ms, an
ignored-failure warning once per command with at least one ignored recorded
failure, and an initial-run outlier warning when the first recorded sample is a
positive modified-z-score outlier. Each warning block on stderr is preceded by
a line containing one space, and each warning line starts with two spaces and
`Warning: ` (the word `Warning` is colored when the effective style enables
warning colors). No low-run warning is printed. `--style none` suppresses the
console report but keeps warnings on stderr. Help, version, usage errors, and
guard failures print no benchmark warnings. A shell calibration failure exits 1
with `Error: Could not measure shell execution time. Make sure you can run
'<shell argv...> -c ""'.`, with each shell argv token shell-quoted, and prints
no warning. Unavailable explicit counters fail after the first recorded run
with the counter permission diagnostic and exit 1. Export failures are described
in [output](output.md#export).

## hyperfart-plot

`hyperfart-plot` is a companion binary built by `make build` and installed at
`$(PREFIX)/bin/hyperfart-plot` with mode 0755. It reads one or more JSON export
files produced by hyperfine 2.0.0 or hyperfart schema version 2, computes
summary statistics and two-sided Welch t-tests against the first command in each
file, and prints a deterministic terminal summary. It can also print
deterministic ASCII terminal histograms, progression charts, box-and-whisker
charts, cross-file comparison charts, and parametrized errorbar charts, and write
a self-contained SVG or HTML histogram, progression, whisker, comparison, or
parametrized errorbar chart, and can write a deterministic machine-readable
summary JSON document with `--summary-json FILE`. It uses only the Fortran
runtime and libc; it does not invoke Python, gnuplot, shells, or other external
commands.

The manual page is `doc/hyperfart-plot.1`, installed by `make install` at
`$(PREFIX)/share/man/man1/hyperfart-plot.1` with mode 0644 and readable with
`man hyperfart-plot` or `man -l doc/hyperfart-plot.1`. The shell completions are
`doc/completions/hyperfart-plot.bash`, `doc/completions/hyperfart-plot.zsh`, and
`doc/completions/hyperfart-plot.fish`, installed at
`$(PREFIX)/share/bash-completion/completions/hyperfart-plot`,
`$(PREFIX)/share/zsh/site-functions/_hyperfart-plot`, and
`$(PREFIX)/share/fish/vendor_completions.d/hyperfart-plot.fish` with mode 0644.

```text
hyperfart-plot [--metric NAME] [--time-unit second|millisecond] [--bins N] [--min VALUE] [--max VALUE] [--histogram] [--log-count] [--progression] [-w N] [--moving-average-width N] [--no-moving-average] [--whisker] [--sort-by median] [--comparison] [--parametrized] [--log-x] [--log-y|--log-time] [--labels TEXT] [--benchmark-names TEXT] [--titles TEXT] [--reference-metrics] [--percentiles] [--title TEXT] [--summary-json FILE] [--svg FILE] [--html FILE] [--help] [--version] FILE...
```

- `--metric NAME`, `--metric=NAME`: select `NAME` from every measurement in
  every file instead of each file's `primary_metric`. Both forms are accepted.
  Repeating the option with distinct names selects an ordered metric list in
  command-line order; each value is one raw metric name with no comma splitting.
  Omitted `--metric` keeps one metric per file from that file's `primary_metric`,
  and one explicit `--metric` keeps existing stdout, stderr, and summary JSON
  bytes unchanged. Duplicate exact metric names (including mixed separate and
  equals forms such as `--metric time_wall_clock --metric=time_wall_clock`) exit
  2 during option parsing with lowercase `error: option '--metric' contains
  duplicate metric 'NAME'` and the usage line. Missing and empty values retain
  exit 2 with `option '--metric' requires a value` or `option '--metric'
  requires a non-empty value`. Every selected metric must be present with a
  numeric value in every measurement of every file; otherwise the program exits
  1 with the existing `Error: ... missing metric 'NAME'` diagnostic and empty
  stdout before any summary write. Without repeated metrics, each input file
  produces one section; with two or more selected metrics, analyses are built
  and printed in file-major, metric-major order (file 1 metric 1, file 1 metric
  2, file 2 metric 1, and so on), each pair using the per-file section format
  (`File:`, `Schema:`, `Version:`, `Metric:`, per-command aligned ASCII summary
  tables with stats, `Ci95`, outliers, Welch/Cohen fields, optional percentiles)
  with one blank line between consecutive sections. `--percentiles` prints in every section, and
  summary JSON percentiles remain present for every command. `--reference-metrics`
  checks every selected metric against the 10-entry table before reading input
  files and applies labels, units, MiB scaling, and Welch/Cohen scaling
  independently to each selected metric. `--time-unit` requires every selected
  metric to start with `time_` and applies independently to each selected time
  metric section. Combining two or more selected metrics with any chart selector
  or chart output (`--histogram`, `--progression`, `--whisker`, `--comparison`,
  `--parametrized`, `--svg`, or `--html`) exits 2 before reading input files with
  lowercase `error: option '<chart>' cannot be combined with multiple metrics`
  and the usage line; chart-only dependent options keep their existing
  validation errors when no chart selector or chart output is present.
- `--time-unit second|millisecond`, `--time-unit=second`,
  `--time-unit=millisecond`: convert per-file terminal summary time fields for
  `time_*` metrics. The only accepted values are `second` and `millisecond`,
  case-sensitive, and the default is no conversion. Missing, empty, unsupported,
  or duplicate values exit 2 with a lowercase `error:` diagnostic and usage
  line. After all input files parse and selected metrics are resolved, every
  selected metric (each repeated `--metric` value, or each file's
  `primary_metric` when `--metric` is omitted) must start with `time_`;
  otherwise the program exits 2 after parsing with the existing `option
  '--time-unit' can only be used with a time_ metric; selected metric is 'NAME'`
  diagnostic for the first non-time metric, empty stdout, and no SVG, HTML, or
  summary file written. `second` keeps values in seconds and appends ` s`;
  `millisecond` multiplies values by 1000 and appends ` ms`. The conversion
  applies to terminal summary table values `Mean`, `StdDev`, `Median`, `Min`,
  `Max`, valid `Ci95Lower` and `Ci95Upper`, and, with `--percentiles`, `P_05`,
  `P_25`, `P_75`, `P_95`, and `IQR`; `N/A` values remain `N/A` without a suffix,
  and `Count`, `Outliers`, `WelchT`, `WelchDf`, `WelchP`, `CohensD`, `Command`
  cells, display names, terminal charts, comparison and parametrized sections,
  and SVG and HTML chart bytes are unchanged. It works with one or more input
  files whose selected metrics are all `time_*`; each selected time metric
  section and each file converts independently, and summary JSON stays unchanged
  by `--time-unit`.
- `--histogram`: print deterministic ASCII-only histograms after each command's
  summary table. Works with one or more input files. Repeating the option
  exits 2.
- `--log-count`: scale histogram bars logarithmically from each command's own
  maximum bin count using one deterministic integer rule. Only the flag form
  `--log-count` is accepted; `--log-count=1` remains an unknown option and
  exits 2, and repeating `--log-count` exits 2 with
  `error: option '--log-count' specified more than once`. It requires
  `--histogram` or a histogram `--svg` or `--html` output (the same predicate as
  `--bins`, `--min`, and `--max`: `--histogram`, or `--svg`/`--html` with none of
  `--progression`, `--whisker`, `--comparison`, and `--parametrized`);
  otherwise it exits 2 with a lowercase `error:` diagnostic and usage line
  before input files are read and before any output is written. Terminal `#`
  bars use extent 40 and SVG `<rect>` heights use extent 100. For a non-zero
  bin count and a positive `max_count`, the height is
  `min(extent, max(1, floor(log(count + 1) / log(max_count + 1) * extent)))`,
  using the natural-log intrinsic (the ratio is base-independent); count 0 or
  `max_count` 0 maps to 0. The maximum-count bin maps to 40 terminal characters
  or 100 SVG units, every positive count maps to at least 1, zero count maps to
  an empty terminal bar and a 0-height `<rect>`, and the scaled value is
  monotonic non-decreasing in count. It applies to terminal, SVG, and HTML
  histogram output for every command in every input file, with each command
  normalized by its own maximum bin count. Header text, command and metric
  labels, x-axis boundary tick labels and units, y-axis integer count labels,
  bar-top count labels, bar colors, panel geometry, and XML structure stay
  unchanged; bar `<rect>` heights, bar `y` coordinates, bar-top count label `y`
  coordinates, and y-axis tick positions change under logarithmic scaling, so a
  bar-top count label suppressed by collision in linear mode may appear in log
  mode or vice versa. Progression, whisker, comparison, parametrized, and
  non-histogram chart output stay unchanged. With `--histogram --progression`
  and `--log-count`, only histogram bars are scaled while progression output
  stays unchanged. Without `--log-count`, default terminal, SVG, and HTML bytes
  are unchanged. For example,
  `hyperfart-plot --histogram --log-count results.json`.
- `--progression`: print one deterministic ASCII-only progression chart per
  command after that command's summary table and after its histogram when
  `--histogram` is also set. Works with one or more input files. Repeating the
  option exits 2.
- `--whisker`: print one deterministic ASCII-only box-and-whisker chart per
  command. Without `--sort-by`, each chart follows that command's summary table
  and optional histogram and progression charts. With `--sort-by median`,
  summary tables and histogram and progression charts stay in input result
  order, and each file's whisker panels print after them in stable ascending
  median order. Works with one or more input files. Repeating the option exits 2.
- `--sort-by median`, `--sort-by=median`: sort whisker panels by each command's
  computed type-7 median in stable ascending order; equal medians preserve input
  result order. The only accepted value is `median`, case-sensitive, and the
  default is no sorting. Requires `--whisker`; missing, empty, unsupported, or
  duplicate values and use without `--whisker` exit 2 with a lowercase `error:`
  diagnostic and usage line. It does not select a chart and does not alter
  chart-selector conflict rules. It works with terminal `--whisker`, `--whisker
  --svg FILE`, `--whisker --html FILE`, and combined terminal chart options that
  include `--whisker`; comparison and parametrized output stay unchanged. See
  [Whisker statistics](#whisker-statistics), [Terminal whisker
  output](#terminal-whisker-output), and [SVG whisker
  output](#svg-whisker-output).
- `--comparison`: print one deterministic ASCII-only comparison section after
  all per-file sections, comparing each command's selected metric mean across
  the input files in argument order. Works with one or more input files.
  Repeating the option exits 2. Every input file must resolve to the same
  selected metric name and must contain the same number of commands with
  identical display names in the same order; a result display name is its
  optional string `name` when present and its `command` string when `name` is
  absent. A mismatch exits 1 with an `Error:` diagnostic, empty stdout, and no
  SVG or HTML file written.
- `--parametrized`: print one deterministic ASCII-only parametrized errorbar
  section after all per-file sections and after the comparison section when
  `--comparison` is also set. Each result supplies one numeric parameter value,
  the selected metric mean, and its standard deviation, plotted as a terminal
  errorbar row. Works with one or more input files; repeating the option exits
  2. Every result in every input file must have a `parameters` object with
  exactly one numeric parameter value and every result must use the same
  parameter name; all input files must resolve to the same selected metric
  name. A missing or malformed parameter, parameter-name mismatch, or metric
  mismatch exits 1 with an `Error:` diagnostic, empty stdout, and no SVG or HTML
  file written. See [Parametrized data validation](#parametrized-data-validation).
- `--log-x`: use a logarithmic parameter x axis for parametrized SVG and HTML
  output. Only the exact flag form `--log-x` is accepted; `--log-x=1` remains an
  unknown option and exits 2, and repeating `--log-x` exits 2 with
  `error: option '--log-x' specified more than once`. It requires
  `--parametrized`; using `--log-x` without `--parametrized` (alone or with
  `--histogram`, `--svg`, `--html`, `--whisker`, `--progression`, or
  `--comparison`) exits 2 with a lowercase `error:` diagnostic and usage line
  before input files are read and before any output is written. After all input
  files parse and before parametrized data construction, chart writing, or
  stdout output, every result parameter in every input file must be finite and
  strictly greater than zero; a zero, negative, or non-finite parameter exits 1
  with an uppercase `Error:` diagnostic naming the result, file, and parameter,
  empty stdout, and no SVG or HTML file written. Without `--log-x`, zero and
  negative parameter values remain accepted with the existing linear x mapping.
  With positive parameters, `--log-x` changes the x-axis tick values and
  positions and the x coordinates of parametrized SVG/HTML circles, vertical
  error bars, and error-bar caps, using the shared global `x_min`/`x_max`
  across all files and the formulas under SVG parametrized output; the y
  mapping, y tick labels, cap y coordinates, counts-only `points=N` metadata,
  title, colors, and XML structure stay unchanged, and HTML embeds the same
  log-mapped SVG as `--svg`. Terminal parametrized output stays byte-identical
  with and without `--log-x` because its columns use the shared metric mean ±
  stddev scale and parameter values appear only as text; `--parametrized
  --log-x` without `--svg`/`--html` is accepted when the parameters are
  positive and validates without changing terminal output. `--log-x` does not
  enable `--title` with parametrized output. Without `--log-x`, default
  terminal, SVG, and HTML bytes are unchanged by the flag. For example,
  `hyperfart-plot --parametrized --log-x --svg parametrized.svg results-a.json results-b.json`.
- `--log-y`, `--log-time`: aliases for one opt-in logarithmic metric y axis for
  parametrized output. Only the exact flag forms `--log-y` and `--log-time` are
  accepted; `--log-y=1` and `--log-time=1` remain unknown options and exit 2, and
  repeating either alias or mixing `--log-y` and `--log-time` in either order
  exits 2 with `error: option '--log-y' or '--log-time' specified more than
  once`. Either alias requires `--parametrized`; using either without
  `--parametrized` (alone or with `--histogram`, `--log-count`, `--progression`,
  `--whisker`, `--comparison`, `--svg`, or `--html`) exits 2 with
  `error: option '--log-y' or '--log-time' requires '--parametrized'` and the
  usage line before input files are read and before any output is written. After
  all input files parse and before parametrized data construction, chart
  writing, or stdout output, every result in every input file must have finite,
  strictly positive lower and upper errorbar bounds `mean - stddev > 0` and
  `mean + stddev > 0`; any non-positive or non-finite bound exits 1 with an
  uppercase `Error:` diagnostic naming the result, file, parameter, and metric,
  empty stdout, and no SVG or HTML file written. Without either alias, zero and
  negative y values and bounds remain accepted with the existing linear mapping.
  With positive bounds, the terminal 32-column plot and SVG/HTML y coordinates
  and y-axis ticks use the shared global `y_min`/`y_max` across all results and
  files with the exact formulas under Terminal parametrized output and SVG
  parametrized output; log-axis y tick candidates are spaced at equal fractions
  in log space and mapped through the existing y mapping. Terminal plot `-`/`*`
  columns, errorbar `y1`/`y2`, cap `y1`/`y2`, circle `cy`, and SVG y tick
  labels and positions change; wider log tick labels can widen the left gutter
  and therefore shift SVG x positions, while y mapping and tick rules, title,
  colors, XML structure, metric labels and units, and summary JSON values stay
  unchanged, and HTML embeds the same log-mapped SVG as `--svg`. `--log-y` and
  `--log-time` apply independently of `--log-x`, so
  `--log-x --log-y` and `--log-x --log-time` map both axes. Neither alias enables
  `--title` with parametrized output. For example,
  `hyperfart-plot --parametrized --log-y --svg parametrized.svg results-a.json results-b.json`
  has the same output as replacing `--log-y` with `--log-time`.
- `--labels TEXT`, `--labels=TEXT`: comma-separated histogram and whisker
  panel labels, one per input result in input result order. Missing, empty,
  duplicate-option, or duplicate-label values exit 2 with a lowercase `error:`
  diagnostic and usage line; `--labels` with zero or multiple input files and
  `--labels` without histogram or whisker output also exit 2 before input files
  are read or output is written. The value is split on commas with no trimming,
  so surrounding whitespace is preserved as part of each label; any empty
  element (a leading comma, a trailing comma, or consecutive commas) exits 2,
  and identical label strings after comma splitting are rejected with exit 2
  while strings that differ only by whitespace are accepted (`"A, A"` gives
  `"A"` and `" A"`). The label count must equal the single input file's result
  count; a mismatch is validated after that file parses and before analysis
  output or any chart file is written, exiting 2 with empty stdout and no chart
  file. `--labels` requires exactly one input file (`nfiles == 1`). It requires
  histogram or whisker output: terminal `--histogram` or `--whisker`,
  SVG/HTML histogram (chart output with none of `--progression`, `--whisker`,
  `--comparison`, and `--parametrized`, with or without `--histogram`), or
  SVG/HTML `--whisker`; alone, with `--progression`, `--comparison`, or
  `--parametrized`, or with any of those SVG/HTML chart selectors it exits 2
  with `error: option '--labels' requires '--histogram' or '--whisker' output`.
  With `--labels`, terminal histogram panels print
  `  Histogram for Command N: <label> (bins=..., samples=...):`, terminal
  whisker panels print `  Whisker for Command N: <label> (samples=...):`, and
  SVG/HTML histogram and whisker panels print `Command N: <label>` using the
  existing XML escaper and control-byte filter; terminal labels are printed raw
  and are not trimmed. Labels map to input result positions and follow their
  commands when `--whisker --sort-by median` reorders panels: terminal sorted
  whisker headers keep the original input command index with that command's
  label, and SVG/HTML sorted panels carry the label of the command in output
  order. `--labels` combines normally with `--log-count`, `--title`, `--bins`,
  `--min`, and `--max` without changing bar geometry, counts, title text, or
  ranges. Per-file terminal summary `Command` cells and display names,
  comparison and parametrized headings and labels, progression output, metrics,
  ranges, and all other charts stay unchanged; when `--labels` is absent every default terminal, SVG,
  and HTML byte and the result `name`/`command` display-name fallback stay
  unchanged. For example,
  `hyperfart-plot --histogram --labels A,B results.json` and
  `hyperfart-plot --whisker --labels A,B --svg whisker.svg results.json`.
- `--benchmark-names TEXT`, `--benchmark-names=TEXT`: comma-separated
  comparison file labels, one per input file in input argument order. The
  reference script registers `--benchmark-names` with space-separated
  `nargs="+"` tokens and asserts that the count matches input files; hyperfart
  uses one comma-separated option value sharing `--labels` parsing. Missing,
  empty, duplicate-option, or duplicate-label values exit 2 with a lowercase
  `error:` diagnostic and usage line. The value is split on commas with no
  trimming, so surrounding whitespace is preserved as part of each label; any
  empty element (a leading comma, a trailing comma, or consecutive commas) exits
  2, and identical label strings after comma splitting are rejected with exit 2
  while strings that differ only by whitespace are accepted (`"A, A"` gives
  `"A"` and `" A"`). The label count must equal the number of input files
  (`nfiles`, one or more; a single input file with one label is valid); a
  mismatch is validated after option parsing and before input files are read or
  any output or chart file is written, exiting 2 with `error: option
  '--benchmark-names' count does not match input file count`, empty stdout, and
  no chart file. `--benchmark-names` requires `--comparison` output: terminal
  `--comparison`, `--comparison --svg FILE`, and `--comparison --html FILE` are
  accepted; using it without `--comparison` (alone or with `--histogram`,
  `--progression`, `--whisker`, `--parametrized`, `--labels`, `--log-count`,
  `--log-x`, `--log-y`/`--log-time`, or SVG/HTML non-comparison selectors) exits
  2 with `error: option '--benchmark-names' requires '--comparison'` and the
  usage line before input files are read or output is written. Existing
  chart-selector conflict rules still apply when `--svg`/`--html` combines two
  or more selectors. With `--benchmark-names`, comparison file labels replace
  only comparison file labels: terminal comparison rows print the raw supplied
  label in place of the input path, and SVG/HTML comparison file text lines
  print `f: <label>` through the existing XML escaper and control-byte filter
  (HTML embeds the same SVG as `--svg`). Per-file terminal `File: <path>`
  summaries, summary table `Command` cells, comparison panel headers,
  comparison command-list matching and
  diagnostics, title text, metric text, subtitle text, fixed-decimal bar
  labels, geometry, colors, and XML structure stay unchanged. Terminal labels are
  printed raw and raw non-ASCII bytes remain preserved without UTF-8
  validation. `--benchmark-names` and `--labels` are independent: combined
  terminal runs label histogram and whisker panels with `--labels` and
  comparison file rows with `--benchmark-names`. Without `--benchmark-names`,
  comparison terminal rows and summary JSON keep raw input paths, while
  default SVG/HTML comparison file lines use input basenames; result `name`
  display names and comparison matching keep using `name` then `command`.
  For example,
  `hyperfart-plot --comparison --benchmark-names baseline,candidate results-a.json results-b.json`
  and
  `hyperfart-plot --comparison --svg comparison.svg --benchmark-names baseline,candidate results-a.json results-b.json`.
- `--titles TEXT`, `--titles=TEXT`: comma-separated parametrized file titles,
  one per input file in input argument order. The reference script registers
  `--titles` as a comma-separated legend title list and passes it to
  `plt.legend`; hyperfart maps the titles to parametrized `File:` panel labels
  through the shared `split_label_list` parser used by `--labels` and
  `--benchmark-names`. Missing, empty, duplicate-option, or duplicate-label
  values exit 2 with a lowercase `error:` diagnostic naming `--titles` and the
  usage line. The value is split on commas with no trimming, so surrounding
  whitespace is preserved as part of each title; any empty element (a leading
  comma, a trailing comma, or consecutive commas) exits 2, and identical title
  strings after comma splitting are rejected with exit 2 while strings that
  differ only by whitespace are accepted (`"A, A"` gives `"A"` and `" A"`).
  The title count must equal the number of input files (`nfiles`, one or more; a
  single input file with one title is valid); a mismatch is validated after
  option parsing and before input files are read or output or chart files are
  written, exiting 2 with `error: option '--titles' count does not match input
  file count`, empty stdout, and no chart file. Zero input files with titles
  exits 2. `--titles` requires `--parametrized` output: terminal
  `--parametrized`, `--parametrized --svg FILE`, and `--parametrized --html
  FILE` are accepted; using it without `--parametrized` (alone or with
  `--histogram`, `--comparison`, `--progression`, `--whisker`, `--labels`,
  `--benchmark-names`, `--log-count`, `--log-x`, `--log-y`/`--log-time`, or
  non-parametrized SVG/HTML selectors) exits 2 with `error: option '--titles'
  requires '--parametrized'` and the usage line before input files are read or
  output is written. Existing chart-selector conflict rules still apply with
  `--svg`/`--html`. With `--titles`, terminal parametrized section file lines
  print `  File: <title>` with raw title text, and SVG/HTML parametrized panel
  headers print `File: <title>` through the existing XML escaper and
  control-byte filter (HTML embeds the same SVG as `--svg`). Per-file terminal
  summary `File: <path>` sections, summary table `Command` cells,
  terminal parameter/mean/stddev text, SVG `<title>` text, counts-only
  `points=N` metadata, fixed-decimal axis ticks, metrics, geometry, colors,
  and XML structure stay unchanged. Terminal titles are
  printed raw and raw non-ASCII bytes remain preserved without UTF-8
  validation. `--titles` combines independently with `--log-x` and
  `--log-y`/`--log-time` (only the
  `File:` panel labels change; coordinate mappings, tick rules, validation, and
  error behavior stay unchanged), with `--title`
  rejection for parametrized output unchanged, and with terminal
  `--comparison --benchmark-names TEXT` runs (each option labels only its own
  section and count scope), `--histogram --labels TEXT` when the file and
  result counts agree, and `--progression`. `--titles` does not enable
  `--parametrized` or `--comparison`. Without `--titles`, terminal, summary JSON,
  and SVG/HTML output use raw paths for terminal/summary JSON file labels and
  input basenames for SVG/HTML `File:` panel labels, and result `name` display
  names and comparison matching keep using `name` then `command`. For example,
  `hyperfart-plot --parametrized --titles baseline,candidate results-a.json results-b.json`
  and
  `hyperfart-plot --parametrized --svg parametrized.svg --titles baseline,candidate results-a.json results-b.json`.
- `--reference-metrics`: opt-in exact flag that applies the pinned reference
  metric label, unit, and scale table, restricts selected metric names to that
  table, and scales displayed metric values. Only the exact flag form
  `--reference-metrics` is accepted; repeating it exits 2 with `error: option
  '--reference-metrics' specified more than once`, and `--reference-metrics=1`
  remains an unknown option and exits 2. It does not select a chart and works
  with terminal summary output alone or with any chart and option combination.
  Metric names are matched case-sensitively as exact lowercase underscore
  strings with no aliases or normalization; the table is:

  | Metric name | Label | Unit | Scale | Axis label |
  |---|---|---:|---:|---|
  | `time_wall_clock` | Wall-clock time | `s` | 1 | `Wall-clock time [s]` |
  | `time_cpu` | Total CPU time | `s` | 1 | `Total CPU time [s]` |
  | `time_user` | User CPU time | `s` | 1 | `User CPU time [s]` |
  | `time_system` | System CPU time | `s` | 1 | `System CPU time [s]` |
  | `memory_peak_resident` | Peak resident memory | `MiB` | `1024**2` (`1048576`) | `Peak resident memory [MiB]` |
  | `cpu_cycles` | CPU cycles | none | 1 | `CPU cycles` |
  | `instructions` | Completed CPU instructions | none | 1 | `Completed CPU instructions` |
  | `cache_references` | Cache references | none | 1 | `Cache references` |
  | `cache_misses` | Cache misses | none | 1 | `Cache misses` |
  | `branch_misses` | Mispredicted branches | none | 1 | `Mispredicted branches` |

  With `--reference-metrics`, an explicit `--metric NAME` that is not in the
  table exits 2 with a lowercase `error:` diagnostic and usage line before
  input files are read; with repeated `--metric` every selected name is checked
  before reads, and an unknown selected metric exits 2 before any input file is
  read. When `--metric` is omitted, each input file's selected `primary_metric`
  is checked against the table after that file parses; an unknown name exits 2
  with a lowercase `error:` diagnostic and usage line before any stdout or chart
  file is written. Extra unselected
  metrics in measurements are ignored; a table metric missing from any
  measurement remains the existing exit 1 `Error:` schema behavior, and a
  missing or malformed `primary_metric` remains the existing exit 1 schema
  behavior. Per-file independent primary metrics for independent summaries
  remain accepted, while comparison and parametrized shared-metric rules and
  diagnostics keep using the raw metric names.

  Under `--reference-metrics`, every value of each selected metric in each file
  is divided by that metric's table scale independently after parsing and
  validation and before summaries, Welch t-tests, Cohen's d, histogram binning
  and counts, progression, whisker statistics, comparison means, and
  parametrized points; repeated `--metric` selections apply labels, units, and
  scaling independently to each section.
  `memory_peak_resident` values become MiB by exact division by `1048576`; time
  metrics stay in seconds and hardware counters stay as unscaled counts because
  their scale is 1. All displayed numeric metric fields, chart values and
  ranges, subtitles, and `--min`/`--max` bounds therefore operate in display
  units (`MiB` for memory, seconds for time, counts for counters), so
  `--min`/`--max` values are given in display units under the flag. `--bins`,
  bin counts, `--log-count` scaling, `--log-x` parameter values,
  `--sort-by median`, `--labels`, `--benchmark-names`, `--titles`,
  `--percentiles`, `--comparison`, and `--parametrized` work on the scaled
  display values; Welch `T`/`Df`/`P` and Cohen's `d` remain scale-invariant, and
  `--log-y` positive-bound validation and log mapping use the scaled values.

  Under `--reference-metrics`, every human-readable metric label uses the table
  axis label (`label [unit]` when the unit is non-empty, otherwise the label):
  the terminal summary `Metric:` line, SVG and HTML histogram, progression,
  whisker, comparison, and parametrized `Metric:`/`metric=` labels, the
  comparison terminal `Comparison (metric: ...)` header and SVG subtitle, the
  parametrized terminal header and SVG metric label, and default SVG and HTML
  titles (`hyperfart-plot <chart>: <axis_label>` and parametrized `<parameter>
  vs <axis_label>`). A user `--title` still overrides the SVG and HTML title
  exactly as before. Raw metric names remain in validation and error
  diagnostics. Table labels are ASCII and pass through the existing XML escaper.
  For each time metric section combined with `--time-unit millisecond`, the
  terminal summary `Metric:` line prints `<label> [ms]` and the summary table
  uses ` ms`, while charts and SVG/HTML labels keep the table `<label> [s]`
  because `--time-unit` leaves chart bytes unchanged; `--time-unit second` uses
  `[s]`, and millisecond conversion still scales only terminal summary time
  values by 1000 with the ` ms` suffix.

  Under `--reference-metrics`, terminal summary tables use display-unit values
  with the unit suffixes in [Output and statistics](#output-and-statistics):
  ` MiB` for scaled memory values, ` s`/` ms` for time values, no suffix for
  counters, and 4-significant-digit human formatting. Progression, comparison,
  and parametrized terminal output keep the existing deterministic
  17-significant-digit scientific notation; memory values are scaled exactly by
  `1048576` before formatting, hardware counters have no unit suffix and are
  unscaled, and time values keep existing seconds and `--time-unit` behavior.
  Histogram SVG
  x-axis tick labels, whisker and parametrized SVG value-axis tick labels,
  comparison SVG y-axis tick labels, and progression SVG value-axis tick labels
  use fixed-decimal values with the metric unit token appended: the bracketed
  axis-label token (`s` for time, `MiB` for memory under the flag), or `s` for
  raw `time_*` and `B` for raw `memory_peak_resident` without the flag, with no
  suffix for unscaled counters or other metrics; parametrized x-axis ticks use
  fixed-decimal parameter values with no unit suffix. Progression and
  parametrized SVG metadata are counts only (`samples=<N>
  moving_average_width=<W|none>` and `points=<N>`), comparison bar labels use
  fixed-decimal display values with the metric unit suffix, and the old
  scientific range subtitles, per-point labels, and scientific comparison bar
  labels are removed from SVG; exact values remain in terminal output and
  `--summary-json`. Apart from the documented label, unit, scaling, and SVG
  presentation changes and the terminal summary table format, progression,
  comparison, and parametrized terminal output and `--summary-json` keep their
  existing formats. HTML embeds the same SVG as `--svg`; repeat runs are
  byte-identical. Without `--reference-metrics`, arbitrary metric names, raw
  metric labels, and base-unit values (`memory_peak_resident` in bytes,
  counters as raw counts) are preserved; terminal summary tables append ` s` to
  raw `time_*` values, ` B` to raw `memory_peak_resident` bytes, and a bracketed
  unit token from the `Metric:` label when present without rescaling, while all
  five SVG chart types derive `s` for raw `time_*` names and `B` for raw
  `memory_peak_resident` and add no suffix otherwise. For example,
  `hyperfart-plot --reference-metrics --metric memory_peak_resident results.json`
  prints `Metric: Peak resident memory [MiB]` and MiB-scaled values with ` MiB`
  suffixes in the terminal summary table.
- `--percentiles`: print five deterministic ASCII-only percentile rows
  immediately after each command's `Outliers` row and before any Welch, Cohen's
  d, or chart output: `P_05`, `P_25`, `P_75`, `P_95`, and `IQR`, using the same
  human formatting and unit suffix rules as the other summary values. Works
  with one or more input files, `--metric`, and every chart option; it does not
  select a chart, does not count toward chart selector conflicts, and does not
  change chart, SVG, or HTML bytes. Repeating the option exits 2 with
  `error: option '--percentiles' specified more than once`.
- `--moving-average-width N`, `--moving-average-width=N`, `-w N`, `-wN`,
  `-w=N`: moving-average window width, an integer from 1 to 10000 inclusive.
  Missing, duplicate (across any of these forms), empty, non-integer, or
  out-of-range values exit 2. Requires `--progression`; using any form without
  `--progression` exits 2. The default for each command is `max(1, N / 5)`
  with integer division, where `N` is that command's sample count.
- `--no-moving-average`: omit the moving-average curve from terminal and SVG
  progression charts. Repeating the option exits 2. Requires `--progression`.
  Combined with `--moving-average-width` or `-w`, the width value is still
  validated and the curve is not rendered; the chart header reports
  `moving_average_width=none`.
- `--bins N`, `--bins=N`: histogram bin count, an integer from 1 to 100
  inclusive, default 10. Duplicate, empty, non-integer, or out-of-range values
  exit 2. `--bins` requires `--histogram` or a histogram `--svg` or `--html`
  output (`--svg` or `--html` without `--progression`, without `--whisker`,
  without `--comparison`, and without `--parametrized`); it exits 2 with
  progression-only, whisker-only, comparison-only, parametrized-only,
  progression SVG or HTML, whisker SVG or HTML, comparison SVG or HTML, or
  parametrized SVG or HTML output.
- `--min VALUE`, `--min=VALUE`, `--t-min VALUE`, `--t-min=VALUE`: histogram
  display lower bound, a finite decimal floating-point value with optional sign
  and exponent. Missing, empty, invalid, `nan`, `inf`, `-inf`, other non-finite,
  or duplicate values (including mixed aliases) exit 2 with a lowercase `error:`
  diagnostic and usage line. Like `--bins`, it requires `--histogram` or a
  histogram `--svg` or `--html` output with none of `--progression`,
  `--whisker`, `--comparison`, and `--parametrized`; otherwise it exits 2. After
  all input files parse, when `--max`/`--t-max` is absent every command in every
  input file must satisfy `VALUE < data maximum`, where the data maximum is that
  command's maximum sample; when both bounds are set every command must satisfy
  `--min < --max`. Otherwise the program exits 2 with a lowercase `error:`
  diagnostic and usage line, empty stdout, and no SVG or HTML file written. With
  `--max`/`--t-max` absent, the effective range is `[VALUE, data maximum]`; with
  both bounds set, the effective range is `[VALUE, --max VALUE]`, and `VALUE` may
  exceed the data maximum and produce all-zero bin counts. Equal-width bins span
  the effective range (`--bins`, default 10), the first bin starts at the
  effective lower bound and the last bin ends at the effective upper bound.
  Samples strictly below the effective lower bound are excluded from counts;
  samples equal to either endpoint are included; counts sum to the number of
  in-range samples while the `samples=` header remains the total input sample
  count, and empty lower bins remain with count 0. The bound applies to terminal
  histograms and SVG/HTML histogram output for every command, using each
  command's own data maximum when `--max`/`--t-max` is absent. Progression,
  whisker, comparison, and parametrized sections and non-histogram chart output
  stay unchanged. Without
  `--min`/`--t-min`, histogram output, including all-equal one-bin behavior, is
  unchanged.
- `--max VALUE`, `--max=VALUE`, `--t-max VALUE`, `--t-max=VALUE`: histogram
  display upper bound, a finite decimal floating-point value with optional sign
  and exponent. Missing, empty, invalid, `nan`, `inf`, `-inf`, other non-finite,
  or duplicate values (including mixed aliases) exit 2 with a lowercase `error:`
  diagnostic and usage line. Like `--bins` and `--min`, it requires `--histogram`
  or a histogram `--svg` or `--html` output with none of `--progression`,
  `--whisker`, `--comparison`, and `--parametrized`; otherwise it exits 2. After
  all input files parse, every command in every input file must satisfy
  `data minimum < VALUE` when `--min`/`--t-min` is absent, where the data minimum
  is that command's minimum sample, or `--min < --max` when both bounds are set;
  otherwise the program exits 2 with a lowercase `error:` diagnostic and usage
  line, empty stdout, and no SVG or HTML file written. The upper-only effective
  range is `[data minimum, VALUE]`; with both bounds it is
  `[--min VALUE, --max VALUE]`. Equal-width bins span the effective range
  (`--bins`, default 10), the first bin starts at the effective lower bound and
  the last bin ends at the effective upper bound. Samples strictly outside the
  effective range are excluded from counts; samples equal to either endpoint
  are included; counts sum to the number of in-range samples while the
  `samples=` header remains the total input sample count, and empty bins remain
  with count 0. A range containing no samples is allowed and produces `N` bins
  with all counts 0. The bound applies to terminal histograms and SVG/HTML
  histogram output for every command, using each command's own data minimum or
  maximum for any omitted bound. Progression, whisker, comparison, and
  parametrized sections and non-histogram chart output stay unchanged. Without
  `--min`/`--t-min` and `--max`/`--t-max`, histogram output, including all-equal
  one-bin behavior, is unchanged.
- `--svg FILE`, `--svg=FILE`: write a deterministic self-contained SVG chart to
  `FILE`. With `--comparison`, the file is a comparison chart; with
  `--parametrized`, the file is a parametrized errorbar chart; with
  `--progression`, the file is a progression chart; with `--whisker`, the file
  is a whisker chart; with none of `--comparison`, `--parametrized`,
  `--progression`, and `--whisker`, with or without `--histogram`, the file is
  the existing histogram chart. Combining `--svg` with two or more of
  `--histogram`, `--progression`, `--whisker`, `--comparison`, and
  `--parametrized` exits 2. Histogram, progression, and whisker SVG output
  requires exactly one input file; zero or multiple input files exit 2.
  Comparison and parametrized SVG output accept one or more input files; zero
  input files exit 2. The terminal summary is still printed on stdout; with
  `--comparison`, the terminal comparison section is also printed; with
  `--parametrized`, the terminal parametrized section is also printed; with
  `--progression` the terminal progression chart or with `--whisker` the
  terminal whisker chart is also printed. `FILE` is written only after every
  input file validates, comparison and parametrized validation completes when
  requested, and analysis finishes; if `FILE` cannot be opened, written, or
  closed, the program exits 1 with an `Error:` diagnostic and prints no stdout
  summary. `--svg -` and `--svg=-` exit 2 with an `error:` diagnostic and usage
  on stderr, print no stdout, and create no file named `-`. Redirecting SVG
  output to stdout is unsupported; a literal file named `-` requires an explicit
  path such as `./-`.
- `--html FILE`, `--html=FILE`: write a deterministic, self-contained HTML5
  document to `FILE` that embeds the selected chart's SVG inline. Chart
  selection, selector conflicts, input-count rules, `--bins` interactions,
  terminal output, validation order, and exit statuses match `--svg FILE`.
  Duplicate, missing, or empty values exit 2; `--html -` and `--html=-` exit 2
  with an `error:` diagnostic and usage on stderr, print no stdout, and create no
  file named `-`; combining `--svg` and `--html` exits 2 with no file written.
  The HTML file is written only after all input validation and analysis
  completes; open, write, or close failures exit 1 with an `Error:` diagnostic
  and no stdout summary. Identical input and options produce byte-identical
  HTML bytes. See [HTML chart output](#html-chart-output).
- `--title TEXT`, `--title=TEXT`: set the SVG or HTML chart title to `TEXT`
  verbatim without trimming. It applies to histogram output (including the
  default chart with no selector or with `--histogram`), progression, whisker,
  and comparison SVG and HTML charts. The SVG `<title>` and HTML document
  `<title>` contain the XML-escaped title with no fixed prefix, and the inline
  SVG inside HTML matches the corresponding `--svg` output byte for byte apart
  from the XML declaration removal. Missing, empty, or duplicate values
  (including mixed separate and equals forms) exit 2 with a lowercase `error:`
  diagnostic and usage line before input files are read or output is written.
  `--title` requires `--svg` or `--html`; using it without either exits 2, and
  combining it with `--parametrized` exits 2 with or without `--svg` or
  `--html`. Without `--title`, default SVG and HTML bytes are unchanged;
  terminal summary, terminal chart, and parametrized SVG and HTML bytes are
  unchanged with or without `--title`. Title text uses the XML escaper,
  including U+FFFD replacement of disallowed C0 control bytes, and raw non-ASCII
  bytes are preserved without UTF-8 validation. For example,
  `hyperfart-plot --whisker --svg whisker.svg --title "baseline vs candidate" results.json`
  writes that title into the SVG `<title>`.
- `--summary-json FILE`, `--summary-json=FILE`: write a deterministic
  machine-readable summary JSON document to `FILE`. It is an independent
  non-chart export that does not count toward chart-selector conflicts and
  combines with terminal charts, `--svg`, and `--html` without changing their
  bytes. Missing, empty, duplicate, `-`, and `=-` values exit 2 with a
  lowercase `error:` diagnostic and usage line and create no file; open, write,
  or close failures exit 1 with an `Error:` diagnostic and no stdout summary.
  See [Summary JSON output](#summary-json-output) for the schema, validation
  order, and invariance rules.
- `--help`: print usage and exit 0.
- `--version`: print `hyperfart-plot 0.1.0` and exit 0.
- `FILE...`: one or more input paths, processed in argument order. Each file
  produces one section per selected metric (one section for an omitted or single
  `--metric`; file-major, metric-major sections for repeated `--metric`), and
  commands are never compared across files.

Option interactions: with two or more selected `--metric` values, each
per-file per-metric section prints separately and one blank line separates
consecutive sections in file-major, metric-major order; combining those repeated
metrics with `--histogram`, `--progression`, `--whisker`, `--comparison`,
`--parametrized`, `--svg`, or `--html` exits 2 before input files are read, so
comparison and parametrized blocks remain absent. Without `--svg` or `--html`,
each command prints its summary table first, then its histogram when
`--histogram` is set, then its progression chart when `--progression` is set,
then its whisker chart when `--whisker` is set; after all per-file sections,
`--comparison` prints one blank line and the comparison section, then
`--parametrized` prints one blank line and the
parametrized section in that order when both are set. With `--sort-by median`,
summary tables and optional histogram and progression charts remain in input
result order, each file's terminal whisker panels print after that file's
summaries and non-whisker charts in stable ascending type-7 median order with
each panel's original input command index in its `Whisker for Command N` header,
and SVG/HTML whisker panels follow the same stable ascending median order. With
`--svg` or `--html`, the chart type is histogram when no selector is set,
progression when only `--progression` is set, whisker when only `--whisker` is
set, comparison when only `--comparison` is set, and parametrized when only
`--parametrized` is set; two or more of `--histogram`, `--progression`,
`--whisker`, `--comparison`, and `--parametrized` with `--svg` or `--html` exit
2. With `--comparison --svg FILE` or `--comparison --html FILE`, the per-file
terminal summaries and the terminal comparison section are still printed; with
`--parametrized --svg FILE` or `--parametrized --html FILE`, the per-file
terminal summaries and the terminal parametrized section are still printed.
With `--progression --svg FILE`, `--progression --html FILE`, `--whisker --svg
FILE`, or `--whisker --html FILE`, the terminal summary and that terminal chart
are still printed. `--moving-average-width` and its `-w` aliases require
`--progression`; `--no-moving-average` also requires `--progression` and
suppresses the curve even when `--moving-average-width` or `-w` is also given.
`--bins`, `--min`/`--t-min`, and `--max`/`--t-max` are accepted with
`--histogram`, or with `--svg` or `--html` when none of `--progression`,
`--whisker`, `--comparison`, and `--parametrized` is set.

### Supported JSON scope

The reader accepts full JSON syntax for objects, arrays, strings, numbers,
booleans, and null. Strings decode `\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r`,
`\t`, and `\uXXXX` escapes, including surrogate pairs encoded as UTF-8; raw
non-ASCII bytes are preserved unchanged. Numbers follow the JSON grammar with
optional sign, fraction, and exponent, and must decode to a finite binary64
value. Unknown fields are parsed and ignored, including extra metrics, counters,
nested metadata, environment, and summary objects. The `parameters` member is
parsed and ignored in every mode except `--parametrized`, which requires and
validates it as described below.

The required fields are `schema_version` equal to numeric 2, `metadata` with
`hyperfine_version` or `hyperfart_version` as a non-empty string,
`primary_metric` as a non-empty string, and a non-empty `results` array. Each
result needs a string `command` and a non-empty `measurements` array. Each
measurement must contain every selected metric (the single selected metric, or
each repeated `--metric` value) as an object with a numeric `value` field. Each result may also carry an optional string `name`: when
present, `name` is the result display name without trimming, including an
empty string; when absent, the display name is `command`. Display names appear
in terminal summary table `Command` cells, comparison, and parametrized
headings, in terminal histogram and whisker panel headers when `--labels` is
absent, and in
SVG and HTML chart command labels including progression, comparison, and
parametrized charts and histogram and whisker panels when `--labels` is absent;
`--labels` overrides only histogram and whisker panel labels,
`--benchmark-names` overrides only comparison file labels, and `--titles`
overrides only parametrized file panel labels while summary table `Command`
cells, command labels, parametrized point labels, comparison matching, and
legend labels keep the display name.
Comparison matching compares display names rather than raw `command` strings. A non-string
`name` exits 1 with an `Error:` diagnostic naming result field `'name'`, empty
stdout, and no SVG or HTML file.

The optional `parameters` member is ignored in all modes except when
`--parametrized` is given. In `--parametrized` mode each result must contain a
`parameters` member that is a JSON object with exactly one member; that
member's value must be a JSON object with a `value` member that is either a JSON
number or a JSON string containing a finite decimal number. Accepted strings
match optional sign, one or more digits, optional fraction with digits, and
optional exponent with `e` or `E`, with no surrounding whitespace; examples
accepted are `"1"`, `"0.2"`, `"-3.5"`, `"1e-3"`, and `"+2"`, and JSON numbers
such as `2` and `-0.5`. Missing or non-object `parameters`, zero or multiple
parameter members, a missing or non-object parameter value object, a missing
`value`, a non-number or non-string `value`, an empty or non-numeric string,
whitespace, `NaN`, `Inf`, and overflowing non-finite numbers are rejected with
exit 1. Hyperfart JSON exports without a `parameters` member are rejected in
`--parametrized` mode; exports produced without scan or list parameters omit
`parameters`.

The reader rejects malformed syntax, trailing data, leading zeros and invalid
number tokens, overflowing non-finite numbers, unescaped control characters,
invalid escapes, unpaired surrogates, nesting deeper than 64 containers
(including the top-level object), unsupported schema versions, missing required
fields, non-string result `name` values, empty results or measurements, missing
metrics, and non-numeric metric values. Limits are 64 nested containers and no explicit file-size cap beyond
available memory.

### Output and statistics

Each file-metric section begins with `File:`, `Schema:`, `Version:`, and
`Metric:`. With repeated `--metric`, sections appear in file-major, metric-major
order with one blank line between consecutive sections. For each command in file
order, the terminal summary is an aligned ASCII table with three columns:

```text
Command        Field      Value
-------------  ---------  ----------
1: sleep 0.05  Count      30
               Mean       0.05074 s
               StdDev     0.001176 s
               Median     0.05049 s
               Min        0.05045 s
               Max        0.05693 s
               Ci95Lower  0.0503 s
               Ci95Upper  0.05118 s
               Outliers   3
```

Each command has its own table with the `Command` header, a separator row of
ASCII `-` repeated to each column width, and two ASCII spaces between columns.
The header and separator are left-aligned, no trailing spaces follow `Value`,
and table structure, separators, headers, numbers, and generated unit tokens use
ASCII only without Unicode box drawing or other decoration. The first row's
`Command` cell is `N: <display name>` using the 1-based input result index and
the result display name (`name` when present, otherwise `command`); continuation
rows leave `Command` blank. Column widths are deterministic from
`unicode_display_width` over the header and emitted cells: `Command` fits
`Command` and the `N: <display name>` cell, `Field` fits `Field` and every
emitted field label (9 columns for the fixed fields with `Ci95Lower`/
`Ci95Upper`), and `Value` fits `Value` and every value including units. Long
command labels, long values, and long unit tokens expand their column instead of
truncating or wrapping, so table lines can exceed 80 columns and very long names
or values can exceed a terminal width. Command labels preserve raw display-name
bytes, including UTF-8 wide characters, combining sequences, and ZWJ sequences,
and padding uses display width rather than byte length.

Rows appear in fixed order: `Count`, `Mean`, `StdDev`, `Median`, `Min`, `Max`,
`Ci95Lower`, `Ci95Upper`, `Outliers`, then with `--percentiles` `P_05`, `P_25`,
`P_75`, `P_95`, `IQR`, then for commands after the first `WelchT`, `WelchDf`,
`WelchP`, `CohensD`. The first command has no Welch or Cohen rows. `Count` and
`Outliers` print decimal integers without a unit. Invalid optional values print
`N/A` without a unit suffix.

Real values use 4 significant digits. For `1e-3 <= abs(value) < 1e4`, fixed
decimal notation uses `max(0, 3 - floor(log10(abs(value))))` fractional digits,
then trims trailing zeros and a trailing decimal point, normalizes negative zero
to `0`, and prints zero as `0`. For `0 < abs(value) < 1e-3` or
`abs(value) >= 1e4`, compact scientific notation uses 4 significant digits,
ASCII `E`, an explicit exponent sign, at least two exponent digits (for example
`9.272E-29` and `1.049E+06`), and trims trailing mantissa zeros and a trailing
decimal point. `N/A` stays exact. Unit suffixes append one space before the
unit:

- Time metrics (`time_*`): default and `--time-unit second` use seconds with
  suffix ` s`; `--time-unit millisecond` multiplies the time summary values by
  1000 and uses suffix ` ms`. Seconds are not auto-scaled to milliseconds
  without the option. `--time-unit` validation and scaling apply only to the
  time summary fields `Mean`, `StdDev`, `Median`, `Min`, `Max`, valid
  `Ci95Lower`/`Ci95Upper`, and percentile rows; `Count`, `Outliers`, Welch/Cohen
  fields, charts, SVG/HTML, and summary JSON keep existing behavior.
- Memory (`memory_peak_resident`): `--reference-metrics` values are already
  scaled to MiB and use suffix ` MiB`; without reference metrics values are raw
  bytes and use suffix ` B`. The formatter does not rescale values.
- Hardware counters and unknown metrics: no suffix unless the `Metric:` label
  contains a bracketed unit token `[unit]`, which is used verbatim without
  brackets (for example `µs` or `MiB`); values are not rescaled beyond existing
  `--reference-metrics` behavior.
- Dimensionless Welch/Cohen fields, `Count`, `Outliers`, and `N/A` never get a
  unit suffix.

Under `--reference-metrics`, the `Metric:` line prints the table axis label and
every numeric metric field is computed from display-unit values (`MiB` for
`memory_peak_resident`, seconds for `time_*`, unscaled counts for hardware
counters). Time metric labels use `<label> [ms]` with millisecond conversion and
`<label> [s]` otherwise, matching the summary table unit, while charts and
SVG/HTML labels keep the table `<label> [s]`. Without the flag the raw metric
name and base-unit values remain unchanged.

The `Command` cell prints the result display name: its optional string `name`
when present, otherwise `command`. Histogram and whisker terminal panel headers
and SVG/HTML panel labels use that display name unless `--labels` supplies
labels for those two chart types; `--labels` does not change the summary table's
`Command` cell.

`Mean`, `Median`, `StdDev`, `Min`, `Max`, `Ci95Lower`, `Ci95Upper`, `Outliers`,
and `CohensD` follow the formulas and 95% t interval table in
[measurement](measurement.md#statistics). `Ci95Lower` and `Ci95Upper` print
`N/A` when a command has fewer than 2 values. `CohensD` is `N/A` when either
sample has fewer than 2 values or the pooled variance is zero. `WelchT`,
`WelchDf`, and `WelchP` use the two-sided Welch t-test with Welch-Satterthwaite
degrees of freedom and print `N/A` when either sample has fewer than 2 values or
the standard error or degrees-of-freedom denominator is zero. The p-value uses
a regularized incomplete beta continued fraction bounded at 400 iterations.
Positive Welch t and Cohen's d mean the later command has a larger selected
metric value than the first command.

With `--percentiles`, each command's table also prints `P_05`, `P_25`, `P_75`,
`P_95`, and `IQR` rows immediately after `Outliers` and before the Welch and
Cohen's d rows for commands after the first and before any chart blocks.
Quantiles use Hyndman-Fan type 7 linear interpolation on the sorted samples with
`h = 1 + (n - 1) * p`, `k = floor(h)`, and linear interpolation between
`sorted(k)` and `sorted(k + 1)`, or `sorted(n)` when `k >= n`; `IQR = P_75`
minus `P_25`. Values use the same human-readable formatting and unit rules as
the other summary values (base or reference display units, time-unit ` s`/` ms`
conversion, or `N/A` without a suffix). For `[1, 2, 3, 4, 5]`, the quantile
values are `1.2`, `2`, `4`, `4.8`, and `2`; for `[1, 2]` they are `1.05`,
`1.25`, `1.75`, `1.95`, and `0.5`; for `[5]` all four quantiles are `5` and
`IQR` is `0`. Without `--percentiles`, no percentile row is printed.

With `--time-unit second` or `--time-unit millisecond`, each per-file terminal
summary table time value for a selected `time_*` metric appends ` s` or ` ms`
respectively, and millisecond values are multiplied by 1000 before formatting.
With repeated time metrics, the conversion applies independently to each metric
section and requires every selected metric to start with `time_*`. The
conversion covers `Mean`, `StdDev`, `Median`, `Min`, `Max`, valid `Ci95Lower`
and `Ci95Upper`, and the optional `P_05`, `P_25`, `P_75`, `P_95`, and `IQR`
rows; `N/A` optional values remain `N/A` without a suffix. `Count`, `Outliers`,
`WelchT`, `WelchDf`, `WelchP`, `CohensD`, `Command` cells, display names,
terminal histograms, progression charts, whisker charts, comparison sections,
parametrized sections, and SVG and HTML chart bytes remain identical to the same
invocation without `--time-unit`. Summary JSON values, labels, and bytes also
remain unchanged by `--time-unit`. The 4-significant-digit human formatting
replaces the earlier 17-significant-digit scientific summary notation; the
reference 3-decimal and range-line formatting remains a divergence.

Terminal chart blocks follow their command's summary table in the existing order
and keep their exact bytes: histogram before progression before whisker for each
command, then the comparison or parametrized section after all per-file
sections. `--summary-json`, SVG, and HTML bytes are unchanged by the terminal
summary table change and keep their existing formats.

### Summary JSON output

`--summary-json FILE` and `--summary-json=FILE` write a deterministic
machine-readable document to `FILE`. The file is written only after all input
files parse, all option and comparison or parametrized validation completes,
and any requested `--svg` or `--html` chart is written. Open, write, or close
failures exit 1 with an `Error:` diagnostic and no stdout summary, and a
failure before writing creates no summary file.

The top-level object has fixed key order `schema`, `tool`, `tool_version`,
`files`, and optional `comparison` and `parametrized` blocks, with two-space
indentation, LF line endings, and one trailing newline. `schema` is
`hyperfart-plot-summary/v1`, `tool` is `hyperfart-plot`, and `tool_version` is
`0.1.0`. Each `files` entry records, in input argument order for a single
metric, or in file-major, metric-major order (file 1 metric 1, file 1 metric 2,
file 2 metric 1, and so on) when two or more `--metric` values are selected,
`path` verbatim, `schema_version`, `version_provider`, `version`, raw `metric`,
effective `metric_label`, and `commands` in input result order. Each command
object records `index`, `display_name`, `count`, `mean`, `stddev`, `median`,
`min`, `max`, `ci95_lower`, `ci95_upper`, `outliers`, `percentiles` with keys
`p05`, `p25`, `p75`, `p95`, and `iqr`, `welch` with keys `t`, `df`, and `p`, and
`cohens_d`. With two or more selected metrics, the schema string remains
`hyperfart-plot-summary/v1` with no new schema version or keys: `files` contains
one object per (input file, selected metric) pair using these same v1 file keys,
comparison and parametrized blocks remain absent because repeated metrics reject
those chart options, and a single metric keeps byte-identical summary JSON.

- `display_name` uses the existing `name`-then-`command` fallback; `--labels`
  does not change summary command names and `--sort-by median` does not
  reorder summary commands.
- `metric` is the raw selected metric name (`--metric` when explicit, otherwise
  that file's `primary_metric`) and `metric_label` is the effective chart
  metric label without a `[ms]` suffix. Values follow the existing effective
  analysis values, including `--reference-metrics` display values (MiB for
  memory, seconds for time, unscaled counts) and their Welch and Cohen
  scaling.
- `ci95_lower` and `ci95_upper` are numbers when `ci_valid` is true and `null`
  otherwise. `welch` is an object with finite `t`, `df`, and `p` when valid
  and `null` otherwise; `cohens_d` is a number when valid and `null`
  otherwise. The first command always has `welch` and `cohens_d` set to
  `null`. Non-finite optional values are emitted as JSON `null`, never as
  `NaN` or `Infinity`.
- Finite real numbers use the existing 17-significant-digit scientific
  notation from `format_real` (`ES24.16E3`, for example
  `2.0000000000000000E+000`) as JSON numeric literals; integers (`index`,
  `count`, `outliers`, `schema_version`) are plain decimal integers.
- JSON strings escape quote and backslash, use standard escapes for
  backspace, formfeed, newline, carriage return, and tab, and use lowercase
  `\u00xx` for other C0 control bytes. Bytes at or above 0x20, including raw
  non-ASCII bytes, are preserved without UTF-8 normalization.
- `comparison` is present only when `--comparison` is requested, in key order
  `metric`, `metric_label`, `commands`, and `files`, where each file object has
  `path`, `label` (the effective `--benchmark-names` label, otherwise `path`),
  and `means` in command order. `parametrized` is present only when
  `--parametrized` is requested, in key order `metric`, `metric_label`,
  `parameter_name`, and `files`, where each file object has `path`, `label`
  (the effective `--titles` label or existing parametrized file label), and
  `points` with objects `display_name`, `parameter`, `mean`, and `stddev` in
  result order. Existing comparison and parametrized validation runs first;
  absent blocks are omitted.
- `--time-unit` remains terminal formatting only and leaves summary JSON
  numbers, `metric_label`, and bytes unchanged. `--percentiles` leaves summary
  JSON unchanged; the `percentiles` object is always present and uses the same
  type-7 linear interpolation values as the terminal `--percentiles` rows. The
  terminal summary table format does not alter summary JSON keys, values, or
  bytes.
  `--log-x`, `--log-y`, `--log-time`, and `--title` keep their existing
  validation and terminal or chart mappings without changing summary JSON
  numeric values or labels. No timestamps, random data, host metadata,
  command-line echo, or terminal formatting appear, and repeat runs produce
  byte-identical JSON files.

Example: `hyperfart-plot --summary-json summary.json results.json`.

### Histogram binning

Under `--reference-metrics`, histogram binning operates on display-unit values:
`memory_peak_resident` samples are divided by `1048576` into MiB before data
minimum, data maximum, `--min`/`--max` comparisons, bin edges, counts, and range
labels are computed; time and counter samples keep scale 1. Thus `--min` and
`--max` values are display units under the flag, and without the flag all
binning remains in base units.

Histogram binning uses a fixed bin count `N` in 1..100, default 10. Without
`--min`/`--t-min` and `--max`/`--t-max`, for a command with finite values and
distinct minimum and maximum, the bins have equal width over `[min, max]` and
each value goes to bin
`min(N - 1, floor((value - min) / (max - min) * N))`, so the minimum lands in
the first bin and the maximum in the last bin. When all values are equal the
histogram has one bin containing every value with that value as its range. Bin
counts always sum to the command's sample count. Empty bins remain present with
count 0. Terminal bin range labels use deterministic ASCII scientific notation;
histogram SVG boundary ticks use separate fixed-decimal labels described in
[SVG histogram output](#svg-histogram-output).

With `--min`/`--t-min` only, the effective range is `[lower, data_max]` where
`lower` is the supplied value and `data_max` is that command's maximum sample;
the command must satisfy `lower < data_max`. Bins have equal width
`(data_max - lower) / N`, the first bin starts at `lower`, and the last bin ends
at `data_max`. Each sample strictly below `lower` is excluded from counts;
samples equal to `lower` or `data_max` are included, and each in-range sample
goes to bin
`min(N - 1, floor((value - lower) / (data_max - lower) * N))`. Counts sum to the
number of in-range samples while the `samples=` header remains the total input
sample count. Empty lower bins remain present with count 0.

With `--max`/`--t-max` only, the effective range is `[data_min, upper]` where
`upper` is the supplied value and `data_min` is that command's minimum sample;
the command must satisfy `data_min < upper`. Bins have equal width
`(upper - data_min) / N`, the first bin starts at `data_min`, and the last bin
ends at `upper`. Each sample strictly above `upper` is excluded from counts;
samples equal to `data_min` or `upper` are included, and each in-range sample
goes to bin
`min(N - 1, floor((value - data_min) / (upper - data_min) * N))`. Counts sum to
the number of in-range samples while the `samples=` header remains the total
input sample count. Empty upper bins remain present with count 0. For all-equal
data with `upper > value`, the effective range is `[value, upper]` with the
requested bin count, and values at the lower endpoint enter the first bin.

With both `--min`/`--t-min` and `--max`/`--t-max`, the effective range is
`[lower, upper]` and the command must satisfy `lower < upper`. Bins have equal
width `(upper - lower) / N`, the first bin starts at `lower`, and the last bin
ends at `upper`. Each sample strictly below `lower` or strictly above `upper`
is excluded from counts; samples equal to either endpoint are included. A range
containing no samples is allowed and produces `N` bins with all counts 0, while
the `samples=` header remains the total input sample count. Terminal bin range
labels use deterministic ASCII scientific notation; histogram SVG boundary
ticks use separate fixed-decimal labels described in [SVG histogram
output](#svg-histogram-output). Without `--min`/`--t-min` and
`--max`/`--t-max`, binning stays unchanged, including the all-equal one-bin
behavior.

### Terminal histogram output

`--histogram` prints, after each command's summary table:

```text
  Histogram for Command 1 (bins=2, samples=3):
    bin 1 [0.000000E+000, 5.000000E-001) count=1 |####################
    bin 2 [5.000000E-001, 1.000000E+000] count=2 |########################################
```

Each bin line has an ASCII range label, count, and a `#` bar scaled to at most
40 characters by `max(1, floor(count * 40 / max_count))` for non-zero counts
and an empty bar for count 0. With `--log-count`, each command's non-zero bin
counts use
`min(40, max(1, floor(log(count + 1) / log(max_count + 1) * 40)))` instead,
where `max_count` is that command's maximum bin count; count 0 remains an empty
bar, and `max_count` 0 makes all bars empty. The last bin closes with `]`;
earlier bins close with `)`. With `--min`/`--t-min` or `--max`/`--t-max`, range
labels and counts reflect the effective range and excluded samples as described
in [Histogram binning](#histogram-binning). Output is ASCII-only and independent
of locale, host, terminal width, and time. Repeating the same invocation
produces byte-identical output. With `--labels`, the panel header becomes
`  Histogram for Command N: <label> (bins=..., samples=...):` with the raw label
text before the metadata parenthesis; bin lines, counts, bars, and line counts
are unchanged, and the per-file terminal summary table `Command` cells keep
the result display name. Under `--reference-metrics`, terminal bin range labels
and counts use display-unit samples, while all header, label, and bar formatting
stays unchanged.

### SVG histogram output

`--svg FILE` writes one SVG document with an XML declaration, `xmlns`,
explicit `width`, `height`, and `viewBox`, a `<title>`, a background rectangle,
and one stacked `<g>` panel per command. Each panel contains the command
display name, the metric label, a horizontal axis baseline, a vertical y-axis
line at `plot_left` from `baseline - 100` to `baseline`, one `<rect>` bar per
bin, x-axis boundary tick labels, y-axis integer count tick labels, and
bar-top count labels for non-zero bins. Per-bin `[low, high) count=N` labels
are not emitted; histogram SVG contains neither a `count=` substring nor a
bracketed bin-range label. Text is escaped for `&`, `<`, `>`, `"`, and `'` in
XML text and attributes. The document contains no `<script>`, external links,
external images, CSS imports, embedded or referenced fonts, runtime-generated
IDs, or network references, and ends with a newline. Identical input and
options produce byte-identical SVG bytes.

X-axis boundary ticks come from the bin boundaries from `lows(1)` through
`highs(bin_count)`. The first and last boundaries are shown, interior
boundaries use a deterministic uniform stride, and at most five tick labels are
drawn. The stride is large enough that estimated label boxes at spacing
`bin_width * stride` do not overlap, using a conservative character-width
estimate of `0.6 * font-size` per character plus padding. Each tick label uses
`text-anchor="middle"` when its centered estimated box lies within the 800px
viewBox; otherwise it uses `text-anchor="start"` at its tick x when that box
fits the viewBox, otherwise `text-anchor="end"` at its tick x when that box
fits the viewBox. A label whose estimated box fits none of those anchors is
omitted, so labels wider than the plot or viewBox are dropped deterministically
rather than clipped. Interior ticks whose estimated boxes overlap a kept label
are omitted. When the first and last boundary labels fit individually but
their anchored boxes overlap after interior pruning, the first
(lower-boundary) label is kept and the last is omitted; otherwise fitting first
and last boundary labels are kept. Duplicate formatted ticks are omitted while
fitting endpoints are kept, and an all-equal or one-bin all-equal histogram
emits one tick for its value when that label fits the viewBox and no x tick
when it does not. With `--min`/`--t-min` or `--max`/`--t-max`, the histogram
uses the same effective-range bins, excluded samples, and counts as terminal
histograms, and fitting first and last boundary ticks show the effective range
endpoints.

Tick values use fixed decimal notation with up to four fractional digits,
trimming trailing zeros and a trailing decimal point, with integers printed
without a decimal point and zero printed as `0`; scientific notation is not
used. Each tick label appends a unit separated by a space when one is known:
raw `time_*` metric names use `s`, labels containing a bracketed unit such as
`[s]` or `[MiB]` use the bracketed token (`s`, `MiB`, `ms`, and so on)
verbatim, raw `memory_peak_resident` uses `B`, and arbitrary metrics with no
known or bracketed unit get no suffix. Values are not rescaled by this
formatting:
without `--reference-metrics` the ticks print base units and with it they print
the existing display units, so examples include `0.0505 s`, `5.25 MiB`, and
`1048576 B`. The panel `Metric: ...` line, command label, and title keep their
existing text.

Each panel draws y-axis count tick labels for integer counts `0`, a midpoint
count `max_count / 2` (integer division), and `max_count`, deduplicated when
`max_count` is 0 or 1; `max_count = 0` shows only `0`. Each count maps to its y
coordinate through the same height function used for bars, linear or
`histogram_log_bar(count, max_count, 100)` under `--log-count`, so tick
positions match bar heights. Y tick labels are right-aligned just left of
`plot_left` at font-size 10. The default fixtures fit in the normal 40px left
margin; if a widest count label would extend left of x=0, `plot_left` increases
by the needed gutter (`max(40, 12 + 6 * max_label_len + 6)`) and the plot width
and bar geometry shrink accordingly.

For every bin with count greater than 0, a centered text element at
`x = bar_x + rect_width / 2` and `y = rect_y - 3`, font-size 9,
`text-anchor="middle"`, prints the exact integer count; count 0 has no label.
Bars are processed left to right, and a bar-top count label is skipped when its
estimated text box would overlap an already placed panel text box (including
previous bar-count labels, axis tick labels, and panel headers) or cross the
canvas edge. For the default 10-bin fixture every non-zero bar has a count
label. With `--log-count`, each bar `<rect>` height is
`min(100, max(1, floor(log(count + 1) / log(max_count + 1) * 100)))` for
non-zero counts with that command's `max_count`, and 0 for count 0 or
`max_count` 0; `y` is the baseline minus the height. Log scaling changes bar
heights, bar-top label positions, and y tick positions, while x tick labels and
y and bar-top count labels remain exact integers.

With `--labels`, each panel's command label is the comma-separated label for
that input result, XML-escaped and control-byte filtered through the existing
escaper in `Command N: <label>`, while bars, ticks, counts, metric labels, and
title text stay unchanged. Under `--reference-metrics`, histogram SVG/HTML
panel metric labels and default titles use the table axis label, displayed
values and counts use display-unit samples, and x tick labels append the table
bracket unit token such as `MiB`; a user `--title` still overrides the title.
`--svg FILE` without `--progression`, `--whisker`, `--comparison`, or
`--parametrized`, with or without `--histogram`, writes this histogram chart
for one input file.

### Moving-average semantics

For a command with `N` samples `v(1..N)` in measurement order and window width
`W` in 1..10000 (default `max(1, N / 5)` with integer division), the
moving-average value at sample index `i` is
`(1 / W) * sum_{k=0..W-1} v(clamp(i + k - floor(W / 2), 1, N))`, where `clamp`
clips to `[1, N]` and `floor(W / 2)` is integer division. Edge values repeat
outside the sample range, so widths larger than `N` still produce `N` values.
This matches the edge-padded convolution in hyperfine 2.0.0 `scripts/plot_progression.py`
at commit `c5161524980522320c7d3425e714cc0965a869a5`. The width can be given as
`--moving-average-width N`, `--moving-average-width=N`, `-w N`, `-wN`, or
`-w=N`; all forms parse and validate the same integer and produce identical
output. For `[1,2,3,4,5]`, width 3
gives `[4/3, 2, 3, 4, 14/3]`, width 2 gives `[1, 1.5, 2.5, 3.5, 4.5]`, and
width 1 returns the input. For sample counts 1, 4, 5, 9, and 10, the default
widths are 1, 1, 1, 1, and 2.

### Terminal progression output

`--progression` prints, after each command's summary table, a chart with this
exact layout for `[1,2,3,4,5]` and width 3:

```text
  Progression for Command 1:
    samples=5 moving_average_width=3
    min=1.000000E+000 max=5.000000E+000
     index          sample      moving_avg |plot
         1   1.000000E+000   1.333333E+000 |*.o.............................
         2   2.000000E+000   2.000000E+000 |.......*........................
         3   3.000000E+000   3.000000E+000 |...............*................
         4   4.000000E+000   4.000000E+000 |.......................*........
         5   5.000000E+000   4.666667E+000 |............................o..*
```

The header lines name the command index, sample count, moving-average width or
`none`, and the series minimum and maximum in ASCII scientific notation. Under
`--reference-metrics`, sample values and the series minimum and maximum are
display-unit values (MiB for memory), while the layout and formatting stay
unchanged. Each
sample in run order has one row with the 1-based index, sample value, optional
moving-average value, and a 32-column plot. The plot column for a value is 0
when `max <= min`, otherwise
`min(31, max(0, floor((value - min) / (max - min) * 31)))`. The sample marker is
`*` and the moving-average marker is `o`; when both land in the same column,
`*` is printed. `--no-moving-average` omits the `moving_avg` column and uses
`samples=N moving_average_width=none`. Every line is at most 80 columns, output
is ASCII-only, and repeated runs produce byte-identical output independent of
locale, host, and terminal width.

### SVG progression output

`--progression --svg FILE` writes one SVG document with an XML declaration,
`xmlns`, explicit `width`, `height`, and `viewBox`, a `<title>`, a background
rectangle, and one stacked `<g>` panel per command. Each panel contains the
XML-escaped command display name at x 40, y top + 24 in font size 14; the
XML-escaped metric label at x 40, y top + 44 in font size 12 with fill
`#333333`; a counts-only metadata line `samples=<N>
moving_average_width=<W|none>` at x 40, y top + 66 in font size 10 with fill
`#333333`; a baseline `<line>`, a vertical value-axis `<line>`,
fixed-decimal value tick labels, integer sample-index tick labels, one
`<circle>` sample marker per sample in run order, and one `<polyline>` for the
moving average when enabled. `--no-moving-average` omits the `<polyline>`. The
old `min=` and `max=` scientific text is removed from progression SVG; exact
minimum and maximum remain in terminal progression output and `--summary-json`.

Panel height is 240 units with the first panel top at 50, the total height is
`50 + max(1, command_count) * 240 + 20`, plot right is 760, plot height is 100,
and baseline is top + 200 (plot top is top + 100). The left gutter is reserved
from the widest candidate y tick label with
`plot_left = min(300, max(40, 12 + 6 * max_label_len + 6))` and
`plot_width = 760 - plot_left`, leaving at most 300 for the gutter. Sample x
coordinates use `left + ((i - 1) * width) / (count - 1)` integer arithmetic
for `count > 1`, and the horizontal midpoint `left + width / 2` for one sample;
y coordinates map `[minimum, maximum]` onto the 100-unit plot height with
`offset = clamp(floor((value - minimum) / span * 100), 0, 100)` and
`y = baseline - offset` when `span > 0`, using `y = baseline - 50` when
`span <= 0`.

Each panel draws a horizontal baseline from `plot_left` to 760 and a vertical
value axis at `plot_left` from `baseline - 100` to `baseline`, both with stroke
`#333333` and stroke width 1. When `span > 0`, the panel has five evenly spaced
candidate y ticks at `value_k = minimum + span * k / 4` for `k = 0..4`, mapped
through the progression scale. When `span <= 0`, the panel has one candidate
tick for the shared value at midpoint `y = baseline - 50`. Tick labels are
right-aligned at x `plot_left - 6` with `text-anchor="end"`, font size 10,
fill `#000000`, and y `tick_y + 3`, using fixed decimal notation with up to
four fractional digits and unit suffixes as described under Reference-metrics
formatting: raw `time_*` append `s`, raw `memory_peak_resident` appends `B`,
a bracketed unit token in the metric label is used verbatim without brackets,
and other metrics such as counters have no suffix. Candidate y labels whose
estimated text box would start left of x 0, duplicate formatted labels, and
labels whose estimated box overlaps a previously kept y tick label box are
omitted rather than clipped; lower and upper endpoint candidates are evaluated
first, then interior candidates in ascending value order.

Sample-index x ticks are drawn below the baseline at y `baseline + 16` with
font size 10, fill `#000000`, integer index labels with no unit, and
`histogram_svg_anchor` edge anchoring. For one sample, one tick is emitted for
index 1 at the midpoint. For `N > 1`, candidate indices are 1, `N`, and evenly
spaced interior indices with stride `max(1, (N - 1 + 3) / 4)`, capped at five
candidates. First and last candidates are evaluated first and kept when
distinct and fitting; duplicate formatted labels, labels whose anchor cannot
fit the viewBox, and interior labels whose estimated text box overlaps a kept
label box are omitted deterministically. No text element is placed inside the
plot rectangle `[plot_left, 760] x [baseline - 100, baseline]`; headers and
metadata stay above the plot, y ticks stay left of `plot_left`, and x ticks
stay below `baseline`.

Palette and stroke values are fixed constants (`#ffffff` background, `#4c72b0`
samples, `#dd8452` moving-average polyline with stroke width 2, `#333333`
axes, `#000000` command and tick text, `#333333` metric and metadata text).
The document contains no `<script>`, external links, external images, CSS
imports, embedded or referenced fonts, runtime-generated IDs, timestamps, or
random values, and ends with a newline. Identical input and options produce
byte-identical SVG bytes. Under `--reference-metrics`, progression SVG/HTML
panel metric labels and default titles use the table axis label, and sample
values and y tick values use display-unit values; a user `--title` still
overrides the title.

### Whisker statistics

`--whisker` computes box-and-whisker statistics over a command's `N` samples
`v(1..N)` in measurement order. The samples are sorted ascending to
`s(1) <= ... <= s(N)`. Quartiles use Hyndman-Fan type 7 linear interpolation,
the rule used by NumPy and matplotlib: for `p` in `{0.25, 0.5, 0.75}`,
`h = 1 + (N - 1) * p`, `k = floor(h)`, and `fraction = h - k`; the quantile is
`s(k) + fraction * (s(k + 1) - s(k))` when `k < N`, and `s(N)` when `k == N`.
The median equals the summary `Median` for the same samples.

`IQR = Q3 - Q1`. The lower fence is `Q1 - 1.5 * IQR` and the upper fence is
`Q3 + 1.5 * IQR`. The lower whisker is the smallest sample value at or above
the lower fence; the upper whisker is the largest sample value at or below the
upper fence. Fliers are sample values strictly below the lower fence or strictly
above the upper fence, listed in ascending order. All-equal samples give
`Q1 = median = Q3 = lower whisker = upper whisker = value` with no fliers.

| Samples | Q1 | Median | Q3 | IQR | Lower fence | Upper fence | Lower whisker | Upper whisker | Fliers |
|---|---|---|---|---|---|---|---|---|---|
| `[1,2,3,4,5]` | `2` | `3` | `4` | `2` | `-1` | `7` | `1` | `5` | none |
| `[1,2,3,4,100]` | `2` | `3` | `4` | `2` | `-1` | `7` | `1` | `4` | `100` |
| `[1,2]` | `1.25` | `1.5` | `1.75` | `0.5` | `0.5` | `2.5` | `1` | `2` | none |
| `[5,5]` | `5` | `5` | `5` | `0` | `5` | `5` | `5` | `5` | none |
| `[7]` | `7` | `7` | `7` | `0` | `7` | `7` | `7` | `7` | none |
| `[-5,-4,-3]` | `-4.5` | `-4` | `-3.5` | `1` | `-6` | `-2` | `-5` | `-3` | none |

Terminal whisker statistics and flier values keep the ASCII
17-significant-digit scientific notation of the terminal chart blocks; terminal
summary tables use the human-readable format in
[Output and statistics](#output-and-statistics).
Whisker SVG metadata prints only `samples=<N> fliers=<K>` and omits statistic
and flier-value text; its per-panel value-axis tick labels use fixed decimal
notation with unit suffixes as described in SVG whisker output below. Under
`--reference-metrics`, whisker statistics
and fliers use display-unit samples (MiB for memory), and SVG/HTML metric
labels and default titles use the table axis label; whisker SVG axis values are
the same display-unit values and derive their unit suffix from that metric
label.

### Terminal whisker output

Without `--sort-by`, `--whisker` prints after each command's summary table and
optional histogram and progression charts. With `--sort-by median`, each file
prints summaries and non-whisker charts in input result order, then its whisker
sections in stable ascending type-7 median order; each header retains the
original input command index. A panel contains:

```text
  Whisker for Command 1 (samples=5):
    min=1.000000E+000 q1=2.000000E+000 median=3.000000E+000
    q3=4.000000E+000 max=5.000000E+000
    lower_whisker=1.000000E+000 upper_whisker=5.000000E+000
    iqr=2.000000E+000
    fliers=0 none
    plot [<------========|========------->]
```

For `[1,2,3,4,100]` the flier line is `    fliers=1 1.000000E+002` and the
plot line is `    plot [|..............................x]`.

The header names the command index and sample count. With `--labels`, the
header becomes `  Whisker for Command N: <label> (samples=...):` with the raw
label text, retaining the original input command index under `--sort-by median`
and that command's label; stat, flier, and plot lines and line counts stay
unchanged. The following lines print
`min`, `q1`, `median`, `q3`, `max`, `lower_whisker`, `upper_whisker`, `iqr`,
the flier count and ascending flier values (`none` when zero), and one
32-column horizontal plot. Each value maps to column
`min(31, max(0, floor((value - min) / (max - min) * 31)))`, or column 0 when
`max <= min`. Markers are `.` background, `-` whisker span between the whisker
endpoints, `=` box from Q1 to Q3, `<` lower whisker endpoint, `>` upper whisker
endpoint, `x` flier, and `|` median. Markers overwrite in increasing precedence:
whisker span `-`, box `=`, lower endpoint `<`, upper endpoint `>`, flier `x`,
median `|`. When both endpoints share a column, `>` overrides `<`.

Flier values wrap onto continuation lines with six-space indentation so every
line is at most 80 columns. Output is ASCII-only and independent of locale,
host, terminal width, and time; repeated runs produce byte-identical output.

### SVG whisker output

`--whisker --svg FILE` writes one SVG document with an XML declaration,
`xmlns`, explicit `width`, `height`, and `viewBox`, a `<title>`, a background
rectangle, and one stacked `<g>` panel per command. Panels follow input result
order by default and stable ascending type-7 median order with `--sort-by
median`; each panel's command number is its 1-based panel position in output
order. Each panel contains the XML-escaped command display name at x 40, y
top + 24 in font size 14; the XML-escaped metric label at x 40, y top + 44 in
font size 12; one metadata line `samples=<N> fliers=<K> shared scale` at x 40,
y top + 66 in font size 10 with fill `#333333`; when a populated panel has an
omitted whisker side, one collapse annotation `<text>` at x 40, y top + 84 in
font size 10 with fill `#333333`; a baseline `<line>`, a vertical value-axis
`<line>`, fixed-decimal value tick `<text>` labels, a box `<rect>` spanning Q1
to Q3 with an 8px minimum display height, visible whisker and end-cap `<line>`
elements, a median `<line>` at the true median y, and one `<circle>` per flier
in ascending flier order. Whisker statistics, `min`, `q1`, `median`, `q3`,
`max`, `lower_whisker`, `upper_whisker`, `iqr`, and `flier_values` text are not
emitted in whisker SVG; exact whisker statistics and flier values remain in
terminal whisker output. `--summary-json` keeps its existing per-command
summary and percentile fields; its `p25`, `p75`, and `iqr` correspond to Q1,
Q3, and IQR, and it has no whisker block, lower or upper whisker values, or
fliers. A populated panel contains 7 `<line>` elements when both whisker sides
are visible, 5 when one side is visible, and 3 when both sides are omitted; an
empty panel (`sample_count = 0`) contains two `<line>` elements (baseline and
value axis) and no annotation. The document has one background `<rect>`, one
box `<rect>` per populated panel, and one `<circle>` per flier.

All panels share one vertical value scale computed from the global minimum and
global maximum of all sample values across the input file's commands with
samples. Each panel metadata line states `shared scale` so the between-command
comparison basis is visible; one shared scale matches a single-axes boxplot and
keeps a 2x median difference visible across panels. Panel height is 240 units
with the first panel top at 50, the total height is
`50 + max(1, command_count) * 240 + 20`, plot right is 760, plot height is 100,
and baseline is top + 200 (plot top is top + 100). For global minimum `gmin`,
global maximum `gmax`, and `span = gmax - gmin`, a value `v` maps to
`offset = clamp(floor((v - gmin) / span * 100), 0, 100)` and
`y = baseline - offset` when `span > 0`; when `span <= 0`, every marker and
tick uses the vertical midpoint `y = baseline - 50`.

Each panel draws a vertical value axis at x `plot_left` from
`baseline - 100` to `baseline` and a horizontal baseline from `plot_left` to
760, both with stroke `#333333` and stroke width 1. When at least one command
has samples and `span > 0`, the panel has five evenly spaced candidate ticks at
`value_k = gmin + span * k / 4` for `k = 0..4`, each mapped through the shared
scale. When at least one command has samples and `span <= 0`, the panel has one
candidate tick for the shared value at midpoint `y = baseline - 50`. When no
command has samples, no value ticks are emitted. Tick labels are right-aligned
at x `plot_left - 6` with `text-anchor="end"`, font size 10, fill `#000000`,
and y `tick_y + 3`. Label values use fixed decimal notation with trailing zeros
trimmed. Raw `time_*` metrics and bracketed `[s]` labels use `s` ticks; when the
metric unit string is exactly `s` and `max(abs(gmin), abs(gmax)) < 1.0`, every
tick is converted to milliseconds: the seconds value is rounded to four
fractional digits (the existing fixed-decimal seconds precision), scaled by
1000, formatted with up to one fractional digit and trailing zeros trimmed, and
suffixed ` ms` (for the demo fixture `50.9 ms`, `63.6 ms`, `76.2 ms`,
`88.8 ms`, `101.4 ms`). Values at or above 1 s stay in `s`. Raw
`memory_peak_resident` appends `B`, a bracketed unit token in the metric label
such as `[MiB]` is used verbatim without brackets (so `--reference-metrics`
labels supply `s` for time and `MiB` for memory), and other metrics such as
counters have no suffix; these non-time units are never rescaled. Zero span uses
the single midpoint tick under the same scaling rule.

The left gutter is reserved from the widest generated candidate tick label:
`plot_left = min(300, max(40, 12 + 6 * max_label_len + 6))`, keeping the value
axis at or left of x 300 and separate from the box at x 368. Candidate labels
are checked against the same deterministic character-width estimate used by
histogram SVG. Candidate labels whose estimated text box would start left of
x 0 are omitted rather than clipped, duplicate formatted labels are dropped,
and a label whose estimated box overlaps a previously kept tick label box is
dropped. Lower and upper endpoint candidates are evaluated first and kept when
they are distinct and fit; interior candidates follow in ascending value
order. A label wider than the gutter is omitted rather than clipped.

The box is centered at x 400 with width 64 (x 368 to 432). End caps span x 384
to 416 (width 32, strictly narrower than the box) with
`stroke="#333333" stroke-width="2"`. Whisker endpoints, caps, median, ticks,
and flier y coordinates use the true mapped values for Q1, Q3, lower whisker,
upper whisker, median, and fliers. The box rectangle starts at
`min(y(Q1), y(Q3))` with height `abs(y(Q1) - y(Q3))`; when that height is less
than 8px, the rectangle uses an 8px minimum display height centered on the true
midpoint `(y(Q1) + y(Q3)) / 2` and is clamped to the plot area
`[baseline - 100, baseline - box_height]`. This 8px floor is a display floor
only and does not change whisker statistics or the true median, whisker, cap,
tick, or flier coordinates.

A populated panel emits its elements in this order: box `<rect>` with
`fill="#4c72b0" stroke="#333333" stroke-width="1"`, visible whisker `<line>`
elements at x 400 with `stroke="#666666" stroke-width="1"` from the displayed
box edge (`box_y` for the upper side, `box_y + box_height` for the lower side)
to the true whisker endpoint, visible cap `<line>` elements at the true
`y(lower whisker)` and `y(upper whisker)`, the median `<line>` at the true
`y(median)` from x 368 to 432 with `stroke="#000000" stroke-width="2"`, and
flier `<circle>` elements. A whisker side is visible only when its true
endpoint maps at least 2px beyond the displayed box edge: the upper side is
visible when `y_high <= box_y - 2`, and the lower side is visible when
`y_low >= box_y + box_height + 2`. When a side is not visible, both its whisker
`<line>` and its cap `<line>` are omitted, and one annotation `<text>` is
emitted at x 40, y top + 84 in font size 10 with fill `#333333`: both sides
omitted uses `Whiskers equal quartiles; stems omitted`; lower side omitted only
uses `Lower whisker equals quartile; stem omitted`; upper side omitted only
uses `Upper whisker equals quartile; stem omitted`. Both sides visible emits
no annotation, and an empty panel emits no annotation. Drawing the box before
the whiskers keeps nonzero true whisker stems visible over the box fill, and
drawing the median after the caps keeps the black median over the cap center
while the narrower caps remain within the box width. Each flier `<circle>` has
radius 3 at `cy = y(flier)` with a deterministic horizontal spread at
`cx = 448 + offset`, cycling offsets `0`, `+10`, `-10` by ascending flier index
(`i = 1` uses 448, `i = 2` uses 458, `i = 3` uses 438, repeating). Every flier
circle lies outside the box x range 368 to 432 (the leftmost circle edge is
x 435 for `cx = 438`). Because the offset pattern repeats every three fliers,
more than three fliers at the same y coordinate can overlap.

Palette and stroke values are fixed constants (`#ffffff` background, `#4c72b0`
box fill, `#dd8452` flier fill, `#333333` axes, box outline, and caps,
`#666666` whisker stems, `#000000` command text and median line). The document
contains no `<script>`, external links, external images, CSS imports, embedded
or referenced fonts, runtime-generated IDs, timestamps, or random values, and
ends with a newline. Identical input and options produce byte-identical SVG
bytes. With `--labels`, each panel's command label is the label for the command
in that panel's output position, XML-escaped and control-byte filtered in
`Command N: <label>`; under `--sort-by median` the label follows its command
into sorted panel order, and box, whisker, flier, geometry, metric, metadata,
annotation, and title text stay unchanged. With `--title`, the SVG `<title>` is
the XML-escaped title text and the remaining geometry and text stay unchanged.
Under `--reference-metrics`, panel metric labels and default titles use the
table axis label, tick values use the scaled display-unit samples, and tick
units follow the metric label as described above.

### Comparison data validation

`--comparison` requires all input files to resolve to the same selected metric
name: the explicit `--metric` value when given, or identical `primary_metric`
values across files when `--metric` is absent. A metric mismatch exits 1 with
an `Error:` diagnostic on stderr, empty stdout, and no SVG or HTML file
written. Every input file must also contain the same number of commands and
identical display-name lists in the same order; a result display name is its
optional string `name` when present and its `command` string when `name` is
absent. A count, order, or display-name mismatch exits 1 with an `Error:`
diagnostic on stderr, empty stdout, and no SVG or HTML file written. Two files
whose raw `command` strings differ but whose display names match are accepted
and labelled with the display names; two files whose raw `command` strings
match but whose display names differ are rejected. The comparison value for command `c` and file `f` is
the mean of command `c`'s selected metric values in file `f`, matching that
command's summary `Mean`. Existing file, JSON, schema, metric, and value errors
keep exit status 1. All validation completes before any SVG or HTML file is
written and before any stdout output.

### Terminal comparison output

`--comparison` prints one blank line after the last per-file section, then a
deterministic comparison section. For two input files `c1.json` and `c2.json`
with commands `echo one` and `echo two` and means 2 and 20 in `c1.json` and 4
and 40 in `c2.json`, the section is exactly:

```text
Comparison (metric: time_wall_clock):
  Command 1: echo one
    c1.json  2.0000000000000000E+000 |##......................................
    c2.json  4.0000000000000000E+000 |####....................................
  Command 2: echo two
    c1.json  2.0000000000000000E+001 |####################....................
    c2.json  4.0000000000000000E+001 |########################################
```

The header names the shared metric. Under `--reference-metrics`, the header
prints the table axis label and all means and bars use display-unit values
(MiB for memory); raw metric names remain in validation diagnostics. Without
the flag the raw metric name and base-unit values remain unchanged. For each command in file order, a line
names the command index and command display name, then one row per input file in
argument order prints the input path as given (or the supplied
`--benchmark-names` label when set), the command's mean in ASCII scientific
notation identical to summary `Mean`, and a 40-column bar field.
The global maximum is the largest mean across all commands and files. If the
global maximum is greater than zero, a positive mean has bar width
`min(40, max(1, floor(mean / global_max * 40)))`; a mean at or below zero has
width 0; if the global maximum is at or below zero, every bar has width 0. The
bar field is `width` `#` characters padded with `.` to 40 columns. Bar markers,
numbers, and labels are ASCII, and output is deterministic across repeated
runs, locale, host, and terminal width. The command text and file label are
printed verbatim, so rows with long labels or raw non-ASCII command or label
bytes are not capped at 80 columns.

### SVG comparison output

`--comparison --svg FILE` writes one self-contained SVG document for one or
more input files. The document contains an XML declaration, `<svg>` with
`xmlns`, explicit `width`, `height`, and `viewBox`, a `<title>` naming the
metric, a background rectangle, and one stacked `<g>` panel per command in file
order. Each panel contains the XML-escaped command display name at x 40, y
top + 24 in font size 14; the XML-escaped metric label at x 40, y top + 44 in
font size 12; a subtitle `files=N metric=<metric>` at x 40, y top + 60 in font
size 10; one text line `f: <label>` per input file at x 40, y
`top + 78 + (f - 1) * 14` in font size 10; a horizontal baseline `<line>`, a
vertical value-axis `<line>`, fixed-decimal y-axis tick labels, one `<rect>`
bar per input file in argument order, and one fixed-decimal bar label per bar.
Default file lines use the input file basename (`file_basename`: the substring
after the last `/` unless the path ends in `/`, otherwise the raw path); with
`--benchmark-names`, file lines use the supplied labels verbatim. Both forms
pass through the XML escaper. The title is `hyperfart-plot comparison: <metric>`
by default, or the escaped `--title` text when `--title` is set. Under
`--reference-metrics`, the default title, panel `Metric:` label, and `metric=`
subtitle use the table axis label, and bars and bar labels use display-unit
values; `--title` still overrides the title.

All panels share one vertical value scale computed from all command means across
all files. For global minimum mean `gmin` and global maximum mean `gmax`, define
`low = min(0, gmin)`, `high = max(0, gmax)`, and `span = high - low`. A value
`v` maps to `offset = clamp(floor((v - low) / span * 100), 0, 100)` and
`y = baseline - offset` when `span > 0`; when `span <= 0`, every mapped value is
`y = baseline`. Each bar spans from `y(0)` to `y(mean)`, with rectangle `y`
`min(y(0), y(mean))` and height `abs(y(mean) - y(0))`. When `span > 0`, each
panel has five evenly spaced candidate y ticks at `value_k = low + span * k / 4`
for `k = 0..4`; when `span <= 0`, one tick `0` with the metric unit suffix is
drawn at `baseline`. Tick labels use fixed decimal notation with unit suffixes,
are right-aligned at x `plot_left - 6` with `text-anchor="end"`, font size 10,
fill `#000000`, and y `tick_y + 3`. The left gutter is
`plot_left = min(300, max(40, 12 + 6 * max_label_len + 6))`; candidate labels
whose estimated box starts left of x 0, duplicate formatted labels, and labels
overlapping a previously kept y tick label box are omitted rather than clipped,
with lower and upper endpoints evaluated first.

The SVG width is 800, plot right is 760, the first panel top is 50, plot height
is 100, and for `N` input files file map lines have y
`top + 78 + (f - 1) * 14`, the axis baseline is `top + 78 + N * 14 + 100`,
footer is 24, and panel height is `78 + N * 14 + 100 + 24 = 202 + 14 * N`. The
document height is `50 + C * panel_height + 20` for `C` commands. Each panel
draws a horizontal baseline from `plot_left` to 760 and a vertical axis at
`plot_left` from `baseline - 100` to `baseline`, both stroke `#333333`, width 1.
Bar x-slot geometry uses integer arithmetic:
`slot_width = max(1, plot_width / max(1, N))`,
`bar_width = max(1, (slot_width * 3) / 4)`, and
`bar_x = plot_left + (f - 1) * slot_width + (slot_width - bar_width) / 2`,
clamped to `[plot_left, 760 - bar_width]`. Bar labels are
`f: <value>[ unit]` with the 1-based file index and fixed-decimal display value
plus the metric unit suffix, placed centered under each bar at
`x = bar_x + bar_width / 2`, `y = baseline + 14`, font size 9, fill `#000000`,
and `text-anchor="middle"`. Bars are processed left to right; a bar label is
omitted when its estimated text box crosses the viewBox or overlaps a kept y
tick label or an earlier kept bar label, so crowded panels drop labels instead
of clipping or overlapping text. No text element is placed inside the plot
rectangle `[plot_left, 760] x [baseline - 100, baseline]`.

For the two-file, two-command `time_wall_clock` fixture with means 2 and 4 in
`c1.json` and 20 and 40 in `c2.json`, y tick labels are `0 s` through `40 s`,
so `plot_left` is 42 and `plot_width` is 718; the SVG height is 530, panel
baselines are 256 and 486, `slot_width` is 359, `bar_width` is 269, and bar x
positions are 87 and 446. The bars are `(x=87, y=251, height=5)`,
`(x=446, y=246, height=10)`, `(x=87, y=436, height=50)`, and
`(x=446, y=386, height=100)` with bar labels `1: 2 s`, `2: 4 s`, `1: 20 s`,
and `2: 40 s`. A per-command scale for the first command would place its first
bar at `y=206, height=50`, which the shared scale does not do. For means `-3`
and `0` with `N=2`, y tick labels up to `-2.25 s` make `plot_left` 60 and
`plot_width` 700, `slot_width` 350, `bar_width` 262, and bar x positions 104 and
454; each panel baseline is 256, `low=-3`, `high=0`, `span=3`, `y(0)=156`; the
negative bar is `(x=104, y=156, height=100)` and the zero bar is
`(x=454, y=156, height=0)`. When all means are zero, `span=0` emits one `0 s`
tick at the baseline, gives `plot_left` 40 and `plot_width` 720, and maps every
bar to `y=256, height=0` at bar x positions 85 and 445 with width 270.

Palette and stroke values are fixed constants (`#ffffff` background, `#4c72b0`
bars, `#333333` axes, `#000000` text). Display-name, metric, and file-label text
use the same XML escaper as the other SVG charts, including U+FFFD replacement
of disallowed C0 control bytes. The document contains no `<script>`, external
links, external images, CSS imports, embedded or referenced fonts,
runtime-generated IDs, timestamps, or random values, and ends with a newline.
Identical input and options produce byte-identical SVG bytes.

### Parametrized data validation

`--parametrized` accepts one or more input files. All input files must resolve to
the same selected metric name: the explicit `--metric` value when given, or
identical `primary_metric` values across files when `--metric` is absent. Every
result in every input file must have a `parameters` member with exactly one
parameter member and a finite numeric value in the accepted grammar described
under [Supported JSON scope](#supported-json-scope), and every result must use
the same parameter name. A metric mismatch or parameter-name mismatch exits 1
with an `Error:` diagnostic on stderr, empty stdout, and no SVG or HTML file
written. With `--log-x`, every parameter value in every result of every file
must also be finite and strictly greater than zero; otherwise the program exits
1 with an `Error:` diagnostic naming the result, file, and parameter, empty
stdout, and no SVG or HTML file written. Without `--log-x`, zero and negative
parameter values are accepted with the linear x mapping. With `--log-y` or
`--log-time`, every result's lower errorbar bound `mean - stddev` and upper
errorbar bound `mean + stddev` in every file must also be finite and strictly
greater than zero; otherwise the program exits 1 with an `Error:` diagnostic
naming the result, file, parameter, and metric, empty stdout, and no SVG or HTML
file written. Without `--log-y`/`--log-time`, zero and negative y values and
bounds are accepted with the linear y mapping. Each result becomes
one point: its parameter value, the selected
metric mean, and the selected metric standard deviation matching the summary
`Mean` and `StdDev` (`0.0` for one sample). The reference script passes a null
summary standard deviation as `float("nan")` to the errorbar plot;
`hyperfart-plot` uses `0.0` for one sample. Duplicate parameter values within a
file are allowed, and raw command strings may differ across results and files;
labels use result display names. All
parameter, metric, and document validation completes before any SVG or HTML
file is written and before any stdout output. Hyperfart JSON exports without a
`parameters` member are rejected in this mode. `--titles` validation for
option syntax, `--parametrized` requirement, and input file count completes
before input files are read, and a `--titles` title replaces only the
parametrized `File:` panel label while parameter, metric, parameter-name, and
display-name validation and output stay unchanged.

### Terminal parametrized output

`--parametrized` prints one blank line after the last per-file section, or after
the comparison section when `--comparison` is also set, then a parametrized
section. For two files `a.json` and `b.json` whose points are `p=1 mean=10
stddev=1`, `p=2 mean=20 stddev=2`, `p=2 mean=30 stddev=3`, and `p=4 mean=40
stddev=4` (samples `[9,10,11]`, `[18,20,22]`, `[27,30,33]`, and `[36,40,44]`
with parameter name `p` and metric `time_wall_clock`), the section is exactly:

```text
Parametrized (parameter: p, metric: time_wall_clock):
  File: a.json
    Command 1: a-one
      parameter=1.000000E+000 mean=1.000000E+001 stddev=1.000000E+000
      plot [*-..............................]
    Command 2: a-two
      parameter=2.000000E+000 mean=2.000000E+001 stddev=2.000000E+000
      plot [.......--*--....................]
  File: b.json
    Command 1: b-one
      parameter=2.000000E+000 mean=3.000000E+001 stddev=3.000000E+000
      plot [...............---*---..........]
    Command 2: b-two
      parameter=4.000000E+000 mean=4.000000E+001 stddev=4.000000E+000
      plot [.......................----*----]
```

The header names the parameter name and shared metric. Under
`--reference-metrics`, the header and SVG metric label use the table axis
label, and means, standard deviations, and y bounds use display-unit values;
log-y validation uses the scaled bounds while error diagnostics keep raw
metric names. For each input file in
argument order a `File:` line names the path as given, or the raw supplied
`--titles` title when that option is set, then for each result in
file order a `Command N:` line naming the result display name, a data line with
the parameter value, mean, and standard deviation in ASCII scientific notation,
and a 32-column plot. The
terminal plot uses one shared vertical scale across all results and files:
`y_min` is the minimum of `mean - stddev` and `y_max` is the maximum of `mean +
stddev`. A value `v` maps to column
`min(31, max(0, floor((v - y_min) / (y_max - y_min) * 31)))`, or column 0 when
`y_max <= y_min`. For each result the plot draws `-` from the column of `mean -
stddev` through the column of `mean + stddev`, then `*` at the column of `mean`
(the `*` wins on collision); other columns are `.`. Output markers, numbers, and
labels are ASCII and deterministic across repeated runs, locale, host, and
terminal width. Paths and display names are printed verbatim, so lines containing long paths or
raw non-ASCII display-name or path bytes are not capped at 80 columns.
`--log-x` leaves terminal parametrized output byte-identical: the 32-column plot
is the shared metric mean ± stddev scale described above, which has no parameter
x axis, and parameter values are printed as text. With `--log-x`,
`--parametrized` still validates that every parameter is positive before any
output.
With `--log-y` or `--log-time`, each of the three values `mean - stddev`,
`mean + stddev`, and `mean` maps to a column with the shared global `y_min` and
`y_max` and
`column = clamp(floor((log(v) - log(y_min)) / (log(y_max) - log(y_min)) * 31), 0, 31)`
when `y_max > y_min` and `v`, `y_min`, and `y_max` are finite and strictly
positive, using the natural-log intrinsic (the ratio is base-independent); when
`y_max <= y_min` the column is 0. If the renderer receives a non-positive or
non-finite `v`, `y_min`, or `y_max`, it avoids evaluating `log` of a
non-positive value and falls back to the linear clamped formula; the CLI already
rejects non-positive or non-finite bounds with exit 1 before rendering. For
`y_min=1` and `y_max=100`, values `1`, `10`, and `100` map to columns `0`, `15`,
and `31`. Only the `-` spans and `*` column change; header text,
parameter/mean/stddev text, labels, and the 32-column width stay unchanged.
Unlike `--log-x`, terminal parametrized output changes under
`--log-y`/`--log-time` because its columns use the shared metric mean ± stddev
scale.

### SVG parametrized output

`--parametrized --svg FILE` writes one self-contained SVG document for one or
more input files. The document contains an XML declaration, `<svg>` with
`xmlns`, explicit `width`, `height`, and `viewBox`, a `<title>` naming the
parameter and metric as `hyperfart-plot parametrized: <parameter> vs <metric>`,
a background rectangle, and one stacked `<g>` panel per input file in argument
order. Under `--reference-metrics`, the SVG title and panel metric label use
the table axis label and point means, standard deviations, and y bounds are
display-unit values. Each panel contains the XML-escaped file text
`File: <label>` at x 40, y top + 24 in font size 14, where `<label>` is the
`--titles` title verbatim when set and otherwise the input file basename
(`file_basename`); the text `Parameter: <parameter> Metric: <metric>` at x 40,
y top + 44 in font size 12; a counts-only metadata line `points=<N>` at x 40,
y top + 66 in font size 10 with fill `#333333`; a horizontal baseline `<line>`,
a vertical value-axis `<line>`, fixed-decimal y-axis tick labels,
fixed-decimal x-axis parameter tick labels, and for each result one vertical
errorbar `<line>` from `mean - stddev` to `mean + stddev`, two horizontal cap
`<line>` elements at the errorbar ends, and one `<circle>` at `(parameter,
mean)` with radius 3. The old scientific `x_min`/`x_max`/`y_min`/`y_max`
subtitle and the per-point `parameter=... mean=... stddev=... command=...` text
elements are removed from parametrized SVG; exact point values and command
display names remain in terminal parametrized output and the `--summary-json`
parametrized block.

All panels share one horizontal scale across all files: `x_min` and `x_max` are
the minimum and maximum parameter values across all results. With
`plot_left` and `plot_width = 760 - plot_left`, a parameter `p` maps to
`x = plot_left + clamp(floor((p - x_min) / (x_max - x_min) * plot_width), 0,
plot_width)` when `x_max > x_min`, and to the horizontal midpoint
`plot_left + plot_width / 2` when `x_max <= x_min`. With `--log-x`, the same
shared global `x_min` and `x_max` are used and a positive parameter `p` maps to
`x = plot_left + clamp(floor((log(p) - log(x_min)) / (log(x_max) -
log(x_min)) * plot_width), 0, plot_width)` when `x_max > x_min` and `p`,
`x_min`, and `x_max` are positive, using the natural-log intrinsic (the ratio
is base-independent); when `x_max <= x_min` it keeps the midpoint. If the
renderer receives a non-positive `p`, `x_min`, or `x_max`, it avoids evaluating
`log` of a non-positive value and falls back to the linear clamped mapping; the
CLI already rejects non-positive parameters with exit 1 before rendering.

All panels share one vertical scale across all files: `y_min` is the minimum of
`mean - stddev` and `y_max` is the maximum of `mean + stddev` across all
results. A value `v` maps to
`offset = clamp(floor((v - y_min) / (y_max - y_min) * 100), 0, 100)` and
`y = baseline - offset` when `y_max > y_min`, and to the vertical midpoint
`baseline - 50` when `y_max <= y_min`. Errorbar endpoints use `y(mean -
stddev)` as `y1` and `y(mean + stddev)` as `y2`; the two caps have y
coordinates `y(mean - stddev)` and `y(mean + stddev)`. Cap half-width is 5,
clamped to `[plot_left, 760]`, so caps span `[max(plot_left, x - 5),
min(760, x + 5)]`. All plot geometry stays within x `plot_left` to 760 and y
`baseline - 100` to `baseline`. With `--log-y` or `--log-time`, the same shared
`y_min` and `y_max` are used and a finite positive value maps through
`offset = clamp(floor((log(v) - log(y_min)) / (log(y_max) - log(y_min)) *
100), 0, 100)` when `y_max > y_min`; when `y_max <= y_min` it keeps the midpoint.
If the renderer receives a non-positive or non-finite `v`, `y_min`, or `y_max`,
it falls back to the linear clamped mapping; the CLI rejects non-positive or
non-finite bounds with exit 1 before rendering.

Panel height is 240 units with the first panel top at 50, the total height is
`50 + max(1, file_count) * 240 + 20`, plot right is 760, plot height is 100, and
baseline is top + 200 (plot top is top + 100). The left gutter is
`plot_left = min(300, max(40, 12 + 6 * max_label_len + 6))` and
`plot_width = 760 - plot_left`. Each panel draws a horizontal baseline from
`plot_left` to 760 and a vertical axis at `plot_left` from `baseline - 100` to
`baseline`, both stroke `#333333`, width 1. When `y_max > y_min`, y-axis ticks
use five candidate values evenly spaced in linear space, or in log space
`exp(log(y_min) + (log(y_max) - log(y_min)) * k / 4)` for `k = 0..4` when
`--log-y`/`--log-time` is set and both bounds are positive and finite; each
candidate maps through the y mapping and is formatted in fixed decimal with the
metric unit suffix. When `y_max <= y_min`, one midpoint y tick is emitted at
`baseline - 50` for `y_min`. When `x_max > x_min`, x-axis ticks use five
candidate parameter values at equal fractions `k / 4` in linear space, or in
log space `exp(log(x_min) + (log(x_max) - log(x_min)) * k / 4)` when `--log-x`
is set and both bounds are positive and finite, mapped through the x mapping;
when `x_max <= x_min`, one midpoint tick is emitted for `x_min`. X tick labels
use fixed decimal notation with no unit suffix, are centered at the mapped x
with `histogram_svg_anchor` edge anchoring, and are placed at `y = baseline +
16`, font size 10, fill `#000000`. Y tick labels are right-aligned at
`plot_left - 6` with `text-anchor="end"`, font size 10, fill `#000000`, and
`y = tick_y + 3`. For both axes, candidate labels whose estimated text box
starts left of x 0, duplicate formatted labels, and labels whose estimated box
overlaps a previously kept label box are omitted rather than clipped; endpoints
are evaluated first, then interior candidates. No text element is placed inside
the plot rectangle `[plot_left, 760] x [baseline - 100, baseline]`.

For the two-file fixture above (`p=1,2,2,4`, means 10, 20, 30, 40, standard
deviations 1, 2, 3, 4, `time_wall_clock`), the y range is 9 to 44 and the
widest y tick label `17.75 s` gives `plot_left=60` and `plot_width=700`; the SVG
height is 550 and the panel baselines are 250 and 490. The point coordinates
are `(60, 248)`, `(293, 219)`, `(293, 430)`, and `(760, 402)` with errorbars
`(60, 250)-(60, 245)`, `(293, 225)-(293, 213)`,
`(293, 439)-(293, 422)`, and `(760, 413)-(760, 390)`; the first caps clamp to
x 60..65 and the last caps clamp to x 755..760. A per-file scale would place
`p=2` at x=760 in the first file and at x=60 in the second file, and would
place the first file's second mean at y=166 instead of 219; the shared scale
places both `p=2` points at x=293. For a one-sample result `p=5 mean=7
stddev=0`, the y tick label `7 s` gives `plot_left=40` and `plot_width=720`,
`x_max <= x_min` and `y_max <= y_min` map to the midpoints, giving a zero-height
errorbar `(400, 200)-(400, 200)`, caps from x=395 to x=405 at y=200, and circle
`(400, 200)` with SVG height 310. With `--log-x` and `x_min=1`, `x_max=100`,
`p=1`, `10`, and `100` map to x `plot_left`, `plot_left + plot_width / 2`, and
760; with `--log-y` and `y_min=1`, `y_max=100`, values `1`, `10`, and `100`
map to offsets `0`, `50`, and `100` or `y=baseline`, `baseline - 50`, and
`baseline - 100`, with log-spaced y tick labels. Log-axis flags change axis
ticks and labels as well as coordinates, and wider log y tick labels can widen
`plot_left`, shifting all x positions in the panel. Terminal parametrized
output and `--summary-json` remain unchanged; HTML embeds the same SVG as
`--svg`.

Palette and stroke values are fixed constants (`#ffffff` background, `#4c72b0`
points, `#333333` error bars and axes, `#000000` panel and tick text, `#333333`
metadata text). File labels, supplied titles, metric, parameter name, and tick
text use the same XML escaper as the other SVG charts, including U+FFFD
replacement of disallowed C0 control bytes. The document contains no `<script>`,
external links, external images, CSS imports, embedded or referenced fonts,
runtime-generated IDs, timestamps, or random values, and ends with a newline.
Identical input and options produce byte-identical SVG bytes.

### HTML chart output

`--html FILE` writes one deterministic UTF-8 HTML5 document that embeds the
selected chart's SVG inline. The document contains no XML declaration. Its exact
lines use no indentation and are:

```text
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>...</title>
</head>
<body>
<svg ...>...</svg>
</body>
</html>
```

The `<title>` text names the chart and selected metric by default:
`hyperfart-plot histogram: <metric>`, `hyperfart-plot progression: <metric>`,
`hyperfart-plot whisker: <metric>`, `hyperfart-plot comparison: <metric>`, or
`hyperfart-plot parametrized: <parameter> vs <metric>`. Under
`--reference-metrics`, default titles and panel metric labels use the table
axis label and displayed values are display-unit values; `--title` still
overrides the title for histogram, progression, whisker, and comparison output. With `--title TEXT` on
histogram, progression, whisker, or comparison output, both the HTML document
`<title>` and the inline SVG `<title>` contain the escaped `TEXT` with no
prefix; parametrized output has no `--title` option. Title text uses the XML
escaper. The inline chart is the exact selected `--svg` chart content after
removing only its leading `<?xml version="1.0" encoding="UTF-8"?>` line and
following newline; the `<svg>` element and all chart content match the
corresponding `--svg` output byte for byte. With `--min`/`--t-min` or
`--max`/`--t-max`, the embedded histogram SVG uses the same effective-range
bins, excluded samples, and counts as terminal and SVG histograms, and its x
ticks show the effective range endpoints; with `--log-count` the embedded SVG
uses the same logarithmic bar heights and y tick positions as `--svg`. With
`--log-x` or `--log-y`/`--log-time`, the embedded parametrized SVG uses the
same log-axis tick labels, tick positions, gutter geometry, and point
coordinates as `--svg`. The document contains no `<script>`,
`<link>`, `<img>`, `<iframe>`, external references beyond the SVG `xmlns` URL,
CSS imports, `url(`, `font-family`, runtime IDs, timestamps, or random values,
and ends with a newline. Identical input and options produce byte-identical
HTML bytes independent of locale and host.

### XML escaping and control characters

SVG text in histogram, progression, whisker, comparison, and parametrized output
escapes `&`, `<`, `>`, `"`, and `'` as `&amp;`, `&lt;`, `&gt;`, `&quot;`, and
`&apos;`. ASCII control bytes `0x00`-`0x08`, `0x0B`, `0x0C`, and `0x0E`-`0x1F`
are replaced with U+FFFD encoded as UTF-8 bytes `EF BF BD`; tab (`0x09`), line
feed (`0x0A`), and carriage return (`0x0D`) are preserved. This filtering applies
to every SVG text field that uses the escaper, including histogram,
progression, whisker, comparison, and parametrized display-name (or `command`
fallback), metric, path, parameter name, subtitle and label text, and
`--title` text. HTML `<title>` text uses the same
escaper, and the inline SVG preserves the escaped chart bytes. Raw non-ASCII
bytes are preserved without UTF-8 validation; that remains a known limit.

### Reference hyperfine script differences

`hyperfart-plot` keeps 11 deliberate divergences from the pinned hyperfine
2.0.0 reference scripts: 2 default-mode decisions and 9 accepted non-goal
divergences. The full matrix of reference script behavior, current behavior,
and decisions is in the
[compatibility matrix](compatibility.md#hyperfart-plot-reference-scripts).

Default-mode decisions:

- Without `--reference-metrics`, terminal summaries and charts use raw metric
  names as labels, values in base units (`memory_peak_resident` in bytes and
  hardware counters as raw counts), and accept any metric name present with a
  numeric value in every measurement, including names outside the reference
  10-entry table. Use `--reference-metrics` for the fixed 10-entry reference
  labels, `s`/`MiB` units, `1024**2` memory scaling, unscaled counters, and
  restriction of selected metric names to the table.
- Numeric summaries use aligned ASCII tables with 4-significant-digit
  human-readable values and unit suffixes instead of the reference 3-decimal
  range-line output: each command's table prints `Count`, `Mean`, `StdDev`,
  `Median`, `Min`, `Max`, `Ci95Lower`, `Ci95Upper`, and `Outliers` rows; with
  `--percentiles`, separate `P_05`, `P_25`, `P_75`, `P_95`, and `IQR` rows print
  instead of `P_05 .. P_95` and `P_25 .. P_75` range lines, and without
  `--percentiles` no percentile rows print; for commands after the first,
  `WelchT`, `WelchDf`, `WelchP`, and `CohensD` rows print. `--time-unit
  second|millisecond` changes only terminal time-summary unit conversion (` s`
  or ` ms` suffix, with millisecond values multiplied by 1000); it does not
  change chart bytes or summary JSON. Both defaults stay unchanged.

Accepted non-goal divergences:

- Interactive `plt.show()` and raster `-o`/`--output` images are not provided.
  Use deterministic terminal output, `--svg FILE`, or `--html FILE` instead.
- `--legend-location` is not provided. Terminal output prints one histogram
  per command, and SVG and HTML histogram output places one stacked panel per
  command.
- `--type` is not provided. Histograms use fixed bar rendering.
- `--parameter-name` is not provided. Parametrized mode infers parameter names
  from the input `parameters` objects, and the deprecated option is rejected
  as an unknown option with exit 2.
- Automatic histogram bins are not provided. Histograms use a fixed default of
  10 bins, and `--bins N` accepts an integer from 1 to 100.
- Reference argparse diagnostics and exit behavior, JSON schema strictness,
  and integer option bounds differ. Hyperfart prints lowercase `error:`
  diagnostics with exit 2 for CLI errors, including parse errors, option
  validation such as `--bins` 1..100 and `--moving-average-width`/`-w`
  1..10000, and unknown selected metric names under `--reference-metrics`;
  file read, JSON, schema, comparison, parametrized, log-axis, and SVG or
  HTML write errors print uppercase `Error:` and exit 1. See [Exit status and
  deferred work](#exit-status-and-deferred-work) for the full exit policy.
  The reference argparse behavior, unrestricted integers, and automatic
  `--bins` are not provided.
- The Welch significance verdict and two-benchmark-only mode are not provided.
  `WelchT`, `WelchDf`, `WelchP`, and `CohensD` print for every command after
  the first against the first command in the same file, with `N/A` when either
  sample has fewer than 2 values or the denominator is zero, and no `p < 0.05`
  verdict is printed.
- Parametrized one-sample standard deviation uses `0.0` instead of the
  reference `float("nan")` null error-bar value, so a single-sample parameter
  point prints and plots with zero standard deviation.

### Exit status and deferred work

Exit status is 0 on success; 1 on file read errors, malformed JSON, unsupported
schema, missing metrics, non-numeric values, non-string result `name` fields,
other document errors, comparison metric or display-name mismatches,
parametrized parameter, parameter-name, and
metric validation errors, non-positive or non-finite parametrized parameters
with `--log-x`, non-positive or non-finite parametrized y bounds with
`--log-y`/`--log-time`, or SVG, HTML, or summary JSON file open, write, or
close errors; and 2
on missing input files, unknown, duplicate, or incomplete options, duplicate
exact `--metric` names, unknown selected metric names under
`--reference-metrics` (every explicit `--metric` checked before input files are
read, or an omitted-metric file's `primary_metric` checked after that file
parses and before any stdout or chart file is written), repeated `--metric`
values combined with any chart selector or chart output, duplicate
`--reference-metrics`, invalid
`--bins` values, invalid, missing, empty, non-finite, or duplicate `--min`/`--t-min`
values, a `--min`/`--t-min` value greater than or equal to any command's data
maximum, `--min`/`--t-min` without an allowed histogram chart, invalid, missing,
empty, non-finite, or duplicate `--max`/`--t-max` values, a `--max`/`--t-max`
value less than or equal to any command's data minimum when no lower bound is
set, a `--min` value greater than or equal to `--max` when both bounds are set,
`--max`/`--t-max` without an allowed histogram chart, invalid
`--moving-average-width` or `-w` values, invalid `--sort-by`
values or `--sort-by` without `--whisker`, invalid, missing, empty, or duplicate
`--time-unit` values or `--time-unit` with any selected metric that does not
start with `time_`,
`--moving-average-width`, `-w`, or `--no-moving-average` without `--progression`,
`--bins` without an allowed histogram chart, duplicate `--log-count` or
`--log-count` without an allowed histogram chart, duplicate `--log-x` or
`--log-x` without `--parametrized`, duplicate `--log-y` or `--log-time` or
either alias without `--parametrized`, missing, empty, or duplicate `--labels`
values, empty comma-separated label elements or duplicate identical label
strings, a `--labels` count mismatch with the input result count, `--labels`
without an allowed histogram or whisker output, `--labels` with zero or
multiple input files, missing, empty, or duplicate `--benchmark-names` values,
empty comma-separated benchmark label elements or duplicate identical benchmark
label strings, a `--benchmark-names` count mismatch with the input file count,
`--benchmark-names` without `--comparison` output, missing, empty, or duplicate
`--titles` values, empty comma-separated title elements or duplicate identical
title strings, a `--titles` count mismatch with the input file count, zero
input files with `--titles`, `--titles` without `--parametrized` output,
invalid, missing, empty, or duplicate `--title` values, `--title` without `--svg` or `--html`, `--title` with
`--parametrized`, combining `--svg` and `--html`,
combining `--svg` or `--html` with two or more of `--histogram`,
`--progression`, `--whisker`, `--comparison`, and `--parametrized`, `--svg -`,
`--svg=-`, `--html -`, `--html=-`, missing, empty, duplicate, or `-` or `=-`
`--summary-json` values, or `--svg` or `--html` with zero or multiple
input files for histogram, progression, or whisker output, or zero input files
for comparison or parametrized output. Exit status 1 prints an `Error:`
diagnostic on stderr and no stdout output; exit status 2 prints a lowercase
`error:` diagnostic and usage on stderr. Processing validates duplicate `--metric` names during option parsing and
rejects two or more selected metrics with any chart selector or chart output
before reading inputs, validates all input files,
`--reference-metrics` explicit repeated `--metric` table membership before
reading inputs and each parsed file's omitted-metric `primary_metric` table
membership before output, `--time-unit` against every selected metric after all
inputs parse, histogram bounds when `--min`/`--t-min` or `--max`/`--t-max` is
set,
log-count and `--labels` chart eligibility, `--labels` single-input-file
scope, and `--titles` parametrized requirement and input-file count, and
`--benchmark-names` comparison requirement and input-file count
before reading inputs, `--labels` count against the parsed results before
output or chart writes, comparison and parametrized constraints when requested,
`--log-x` positive-parameter validation and `--log-y`/`--log-time` positive
y-bound validation after all inputs parse and before parametrized data
construction or chart writes, and writes any requested SVG or HTML file and
then any requested summary JSON file before printing, so a later file error, a
histogram range failure, a `--labels` count mismatch, a comparison or
parametrized mismatch, a non-positive `--log-x` parameter, a non-positive or
non-finite `--log-y`/`--log-time` y bound, a chart write error, or a summary
JSON write error produces no partial summary.

Terminal histograms, terminal progression charts, terminal whisker charts,
terminal comparison charts, terminal parametrized errorbar charts, the
self-contained SVG histogram, the self-contained SVG progression chart, the
self-contained SVG whisker chart, the self-contained SVG comparison chart, the
self-contained SVG parametrized errorbar chart, and the self-contained HTML
histogram, progression, whisker, comparison, and parametrized errorbar charts
are implemented, and no gnuplot-over-CSV fallback is implemented.

`hyperfart-plot` produces deterministic terminal, SVG, HTML, and summary JSON
output and has no Python or plotting-library runtime dependency. Reference hyperfine script
options and behaviors that are absent or differ are the matplotlib interactive
window and `plt.show()`, raster image output through `-o`/`--output`,
`--legend-location`, `--type`,
the deprecated `--parameter-name`,
automatic histogram bins, the
default raw metric labels, base units, and arbitrary metric-name acceptance
when `--reference-metrics` is absent (the opt-in `--reference-metrics` flag
implements the fixed reference 10-entry table, axis labels, `1024**2` MiB and
unscaled counter display scaling, selected-metric restriction, and display-unit
bounds),
reference argparse diagnostics and exit behavior with JSON schema strictness
differences and integer option bounds (`--bins` 1..100 versus unrestricted
integer or auto; `--moving-average-width` 1..10000 versus unrestricted
integer), a Welch significance verdict and two-benchmark-only mode, and
parametrized one-sample standard deviation null handling (`float("nan")` in the
reference versus `0.0`). The
[compatibility matrix](compatibility.md#hyperfart-plot-reference-scripts)
records each reference script, the matching behavior (including `--percentiles`
type-7 percentile bands, `--sort-by median` whisker panel ordering,
`--time-unit` summary conversion, `-w` aliases for `--moving-average-width`,
the `--min`/`--t-min` histogram lower bound, the `--max`/`--t-max`
histogram upper bound with combined `--min`/`--max` ranges, `--log-count`
logarithmic histogram bar scaling with per-command maximum normalization and
stricter validation (duplicate rejected and histogram output required),
`--log-x` logarithmic parametrized parameter x mapping for SVG/HTML with
unchanged terminal output, y mapping, y tick labels, and summary JSON while
x-axis ticks and x coordinates change, and stricter validation (requires
`--parametrized`, duplicate rejected, and non-positive parameters exit 1),
`--log-y`/`--log-time` logarithmic parametrized metric y mapping for terminal,
SVG, and HTML with shared global `y_min`/`y_max`, log-spaced y tick
candidates, changed y tick labels and positions and possible gutter shift,
unchanged metric labels and units, XML structure, and summary JSON, and
stricter validation (aliases share duplicate rejection, requires
`--parametrized`, and non-positive or non-finite y bounds exit 1),
`--labels` comma-separated histogram and whisker labels with whitespace
preserved, stricter validation (missing, empty, duplicate option or label
string, count mismatch, multiple files, and histogram or whisker output
required exit 2), single input file, terminal panel-header labels, SVG/HTML
panel-label replacement with XML escaping, median-sort label reordering, and
unchanged absent-option result `name`/`command` fallback and default bytes,
`--benchmark-names` comma-separated comparison file labels with whitespace
preserved, stricter validation (missing, empty, duplicate option or label
string, count mismatch, and comparison output required exit 2), single and
multiple input files, raw terminal comparison row labels, XML-escaped SVG/HTML
comparison file labels, default SVG comparison basenames, fixed-decimal unit
ticks and bar labels, and unchanged command labels, matching, title, metric,
subtitle, terminal and summary JSON paths, and geometry,
`--titles` comma-separated parametrized file titles mapped to `File:` panel
labels with whitespace preserved, stricter validation (missing, empty, empty
element, duplicate option or duplicate identical title, count mismatch,
zero files, and parametrized output required exit 2), raw terminal and
XML-escaped SVG/HTML panel labels, default SVG parametrized basenames,
counts-only metadata, fixed-decimal ticks, and unchanged per-file summary
paths, comparison matching, title, metrics, and XML structure, `--reference-metrics` opt-in reference metric table labels,
axis labels, `1024**2` MiB scaling, unscaled counters, case-sensitive metric
restriction, display-unit bounds, and unchanged default bytes, raw labels,
base units, and arbitrary metric names without the flag, and `--title`
SVG/HTML chart titles for histogram, progression, whisker, and comparison output
with stricter validation), and the
decision. Repeated `--metric` multi-metric selection in command-line order is
implemented, deterministic summary JSON export with `--summary-json FILE` is
implemented, optional deterministic percentiles output (`P_05`, `P_25`, `P_75`,
`P_95`, `IQR`) is implemented with `--percentiles`, optional stable ascending
whisker median ordering is implemented with `--sort-by median`, optional
`--time-unit second|millisecond` conversion for `time_*` metrics is implemented,
the `-w N`, `-wN`, and `-w=N` aliases for `--moving-average-width` are
implemented, the `--min`/`--t-min` histogram lower bound and `--max`/`--t-max`
histogram upper bound with combined ranges are implemented, the `--log-count`
logarithmic histogram bar scaling is implemented, the `--log-x` logarithmic
parametrized parameter x mapping for SVG and HTML is implemented, the
`--log-y`/`--log-time` logarithmic parametrized metric y mapping for terminal,
SVG, and HTML is implemented, the `--labels` comma-separated histogram and
whisker labels are implemented, the `--benchmark-names` comma-separated
comparison file labels are implemented, the `--titles` comma-separated
parametrized file titles are implemented, the `--reference-metrics` opt-in
reference metric labels, units, `1024**2` MiB scaling, unscaled counters, and
metric-name restriction are implemented, and the `--title` chart title is
implemented for SVG and HTML output;
3-decimal/range-line reference formatting and terminal summary table
4-significant-digit human formatting remain documented divergences. The compatibility matrix above is the
durable reference for each implemented option and accepted divergence. The
historical hyperfart-plot divergence review is in
[Measurement](measurement.md#phase-2-increment-1-record-hyperfart-plot-divergence-ranking).
