# Hyperfine compatibility

hyperfart implements the hyperfine 2.0.0 option set at commit
`c5161524980522320c7d3425e714cc0965a869a5`. Hyperfine is the compatibility
reference and an excellent tool. This document reports measured behavioral
differences and makes no language or runtime performance claim. The reference
was built and run on Linux x86_64 on 2026-12-20 and on macOS 26 arm64 in attempt
2 on 2026-12-31; Windows behavior was not measured against a built reference.
Measured Linux evidence is recorded in
`bench/differential-linux-x86_64.json` and the committed macOS attempt 2 report
is `bench/differential-macos-arm64.json`, produced by
`test/differential_hyperfine.py`. The probe ID and representative exact command
are given for each entry; commands with placeholders such as `child.py` use the
probe fixture described in the report. Unless stated otherwise, only the
differential probe covers a divergence; regression tests that assert
hyperfart's side are named where they exist.

## Report summary and normalization

The canonical Linux report `bench/differential-linux-x86_64.json` records 332
probes on Linux x86_64 with `perf_event_paranoid = 2`, where all five hardware
counters were available in direct mode and two permission-denied probes ran
under a seccomp filter that returns EACCES for `perf_event_open`: 236 match, 94
diverge, 2 unavailable, and 0 nondeterministic. Two full runs exited 0 in 66 s
and 67 s and produced identical per-probe statuses and summary counts; the
report is 962,992 bytes, sha256
`b2bfba4d2b4ebbeecd75789b753129217ca8409b1ebdc2ee7c8772f7fc36b25c`, and records
the resolved reference path
`/tmp/hf-ref-impl/target/release/deps/hyperfine-489996c7328fcd0e`; the stable
reference path `reference/hyperfine-2.0.0/target/release/hyperfine` remains
absent. The report pins reference commit
`c5161524980522320c7d3425e714cc0965a869a5`, reports `hyperfine 2.0.0`, and
records the reference binary size and sha256.

The committed macOS attempt 2 report `bench/differential-macos-arm64.json` is
910,442 bytes, sha256
`2715e3037fc4ad3255ad02165c98223ff8da0a6838e2e02589d3dbd165867b33`, recorded
from run `52883255996` job `163716906383` on `main` at
`36270c3ebd8dfc4e0d0b9e50aa3aac1f1f67af80` (created `2026-12-31T02:03:01Z`,
completed `02:08:38Z`). It was recorded before placeholder removal and contains
333 probes: 228 match, 92 diverge, 7 unavailable, and 6 nondeterministic. The
`metrics_cache_references_darwin_unavailable` probe recorded `match` (both tools
exit 1 with `Error: Metric 'cache_references' is unavailable on macOS`,
repeat-consistent); the five Linux-only probes
(`metrics_counter_cache_references`, `metrics_counter_cache_misses`,
`metrics_counter_branch_misses`, `metrics_permission_denied`,
`metrics_permission_denied_all_csv`), `platform_windows_reference_unprobed`, and
the then-present `platform_macos_reference_unprobed` placeholder account for the
7 unavailable entries. The obsolete placeholder was removed from
`test/differential_hyperfine.py`; Windows behavior remains unprobed. All 92
macOS divergences are mapped in
`test/differential_divergence_classification.json` under the five existing
exception classes (37 program identity, 24 JSON metadata identity, 37 retained
console lines, 1 decimal parameter scan, 9 invalid debug input), and focused
observations of all 92 were audited and fit the recorded class definitions;
`metrics_counter_json_shape` (Linux diverge) became `match` on macOS and
`report_parameter_unused_suffix` became `nondeterministic`. The 6
nondeterministic probes (`export_markdown_two_commands`,
`report_parameter_unused_suffix`, `param_name_unused_suffix_markdown`,
`param_unused_env_markdown`, `param_unused_env_fixed_markdown`,
`progress_shell_stderr_tty_w80`) vary only in timing-dependent report output
(`Change`, `<num>x faster/slower`, report stdout) and shell-progress PTY timing;
they are accepted as a single-run macOS timing-variance limit under the attempt
2 host conditions, with falsifier: a later macOS run that shows
nondeterministic probes outside report/effects/progress or nondeterministic
results changing the divergence class. The required CI matrix remains
`os: [ubuntu-latest]` only. The ten progress probes use a dedicated progress stream normalization rule, including
per-frame width inference for the mid-run resize probe; the other 322 probes
retain the existing per-field normalization.

`test/differential_hyperfine.py` normalizes timings, memory values, timestamps,
randomized offset values, temporary paths, executable paths, horizontal
whitespace in stdout and stderr, and timing-dependent initial-outlier warning
lines. Raw output comparison also shows two leading spaces on reference clap
`tip:` lines in unknown-option parse errors and trailing spaces on reference
help blank lines; hyperfart omits that horizontal whitespace, and the harness
normalizes it. For the retained `Outliers:` line, the harness normalizes only each
integer count to `<n>`, preserving the `Outliers:` prefix, metric labels
(including labels with spaces), and comma-space separators; for example
`Outliers: Wall Time 0, Memory 0` becomes
`Outliers: Wall Time <n>, Memory <n>`. The line remains in the candidate
observation, so the retained-line divergence stays visible. Rust panic thread
ids of the form `thread 'main' (<n>) panicked` are normalized to `thread
'main' (<tid>) panicked` while panic location, assertion or unwrap message, and
backtrace note remain visible; this normalization applies even to probes with
`normalize_numbers=False`. Probe stability and
status compare the fields listed in each probe's `focus`; variation in other
recorded fields remains under `unfocused_repeat_differences`. The report
records this scope in its metadata.

The 94 diverging probes fall into these groups:

- Identity substitution in help, version, usage lines, and the guard example:
  37 probes. Help and version: `cli_help_long`, `cli_help_short`,
  `cli_version_long`, `cli_version_short`, `cli_help_with_command`,
  `cli_version_with_command`. Parse-error usage lines:
  `cli_unknown_long`, `cli_unknown_short`, `cli_missing_command`,
  `cli_equals_param_list`, `cli_equals_param_scan`, `cli_repeated_runs`,
  `cli_repeated_warmup`, `cli_repeated_metrics`, `cli_repeated_style`,
  `cli_repeated_show_output`, `cli_conflict_shell_short`,
  `cli_conflict_shell_long`, `cli_conflict_no_shell_long`,
  `cli_conflict_show_output_output`, `cli_conflict_show_output_style`,
  `cli_show_output_equals`, `cli_abbrev_option`,
  `cli_standalone_unit_option`. Exit-probe usage lines:
  `exit_runs_negative`, `exit_warmup_negative`,
  `exit_no_command_after_options`, `exit_guard_assignment`,
  `exit_export_duplicate`, `exit_param_scan_negative_step`,
  `exit_param_scan_missing_values`, `exit_param_list_step_conflict`,
  `exit_param_step_without_scan`, `exit_setup_repeated`,
  `exit_cleanup_repeated`, `exit_missing_command_after_dd`. Guard example:
  `guard_assignment`.
- JSON metadata identity differs only in the `out.json` file effect for 24
  probes: the eight debug probes `runs_auto_default_debug`,
  `runs_auto_min_time_and_min_runs_debug`, `runs_auto_max_bound_debug`,
  `runs_debug_prepare_overhead`, `runs_debug_conclude_overhead`,
  `runs_debug_shell_overhead`, `runs_debug_min_max_range`, and
  `debug_valid_lifecycle_export`; the four metric
  probes `metrics_preset_default_json`, `metrics_preset_time_json`,
  `metrics_counter_json_shape`, `metrics_json_environment`; the ten export
  probes `export_json_basic`, `export_json_single_run`,
  `export_json_parameters`, `export_json_name`, `export_json_environment`,
  `export_json_intermediate_partial`, `export_multiple_supported`,
  `export_multiple_all_formats`, `export_json_notation`,
  `export_json_start_time`; and the two signal-JSON probes
  `fail_ignored_signal_all_exit_code`, `fail_signal_exit_code_json`. The eight
  debug probes pass `--style none`, so their stdout is empty and their only
  difference is `hyperfart_version` `0.1.0` versus `hyperfine_version`
  `2.0.0`. The other 16 probes in this group also differ on retained console
  stdout lines; their JSON effects match after substituting only those two
  metadata values. `export_stdout_json` is a separate JSON standard-output
  export: its JSON suffix matches after the same substitution, and it diverges
  on the retained stdout lines and the metadata line.
