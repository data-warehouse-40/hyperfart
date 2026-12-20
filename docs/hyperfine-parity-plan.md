# Hyperfine compatibility plan

## Target and baseline

The target is behavioral compatibility on Linux and macOS with hyperfine 2.0.0
at commit `c5161524980522320c7d3425e714cc0965a869a5`, except for differences
explicitly agreed upon. This plan records the completed reference audit run on
the Linux host on 2026-12-20. The audit covers Linux x86_64 only. macOS and
Windows behavior was not run against a built reference.

Hyperfine is the compatibility reference and an excellent tool. The audit
measures hyperfine's behavior to define the compatibility target and makes no
speed, size, or language comparison between Rust and Fortran. The choice to
implement hyperfart in Fortran is a separate, good-humored argument that
Fortran deserves much more attention for what it is good at; it is not an
attack on hyperfine, Rust, or their users.

The hyperfart baseline is commit
`282b55fd553dfb425cd11e3ecf35c076809bad83`. On the audit host,
`make clean && make build && make test` exited 0 at that commit. The existing
unit tests, `test/cli_tests.sh`, `test/test_iteration.py`, and
`test/test_streams.py` passed. The audit branch is `audit/hyperfine-reference`,
based on that commit; the audit does not change hyperfart's production source,
existing tests, `Makefile`, CI workflow, or out-of-scope documentation.

The increment 3a implementation baseline is commit
`5b4a8ecc5265f8cded4fa0f3514f03b4f288d917`; `make clean && make build && make test`
exited 0 at that baseline. Increment 3a changes the parsing, validation, exit
policy, diagnostics, signal mapping, and parameter edge cases described below.

The direction remains to match parity first and then add scientifically
grounded capabilities. Hyperfart retains its confidence intervals and Cohen's
d. Their exact presentation is an open decision, not an opt-in removal.

## Reference provenance and settled facts

The reference source is <https://github.com/sharkdp/hyperfine>. On 2026-12-20,
`git ls-remote --tags https://github.com/sharkdp/hyperfine.git 'refs/tags/v2.0.*'`
returned:

```text
b33755fe1fca8bcc1f182c773ca3ab040bfe517d	refs/tags/v2.0.0
ccc84495ec747e0f650ff229df21a54558c2ac80	refs/tags/v2.0.0-alpha.1
d746117b419f3303f4b6263bba5b1e4bf0e6fa8c	refs/tags/v2.0.0-alpha.2
```

No newer 2.0.X tag exists. Tag `v2.0.0` points to
`b33755fe1fca8bcc1f182c773ca3ab040bfe517d`. The pin
`c5161524980522320c7d3425e714cc0965a869a5` is one commit after the tag:
`c516152 test(integration): ignore ambient forced color`. `git diff --stat
v2.0.0 c5161524...` reports `tests/common.rs | 1 +`. The product source at the
pin therefore matches the `v2.0.0` release tag. The pin stays because no newer
2.0.X release exists and the only change after the tag is a test-helper line.

Reference build commands recorded by the audit:

```sh
git clone https://github.com/sharkdp/hyperfine.git /tmp/hf-ref-impl
cd /tmp/hf-ref-impl
git fetch origin c5161524980522320c7d3425e714cc0965a869a5
git checkout c5161524980522320c7d3425e714cc0965a869a5
cargo +1.99.1 build --release --locked
```

`Cargo.toml` declares `rust-version = "1.97.0"` and `Cargo.lock` is present.
The default `rustc 1.93.0` rejects the build; toolchain `1.99.1` is installed
and was used. The toolchain versions are `rustc 1.99.1
(58cf8f9c3 2026-10-13)` and `cargo 1.99.1 (5f94df478 2026-08-27)`. The built
binary is `/tmp/hf-ref-impl/target/release/hyperfine`, size 1,390,536 bytes,
sha256 `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`.
`--version` prints `hyperfine 2.0.0`. `/usr/bin/hyperfine` reported
`hyperfine 2.0.0` but was not used because its source provenance is unverified.

The audit host is Solus 4.9 with `Linux 7.3.8-378.current x86_64`
(`Linux-7.3.8-378.current-x86_64-with-glibc2.44`), GNU Fortran and GCC 15.2.1
20260604, GNU Make 4.4.1, and Python 3.14.11. `/proc/sys/kernel/perf_event_paranoid`
is `2`. On this host the reference binary collected `cpu_cycles`,
`instructions`, `cache_references`, `cache_misses`, and `branch_misses` in
direct mode. The reference has no standalone `--unit` option; hyperfart also
rejects `--unit` with exit 2 (probe `cli_standalone_unit_option`).

Settled reference facts from the pinned source and measurements are the
provenance above, the absence of a newer 2.0.X tag, the absent standalone
`--unit`, and the availability of the five hardware counters under the stated
Linux host condition. All other reference facts marked measured below come
from `bench/differential-linux-x86_64.json`.

## Audit method and results

The committed differential probe script is `test/differential_hyperfine.py`. It
uses only the Python 3 standard library, runs each probe in a fresh temporary directory with
a sanitized environment, applies a per-probe timeout, captures exit status,
stdout, stderr, and changed files, and runs each probe twice per binary. It was
run with:

