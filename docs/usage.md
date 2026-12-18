# Usage

```text
hyperfart [OPTIONS] COMMAND...
```

Each positional argument is one command. Commands run sequentially in expanded
order; each command completes its warmup runs before its recorded runs. A
command beginning with `-` is parsed as an option; `--` is not implemented.

## Options

- `-r N`, `--runs N`, `--runs=N`: recorded runs, default 10; N must be at
  least 1.
- `-w N`, `--warmup N`, `--warmup=N`: unrecorded warmup runs, default 0; N
  must be non-negative.
- `-n NAME`, `--command-name NAME`, `--command-name=NAME`: repeatable
  benchmark name. NAME may be empty and may contain parameter placeholders.
  With parameter options, one name applies to every expanded benchmark, or
  the name count must equal the expanded count. Without parameter options,
  names apply to positional commands in order; later commands remain unnamed.
  More names than commands or an invalid expanded count is a usage error.
  The display name is the substituted name, or the substituted command if no
  name was given, followed by any unused-parameter suffix. See
  [output](output.md) for how names appear in each format.
- `-p CMD`, `--prepare CMD`, `--prepare=CMD`: run a non-empty shell command
  before each warmup and recorded run, outside the timer bracket. Repeatable;
  supply one value or one per expanded benchmark. Failure prints
  `hyperfart: preparation command '<substituted text>' failed: <reason>` on
  stderr and exits 1 without a report or export.
- `-s CMD`, `--setup CMD`, `--setup=CMD`: run one non-empty shell command once
  per expanded benchmark, before warmup and prepare. Repeating the option is a
  usage error. Failure prints `hyperfart: setup command '<substituted text>'
  failed: <reason>` and exits 1 without a report or export.
- `-C CMD`, `--conclude CMD`, `--conclude=CMD`: run a non-empty shell command
  after each warmup and recorded run, outside the timer bracket. Repeatable;
  supply one value or one per expanded benchmark. Failure prints `hyperfart:
  conclusion command '<substituted text>' failed: <reason>` and exits 1 without
  a report or export.
- `-c CMD`, `--cleanup CMD`, `--cleanup=CMD`: run one non-empty shell command
  once per expanded benchmark after recorded runs and before restoring the
  environment or writing output. Repeating the option is a usage error.
  Failure prints `hyperfart: cleanup command '<substituted text>' failed:
  <reason>` and exits 1 without a report or export.
- `--env VALUE`, `--env=VALUE`: repeatable environment overrides. Each value is
  split into words using direct-command quoting; each word splits at its first
  `=` into `NAME=VALUE`. NAME must match `[A-Za-z_][A-Za-z0-9_]*`; VALUE may be
  empty and contain `=`. Duplicate names within one value keep the last
  assignment. Supply one occurrence for all expanded benchmarks or one per
  expanded benchmark. Parameter placeholders in values are substituted without
  rescanning. `--env ''` and `--env=` apply no overrides. Invalid assignments,
  missing values, invalid names, and count mismatches are usage errors.
- `-i`, `--ignore-failure`, `--ignore-failure=MODE`, `-i=MODE`: accept failing
  benchmark runs. With no value or with `all-non-zero`, non-zero exit codes and
  signal terminations are ignored. MODE may instead be a comma-separated list
  of decimal exit codes in 0..255, without spaces or empty elements, for example
  `--ignore-failure=1,2`; signals still fail with a specific-code list. The
  option may appear once. Invalid modes and repeats are usage errors. Only the
  equals form carries a mode; a separate token is treated as a command. Spawn
  and wait errors and lifecycle command failures are never ignored. Ignored
  recorded failures remain in measurements and produce one stderr warning per
  command: `hyperfart: warning: ignored <K> failing run for command '<display
  text>'`, with `failing runs` for K other than 1. JSON records the actual exit
  code or `null` for a signal. The warning does not change the exit status.
- `--show-output`: inherit child stdout and stderr instead of suppressing them.
  The flag is repeatable; the equals form is rejected.