- Retained console stdout lines only, with no JSON file effect difference: 22
  probes. Lifecycle and failure cases: `life_failure_cleanup`,
  `life_failure_cleanup_export`, `life_failure_cleanup_signal` (all write no
  report-content difference and differ only on stdout; the two export variants
  write an empty `out.json` in both tools), `fail_later_command`, and
  `export_stdout_csv`.
  Report probes: `report_default_nontty`, `report_two_commands`,
  `report_single_run`, `report_style_auto`, `report_style_basic`,
  `report_style_full`, `report_style_nocolor`, `report_style_color`,
  `report_tty_auto_narrow`, `report_tty_auto_wide`,
  `report_tty_default_narrow`, `report_tty_default_wide`,
  `report_command_names`, `report_parameter_unused_suffix`,
  `report_units_explicit`, `report_outliers_line`, `report_auto_units_sleep`.
  The retained lines are `Outliers:`, `95% CI`, and Cohen's d as described
  under [explicit compatibility exceptions](#explicit-compatibility-exceptions).
  In total, 39 diverging probes differ on retained stdout lines: these 22, the
  16 JSON-file probes listed above, and `export_stdout_json`.
- JSON metadata identity in a standard-output export: `export_stdout_json`
  diverges on the retained stdout lines and on `hyperfart_version` `0.1.0`
  versus `hyperfine_version` `2.0.0` in its JSON suffix.
- Tiny 12-decimal parameter scan acceptance:
  `param_scan_decimal_12_places`.
- Invalid debug input diagnostics: nine probes where the reference panics with
  exit 101 and hyperfart exits 1 with `Error: Invalid --debug-mode ...`. The
  probes are `debug_invalid_command`, `debug_invalid_sleep_parse`,
  `debug_invalid_sleep_empty`, `debug_invalid_shell_overhead`,
  `debug_invalid_shell_overhead_parse`, `debug_invalid_setup_command`,
  `debug_invalid_prepare_command`, `debug_invalid_conclude_command`, and
  `debug_invalid_cleanup_command`. The harness normalizes only the variable
  Rust thread id in the reference panic line; the panic location and message
  remain visible.

The counted groups above sum to 94: 37 identity, 24 JSON file-effect, 22
retained-only, 1 standard-output JSON export, 9 invalid debug input
diagnostics, and 1 parameter-scan exception.
Every `diverge` probe is mapped in
`test/differential_divergence_classification.json` and checked by
`test/verify_documentation.py` against the explicit-exception markers in this
document; missing, stale, or unknown mappings fail the gate.

The 2 unavailable probes are `metrics_cache_references_darwin_unavailable` and
`platform_windows_reference_unprobed`; `platform_macos_reference_unprobed` was
removed as an obsolete placeholder. In the canonical Linux report, the ten progress probes
`progress_full_stderr_tty_w80`, `progress_full_stderr_tty_w60`,
`progress_nocolor_stderr_tty_w80`, `progress_auto_both_tty_w80`,
`progress_basic_stderr_tty_hidden`,
`progress_warmup_prepare_stderr_tty_w80`, `progress_shell_stderr_tty_w80`,
`progress_two_commands_stderr_tty_w80`,
`progress_failure_stderr_tty_w80`, and
`progress_resize_stderr_tty_w80_to_w40` all match after normalizing
timing-dependent spinner, elapsed, ETA, and estimate values, transient tick
frames, and canonical clear prefixes. Windows spinner and console behavior is
not probed; these limits are listed under
[Windows and platform limits](#windows-and-platform-limits).

## CLI and parsing

Implemented behavior uses the reference clap parsing rules, exit-code split,
diagnostic structure, export formats, schema, notation, and intermediate
writes, with `hyperfart` identity. Remaining divergences are explained by the
identity substitution, the documented parameter-scan exception, the JSON
metadata identity exception, retained console report lines (`Outliers:`, `95%
CI`, and Cohen's d), the debug input diagnostic, and instrument limits.

- Program identity in help, version, usage lines, and the guard example.
  Hyperfart accepts `-h`/`--help` and `-V`/`--version` with exit 0, prints
  `hyperfart 0.1.0`, and lists the accepted options in reference option order,
  including `--style <TYPE>` between `--ignore-failure` and
  `--export-asciidoc`, and all five export options. The possible values list is
  omitted from help, and hidden `--min-benchmarking-time` and `--debug-mode`
  are omitted as in the reference. Hyperfine prints `hyperfine 2.0.0`; help
  prose also uses hyperfart's shorter wording, wrapping, blank-line whitespace,
  and example set. Parse
  errors carry a `Usage:` line with `hyperfart` as the program name, and the
  guard assignment example uses `hyperfart --env`. Evidence:
  `cli_help_long`, `cli_help_short`, `cli_version_long`, `cli_version_short`,
  `cli_help_with_command`, `cli_version_with_command`, `cli_unknown_long`,
  `cli_unknown_short`, `cli_missing_command`, `cli_equals_param_list`,
  `cli_equals_param_scan`, `cli_repeated_runs`, `cli_repeated_warmup`,
  `cli_repeated_metrics`, `cli_repeated_style`, `cli_repeated_show_output`,
  `cli_conflict_shell_short`, `cli_conflict_shell_long`,
  `cli_conflict_no_shell_long`, `cli_conflict_show_output_output`,
  `cli_conflict_show_output_style`, `cli_show_output_equals`,
  `cli_abbrev_option`, `cli_standalone_unit_option`, `exit_runs_negative`,
  `exit_warmup_negative`, `exit_no_command_after_options`,
  `exit_param_scan_negative_step`, `exit_param_scan_missing_values`,
  `exit_param_list_step_conflict`, `exit_param_step_without_scan`,
  `exit_setup_repeated`, `exit_cleanup_repeated`, `exit_export_duplicate`,
  `exit_missing_command_after_dd`, `exit_guard_assignment`, `guard_assignment`.
  Tests: `test_cli.f90` asserts hyperfart help identity, style help ordering,
  parse-error structure and classification, and the `--output`/`--input` help
  lines; `test/cli_tests.sh` asserts `-h`/`-V`, `--reference`, style parsing and
  conflicts, and hyperfart usage lines.
- `--` option terminator. Hyperfart accepts `--`, including commands beginning
  with `-`; `cli_double_dash` (`-r 1 -- true`) matches the reference exit 0 and
  empty stderr. Tests: `test_cli.f90` checks `--` with a leading-dash command
  and missing command; `test/cli_tests.sh` runs `-- true` and `-- -x`.
- Option set and removed options. Hidden `--reference` returns the reference
  removal guidance with parse-error exit 2 (`cli_hidden_reference_value`,
  `cli_hidden_reference_bare` match). Hidden `--min-benchmarking-time` matches
  (`cli_hidden_min_benchmarking_time`), and hidden `--debug-mode` with
  `--style none` matches (`cli_hidden_debug_mode`). `--input` and `--output`
  match their equals, repeat, conflict, and validation rules;
  `cli_equals_output_input` and `cli_conflict_show_output_output` differ from
  the reference only by the `hyperfart` usage identity where applicable.
  `--export-asciidoc` and `--export-orgmode` match the reference help, parse,
  repeat, and missing-value behavior with `hyperfart` identity. `--style`
  accepts `auto`, `basic`, `full`, `nocolor`, `color`, and `none`, rejects
  missing, empty, invalid, and repeated values with exit 2 and reference
  wording, and conflicts with `--show-output` in either order.
  `cli_conflict_show_output_style` and `cli_repeated_style` remain divergent
  only on the `hyperfart` usage program name. Tests: `test_cli.f90` asserts
  `--reference` guidance, `--input`/`--output` forms and diagnostics, style
  parsing and resolution, run-bound and hidden option parsing, and rejection of
  an abbreviated option; `test/cli_tests.sh` covers the integration cases.
- Short option syntax. Hyperfart accepts attached values and short equals forms
  for accepted single-value options (`-r1`, `-r=1`, `-w0`, `-nfoo`, `-n=foo`,
  `-ptrue`, `-s=`, `-c=`, `-C=`, `-p=`, `-D=`). Empty lifecycle values are
  accepted for `--setup`, `--prepare`, `--conclude`, and `--cleanup` in long,
  short, equals, attached, and separate forms, and run as an empty command
  through the selected shell. Parameter-scan and parameter-list take separate
  values; attached or equals forms return the reference multi-value parse error
  with exit 2. Evidence: the short-form probes match, including
  `cli_short_attached_name`, `cli_short_attached_prepare`,
  `cli_short_attached_ignore`, `cli_short_attached_runs`,
  `cli_short_equals_runs`, `cli_short_attached_warmup`, and
  `cli_short_n_equals`. Tests: `test_cli.f90` checks each form and value;
  `test/cli_tests.sh` runs short attached/equals forms.
- Repeated options. Repeated `--runs`, `--warmup`, `--show-output`,
  `--metrics`, `--style`, `--setup`, `--cleanup`, exports, `--parameter-scan`,
  `--parameter-step-size`, `-i`, `-S`, and `-N` are parse errors with exit 2.
  Repeated `--shell` is accepted and the last value wins. Repeatable
  `--prepare`, `--conclude`, `--env`, `--command-name`, and `-L` accept
  multiple values. Evidence: `cli_repeated_shell_long` matches;
  `cli_repeated_shell_short` and `cli_repeated_no_shell_short` match exit 2;
  repeated runs/warmup/metrics/style/show-output probes remain divergent only
  by the `hyperfart` program name in the usage line. Tests: `test_cli.f90` and
  `test/cli_tests.sh` cover repeats and conflicts.
- `--ignore-failure` grammar. Hyperfart accepts empty `-i=` and
  `--ignore-failure=` as `all-non-zero`, trims whitespace around code lists,
  and parses codes as signed 32-bit integers, accepting 256. A separate token
  after `-i` remains a command. Invalid code lists exit 1 with `Could not read
  numeric integer argument to '--ignore-failure': <reason>`. Evidence:
  `cli_ignore_failure_empty_equals`,
  `cli_ignore_failure_whitespace_codes`,
  `cli_ignore_failure_out_of_range_code`,
  `cli_ignore_failure_separate_token`, `cli_short_attached_ignore`, and
  `exit_ignore_failure_bad_mode` match. Tests: `test_cli.f90` asserts the
  grammar and messages; `test/cli_tests.sh` checks empty, spaced, invalid, and
  out-of-range modes against a real child.
- Parameter equals forms. `--parameter-list=x` and `--parameter-scan=n` return
  the reference multi-value parse error with exit 2. Evidence:
  `cli_equals_param_list` and `cli_equals_param_scan` differ only in the
  `hyperfart` usage program name. Tests: `test_cli.f90` and
  `test/cli_tests.sh` assert the exit status and message.
- Empty and whitespace-only commands. An empty command argument exits 2 with
  the reference parse diagnostic; a whitespace-only command is accepted at
  parse time and fails in direct mode with exit 1 and `Error: Can not execute
  empty command`. Shell mode passes whitespace text to the shell. An
  unterminated direct quote fails before benchmarking with exit 1 and
  `Error: Failed to parse command '<text>': missing closing quote`. Evidence:
  `cli_empty_command`, `cli_whitespace_command`, and
  `param_direct_unterminated_quote` match. Tests: `test_cli.f90` classifies the
  parse results; `test/cli_tests.sh` asserts the runtime diagnostics and exit
  status.
- Conflict and unknown-option diagnostics. Shell conflicts (`-S` with `-N` or
  `--shell`, `-N` with `--shell`), repeated single-value options,
  `--show-output` with `--output`, and `--style` with `--show-output` use the
  reference clap wording with `hyperfart` as the program name. Unknown-option
  and abbreviation parse errors also omit the reference's two leading spaces
  before clap `tip:` lines; this horizontal-whitespace difference is normalized
  by the differential harness. The
  `--show-output`/`--output`, `--show-output`/`--style`, and repeated `--style`
  probes remain divergent only on that `hyperfart` usage identity. `-r`
  conflicts with `-m` and `-M` at parse time with exit 2 and the reference
  wording, and `-m 2 -M 1` is post-clap validation exit 1 with the reference
  message (`cli_conflict_min_max` matches). `cli_standalone_unit_option`
  remains divergent only by the program name in the usage line. Tests:
  `test_cli.f90` and `test/cli_tests.sh` assert the conflict wording and exit 2.

## Exit status and diagnostics

Exit-code split: hyperfart exits 2 for clap-style parse, syntax, missing-value,
repeated-option, and conflict errors, and exits 1 for post-clap option
validation, shell parsing, environment parsing, parameter validation, metrics
validation, export-path validation, guard failures, whitespace-command
failures, direct tokenization failures, and runtime failures. Evidence:
`exit_shell_empty`, `exit_shell_whitespace`, `exit_shell_unterminated`,
`exit_guard_operator`, `exit_metrics_unknown`,
`exit_metrics_unit_invalid`, `exit_metrics_unit_mismatch`,
`exit_metrics_empty`, `exit_metrics_duplicate`,
`exit_metrics_preset_unit`, `exit_export_empty_path`,
`exit_env_bad_assignment`, `exit_env_bad_name`,
`exit_param_scan_bad_number`, `exit_param_scan_empty_range`,
`exit_param_scan_zero_step`, `exit_param_scan_decimal_no_step`,
`exit_param_scan_too_large`, `exit_param_list_duplicate_name`,
`exit_prepare_count_mismatch`, `exit_conclude_count_mismatch`,
`exit_env_count_mismatch`, `exit_name_too_many`,
`exit_name_count_expanded`, `exit_runs_zero`, `exit_runs_noninteger`,
`exit_missing_runs_value`, `exit_missing_warmup_value`,
`exit_metrics_missing_value`, `exit_export_missing_value`,
`exit_env_missing_value`, `shell_custom_unterminated`, and
`guard_expanded_parameters` match. Tests: `test_cli.f90` classifies parser and
validation statuses; `test/cli_tests.sh` checks exit 1 and exit 2 cases end to
end.

Diagnostic wording uses `Error:` for post-clap validation and runtime failures
and `error:` with the reference clap block for parse errors. When the effective
style enables output colors, the post-clap `Error:` prefix is red
(`\x1b[31mError:\x1b[0m`): explicit `full` and `color` always enable it,
`basic` and `nocolor` disable it, and `none` follows `CLICOLOR`,
`CLICOLOR_FORCE`, `NO_COLOR`, and stdout TTY state. The reference's pre-style
`EmptyRunsRange` and `UnknownOutputPolicy` errors remain plain, and exit-2
`error:` clap blocks are uncolored. Evidence:
`diagnostics_error_prefix_full` matches, with both binaries exiting 1 and
writing `\x1b[31mError:\x1b[0m Unknown metric 'bogus'.`; `test/cli_tests.sh`
pins the prefix bytes for validation, runtime, style, and pre-style error
cases. Child failures
name the substituted command, exit status or signal cause, phase (`the first
benchmark run`, `the first warmup run`, `warmup iteration 1`, `benchmark
iteration 1`), and the reference ignore-failure and show-output hints.
Lifecycle failures wrap the inner executor diagnostic as `The <kind> command
failed: ... Append ' || true' to the command if this failure can be ignored.`
Spawn failures include the OS error string, for example `No such file or
directory (os error 2)`. Export failures use `Could not create export file
'<path>': <system error> (os error <n>)` for open failures and `Failed to
export results to '<path>': <system error> (os error <n>)` for write or close
failures. Evidence: `exit_runtime_not_found`,
`fail_first_command_diagnostic`, `fail_warmup_failure_diagnostic`,
`fail_signal_diagnostic`, `shell_custom_unterminated`,
`cli_hidden_min_benchmarking_time`, and
`shell_missing_executable_calibration` match. Remaining diagnostic divergences
are the `hyperfart` program name in parse usage lines and the guard assignment
example (`guard_assignment`, `exit_guard_assignment`), raw horizontal whitespace
in unknown-option `tip:` lines (normalized by the harness), and the JSON
metadata identity exception. Tests: `test/cli_tests.sh` asserts spawn, child,
lifecycle, export, and guard diagnostics.

Signal handling maps a signal to `128 + signal` in stored exit codes, JSON, and
specific-code matching, and reports `was terminated by a signal`. A listed
specific code such as `137` accepts SIGKILL. Evidence:
`fail_signal_diagnostic` and `fail_ignored_specific_signal_code` match. In
`fail_signal_exit_code_json` and `fail_ignored_signal_all_exit_code`, both
reference and candidate write `"exit_code": 137`; those probes remain divergent
only on the JSON metadata identity exception and retained stdout lines. Tests:
`test_posix.f90` asserts `128 + 9` for SIGKILL and `128 + 15` for SIGTERM;
`test_export.f90` asserts numeric `exit_code` output; `test/cli_tests.sh`
checks ignored SIGTERM JSON `143` and specific SIGKILL code `137`.

Guard diagnostics exit 1 with the reference wording, including the `--env`
example, using `hyperfart` as the program name. Evidence: `guard_operator` and
`guard_expanded_parameters` match; `guard_assignment` and
`exit_guard_assignment` differ only in that program name. Tests: `test_cli.f90`
and `test/cli_tests.sh` assert the operator and assignment diagnostics and exit
1.

Warning policy follows the reference: no low-run warning; a line containing one
space precedes stderr warnings; warning lines start with two spaces and
`Warning: `, with `Warning` colored yellow when the effective style enables
warning colors. Hyperfart prints the reference fast-shell warning when the
wall-clock metric is selected in shell mode outside debug mode and the minimum
wall time is below 5 ms; `Warning: Ignoring non-zero exit code.` once per
command with at least one ignored recorded failure (ignored warmup failures
alone do not print it); and an initial-run outlier warning when the first
recorded sample is a positive modified-z-score outlier, with the reference
message and warmup/prepare hints. `--style none` suppresses the report but
keeps warnings on stderr. Evidence: `report_low_run_warning`,
`report_fast_shell_warning`, `fail_ignored_all_warning`,
`shell_missing_executable_calibration`, `cli_double_dash`,
`cli_short_attached_runs`, `cli_short_equals_runs`,
`cli_short_attached_warmup`, `cli_short_n_equals`,
`cli_repeated_shell_long`, `cli_ignore_failure_empty_equals`,
`cli_ignore_failure_whitespace_codes`,
`cli_ignore_failure_out_of_range_code`, and
`cli_hidden_min_benchmarking_time` match. The initial-run outlier warning is
timing-dependent and is normalized out of differential observations;
`test/cli_tests.sh` asserts its exact wording and the fast-shell and
ignored-failure warnings directly. The initial-outlier fixture uses a 1.0 s
first run versus 0.01 s later runs; `test/cli_tests.sh` also checks that
explicit `-r 9` and `-r 10` print no low-run warning and that bounded and debug
selections add no warnings.

## Child streams, lifecycle, and iteration environment

- Child input and output policies. Every launch in benchmark, warmup, setup,
  prepare, conclude, and cleanup uses the command's policy: `--input
  null|FILE` with the file reopened per launch, `--output
  null|pipe|inherit|FILE` with pipe draining before `wait4` and per-launch file
  truncation, and stderr sent to `/dev/null` for `null`, `pipe`, and file
  policies. Shell calibration uses `null` output with the configured input
  policy. Per-command `--output` counts, `--output foo` rejection, `--input`
  missing-file validation, repeats, and equals forms match the reference
  diagnostics and exit statuses. Evidence: `stream_stdin_default`,
  `stream_stdin_input_null`, `stream_stdin_input_file`,
  `stream_stdout_suppressed`, `stream_show_output`, `stream_output_null`,
  `stream_output_pipe`, `stream_output_inherit`, `stream_output_file`,
  `stream_output_file_truncates`, `stream_output_per_command`,
  `stream_output_warmup_lifecycle_policy`, `stream_lifecycle_suppressed`,
  `stream_lifecycle_show_output`, `stream_warmup_recorded_markers`,
  `stream_calibration_suppressed`, `cli_equals_output_input`,
  `exit_input_missing`, `exit_input_missing_equals`,
  `exit_output_policy_invalid`, `exit_output_count_mismatch` all match. Tests:
  `test_cli.f90`, `test_posix.f90`, `test_streams.py`, and
  `test/cli_tests.sh`.
- `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET`. Every child launch receives a
  fresh X-only value of length `0..4095` from `/dev/urandom` with a bounded
  fallback. This covers setup, prepare, conclude, cleanup, benchmark, and
  warmup launches in direct and shell modes, plus all 50 shell calibration
  launches in shell mode. The value overrides inherited and `--env` assignments
  for that launch and is restored in the parent. Evidence:
  `iter_offset_presence_direct`, `iter_offset_varies`, and
  `iter_offset_shell_calibration` match. Tests: `test_iteration.py` covers
  presence, range, variation, override, and calibration; `test_posix.f90`
  checks parent restoration.
- `HYPERFINE_ITERATION` and lifecycle ordering. Empty lifecycle values are
  accepted and run as empty commands through the selected shell. Warmup uses
  `warmup-0`, `warmup-1`; recorded runs use `0`, `1`; prepare, benchmark, and
  conclude receive the per-run value; setup and cleanup receive the inherited
  or `--env` value; numbering restarts per expanded benchmark. Evidence:
  `iter_warmup_recorded_direct`, `iter_warmup_recorded_shell`,
  `iter_lifecycle_parent_direct`, `iter_lifecycle_parent_shell`,
  `iter_env_override_lifecycle`, `iter_env_empty_override`,
  `iter_expanded_params_restart`, `iter_expanded_env_per_command`,
  `life_order_direct`, `life_order_shell`, `life_parameters_substitution`,
  `life_env_visibility`, `life_direct_mode_uses_shell`,
  `life_prepare_warmup_count` match. Tests: `test/test_iteration.py` and
  `test/test_streams.py`.
- Report-before-cleanup ordering and export creation. Export files are created
  and truncated during option handling in AsciiDoc, JSON, CSV, Markdown,
  org-mode order after the shell guard and option validation. Each command's
  report is printed after its recorded runs and before cleanup. Cleanup failure
  leaves the printed report, and setup and prepare failures leave no report.
  For any of these failures, export files are empty when the failure occurs on
  the first benchmark and hold the completed results of earlier benchmarks
  otherwise; see the [export section](output.md#export). Evidence:
  `life_failure_setup_export`, `export_json_failure_creates_empty_file`, and
  `export_later_exporter_failure` match; `life_failure_cleanup` and
  `life_failure_cleanup_export` match on exit status, file state, and ordering
  and diverge only on the retained `Outliers:` and `95% CI` stdout lines.
  Setup, prepare, and conclude terminated by SIGTERM match the reference on
  exit status, stdout, stderr, and effects (`life_failure_setup_signal`,
  `life_failure_prepare_signal`, `life_failure_conclude_signal`); cleanup
  terminated by SIGTERM prints the report before failing and diverges only on
  the retained stdout lines (`life_failure_cleanup_signal`).
  Tests: `test_streams.py` and `test/cli_tests.sh` assert the report and file
  states.

## Run-count selection and bounds

Hyperfart implements the reference automatic scheduler, hidden
`--min-benchmarking-time` (default 3.0 s), `-m`/`--min-runs`, `-M`/`--max-runs`,
`-r` parse-time conflicts and exact settings, `min > max` validation, `-M`
lowering the default minimum, hidden `--debug-mode`, and the mock executor.
The initial recorded run at iteration `0` counts toward the total; preparation
and conclusion overheads add measured wall time plus executor overhead; shell
mode uses calibrated shell startup overhead, direct mode zero, and debug mode
a custom `--shell sleep <seconds>` value. Warmups are excluded. Direct recorded
runs, including the initial and every auto-selected run, collect counters.
Evidence: `cli_conflict_min_max`, `runs_min_zero`, `runs_max_zero`,
`runs_max_alone_lowers_min` (`-M 2 '<child>'`; 2 runs),
`runs_min_alone` (`-m 3 --min-benchmarking-time 0 '<child>'`; 3 runs),
`cli_hidden_min_benchmarking_time`, `runs_exact_count`,
`runs_equals_count`, and `runs_exact_with_warmup` match. Tests:
`test_cli.f90` and `test/cli_tests.sh`.

The documented debug probes `runs_auto_default_debug`,
`runs_auto_min_time_and_min_runs_debug`, `runs_auto_max_bound_debug`,
`runs_debug_prepare_overhead`, `runs_debug_conclude_overhead`,
`runs_debug_shell_overhead`, and `runs_debug_min_max_range` pass `--style
none`; their exit status and stderr match the reference and their `out.json`
effect differs only on `hyperfart_version` `0.1.0` versus `hyperfine_version`
`2.0.0` (`cli_hidden_debug_mode` matches outright). Direct debug commands
without `--style` match the measured reference counts and mock metric fields
(30, 5, 20, 1, 1, 2, and 2 measurements, plus warmup-excluded counts; wall
time from `sleep`, zero CPU/user/system/memory, exit 0, and no counters);
`test/cli_tests.sh` asserts them.

For valid `sleep <seconds>` commands and valid `sleep <seconds>` custom
`--shell` overhead strings, debug mode matches the reference mock executor;
valid debug lifecycle commands with `--export-json` are covered by
`debug_valid_lifecycle_export`, where both tools exit 0 and the `out.json`
effect differs only on JSON metadata identity. For a non-`sleep` command,
malformed or empty sleep time, invalid custom `--shell` overhead, or invalid
setup, prepare, conclude, or cleanup lifecycle command, the reference panics
with exit 101 (`MockExecutor::extract_time` assert/unwrap in
`src/benchmark/executor.rs`); hyperfart exits 1 with an
`Error: Invalid --debug-mode ...` diagnostic instead of panicking. Nine
differential probes cover these invalid inputs: `debug_invalid_command`,
`debug_invalid_sleep_parse`, `debug_invalid_sleep_empty`,
`debug_invalid_shell_overhead`, `debug_invalid_shell_overhead_parse`,
`debug_invalid_setup_command`, `debug_invalid_prepare_command`,
`debug_invalid_conclude_command`, and `debug_invalid_cleanup_command`. The
harness normalizes only the variable Rust panic thread id; panic location and
message remain visible.

## Metrics and units

Base time, memory, and counter CSV structure and unit scaling match, and all
five hardware counters are available in direct mode on the measured Linux
x86_64 host. Counter metric names and units, `--metrics all` direct counter
inclusion, explicit counter shell rejection, and counter units match:
`metrics_counter_cpu_cycles` (`--metrics cpu_cycles --export-csv out.csv -r 1
true`), `metrics_counter_instructions`,
`metrics_counter_cache_references`, `metrics_counter_cache_misses`,
`metrics_counter_branch_misses`, `metrics_counter_units_csv`
(`--metrics cpu_cycles:count,instructions:k,cache_references:M,cache_misses:B
--export-csv out.csv -r 1 true`), `metrics_preset_all_raw_csv`,
`metrics_preset_all_shell_csv`, and `metrics_shell_explicit_counter`. Tests:
`test_metrics.f90`, `test_export.f90`, `test_posix.f90`,
`test_spawn_actions.c`, and `test/cli_tests.sh`.

- Counter JSON shape differs only by metadata identity. Hyperfart measurement
  entries use `{"value": <integer>}` with no unit and summary counter entries
  omit `unit`, matching the reference field shapes, and summary keys are
  alphabetical over all complete collected metrics. The whole-file probes
  `metrics_counter_json_shape`, `metrics_preset_default_json`,
  `metrics_preset_time_json`, and `metrics_json_environment` remain divergent
  only on the metadata identity line (`hyperfart_version` `0.1.0` versus
  `hyperfine_version` `2.0.0`), which is the explicit exception below.
  Evidence: those probes, the other JSON-effect probes listed above, and
  `export_json_basic`. Tests: `test_export.f90` asserts integer measurement
  literals, omitted counter units, placement after memory and before
  `exit_code`, alphabetical summary keys, decimal float counter summary
  statistics, and summary omission when incomplete; `test/cli_tests.sh`
  validates counter JSON integers and summary ordering when collection is
  available.
- `--metrics all` filters counters in shell mode and preserves all ten metrics
  in direct Linux mode; both tools emit the five base metrics in shell mode.
  Direct macOS pre-run filtering selects the five base metrics plus
  `cpu_cycles` and `instructions` from the pinned source; this platform rule is
  exercised by `test_cli.f90` and the committed macOS attempt 2 differential
  report. Evidence:
  `metrics_preset_all_raw_csv` and `metrics_preset_all_shell_csv` match;
  `test_cli.f90` checks Linux direct ten, Linux shell five, macOS direct
  seven, and macOS shell five, all with the skip-unavailable flag.
- Explicit counters with a shell are rejected with exit 1 (`Metric
  'cpu_cycles' is unavailable when a shell is enabled`); hyperfart emits the
  same exit and diagnostic. Evidence: `metrics_shell_explicit_counter` (`-S
  --metrics cpu_cycles -r 1 true`) matches. Tests: `test_metrics.f90`,
  `test_cli.f90`, and `test/cli_tests.sh`.
- Base metrics and units match. CSV headers, order, unit symbols, and explicit
  scaling match for the five time and memory metrics; all time units `ns`,
  `us`, `µs`, `ms`, `min`, `h` and memory units `B`, `kB`, `MB`, `GB`, `TB`,
  `KiB`, `MiB`, `GiB`, `TiB` passed the normalized CSV comparison. Evidence:
  `metrics_base_time_wall_clock`, `metrics_base_time_cpu`,
  `metrics_base_time_user`, `metrics_base_time_system`,
  `metrics_base_memory_peak_resident`, `metrics_preset_default_csv`,
  `metrics_preset_time_csv`, `metrics_unit_time_ascii_us`,
  `metrics_unit_time_micro`, `metrics_unit_time_multi`,
  `metrics_unit_memory_B`, `metrics_unit_memory_kB`,
  `metrics_unit_memory_MB`, `metrics_unit_memory_GB`,
  `metrics_unit_memory_TB`, `metrics_unit_memory_KiB`,
  `metrics_unit_memory_MiB`, `metrics_unit_memory_GiB`,
  `metrics_unit_memory_TiB`. Tests: differential probes and
  `test_metrics.f90`.
- Invalid metric selections and units match. `--metrics` invalid names, units,
  empty, duplicate, preset with unit, missing value, and cross-kind
  counter/time/memory units exit with the reference diagnostic
  (`exit_metrics_unknown` through `exit_metrics_preset_unit`,
  `exit_metrics_missing_value`). Tests: `test_metrics.f90`, `test_cli.f90`, and
  `test/cli_tests.sh` assert the status and wording, including the `us` to `µs`
  normalization in unit errors.
- Platform and permission limits. Explicit counters are validated before
  guard, export creation, and calibration: unsupported platforms report
  `Metric '<name>' is unavailable on this platform`, and macOS rejects the
  cache and branch counters with `Metric '<name>' is unavailable on macOS`.
  The unsupported-platform diagnostic and macOS cache and branch rejection
  rules are tested synthetically in `test_metrics.f90` and `test_cli.f90`; the
  macOS cache rejection is recorded as `match` in the committed macOS attempt 2
  report (`metrics_cache_references_darwin_unavailable`). If collection returns no value for an
  explicit metric, the first recorded run fails with `Metric '<name>' is
  unavailable for '<command line>'. Check platform support and
  hardware-counter permissions.`; `test_metrics.f90` covers this pure seam.
  Permission-denied collection is probed on Linux with a seccomp filter that
  returns EACCES for `perf_event_open`: `metrics_permission_denied` and
  `metrics_permission_denied_all_csv` both match, recording the explicit-counter
  diagnostic and omission of denied counters from `--metrics all` CSV output.
  The filter denies at the syscall boundary; `perf_event_paranoid` remained 2
  and no restricted account was used, so kernel-side capability, cgroup, and
  paranoid checks are not exercised. macOS counter collection is measured by the committed macOS attempt 2 report:
  `metrics_cache_references_darwin_unavailable` matches, while the five
  Linux-only counter and permission-denied probes remain unavailable on macOS;
  the retained macOS counter code is not built in required CI and Windows
  remains unprobed.

## Exports

- JSON metadata identity exception. Hyperfine writes `hyperfine_version`
  `2.0.0`; hyperfart writes `hyperfart_version` `0.1.0` as the explicit
  compatibility exception below. The 24 diverging probes with an `out.json`
  effect match on every other field after substituting only those two metadata
  values: the eight debug probes `runs_auto_default_debug`,
  `runs_auto_min_time_and_min_runs_debug`, `runs_auto_max_bound_debug`,
  `runs_debug_prepare_overhead`, `runs_debug_conclude_overhead`,
  `runs_debug_shell_overhead`, `runs_debug_min_max_range`, and
  `debug_valid_lifecycle_export`; the four metric
  probes `metrics_preset_default_json`, `metrics_preset_time_json`,
  `metrics_counter_json_shape`, `metrics_json_environment`; the ten export
  probes `export_json_basic`, `export_json_single_run`,
  `export_json_parameters`, `export_json_name`, `export_json_environment`,
  `export_json_intermediate_partial`, `export_multiple_supported`,
  `export_multiple_all_formats`, `export_json_notation`,
  `export_json_start_time`; and the two signal probes
  `fail_signal_exit_code_json`, `fail_ignored_signal_all_exit_code`. All
  fields that remain after replacing the metadata line match: schema version
  2, `start_time` and `platform`, `primary_metric`, result
  `command`/`name`/`parameters`/`environment` order, measurement order and
  units, counter integer literals without units, alphabetical summary keys over
  all complete collected metrics, and numeric notation. `export_stdout_json`
  matches in its JSON suffix after the same substitution and diverges on the
  retained stdout lines plus the metadata line.
  `life_failure_cleanup_export` writes an empty `out.json` in both tools and
  diverges only on the retained stdout lines. Tests: the differential report
  and an identity-substitution check over those probes; `test_export.f90`
  asserts the exact JSON schema, identity exception, alphabetical summary
  ordering, complete-metric inclusion, counter shapes, and notation;
  `test/cli_tests.sh` parses the JSON schema, order, and values.
- JSON summary schema and ordering match. Summary keys are sorted
  alphabetically by metric name (`branch_misses`, `cache_misses`,
  `cache_references`, `cpu_cycles`, `instructions`, `memory_peak_resident`,
  `time_cpu`, `time_system`, `time_user`, `time_wall_clock`) and include every
  collected metric with a complete summary across the command's recorded runs,
  regardless of `--metrics` selection. A metric missing from any run is
  omitted. Summary fields keep optional `unit` (`second` or `byte`, omitted for
  counters), `count`, `mean`, `stddev` (null for count 1), `median`, `min`, and
  `max`. Measurement field order and counter presence match the reference.
  Evidence: the JSON probes above and `metrics_counter_json_shape`; the
  whole-file divergence is identity only. Tests: `test_export.f90` asserts
  alphabetical summary order, all complete metrics, counter integer literals
  with decimal float summary statistics, and omitted counter units;
  `test/cli_tests.sh` checks summary ordering and complete counter inclusion.
- Numeric notation matches for finite normal binary64 values, negative zero,
  and the smallest subnormal. JSON uses serde_json/ryu shortest round-trip
  notation: integral floats retain `.0` (`0.0`, `123.0`, `216813.0`),
  non-integral decimals omit trailing zeros (`0.123`, `0.000332658`), counter
  measurement values remain integer literals, and scientific notation appears
  only at ryu's extreme exponents (observed `1e-7` and `1e+16`). Negative zero
  prints as `-0.0` in JSON and `-0` in CSV with its sign bit preserved; in
  debug mode `--debug-mode -r 1 'sleep -0.0'` emits measurement `-0.0`, mean
  `0.0`, and median/min/max `-0.0` in JSON, and mean `0`, median/min/max `-0`
  in CSV. The smallest subnormal prints as `5e-324` in JSON and as `0.`
  followed by 323 zeros and `5` in CSV; debug mode `sleep 5e-324` selects the
  `ns` display unit, prints `0.0 ns` in the console report, and uses
  `Mean Wall Time [ns]` in Markdown. For finite binary64 values, CSV uses
  Rust `f64` Display: no scientific exponent, positive zero prints `0`,
  nonzero integral values omit a decimal point (`123`, `1024`), and
  non-integral values print at full round-trip precision. Evidence:
  `export_csv_numeric_format` matches (classes `dec` and `int`);
  `export_json_notation` records matching classes and effects and diverges
  only on metadata identity; debug-mode outputs were compared with the
  reference. Tests: `test_export.f90` covers zero, negative zero, subnormal,
  integral, fractional, round-trip edge values, negative values, and CSV
  no-exponent formatting; `test/cli_tests.sh` checks the debug-mode negative
  zero and subnormal JSON, CSV, console, and Markdown outputs.
- CSV schema matches. CSV headers, rows, parameter columns and order, quoting,
  truncation, selected metric units, base or explicit unit scaling,
  unavailable-across-all omission, and empty statistic fields for a command
  missing one metric match the reference. Evidence: `export_csv_basic`,
  `export_csv_parameters_order`, `export_csv_quoting`,
  `export_csv_truncate_overwrite`, `export_csv_selected_units`,
  `metrics_counter_units_csv`. Tests: differential probes and
  `test/cli_tests.sh` / `test_export.f90`.
- Markdown, AsciiDoc, and org-mode labels and layout match. Export labels use
  the reference mapping (`Wall Time`, `CPU time`, `User time`, `System time`,
  `Memory`, `CPU cycles`, `Instructions`, `Cache references`, `Cache misses`,
  `Branch misses`), matching the console report labels. Commands use the
  display name with environment prefix and unused suffix, `|` escaped as `\|`
  before wrapping, Markdown backtick delimiters longer than any backtick run,
  AsciiDoc `[cols="<,>,>,<"]` with cell lines and blank lines before rows, and
  org-mode two-space row joins with `=` command wrapping. Automatic and
  explicit units, single-run stddev omission, change/factor columns, and the
  unavailable-primary diagnostic match the reference. Evidence:
  `export_markdown_memory_primary`, `export_markdown_cpu_primary`,
  `export_markdown_asciidoc`, `export_markdown_orgmode`,
  `export_markdown_two_commands`, `export_markdown_single_run`,
  `metrics_auto_units_memory_markdown` all match. Tests: `test_export.f90`
  asserts exact Markdown, AsciiDoc, and org-mode tables, labels, escaping,
  explicit and automatic units, empty cells, and the unavailable-primary
  error; `test/cli_tests.sh` checks AsciiDoc and org-mode file structure and
  Markdown memory/CPU labels.
- Standard-output target. All five export options accept `-`; creation and
  intermediate writes skip `-` and do not create a file named `-`. Stdout
  exporters emit only after the final benchmark completes, in AsciiDoc, JSON,
  CSV, Markdown, org-mode order, and emit nothing when any command fails. Each
  block writes one empty line before the serialized content and one newline
  after it, so each block is preceded by one newline and ends with an extra
  trailing newline. Evidence: `export_stdout_json` and `export_stdout_csv` exit
  0; their export suffixes match the reference after identity substitution for
  JSON, and focused stdout diverges only on the retained `Outliers:` and `95%
  CI` lines (plus JSON metadata identity for JSON).
  `export_stdout_markdown_style_none` matches. Tests: `test/cli_tests.sh`
  covers `-` for all five formats, placement, trailing newline, no file named
  `-`, and multiple stdout exporter order; `test_streams.py` checks stdout
  ordering and placement.
- Export file creation and intermediate writes match. Configured file
  exporters are created and truncated in AsciiDoc, JSON, CSV, Markdown,
  org-mode order during option handling after the shell guard and option
  validation. A guard failure creates no file; a create failure leaves earlier
  files truncated; empty paths fail with the reference create diagnostic. After
  each completed benchmark, every configured file exporter is truncated and
  rewritten with the accumulated results in the same order, after report,
  cleanup, environment restoration, and current warnings, including in debug
  mode. A failed command produces no write for that command: setup, prepare,
  benchmark, conclude, or cleanup failures leave the state from earlier
  completed benchmarks, or empty files when the first benchmark fails. A
  later write failure exits 1 with the reference diagnostic and stops the run.
  Evidence: `export_json_intermediate_partial`, `export_multiple_supported`,
  and `export_multiple_all_formats` match after the JSON identity substitution;
  `export_json_failure_creates_empty_file`,
  `export_later_exporter_failure`, `export_guard_no_file`, and the lifecycle
  export-state probes match. Tests: `test/cli_tests.sh` and `test_streams.py`
  assert partial JSON/CSV/Markdown/AsciiDoc/org-mode content after a later
  command failure, empty files on first-command setup/conclude/cleanup
  failures, and `/dev/full` intermediate write failure on the first command.
- Export error diagnostics match. Empty export paths, missing directories,
  directory paths, and write failures use the reference diagnostics and exit
  1; `test/cli_tests.sh` checks all five formats on `/dev/full` when available,
  expecting `No space left on device (os error 28)`. Evidence:
  `export_csv_empty_file`, `exit_export_empty_path`,
  `exit_export_missing_dir`, and `exit_export_directory_path` match. Tests:
  `test/cli_tests.sh` covers create errors for all five formats and write
  failures including a multi-command intermediate write.
- Guard failure leaves no export file and exits 1 in both tools. Evidence:
  `export_guard_no_file` (`-r 1 --export-json out.json 'true && true'`)
  matches. Tests: differential probe and `test/cli_tests.sh`.
- Debug numeric boundaries match the reference. `--debug-mode -r 1 'sleep
  1.7976931348623157e308'` exits 0 and prints the 307-character `Wall Time`
  value with unit `h`; the retained `Outliers:` and `95% CI` lines remain
  compatibility differences. Negative zero and subnormal notation are
  described under numeric notation above. Tests: `test_metrics.f90`
  (`test_shared_change_and_factor_formatting`), `test_export.f90`
  (`test_number_notation`), and `test/cli_tests.sh`.

## Console report

Hyperfart prints the reference table layout: `Benchmark N: name (runs)`
followed by a table with `mean`, `±`, `σ`, `min`, `…`, `max` for multiple runs
or `Value` for one run, reference labels (`Wall Time`, `CPU time`, `User time`,
`System time`, `Memory`, `CPU cycles`, `Instructions`, `Cache references`,
`Cache misses`, `Branch misses`), automatic units, and `Change`/`Factor`
values for commands after the first. The console report retains three extra
lines: `Outliers: <label> <count>[, <label> <count>...]` after the table rows,
`95% CI [<unit>]: <lower> .. <upper>` (or `N/A`) for the primary metric, and
`Effect size vs first (Cohen's d): [+-]<value>` (or `N/A`) for commands after
the first. The reference table has none of these lines. Evidence:
`report_default_nontty`, `report_two_commands`, `report_single_run`,
`report_command_names`, `report_parameter_unused_suffix`,
`report_units_explicit`, `report_outliers_line`, `report_auto_units_sleep`,
and the `report_style_*` and `report_tty_*` probes diverge only on those
retained stdout lines. Tests: `test/cli_tests.sh` asserts the table layout,
exact retained-line syntax, labels, CI and Cohen's d placement, and
`test_export.f90` asserts exact table, color, compact, and retained-line text.

- `--style` and terminal behavior match. Hyperfart accepts `auto`, `basic`,
  `full`, `nocolor`, `color`, and `none`. Explicit `full` and `color` emit ANSI
  escapes even without a TTY; `basic` and `nocolor` suppress them; `none`
  suppresses the report on stdout while keeping warnings on stderr and stdout
  exports. `auto`/unset resolves to `basic` when stdout is not a TTY or any
  command output policy is `inherit`, to `nocolor` on a TTY with `TERM`
  absent/`unknown`/`dumb` or nonempty `NO_COLOR`, and to `full` otherwise. On a
  TTY narrower than 110 columns with known width, labels carry `[unit]` and
  value cells omit unit suffixes. Evidence: `report_style_auto`,
  `report_style_basic`, `report_style_full`, `report_style_nocolor`,
  `report_style_color`, `report_tty_auto_narrow`, `report_tty_auto_wide`,
  `report_tty_default_narrow`, and `report_tty_default_wide` diverge only on
  the retained stdout lines, and `report_style_none` matches. Tests:
  `test/cli_tests.sh` covers explicit and PTY style layouts; `test_export.f90`
  covers colors, compact labels, and warning colors.
- Interactive progress renders on stderr for `full` and `nocolor` when stderr
  is a TTY, and is hidden for `basic`, `color`, `none`, and non-TTY stderr.
  Explicit `full`/`nocolor` still render progress when stdout is a pipe, while
  `auto`/unset on a stdout pipe or `--output inherit` resolves to `basic` and
  hides progress. The templates, braille spinner cycle with 80 ms steady
  ticks, `max(0, width - 48)`-cell `█`/`░` bar, `Benchmark N: <name>` headers,
  green estimate and colored headers for `full`, plain text for `nocolor`,
  `HH:MM:SS`/`Nd HH:MM:SS` ETA and elapsed format, 16-slot ETA estimator,
  phase messages, terminal-width wrapping, and clear sequences follow the
  reference. Progress clears before reports, warnings, exports, and error
  lines on success and failure, and the SIGALRM timer and signal handler are
  disarmed and restored when progress finishes or aborts. The terminal width is
  queried for each draw; a mid-run resize changes subsequent frames and each
  clear uses the row count of the previous frame at the width at which it was
  drawn. Evidence:
  `progress_full_stderr_tty_w80`, `progress_full_stderr_tty_w60`,
  `progress_nocolor_stderr_tty_w80`, `progress_auto_both_tty_w80`,
  `progress_basic_stderr_tty_hidden`,
  `progress_warmup_prepare_stderr_tty_w80`, `progress_shell_stderr_tty_w80`,
  `progress_two_commands_stderr_tty_w80`,
  `progress_failure_stderr_tty_w80`, and
  `progress_resize_stderr_tty_w80_to_w40` match the reference under the
  progress stream normalization rule; ten reference and ten candidate
  repetitions per probe produced zero variants for the resize probe. The
  resize reproducer attaches stderr to an 80-column PTY, starts `--style
  nocolor -r 1 -w 0 'sleep 0.25'`, changes `TIOCSWINSZ` to 40 columns after
  the wide initial frame, and observes the wide 32-cell-bar frame cleared with
  two rows (`\x1b[1A` plus two clears) followed by width-40 frames cleared
  with three rows (`\x1b[2A` plus three clears) and exit 0 in both binaries.
  Tests: `test/test_progress.f90`, `test/cli_tests.sh` PTY progress and resize
  blocks, and the ten probes. Exceptions: live ETA, elapsed, and estimate
  numeric values and spinner tick timing or frame count depend on scheduling
  and are normalized in probes; Windows spinner and console behavior are not
  implemented or measured. Progress display width strips ANSI CSI sequences and
  computes width with `unicode_display_width` in `src/display_width.f90`:
  ASCII and single-column Unicode (braille, bar glyphs, `µ`) match the
  reference, East Asian Wide/Fullwidth characters count 2, combining and
  zero-width marks count 0, and wide emoji ZWJ clusters count their width-2
  base. A 40-column stderr PTY with `--style nocolor -r 1 -w 0 -n <name>
  'sleep 0.25'` matches the reference row-clear counts for the documented
  26-CJK, 25-combining-pair, and five-family-ZWJ names (four, three, and three
  rows). Residual unported Unicode sequence rules are an accepted
  compatibility limit; the residual rules and reproducer are under [explicit
  compatibility exceptions](#explicit-compatibility-exceptions).
- Automatic report units match. Hyperfart selects report units from the metric
  mean (using the first command's mean for compared rows when present and
  nonzero) for time `ns`/`µs`/`ms`/`s`/`min`/`h`, memory
  `B`/`KiB`/`MiB`/`GiB`/`TiB`, and counters `count`/`k`/`M`/`B`; explicit
  suffixes override. Table values print three decimals for `s` and one decimal
  otherwise; retained CI values use six decimals for time, three for scaled
  memory, whole bytes for memory in `B`, and one decimal for counters.
  Evidence: `report_auto_units_sleep`, `report_units_explicit`, and
  `metrics_auto_units_markdown` match on table layout and units, with the
  report probes diverging only on retained stdout lines. Tests:
  `test/cli_tests.sh` asserts table unit selection and precision, and
  `test_export.f90` asserts counter units, CI precision, and skip-unavailable
  omission.
- Warnings and outlier display match. Hyperfart prints the reference
  fast-shell, ignored-failure, and initial-run outlier warnings on stderr with
  the one-space leading line, two-space `Warning: ` prefix, and optional yellow
  prefix; no low-run warning is printed. The initial-run outlier warning is
  timing-dependent and is normalized out of differential observations. The
  retained `Outliers:` line carries labeled counts per complete selected
  metric. Evidence: `report_low_run_warning` and `report_fast_shell_warning`
  match; `report_outliers_line` diverges only on the retained `Outliers:` and
  `95% CI` lines. Tests: `test/cli_tests.sh` asserts the exact warning text,
  absence of low-run warnings, and retained lines; `test_export.f90` asserts
  warning messages, color formatting, and fast-shell threshold boundaries.

## Parameters, names, shells, and guards

- Tiny decimal parameter scan compatibility exception. Hyperfine rejects
  `-P d 0.123456789012 0.123456789013 -D 0.000000000001` with `Parameter range
  is too large` and exit 1; hyperfart accepts two values with exit 0. Evidence:
  `param_scan_decimal_12_places`. This is the documented exception in
  [explicit compatibility exceptions](#explicit-compatibility-exceptions).
  Tests: `test_cli.f90` asserts the 12-decimal scan and the exact probe range;
  `test/cli_tests.sh` checks the two exported parameter values.
- Empty and duplicate parameter names. Hyperfine accepts empty names with
  `-L '' a,b` and `-P '' 1 2` and displays the suffix `( = value)`; hyperfart
  emits the same suffix. Duplicate `-L` names exit 1 with `Error: Duplicate
  parameter names: <names>` in both tools. Evidence:
  `param_list_empty_name_csv`, `param_scan_empty_name_csv`,
  `param_list_duplicate_name_probe`, `exit_param_list_duplicate_name` all
  match. Tests: `test_cli.f90` asserts empty-name suffixes and duplicate exit
  status; `test/cli_tests.sh` checks empty-name display and duplicate
  diagnostic.
- Environment-prefixed display names and unused parameters match the
  reference: without `-n`, the base name is the substituted environment
  assignments in `--env` order formatted as `NAME=<shell-quoted value>` joined
  by spaces followed by the substituted command line; with `-n` the base name
  is the substituted name without an environment prefix. A parameter counts as
  used when `{name}` appears in the command template or in any raw `--env`
  value template before substitution; otherwise the unused suffix appends in
  definition order. CSV uses the base name, console and Markdown use the base
  name plus suffix, and JSON carries `name` only when the base name differs
  from `command` plus the sorted substituted `environment` object. Evidence:
  `param_unused_env_markdown`, `param_unused_env_fixed_markdown`,
  `param_name_positional_csv`, `param_name_one_two_commands_csv`,
  `param_name_one_expanded_csv`, `param_name_placeholder_csv`,
  `param_name_unused_suffix_markdown`, `param_scan_name_placeholder_csv`, and
  the parameter order/escape probes `param_scan_integer_csv`,
  `param_scan_decimal_csv`, `param_scan_negative_range_csv`,
  `param_scan_int32_boundary_csv`, `param_scan_large_decimal_step`,
  `param_list_cartesian_order_log`, `param_list_escapes_csv`,
  `param_list_empty_tokens_csv`, `param_list_overlapping_substitution`,
  `param_direct_tokenization` match. JSON fields are asserted in
  `test_export.f90` and `test/cli_tests.sh` while the whole-file JSON probes
  diverge only on the metadata identity exception. Tests: `test_cli.f90` covers
  placeholder use, quoting, and explicit-name behavior; `test_environment.f90`
  covers shell quoting; `test_export.f90` covers JSON/CSV/Markdown forms.
- Shell option validation matches. Empty, whitespace-only, and unterminated
  `--shell` values exit 1 with the reference diagnostics; repeated `--shell`
  uses the last value; `-S`/`-N` conflict rules match the reference parse
  errors with `hyperfart` as the program name. A missing shell executable exits
  1 with exactly `Error: Could not measure shell execution time. Make sure you
  can run '<shell argv...> -c ""'.` and no warning, with shell argv tokens
  shell-quoted. Evidence: `exit_shell_empty`, `exit_shell_whitespace`,
  `exit_shell_unterminated`, `shell_custom_unterminated`,
  `cli_repeated_shell_long`, and `shell_missing_executable_calibration` all
  match; shell selection probes `shell_default_short`, `shell_none_short`,
  `shell_none_long`, `shell_custom_name`, `shell_custom_multitoken`, and
  `life_shell_selection_custom` match. Tests: `test_cli.f90` classifies shell
  parse errors; `test/cli_tests.sh` checks shell argument validation, repeated
  `--shell`, and the exact calibration diagnostic and empty stderr warning
  check.
- Direct command parsing. An unterminated direct quote exits 1 with `Error:
  Failed to parse command '<text>': missing closing quote`; a whitespace-only
  direct command exits 1 with `Error: Can not execute empty command`; an empty
  argument string remains a parse error with exit 2. Shell mode accepts
  whitespace-only command text. Evidence:
  `param_direct_unterminated_quote`, `cli_whitespace_command`, and
  `cli_empty_command` match. Tests: `test_cli.f90` asserts parse-time
  acceptance and deferred errors; `test/cli_tests.sh` checks the exit statuses
  and diagnostics.
- Guard acceptance matches. Quoted, escaped, and attached operators are
  accepted; `-N`, `--shell=none`, shell mode, and `--help` bypass the guard in
  both tools; both scan substituted command lines. Guard failures exit 1 with
  reference wording using `hyperfart` in the `--env` example. Evidence:
  `guard_quoted_operator`, `guard_escaped_operator`,
  `guard_attached_operator`, `guard_n_bypass`, `guard_shell_bypass`,
  `guard_help_bypass`, `guard_no_shell_explicit`, `guard_operator`, and
  `guard_expanded_parameters` match; `guard_assignment` and
  `exit_guard_assignment` differ only in the example program name. Tests:
  `test_shell_syntax.f90`, `test_cli.f90`, and `test/cli_tests.sh`.
- Shell-syntax scanner scope and reference match decisions. The scanner is
  byte-oriented and follows the reference tokenizer: unquoted standalone
  tokens `&&`, `||`, `|`, `;`, `>`, `>>`, and `<` trigger the guard, while
  quoted, escaped, attached, and inside-quote operator text does not.
  Command substitution `$(...)`, arithmetic substitution `$((...))`,
  backtick substitution, subshell and brace groups, and heredoc delimiters
  and bodies are not parsed as shell constructs. A standalone operator token
  inside one of those constructs triggers the guard, as in
  `echo $(echo a && echo b)`, `(echo a && echo b)`,
  `{ echo a && echo b; }`, a backtick-wrapped `true && false`, and a heredoc
  body containing `hello && echo bad`. Quoted or escaped operator text
  inside them does not trigger the guard, as in `echo $(echo "a && b")`,
  `echo $((1 + 2))`, a backtick command with a quoted operator, and
  `cat <<'EOF'`. When the guard passes in direct mode, the command is
  tokenized as literal arguments: `echo $(printf hi)`, `echo $((1+2))`,
  `echo $(echo a; echo b)`, and quoted-operator substitution forms print
  literal text, while `cat <<'EOF'` runs `cat` and exits 1 with the command
  failure diagnostic. `-N` and `--shell=none` bypass the guard and pass the
  raw text as literal argv; `-S` and `--shell=default` execute the constructs
  through the shell, including heredoc content and nested `$(...)`. This
  matches hyperfine 2.0.0. Evidence: `test/test_shell_syntax.f90` adds unit
  vectors for these tokenizer cases and `test/test_shell_syntax_edge.py`
  pins the end-to-end guard, direct-mode, `-N`, `-S`, and `--shell=default`
  behavior; the 40 `parameters`, `shells`, and `guards` differential probes
  record 38 matches, the 2 divergences are `param_scan_decimal_12_places`,
  the 12-decimal scan exception above, and `guard_assignment`, the guard
  assignment program-name identity above.

## Partial failure and session behavior

- Later command failure. Hyperfart prints each command's report before cleanup
  and before the next command, so an earlier completed command's report is
  printed before a later command fails with exit 1. `fail_later_command` (`-r
  10 true false`) diverges only on the retained `Outliers:` and `95% CI` lines
  for the printed first command. Evidence: `fail_later_command`; file creation
  and report ordering are covered by `test_streams.py` and
  `test/cli_tests.sh`.
- Ignored failure warnings match. Hyperfine and hyperfart both print `  Warning:
  Ignoring non-zero exit code.` once per command with at least one ignored
  recorded failure; hyperfart does not print a low-run warning. Evidence:
  `fail_ignored_all_warning` (`-r 2 -i false`) matches. Tests:
  `test/cli_tests.sh` asserts the two-line stderr block and single warning for
  one and two failing runs.
- Signal codes and diagnostics. Hyperfine and hyperfart both accept a
  specific-code ignore list value of `137` for SIGKILL and both report `128 +
  signal` in JSON; signal failures use the phase and ignore-failure hint
  diagnostic. Evidence: `fail_ignored_specific_signal_code` and
  `fail_signal_diagnostic` match. `fail_signal_exit_code_json` and
  `fail_ignored_signal_all_exit_code` remain divergent only on the JSON
  metadata identity exception and retained stdout lines; both observations
  record `"exit_code": 137` and match after identity substitution. Lifecycle
  failure diagnostics match the reference wrapped form;
  `life_failure_setup_export` matches and
  `life_failure_cleanup`/`life_failure_cleanup_export` match on exit status,
  empty export file state, and report-before-cleanup ordering while diverging
  only on the retained `Outliers:` and `95% CI` stdout lines. Tests:
  `test_posix.f90`, `test_export.f90`, `test_streams.py`, and
  `test/cli_tests.sh` cover signal mapping, JSON output, lifecycle diagnostics,
  and report/export states.

## hyperfart-plot reference scripts

The reference scripts are the eight Python files in `scripts/` at hyperfine
2.0.0 commit `c5161524980522320c7d3425e714cc0965a869a5` (715 lines total:
`advanced_statistics.py` 66, `plot_benchmark_comparison.py` 91,
`plot_histogram.py` 131, `plot_parametrized.py` 123, `plot_progression.py` 95,
`plot_utils.py` 74, `plot_whisker.py` 76, `welch_ttest.py` 59). The table records
reference behavior and current `hyperfart-plot` behavior with the decision for
each script and the shared output model.

| Reference script | Reference behavior and options | Current hyperfart-plot behavior | Decision |
| --- | --- | --- | --- |
| `plot_utils.py` | Shared 10-entry `METRICS` table (`scripts/plot_utils.py:17-29`): `time_wall_clock` (`Wall-clock time`, s), `time_cpu` (`Total CPU time`, s), `time_user` (`User CPU time`, s), `time_system` (`System CPU time`, s), `memory_peak_resident` (`Peak resident memory`, MiB, scale `1024**2`), and unscaled counters `cpu_cycles`, `instructions`, `cache_references`, `cache_misses`, `branch_misses` with labels `CPU cycles`, `Completed CPU instructions`, `Cache references`, `Cache misses`, `Mispredicted branches`. `--metric` choices restrict to that table (`31-39`); an omitted metric uses `primary_metric` or `time_wall_clock` (`59-62`); all input files must share one primary metric (`60-66`); the selected metric must be in the table (`68-69`) and in every result `summary` (`41-47`); `parser.error` exits 2 and uses `result.get('name', result['command'])` in the unavailable-metric diagnostic (`41-47`). | Accepts any metric name present with a numeric value in every measurement (`src/plot_json.f90:109-386`), accepts repeated `--metric NAME`/`--metric=NAME` with distinct names as an ordered metric list in command-line order (duplicate exact names exit 2 before reads), prints the raw metric name as `Metric: <name>`, prints terminal summary tables with 4-significant-digit human-readable values and unit suffixes (` s` for raw time, ` B` for raw memory bytes, bracketed unit tokens verbatim, no suffix for counters) and terminal chart base-unit values in 17-significant-digit scientific notation, and renders axis ticks and bar labels in histogram, whisker, progression, comparison, and parametrized SVG as fixed decimal values with metric unit suffixes where the metric label supplies a unit. Opt-in `--reference-metrics` applies the exact 10-entry reference table labels (`Wall-clock time`, `Total CPU time`, `User CPU time`, `System CPU time`, `Peak resident memory`, `CPU cycles`, `Completed CPU instructions`, `Cache references`, `Cache misses`, `Mispredicted branches`), units (`s` for time, `MiB` for memory, no unit brackets for counters), and scales (`1024**2` for `memory_peak_resident`, 1 for others), restricts selected metric names case-sensitively to the table with exit 2 before reads for unknown explicit `--metric` or after parse before output for unknown omitted-metric `primary_metric`, replaces every human-readable metric label and default title with the table axis label across terminal, SVG, and HTML output, and scales displayed values before summaries, charts, comparison, parametrized output, and `--min`/`--max` display-unit bounds while keeping raw metric names in diagnostics; without the flag the raw metric name, base units, and arbitrary metric names remain unchanged (`src/plot_stats.f90`; `src/hyperfart_plot.f90`; `docs/usage.md`). Requires `schema_version` 2, `metadata` with `hyperfine_version` or `hyperfart_version`, `primary_metric`, and non-empty `results`; document and metric failures exit 1 with `Error:`; CLI errors exit 2. Comparison and parametrized modes require the same selected metric across files (`src/hyperfart_plot.f90:377-417`); independent per-file summaries may use different primary metrics. | Match/extension for `--metric` selection, repeated ordered multi-metric selection, metric presence validation, and shared-metric validation in multi-file comparison and parametrized modes, and opt-in `--reference-metrics` match/extension for the exact 10-entry reference labels, units, and axis labels, `1024**2` MiB scaling, unscaled unitless counter labels, selected-metric table restriction, reference labels across terminal/SVG/HTML output, and display-unit `--min`/`--max` bounds. Deliberate documented divergence for default raw metric labels, base units, and arbitrary metric-name acceptance when `--reference-metrics` is absent, argparse diagnostics and exit behavior (including reference unavailable-metric diagnostics that include the result display name), required JSON schema metadata, and 3-decimal/range-line versus aligned 4-significant-digit human terminal summary tables and 17-significant-digit scientific notation for terminal chart and other non-axis values. |
| `plot_histogram.py` | Single `file`; `--metric`; `--title`; comma-separated `--labels`; `--bins` (integer or auto default); `--legend-location` with 12 choices; `--type` (`bar`, `barstacked`, `step`, `stepfilled`); `-o`/`--output`; `--min`/`--t-min`; `--max`/`--t-max`; `--log-count`; overlays all commands in one matplotlib figure and calls `plt.savefig(..., dpi=600)` or `plt.show()` (`scripts/plot_histogram.py:24-70,100-127`). | `--histogram`, `--bins` integer 1..100 default 10, `--min`/`--t-min` finite decimal histogram lower bound, `--max`/`--t-max` finite decimal histogram upper bound, `--svg`, `--html`; per-command ASCII histograms and stacked SVG/HTML panels; one or more input files. Without `--min`/`--t-min` and `--max`/`--t-max`, equal-width bins span each command's `[min, max]`, counts sum to the sample count, empty bins remain, and all-equal values give one bin; terminal histogram output bytes are unchanged (`docs/usage.md` Histogram binning; `test/test_hyperfart_plot.py`). With `--min`/`--t-min` only, the value must be finite and less than every command's data maximum, requires histogram output, bins span `[lower, data_max]` per command, samples strictly below `lower` are excluded while endpoints are included, counts sum to in-range samples, the `samples=` header stays the total input count, and lower empty bins remain. With `--max`/`--t-max` only, the value must be finite and greater than every command's data minimum, requires histogram output, bins span `[data_min, upper]` per command, samples strictly above `upper` are excluded while endpoints are included, all-equal data with `upper > value` bins over `[value, upper]` with values at the lower endpoint in the first bin, and upper empty bins remain. With both bounds, the finite values must satisfy `lower < upper`, bins span `[lower, upper]` per command, samples outside the range are excluded while endpoints are included, a range with no samples produces `N` bins with all counts 0, and the `samples=` header stays the total input count. Terminal, SVG, and HTML histogram output apply the effective bounds (`src/plot_render.f90`; `src/hyperfart_plot.f90`; `test/test_plot.f90`; `test/test_hyperfart_plot.py`). Histogram SVG output draws selective non-overlapping x-axis boundary tick labels in fixed decimal notation with explicit unit suffixes and inward endpoint anchoring when centered labels would cross the viewBox edge, a y-axis count scale with mapped integer tick labels, and bar-top count labels for non-zero bins; it omits per-bin range labels and `count=` text and skips colliding bar-top labels processed left to right; terminal histogram output, option semantics, `--summary-json`, and non-histogram chart bytes stay unchanged (`docs/usage.md` SVG histogram output; `src/plot_render.f90`; `test/test_plot.f90`; `test/test_hyperfart_plot.py`). `--title TEXT` and `--title=TEXT` set the SVG and HTML `<title>` to the XML-escaped title with no fixed prefix for histogram output (including default charts), leaving terminal output and non-histogram charts unchanged; missing, empty, duplicate, chart-less, and parametrized combinations exit 2. `--log-count` scales terminal `#` bars by `log(count + 1)` with extent 40 and SVG/HTML `<rect>` heights with extent 100, normalized by each command's own maximum bin count, mapping count 0 to an empty bar or 0-height `<rect>`, mapping the maximum count to the full extent, clamping larger counts to the extent, and leaving terminal header text, terminal range labels, terminal `count=` text, SVG x tick labels, y-axis integer labels, bar-top count labels, bar colors, panel geometry, title text, XML structure, default terminal bytes, and non-histogram output unchanged while SVG bar heights, bar-top label positions, and y-axis tick positions change under scaling; duplicate `--log-count` and `--log-count` without histogram output exit 2 before inputs or files are written, and `--log-count=1` remains an unknown option (`src/plot_render.f90` `histogram_log_bar`; `test/test_plot.f90`; `test/test_hyperfart_plot.py`). `--labels TEXT` and `--labels=TEXT` supply comma-separated histogram panel labels in input result order, split on commas with whitespace preserved; empty elements, duplicate option occurrences, duplicate identical labels, count mismatches against the single input file's result count, multiple input files, and use without histogram or whisker output exit 2 with a lowercase `error:` and usage line, with count validation after the file parses before stdout or chart writes. `--labels` replaces terminal histogram panel headers with `  Histogram for Command N: <label> (bins=..., samples=...):` using the raw label and SVG/HTML panel labels with `Command N: <escaped label>` through the XML escaper, while summary table `Command` cells, comparison and parametrized sections, progression output, bins, counts, terminal range labels, SVG/HTML x ticks, y ticks, bar count labels, titles, and non-histogram default bytes stay unchanged; it combines with `--log-count`, `--title`, `--bins`, `--min`, and `--max` (`src/hyperfart_plot.f90`; `src/plot_render.f90`; `test/test_plot.f90`; `test/test_hyperfart_plot.py`). | Match/extension for explicit integer `--bins` bin count, current histogram SVG presentation with fixed-decimal unit x ticks, y-axis count scale, bar-top counts, collision suppression, and no per-bin range labels or `count=` text, `--min`/`--t-min` finite-value validation, histogram-output requirement, effective `[lower, data_max]` range, out-of-range exclusion, terminal histogram and non-histogram default bytes unchanged, count-sum rules, `--max`/`--t-max` finite-value validation, histogram-output requirement, upper-only `[data_min, upper]` and combined `[lower, upper]` ranges, out-of-range exclusion, endpoint inclusion, empty in-range zero-count bins, and terminal histogram and non-histogram default bytes unchanged, `--title` SVG/HTML chart title for histogram output with escaped text, no prefix, and stricter validation (missing, empty, duplicate, requiring `--svg` or `--html`, and rejecting parametrized), `--log-count` deterministic integer `log(count + 1)` bar scaling with per-command maximum normalization, unchanged counts, x tick labels, y-axis and bar-top count labels, and terminal/non-histogram default bytes while SVG bar heights and y tick positions change, and stricter validation (duplicate rejected and histogram output required), deterministic ASCII/SVG/HTML output, multiple input files, data-driven display-name panel labels using `result.get("name", result["command"])` when `--labels` is absent, and opt-in `--labels` comma-separated histogram panel labels with whitespace preserved, stricter validation (missing, empty, duplicate option or duplicate identical label, count mismatch, multiple files, and histogram or whisker output required exit 2), single input file, raw terminal panel-header labels, XML-escaped SVG/HTML panel labels, and terminal histogram and non-histogram default bytes unchanged. Deliberate documented divergence for automatic bins, `--legend-location`, `--type`, raster `-o`/`--output`, and `plt.show()`. |
| `plot_whisker.py` | Single `file`; `--metric`; `--title`; `--sort-by median`; comma-separated `--labels`; `-o`/`--output`; matplotlib boxplot with 1.5 IQR whiskers, rainbow box colors, rotated x labels, and `ylim(0, None)` (`scripts/plot_whisker.py:28-72`). | `--whisker`, `--sort-by median`, `--svg`, `--html`; type-7 linear-interpolation quartiles, `IQR = Q3 - Q1`, fences `Q1 - 1.5*IQR` and `Q3 + 1.5*IQR`, lower whisker at the smallest sample at or above the lower fence, upper whisker at the largest sample at or below the upper fence, fliers strictly outside the fences in ascending order, per-command ASCII and stacked SVG/HTML charts, one or more input files; `--sort-by` accepts only `median` case-sensitively, defaults to no sorting, requires `--whisker`, rejects missing, empty, invalid, and duplicate values with exit 2, and orders panels in stable ascending type-7 median order with equal medians preserving input order (`src/plot_stats.f90`; `docs/usage.md` Whisker statistics; `test/test_hyperfart_plot.py`). Whisker SVG panels use height 240, a shared global value span across sampled commands with a visible ` shared scale` metadata note, a per-panel vertical value axis with five fixed-decimal tick labels (or one midpoint tick when the span is zero) and unit suffixes (`s` for raw `time_*` or bracketed time tokens, `B` for raw `memory_peak_resident`, bracketed tokens verbatim, none for counters or other metrics), sub-second time ticks converted to ` ms` (four-decimal seconds precision scaled to one-decimal milliseconds, trailing zeros trimmed) while values at or above 1 s and non-time units stay unscaled, a left gutter capped at x 300 with oversized, duplicate, and overlapping tick labels omitted rather than clipped, metadata text `samples=<N> fliers=<K> shared scale` with no `min`/`q1`/`median`/`q3`/`max`/whisker/`iqr`/`flier_values` text, an 8px minimum display box height centered on the true midpoint and clamped to the plot area while median, whisker, cap, tick, and flier coordinates stay true, a box `<rect>` at x 368 with width 64 and `stroke="#333333" stroke-width="1"` emitted before the whiskers, a median `<line>` from x 368 to 432 with `stroke="#000000" stroke-width="2"` emitted after the caps, whisker `<line>` elements at x 400 with `stroke="#666666" stroke-width="1"` from the displayed box edge to the true endpoint, end-cap `<line>` elements spanning x 384 to 416 with `stroke="#333333" stroke-width="2"`, explicit 2px-reach degenerate handling that omits a collapsed side's whisker and cap and emits one annotation `<text>` at x 40, y top + 84 with `Whiskers equal quartiles; stems omitted`, `Lower whisker equals quartile; stem omitted`, or `Upper whisker equals quartile; stem omitted`, flier `<circle>` elements emitted last with radius 3 and `cx = 448 + offset` offsets cycling `0,+10,-10` outside the box x range 368 to 432, and 7/5/3 `<line>` elements per populated panel for both/one/both-omitted visible sides or two per empty panel. Terminal whisker output and option semantics stay unchanged (`src/hyperfart_plot.f90`; `src/plot_render.f90`; `docs/usage.md` SVG whisker output; `test/test_plot.f90`; `test/test_hyperfart_plot.py`). `--title TEXT` and `--title=TEXT` set the SVG and HTML `<title>` to the XML-escaped title with no fixed prefix for whisker charts, changing only the escaped title text while terminal output, panel geometry, labels, metadata, and output bytes without `--title` stay unchanged; missing, empty, duplicate, chart-less, and parametrized combinations exit 2. `--labels TEXT` and `--labels=TEXT` supply comma-separated whisker panel labels in input result order with comma splitting that preserves surrounding whitespace and rejects empty elements, duplicate option occurrences, duplicate identical labels, count mismatches, multiple input files, and use without histogram or whisker output with exit 2 before inputs or chart writes; labels follow their commands when `--sort-by median` reorders panels, terminal sorted headers keep the original input command index and that command's label, and SVG/HTML sorted panels carry the label of the command in output order. Terminal whisker headers become `  Whisker for Command N: <label> (samples=...):` with raw label text, SVG/HTML panels use `Command N: <escaped label>` through the XML escaper, and stat lines, fliers, plots, panel geometry, axis ticks, metadata, summary table `Command` cells, comparison and parametrized output, progression output, and default bytes without `--labels` stay unchanged (`src/hyperfart_plot.f90`; `src/plot_render.f90`; `test/test_plot.f90`; `test/test_hyperfart_plot.py`). | Match/extension for type-7 quartiles, 1.5 IQR fences, whiskers, fliers, deterministic output, current whisker SVG presentation with value axis, fixed-decimal unit ticks with sub-second ms scaling, 8px minimum box display height, `shared scale` metadata, 2px-reach degenerate-IQR annotations, narrow box and caps, and outside-box flier `cx` spread, `--sort-by median` stable ascending type-7 median panel order with default none and validation requiring `--whisker` and rejecting missing, empty, invalid, and duplicate values with exit 2, `--title` SVG/HTML chart title for whisker output with escaped text, no prefix, and stricter validation (missing, empty, duplicate, requiring `--svg` or `--html`, and rejecting parametrized), data-driven display-name panel labels using `result.get("name", result["command"])` when `--labels` is absent, and opt-in `--labels` comma-separated whisker panel labels with whitespace preserved, median-sort label reordering, raw terminal headers, XML-escaped SVG/HTML panel labels, single input file, and stricter validation (missing, empty, duplicate option or duplicate identical label, count mismatch, multiple files, and histogram or whisker output required exit 2) with unchanged default bytes when `--labels` is absent. Deliberate documented divergence for rainbow colors, rotated labels, `-o`/`--output`, and `plt.show()`. |
| `plot_progression.py` | Single `file`; `--metric`; `--title`; `-o`/`--output`; `-w`/`--moving-average-width` (default `max(1, N/5)`); `--no-moving-average`; combined scatter and moving-average line for all results with a legend; edge-padded moving average with `np.pad(..., (num_runs // 2, num_runs - 1 - num_runs // 2), mode="edge")` and `np.convolve(..., mode="valid")` (`scripts/plot_progression.py:24-48,62-91`). | `--progression`, `--moving-average-width` long form and `-w N`, `-wN`, and `-w=N` aliases 1..10000 (default `max(1, N/5)` with integer division), `--no-moving-average`, `--svg`, `--html`; the edge-padded moving-average formula and default width match (`src/plot_stats.f90:131-162`; `docs/usage.md` Moving-average semantics); per-command ASCII and SVG/HTML panels; one or more input files. Progression SVG now uses 240-unit panels, total height `50 + max(1, command_count) * 240 + 20`, panel top `50 + (i - 1) * 240`, baseline `top + 200`, plot right 760, dynamic left gutter `plot_left = min(300, max(40, 12 + 6 * max_label_len + 6))`, a horizontal baseline and vertical value axis, right-aligned fixed-decimal y-axis tick labels with metric unit suffixes (`s` for raw `time_*`, `B` for raw `memory_peak_resident`, bracketed tokens verbatim, no suffix for counters or unknown units), counts-only metadata `samples=<N> moving_average_width=<W or none>` with the old `min=`/`max=` scientific metadata removed, integer sample-index x ticks at `baseline + 16` with stride `max(1, (N - 1 + 3) / 4)` capped at five candidates and endpoint-first duplicate/overflow/collision omission, sample circles radius 3 `#4c72b0`, and a `#dd8452` moving-average polyline when enabled; `--no-moving-average` omits the polyline. Exact minimum and maximum remain in terminal progression output and `--summary-json`; terminal progression output and option semantics stay unchanged, while default progression SVG/HTML bytes change in F33c. `--title TEXT` and `--title=TEXT` set the SVG and HTML `<title>` to the XML-escaped title with no fixed prefix for progression charts, leaving terminal output unchanged; missing, empty, duplicate, chart-less, and parametrized combinations exit 2. | Match/extension for moving-average math, default width, `-w N`, `-wN`, and `-w=N` aliases for `--moving-average-width` with the same 1..10000 bounds, default `max(1, N/5)`, progression-only requirement, and unchanged terminal output, `--no-moving-average`, current progression SVG presentation with axes, fixed-decimal unit ticks, counts-only metadata, collision/overflow fallback, and deterministic bytes, `--title` SVG/HTML chart title for progression output with escaped text, no prefix, and stricter validation (missing, empty, duplicate, requiring `--svg` or `--html`, and rejecting parametrized), and data-driven display-name panel labels using `result.get("name", result["command"])`. Deliberate documented divergence for `-o`/`--output` and interactive overlay. Reference argparse diagnostics and integer-bounds divergence remains recorded separately in `Matrix decisions`. |
| `plot_benchmark_comparison.py` | One or more `files`; `--metric`; `--title`; `--benchmark-names` (argparse `nargs="+"`, one space-separated token per input file, `scripts/plot_benchmark_comparison.py:32-34`); `-o`/`--output`; asserts the count matches input files (`45-48`, an `AssertionError`, not argparse exit 2); asserts all files contain the same result display-name list `[b.get("name", b["command"]) for b in results]` (`51-57`), plots per-command mean per file, uses those display names as bar/legend labels, and labels files by supplied `--benchmark-names` values or `filename.stem` (`59-62,68-87`). | `--comparison`; one or more files; requires the same selected metric, same result count, identical display-name lists, and the same order, where a result display name is `result.get("name", result["command"])` (`src/plot_json.f90:388-398`); values are per-command means; command labels use display names, terminal comparison rows and summary JSON keep raw input paths by default, and default SVG/HTML file lines use `file_basename` basenames (`src/plot_stats.f90`); deterministic ASCII and SVG/HTML panels with a shared `low = min(0, gmin)`/`high = max(0, gmax)` scale, horizontal baseline and vertical y-axis, right-aligned fixed-decimal unit y ticks (one `0` tick at baseline for zero span), dynamic gutter, and fixed-decimal bar labels `f: <value>[ unit]` centered below bars with left-to-right omission when a label crosses the viewBox or overlaps a kept tick or earlier bar label; old ASCII scientific bar labels are removed from SVG; a mismatch exits 1 with `Error:` before output (`src/hyperfart_plot.f90:377-403,590-622`; `docs/usage.md` Comparison data validation). `--title TEXT` and `--title=TEXT` set the SVG and HTML `<title>` to the XML-escaped title with no fixed prefix for comparison charts, leaving terminal output unchanged; missing, empty, duplicate, chart-less, and parametrized combinations exit 2. `--benchmark-names TEXT` and `--benchmark-names=TEXT` supply comma-separated comparison file labels in input file order through the shared `split_label_list` helper in `src/plot_stats.f90`, with comma splitting that preserves surrounding whitespace and rejects missing, empty, empty-element, duplicate-option, duplicate identical label, count mismatch against input file count, and use without `--comparison` with exit 2, empty stdout, and no chart file before inputs are read; when set, labels replace terminal comparison row labels (raw) and SVG/HTML comparison file text lines `f: <label>` (XML-escaped and control-byte filtered) and appear verbatim in summary JSON `label`, while per-file `File:` paths, command/legend display names, comparison matching and diagnostics, title, metric, subtitle, bar labels, geometry, colors, and terminal/`--summary-json` behavior stay unchanged (`src/plot_stats.f90`; `src/hyperfart_plot.f90`; `src/plot_render.f90`; `test/test_plot.f90`; `test/test_hyperfart_plot.py`). | Match/extension for result-count, order, and display-name comparison validation, shared-metric validation, per-command mean values, multiple files, current comparison SVG presentation with basename default labels, fixed-decimal unit ticks and bar labels, axis lines, crowding fallback, and deterministic bytes, `--title` SVG/HTML chart title for comparison output with escaped text, no prefix, and stricter validation (missing, empty, duplicate, requiring `--svg` or `--html`, and rejecting parametrized), labelling commands by display name using `result.get("name", result["command"])`, and opt-in `--benchmark-names` comparison file labels with comma-separated bounded CLI form sharing `--labels` parsing, whitespace preserved, raw terminal and XML-escaped SVG/HTML file labels, unchanged command/legend display names and comparison matching, and stricter validation (missing, empty, empty element, duplicate option or duplicate identical label, count mismatch, and comparison output required exit 2). Deliberate documented divergence for raw-path terminal/summary JSON default labels, `-o`/`--output`, and `plt.show()`; default SVG labels now use basenames. |
| `plot_parametrized.py` | One or more `file`; `--metric`; deprecated `--parameter-name` writes a warning and parameters are inferred (`scripts/plot_parametrized.py:25-30,49-53`); `--log-x`; `--log-y`/`--log-time`; comma-separated `--titles`; `-o`/`--output`; requires exactly one parameter per benchmark and the same parameter name across benchmarks and files, otherwise writes `fatal:` and exits 1 (`55-91`); matplotlib errorbar plot with per-result mean and stddev, `float("nan")` as `yerr` when summary `stddev` is null (`95-100`), `ylim(0, None)` unless `--log-y` (`100-119`). | `--parametrized`, `--svg`, `--html`; one or more files; validates exactly one parameter per result, the same parameter name across all results and files, the shared metric, and finite numeric parameter values; plots mean ± stddev with shared x and y scales across results and files, with one-sample `stddev` emitted as `0.0` (`src/plot_stats.f90`; `docs/usage.md` Parametrized data validation); deterministic terminal output and 240-unit SVG/HTML panels; terminal file labels and summary JSON `path`/`label` use raw paths unless `--titles` sets the label, while default SVG/HTML `File:` panel labels use `file_basename` basenames (`src/plot_stats.f90`); SVG panels include y-axis ticks with fixed-decimal unit suffixes, x-axis fixed-decimal parameter ticks (linear or log-spaced), horizontal baseline and vertical y-axis, counts-only metadata `points=<N>`, errorbars, caps, and radius-3 circles, with the old scientific `x_min`/`x_max`/`y_min`/`y_max` subtitle and per-point `parameter=... mean=... stddev=... command=...` text removed; exact points and display names remain in terminal output and summary JSON. `--log-x` applies a deterministic logarithmic parameter x mapping to SVG/HTML ticks and coordinates while leaving terminal parametrized output and summary JSON unchanged; `--log-y`/`--log-time` apply a logarithmic metric y mapping to terminal plot columns and SVG/HTML y ticks and coordinates, and wider log y tick labels can widen the left gutter and shift SVG x positions; non-positive or non-finite bounds exit 1 with `Error:` after inputs parse, duplicate or mixed aliases exit 2, both flags require `--parametrized`, and `-log=1` forms remain unknown options. `--titles TEXT` and `--titles=TEXT` supply comma-separated parametrized file titles in input file order through shared `split_label_list` parsing with whitespace preserved and the existing bounded validation, replacing terminal `File:` panel labels (raw) and SVG/HTML `File:` panel labels (XML-escaped and control-byte filtered) while per-file terminal summary paths, summary table `Command` cells, SVG `<title>`, metrics, ticks, geometry, colors, XML structure, and summary JSON `path` stay unchanged; summary JSON `label` uses the supplied title. Terminal output, `--summary-json`, option validation, and option semantics otherwise stay unchanged; default parametrized SVG/HTML bytes change in F33c. | Match/extension for one-parameter, same-name, and shared-metric validation, mean plotting, display-name labels, opt-in `--log-x` logarithmic parameter x mapping for SVG/HTML with log-spaced x ticks, changed x coordinates, and unchanged terminal output and summary JSON, opt-in `--log-y`/`--log-time` logarithmic metric y mapping for terminal, SVG, and HTML with shared global `y_min`/`y_max`, log-spaced y ticks, changed y ticks/coordinates, possible gutter shift, unchanged metric labels/units, XML structure, and summary JSON, independent combination of both axes, and opt-in `--titles` parametrized file titles mapped to raw terminal and XML-escaped SVG/HTML `File:` labels with default SVG basenames unchanged per-file summary paths, and stricter validation for all three options. Deliberate documented divergence for one-sample standard deviation: the reference passes `float("nan")` as `yerr` for null summary `stddev`, while `hyperfart-plot` emits `stddev=0.0`; also deprecated `--parameter-name`, `-o`/`--output`, and `plt.show()`. |
| `advanced_statistics.py` | Single `file`; `--metric`; `--time-unit` (`second` or `millisecond`) for `time_*` metrics only (`scripts/advanced_statistics.py:20-34`); prints metric label, runs, mean/stddev/median/min/max, percentiles `P_05 .. P_95`, `P_25 .. P_75`, and IQR from `np.percentile(values, [5, 25, 75, 95])` (type-7 linear interpolation) with 3-decimal unit formatting (`36-60`). | Each command prints an aligned ASCII summary table with `Command`, `Field`, and `Value` columns, an ASCII `-` separator, and rows `Count`, `Mean`, `StdDev`, `Median`, `Min`, `Max`, `Ci95Lower`, `Ci95Upper`, `Outliers`, optional `P_05`, `P_25`, `P_75`, `P_95`, `IQR` after `Outliers` with `--percentiles`, and for commands after the first `WelchT`, `WelchDf`, `WelchP`, `CohensD`; real values use 4-significant-digit fixed or compact scientific formatting, `Count`/`Outliers` are integers, raw time values append ` s`, raw `memory_peak_resident` bytes append ` B`, hardware counters and unknown metrics append a bracketed unit token from the `Metric:` label when present, and Welch/Cohen fields are dimensionless (`docs/usage.md` Output and statistics). Percentile values use type-7 linear interpolation in base units or reference display units; optional `--time-unit second|millisecond` converts per-file terminal summary time values for `time_*` metrics with an explicit ` s` or ` ms` suffix and millisecond scaling by 1000, rejects any non-time selected metric with exit 2, and leaves charts, comparison, parametrized, summary JSON, and SVG/HTML bytes unchanged. Table columns expand with `unicode_display_width` for long or UTF-8 command labels, values, and unit tokens instead of truncating or wrapping (`src/hyperfart_plot.f90`, `src/plot_render.f90`; `src/plot_stats.f90:143-163`). Repeated `--metric NAME`/`--metric=NAME` with distinct names selects an ordered metric list in command-line order (duplicate exact names exit 2 during parsing, and two or more selected metrics combined with any chart selector or chart output exit 2 before reads), builds one analysis per (input file, selected metric) pair in file-major, metric-major order, prints the per-file header and summary table format for each pair separated by one blank line, applies `--reference-metrics` labels/units/MiB scaling and `--time-unit` independently per selected metric, and keeps single-metric stderr and summary bytes unchanged. Opt-in `--summary-json FILE` and `--summary-json=FILE` write a deterministic machine-readable `hyperfart-plot-summary/v1` JSON document with fixed key order, two-space indentation, LF line endings, one trailing newline, one `files` entry per (input file, selected metric) pair in file-major, metric-major order keeping the existing v1 file keys (single-metric bytes unchanged), per-command statistics, always-present type-7 percentiles, nullable CI95/Welch/Cohen fields, and optional `comparison` and `parametrized` blocks, written only after validation and chart output and leaving terminal, SVG, and HTML bytes unchanged (`src/hyperfart_plot.f90`; `src/plot_render.f90`; `test/test_plot.f90`; `test/test_hyperfart_plot.py`; `docs/usage.md` Summary JSON output). | Match/extension for runs and mean/stddev/median/min/max fields plus CI95, outlier counts, Welch, Cohen's d, optional `--percentiles` type-7 percentile bands (`P_05`, `P_25`, `P_75`, `P_95`, `IQR`), aligned ASCII summary tables with 4-significant-digit human formatting, explicit ` s`/` B`/`MiB`/bracketed unit suffixes, display-width column expansion, and unchanged summary JSON/chart bytes, optional `--time-unit second|millisecond` conversion on `time_*` metrics with explicit ` s`/` ms` suffix, 1000 scaling, and exit 2 for non-time selected metrics with unchanged chart, comparison, parametrized, summary JSON, and SVG/HTML bytes, repeated `--metric NAME`/`--metric=NAME` ordered multi-metric selection with deterministic file-major, metric-major sections, duplicate-name and chart-conflict validation before reads, per-metric reference/time-unit behavior, optional `--summary-json FILE`/`--summary-json=FILE` deterministic machine-readable summary JSON extension with fixed schema and formatting, additive multi-metric `files` entries using existing v1 keys, and unchanged existing output bytes, and display-name command cells using `result.get("name", result["command"])`. Deliberate documented divergence for 3-decimal/range-line reference formatting and aligned 4-significant-digit human terminal summary tables. |
| `welch_ttest.py` | Single `file`; `--metric`; requires exactly two benchmarks and at least two measurements per benchmark, otherwise `parser.error` exits 2 (`scripts/welch_ttest.py:22-34`); calls scipy `stats.ttest_ind(X, Y, equal_var=False)` for a two-sided Welch t-test (`40`); rejects a non-finite p with `parser.error` (`41-42`); prints `t` and `p` with 3 decimals and a `p < 0.05` significance verdict (`44-55`). | Two-sided Welch t-test with Welch-Satterthwaite degrees of freedom and p from a regularized incomplete beta continued fraction bounded at 400 iterations; prints `WelchT`, `WelchDf`, `WelchP` for every command after the first against the first command in the same file and `CohensD`; prints `N/A` when either sample has fewer than 2 values or the denominator is zero (`docs/usage.md` Output and statistics; `test/test_hyperfart_plot.py` Welch cases); no two-benchmark-only mode and no significance verdict. | Match/extension for two-sided Welch t and p math, all-commands-against-first comparisons, degrees of freedom, Cohen's d, and display-name command labels using `result.get("name", result["command"])`. Deliberate documented divergence for the two-benchmark-only restriction, non-finite p error behavior, 3-decimal formatting, and `p < 0.05` significance verdict. |
| Output and dependency model | Eight Python scripts run through `uv` (Python >=3.10) with matplotlib, numpy, scipy, and pyqt6 declared across their PEP 723 headers; plots open interactive windows through `plt.show()` or write image files through `-o`/`--output` (`scripts/plot_histogram.py:2-8,125-127`; `plot_whisker.py:2-7,70-72`; `plot_progression.py:2-8,89-91`; `plot_benchmark_comparison.py:2-8,85-87`; `plot_parametrized.py:2-7,117-119`; `advanced_statistics.py:2-6`; `welch_ttest.py:2-6`). | `bin/hyperfart-plot` is 335,832 bytes, sha256 `b0a016ed0c4a3144a4ef6e450490b916044c06d4a5bdea117f52b59a1ba04a21`, built with only the Fortran runtime and libc (runtime dependency gate: `ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1`), with no Python, matplotlib, numpy, scipy, or pyqt6 dependency; emits deterministic byte-identical ASCII, self-contained SVG, self-contained HTML, and machine-readable summary JSON; opens no GUI and writes no raster images. `bin/hyperfart-mcp` remains 291,224 bytes, sha256 `af16b7ee4b7c8570cae49037faea802a3bd54fcc1efc567199086385cfd2a163`, unchanged from the F33c code/layout change from the shared `src/plot_stats.f90` object; MCP source, protocol, CLI, and output behavior are unchanged in F33d, F33f, and F34; terminal output, `--summary-json`, and non-whisker SVG/HTML bytes are unchanged in F34, and the whisker SVG/HTML palette, geometry, units, metadata, and degenerate-IQR annotations are updated as described in the `plot_whisker.py` row. | Deliberate documented divergence accepted without follow-up; measured runtime dependency and deterministic output properties (`test/test_runtime_dependencies.py`, `test/test_hyperfart_plot.py`). Keep terminal, SVG, HTML, and summary JSON output. |

Shared result `name` behavior: the reference scripts select each result
display name with `result.get("name", result["command"])` for labels, legends,
diagnostics, or command matching (`scripts/plot_utils.py:46`,
`plot_histogram.py:80`, `plot_whisker.py:43`, `plot_progression.py:81`,
`plot_benchmark_comparison.py:51-57`, `advanced_statistics.py:49`,
`welch_ttest.py:31`). `hyperfart-plot` applies the same fallback rule: an
optional string `name` is the result display name when present (including an
empty string, without trimming), and `command` is used when `name` is absent.
Display names are used for terminal summary table `Command` cells, comparison
and parametrized labels, SVG/HTML chart labels, and comparison command matching
(`src/plot_json.f90:388-398`). `--labels` overrides only histogram and whisker
chart panel labels when set; `--benchmark-names` overrides only comparison file
labels when set; `--titles` overrides only parametrized file panel labels when
set; summary table `Command` cells, parametrized command and point labels,
comparison command labels and matching, progression output, and all behavior when these
options are absent keep the `name`-then-`command` fallback. A non-string `name`
exits 1 with an `Error:`
diagnostic naming result field `'name'`, which is part of the existing strict
JSON schema divergence. Reference unavailable-metric diagnostics that include
the display name remain within the documented argparse/diagnostic divergence.

### Matrix decisions

Match/extension (27 items): summary statistics (count or runs, mean, stddev,
median, min, max); two-sided Welch t and p math with an own incomplete-beta
implementation and degrees-of-freedom output for every command after the first;
Cohen's d; 95% confidence intervals and outlier counts; type-7 quartiles and
1.5 IQR whisker fences; optional `--sort-by median` stable ascending type-7
median whisker panel ordering with default none and validation requiring
`--whisker` with exit 2 for missing, empty, invalid, and duplicate values;
edge-padded moving-average math and default
`max(1, N/5)`; `-w N`, `-wN`, and `-w=N` aliases for
`--moving-average-width` with the same 1..10000 bounds, default
`max(1, N/5)`, progression-only requirement, and unchanged output; explicit
integer histogram bin count and count-sum rules; optional histogram display
lower bound with `--min`/`--t-min` finite decimal validation, histogram-output
requirement, effective `[lower, data_max]` range, out-of-range exclusion, and
unchanged default bytes; optional histogram display upper bound with
`--max`/`--t-max` finite decimal validation, histogram-output requirement,
effective `[data_min, upper]` or combined `[lower, upper]` range, out-of-range
exclusion, endpoint inclusion, empty in-range zero-count bins, and unchanged
default bytes;
command-count, order, and display-name comparison validation with
display-name labels; parametrized one-parameter, same-name, and shared-metric
validation, optional `--log-x` logarithmic parametrized parameter x mapping
for SVG and HTML with unchanged terminal output, y mapping, labels, geometry,
and default bytes and stricter validation (requires `--parametrized`, duplicate
rejected, and non-positive parameters exit 1), and optional `--log-y`/`--log-time`
logarithmic parametrized metric y mapping for terminal, SVG, and HTML with
shared global `y_min`/`y_max`, unchanged labels, subtitle, geometry, metric
labels and units, and default bytes and stricter validation (aliases share
duplicate rejection, requires `--parametrized`, non-positive or non-finite y
bounds exit 1, and independent combination with `--log-x`); optional
`--percentiles` type-7 percentile bands (`P_05`, `P_25`,
`P_75`, `P_95`, `IQR`) with unchanged default output and chart bytes; repeated
`--metric NAME`/`--metric=NAME` multi-metric selection with an ordered metric
list, deterministic file-major, metric-major terminal sections separated by one
blank line, duplicate exact-name diagnostics and chart-selector/output conflicts
before reads, per-metric `--reference-metrics` and `--time-unit` application,
unchanged single-metric bytes, and additive multi-metric
`hyperfart-plot-summary/v1` `files` entries using the existing v1 keys; optional
`--summary-json FILE`/`--summary-json=FILE` deterministic machine-readable
summary JSON output with fixed `hyperfart-plot-summary/v1` schema, key order,
two-space indentation, LF line endings, one trailing newline, nullable optional
statistics, raw non-ASCII byte preservation, and optional `comparison` and
`parametrized` blocks, leaving terminal, SVG, and HTML bytes unchanged;
optional
result `name` display-name fallback (`name` when present and `command`
otherwise) for terminal headings, chart labels, and comparison command
matching; optional `--time-unit second|millisecond` conversion on `time_*`
metrics with explicit ` s`/` ms` suffix, millisecond 1000 scaling, exit 2 for
non-time selected metrics, and unchanged default, chart, comparison,
parametrized, and SVG/HTML bytes; optional `--title TEXT`/`--title=TEXT`
SVG and HTML chart title for histogram, progression, whisker, and comparison
output with escaped title text, no fixed prefix, unchanged default and terminal
bytes, and stricter validation (missing, empty, duplicate, requiring `--svg` or
`--html`, and rejecting parametrized); optional `--log-count` histogram
logarithmic bar scaling with per-command maximum normalization and stricter
validation (duplicate rejected and histogram output required); optional
`--labels` comma-separated histogram and whisker labels with whitespace
preserved, stricter validation (missing, empty, duplicate option or duplicate
identical label, count mismatch, multiple files, and histogram or whisker
output required exit 2), single input file, raw terminal panel-header labels,
XML-escaped SVG/HTML panel labels, median-sort label reordering, and unchanged
absent-option `name`/`command` fallback and default bytes; optional
`--benchmark-names` comma-separated comparison file labels with whitespace
preserved, stricter validation (missing, empty, duplicate option or duplicate
identical label, count mismatch against input file count, and comparison output
required exit 2), one or more input files, raw terminal comparison row labels,
XML-escaped SVG/HTML comparison file labels, unchanged per-file `File:` paths,
command/legend display names, comparison matching, title, metric, subtitle, bar
labels, geometry, and default bytes; optional `--titles` comma-separated
parametrized file titles mapped to `File:` panel labels with shared
`split_label_list` parsing, whitespace preserved, raw terminal and XML-escaped
SVG/HTML labels, unchanged per-file summary paths, command/point display names,
comparison matching, title, metrics, subtitles, geometry, and default bytes,
and stricter validation (missing, empty, empty element, duplicate option or
duplicate identical title, count mismatch, zero files, and parametrized output
required exit 2); optional `--reference-metrics` opt-in reference metric table
with exact 10-entry case-sensitive names, labels, units, axis labels,
`1024**2` MiB scaling, unscaled unitless counters, selected-metric restriction
with exit 2 unknown-metric validation, reference labels in terminal/SVG/HTML
output and default titles, display-unit `--min`/`--max` bounds, and unchanged
default bytes, raw labels, base units, and arbitrary metric names without the
flag; deterministic
ASCII/SVG/HTML output and zero Python runtime dependency.

Deliberate documented divergences accepted without follow-up (11 items), split
into 2 default-mode decisions and 9 accepted non-goal divergences:

Default-mode decisions (2 items):

1. The default raw metric labels, base units, and arbitrary metric-name
   acceptance when `--reference-metrics` is absent.
2. 3-decimal/range-line reference formatting and aligned 4-significant-digit
   human terminal summary tables with 17-significant-digit scientific notation
   in terminal chart and other non-axis values in `hyperfart-plot`.

Accepted non-goal divergences (9 items):

1. Matplotlib GUI `plt.show()`.
2. Raster `-o`/`--output` images.
3. `--legend-location`.
4. `--type`.
5. Deprecated `--parameter-name`.
6. Automatic histogram bins.
7. Reference argparse diagnostics and exit behavior with JSON schema
   strictness differences and integer option bounds (`--bins` 1..100 versus
   unrestricted integer or auto; `--moving-average-width` 1..10000 versus
   unrestricted integer).
8. The Welch significance verdict and two-benchmark-only mode.
9. Parametrized one-sample standard deviation null handling (`float("nan")` in
   the reference versus `0.0`).

Follow-up: none (0 items). The options and extensions listed in the matrix
above are implemented. Repeated `--metric` multi-metric selection is implemented
as an additive extension to `--metric` and `--summary-json`: it adds no new
option or schema version, keeps single-metric bytes unchanged, and rejects chart
combinations before reads. Optional deterministic percentiles output (`P_05`,
`P_25`, `P_75`, `P_95`, `IQR`) is provided by `--percentiles`, which prints
those rows per command with type-7 linear interpolation without changing
charts, SVG/HTML bytes, summary JSON, or the summary table unit formatting. Optional
`--summary-json FILE`/`--summary-json=FILE` provides a deterministic
machine-readable `hyperfart-plot-summary/v1` JSON document with per-file
statistics, type-7 percentiles, optional comparison and parametrized blocks,
and unchanged terminal, SVG, and HTML bytes. The
reference prints the range lines `P_05 .. P_95`, `P_25 .. P_75`, and
`IQR = P_75 - P_25` (`scripts/advanced_statistics.py:45-60`). The 11 deliberate
documented divergences stay accepted: the 2 default-mode decisions and 9
accepted non-goal divergences listed above, including default raw metric
labels, base units, and arbitrary metric-name acceptance without
`--reference-metrics`, and the 3-decimal/range-line and aligned
4-significant-digit human summary table formatting difference. The historical
hyperfart-plot divergence review is in
[Measurement](measurement.md#phase-2-increment-1-record-hyperfart-plot-divergence-ranking).

## Explicit compatibility exceptions

- **Program identity in help, version, usage lines, and the guard example.**
  Scope: help, version, parse-error usage lines, and the guard assignment
  example. Hyperfart prints `hyperfart 0.1.0`, shorter help prose, wrapping,
  blank-line whitespace, and example set, and `hyperfart` in parse-error
  `Usage:` lines and the guard `--env` example; hyperfine prints `hyperfine
  2.0.0` and its longer help prose and examples with `hyperfine` in usage and
  guard examples. Rationale: the project identity fixes the `hyperfart` program
  name and `0.1.0` version, so help, version, usage lines, and the guard
  example use that identity while option order, parse diagnostics, exit
  statuses, and option text remain the reference behavior. Evidence: the 37
  diverging probes listed under [CLI and parsing](#cli-and-parsing) in
  `bench/differential-linux-x86_64.json`: `cli_help_long`, `cli_help_short`,
  `cli_version_long`, `cli_version_short`, `cli_help_with_command`,
  `cli_version_with_command`, `cli_unknown_long`, `cli_unknown_short`,
  `cli_missing_command`, `cli_equals_param_list`, `cli_equals_param_scan`,
  `cli_repeated_runs`, `cli_repeated_warmup`, `cli_repeated_metrics`,
  `cli_repeated_style`, `cli_repeated_show_output`,
  `cli_conflict_shell_short`, `cli_conflict_shell_long`,
  `cli_conflict_no_shell_long`, `cli_conflict_show_output_output`,
  `cli_conflict_show_output_style`, `cli_show_output_equals`,
  `cli_abbrev_option`, `cli_standalone_unit_option`, `exit_runs_negative`,
  `exit_warmup_negative`, `exit_no_command_after_options`,
  `exit_guard_assignment`, `exit_export_duplicate`,
  `exit_param_scan_negative_step`, `exit_param_scan_missing_values`,
  `exit_param_list_step_conflict`, `exit_param_step_without_scan`,
  `exit_setup_repeated`, `exit_cleanup_repeated`,
  `exit_missing_command_after_dd`, and `guard_assignment`. Tests:
  `test_cli.f90` asserts hyperfart help identity, parse-error structure and
  classification, and the `--output`/`--input` help lines; `test/cli_tests.sh`
  asserts `-h`/`-V`, `--reference`, style parsing and conflicts, and hyperfart
  usage lines. Falsifier: any help, version, usage, or guard difference beyond
  the hyperfart/hyperfine identity wording described in this scope would refute
  it.
- **12-decimal parameter scan range.** Scope: decimal parameter scans with up
  to 12 decimal places whose value count is at most 100000, including
  `-P d 0.123456789012 0.123456789013 -D 0.000000000001`. Hyperfart accepts the
  range and emits two values; hyperfine rejects it with `Parameter range is too
  large` and exit 1 because its `range_step_size_hint` computes
  `(end - start + 1) / step` with `Decimal` arithmetic in
  `src/parameter/range_step.rs` at the pinned commit, where the `+ 1` term
  inflates a tiny step span past the 100000 limit. Rationale: hyperfart's
  fixed-point scaled-int64 decimal parser preserves exact 12-decimal bounds and
  the requested scan count, so the tiny range is accepted rather than rejected
  by the reference's size-hint formula. Evidence:
  `param_scan_decimal_12_places` in `bench/differential-linux-x86_64.json`.
  Tests: `test_cli.f90` accepts 12 decimal places and the exact probe range;
  `test/cli_tests.sh` checks the two exported values.
- **Invalid debug input diagnostic.** Scope: hidden `--debug-mode` input
  validation for a non-`sleep` benchmark command, malformed or empty `sleep`
  seconds, invalid custom `--shell` overhead, and invalid setup, prepare,
  conclude, or cleanup commands. Hyperfart exits 1 with an
  `Error: Invalid --debug-mode ...` diagnostic; the reference panics with exit
  101 in `MockExecutor::extract_time` at `src/benchmark/executor.rs:341:9`
  (assertion for a non-`sleep` command) or `:347:18` (unwrap for malformed or
  empty sleep seconds). Rationale: hyperfart validates invalid debug input and
  emits its existing option diagnostic instead of a Rust panic and exit 101.
  Evidence: the nine diverging probes `debug_invalid_command`,
  `debug_invalid_sleep_parse`, `debug_invalid_sleep_empty`,
  `debug_invalid_shell_overhead`, `debug_invalid_shell_overhead_parse`,
  `debug_invalid_setup_command`, `debug_invalid_prepare_command`,
  `debug_invalid_conclude_command`, and `debug_invalid_cleanup_command` in
  `bench/differential-linux-x86_64.json`. The differential harness normalizes
  only the variable Rust panic thread id (`thread 'main' (<n>) panicked` to
  `thread 'main' (<tid>) panicked`), preserving the panic location, assertion
  or unwrap message, and backtrace note. Tests: `test/cli_tests.sh` and
  `test/test_iteration.py` assert the invalid debug input diagnostics, exit
  status, and valid debug lifecycle behavior. Falsifier: any invalid debug
  input where hyperfart changes exit status or diagnostic wording beyond this
  scope, or any non-panic diagnostic difference where the reference does not
  panic, would refute it.
- **JSON metadata identity.** Scope: JSON exports and whole-file JSON probe
  comparisons. Hyperfine writes `"hyperfine_version": "2.0.0"`; hyperfart
  writes `"hyperfart_version": "0.1.0"`. All other JSON metadata, schema,
  field order, summary ordering, counter shapes, and numeric values match the
  reference after substituting those two metadata values. Rationale: the
  decision fixes `hyperfart` as the program identity and its version string;
  the field name follows the project name. Evidence: the 24 diverging probes
  with an `out.json` effect listed under [Exports](#exports) match after
  substituting only the metadata key and value, and `export_stdout_json`
  matches in its export suffix after the same substitution. Tests:
  `test_export.f90` and `test/cli_tests.sh` assert `hyperfart_version` `0.1.0`
  alongside the full reference JSON schema, ordering, and notation; the
  differential substitution check is reproducible from the committed report.
  The falsifier is any JSON difference outside that metadata line.
- **Retained confidence interval and Cohen's d in the console report.**
  Scope: console report standard output only; exports do not include these
  lines. Both tools print the reference table with mean, standard deviation,
  minimum, and maximum; hyperfart retains a two-sided 95% Student t confidence
  interval on the primary metric as `95% CI [<unit>]: <lower> .. <upper>` (or
  `N/A` for one run) and a Cohen's d effect-size line after the first command
  as `Effect size vs first (Cohen's d): [+-]<value>` (or `N/A`). Rationale:
  these are existing scientifically grounded additions named by the project
  plan. Evidence: the `report_*`, `report_tty_*`, `life_failure_cleanup*`,
  `fail_later_command`, and `export_stdout_*` probes differ from the reference
  only by these retained lines (and JSON metadata identity where applicable)
  in `bench/differential-linux-x86_64.json`. Tests: `test/cli_tests.sh` and
  `test/test_export.f90` assert the table layout, exact retained-line syntax,
  CI and Cohen's d placement and values, and the `N/A` forms;
  `test/test_streams.py` checks report and lifecycle `Benchmark` heading
  presence and ordering.
- **Retained outlier counts in the console report.** Scope: console report
  standard output only; the reference table does not show an outlier count and
  emits an initial-run outlier warning on stderr. Hyperfart prints `Outliers:
  <label> <count>[, <label> <count>...]` after the table rows, with one count
  per complete selected metric in selection order and labels such as `Wall
  Time`, `Memory`, and `CPU time`. Rationale: the existing scientific report
  retains per-metric outlier counts. Evidence: `report_default_nontty`,
  `report_outliers_line`, and the other report, lifecycle, failure, and stdout
  export probes in `bench/differential-linux-x86_64.json`; the differential
  harness normalizes only each count to `<n>` and keeps the labels and line
  visible. Tests: `test/cli_tests.sh` and `test_export.f90` assert the exact
  labeled `Outliers:` line for default, multi-metric, memory-first, and
  counter selections. The scope is console report only; exports are unchanged.
- **Unported Unicode display-width sequence rules.** Scope: interactive
  progress rendering on stderr TTYs. `progress_display_width` strips ANSI CSI
  sequences and calls `unicode_display_width` (`src/display_width.f90`), so
  East Asian Wide/Fullwidth scalars count 2, combining and zero-width marks
  count 0, and wide emoji ZWJ clusters count their width-2 base; the 40-column
  PTY reference row clears for 26 CJK, 25 `a\u0301` pairs, and five
  family-ZWJ sequences match (four, three, and three rows). Residual unported
  `unicode-width 0.2.2` rules: CRLF, VS16 and emoji presentation, keycap and
  emoji modifier sequences, punctuation variation-selector pairs, script
  ligatures (Arabic, Buginese, Hebrew, Khmer, Kirat Rai, Lisu, Old Turkic,
  Tifinagh), `Prepend` characters outside the five prepended marks U+0605,
  U+070F, U+0890, U+0891, and U+08E2, and unassigned-property edge cases.
  Accepted limit: progress display names or messages containing those
  sequence rules on a narrow terminal are not ported. Reproducer: a 40-column
  stderr PTY with `--style nocolor -r 1 -w 0 -n <name> 'sleep 0.25'` where
  `<name>` contains a residual sequence such as `a\r\nb` or a VS16 emoji.
  Historical evidence is in the
  [measurement](measurement.md#phase-1-f20-decision-record) and
  [hyperfine-parity-plan](hyperfine-parity-plan.md#phase-1-f20-decision-record)
  records. Tests: `test/test_progress.f90` pins the Unicode width and row-clear
  counts.
  The reference clear-row computation uses hyperfine `src/output/progress_bar.rs`
  with `Cargo.lock` pinning `indicatif 0.17.4`, `console 0.15.11`, and
  `unicode-width 0.2.2` (indicatif also pins a direct `unicode-width 0.1.14`
  dependency and enables its own `unicode-width` feature plus
  `console/unicode-width`); `indicatif`
  `src/style.rs:41-49,407-445,681-722` and `src/draw_target.rs:503-518` and
  `console` `src/utils.rs:73-75,709-723` route width through `unicode-width`.
  `unicode-width 0.2.2` `src/lib.rs:56-122` defines the wide, combining, emoji
  ZWJ/modifier/presentation, and script-ligature rules; `src/tables.rs` is
  22,869 lines and 1,563,226 bytes (sha256
  `4c3e673da24634c269562ca4d3652b494542c78cafe56da69d23df9178adffd4`) and
  declares `UNICODE_VERSION: (u8, u8, u8) = (17, 0, 0);`. Its generator
  `scripts/unicode.py` fetches Unicode 17.0.0 data files from `unicode.org` that
  are not locally present; local Python `unicodedata` is 16.0.0. Current local
  tables `src/display_width_tables.inc` (8,015 bytes, sha256
  `433a3cfc455ac68148a795070cefc7131eba37b4c5b2a38253da11991f8025c2`) are
  Unicode 16.0.0 data (122 East Asian W/F ranges, 368 Mn/Me/Cf ranges), and
  unassigned-property/data-version edge cases are part of the accepted residual.
  The observable residual difference is limited to wrapped-row clear sequences
  on narrow terminals when command names or progress messages contain those
  unported sequences; ASCII, single-column, wide, combining, and family-ZWJ
  behavior matches, and no build or runtime dependency is added.
All options described in this document are implemented. Remaining differences
are the explicit exceptions above and the platform and instrument limits
below.

## Windows and platform limits

Windows `cmd.exe` shell handling is not implemented in hyperfart; the Unix
default shell is `sh`. Windows behavior was not measured against a built
reference. macOS behavior is measured by the committed attempt 2 report
`bench/differential-macos-arm64.json` (333 probes as recorded before placeholder
removal: 228 match, 92 diverge, 7 unavailable, 6 nondeterministic; 5 Linux-only
probes unavailable on macOS). The retained macOS counter code (`cpu_cycles` and
`instructions` only, with cache and branch counters rejected pre-run) is not
built in required CI. Windows `cmd.exe`, spinner, and console behavior are not
implemented or measured.

Permission-denied counter collection is probed on Linux with a seccomp filter
that returns EACCES for `perf_event_open`: `metrics_permission_denied` and
`metrics_permission_denied_all_csv` both match. The filter denies at the
syscall boundary; `perf_event_paranoid` remained 2 and no restricted account
was used, so kernel-side capability, cgroup, and paranoid checks are not
exercised. The measured Linux x86_64 host is
`Linux 7.3.8-378.current x86_64` with `perf_event_paranoid = 2`, where all five
counters were available in direct mode. The stable reference path is
`reference/hyperfine-2.0.0/target/release/hyperfine`, resolved relative to the
repository root, with `reference/hyperfine-2.0.0` as the pinned checkout root;
the stable path is absent on this host until the rebuild procedure in
`docs/hyperfine-parity-plan.md` is run. Re-verified 2026-12-30: the residual
`/tmp/hf-ref-impl` and `/tmp/hf-ref-audit` directories retain only `.git/index`
and `target/release/{build,deps}` with no top-level `target/release/hyperfine`,
and the pinned Linux x86-64 ELF reference binary remains at
`/tmp/hf-ref-impl/target/release/deps/hyperfine-489996c7328fcd0e` and
`/tmp/hf-ref-audit/target/release/deps/hyperfine-489996c7328fcd0e` as recorded
historical provenance (1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0`), and the refreshed Linux differential report resolves that same
reference path; `/usr/bin/hyperfine` 2.0.0 (1,440,664 bytes, sha256
`196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d`) is not
the pinned source-built reference, the macOS attempt 2 run built the pinned
reference on macOS arm64 (Mach-O 64-bit arm64 executable, 1,183,216 bytes,
sha256
`c881167949119b935d9ec81bf7ad381005e50d6f59d31a5b0feaf583ab89028d`, `hyperfine
2.0.0`, pin `c5161524980522320c7d3425e714cc0965a869a5`, clean worktree), a
direct `--metrics all` run exited 0 with all five counter CSV
columns, and no restricted account was used. Interactive progress follows the reference on Unix TTYs, including a
live mid-run resize from 80 to 40 columns
(`progress_resize_stderr_tty_w80_to_w40` matches). Progress display width uses
the Unicode display-width core for wide and combining characters and emoji ZWJ
clusters; residual unported sequence rules are recorded under explicit
compatibility exceptions. The timing-dependent spinner tick timing or frame
count and live ETA, elapsed, and estimate values are normalized in the progress
probes. Post-clap `Error:` prefix color matches the reference style rules
(`diagnostics_error_prefix_full` matches). See `docs/measurement.md` and
`docs/hyperfine-parity-plan.md` for the platform and instrument limits.