```sh
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report bench/differential-linux-x86_64.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

A second full run produced the same 307 probe statuses. The script normalizes
timings, memory values, timestamps, randomized offset values, temporary paths,
executable paths, horizontal whitespace in stdout and stderr, and the
timing-dependent initial-outlier warning. It records numeric notation classes
for CSV and JSON separately in `effect_numeric_formats`, ignoring scientific
tokens below 1e-3 because near-zero measurements switch representation. Probe
stability and
status compare the fields listed in each probe's `focus`; variation in other
recorded fields remains under `unfocused_repeat_differences`. The report
records this scope in its metadata.

The increment 3a audit result is 307 probes: 160 `match`, 143 `diverge`, 0
`nondeterministic`, and 4 `unavailable`. The initial audit before increment 3a
recorded 108 `match`, 195 `diverge`, 0 `nondeterministic`, and 4 `unavailable`;
52 probes moved from divergent to matching in this increment. The remaining
divergences belong to the identity substitution, the unchanged warning policy,
later increments, and the documented 12-decimal parameter-scan exception.

| Area | Probes | Match | Diverge | Unavailable |
| --- | ---: | ---: | ---: | ---: |
| CLI surface and parsing (`cli`) | 55 | 18 | 37 | 0 |
| Exits and diagnostics (`exits`) | 51 | 33 | 18 | 0 |
| Child streams (`streams`) | 16 | 7 | 9 | 0 |
| Iteration environment (`iteration`) | 11 | 8 | 3 | 0 |
| Lifecycle commands (`lifecycle`) | 15 | 12 | 3 | 0 |
| Run-count selection and bounds (`runs`) | 14 | 3 | 11 | 0 |
| Metrics and units (`metrics`) | 36 | 21 | 13 | 2 |
| Exports (`exports`) | 29 | 9 | 20 | 0 |
| Report output (`report`) | 20 | 0 | 20 | 0 |
| Parameters, names, shells, guards (`parameters`, `shells`, `guards`) | 40 | 35 | 5 | 0 |
| Partial failure and session (`failures`) | 18 | 14 | 4 | 0 |
| Platform (`platform`) | 2 | 0 | 0 | 2 |

## Matched behaviors

The following probes established matching behavior on the Linux host. Each
statement is limited to the probe condition recorded in the report.

- Increment 3a CLI, validation, diagnostics, and signals:
  - short attached/equals forms `cli_short_attached_name`,
    `cli_short_attached_prepare`, and `cli_short_attached_ignore`; removed
    `--reference` guidance (`cli_hidden_reference_value`,
    `cli_hidden_reference_bare`);
  - parse versus validation exit status and diagnostics for implemented
    options: `cli_empty_command`, `cli_whitespace_command`,
    `exit_runs_zero`, `exit_runs_noninteger`, `exit_missing_runs_value`,
    `exit_missing_warmup_value`, `exit_shell_empty`, `exit_shell_whitespace`,
    `exit_shell_unterminated`, `exit_metrics_unknown`,
    `exit_metrics_unit_invalid`, `exit_metrics_unit_mismatch`,
    `exit_metrics_empty`, `exit_metrics_duplicate`,
    `exit_metrics_preset_unit`, `exit_metrics_missing_value`,
    `exit_ignore_failure_bad_mode`, `exit_export_empty_path`,
    `exit_export_missing_value`, `exit_env_bad_assignment`,
    `exit_env_bad_name`, `exit_env_missing_value`,
    `exit_param_scan_bad_number`, `exit_param_scan_empty_range`,
    `exit_param_scan_zero_step`, `exit_param_scan_decimal_no_step`,
    `exit_param_scan_too_large`, `exit_param_list_duplicate_name`,
    `exit_prepare_count_mismatch`, `exit_conclude_count_mismatch`,
    `exit_env_count_mismatch`, `exit_name_too_many`,
    `exit_name_count_expanded`, `shell_custom_unterminated`,
    `param_direct_unterminated_quote`, `guard_operator`,
    `guard_expanded_parameters`, `export_guard_no_file`,
    `export_csv_empty_file`;
  - runtime, child, lifecycle, spawn, signal, and export diagnostics:
    `exit_runtime_not_found`, `fail_first_command_diagnostic`,
    `fail_warmup_failure_diagnostic`, `fail_signal_diagnostic`,
    `fail_ignored_specific_signal_code`;
  - parameter edge cases: empty names (`param_list_empty_name_csv`,
    `param_scan_empty_name_csv`) and duplicate names
    (`param_list_duplicate_name_probe`);
  - empty lifecycle values (`--setup=`, `--prepare=`, `--conclude=`,
    `--cleanup=`, and their short equals forms) accepted and run as empty shell
    commands. The built pin was measured directly on the audit host: all eight
    equals forms and their separate empty-value forms exit 0.
  - Help/version identity is accepted behavior but remains divergent by the
    decision 3 identity exception; `--`, short forms on `-r1`/`-r=1`/`-w0`/
    `-n=foo`, repeated `--shell`, and `-r 1` ignore-failure probes remain
    divergent only on warning policy or program name, detailed below.
  - Both tools record `"exit_code": 137` in `fail_signal_exit_code_json` and
    `fail_ignored_signal_all_exit_code`; those probes still diverge on later
    JSON metadata and counter fields.
- Child streams and calibration: default child stdin is `/dev/null`
  (`stream_stdin_default`); default stdout and stderr suppression
  (`stream_stdout_suppressed`); `--show-output` inheritance
  (`stream_show_output`); lifecycle stream suppression and inheritance
  (`stream_lifecycle_suppressed`, `stream_lifecycle_show_output`); warmup and
  recorded marker counts (`stream_warmup_recorded_markers`); shell calibration
  output suppression and 50 calibration wrapper invocations
  (`stream_calibration_suppressed`, `life_shell_selection_custom`,
  `shell_default_short`).
- Iteration precedence: warmup values `warmup-0`, `warmup-1` and recorded
  values `0`, `1` in direct and shell modes
  (`iter_warmup_recorded_direct`, `iter_warmup_recorded_shell`); lifecycle
  phases inherit the parent or `--env` value for setup and cleanup while
  prepare, benchmark, and conclude receive the per-run value
  (`iter_lifecycle_parent_direct`, `iter_lifecycle_parent_shell`,
  `iter_env_override_lifecycle`, `iter_env_empty_override`); expanded
  benchmarks restart numbering and receive per-command `--env` values
  (`iter_expanded_params_restart`, `iter_expanded_env_per_command`).
- Lifecycle order and failures: setup, prepare, benchmark, conclude, cleanup
  order in direct and shell modes (`life_order_direct`, `life_order_shell`,
  `life_prepare_warmup_count`); lifecycle parameter substitution and
  environment visibility (`life_parameters_substitution`,
  `life_env_visibility`); direct-mode lifecycle commands run through `sh`
  (`life_direct_mode_uses_shell`); setup, prepare, conclude, and benchmark
  failures stop without a report (`life_failure_setup`,
  `life_failure_prepare`, `life_failure_conclude`, `life_failure_benchmark`);
  `--ignore-failure` does not ignore lifecycle failures
  (`life_ignore_failure_lifecycle`).
- Exact run counts: `-r`, `--runs=`, and warmup exclusion
  (`runs_exact_count`, `runs_equals_count`, `runs_exact_with_warmup`).
- Base metrics and units: CSV headers and units for the five time and memory
  metrics (`metrics_base_time_wall_clock`, `metrics_base_time_cpu`,
  `metrics_base_time_user`, `metrics_base_time_system`,
  `metrics_base_memory_peak_resident`); presets `default` and `time`
  (`metrics_preset_default_csv`, `metrics_preset_time_csv`); `--metrics all`
  in shell mode filtering counters (`metrics_preset_all_shell_csv`); time
  units `ns`, `us`, `µs`, `ms`, `min`, `h` and memory units `B`, `kB`, `MB`,
  `GB`, `TB`, `KiB`, `MiB`, `GiB`, `TiB` with explicit scaling
  (`metrics_unit_time_ascii_us`, `metrics_unit_time_micro`,
  `metrics_unit_time_multi`, `metrics_unit_memory_B` through
  `metrics_unit_memory_TiB`); automatic time unit in Markdown
  (`metrics_auto_units_markdown`).
- Exports: CSV headers, rows, parameter order, quoting, overwrite/truncation,
  and selected units (`export_csv_basic`, `export_csv_parameters_order`,
  `export_csv_quoting`, `export_csv_truncate_overwrite`,
  `export_csv_selected_units`); Markdown two-command table and single-run row
  (`export_markdown_two_commands`, `export_markdown_single_run`). Both tools
  emit `stddev` null in JSON for one run and omit the Markdown standard
  deviation for one run.
- Parameters and names: integer and decimal scan order and formatting, negative
  ranges, large integer bounds, decimal values above int32 with step
  (`param_scan_integer_csv`, `param_scan_decimal_csv`,
  `param_scan_negative_range_csv`, `param_scan_int32_boundary_csv`,
  `param_scan_large_decimal_step`); Cartesian expansion order with two
  commands, list escapes, empty tokens, overlapping substitution
  (`param_list_cartesian_order_log`, `param_list_escapes_csv`,
  `param_list_empty_tokens_csv`, `param_list_overlapping_substitution`);
  positional and expanded name assignment, one name for all expanded
  benchmarks, name placeholders, scan name placeholders, unused suffix in
  command-only templates (`param_name_positional_csv`,
  `param_name_one_two_commands_csv`, `param_name_one_expanded_csv`,
  `param_name_placeholder_csv`, `param_name_unused_suffix_markdown`,
  `param_scan_name_placeholder_csv`); direct tokenization of quotes, escapes,
  and empty arguments (`param_direct_tokenization`).
- Shells and guard acceptance: `-S`, `-N`, `--shell=none`, custom shell name,
  and multi-token shell (`shell_default_short`, `shell_none_short`,
  `shell_none_long`, `shell_custom_name`, `shell_custom_multitoken`);
  quoted, escaped, and attached operators accepted; `-N`, `--shell=none`,
  shell mode, and `--help` bypass the guard in both tools
  (`guard_quoted_operator`, `guard_escaped_operator`,
  `guard_attached_operator`, `guard_n_bypass`, `guard_shell_bypass`,
  `guard_help_bypass`, `guard_no_shell_explicit`); guard also checks
  substituted command lines in both tools and matches on exit status and
  diagnostic (`guard_expanded_parameters`).
- Failure handling: first-command failure stops without report
  (`fail_first_command`); ignored failures run all iterations and accept
  specific codes (`fail_ignored_all_runs`,
  `fail_ignored_specific_code_accepted`, `fail_ignored_specific_code_rejected`);
  ignored failure exit status is 0 and JSON records a nonzero numeric exit code
  for normal exits (`fail_ignored_exit_status`); warmup failure stops, ignored
  warmup failure continues, and multiple commands stop before the third
  (`fail_warmup_failure`, `fail_warmup_ignored`,
  `fail_multiple_commands_log`); missing direct and shell commands exit 1
  without report (`fail_spawn_missing_command`,
  `fail_shell_missing_command`); signal termination is ignored by
  specific-code list `137` (`fail_ignored_specific_signal_code`).

## Confirmed divergences

Each item below cites probe IDs in `bench/differential-linux-x86_64.json`.
Representative exact commands appear in the probe `args`; the report stores
both normalized observations. Representative differences were checked
against the pinned source and repeated directly on the audit host.

### CLI surface and parsing

Increment 3a resolved the parser mechanics for implemented options, short
attached and equals forms, `--`, repeated-option rules, conflicts among
implemented options, `--reference` removal guidance, short help/version flags,
and validation classifications. The remaining CLI divergences are bounded:

- Help and version identity: hyperfart prints its own help (listing only
  options accepted through 3a) and `hyperfart 0.1.0`; the reference prints
  `hyperfine 2.0.0` and lists later options (`cli_help_long`,
  `cli_help_short`, `cli_version_long`, `cli_version_short`,
  `cli_help_with_command`, `cli_version_with_command`). This is the identity
  exception in decision 3.
- Program-name substitution in parse usage lines and the guard example:
  wording and structure match the reference with `hyperfart` in place of
  `hyperfine` (`cli_unknown_long`, `cli_unknown_short`, `cli_missing_command`,
  `cli_equals_param_list`, `cli_equals_param_scan`, `cli_repeated_runs`,
  `cli_repeated_warmup`, `cli_repeated_metrics`, `cli_repeated_show_output`,
  `cli_conflict_shell_short`, `cli_conflict_shell_long`,
  `cli_conflict_no_shell_long`, `cli_show_output_equals`,
  `cli_abbrev_option`, `cli_standalone_unit_option`, `exit_runs_negative`,
  `exit_warmup_negative`, `exit_no_command_after_options`,
  `exit_param_scan_negative_step`, `exit_param_scan_missing_values`,
  `exit_param_list_step_conflict`, `exit_param_step_without_scan`,
  `exit_setup_repeated`, `exit_cleanup_repeated`, `exit_export_duplicate`,
  `exit_missing_command_after_dd`, `exit_guard_assignment`,
  `guard_assignment`).
- Warning-policy residual on `-r 1`: the parsed behavior, exit status, and
  error message match, but hyperfart prints its existing low-run warning on
  stderr while the reference prints none. Probes affected in this family:
  `cli_double_dash`, `cli_short_attached_runs`, `cli_short_equals_runs`,
  `cli_short_attached_warmup`, `cli_short_n_equals`,
  `cli_repeated_shell_long`, `cli_ignore_failure_empty_equals`,
  `cli_ignore_failure_whitespace_codes`,
  `cli_ignore_failure_out_of_range_code`, `exit_export_missing_dir`,
  `exit_export_directory_path`, `shell_missing_executable_calibration`.
- Options assigned to later increments remain rejected: `--min-benchmarking-time`
  and `--debug-mode` (increment 2), `-m`/`-M` and `cli_conflict_min_max`
  (increment 2), `--input`/`--output` (increment 1), `--style` (increment 5),
  `--export-asciidoc`/`--export-orgmode` (increment 3b), and conflicts or
  equals forms that involve those options (`cli_equals_output_input`,
  `cli_conflict_show_output_output`, `cli_conflict_show_output_style`,
  `cli_repeated_style`, `cli_hidden_min_benchmarking_time`,
  `cli_hidden_debug_mode`).
- The 12-decimal parameter scan exception remains documented under explicit
  compatibility exceptions (`param_scan_decimal_12_places`).

### Exits and diagnostics

Increment 3a adopted the reference exit-code split: clap parse, syntax,
missing-value, repeated, and conflict errors exit 2; post-clap validation,
shell parsing, environment, parameter, metrics, export-path, guard,
whitespace-command, direct-tokenization, and runtime failures exit 1.
Diagnostics now follow the reference structure and wording with `hyperfart`
identity: `error:` clap blocks, `Error:` validation/runtime messages, phase and
hint wording for child failures, wrapped lifecycle failures, spawn errors with
the OS error string, export create/write errors, and signal wording. The 52
probes that moved to matching include the shell, metrics, environment,
parameter, count, guard, whitespace, direct-tokenization, runtime, warmup,
signal diagnostic, and signal ignore cases listed under matched behaviors.

Remaining divergences in this area are:

- Program-name substitution in usage lines and the guard example (decision 2
  and 3), listed under CLI surface and parsing.
- Low-run warning on `-r 1` before export and calibration errors and before
  ignored-failure failures (`exit_export_missing_dir`,
  `exit_export_directory_path`, `shell_missing_executable_calibration`,
  `cli_ignore_failure_out_of_range_code`, `fail_ignored_all_warning`). This is
  the unchanged warning policy assigned to increment 5.
- Options whose reference error comes only from an unimplemented option
  (`exit_input_missing`, `exit_input_missing_equals`,
  `exit_output_policy_invalid`, `exit_output_count_mismatch`) retain their
  current rejection until increments 1 and 3b.
- JSON metadata, hardware counters, and summary ordering keep
  `fail_signal_exit_code_json` and `fail_ignored_signal_all_exit_code`
  divergent even though both tools now record `"exit_code": 137` for SIGKILL
  and hyperfart records `128 + signal` in stored codes; those fields belong to
  increments 3b and 4.

### Child streams

Implemented child stream behavior matches for default stdin, default
suppression, `--show-output`, lifecycle phases, warmup markers, and shell
calibration suppression. The divergences are the missing reference options:

- `--input null` and `--input FILE` are implemented by the reference and
  rejected by hyperfart (`stream_stdin_input_null`, `stream_stdin_input_file`).
  With no `--input` both tools give the child an empty stdin
  (`stream_stdin_default`).
- `--output=null`, `--output=pipe`, `--output=inherit`, and a file path with
  more than one component are implemented by the reference and rejected by
  hyperfart (`stream_output_null`, `stream_output_pipe`,
  `stream_output_inherit`, `stream_output_file`,
  `stream_output_file_truncates`, `stream_output_per_command`,
  `stream_output_warmup_lifecycle_policy`). The reference recreates the output
  file per run and applies the policy to lifecycle commands and warmup runs.
  `--output foo` exits 1 in the reference and 2 in hyperfart
  (`exit_output_policy_invalid`).

### Iteration environment

`HYPERFINE_ITERATION` values, lifecycle precedence, and expanded-benchmark
restart match the reference. The randomized offset variable is missing:

- The reference sets `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` to a string of
  `X` characters shorter than 4096 on every child launch, including setup,
  prepare, conclude, cleanup, benchmark, and shell calibration launches. Values
  differ across launches. Hyperfart does not set the variable
  (`iter_offset_presence_direct`, `iter_offset_varies`,
  `iter_offset_shell_calibration`; the report records presence, format, and
  repeat comparison, not raw offset values).

### Lifecycle commands

Lifecycle order, shell selection, substitution, environment, empty lifecycle
values, and setup, prepare, conclude, and benchmark failure stops match.
Empty lifecycle values are executed as empty commands through the selected
shell. Divergences:

- Cleanup failure: the reference prints the completed benchmark report before
  running cleanup and creates export files during option handling, so a
  cleanup failure leaves a report and an empty export file when cleanup fails
  before the intermediate write. Hyperfart prints no report and writes no
  export file (`life_failure_cleanup`, command `-r 1 --cleanup false true`;
  `life_failure_cleanup_export`).
- Setup failure with `--export-json`: the reference leaves an empty export
  file because files are created during argument handling; hyperfart creates
  no file (`life_failure_setup_export`).
- Lifecycle failure diagnostics now use the reference wrapped wording and
  hints; the remaining divergences in `life_failure_setup_export` and
  `life_failure_cleanup` are the report/export ordering above.

### Run-count selection and bounds

The reference implements automatic selection, hidden `--min-benchmarking-time`,
`-m`/`--min-runs`, `-M`/`--max-runs`, conflict validation, and hidden
`--debug-mode`. Hyperfart uses a fixed default of 10 recorded runs and rejects
the bounding, `--min-benchmarking-time`, and `--debug-mode` options with exit
2. Measured reference counts from the report are:

- `runs_auto_default_debug`: `--debug-mode --style none --export-json out.json
  sleep 0.1` produced 30 measurements with the default minimum benchmarking
  time of 3.0 s.
- `runs_auto_min_time_and_min_runs_debug`: `--min-benchmarking-time 0.25 -m 5
  -M 10 sleep 0.1` produced 5 measurements.
- `runs_auto_max_bound_debug`: `--min-benchmarking-time 3 -M 20 sleep 0.1`
  produced 20 measurements.
- `runs_debug_prepare_overhead` and `runs_debug_conclude_overhead` produced 1
  measurement with a 0.4 s preparation or conclusion command; `runs_debug_shell_overhead`
  produced 2 measurements with a 0.3 s shell overhead; `runs_debug_min_max_range`
  produced 2 measurements.
- Real child-log probes: `-M 2` produced 2 recorded runs and `-m 3
  --min-benchmarking-time 0` produced 3 recorded runs
  (`runs_max_alone_lowers_min`, `runs_min_alone`).

The differential probes record the reference-only path because hyperfart
rejects the options (`runs_auto_default_debug`,
`runs_auto_min_time_and_min_runs_debug`, `runs_auto_max_bound_debug`,
`runs_debug_prepare_overhead`, `runs_debug_conclude_overhead`,
`runs_debug_shell_overhead`, `runs_debug_min_max_range`,
`runs_max_alone_lowers_min`, `runs_min_alone`).

### Metrics and units

Base time and memory metric CSV structure and unit scaling match. Divergences:

- Hardware counters: the reference supports `cpu_cycles`, `instructions`,
  `cache_references`, `cache_misses`, and `branch_misses` with units `count`,
  `k`, `M`, and `B`; hyperfart rejects these metric names with exit 2
  (`metrics_counter_cpu_cycles` through `metrics_counter_branch_misses`,
  `metrics_counter_json_shape`, `metrics_counter_units_csv`). On the audit
  host all five reference counters are available in direct mode.
- `--metrics all` in direct mode includes all ten metrics in the reference CSV;
  hyperfart's `all` includes only the five time and memory metrics
  (`metrics_preset_all_raw_csv`). In shell mode both filter counters and match
  (`metrics_preset_all_shell_csv`).
- Explicit counter selection with a shell is rejected by the reference with
  exit 1; hyperfart rejects the unknown metric with exit 2 and different
  wording (`metrics_shell_explicit_counter`).
- Reference JSON includes collected hardware counters in measurements and
  summary; hyperfart JSON omits them (`metrics_preset_default_json`,
  `metrics_preset_time_json`, `metrics_counter_json_shape`,
  `export_json_basic`). Counter measurement objects have `{"value": integer}`
  with no unit; counter summary entries also omit `unit`.
- Markdown memory primary label differs as listed under exports
  (`metrics_auto_units_memory_markdown`).
- Permission-denied counter behavior was not probed because it requires
  changing system settings or a restricted user. macOS cache and branch
  counter support was not probed because no macOS reference was run.

### Exports

CSV schema, rows, parameter order, quoting, truncation, and selected units
match when numeric notation is excluded from the comparison. Markdown table
structure, change/factor columns, single-run omission, and automatic time
unit match for tested cases. Divergences:

- JSON metadata and result fields: the reference uses `hyperfine_version`
  with value `2.0.0`; hyperfart uses `hyperfart_version` with value `0.1.0`
  (`export_json_basic`). The reference adds hardware counters to measurements
  and summary, sorts summary keys alphabetically, and includes all collected
  metrics in summary; hyperfart emits the five base metrics in measurement
  order (`export_json_basic`, `export_json_single_run`,
  `export_json_parameters`).
- JSON environment and name: with `--env`, the reference includes an
  `environment` object and an environment-prefixed `name` such as `A=1 true`
  when no explicit name is given; hyperfart omits both
  (`export_json_environment`, `metrics_json_environment`). The reference
  also includes an environment-prefixed display name in CSV and Markdown;
  hyperfart does not (`param_unused_env_markdown`,
  `param_unused_env_fixed_markdown`).
- Numeric notation: reference JSON and CSV emit shortest decimal values or
  integers for whole-valued fields (measured classes `dec`, `int`); hyperfart
  emits normalized scientific notation (measured class `sci`)
  (`export_json_notation`, `export_csv_numeric_format`).
- Export target and formats: the reference supports `--export-asciidoc`,
  `--export-orgmode`, and `-` for stdout (writing the export after the final
  benchmark with a leading blank line). Hyperfart rejects AsciiDoc, org-mode,
  and `-` with exit 2 (`export_markdown_asciidoc`,
  `export_markdown_orgmode`, `export_stdout_json`, `export_stdout_csv`,
  `export_stdout_markdown_style_none`, `export_multiple_all_formats`).
- Export file creation and write timing: the reference creates export files
  during argument handling and writes file exports after each completed
  benchmark. Hyperfart writes only after all commands succeed. Therefore a
  failed first command leaves an empty reference export file and no hyperfart
  file (`export_json_failure_creates_empty_file`); a later command failure
  leaves a partial reference JSON file and no hyperfart file
  (`export_json_intermediate_partial`); and a failure creating a later export
  leaves an empty earlier reference file versus a populated earlier hyperfart
  file (`export_later_exporter_failure`).
- Export error exit codes and diagnostics: empty export paths now fail before
  benchmarking with exit 1 and the reference create diagnostic in both tools
  (`export_csv_empty_file`, `exit_export_empty_path` match). Missing-directory
  and directory-path errors exit 1 with matching reference diagnostics; the
  probes remain divergent only for the hyperfart low-run warning on `-r 1`
  (`exit_export_missing_dir`, `exit_export_directory_path`). Write failures
  exit 1 with the reference `Failed to export results` diagnostic; the
  regression test writes JSON, CSV, and Markdown to `/dev/full` when available
  and expects `No space left on device (os error 28)`. Guard failure creates no
  export file and exits 1 in both (`export_guard_no_file` matches).
- Markdown labels: the reference uses `Mean Memory [...]` and `Mean CPU time
  [...]`; hyperfart uses `Mean Memory Peak Resident [...]` and `Mean CPU Time
  [...]` (`export_markdown_memory_primary`, `export_markdown_cpu_primary`,
  `metrics_auto_units_memory_markdown`).

### Report output

All 20 report probes diverged. The reference prints one table per benchmark:

```text
Benchmark 1: true (10 runs)
                mean     ±       σ          min     …     max
  Wall Time    <value> µs  ±    <value> µs     <value> µs  …   <value> µs
  Memory         <value> MiB ±    <value> MiB      <value> MiB …     <value> MiB