- `--metrics LIST`, `--metrics=LIST`: select metrics for the report, CSV, and
  Markdown. Presets are `default` (wall clock and memory), `time` (wall clock,
  CPU, user, system), and `all` (the four time metrics and memory). Otherwise
  supply a comma-separated list of `metric` or `metric:unit` elements. The
  supported names are `time_wall_clock`, `time_cpu`, `time_user`,
  `time_system`, and `memory_peak_resident`. Order is preserved and the first
  metric is primary. Units are listed in [output](output.md#units). Unknown or
  duplicate metrics, mismatched or empty units, empty elements, presets with
  units or combined with other selections, missing or empty values, and a
  repeated `--metrics` option are usage errors. The diagnostic names the
  allowed metrics.
- `-P VAR MIN MAX`, `--parameter-scan VAR MIN MAX`: scan the inclusive range,
  replacing `{VAR}` in command and lifecycle text. Integer scan applies when
  MIN, MAX, and step (default 1) parse as base-10 integers; otherwise a decimal
  scan requires `-D`. Empty ranges, non-positive steps, more than 100000 values,
  and malformed numbers are rejected. Only one scan is allowed.
- `-D DELTA`, `--parameter-step-size DELTA`: positive scan step; requires `-P`,
  conflicts with `-L`, and may appear once.
- `-L VAR VALUES`, `--parameter-list VAR VALUES`: comma-separated values for
  `{VAR}`; repeat for a Cartesian product. `\,` becomes a comma, `\\` becomes
  a backslash, and other backslash pairs keep both characters. Empty tokens
  are allowed. Duplicate or empty variable names are usage errors. Conflicts
  with `-P` and `-D`.
- `-S`, `--shell=default`: run through `sh` resolved via `PATH`.
- `-N`, `--shell=none`: run directly without a shell; this is the default.
- `--shell SHELL`, `--shell=SHELL`: use a custom shell command line, split with
  the same quoting as direct commands. `default` selects `sh`, and `none`
  selects direct execution. Missing, empty, whitespace-only, and empty first
  token values are usage errors. More than one shell selector, including
  repeated copies, is a usage error.
- `--help`: print usage and exit 0.
- `--version`: print `hyperfart 0.1.0` and exit 0.
- `--export-json FILE`, `--export-json=FILE`: write JSON to FILE.
- `--export-csv FILE`, `--export-csv=FILE`: write CSV to FILE.
- `--export-markdown FILE`, `--export-markdown=FILE`: write Markdown to FILE.
  See [export behavior](output.md#export) for restrictions and failures.

The single-value long options above accept either separate values or the long
equals form. Parameter options accept only separate values. Short options
require separate values; combined short options such as `-r5` and short equals
forms such as `-r=5` are rejected, except `-i=MODE` as described above.
`--show-output=...` is rejected. Empty lifecycle and export values are rejected;
`--env=` and `--command-name=` accept empty values.

## Execution modes

In direct mode hyperfart splits each command into argv: whitespace separates
words, single quotes preserve enclosed text literally, double quotes group text,
and backslash escapes the next character outside single quotes. An empty quoted
word produces an empty argument. No shell is invoked. In shell mode the command
text is passed unchanged to `<shell argv...> -c <command text>`, including
unbalanced quotes, operators, and shell syntax. Empty or whitespace-only command
text is a usage error in either mode. The shell program is resolved via `PATH`
by `posix_spawnp`.

Benchmark and lifecycle children read stdin from `/dev/null`. Their stdout and
stderr go to `/dev/null` by default, or are inherited with `--show-output`.
Shell calibration output is suppressed even with `--show-output`. Children
inherit the environment, subject to `--env` overrides and the per-run
`HYPERFINE_ITERATION` value described below. The environment pointer is resolved
with `dlsym(RTLD_DEFAULT, "environ")` on Linux/glibc and `_NSGetEnviron()` on
macOS.
See [measurement](measurement.md) for the timer bracket and shell calibration.

### Direct-mode shell syntax guard

When no shell selector was given, direct mode checks each expanded command
before the start epoch, calibration, or any benchmark run. It rejects a first
token starting with a variable assignment (an ASCII letter or underscore,
followed by ASCII alphanumerics or underscores and `=`) and unquoted standalone
operators `&&`, `||`, `|`, `;`, `>`, `>>`, and `<`. The first offending command
exits 2 with a diagnostic; no run, calibration, export, or report occurs.
Quoted, escaped, and attached operators such as `"&&"`, `\&\&`, and `hello>out`
pass the guard.

```text
hyperfart: command 'rm -rf cache/ && ./my_command' contains unquoted shell syntax ('&&')
Explicitly choose how to execute it:
  -S / --shell=default  Interpret shell syntax.
  -N / --shell=none     Run directly, passing '&&' as a literal argument.
```

```text
hyperfart: cannot run 'A=1 echo hi' directly because it starts with a variable assignment
Use -S / --shell=default to run it in a shell.
```

Explicit `-N` or `--shell=none` bypasses the guard and passes the text as
literal argv. Shell modes execute shell syntax normally. Help and version are
handled before the guard. The scanner follows hyperfine 2.0.0
(`src/shell_syntax.rs`, `src/main.rs`, commit
`c5161524980522320c7d3425e714cc0965a869a5`); hyperfine exits 1 for these guard
failures, while hyperfart exits 2.

## Lifecycle and environment

For each expanded benchmark, hyperfart applies its `--env` overrides, runs
setup once, then runs prepare, benchmark, and conclude for each warmup and
recorded run. It then runs cleanup once and restores the environment before the
next benchmark. Absent lifecycle commands are skipped. The timer brackets the
benchmark execution routine; setup, prepare, conclude, cleanup, and shell
calibration are outside recorded runs. The
[measurement reference](measurement.md#timing) describes the bracket.

Lifecycle commands use the selected shell in shell mode, or `sh` in direct
mode. They follow the stream policy above, see parameter substitutions and the
benchmark's `--env` overrides, and are not affected by `--ignore-failure`. On a
benchmark, prepare, setup, or conclude failure, hyperfart exits before cleanup
and writes no report or export. Multiple setup or cleanup values and
per-lifecycle `--env` counts are not supported.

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

## Parameters and preparation

With parameter options, each positional command is a template. A placeholder
`{name}` is substituted left to right in one pass; substituted text is not
rescanned. A parameter is used when its placeholder appears literally in the
original command template. Unused parameters append ` (name = value, ...)` in
definition order to the display name. Names and lifecycle command text also
receive substitutions; see [output](output.md) for name and parameter fields.

For `-L`, positional commands are innermost in input order, followed by
parameter lists in CLI order with the last list outermost. With commands `c0` =
`echo {par1} {par2}` and `c1` = `printf '%s\n' {par1} {par2}`, the options
`-L par1 a,b -L par2 z,y` produce `c0(a,z)`, `c1(a,z)`, `c0(b,z)`, `c1(b,z)`,
`c0(a,y)`, `c1(a,y)`, `c0(b,y)`, `c1(b,y)`. For `-P`, each ascending value
iterates all positional commands in input order. Direct-mode tokenization and
the shell-syntax guard check each substituted command in order; shell mode
passes substituted raw text to the shell.

Name assignment, parameter and prepare semantics follow hyperfine 2.0.0
(commit `c5161524980522320c7d3425e714cc0965a869a5`, `src/parameter/*`,
`src/command.rs`, `src/benchmark/mod.rs`).

## Failure behavior

Exit status is 0 on success, 1 on runtime error, and 2 on usage error. A spawn
or wait failure, unaccepted non-zero child exit, or signal termination stops
execution with a diagnostic on stderr and no report or export. See
`--ignore-failure` above for accepted benchmark failures. Export failures are
described in [output](output.md#export).