```

Hyperfart prints a `Command:` block per command with `Mean`, `Std. Dev.`,
`Median`, `Min`, `Max`, `Outliers`, `95% CI`, and an `Effect size vs first
(Cohen's d)` line after the first command. The measurement observed:

- Layout, headings, labels, and single-run presentation differ
  (`report_default_nontty`, `report_single_run`, `report_two_commands`,
  `report_command_names`, `report_parameter_unused_suffix`,
  `report_units_explicit`, `report_outliers_line`,
  `report_auto_units_sleep`). The reference has no `Outliers:` line in the
  report and no confidence interval or Cohen's d line.
- `--style` values `auto`, `basic`, `full`, `nocolor`, `color`, and `none` are
  implemented by the reference; hyperfart rejects `--style` with exit 2
  (`report_style_auto`, `report_style_basic`, `report_style_full`,
  `report_style_nocolor`, `report_style_color`, `report_style_none`).
  Non-TTY explicit `full` and `color` emit ANSI color sequences in the
  reference; `none` emits no report.
- Terminal behavior was measured with a pseudo-terminal attached to stdout
  and a pipe for stderr. At widths 60 and 120 the reference selects its
  terminal layout, ANSI colors for automatic full style, and compact labels
  below width 110; hyperfart prints its block layout without colors or
  `--style` support (`report_tty_auto_narrow`, `report_tty_auto_wide`,
  `report_tty_default_narrow`, `report_tty_default_wide`).
- Warnings: reference prints the fast shell warning below 5 ms and no low-run
  warning; hyperfart prints the low-run warning and no fast shell warning
  (`report_low_run_warning`, `report_fast_shell_warning`). The reference
  initial-outlier warning is timing-dependent and was normalized out; it is
  not a confirmed divergence.

### Parameters, names, shells, and guards

Increment 3a resolved empty parameter names (`param_list_empty_name_csv`,
`param_scan_empty_name_csv`), duplicate `-L` names
(`param_list_duplicate_name_probe`), shell validation and unterminated shell
parsing (`exit_shell_empty`, `exit_shell_whitespace`,
`exit_shell_unterminated`, `shell_custom_unterminated`), repeated `--shell`
last-value behavior (warning residual on `cli_repeated_shell_long`), direct
command parsing (`param_direct_unterminated_quote`), and guard errors
(`guard_operator`, `guard_expanded_parameters`). Remaining divergences:

- The 12-decimal parameter scan exception remains documented under explicit
  compatibility exceptions (`param_scan_decimal_12_places`).
- Environment-prefixed display names and unused-parameter detection across
  `--env` values remain for increment 1 (`param_unused_env_markdown`,
  `param_unused_env_fixed_markdown`, `export_json_environment`,
  `metrics_json_environment`).
- Guard assignment example uses `hyperfart` instead of `hyperfine`
  (`guard_assignment`, `exit_guard_assignment`), the identity exception.

### Partial failure and session behavior

Increment 3a resolved ignored SIGKILL with specific code `137`
(`fail_ignored_specific_signal_code`), signal diagnostic wording
(`fail_signal_diagnostic`), and JSON signal `exit_code` values (both tools
record 137 in `fail_signal_exit_code_json` and
`fail_ignored_signal_all_exit_code`, which still diverge on later JSON
metadata and counter fields). Remaining divergences:

- Later command failure report ordering and intermediate export state remain for
  increment 1/3b (`fail_later_command`, `export_json_intermediate_partial`).
- Ignored-failure warning wording and placement remain for increment 5
  (`fail_ignored_all_warning`).
- Lifecycle cleanup and setup export ordering remain for increment 1/3b
  (`life_failure_setup_export`, `life_failure_cleanup`,
  `life_failure_cleanup_export`).

## Not probed and instrument limits

- macOS behavior was not probed. No macOS host or built macOS reference was
  reachable from this session; probes `platform_macos_reference_unprobed` and
  `metrics_cache_references_darwin_unavailable` are marked unavailable. macOS
  clock, `ru_maxrss` units, `_NSGetEnviron`, and counter availability remain
  source-derived expectations, not measured parity.
- Windows behavior is outside the target and was not probed
  (`platform_windows_reference_unprobed`).
- Permission-denied hardware counters were not probed
  (`metrics_permission_denied_unprobed`). The host has
  `perf_event_paranoid = 2`; changing it or using a restricted account is
  outside the audit rules.
- Timing and memory values are normalized and compared structurally, not by
  exact numeric equality. The audit does not establish equivalence of timing
  or memory measurements between tools.
- The reference initial-run outlier warning is timing-dependent; it was
  normalized out so deterministic probes stay stable. It is not treated as a
  confirmed parity or divergence claim.
- Terminal coverage uses a pseudo-terminal on stdout and a pipe on stderr at
  widths 60 and 120. Full interactive progress-bar animation with a terminal
  on stderr is not measured.
- Automatic run-count probes use the reference hidden `--debug-mode` and
  bounded `--min-benchmarking-time` values, or real commands bounded by
  `-m`, `-M`, and `-r`. No unbounded timing loops were run.

## Revised dependency order for increments 1–5

Option acceptance lands in the increment that implements the option's
behavior. Increment 3a therefore parses, validates, and diagnoses only options
already implemented by hyperfart.

1. **Increment 3a (implemented here): CLI parsing, validation, exit policy,
   diagnostics, signals, and parameter edge cases.** Applies reference clap
   parsing and validation rules to the implemented option set, adds `--`,
   short attached/equals forms, `-h`/`-V`, repeated-option and conflict rules,
   removed `--reference` guidance, the exit-code split, reference diagnostic
   structure with `hyperfart` identity, ignore-failure grammar and
   `128 + signal` handling, whitespace-only command classification, empty and
   duplicate parameter-name behavior, and the documented 12-decimal scan
   exception. Options still rejected after 3a: `--input`, `--output` (increment
   1); `-m`/`--min-runs`, `-M`/`--max-runs`, `--min-benchmarking-time`,
   `--debug-mode` (increment 2); `--style` (increment 5);
   `--export-asciidoc`, `--export-orgmode`, and `-` for existing export flags
   (increment 3b); hardware-counter metric names and units (increment 4).
2. **Increment 1: child I/O, lifecycle, iteration environment, and randomized
   offset.** Depends on 3a parsing rules. Adds `--input`/`--output` with their
   runtime behavior, randomized environment offset, cleanup failure
   report/export ordering, and environment-prefixed display names and
   placeholder detection in `--env`.
3. **Increment 4: metrics and platform availability.** Adds hardware counters,
   counter units, JSON counter shape, `--metrics all` counter inclusion, and
   shell availability rules. Moves before increment 2 and 3b because exported
   JSON summary and measurement schema depend on collected metrics.
4. **Increment 2: automatic run-count selection and bounds.** Adds
   `-m`/`--min-runs`, `-M`/`--max-runs`, `--min-benchmarking-time`, and hidden
   `--debug-mode` parsing together with adaptive selection behavior; depends
   on increment 1 for lifecycle overhead and child launch semantics.
5. **Increment 3b and increment 5: exports and report presentation.** Increment
   3b adds AsciiDoc and org-mode exports, stdout `-` exports, numeric export
   notation, JSON metadata/summary/environment/name changes, and export
   creation/write ordering with increment 1 and 4. Increment 5 adds `--style`
   parsing with terminal/report presentation, labels, units, terminal compact
   layout, and warning policy; it depends on metrics units, run-count display,
   and the open decisions on retained confidence intervals, Cohen's d, outlier
   display, and warnings.

## Settled decisions and open decisions

Settled by the audit and the pin:

- The reference is the built pin `c5161524...` from the `v2.0.0` tag
  relationship stated above. `/usr/bin/hyperfine` is not used.
- The audit host is Linux x86_64 with `perf_event_paranoid = 2`; all five
  hardware counters are available in direct mode on this host.
- The pinned reference has no standalone `--unit` option; both tools reject it
  with exit 2 and different diagnostics only by the program name.
- The measured probe matrix, report file, and normalization rules are recorded
  in `bench/differential-linux-x86_64.json`.
- Exit-code policy: adopt the reference split. Clap parse, syntax,
  missing-value, repeated, and conflict errors exit 2; post-clap validation,
  shell parsing, environment, parameter, metrics, export-path, guard,
  whitespace-command, direct-tokenization, and runtime failures exit 1.
- Textual diagnostics: match the reference `Error:` and `error:` wording,
  structure, phases, and hints, substituting `hyperfart` for the program name
  and in examples.
- Identity: `--version` and help identify `hyperfart 0.1.0`; help lists only
  options accepted in the current increment. JSON metadata changes beyond the
  signal `exit_code` value remain for the export increment.
- Ignore-failure grammar and signals: empty mode means `all-non-zero`, code
  lists trim whitespace and parse signed 32-bit integers, a separate token
  after `-i` is a command, and signal termination maps to `128 + signal` in
  stored codes, JSON, and specific-code matching.
- Whitespace-only command: accepted at parse time and fails in direct mode with
  exit 1 and `Can not execute empty command`; the empty argument string remains
  a parse error with exit 2.
- Parameter edge cases: empty `-L` and `-P` names are accepted with the
  reference display suffix; duplicate `-L` names exit 1. Hyperfart retains its
  acceptance of the 12-decimal range
  `-P d 0.123456789012 0.123456789013 -D 0.000000000001` as an explicit
  compatibility exception.
- Option acceptance lands with the behavior increment. Options still rejected
  after 3a: `--input`, `--output` (1); `-m`/`--min-runs`, `-M`/`--max-runs`,
  `--min-benchmarking-time`, `--debug-mode` (2); `--style` (5);
  `--export-asciidoc`, `--export-orgmode`, stdout `-` (3b); hardware-counter
  metric names and units (4). Hidden `--reference` returns removal guidance
  with parse-error exit 2.

Open decisions requiring the architect or human:

- Export write timing and failure state for increment 1/3b: match reference
  file creation during argument handling and intermediate writes after each
  benchmark, or keep hyperfart's success-only write policy; decide cleanup
  failure report and export state.
- Randomized environment offset for increment 1: implement
  `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` on all child launches or record an
  explicit exception with rationale and tests.
- Automatic run-count policy for increment 2: implement automatic selection,
  bounds, hidden `--min-benchmarking-time`, and hidden `--debug-mode` behavior;
  decide how adaptive tests stay deterministic and whether any sampling policy
  is a scientific exception.
- Environment-prefixed display names and unused-parameter detection across
  `--env` values for increment 1; decide whether to match the reference in
  JSON, CSV, Markdown, and console output.
- Export schema and notation for increments 3b/4: numeric export notation,
  JSON metadata key/version, summary key set and ordering, no-unit counter
  summaries, environment and name fields, and stdout export leading/trailing
  newlines; decide textual compatibility versus an explicit equivalence
  exception.
- Report presentation for increment 5: decide the layout for retained 95%
  confidence intervals and Cohen's d, outlier counts versus reference outlier
  warnings, automatic units, labels, `--style` colors, terminal compact
  layout, and warning policy (low-run versus fast-shell). The retained
  statistics are not optional and must remain visible unless an explicit
  decision changes that.

## Explicit compatibility exceptions

- **12-decimal parameter scan range.** Scope: decimal parameter scans with up
  to 12 decimal places whose value count is at most 100000, including
  `-P d 0.123456789012 0.123456789013 -D 0.000000000001`. Hyperfart accepts the
  range and emits two values; hyperfine rejects it with `Parameter range is too
  large` and exit 1 because `range_step_size_hint` in
  `src/parameter/range_step.rs` at the pinned commit computes
  `(end - start + 1) / step` in `Decimal` arithmetic, where the `+ 1` term
  inflates a tiny-step span past the 100000 limit. Rationale: hyperfart's
  scaled-int64 decimal parser preserves exact 12-decimal bounds and the
  requested count. Evidence: `param_scan_decimal_12_places` in
  `bench/differential-linux-x86_64.json`. Tests: `test_cli.f90` accepts 12
  decimal places and the exact probe range; `test/cli_tests.sh` checks the two
  exported parameter values.

- **Retained confidence interval and Cohen's d in the console report.**
  Scope: console report only; exports do not include these fields. The
  reference report prints a table with mean, standard deviation, minimum, and
  maximum; hyperfart also prints a two-sided 95% Student t confidence interval
  on the primary metric and a Cohen's d effect-size line after the first
  command. Rationale: these are existing scientifically grounded additions
  named by the original plan; they remain retained and their exact
  presentation is open. Evidence: `report_default_nontty`,
  `report_two_commands`, `report_single_run` in
  `bench/differential-linux-x86_64.json`. Test status: existing
  `test/cli_tests.sh` asserts the CI and Cohen's d lines for 10-run reports and
  their `N/A` form for one run; no differential parity test exists for the
  reference table layout.
- **Retained outlier counts in the console report.** Scope: console report
  only; the reference table does not show an outlier count and emits an
  initial-run outlier warning on stderr. Rationale: the existing scientific
  report retains per-metric outlier counts. Evidence: `report_default_nontty`,
  `report_outliers_line`, and the existing
  `src/report.f90` output described in `docs/output.md`. Test status: existing
  `test/cli_tests.sh` asserts the `Outliers:` lines; only the differential
  probe covers the reference absence. This entry is retained as an existing
  difference; whether to merge it into the presentation decision remains open.

Unimplemented features are gaps to implement, not compatibility exceptions.
Examples are `--input`, `--output`, `--style`, AsciiDoc and org-mode exports,
stdout export, hardware counters, run bounds, hidden options, and randomized
environment offset.

## Verification commands

Reference build (outside the repository):

```sh
git clone https://github.com/sharkdp/hyperfine.git /tmp/hf-ref-impl
cd /tmp/hf-ref-impl
git fetch origin c5161524980522320c7d3425e714cc0965a869a5
git checkout c5161524980522320c7d3425e714cc0965a869a5
cargo +1.99.1 build --release --locked
sha256sum target/release/hyperfine
target/release/hyperfine --version
```

Differential probe run:

```sh
cd /home/hakim/Projects/ai/vibe/hyperfart
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report bench/differential-linux-x86_64.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

The script exits 0 when probes execute and the report is written; divergences
are data. Run the same command without the three provenance flags to confirm
the script derives the source commit and embedded rustc from the reference
path when the source checkout remains adjacent to the binary.

Application gate:

```sh
make clean && make build && make test
```

Deferred macOS verification: build the same reference commit on macOS with a
Rust toolchain at least 1.97.0, build hyperfart with `make build`, and run
`test/differential_hyperfine.py --reference <macOS-reference> --candidate
./bin/hyperfart --report <macOS-report>`. The reference source (`src/metric.rs`,
`Metric::ensure_available`) expects macOS to accept only `cpu_cycles` and
`instructions` and to reject cache and branch counters with a
platform-unavailable error; this is a source-derived expectation, not a
measurement, because no macOS reference was run. The report should mark the
unsupported probes unavailable or record the reference error, and
permission-dependent counters need a separate environment decision.

## Tracked findings outside this increment

These findings remain for later updates because their behavior belongs to later
increments or to documentation outside the increment 3a scope:

- `docs/output.md` says the export formats follow hyperfine 2.0.0 for the five
  CPU and memory metrics. The audit measured differences in metadata key and
  version value, JSON summary metric set and ordering, environment and name
  fields, CSV and JSON numeric notation, Markdown metric labels, and export
  creation/write timing (`export_json_basic`, `export_json_environment`,
  `export_json_notation`, `export_csv_numeric_format`,
  `export_markdown_memory_primary`, `export_markdown_cpu_primary`,
  `export_json_failure_creates_empty_file`,
  `export_json_intermediate_partial`). The statement needs qualification when
  the export increment is implemented. Signal `exit_code` values and export
  create and write diagnostics are updated in 3a.
- `docs/output.md` says hyperfart emits normalized scientific notation where
  the measured reference classes are shortest decimal or integer
  (`export_csv_numeric_format`, `export_json_notation`); this remains for the
  export and metrics increments.
- `docs/usage.md` documents current hyperfart behavior that still belongs to
  later increments: `--input`/`--output`, hidden and bound run options,
  `--style`, hardware-counter metric names and units, cleanup failure without
  report or export, parameter-unused detection that ignores `--env` values,
  environment-prefixed display names, fixed 10-run default, success-only export
  writes, stdout export, and the low-run/fast-shell warning policy
  (`stream_stdin_input_null`, `stream_output_null`, `runs_auto_default_debug`,
  `report_style_none`, `metrics_counter_cpu_cycles`, `life_failure_cleanup`,
  `param_unused_env_markdown`, `export_json_environment`,
  `export_json_failure_creates_empty_file`, `export_stdout_json`,
  `report_low_run_warning`, `report_fast_shell_warning`). The 3a-tracked
  statements for short options, repeated `--show-output`, empty and duplicate
  parameter names, repeated `--shell`, ignore-failure grammar, exit-status
  split, guard diagnostics, whitespace commands, signal codes, and the
  12-decimal exception are updated in `docs/usage.md` and
  `docs/compatibility.md`.
- `docs/measurement.md` and `docs/output.md` state that hyperfart reports a
  sample standard deviation of 0 for one run in the console while JSON uses
  null and CSV uses an empty field; that is hyperfart's current behavior.
  `docs/compatibility.md` previously claimed hyperfine divided by n - 1 without
  a guard. The reference measurement source guards `stddev` with `n > 1`, and
  `export_json_single_run` observed `"stddev": null` for both tools; the
  compatibility document has been corrected. No change to
  `docs/measurement.md` is required for hyperfart's own documented behavior,
  but the console single-run difference remains in the report layout
  divergence (`report_single_run`).
