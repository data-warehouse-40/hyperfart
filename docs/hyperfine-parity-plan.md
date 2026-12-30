# Hyperfine compatibility plan

**Archive policy.** Historical records in this document are retained in place as archives; measurements, commands, artifact hashes, tables, headings, and anchors are preserved. Role names, charter references, merge and review identifiers, and CI run details inside archived records are historical provenance, not current project state or instructions. Current behavior is defined by the repository code, Makefile, workflow, and user-facing documentation.

Live sections are `Target and baseline` through `CI verification and refresh policy` plus `Current findings and pending ledger entries`. `Code overhaul` through `Tracked findings outside this increment`, the increment records between them, and all increment records after `Current findings and pending ledger entries` are archived.

## Target and baseline

The compatibility target for the supported platform is Linux with glibc and
hyperfine 2.0.0 at commit `c5161524980522320c7d3425e714cc0965a869a5`, except
for differences explicitly agreed upon. macOS is deferred: the macOS support
code is retained in the tree and macOS is not verified against the reference.
This plan records the completed reference audit run on the Linux host on
2026-12-20. The audit covers Linux x86_64 only. macOS and Windows behavior was
not run against a built reference.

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

The increment 1 baseline is commit
`41b3a80ed6be9cfff559b9bc6444545024079734` (main after the increment 3a squash
merge `c5a2ddb662849a04c5076eb66ed7404743d39017` and a ledger commit);
`make clean && make build && make test` exited 0 at that baseline in a clean
archive. The baseline differential report recorded 160 `match`, 143 `diverge`,
0 `nondeterministic`, and 4 `unavailable`. Increment 1 changes child input and
output policies, randomized environment offset, environment display names and
placeholder-based parameter use, export file creation timing, and
report-before-cleanup ordering as described below.

The increment 4 baseline is commit
`78feacb1f7d105ae0bfdf5a27568d3ce216ce2d6` (main after the increment 1 squash
merge `0e63a66036ba39ae40ee6a7f7fc5a6d7681fe43d` and a ledger commit);
`make clean && make build && make test` exited 0 at that baseline. The baseline
differential report recorded 184 `match`, 119 `diverge`, 0
`nondeterministic`, and 4 `unavailable`. Increment 4 adds the ten-metric model,
hardware-counter parsing and units, platform and shell availability rules,
`--metrics all` filtering, direct-run counter collection on Linux and source-
derived macOS paths, per-run raw counter and presence storage, counter report
and export fields, and the skip-unavailable omission behavior described below.

The increment 2 baseline is commit
`3db56a668b1e78e4430a6b7d8d2252a5b9a6da8e` (main after the increment 4 squash
merge `1f4341f3ff8d649d2be6a5609243878a6eed64fc` and a ledger commit);
`make clean && make build && make test` exited 0 at that baseline. The baseline
differential report recorded 192 `match`, 111 `diverge`, 0
`nondeterministic`, and 4 `unavailable`. Increment 2 replaces the fixed default
10-run loop with reference automatic run-count selection, adds bounds and
hidden options, and implements the debug mock executor. At baseline `-m`, `-M`,
`--min-benchmarking-time`, and `--debug-mode` exited 2 as unexpected arguments,
`-r 2147483648` exited 2 as an integer overflow, and the debug and automatic
probes diverged.

The increment 3b baseline is commit
`9f4223c7e8f9b20c185a5e4ba1bc89557d8dae15` (main after the increment 2 squash
merge `a5b6c5f2a6a79b515753cf29b0ff42fa0358e624` and a ledger commit);
`make clean && make build && make test` exited 0 at that baseline. The baseline
differential report recorded 197 `match`, 106 `diverge`, 0
`nondeterministic`, and 4 `unavailable`. Increment 3b adds AsciiDoc and
org-mode exports, `-` stdout targets, JSON summary ordering and schema
completion, reference numeric notation, Markdown export labels, and
intermediate export rewriting after each completed benchmark.

The increment 5 baseline is commit
`f8948fb31c8b6d4d84d762e45ac788c046e76abc` (`main`). The differential report
at that baseline recorded 203 `match`, 100 `diverge`, 0 `nondeterministic`, and
4 `unavailable` across 307 probes. The initial increment 5 WIP run at
`921f6e81` reported 13 nondeterministic probes on the retained `Outliers:` line;
the harness normalizer update and its self-check are documented under Audit
method below. After the update, two full differential runs reported identical
per-probe statuses with 0 nondeterministic probes.

The direction remains to match parity first and then add scientifically
grounded capabilities. Increment 5 keeps the reference table layout and
retains the confidence interval and Cohen's d lines plus labeled outlier counts
after the table rows, as recorded under settled decisions and explicit
compatibility exceptions.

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

Two full runs produced the same 307 probe statuses and summary counts. The
script normalizes timings, memory values, timestamps, randomized offset values,
temporary paths, executable paths, horizontal whitespace in stdout and stderr,
and the timing-dependent initial-outlier warning. The normalization rules also
include the retained console `Outliers:` line: the line
`Outliers: <label> <count>[, <label> <count>...]` has only each integer count
replaced by `<n>`, preserving the `Outliers:` prefix, metric labels (including
labels with spaces), and comma-space separators, for example
`Outliers: Wall Time 0, Memory 0` becomes
`Outliers: Wall Time <n>, Memory <n>`. The line remains visible in the
candidate observation, so the retained-line divergence stays visible; a harness
self-check covers one pair, two pairs, and labels with spaces. It records
numeric notation classes for CSV and JSON separately in
`effect_numeric_formats`, ignoring scientific tokens below 1e-3 because
near-zero measurements switch representation. Probe stability and status
compare the fields listed in each probe's `focus`; variation in other recorded
fields remains under `unfocused_repeat_differences`. The report records this
scope in its metadata. The historical scoreboard comparison rule used in
`bench/scoreboard-6.md` declares a difference only when trial ranges do not
overlap, the median difference exceeds both spreads, and the margin above each
spread is at least 1 µs; hyperfart does not perform this comparison at runtime.

The increment 2 audit result was 307 probes: 197 `match`, 106 `diverge`, 0
`nondeterministic`, and 4 `unavailable`. The increment 3b report recorded 203
`match`, 100 `diverge`, 0 `nondeterministic`, and 4 `unavailable`. The
increment 5 baseline report recorded that same 203/100/0/4 split, then the
initial WIP differential run at `921f6e81` reported 13 nondeterministic probes
after the retained `Outliers:` format changed. The final increment 5 report
records 307 probes: 220 `match`, 83 `diverge`, 0 `nondeterministic`, and 4
`unavailable`; a second full run produced identical per-probe statuses and
summary counts. Seventeen probes moved from divergent to matching:
`cli_double_dash`, `cli_hidden_debug_mode`,
`cli_hidden_min_benchmarking_time`, `cli_ignore_failure_empty_equals`,
`cli_ignore_failure_out_of_range_code`,
`cli_ignore_failure_whitespace_codes`, `cli_repeated_shell_long`,
`cli_short_attached_runs`, `cli_short_attached_warmup`,
`cli_short_equals_runs`, `cli_short_n_equals`,
`export_stdout_markdown_style_none`, `fail_ignored_all_warning`,
`report_fast_shell_warning`, `report_low_run_warning`, `report_style_none`,
and `shell_missing_executable_calibration`. No currently matching probe
regressed. The remaining divergences belong to the identity substitution, the
explicit JSON metadata identity exception, the documented 12-decimal
parameter-scan exception, the retained console `Outliers:`, `95% CI`, and
Cohen's d lines (including their presence after the reference table layout),
and the platform and permission limits described below.

| Area | Probes | Match | Diverge | Unavailable |
| --- | ---: | ---: | ---: | ---: |
| CLI surface and parsing (`cli`) | 55 | 31 | 24 | 0 |
| Exits and diagnostics (`exits`) | 51 | 39 | 12 | 0 |
| Child streams (`streams`) | 16 | 16 | 0 | 0 |
| Iteration environment (`iteration`) | 11 | 11 | 0 | 0 |
| Lifecycle commands (`lifecycle`) | 15 | 13 | 2 | 0 |
| Run-count selection and bounds (`runs`) | 14 | 7 | 7 | 0 |
| Metrics and units (`metrics`) | 36 | 30 | 4 | 2 |
| Exports (`exports`) | 29 | 17 | 12 | 0 |
| Report output (`report`) | 20 | 3 | 17 | 0 |
| Parameters, names, shells, guards (`parameters`, `shells`, `guards`) | 40 | 38 | 2 | 0 |
| Partial failure and session (`failures`) | 18 | 15 | 3 | 0 |
| Platform (`platform`) | 2 | 0 | 0 | 2 |

## Matched behaviors

The following probes established matching behavior on the Linux host. Each
statement is limited to the probe condition recorded in the report.

- Increment 2 run bounds, hidden options, automatic selection, and mock
  executor:
  - Run-bound parsing, conflicts, and post-clap validation:
    `cli_conflict_min_max` (`-m 2 -M 1 true`, exit 1 exact message),
    `runs_min_zero`, and `runs_max_zero` match. `-r` conflicts with `-m` and
    `-M` match the reference parse wording and exit 2; `-M` alone lowers the
    default minimum, `-m` alone keeps the maximum unbounded, `-r N` sets exact
    equal bounds, and overflow above `u64` max exits 2. Tests: `test_cli.f90`
    and `test/cli_tests.sh`.
  - Real bounded selection: `runs_max_alone_lowers_min` (`-M 2 '<child>'`; 2
    recorded runs) and `runs_min_alone` (`-m 3 --min-benchmarking-time 0
    '<child>'`; 3 recorded runs) match; exact-run probes remain matching, and
    auto-selected direct runs collect counters on every recorded measurement
    where host counter access is available. Tests: `test/cli_tests.sh`.
  - Hidden `--min-benchmarking-time` parsing and float edge behavior:
    `cli_hidden_min_benchmarking_time` matches after the low-run warning was
    removed; empty input, malformed input, missing/repeated values, negative via
    equals, zero, NaN, and infinity were measured directly against the
    reference and covered by `test_cli.f90` and `test/cli_tests.sh`.
  - Debug mock executor and automatic formula: direct debug commands match the
    measured reference counts and metric fields (`sleep 0.1` default 30
    measurements at 3.0 s; `-m 5 -M 10` with 0.25 s yields 5; `-M 20` with 3 s
    yields 20; prepare/conclusion/shell overhead examples yield 1/1/2; `-m 2
    -M 4` with 0 s yields 2), with no child launch, no calibration, no child
    output file creation, wall time from `sleep`, zero CPU/user/system/memory,
    exit 0, no counters, skipped pre-run metric availability, and
    post-collection explicit counter failure. Tests: `test_cli.f90` and
    `test/cli_tests.sh`. The seven debug probes containing `--style none` now
    match exit status and stderr and diverge only on the JSON metadata identity
    line in their `out.json` effect; `cli_hidden_debug_mode` matches outright.
- Increment 1 child I/O, randomized offset, environment display, and
  export/cleanup state:
  - `--input` and `--output` policies across benchmark, warmup, lifecycle, and
    calibration launches, including per-launch file recreation, pipe draining,
    per-command counts, validation, and equals/repeat forms:
    `cli_equals_output_input`, `exit_input_missing`,
    `exit_input_missing_equals`, `exit_output_policy_invalid`,
    `exit_output_count_mismatch`, `stream_stdin_input_null`,
    `stream_stdin_input_file`, `stream_output_null`, `stream_output_pipe`,
    `stream_output_inherit`, `stream_output_file`,
    `stream_output_file_truncates`, `stream_output_per_command`,
    `stream_output_warmup_lifecycle_policy`. All 16 stream probes now match.
  - Randomized environment offset presence, X-only value range, variation,
    and shell calibration inclusion: `iter_offset_presence_direct`,
    `iter_offset_varies`, `iter_offset_shell_calibration`. All 11 iteration
    probes now match.
  - Environment-prefixed display names and placeholder-based parameter use:
    `param_unused_env_markdown`, `param_unused_env_fixed_markdown`.
  - Export creation and cleanup failure file state: `life_failure_setup_export`,
    `export_json_failure_creates_empty_file`,
    `export_later_exporter_failure`; `exit_export_missing_dir` and
    `exit_export_directory_path` also match. `life_failure_cleanup` and
    `life_failure_cleanup_export` match on exit status, file state, and
    report-before-cleanup ordering while diverging only on the retained
    `Outliers:` and `95% CI` lines.
  - Tests: `test_cli.f90`, `test_environment.f90`, `test_export.f90`,
    `test_posix.f90`, `test_streams.py`, `test_iteration.py`, and
    `test/cli_tests.sh`.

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
    identity exception; `--`, short forms on `-r1`/`-r=1`/`-w0`/`-n=foo`,
    repeated `--shell`, and `-r 1` ignore-failure probes now match after the
    warning-policy update.
  - Both tools record `"exit_code": 137` in `fail_signal_exit_code_json` and
    `fail_ignored_signal_all_exit_code`; those probes diverge only on the JSON
    metadata identity exception (`hyperfart_version` `0.1.0` versus
    `hyperfine_version` `2.0.0`), and match after substituting those metadata
    values.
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
- Hardware counters and availability: all five counters parse in direct Linux
  mode, CSV columns and units `count`, `k`, `M`, `B` match, `--metrics all`
  includes all ten direct Linux metrics, and explicit counter selection with a
  shell exits 1 with the reference diagnostic
  (`metrics_counter_cpu_cycles`, `metrics_counter_instructions`,
  `metrics_counter_cache_references`, `metrics_counter_cache_misses`,
  `metrics_counter_branch_misses`, `metrics_counter_units_csv`,
  `metrics_preset_all_raw_csv`, `metrics_shell_explicit_counter` now match).
  JSON counter measurements use integer literals with no unit and summary
  counter entries omit unit; summary keys are alphabetical and notation
  matches. The whole-file JSON probes remain divergent only on the JSON
  metadata identity exception (`hyperfart_version` `0.1.0` versus
  `hyperfine_version` `2.0.0`): `metrics_preset_default_json`,
  `metrics_preset_time_json`, `metrics_counter_json_shape`, and
  `metrics_json_environment`. macOS counter availability and permission-denied
  collection remain source-derived or unprobed.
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
- Increment 5 report presentation, style, and warnings:
  - `--style` accepts all six reference values in separate and equals forms;
    missing, empty, and invalid values exit 2 with the reference wording and
    possible-values line, repeated `--style` and `--show-output` conflicts exit
    2 with reference wording, and help lists `--style <TYPE>` in reference
    position. `test_cli.f90` and `test/cli_tests.sh` cover parsing, resolution,
    conflicts, and help.
  - The console table layout, labels, automatic units, `Change`/`Factor`
    values, single-run `Value` layout, ANSI color placement, and compact layout
    below 110 columns match the reference observations except for the retained
    `Outliers:`, `95% CI`, and Cohen's d lines. `report_style_none`,
    `report_low_run_warning`, `report_fast_shell_warning`, and
    `export_stdout_markdown_style_none` match outright; the `report_style_auto`,
    `report_style_basic`, `report_style_full`, `report_style_nocolor`,
    `report_style_color`, and `report_tty_*` probes diverge only by retained
    stdout lines.
  - Warning policy matches: fast-shell warning below 5 ms in shell mode, once
    per command `Warning: Ignoring non-zero exit code.` for ignored recorded
    failures, and the initial-run outlier warning with reference hints; no
    low-run warning. `shell_missing_executable_calibration` matches with exact
    shell-quoted calibration diagnostic and no warning. `fail_ignored_all_warning`
    matches. Tests: `test/cli_tests.sh` and `test_export.f90`.
- Increment 5 test hardening and table parsing: `test/cli_tests.sh`
  parses report rows by printed precision with tolerance derived from the row
  decimals instead of comparing rounded table values to six-decimal values,
  and checks exact retained-line syntax; `test_export.f90` asserts exact table,
  single-run, comparison, color, compact, retained-line, and warning text;
  `test_statistics.f90` adds initial-outlier and identical-sample Cohen's d
  cases. The initial-run outlier fixture uses a 1.0 s first run versus 0.01 s
  later runs after macOS CI failed the 0.2 s fixture on two jobs (run
  `50672693288` job `156360154967` failed the default-hint check; run
  `50672686018` job `156360132378` failed the prepare-hint check), where
  macOS timing noise reduced the first-sample modified z-score below the
  threshold. The baseline differential flake evidence is the 13
  nondeterministic probes reported on `921f6e81`; after the retained-outlier
  normalization rule two full runs reported 0 nondeterministic probes.

## Confirmed divergences

Each item below cites probe IDs in `bench/differential-linux-x86_64.json`.
Representative exact commands appear in the probe `args`; the report stores
both normalized observations. Representative differences were checked
against the pinned source and repeated directly on the audit host.

### CLI surface and parsing

Increment 3a resolved the parser mechanics for implemented options, short
attached and equals forms, `--`, repeated-option rules, conflicts among
implemented options, `--reference` removal guidance, short help/version flags,
and validation classifications. Increment 1 adds `--input` and `--output`
parsing, validation, equals forms, per-command counts, path component rules,
and the `--show-output` conflict. The remaining CLI divergences are bounded:

- Help and version identity: hyperfart prints its own shorter help text with
  `hyperfart` identity, listing the implemented options including `--style
  <TYPE>` in reference position, the five exports, `--output`, and `--input`,
  and omitting hidden `--min-benchmarking-time` and `--debug-mode`; the
  reference prints its fuller prose and examples with `hyperfine` identity
  (`cli_help_long`, `cli_help_short`, `cli_version_long`, `cli_version_short`,
  `cli_help_with_command`, `cli_version_with_command`). This is the identity
  exception.
- Program-name substitution in parse usage lines and the guard example:
  wording and structure match the reference with `hyperfart` in place of
  `hyperfine` (`cli_unknown_long`, `cli_unknown_short`, `cli_missing_command`,
  `cli_equals_param_list`, `cli_equals_param_scan`, `cli_repeated_runs`,
  `cli_repeated_warmup`, `cli_repeated_metrics`, `cli_repeated_style`,
  `cli_repeated_show_output`, `cli_conflict_shell_short`,
  `cli_conflict_shell_long`, `cli_conflict_no_shell_long`,
  `cli_conflict_show_output_output`, `cli_conflict_show_output_style`,
  `cli_show_output_equals`, `cli_abbrev_option`,
  `cli_standalone_unit_option`, `exit_runs_negative`, `exit_warmup_negative`,
  `exit_no_command_after_options`, `exit_param_scan_negative_step`,
  `exit_param_scan_missing_values`, `exit_param_list_step_conflict`,
  `exit_param_step_without_scan`, `exit_setup_repeated`,
  `exit_cleanup_repeated`, `exit_export_duplicate`,
  `exit_missing_command_after_dd`, `exit_guard_assignment`,
  `guard_assignment`).
- The former warning-policy residual on `-r 1` is closed in increment 5:
  `cli_double_dash`, `cli_short_attached_runs`, `cli_short_equals_runs`,
  `cli_short_attached_warmup`, `cli_short_n_equals`,
  `cli_repeated_shell_long`, `cli_ignore_failure_empty_equals`,
  `cli_ignore_failure_whitespace_codes`,
  `cli_ignore_failure_out_of_range_code`,
  `shell_missing_executable_calibration`, and
  `cli_hidden_min_benchmarking_time` now match. `cli_hidden_debug_mode` and
  `report_style_none` also match after `--style none` was accepted.
- `--style` is implemented in increment 5 with all six values, separate and
  equals forms, parse diagnostics, repeated-option handling, and the
  `--show-output` conflict. `cli_conflict_show_output_style` and
  `cli_repeated_style` remain divergent only on the `hyperfart` usage program
  name.
- The 12-decimal parameter scan exception remains documented under explicit
  compatibility exceptions (`param_scan_decimal_12_places`).

### Exits and diagnostics

Increment 3a adopted the reference exit-code split: clap parse, syntax,
missing-value, repeated, and conflict errors exit 2; post-clap validation,
shell parsing, environment, parameter, metrics, export-path, guard,
whitespace-command, direct-tokenization, and runtime failures exit 1.
Diagnostics follow the reference structure and wording with `hyperfart`
identity: `error:` clap blocks, `Error:` validation/runtime messages, phase and
hint wording for child failures, wrapped lifecycle failures, spawn errors with
the OS error string, export create/write errors, and signal wording. Increment
1 resolved the input/output validation and export-path probes
`cli_equals_output_input`, `exit_input_missing`,
`exit_input_missing_equals`, `exit_output_policy_invalid`,
`exit_output_count_mismatch`, `exit_export_missing_dir`, and
`exit_export_directory_path`.

Remaining divergences in this area are:

- Program-name substitution in usage lines and the guard example, listed under
  CLI surface and parsing.
- JSON metadata identity keeps `fail_signal_exit_code_json` and
  `fail_ignored_signal_all_exit_code` divergent even though both tools record
  `"exit_code": 137` for SIGKILL and hyperfart records `128 + signal` in
  stored codes. Both probes match after substituting only `hyperfart_version`
  `0.1.0` for `hyperfine_version` `2.0.0`. The former low-run warning residual
  on calibration, ignored-failure, and `-r 1` exit probes is closed in
  increment 5: those probes now match.

### Child streams

All 16 child stream probes match after increment 1. `--input null` and
`--input FILE` (reopened per launch), `--output null|pipe|inherit|FILE`
(drained pipe before `wait4`, per-launch file truncation, stderr to
`/dev/null` for non-inherit policies), per-command output counts, warmup and
lifecycle policy coverage, and calibration output suppression match
(`stream_stdin_default`, `stream_stdin_input_null`,
`stream_stdin_input_file`, `stream_stdout_suppressed`, `stream_show_output`,
`stream_output_null`, `stream_output_pipe`, `stream_output_inherit`,
`stream_output_file`, `stream_output_file_truncates`,
`stream_output_per_command`, `stream_output_warmup_lifecycle_policy`,
`stream_lifecycle_suppressed`, `stream_lifecycle_show_output`,
`stream_warmup_recorded_markers`, `stream_calibration_suppressed`). Tests:
`test_cli.f90`, `test_posix.f90`, `test_streams.py`, and
`test/cli_tests.sh`.

### Iteration environment

All 11 iteration probes match. `HYPERFINE_ITERATION` values, lifecycle
precedence, and expanded-benchmark restart match, and
`HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` is set on every child launch
including setup, prepare, conclude, cleanup, benchmark, warmup, and all 50
shell calibration launches in direct and shell modes. The value is a fresh
X-only string of length `0..4095` from `/dev/urandom` with a bounded time/pid
fallback, overrides inherited and `--env` assignments for the launch, and is
restored in the parent. Evidence: `iter_offset_presence_direct`,
`iter_offset_varies`, `iter_offset_shell_calibration`, and the other iteration
probes. Tests: `test_iteration.py` covers presence, range, variation,
override, and calibration; `test_posix.f90` checks parent restoration.

### Lifecycle commands

Lifecycle order, shell selection, substitution, environment, empty lifecycle
values, and setup, prepare, conclude, and benchmark failure stops match. Empty
lifecycle values are executed as empty commands through the selected shell.
Export files are created and truncated during option handling in AsciiDoc,
JSON, CSV, Markdown, org-mode order, and each command's report is printed
before its cleanup. Setup, prepare, and conclude failures print no report for
the failed command, and cleanup failure leaves the printed report. For any of
those failures, export files are empty when the failure occurs on the first
benchmark and hold the completed results of earlier benchmarks otherwise (see
[export behavior](output.md#export)). `life_failure_setup_export`,
`life_failure_cleanup`, and `life_failure_cleanup_export` match on exit status,
file state, and ordering; the two cleanup probes remain divergent only on the
retained `Outliers:` and `95% CI` stdout lines (`life_failure_cleanup`,
`life_failure_cleanup_export`). Tests: `test_streams.py` and
`test/cli_tests.sh`.

### Run-count selection and bounds

Increment 2 implements reference automatic selection, hidden
`--min-benchmarking-time`, `-m`/`--min-runs`, `-M`/`--max-runs`, parse-time
`-r` conflicts, post-clap `min > max` validation, `-M` lowering the default
minimum, hidden `--debug-mode`, and the mock executor. The initial recorded run
at iteration `0` is included; preparation and conclusion overheads add measured
wall time plus executor overhead; shell mode uses calibrated shell startup
overhead, direct mode zero, and debug mode a custom `--shell sleep <seconds>`
value. Measured reference counts and hyperfart's matching direct debug checks
are:

- `runs_auto_default_debug`: `--debug-mode --style none --export-json out.json
  sleep 0.1` produced 30 measurements with the default minimum benchmarking
  time of 3.0 s.
- `runs_auto_min_time_and_min_runs_debug`: `--min-benchmarking-time 0.25 -m 5
  -M 10 sleep 0.1` produced 5 measurements.
- `runs_auto_max_bound_debug`: `--min-benchmarking-time 3 -M 20 sleep 0.1`
  produced 20 measurements.
- `runs_debug_prepare_overhead` and `runs_debug_conclude_overhead` produced 1
  measurement with a 0.4 s preparation or conclusion command;
  `runs_debug_shell_overhead` produced 2 measurements with a 0.3 s shell
  overhead; `runs_debug_min_max_range` produced 2 measurements.
- Real child-log probes: `-M 2` produced 2 recorded runs and `-m 3
  --min-benchmarking-time 0` produced 3 recorded runs
  (`runs_max_alone_lowers_min`, `runs_min_alone`), both matching now; exact
  `-r`, `--runs=`, and warmup exclusion remain matching.

The differential debug probes containing `--style none`
(`runs_auto_default_debug`, `runs_auto_min_time_and_min_runs_debug`,
`runs_auto_max_bound_debug`, `runs_debug_prepare_overhead`,
`runs_debug_conclude_overhead`, `runs_debug_shell_overhead`, and
`runs_debug_min_max_range`) now match exit status and stderr and diverge only
on the JSON metadata identity line in `out.json`; `cli_hidden_debug_mode`
matches outright. Direct tests cover the same debug behavior in
`test_cli.f90` and `test/cli_tests.sh`. `cli_hidden_min_benchmarking_time` now
matches after the low-run warning was removed. Measured `--min-benchmarking-time`
edge behavior (negative via equals, zero, NaN, infinity, empty and malformed
input) matches the reference: negative and NaN produce a zero ratio, infinity
saturates before bounds clamping, and empty/malformed input use the reference
float diagnostics. Invalid debug non-`sleep` commands, malformed or empty
`sleep` seconds, invalid debug custom `--shell` overhead strings, and invalid
debug lifecycle commands panic with exit 101 in the reference; hyperfart exits
1 with an `Error: Invalid --debug-mode ...` diagnostic instead of panicking.
Nine differential probes cover these invalid inputs (`debug_invalid_command`,
`debug_invalid_sleep_parse`, `debug_invalid_sleep_empty`,
`debug_invalid_shell_overhead`, `debug_invalid_shell_overhead_parse`,
`debug_invalid_setup_command`, `debug_invalid_prepare_command`,
`debug_invalid_conclude_command`, `debug_invalid_cleanup_command`) and
normalize only the variable Rust panic thread id; `debug_valid_lifecycle_export`
covers valid debug lifecycle commands with `--export-json` and diverges only on
JSON metadata identity.

### Metrics and units

Base time, memory, and counter CSV structure and unit scaling match. Resolved
divergences are the five counter metric names and units, `--metrics all` direct
counter inclusion, explicit counter shell rejection, and counter units
(`metrics_counter_cpu_cycles` through `metrics_counter_branch_misses`,
`metrics_counter_units_csv`, `metrics_preset_all_raw_csv`,
`metrics_shell_explicit_counter`). Remaining divergences:

- JSON metadata identity: counter measurement objects have
  `{"value": integer}` with no unit and counter summary entries omit `unit`,
  matching the reference field shapes; summary keys are alphabetical and
  notation matches. `metrics_preset_default_json`, `metrics_preset_time_json`,
  `metrics_counter_json_shape`, and `metrics_json_environment` compare the
  whole JSON file and remain divergent only on `hyperfart_version` `0.1.0`
  versus `hyperfine_version` `2.0.0`, the explicit identity exception.
- Markdown memory primary label and console labels match the reference
  (`metrics_auto_units_memory_markdown` and the report table probes match on
  labels; report probes diverge only on retained stdout lines).
- Permission-denied counter behavior was not probed because it requires
  changing system settings or a restricted user. The explicit post-collection
  diagnostic and skip-unavailable omission are covered by pure tests in
  `test_metrics.f90` and export tests in `test_export.f90`; the CLI skips
  collection assertions cleanly when the environment denies counter access.
- macOS counter support is source-derived: pre-run rules select `cpu_cycles`
  and `instructions` in direct mode and reject cache and branch counters; the C
  path compiles and is covered by synthetic macOS mapping tests in
  `test_spawn_actions.c`, but no macOS reference binary was run.

### Exports

Increment 3b implements all five export formats (AsciiDoc, JSON, CSV, Markdown,
org-mode), `-` stdout targets, the reference JSON schema and alphabetical
summary over every complete collected metric, reference JSON/CSV numeric
notation, reference export labels, creation order, and intermediate file
rewrites after each completed benchmark. The six probes that moved from
divergent to matching are `export_csv_numeric_format`,
`export_markdown_asciidoc`, `export_markdown_orgmode`,
`export_markdown_memory_primary`, `export_markdown_cpu_primary`, and
`metrics_auto_units_memory_markdown`. No currently matching probe regressed.

Remaining export divergences have documented owners:

- JSON metadata identity: 23 diverging probes with an `out.json` effect differ
  only on `hyperfart_version` `0.1.0` versus `hyperfine_version` `2.0.0`: the
  seven debug probes `runs_auto_default_debug`,
  `runs_auto_min_time_and_min_runs_debug`, `runs_auto_max_bound_debug`,
  `runs_debug_prepare_overhead`, `runs_debug_conclude_overhead`,
  `runs_debug_shell_overhead`, `runs_debug_min_max_range`; four metric probes
  `metrics_preset_default_json`, `metrics_preset_time_json`,
  `metrics_counter_json_shape`, `metrics_json_environment`; ten export probes
  `export_json_basic`, `export_json_single_run`, `export_json_parameters`,
  `export_json_name`, `export_json_environment`, `export_json_notation`,
  `export_json_start_time`, `export_json_intermediate_partial`,
  `export_multiple_supported`, `export_multiple_all_formats`; and two
  signal-JSON probes `fail_signal_exit_code_json` and
  `fail_ignored_signal_all_exit_code`. A substitution check over those 23
  JSON-effect probes confirms equality after replacing only the metadata key and
  value; no other field differs. The 16 non-debug probes also diverge on
  retained stdout lines; `life_failure_cleanup_export` writes an empty
  `out.json` in both tools and diverges only on retained stdout lines.
  `export_csv_numeric_format`,
  `export_csv_basic`, `export_csv_parameters_order`, `export_csv_quoting`,
  `export_csv_truncate_overwrite`, `export_csv_selected_units`,
  `export_markdown_two_commands`, `export_markdown_single_run`,
  `export_json_failure_creates_empty_file`,
  `export_later_exporter_failure`, `export_guard_no_file`, and
  `export_csv_empty_file` match.
- Stdout placement and report layout: `export_stdout_json` and
  `export_stdout_csv` exit 0 and their export suffixes match the reference
  after identity substitution for JSON; they remain divergent only because
  focused stdout includes hyperfart's retained `Outliers:` and `95% CI` lines
  (and JSON metadata identity for JSON). `export_stdout_markdown_style_none`
  matches with `--style none`.
- Export labels and console report: Markdown, AsciiDoc, and org-mode labels
  match the reference and now match the console report labels; the console
  report retains only the documented `Outliers:`, `95% CI`, and Cohen's d
  lines.
- Export error diagnostics match: empty paths, missing directories, directory
  paths, and write failures exit 1 with reference diagnostics.
  `test/cli_tests.sh` exercises `/dev/full` for all five formats and a
  multi-command intermediate write. Guard failure creates no file and exits 1.

### Report output

Increment 5 replaced the old console block layout with the reference table
layout, labels, automatic units, comparison columns, single-run layout, `--style`
parsing, color placement, compact layout below terminal width 110, and warning
policy. The report probes now split into three matching probes
(`report_low_run_warning`, `report_fast_shell_warning`, and `report_style_none`)
and 17 probes that diverge only on the retained stdout lines:

```text
Outliers: Wall Time <n>, Memory <n>
95% CI [ms]: <num> .. <num>
Effect size vs first (Cohen's d): <num>
```

The reference prints the same table but has none of those three lines:

```text
Benchmark 1: true (10 runs)
                mean     ±       σ          min     …     max
  Wall Time    <value> µs  ±    <value> µs     <value> µs  …   <value> µs
  Memory         <value> MiB ±    <value> MiB      <value> MiB …     <value> MiB
```

Measured observations:

- `report_default_nontty`, `report_single_run`, `report_two_commands`,
  `report_command_names`, `report_parameter_unused_suffix`,
  `report_units_explicit`, `report_outliers_line`, and
  `report_auto_units_sleep` match on table layout, unit selection, labels,
  comparison columns, and single-run `Value` layout; they diverge only on the
  retained `Outliers:`, `95% CI`, and Cohen's d lines.
- `report_style_auto`, `report_style_basic`, `report_style_full`,
  `report_style_nocolor`, and `report_style_color` match exit status, stderr,
  and table layout/color placement; they diverge only on the retained stdout
  lines. `report_style_none` matches with exit 0 and empty stdout/stderr.
  `report_tty_auto_narrow`, `report_tty_auto_wide`,
  `report_tty_default_narrow`, and `report_tty_default_wide` measured with a
  pseudo-terminal on stdout and a pipe on stderr at widths 60 and 120 match
  ANSI colors for automatic full style and compact labels below width 110; they
  diverge only on the retained stdout lines.
- Warnings: `report_low_run_warning` and `report_fast_shell_warning` match;
  hyperfart prints no low-run warning. `fail_ignored_all_warning` matches, and
  `shell_missing_executable_calibration` matches the exact shell-quoted
  calibration diagnostic without a warning. The initial-outlier warning is
  timing-dependent and is removed from both observations by the harness; it is
  not a confirmed divergence.

### Parameters, names, shells, and guards

Increment 3a resolved empty parameter names (`param_list_empty_name_csv`,
`param_scan_empty_name_csv`), duplicate `-L` names
(`param_list_duplicate_name_probe`), shell validation and unterminated shell
parsing (`exit_shell_empty`, `exit_shell_whitespace`,
`exit_shell_unterminated`, `shell_custom_unterminated`), repeated `--shell`
last-value behavior (`cli_repeated_shell_long` now matches), direct
command parsing (`param_direct_unterminated_quote`), and guard errors
(`guard_operator`, `guard_expanded_parameters`). Remaining divergences:

- The 12-decimal parameter scan exception remains documented under explicit
  compatibility exceptions (`param_scan_decimal_12_places`).
- Increment 1 resolved environment-prefixed display names and
  placeholder-based parameter use: `param_unused_env_markdown` and
  `param_unused_env_fixed_markdown` match, and JSON `environment`/`name` plus
  CSV/Markdown forms are covered by `test_cli.f90`, `test_environment.f90`,
  `test_export.f90`, and `test/cli_tests.sh`.
- Guard assignment example uses `hyperfart` instead of `hyperfine`
  (`guard_assignment`, `exit_guard_assignment`), the identity exception.

### Partial failure and session behavior

Increment 3a resolved ignored SIGKILL with specific code `137`
(`fail_ignored_specific_signal_code`), signal diagnostic wording
(`fail_signal_diagnostic`), and JSON signal `exit_code` values (both tools
record 137 in `fail_signal_exit_code_json` and
`fail_ignored_signal_all_exit_code`, which now diverge only on the JSON
metadata identity exception). Remaining divergences:

- Later command failure prints the earlier report before the later failure;
  `fail_later_command` remains divergent only on the retained `Outliers:` and
  `95% CI` lines. Increment 3b implements intermediate export rewriting;
  `export_json_intermediate_partial` now diverges only on the JSON metadata
  identity exception.
- Ignored-failure warning wording and placement now match in increment 5
  (`fail_ignored_all_warning`).
- Lifecycle setup/cleanup export file state and report-before-cleanup ordering
  are implemented in increment 1; `life_failure_setup_export` matches and
  `life_failure_cleanup`/`life_failure_cleanup_export` diverge only on the
  retained `Outliers:` and `95% CI` lines.

## Not probed and instrument limits

- macOS behavior was not probed against a built reference. No macOS host or
  built macOS reference was reachable on this host; probes
  `platform_macos_reference_unprobed` and
  `metrics_cache_references_darwin_unavailable` are marked unavailable. The
  macOS counter path (`cpu_cycles` and `instructions` from `waitid(WNOWAIT)`
  and `proc_pid_rusage`, zero omission, cache/branch absence) is source-derived
  from the pinned reference and was compile/test-covered by the macOS CI job
  before it was deferred, not measured parity. macOS clock, `ru_maxrss` units,
  and `_NSGetEnviron` remain source-derived expectations. Re-verified
  2026-12-21: the host is `Linux 7.3.8-378.current x86_64`; `/tmp/hf-ref-impl`
  is clean at pin `c5161524980522320c7d3425e714cc0965a869a5`; the
  `/tmp/hf-ref-impl` and `/tmp/hf-ref-audit` reference binaries are Linux
  x86-64 ELF and no macOS host or macOS reference binary is present. F3 is
  deferred. Restore condition: a macOS host with the pinned reference built
  (hyperfine 2.0.0, commit `c5161524980522320c7d3425e714cc0965a869a5`, Rust
  `1.99.1`) becomes available, and the macOS CI job's zero-step cancellations
  and timing failures observed on PRs #35, #37–#39, and #42 are resolved; then
  restore `macos-26` to the CI matrix and run the differential probes.
- Windows behavior is outside the target and was not probed
  (`platform_windows_reference_unprobed`). Architect decision recorded
  2026-12-29: Windows support is out of scope, F5 is closed, and the platform
  exception is removed from tracked deferrals; Windows behavior remains
  unmeasured and unsupported. See `docs/FINDINGS.md` F5.
- Permission-denied hardware counters were not probed
  (`metrics_permission_denied_unprobed`). The host has
  `perf_event_paranoid = 2`; changing it or using a restricted account is
  outside the audit rules. The post-collection explicit diagnostic and
  skip-unavailable omission are covered by deterministic pure tests and export
  fixtures, and `test/cli_tests.sh` skips real collection assertions cleanly
  when access is denied. Re-verified 2026-12-21: `/proc/sys/kernel/perf_event_paranoid`
  is `2`; a direct `--metrics all --runs 1` run exited 0 with all five counter
  CSV columns; no restricted account was used and no permission-denied result
  is claimed. F4 remains open.
- Timing and memory values are normalized and compared structurally, not by
  exact numeric equality. The audit does not establish equivalence of timing
  or memory measurements between tools.
- The reference initial-run outlier warning is timing-dependent; it was
  normalized out so deterministic probes stay stable. It is not treated as a
  confirmed parity or divergence claim.
- Terminal coverage uses a pseudo-terminal on stdout and a pipe on stderr at
  widths 60 and 120 for report probes, and a pseudo-terminal on stderr for the
  progress probes. `--style` parsing, selection, colors, report table, compact
  layout, and interactive progress rendering follow the reference. Live ETA,
  elapsed, and estimate numeric values and spinner tick timing or frame count
  depend on scheduling and are normalized in the progress probes; the live
  mid-run terminal resize probe `progress_resize_stderr_tty_w80_to_w40` matches
  the reference, and `diagnostics_error_prefix_full` matches the reference
  post-clap `Error:` color. Progress display width strips ANSI CSI sequences
  and uses `unicode_display_width`, matching the reference for East Asian
  wide/fullwidth characters, combining marks, and emoji ZWJ clusters; residual
  unported sequence rules are recorded under explicit compatibility exceptions
  below (F20). The `--style` help text uses the reference description of
  interactive elements.
- Automatic run-count probes use the reference hidden `--debug-mode` and
  bounded `--min-benchmarking-time` values, or real commands bounded by
  `-m`, `-M`, and `-r`. No unbounded timing loops were run.

## Revised dependency order for increments 2–5

Option acceptance lands in the increment that implements the option's
behavior. Increments 3a, 1, 4, 2, 3b, and 5 are implemented; all options
described in `docs/usage.md` are accepted.

1. **Increment 3a (implemented): CLI parsing, validation, exit policy,
   diagnostics, signals, and parameter edge cases.** Applies reference clap
   parsing and validation rules to the implemented option set, adds `--`,
   short attached/equals forms, `-h`/`-V`, repeated-option and conflict rules,
   removed `--reference` guidance, the exit-code split, reference diagnostic
   structure with `hyperfart` identity, ignore-failure grammar and
   `128 + signal` handling, whitespace-only command classification, empty and
   duplicate parameter-name behavior, and the documented 12-decimal scan
   exception.
2. **Increment 1 (implemented): child I/O, lifecycle ordering,
   environment display, randomized offset, and export creation.** Depends on
   3a parsing rules. Adds `--input`/`--output` parsing and runtime behavior,
   per-launch randomized environment offset, report-before-cleanup ordering,
   export file creation/truncation during option handling, environment-prefixed
   display names, and placeholder-based unused-parameter detection across
   `--env` values. Intermediate export rewriting after each benchmark remains
   in increment 3b. Options still rejected after increment 1:
   `-m`/`--min-runs`, `-M`/`--max-runs`, `--min-benchmarking-time`,
   `--debug-mode` (2); `--style` (5); `--export-asciidoc`, `--export-orgmode`,
   and `-` for existing export flags (implemented in increment 3b);
   hardware-counter metric names and units (implemented in increment 4).
3. **Increment 4 (implemented): metrics and platform availability.** Adds
   the ten-metric model, hardware-counter names, labels, units, parsing, and
   automatic units; pre-run availability validation and `--metrics all` shell
   and platform filtering with skip-unavailable behavior; Linux
   `perf_event_open` group collection and source-derived macOS
   `waitid`/`proc_pid_rusage` collection; per-run raw integer counter and
   presence storage; counter console blocks, CSV columns, Markdown primary
   output, and JSON integer measurements/summary fields without counter units;
   explicit post-collection failure and omission of incomplete counters. Moves
   before increment 2 and 3b because exported JSON summary and measurement
   schema depend on collected metrics.
4. **Increment 2 (implemented): automatic run-count selection and bounds.**
   Adds `-m`/`--min-runs`, `-M`/`--max-runs`, `--min-benchmarking-time`, and
   hidden `--debug-mode` parsing together with adaptive selection behavior,
   the initial recorded run, preparation/conclusion/executor overheads,
   dynamic per-command result allocation, counters on every recorded direct
   run, and the mock executor; depends on increment 1 for lifecycle overhead
   and child launch semantics. Exact `-r` remains exact and warmups stay
   excluded. The low-run warning that existed in this increment was removed in
   increment 5.
5. **Increment 3b (implemented): exports.** Adds AsciiDoc and org-mode
   exports, `-` stdout targets for all five formats, JSON alphabetical summary
   ordering over all complete collected metrics, reference JSON/CSV numeric
   notation, reference Markdown/AsciiDoc/org-mode export labels, creation order
   with stdout skipped, and intermediate export rewriting after each completed
   benchmark (closing the split deferred from increment 1). It keeps the
   settled `hyperfart_version` metadata identity exception and leaves console
   report presentation out of scope.
6. **Increment 5 (implemented): report presentation.** Adds `--style` parsing,
   the reference table layout, labels, automatic units, comparison columns,
   single-run layout, ANSI color placement, compact layout below width 110,
   warning policy, and retained `Outliers:`, `95% CI`, and Cohen's d lines;
   depends on metrics units, run-count display, and the retained-statistics
   decisions.

## Settled decisions

Settled by the audit, the pin, and increments 3a, 1, 4, 2, 3b, and 5:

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
- Identity: `--version` and help identify `hyperfart 0.1.0`; help lists the
  implemented options including `--style <TYPE>` and all five export options,
  and omits hidden `--min-benchmarking-time` and `--debug-mode`. JSON metadata
  keeps `hyperfart_version` `0.1.0` in place of `hyperfine_version` `2.0.0` as
  the explicit compatibility exception settled in increment 3b; every other
  measured JSON field matches the reference.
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
- Option acceptance lands with the behavior increment. No option remains
  rejected after increment 5. Hidden `--reference` returns removal guidance
  with parse-error exit 2; hidden `--min-benchmarking-time` and `--debug-mode`
  are accepted and omitted from help.

Decisions settled in increment 1:

1. **`--input` and `--output` policies.** Match the reference
   `CommandInputPolicy` (`null` or existing file path, reopened per launch) and
   `CommandOutputPolicy` (`null`, `pipe`, `inherit`, or file path with more
   than one component), per-command output count rules, repeat/missing/conflict
   parse rules, and runtime diagnostics. Apply the output policy to benchmark,
   warmup, setup, prepare, conclude, and cleanup launches; shell calibration
   uses `null` output with the configured input policy. Pipe output is drained
   before `wait4`. Default remains `null` input and `null` output;
   `--show-output` selects `inherit`.
2. **Randomized environment offset.** Set
   `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` on every child launch, including
   all 50 shell calibration launches, to a fresh X-only string of length
   `0..4095`. Read two bytes from `/dev/urandom` with rejection sampling; the
   fallback mixes time and process id. Override inherited and `--env`
   assignments for the launch and restore the parent environment afterward.
3. **Environment display names and placeholder use.** Without `-n`, prefix
   the base name with substituted assignments in `--env` order formatted as
   `NAME=<shell-quoted value>` joined by spaces and followed by a space and the
   substituted command line. With `-n`, use the substituted name with no
   environment prefix. A parameter is used when `{name}` appears in the command
   template or in any raw `--env` value template. Console and markup exports
   include the unused suffix; CSV uses the base name without it; JSON emits
   `name` only when the base name differs from `command` and emits a sorted
   `environment` object omitted when empty.
4. **Export file creation and report-before-cleanup ordering.** Create and
   truncate configured export files in JSON, CSV, Markdown order during option
   handling after the shell guard and option validation, before calibration and
   benchmark runs (extended in increment 3b to AsciiDoc, JSON, CSV, Markdown,
   org-mode order and to skip `-`). A guard failure creates no file; a create
   failure leaves earlier files truncated. Print each command's report after its
   recorded runs and before its cleanup, computing CI and Cohen's d as it
   completes; increment 5 later replaced the block layout with the reference
   table while retaining the labeled outlier, CI, and Cohen's d lines.
5. **Intermediate export split.** Closed by increment 3b: file contents are
   truncated and rewritten after each completed benchmark in exporter order,
   including debug mode, while stdout targets emit only after the final
   benchmark. Failures leave empty files before the first benchmark or the
   completed results of earlier benchmarks after a later failure.
6. **Retained report presentation.** Per-command printing keeps the retained
   confidence interval, Cohen's d, and outlier lines. Increment 5 later adopted
   the reference table layout, auto units, labels, `--style`, terminal layout,
   and warning policy while keeping those retained lines after the table rows.

Decisions settled in increment 4:

1. **Ten-metric model and counter units.** Add all five counters after
   `memory_peak_resident` in reference order with names `cpu_cycles`,
   `instructions`, `cache_references`, `cache_misses`, and `branch_misses`,
   labels `CPU cycles`, `Instructions`, `Cache references`, `Cache misses`,
   and `Branch misses`, base unit `count`, and units `count`, `k`, `M`, `B`.
   Time, memory, and counter units reject cross-kind suffixes with the
   reference `Unit '<unit>' is not valid for metric '<name>'. Expected one
   of: ...` wording, including `us` normalized to `µs`. Counter factor
   directions are `less`/`more`; time directions remain `faster`/`slower`.
2. **Pre-run availability and `--metrics all`.** Availability validation runs
   after shell selection and metrics parsing, before guard, export creation,
   and calibration. Counters reject shell mode with
   `Metric '<name>' is unavailable when a shell is enabled`, unsupported
   platforms with `Metric '<name>' is unavailable on this platform`, and
   macOS cache/branch counters with `Metric '<name>' is unavailable on macOS`.
   `--metrics all` filters by shell and platform (direct Linux ten, shell five,
   macOS direct time/memory plus `cpu_cycles` and `instructions`) and sets
   skip-unavailable; explicit selections preserve order, duplicates, and unit
   validation.
3. **Collection scope and platform boundary.** Counters are collected only
   around recorded direct-mode benchmark launches, not warmup, lifecycle,
   calibration, or shell-mode runs. Linux opens five hardware events under one
   group leader with `perf_event_open` and reads raw 64-bit counts after
   `wait4` without multiplexing scaling, using the system
   `<linux/perf_event.h>` layout and clamping counts above `INT64_MAX` to
   `INT64_MAX`. macOS uses `waitid(WNOWAIT)` and `proc_pid_rusage` before
   `wait4`, reports only nonzero `ri_cycles` and `ri_instructions`, and treats
   cache and branch counters as absent. The C boundary is in
   `src/spawn_actions.c`; Darwin links the system `libproc` with `-lproc`.
4. **Per-run result storage and post-collection validation.** Results store
   raw integer counter samples and per-metric, per-run presence flags. Counter
   statistics, confidence intervals, Cohen's d, and outliers use real64 samples
   while JSON measurements keep integer literals. An explicit selected metric
   absent after a recorded run exits 1 with `Metric '<name>' is unavailable for
   '<command line>'. Check platform support and hardware-counter permissions.`
   The check is a pure testable seam; skip-unavailable suppresses failure and
   omits a metric that is incomplete for that command.
5. **Report and export behavior.** Console counter blocks use the retained
   layout, counter labels, one-decimal counter formatting, and automatic
   count/k/M/B units when no explicit suffix is given. CSV exports selected
   counters with `_unit` through `_max` columns, explicit units or `count`,
   omits metrics unavailable across all results, and emits the unit with empty
   statistic fields for a command missing the metric. Markdown supports a
   counter primary with its label, automatic or explicit unit, and less/more
   factors. JSON includes all collected counters regardless of selection,
   places measurement counters after memory and before `exit_code` as
   `{"value": <integer>}` without `unit`, includes complete counter summary
   entries without `unit`, and omits incomplete counters. Existing time and
   memory behavior is unchanged.
6. **Tests and old-state evidence.** Regression tests cover counter parsing,
   units, availability, shell and macOS pre-run rules, Linux real collection
   (skipping cleanly when access is denied), deterministic post-collection and
   skip-unavailable seams, synthetic macOS zero omission and cache/branch
   absence, JSON integer schema, CSV columns/units, Markdown counter primary,
   console counter blocks, and unavailable omission. Baseline evidence on
   `78feacb` shows `--metrics cpu_cycles` exits 2, `--metrics all
   --export-csv` omits counter columns, and shell explicit counters get the
   wrong exit and diagnostic.
7. **Platform, permission, and remaining limits.** No new runtime
   dependency is added; Darwin uses the system `libproc` link flag. Permission-
   denied collection remains unprobed and is not claimed as measured parity;
   macOS collection is source-derived and macOS CI compile/test-covered, not
   measured against a macOS reference. Increment 3b implemented the export
   schema, alphabetical summary ordering, numeric notation, export labels, and
   intermediate rewriting. Increment 5 implemented the report table layout,
   labels, `--style`, compact layout, retained lines, and warning policy.

Decisions settled in increment 2:

1. **Run bounds and automatic selection.** Match the reference `RunBounds`
   defaults (minimum 10, maximum unbounded), `-M` lowering the default minimum
   to `min(10, X)`, `-m` leaving the maximum unbounded, `-r` setting exact
   equal bounds and conflicting with `-m`/`-M` at parse time, and `min > max`
   post-clap validation exit 1 with the reference message. Automatic selection
   uses the reference formula over the initial recorded run at iteration `0`
   plus preparation, conclusion, and executor overheads; warmups are excluded.
   `-r N` remains exact; no sampling exception is added.
2. **Hidden `--min-benchmarking-time`.** Default 3.0 s, hidden from help,
   accepted in separate and equals forms, missing/repeated values exit 2, and
   value parsing matches Rust `f64` syntax and the reference float diagnostics
   (exit 1). Negative, zero, NaN, and infinity are accepted without new
   validation and follow the reference float-to-integer saturation in the
   scheduler; edge tests use `-M` bounds so no unbounded loop runs.
3. **Hidden `--debug-mode` mock executor.** Hidden boolean flag, rejects equals
   values and repeats with exit 2, conflicts with `-S`/`-N` at parse time, and
   allows a custom `--shell` whose raw string supplies mock executor overhead
   as `sleep <seconds>`. Debug runs launch no child, run no calibration, open
   no child input/output files, create or truncate no child output files, and
   collect no counters. Every benchmark and lifecycle command uses mock
   semantics: wall time from `sleep <seconds>`, zero CPU/user/system time,
   zero peak memory present, exit code 0, and no counters. Pre-run metric
   availability is skipped; `--metrics all` filters with shell-enabled for
   debug plus custom `--shell`, direct otherwise; explicit unavailable counters
   still fail post-collection. Export file creation, parameter expansion,
   environment display, reports, and exports still run.
4. **Invalid debug input handling.** The reference panics with exit 101 in
   `MockExecutor::extract_time` for a non-`sleep` command, malformed or empty
   sleep time, or invalid custom `--shell` overhead. Hyperfart exits 1 with an
   `Error: Invalid --debug-mode ...` diagnostic instead of crashing. Nine
   differential probes cover invalid debug benchmark, shell-overhead, and
   lifecycle input (`debug_invalid_command`, `debug_invalid_sleep_parse`,
   `debug_invalid_sleep_empty`, `debug_invalid_shell_overhead`,
   `debug_invalid_shell_overhead_parse`, `debug_invalid_setup_command`,
   `debug_invalid_prepare_command`, `debug_invalid_conclude_command`,
   `debug_invalid_cleanup_command`) and normalize only the variable Rust panic
   thread id; `debug_valid_lifecycle_export` covers valid debug lifecycle input
   and matches except for JSON metadata identity.
5. **Bounded tests, counters, and warnings.** Tests use explicit `-r` bounds,
   `--min-benchmarking-time 0`/bounded values, or `-m`/`-M`; no test runs an
   unbounded default automatic selection. Direct recorded runs, including the
   initial and every auto-selected run, collect counters on supported hosts.
   Export schema and notation were implemented in increment 3b. Increment 5
   removed the low-run warning, aligned warnings with the reference policy, and
   accepted `--style none` so the differential debug probes match exit status
   and stderr and diverge only on JSON metadata identity.

Decisions settled in increment 3b:

1. **JSON metadata identity exception.** Hyperfart keeps
   `"hyperfart_version": "0.1.0"` in place of the reference
   `"hyperfine_version": "2.0.0"`. All other JSON metadata (`start_time`,
   `platform`), schema version 2, top-level order, result field order,
   measurement order and units, counter integer literals without units,
   parameter/environment ordering, summary ordering, and notation follow the
   reference. Evidence: all 23 diverging JSON-effect probes match after
   substituting only those two metadata values; whole-file JSON probes remain
   divergent on the identity line alone. This is an explicit compatibility exception, not a new
   equivalence exception beyond the identity decision.
2. **JSON summary schema and ordering.** Summary keys are alphabetical by
   metric name (`branch_misses`, `cache_misses`, `cache_references`,
   `cpu_cycles`, `instructions`, `memory_peak_resident`, `time_cpu`,
   `time_system`, `time_user`, `time_wall_clock`) and include every collected
   metric with a complete summary across the command's recorded runs,
   regardless of `--metrics` selection. A metric missing from any run is
   omitted. Entries keep optional `unit` (`second` or `byte`, omitted for
   counters), `count`, `mean`, `stddev` (null for count 1), `median`, `min`,
   and `max`. Evidence: `metrics_counter_json_shape`,
   `metrics_preset_default_json`, `metrics_preset_time_json`,
   `metrics_json_environment`, and the other JSON probes match modulo identity.
3. **Numeric export notation.** For finite normal binary64 values, JSON
   matches serde_json/ryu shortest round-trip notation: `0.0` and integral
   floats retain `.0`, non-integral decimals omit trailing zeros, counter
   measurement values are integer literals, and scientific notation appears
   only at ryu's extreme exponents (`1e-7`, `1e+16` observed). For finite
   normal binary64 values, CSV matches Rust `f64` Display: no scientific
   exponent, positive zero prints `0`, nonzero integral values omit the
   decimal point, and non-integral values print at full round-trip precision.
   The shortest-round-trip statement does not cover subnormal inputs or
   negative zero. As of increment 5, tracked hidden-debug boundary:
   `--debug-mode -r 1 'sleep -0.0'` produces JSON `0.0` and CSV `0` where the
   reference produces `-0.0` and `-0`; `--debug-mode -r 1 'sleep 5e-324'`
   produces JSON `0.0` and CSV `0` where the reference produces `5e-324` and a
   decimal approximation. Normal measured values match. Evidence:
   `export_csv_numeric_format` now matches with classes `dec` and `int`;
   `export_json_notation` records matching classes and effects and diverges
   only on metadata identity.
4. **Markup formats and export labels.** Markdown, AsciiDoc, and org-mode
   export the first selected metric with reference labels (`Wall Time`,
   `CPU time`, `User time`, `System time`, `Memory`, `CPU cycles`,
   `Instructions`, `Cache references`, `Cache misses`, `Branch misses`), and
   console labels match the same reference labels in increment 5. Commands use the display
   name with environment prefix and unused suffix, escape `|` as `\|` before
   wrapping, wrap Markdown with a backtick delimiter longer than any backtick
   run, emit AsciiDoc `[cols="<,>,>,<"]` with `| ` non-empty cells and bare `|`
   empty cells plus a blank line before each row, and emit org-mode two-space
   rows with `=` command wrapping. Automatic and explicit unit selection,
   single-run stddev omission, change/factor rules, empty cells, and the
   unavailable-primary diagnostic follow the reference. Evidence:
   `export_markdown_asciidoc`, `export_markdown_orgmode`,
   `export_markdown_memory_primary`, `export_markdown_cpu_primary`, and
   `metrics_auto_units_memory_markdown` now match.
5. **stdout targets and placement.** All five export options accept `-`; `-`
   skips file creation and intermediate writes and creates no file named `-`.
   Stdout exporters emit only after the final benchmark completes, in AsciiDoc,
   JSON, CSV, Markdown, org-mode order, and emit nothing on any command failure.
   Each block writes one empty line before the serialized content and one
   newline after it, so it is preceded by one newline and ends with an extra
   trailing newline; multiple stdout exporters emit sequentially in that order.
   Evidence: `export_stdout_json` and `export_stdout_csv` exit 0 and their
   export suffixes match the reference after identity substitution; remaining
   divergence is the retained `Outliers:` and `95% CI` lines (and JSON
   identity). `export_stdout_markdown_style_none` matches after `--style none`
   was implemented in increment 5.
6. **Export creation order and intermediate writes.** Configured file targets
   are created and truncated in AsciiDoc, JSON, CSV, Markdown, org-mode order
   during option handling after the shell guard and option validation. After
   each completed benchmark, every configured file exporter is truncated and
   rewritten with the accumulated results in the same order, after report,
   cleanup, environment restoration, and current warnings, including in debug
   mode. A failed command writes nothing for that command: setup, prepare,
   benchmark, conclude, or cleanup failure leaves empty files before the first
   benchmark or earlier completed results after a later failure; a later write
   failure exits 1 with the reference `Failed to export results` diagnostic and
   stops the run. Evidence: `export_json_intermediate_partial`,
   `export_multiple_supported`, and `export_multiple_all_formats` match after
   the JSON identity substitution; `export_json_failure_creates_empty_file`,
   `export_later_exporter_failure`, `export_guard_no_file`, and lifecycle
   export-state probes match. Tests cover all five formats on `/dev/full` and a
   multi-command intermediate write failure.
7. **CLI, validation, and help.** `--export-asciidoc` and `--export-orgmode`
   accept separate and equals forms; both reject missing values and repeats
   with exit 2 and reference wording; empty paths exit 1 with the create
   diagnostic; `-` is accepted for all five options. Help lists all five export
   options in reference option order (AsciiDoc, CSV, JSON, Markdown, org-mode)
   with `hyperfart` identity; `--style` was implemented in increment 5 and is
   listed between `--ignore-failure` and `--export-asciidoc`.
8. **Instrument and platform limits.** The differential run covers Linux
   x86_64 with `perf_event_paranoid = 2`; macOS reference behavior and
   permission-denied counter collection remain unprobed and are not claimed as
   measured parity. No new equivalence exception is declared.

Decisions settled in increment 5:

1. **Style parsing, selection, and help.** Accept `--style TYPE` and
   `--style=TYPE` for `auto`, `basic`, `full`, `nocolor`, `color`, and `none`,
   default `auto`. Missing, empty, and invalid values exit 2 with the reference
   wording and `  [possible values: auto, basic, full, nocolor, color, none]`
   and no usage line; repeated `--style` and `--show-output` conflicts exit 2
   with reference wording and usage identity; `--output inherit` is accepted
   with `--style`. Explicit `basic`/`nocolor` suppress ANSI, `full`/`color`
   emit ANSI even off a TTY, and `none` suppresses the report while keeping
   warnings on stderr and stdout exports. `auto`/unset resolves to `basic` when
   stdout is not a TTY or any output policy is `inherit`, to `nocolor` on a TTY
   with `TERM` absent/`unknown`/`dumb` or nonempty `NO_COLOR`, and to `full`
   otherwise. Help lists `--style <TYPE>` between `--ignore-failure` and
   `--export-asciidoc` and omits the possible-values line.
2. **Reference report presentation and retained lines.** Console output uses
   the reference table layout, headings, labels, automatic units, comparison
   columns, single-run `Value` layout, color placement, and compact layout below
   terminal width 110. Three console-only lines are retained after the table
   rows: `Outliers: <label> <count>[, <label> <count>...]`, `95% CI [<unit>]:
   <lower> .. <upper>` (or `N/A`) for the primary metric, and `Effect size vs
   first (Cohen's d): [+-]<value>` (or `N/A`) after the first command. These
   lines are the exact exception scope for report stdout divergence; exports
   do not include them.
3. **Warning policy and calibration diagnostic.** Remove the low-run warning.
   Emit the reference fast-shell warning below 5 ms in shell mode when wall
   clock is selected outside debug, `Warning: Ignoring non-zero exit code.`
   once per command with at least one ignored recorded failure, and the
   initial-run outlier warning with reference message and warmup/prepare hints.
   Warnings follow the one-space leading line, two-space `Warning: ` prefix, and
   optional yellow prefix. Shell calibration failure exits 1 with
   `Error: Could not measure shell execution time. Make sure you can run '<shell
   argv...> -c ""'.` using shell-quoted argv and no warning.
4. **Retained outlier normalization and test hardening.** The differential
   harness normalizes only each integer count in the retained `Outliers:` line
   to `<n>`, preserving the prefix, labels (including spaces), and comma-space
   separators, so the line remains visible for divergence comparison. The
   initial WIP run at `921f6e81` reported 13 nondeterministic probes before this
   rule; two final full runs reported 0. `test/cli_tests.sh` asserts table
   values with tolerances derived from printed precision and exact retained-line
   syntax; `test_export.f90` asserts exact table, color, compact, retained-line,
   and warning text; `test_cli.f90` asserts style parsing/resolution; and
   `test_statistics.f90` asserts initial-outlier and identical-sample Cohen's d
   cases.
5. **Remaining limits.** The differential run covers Linux x86_64 with
   `perf_event_paranoid = 2`. macOS and Windows reference behavior, and
   permission-denied counter collection, remain unprobed. As of increment 5,
   the hidden debug `sleep -0.0`/`sleep 5e-324` notation boundary and the
   pre-existing large debug exponent Fortran runtime error remain tracked
   limits outside this increment. Interactive progress rendering was
   implemented in increment 8 with its own timing normalization; Unicode
   display width for wide, combining, and emoji ZWJ cases is implemented in
   increment 20. The live mid-run resize probe
   `progress_resize_stderr_tty_w80_to_w40` matches, and
   `diagnostics_error_prefix_full` matches the post-clap `Error:` color.
   Windows spinner and console behavior and the residual unported Unicode
   sequence rules (F20, recorded below) remain the progress limits. `--style`
   parsing, selection, colors, report table, and compact layout follow the
   reference, and the `--style` help text uses the reference description of
   interactive elements.

Decisions recorded 2026-12-29:

- **Windows out of scope; F5 closed.** Windows support is out of scope, with
  Windows `cmd.exe`, spinner, and console behavior unmeasured and unsupported.
  F5 is closed and the platform exception is removed from tracked deferrals;
  `platform_windows_reference_unprobed` remains unavailable.
- **F15, F16, and F17 accepted limits closed.** The export workload parent
  syscall count difference (F15), the loader-dominated `--version` and `--help`
  paths (F16), and the GNU time tool-process peak RSS instrument limit (F17)
  are accepted and closed with the recorded evidence in `docs/FINDINGS.md`
  against the then-current scoreboard artifact
  `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb` and
  profile artifact
  `4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`.
- **gnuplot-over-CSV fallback not taken.** `hyperfart-plot` succeeded, so the
  gnuplot-over-CSV fallback was not taken and no gnuplot fallback is
  implemented.
- **F20 accepted limit closed.** The documented residual `unicode-width 0.2.2`
  sequence limit is accepted and F20 is closed by the architect decision
  recorded 2026-12-29, with the evidence and rationale in the Phase 1 F20
  decision record below.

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

- **JSON metadata identity.** Scope: JSON exports and whole-file JSON probe
  comparisons. Hyperfine writes `"hyperfine_version": "2.0.0"`; hyperfart
  writes `"hyperfart_version": "0.1.0"`. All other JSON metadata, schema,
  field order, summary ordering, counter shapes, and numeric values match the
  reference after substituting those two metadata values. Rationale: the
  project identity uses the hyperfart name and version string. Evidence: all
  23 diverging JSON-effect probes in `bench/differential-linux-x86_64.json`
  match after substituting only the metadata key and value, and
  `export_stdout_json` matches in its export suffix after the same substitution. Tests: `test_export.f90`
  and `test/cli_tests.sh` assert `hyperfart_version` `0.1.0` alongside the full
  reference JSON schema, ordering, and notation. The falsifier is any JSON
  difference outside that metadata line.

- **Retained confidence interval and Cohen's d in the console report.**
  Scope: console report standard output only; exports do not include these
  lines. Both tools print the reference table layout; hyperfart retains a
  two-sided 95% Student t confidence interval on the primary metric as `95% CI
  [<unit>]: <lower> .. <upper>` (or `N/A` for one run) and a Cohen's d
  effect-size line after the first command as `Effect size vs first (Cohen's
  d): [+-]<value>` (or `N/A`). Rationale: these are existing scientifically
  grounded additions named by the original plan. Evidence: the `report_*`,
  `report_tty_*`, `life_failure_cleanup*`, `fail_later_command`, and
  `export_stdout_*` probes differ from the reference only by these retained
  lines (and JSON identity where applicable) in
  `bench/differential-linux-x86_64.json`. Tests: `test/cli_tests.sh` and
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
  labeled line for default, multi-metric, memory-first, and counter selections.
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
  Owner: implementation. Trigger: progress display names or messages
  containing those sequence rules on a narrow terminal. Status: accepted
  limit by architect decision recorded 2026-12-29 (F20 closed in
  `docs/FINDINGS.md`). Reproducer: a 40-column stderr PTY with `--style nocolor
  -r 1 -w 0 -n <name> 'sleep 0.25'` where `<name>` contains a residual sequence
  such as `a\r\nb` or a VS16 emoji. Closure criterion: port the remaining
  `unicode-width 0.2.2` rules and tables with tests and refreshed artifacts, or
  record an architect decision accepting the limit; satisfied by the recorded
  2026-12-29 decision, with evidence in the Phase 1 F20 decision record in
  [measurement](measurement.md#phase-1-f20-decision-record) and below in this
  plan. Tests: `test/test_progress.f90` pins the Unicode width and row-clear
  counts. The reference clear-row computation uses
  hyperfine `src/output/progress_bar.rs` with `Cargo.lock` pinning `indicatif
  0.17.4`, `console 0.15.11`, and `unicode-width 0.2.2` (indicatif also pins a
  direct `unicode-width 0.1.14` dependency and enables its own `unicode-width`
  feature plus `console/unicode-width`); `indicatif`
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
All options described in this plan are implemented. Remaining differences are
the explicit exceptions above, the program-identity exception documented under
explicit compatibility exceptions in `docs/compatibility.md`, and the platform
and instrument limits below; every `diverge` probe is mapped in
`test/differential_divergence_classification.json` and checked by
`test/verify_documentation.py` against the explicit-exception markers in
`docs/compatibility.md`, with missing, stale, or unknown mappings failing the
gate.

## CI verification and refresh policy

### Post-merge merge and ledger verification

Workflow rule: `.github/workflows/ci.yml` keeps unfiltered `on: push:` and
`on: pull_request:` triggers with no branch or path filters and no cancelling
concurrency. Branch or path filters, `paths-ignore`, or `cancel-in-progress`
concurrency can suppress the push run for the merge commit or the immediate
ledger commit, so the workflow carries a comment warning against those
additions. The CI matrix is `os: [ubuntu-latest]` only; `macos-26` was removed
and the macOS job is deferred (F3).

Process rule: after every merge, the architect verifies with `gh run view` and
`gh run view --log` that the merge commit and the ledger commit each received a
push CI run, both green on `ubuntu-latest`. A merge is not complete until both
runs pass. Each green run must log:

- `passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)` with no
  `skip: leak audit` line.
- `ok: pty progress rendering, phases, widths, and visibility`.
- `ok: differential report consistency` for the active report (333 probes, 236
  match, 94 diverge, 3 unavailable, 0 nondeterministic at this writing; PR #37
  runs before the PR #38 report refresh logged 316 probes).

Limits: workflow code cannot enforce this process rule. Repository code cannot
force GitHub to create a push run if the platform suppresses it, and the
merge-commit run starts before the ledger commit exists, so the merge-commit
run cannot verify the later ledger run. No temporary-branch workaround is
allowed. Fallback: record a platform incident and do not accept; a maintainer
may use GitHub's rerun path only if a run exists.

Architect acceptance recorded 2026-12-21: accepted the process rules for the
two-job matrix (workflow unfiltered `on: push:` and `on: pull_request:`
triggers with no branch or path filters and no cancelling concurrency;
post-merge verification of the merge and ledger push runs on `ubuntu-latest`
and `macos-26`; manual pre-merge Linux x86_64 differential refresh with two
full runs and the provenance flags below). The CI matrix change recorded below
keeps the same unfiltered triggers, no cancelling concurrency, merge-plus-ledger
requirement, manual refresh rule, and recorded limits, with post-merge
verification on `ubuntu-latest` only. The repository and platform limits stay
recorded: workflow code cannot force GitHub to create push runs, the
merge-commit run cannot verify the later ledger run, and refresh remains
manual.

CI matrix change and timing (increment 1, phase 1): `.github/workflows/ci.yml`
removes `macos-26` from the matrix and the macOS compiler-install step and
Darwin `sw_vers` branch, leaving the single `test (ubuntu-latest)` job with the
Linux `gfortran python3 valgrind` install, `uname -a`, and `make clean && make
build && make test`. Measured Linux job durations from PR #42 push runs:
`50938743131` for merge commit
`bd1a9a5e412e782607fce55dc9eb96e994c437c2` reported `test (ubuntu-latest)`
success in 125 s (`2026-12-22T00:49:36Z` to `00:51:41Z`), and `50938753681`
for ledger commit `9fb4e8996e65bf5271514e9968ad5af9fd65a90d` reported
`test (ubuntu-latest)` success in 126 s (`2026-12-22T00:49:40Z` to
`00:51:46Z`); those runs still ran the macOS job (199 s and 193 s). The Ubuntu
job duration range recorded for PR #37 through PR #41 is 106–131 s. Derived
expectation: each push and pull_request run removes one `test (macos-26)` job
of 193–199 s and keeps one `test (ubuntu-latest)` job at about 106–131 s with
no added steps, so total job time per run drops by about 193–199 s (roughly
60%) and run completion no longer waits on the macOS job or its zero-step
cancellations. The Ubuntu job remains far below the 1,440 s 80% threshold of
the 30-minute timeout. F3 restore condition: a macOS host with the pinned
reference built (hyperfine 2.0.0, commit
`c5161524980522320c7d3425e714cc0965a869a5`, Rust `1.99.1`) becomes available,
and the macOS CI job's zero-step cancellations and timing failures observed on
PRs #35, #37–#39, and #42 are resolved; then restore `macos-26` to the CI
matrix and run the differential probes.

Historical evidence, PR #28 through #41 (push runs on `main` recorded while the
matrix ran `ubuntu-latest` and `macos-26`):

| PR | Merge commit | Merge run | Conclusion | Ledger commit | Ledger run | Conclusion |
| --- | --- | --- | --- | --- | --- | --- |
| #28 | `ae0625b1` | 50714524543 | success | `601c6d40` | 50714532265 | success |
| #29 | `809ff8c0` | 50718889002 | success | `f94f49da` | 50718897916 | success |
| #30 | `3ba36f05` | 50721469233 | success | `66a6f4a1` | 50721476312 | success |
| #31 | `69f758d0` | 50724003802 | success | `b0a9aca4` | 50724011915 | success |
| #32 | `8088de18` | 50726643145 | success | `68533f63` | 50726650953 | success |
| #33 | `a1b4e02f` | 50729930648 | success | `8f4fb1d9` | 50729939422 | success |
| #34 | `1a39e4fc` | 50732352488 | success | `4fad8986` | 50732360403 | success |
| #35 | `ce3418fa` | 50738154323 | success | `e7b2ea1f` | 50738161830 | failure (`macos-26`) |
| #37 | `43c1b805` | 50792679415 | success (attempt 3; attempts 1 and 2 `failure` with cancelled macOS jobs) | `e8100e84` | 50792690605 | success |
| #38 | `bb620798` | 50889901585 | success (attempt 2; attempt 1 `failure` with cancelled macOS job) | `17570dce` | 50889914758 | success |
| #39 | `a4c7a4ef` | 50907266763 | success (attempt 3; attempts 1 and 2 `failure` with cancelled macOS jobs) | `690ab731` | 50907282116 | success (attempt 2; attempt 1 `failure` with cancelled macOS job) |
| #40 | `1fae1c6f` | 50922466547 | success | `bdb974ed` | 50922479521 | success |
| #41 | `1de1796f` | 50929371287 | success | `c4c9f03c` | 50929383092 | success |

Historical: PR #37 through PR #41 push-run evidence checked with `gh api` jobs
and `gh run view --log`: all successful merge and ledger jobs report runner group
`GitHub Actions`; Ubuntu logs show `passed: leak audit (11 cases)` with no
`skip: leak audit` line, macOS logs show `skip: leak audit (valgrind not
installed)`, and both platforms log `ok: pty progress rendering, phases,
widths, and visibility` and `ok: differential report consistency` (316 probes
for PR #37; 318 probes for PR #38 through PR #41).

- PR #37 merge run `50792679415` for
  `43c1b8055934412a33e2a78c62c1eeafed8933bb`: attempts 1 and 2 completed
  `failure` with `test (macos-26)` cancelled with zero steps (attempt 1
  `11:40:49Z` to `11:55:51Z`, attempt 2 `11:57:46Z` to `12:12:48Z`); attempt 3
  completed `success` with `test (ubuntu-latest)` 123 s (job from attempt 1,
  runner `GitHub Actions 1000000474`) and `test (macos-26)` 197 s
  (`20:23:49Z` to `20:27:06Z`, runner `GitHub Actions 1000000501`). Ledger run
  `50792690605` for `e8100e84ee9bda066a3afbee5690b09539db2b4e` attempt 1
  success: Ubuntu 121 s (runner `1000000476`), macOS 168 s (runner
  `1000000477`).
- PR #38 merge run `50889901585` for
  `bb6207980dd09070e7a55aa1688901ce23c2aa20`: attempt 1 `failure` (Ubuntu
  success 128 s; macOS cancelled with zero steps `20:17:47Z` to `20:32:49Z`),
  attempt 2 `success` with Ubuntu 128 s (job from attempt 1, runner
  `1000000495`) and macOS 216 s (`20:35:14Z` to `20:38:50Z`, runner
  `1000000503`). Ledger run `50889914758` for
  `17570dce8b434ce00218f97a7d1a6dda9b86efe6` attempt 1 success: Ubuntu 130 s
  (runner `1000000498`), macOS 184 s (runner `1000000497`).
- PR #39 merge run `50907266763` for
  `a4c7a4ef9018a48c734d45f4d92a486419110a7c`: attempts 1 and 2 `failure` with
  `test (macos-26)` cancelled with zero steps (`21:49:06Z` to `22:04:08Z` and
  `22:04:21Z` to `22:19:22Z`); attempt 3 `success` with Ubuntu 122 s (job from
  attempt 1, runner `1000000511`) and macOS 216 s (`22:29:35Z` to
  `22:33:11Z`, runner `1000000527`). Ledger run `50907282116` for
  `690ab7310cea04aaf52dffe240bbde198d5d5b1b`: attempt 1 `failure` (Ubuntu
  success 118 s; macOS cancelled with zero steps `21:49:11Z` to `22:04:13Z`),
  attempt 2 `success` with Ubuntu 118 s (runner `1000000513`) and macOS 205 s
  (`22:14:26Z` to `22:17:51Z`, runner `1000000524`).
- PR #40 merge run `50922466547` for
  `1fae1c6f3c682c3aff10bfacf7e5b79500c1354f` attempt 1 success: Ubuntu 106 s
  (runner `1000000540`), macOS 190 s (runner `1000000544`). Ledger run
  `50922479521` for `bdb974eddda4a5b39acdb2a2b8adc5f95513fb88` attempt 1
  success: Ubuntu 131 s (runner `1000000543`), macOS 203 s (runner
  `1000000542`).
- PR #41 merge run `50929371287` for
  `1de1796fcca5b60c621e294a6ea8c48e3819c75e` attempt 1 success: Ubuntu 111 s
  (`23:52:19Z` to `23:54:10Z`, runner `1000000556`), macOS 165 s (`23:52:15Z`
  to `23:55:00Z`, runner `1000000555`). Ledger run `50929383092` for
  `c4c9f03c94e1cebdd3489ee4344f97a069034d50` attempt 1 success: Ubuntu 109 s
  (`23:52:24Z` to `23:54:13Z`, runner `1000000558`), macOS 148 s
  (`2026-12-22T00:02:21Z` to `00:04:49Z`, runner `1000000560`); the macOS job
  waited in the queue from run creation at `2026-12-21T23:52:16Z` until
  `2026-12-22T00:02:21Z`.

Historical motivating incident (two-job matrix): ledger commit
`e7b2ea1f6ee5c013e826a9434dd375cb89692eba` (run `50738161830`) failed on
`macos-26` (144 s total, 118 s in build-and-test) while `ubuntu-latest` passed
(126 s total, 113 s in build-and-test). The macOS log stopped before the
316-probe consistency line because `test/cli_tests.sh` failed
`shell mode export JSON schema and adjusted measurements` at
`test/cli_tests.sh:980` with
`shell export wall out of range: 0.0 wall=2.252401113510132`. The test ran
`-S --runs 2 --export-json ... 'sleep 0.01 && true'` and required a strictly
positive adjusted wall sample; on loaded macOS the 50-shell calibration mean
can exceed the tiny measured wall, and the documented shell clamp
`max(0, raw - calibration_mean)` yields `0.0`. The final increment hardens the
workload to `sleep 0.05 && true` and records the fix in the increment record
below. The failed ledger run remains failed history; acceptance requires the
final merge and ledger runs green on the corrected tree.

### Differential report refresh decision

Decision: no scheduled or `workflow_dispatch` differential-refresh workflow is
added. Routine CI continues to verify consistency of the
committed report through `test/verify_documentation.py`; refreshing the report
remains a manual pre-merge Linux x86_64 procedure owned by the
architect/maintainer. The scheduled/manual refresh item is removed from the
ranked follow-ups; the manual procedure below is the only refresh path.
Architect acceptance recorded 2026-12-21: accept the current manual pre-merge
Linux x86_64 refresh policy with two full runs and the provenance flags below.
Refresh remains manual and is not added to CI.

Reasons:

- Building the pinned reference requires network access to clone hyperfine at
  `c5161524980522320c7d3425e714cc0965a869a5` and Rust toolchain `1.99.1`
  (`cargo +1.99.1 build --release --locked`; hyperfine 2.0 requires Rust >=
  1.97).
- The full 333-probe run has shared-host timing and nondeterminism and
  multi-minute cost; each probe runs twice, and two full runs are required
  before replacing the committed report.
- A new workflow cannot be exercised before merge here, and the refresh path
  does not justify an untested workflow file.

Trigger: any CLI, report, export, parameter, probe, or reference-pin change.

Reproducer commands (manual, Linux x86_64, from the repository root):

```sh
git clone https://github.com/sharkdp/hyperfine.git /tmp/hf-ref-impl
cd /tmp/hf-ref-impl
git fetch origin c5161524980522320c7d3425e714cc0965a869a5
git checkout c5161524980522320c7d3425e714cc0965a869a5
cargo +1.99.1 build --release --locked

cd /path/to/hyperfart
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/differential-run1.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/differential-run2.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

Both runs use the script's per-probe timeout. Confirm both reports record 0
nondeterministic probes and identical per-probe statuses before replacing
`bench/differential-linux-x86_64.json`, and keep the committed report hash
recorded in the increment record. If automated refresh is chosen later, add a
`workflow_dispatch`-only workflow outside PR jobs that builds the pinned
reference with Rust `1.99.1`, runs the two differential passes, verifies 0
nondeterministic probes and matching statuses, and uploads the candidate report
as an artifact for review; it requires a repository workflow owner and a
testable review path before adoption.

> **Archived historical records begin.**

## Code overhaul

The first code-overhaul increment makes `src/metrics.f90` the canonical owner of
shared metric formatting. `is_zero`, `format_fixed`, `format_metric_value`,
`format_change_value`, and `format_factor_value` are defined once in
`src/metrics.f90`; `src/report.f90` and `src/export.f90` call them. The increment
removes the duplicate report and export change/factor helpers, the duplicate
metric-value formatter in `report.f90`, `metric_export_label`, the local
`result_run_count` alias in `export.f90`, and the duplicate `is_zero` in
export.f90. It also removes the unused warmup parameter and no-op branch from
`should_warn_ignored_failure` in `src/report.f90` and the
`warmup_ignored_failures` bookkeeping in `src/main.f90`; ignored recorded
failures still trigger one warning per command, and ignored warmup failures
alone do not.

The shared change and factor helpers follow the pinned reference
`Stats::change_from`, `format_change_from`, and `format_factor_from` rules in
`/tmp/hf-ref-impl/src/metric.rs`: baseline zero uses exact equality, subnormal
baselines are nonzero, change prints signed one decimal percent with `0.0%`
normalization and `NaN%`, `+inf%`, or `-inf%` for non-finite results, and factor
prints the infinity symbol only for infinite ratios. The metric-value formatter
uses three decimals for symbol `s` and one decimal otherwise. This increment
changes no CLI parsing, console report or export layout, diagnostics, exit
status, or platform behavior; the differential status split remains 307 probes
with 220 match, 83 diverge, 4 unavailable, and 0 nondeterministic. No
performance or size claim is made.

The second code-overhaul increment deduplicates export markup wrappers and
integer formatting. In `src/export.f90`, `format_markdown`, `format_asciidoc`,
and `format_orgmode` keep their public signatures and call one internal
`format_markup` helper for optional primary and primary-unit normalization,
`format_markup_impl` dispatch, and optional status and message propagation.
`write_markup_export` passes the supplied style to `format_markup` instead of
repeating one `format_markup_impl` call per style, and the public
`write_*_export` wrappers keep their signatures. `format_markup_impl` keeps the
format-specific header and row branches explicit; only the shared
`Mean <label> [<unit>]` header text is built once.

`src/metrics.f90` is the canonical owner of the integer conversion generic
`integer_to_text`, with default-integer and `integer(int64)` specific procedures
that share one `(I0)` write and `trim` conversion. `src/export.f90`,
`src/report.f90`, and `src/main.f90` call `integer_to_text`; the local
`int_to_str`, `int64_to_str`, and `int_text` helpers are removed.
At that increment, `src/parameters.f90` kept its local `integer_to_text`
because importing `metrics_mod` there required a Makefile dependency change;
the phase 2a increment below removes that duplicate.

Markdown, AsciiDoc, and org-mode output bytes, JSON and CSV output bytes,
console report bytes, diagnostics, CLI behavior, and differential parity are
unchanged. Focused `test_metrics` coverage checks zero, positive, negative, and
`int64` boundary values. The regenerated `bench/differential-linux-x86_64.json`
records the new candidate size and sha256 and the same differential split of
307 probes with 220 match, 83 diverge, 4 unavailable, and 0 nondeterministic. No
performance or size claim is made.

The phase 2a code-overhaul increment consolidates the remaining C/POSIX bindings
in `src/posix.f90` and removes the last local `integer_to_text` duplicate. At
baseline `060862fd7d525f9bc5901ba249690e3a621da715`, `src/parameters.f90:529-536`
defined a local `integer_to_text(integer(int64))`; it is removed and the module
imports `integer_to_text` from `metrics_mod`. `src/posix.f90:137-147` already
owned `c_strlen` and `c_strerror`; it now also owns the public `errno_text`,
integer-returning `current_errno`, public `to_c_string`, and `path_exists` with
its `c_access` binding. The duplicates removed from `src/export.f90` are its
`c_strerror` and `c_strlen` declarations at lines 47-57, local `errno_text` at
lines 150-174, local `current_errno` at lines 176-185, the `c_errno_location`
import at line 19, and the `c_time`, `c_fopen`, `c_fclose`, `c_fwrite`, and
`c_fflush` interfaces at lines 41-84. `src/export.f90` now imports those
shared bindings and helpers from `posix_mod` and uses `to_c_string` in
`open_export_stream` instead of its inline null-termination loop. The duplicate
`c_access` interface at `src/cli.f90:30-36` and nested `path_exists` at
`src/cli.f90:2295-2310` are removed; `src/cli.f90` imports `path_exists` from
`posix_mod` and no longer imports `iso_c_binding`. `src/spawn_actions.c`, the
`src/os_*` modules, and the `.inc` files are unchanged, and the terminal
wrappers remain in `src/posix.f90` over `src/spawn_actions.c`.

The `Makefile` adds `metrics.o` as a parameter prerequisite for the production
and test builds, links `metrics.o` into `test_parameters` and
`test_environment`, adds `posix.o` as a prerequisite of `cli.o` and `export.o`
in both builds, and adds `posix.o`, the platform object, `spawn_actions.o`, and
`$(PLATFORM_LDFLAGS)` to the `test_cli` and `test_export` links. `test_posix`
adds deterministic checks that `path_exists('/dev/null')` is true,
`path_exists('/nonexistent-hyperfart-posix-path')` is false with
`current_errno()` equal to 2, `errno_text(2)` equals `No such file or
directory`, and `path_exists('')` is false. Existing tests and assertions are
unchanged.

The regenerated `bench/differential-linux-x86_64.json` (generated
2026-12-20T22:55:53Z, sha256
`2b368bc0c56d6d553f361f3a00e46e82d8a0329ee0ec01497b78390277bfaa49`) records the
new candidate binary size 381,896 bytes and sha256
`8a13dab3f41fa9a25b72e2e993d33cb4e20367493e391cc4b6fa4d0e618e7903`, keeps the
reference metadata at commit `c5161524980522320c7d3425e714cc0965a869a5`, size
1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, and version
`hyperfine 2.0.0`, and preserves 307 probes with 220 match, 83 diverge, 4
unavailable, 0 nondeterministic, and 0 per-probe status differences from the
pre-change report. This increment changes no CLI, console report, export byte,
diagnostic, exit-status, or platform behavior. No size, speed, or memory claim
is made.

The phase 2b code-overhaul increment decomposes `parse_cli` in `src/cli.f90`.
At baseline `75edf7463fc4e17372f2d4676c8f6dd7fb4745d0`, `parse_cli` spans
`src/cli.f90:315-2409`; its body before the internal `contains` block is
`src/cli.f90:315-1733` (1,419 lines), and the 37 existing internal helpers
occupy `src/cli.f90:1737-2407` (671 lines) and are unchanged in name,
signature, and behavior. The new orchestration body before `contains` is
`src/cli.f90:315-484` (170 lines), with executable statements at
`src/cli.f90:373-483` (111 lines). The new internal phase helpers use host
association and add no module, derived type, public symbol, or state field:
`scan_arguments` (`src/cli.f90:1159-1691`, 533 lines, including long-option
handling), `parse_short_option` (`src/cli.f90:1693-2029`, 337 lines),
`validate_options` (`src/cli.f90:2031-2164`, 134 lines), `expand_commands`
(`src/cli.f90:2166-2285`, 120 lines), `apply_command_options`
(`src/cli.f90:2287-2414`, 128 lines), and `finalize_options`
(`src/cli.f90:2416-2442`, 27 lines).

An earlier seven-helper layout with a separate `parse_long_option` helper
measured 394,184 bytes, sha256
`15cf00d5bcd3ca43a4111625c01ab0f50b85896fdcc750f64b974421719518cd`. Folding
long-option handling into `scan_arguments` reduced the stripped binary by 8,192
bytes while keeping `parse_short_option` as a named helper.

Early error exits within a phase return after setting nonzero `status` and
`message`, and `parse_cli` returns immediately after the phase call. Long
`--help` and `--version` exit the scan loop directly without incrementing the
option index, and short `-h` and `-V` set a stop flag and return without
incrementing it; `parse_cli` then runs the existing `conflict_pending` check
before the help/version check in the original order. The option index increments
once after each long or short option handler; separate-value consumption and
the `--reference` branch keep their existing increments. `skip_usage` resets
each iteration, conflict-field update order and usage-token order are unchanged,
and the Cartesian-product loop `exit` is unchanged.

The gate `make clean && make build && make test` exited 0 in 57.02 s with zero
compiler diagnostics. The production binary `bin/hyperfart` is 385,992 bytes,
sha256 `e57f253ad391f22198656da34d2e128026395d5c6aff9c3cc3716b9fd91a56db`,
stripped, and `--version` prints `hyperfart 0.1.0`. The regenerated
`bench/differential-linux-x86_64.json` (generated 2026-12-20T23:21:40Z, sha256
`d7883c6cf0e99cb226be23f8e65c68c2f4f26e9f2bc80d82ff1dd60864167b44`) records the
candidate size 385,992 bytes and sha256
`e57f253ad391f22198656da34d2e128026395d5c6aff9c3cc3716b9fd91a56db`, keeps the
reference metadata at commit `c5161524980522320c7d3425e714cc0965a869a5`, size
1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, and version
`hyperfine 2.0.0`, and preserves 307 probes with 220 match, 83 diverge, 4
unavailable, 0 nondeterministic, and 0 per-probe status differences from the
pre-change report. No CLI, console, export, diagnostic, exit-status, or platform
behavior changed.

Measured against `main` at `75edf7463fc4e17372f2d4676c8f6dd7fb4745d0` on Linux
`7.3.8-378.current` x86_64 with GNU Fortran and GCC 15.2.1 20260604 under
`-std=f2023 -Wall -Wextra -I src -Os`, C `-Wall -Wextra`, and link `-Wl,-s`,
`main` produced a stripped 381,896-byte binary with sha256
`8a13dab3f41fa9a25b72e2e993d33cb4e20367493e391cc4b6fa4d0e618e7903`; the phase 2b
head produces 385,992 bytes with sha256
`e57f253ad391f22198656da34d2e128026395d5c6aff9c3cc3716b9fd91a56db`, a measured
delta of +4,096 bytes (+1.07%). Section measurements (`size -A`) are `.text`
294,326 to 301,481 (+7,155), `.rodata` 32,228 to 32,836 (+608), and `.eh_frame`
19,084 to 19,268 (+184). Symbol measurements (`nm --print-size --size-sort
--radix=d build/cli.o`) show `__cli_mod_MOD_parse_cli` shrank from 61,349 to
16,301 bytes; the six host-associated internal phase helpers total 59,889 bytes
(`scan_arguments` 14,527, `parse_short_option` 8,726, `validate_options` 7,421,
`expand_commands` 15,158, `apply_command_options` 9,009, `finalize_options`
5,048); total local text-symbol bytes are 81,988 versus 29,785 on `main`; and
existing helpers `parse_output_policy`, `fail_conflict`, `fail_required_scan`,
and `update_command_display` no longer appear as separate local symbols because
they are inlined into phase helpers. The residual +4,096-byte (+1.07%) increase
is accepted under the adopted `-Os` build; the remaining growth is consistent
with host-associated internal-procedure emission and changed inlining, and no
speed or memory claim is made.

The phase 2c code-overhaul increment decomposes `render_report` in
`src/report.f90`. At baseline `91fe227f15be0bc6fcfa8917bcda67ac61786246`,
`render_report` occupies `src/report.f90:239-541` (303 lines) with executable
statements at `src/report.f90:268-540` (273 lines). The head keeps the public
signature and all public entities of `report_mod` unchanged; the existing
module-level helpers `report_unit_for`, `utf8_length`, `ansi_wrap`,
`bold_wrap_line`, `run_suffix`, `format_retained_ci_value`, and `format_effect`
are byte-identical at `src/report.f90:620-749`. `render_report` now occupies
`src/report.f90:239-339` (101 lines) with executable statements at
`src/report.f90:262-338` (77 lines). Four new private module-level helpers take
explicit arguments: `build_report_rows` (`src/report.f90:341-438`, 98 lines)
fills metric rows, handles the unavailable-metric status/message exit, and
returns primary-metric metadata; `compute_report_widths`
(`src/report.f90:440-477`, 38 lines) computes unit and column widths;
`render_report_table` (`src/report.f90:479-570`, 92 lines) renders the report
header and table rows; `append_retained_report` (`src/report.f90:572-618`,
47 lines) appends `Outliers:`, `95% CI`, Cohen's d, and separator text. No new
module, derived type, or public symbol is added.

The gate `make clean && make build && make test` exited 0 in 52.90 s with zero
compiler diagnostics; all ten unit binaries, `test/cli_tests.sh`,
`test/test_iteration.py`, and `test/test_streams.py` passed, and no test file
changed. The regenerated `bench/differential-linux-x86_64.json` (generated
2026-12-21T00:03:25Z, sha256
`e83b208318179cf2ac93d28e8d7f469b067ee70cedabc86b832cf6ec05f3dec1`) records the
candidate size 394,184 bytes and sha256
`0ec45918dd0a4d0ef54a4394193a5804f072a15ee445bbf4a2d82828b1603c8d`, keeps the
reference metadata at commit `c5161524980522320c7d3425e714cc0965a869a5`, size
1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, and version
`hyperfine 2.0.0`, and preserves 307 probes with 220 match, 83 diverge, 4
unavailable, 0 nondeterministic, and 0 per-probe status differences from the
pre-change report.

Measured against `main` at `91fe227f15be0bc6fcfa8917bcda67ac61786246` on Linux
`7.3.8-378.current` x86_64 with GNU Fortran and GCC 15.2.1 20260604 under
`-std=f2023 -Wall -Wextra -I src -Os`, C `-Wall -Wextra`, and link `-Wl,-s`,
`main` produced a stripped 385,992-byte binary with sha256
`e57f253ad391f22198656da34d2e128026395d5c6aff9c3cc3716b9fd91a56db`, and the
phase 2c head produces 394,184 bytes with sha256
`0ec45918dd0a4d0ef54a4394193a5804f072a15ee445bbf4a2d82828b1603c8d`, a measured
delta of +8,192 bytes (+2.12%). Section measurements (`size -A`) are `.text`
301,481 to 303,172 (+1,691), `.rodata` 32,836 to 32,900 (+64), and `.eh_frame`
19,268 to 19,340 (+72); total section bytes rise from 383,247 to 385,074
(+1,827). The 8,192-byte file delta includes a 4 KiB alignment shift as `.text`
crosses the 0x4e000 boundary and `.rodata` moves to the next page. In
`build/report.o`, `nm --print-size --size-sort --radix=d` shows
`__report_mod_MOD_render_report` falling from 18,836 to 11,354 bytes;
`render_report_table.constprop.0` is 6,633 bytes and
`append_retained_report` is 3,619 bytes; `build_report_rows` and
`compute_report_widths` are inlined into `render_report`; local render-phase
text symbols total 21,606 bytes versus 18,836 on `main`. The existing helper
`report_unit_for` and `bold_wrap_line` also appear only as inlined code in the
head object; their source is unchanged.

Bounded layout counterfactuals on the same host and flags gave: rows
allocation and header construction inside `build_report_rows` 394,184 bytes
stripped and 385,017 section bytes, with `render_report` 9,149,
`build_report_rows` 8,797, and `append_retained_report` 3,619 bytes; the chosen
header-in-`render_report` layout with rows passed `intent(inout)` 394,184
stripped and 385,074 section bytes; switching the allocatable helper outputs to
`intent(inout)` 394,184 stripped and 385,110 section bytes; and inlining the
retained-line body back into `render_report` as a counterfactual 390,088
stripped and 385,294 section bytes. Compiling `src/report.f90` with
`-Os -finline-limit=100000` produced report.o `.text` 33,795 bytes versus
31,353 on `main`. These measurements attribute the residual growth to
separate-procedure emission and allocatable string management across the
extracted helpers rather than to a single helper boundary or argument mode. The
+8,192-byte (+2.12%) stripped-file increase is accepted as a measured
decomposition tradeoff under `-Os`; no speed or memory claim is made, and the
old binary size and hash are baseline measurements rather than pass criteria.

The phase 2d code-overhaul increment decomposes the per-command benchmark loop
in `src/main.f90`. At baseline `f252436682574ccdb99d2c3045ae339d611497c6`,
`src/main.f90` has 1,236 lines: the program declaration block is lines 1-97,
the executable body is lines 99-691, the per-command loop is lines 256-687
(432 lines), and `contains` is at line 693 with existing internal helpers at
lines 695-1234. The head file has 1,416 lines: a file-local module
`main_helpers_mod` occupies lines 1-80 with module procedure
`assemble_command_result` at lines 14-78; program declarations are lines
82-164; the executable body is lines 166-363; the per-command loop is lines
323-359 (37 lines); `contains` is at line 365; and the six new internal
helpers occupy lines 367-873 before the existing helpers at lines 875-1414.
Existing helpers keep their names, signatures, and behavior.

New helper signatures and line ranges:

```
prepare_command_run(cmd_opts, cmd_idx, default_shell_argv_in, saved_env_out, &
     saved_iteration_out, iteration_present_out, prepared_main, &
     prepared_prepare_cmd, prepared_setup_cmd, prepared_conclude_cmd, &
     prepared_cleanup_cmd, has_prepare_out, has_setup_out, has_conclude_out, &
     has_cleanup_out)                                                 ! src/main.f90:367-454
run_warmup_phase(cmd_opts, cmd_idx, has_prepare_in, has_conclude_in, &
     prepared_main, prepared_prepare_cmd, prepared_conclude_cmd)     ! src/main.f90:456-500
measure_initial_run(cmd_opts, cmd_idx, has_prepare_in, has_conclude_in, &
     prepared_main, prepared_prepare_cmd, prepared_conclude_cmd, shell_startup, &
     shell_startup_user, shell_startup_system, executor_overhead, &
     collect_counters_in, prep_overhead_out, conclusion_overhead_out, &
     initial_wall_out, initial_user_out, initial_system_out, initial_rss_out, &
     initial_counters_out, initial_counter_present_out, &
     initial_stored_code_out, ignored_failures_out)                   ! src/main.f90:502-605
collect_run_samples(cmd_opts, cmd_idx, has_prepare_in, has_conclude_in, &
     prepared_main, prepared_prepare_cmd, prepared_conclude_cmd, &
     executor_overhead, prep_overhead, conclusion_overhead, collect_counters_in, &
     shell_startup, shell_startup_user, shell_startup_system, initial_wall, &
     initial_user, initial_system, initial_rss, initial_counters, &
     initial_counter_present, initial_stored_code, saved_iteration, &
     iteration_present, ignored_failures_io, selected_count_out, &
     run_metric_samples_out, run_counter_samples_out, &
     run_metric_present_out, run_exit_codes_out)                     ! src/main.f90:607-765
assemble_command_result(command, results, cmd_index, primary_metric, &
     selected_count, run_metric_samples, run_counter_samples, &
     run_metric_present, run_exit_codes)                              ! src/main.f90:14-78
render_command_report(cmd_opts, cmd_idx, results, style_enabled_in, &
     color_enabled_in, compact_report_in, warning_color_enabled_in, &
     primary_metric_in, ignored_failures_in)                         ! src/main.f90:767-836
finish_command_cycle(cmd_opts, cmd_idx, has_prepare_in, has_setup_in, &
     has_conclude_in, has_cleanup_in, prepared_main, prepared_prepare_cmd, &
     prepared_setup_cmd, prepared_conclude_cmd, prepared_cleanup_cmd, &
     saved_env_in, style_enabled_in)                                 ! src/main.f90:838-873
```

`assemble_command_result` is a module procedure in the file-local module
`main_helpers_mod`; it takes all data through explicit dummy arguments and
calls only imported module procedures and intrinsic `move_alloc`. The other
six helpers are internal procedures with explicit dummy arguments; none
references a program variable directly. They call existing program-internal
helpers as follows: `prepare_command_run` calls
`apply_command_environment`, `build_shell_command`, `prepare_child`,
`command_output_path`, `exit_with_error`, `prepare_lifecycle_command`,
`run_mock_command`, and `run_lifecycle_command`; `run_warmup_phase` calls
`set_iteration`, `run_mock_command`, `run_preparation_timed`,
`handle_child_result`, `warmup_when`, and `run_lifecycle_command`;
`measure_initial_run` calls `set_iteration`, `run_mock_command`,
`run_preparation_timed`, `handle_child_result`, `benchmark_when`,
`run_lifecycle_command`, and `exit_with_error`; `collect_run_samples` calls
`ratio_to_count`, `set_iteration`, `run_mock_command`,
`run_preparation_timed`, `handle_child_result`, `benchmark_when`,
`run_lifecycle_command`, `exit_with_error`, and `restore_iteration`;
`render_command_report` calls `exit_with_error`; and `finish_command_cycle`
calls `run_mock_command`, `run_lifecycle_command`,
`restore_command_environment`, and `write_export_set`. The loop retains the
original operation order across the seven helpers: environment application
and `HYPERFINE_ITERATION` save, command/prepare/lifecycle preparation and
setup; warmups; initial recorded run with preparation and conclusion overhead
timing and availability check; run-count selection, sample allocation and
recorded loop with `restore_iteration`; result assembly and statistics;
report rendering and warning emission; then separator output, cleanup,
command release, environment restoration, and export writes.

Measured in temporary clean builds outside the repository on Linux
`7.3.8-378.current` x86_64 with GNU Fortran (Solus) 15.2.1 20260604, gcc
(Solus) 15.2.1 20260604, GNU Make 4.4.1, Fortran flags
`-std=f2023 -Wall -Wextra -I src -Os`, C flags `-Wall -Wextra`, and link flag
`-Wl,-s`, the baseline rebuild matches the recorded 394,184-byte stripped
binary with sha256
`0ec45918dd0a4d0ef54a4394193a5804f072a15ee445bbf4a2d82828b1603c8d`; the head
produces a 394,184-byte stripped binary with sha256
`bc8ade926ccaf4bd702833738c3a7ddecf525fd16cd2f64a5ed2674da8e82f73`, a file
size delta of 0 bytes. Section measurements (`size -A`) are `.text` 303,172
to 302,886 (-286), `.rodata` 32,900 to 33,284 (+384), and `.eh_frame` 19,340
to 19,428 (+88); total section bytes rise from 385,074 to 385,260 (+186,
+0.048%). In `build/main.o`, `nm --print-size --size-sort --radix=d` shows
`MAIN__` falling from 26,881 to 20,896 bytes; new separately emitted symbols
are `prepare_command_run.31.constprop.0` at 3,651 bytes and
`__main_helpers_mod_MOD_assemble_command_result` at 3,719 bytes;
`run_warmup_phase`, `measure_initial_run`, `collect_run_samples`,
`render_command_report`, and `finish_command_cycle` are inlined into `MAIN__`
and do not appear as separate local symbols. Existing emitted helpers keep
their object sizes (`handle_child_result` 1,065, `run_preparation_timed` 367,
`write_export_set` 1,329, `prepare_lifecycle_command` 926,
`fail_intermediate` 1,764, `build_shell_command` 944);
`apply_command_environment` is inlined in the head object. Total local text
symbol bytes are 41,477 on the baseline and 41,191 on the head.

A bounded counterfactual inlining `finish_command_cycle` back into the loop
produced a 394,184-byte stripped binary with sha256
`0117ceab4507ca5fb7ad8aadc190a61c3fa95569c6e09df4f740824872ad6591`, `.text`
302,870, `.rodata` 33,284, `.eh_frame` 19,428, total section bytes 385,244,
and `MAIN__` 20,880 bytes. The chosen named-helper layout keeps a 16-byte
section increase over that merged counterfactual while keeping the stripped
file size equal to both baseline and counterfactual. The decomposition is
retained as a layout tradeoff; no speed or memory claim is made.

The gate `make clean && make build && make test` exited 0 in 52.15 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`; all ten unit binaries,
`test/cli_tests.sh`, `test/test_iteration.py`, `test/test_streams.py`, and
`test/verify_documentation.py` passed, and no test file changed. The
differential report was regenerated only by
`test/differential_hyperfine.py` with the recorded provenance flags
`--reference-commit c5161524980522320c7d3425e714cc0965a869a5`,
`--reference-build-command "cargo +1.99.1 build --release --locked"`, and
`--reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1
(5f94df478 2026-08-27)"`; the reference binary was verified as 1,390,536
bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, and
version `hyperfine 2.0.0`. Attempt 1 produced a report with 0
nondeterministic probes (generated 2026-12-21T00:44:35Z, sha256
`2048af02562028c47405c1b9a6e88f94277665e567158dc8913e7baf78c6c846`), copied
byte-identically to `bench/differential-linux-x86_64.json`. It records the
head candidate size 394,184 bytes and sha256
`bc8ade926ccaf4bd702833738c3a7ddecf525fd16cd2f64a5ed2674da8e82f73`, keeps the
reference metadata unchanged, and preserves 307 probes with 220 match, 83
diverge, 4 unavailable, 0 nondeterministic, and 0 per-probe status differences
from the pre-change report sha256
`e83b208318179cf2ac93d28e8d7f469b067ee70cedabc86b832cf6ec05f3dec1`.

No code-overhaul candidates remain; the main-loop decomposition is recorded
above.

## Documentation and project-statement increment

A documentation-only increment updated `README.md` and the four user-facing
documents against the current implementation, help output, tests, and
`bench/differential-linux-x86_64.json`. It added the project statement to
`README.md`, corrected the stale compatibility "subset" wording, recounted the
83 diverging probes, updated JSON-effect accounting from 16 to 23 probes
(adding the seven debug probes), distinguished retained-line-only lifecycle
differences such as the empty `out.json` effect in
`life_failure_cleanup_export`, and removed development chronology and
audit-host wording from user-facing docs. It also corrected the single-run
standard-deviation statement (console omits the column; JSON uses `null`; CSV
uses an empty field; markup exports omit it), `--env` missing-value exit status
(2), warning-color style scope (`--style none` honors the environment rules),
randomized-offset shell-calibration wording, and debug-mode JSON description.
Harness normalization and historical scoreboard details moved to this plan.
No source, test, Makefile, CI, or `bench/` artifact changed. Documentation-only
claims that remain unmeasured are the size, wall-time, CPU-time, and peak-RSS
comparison goals, permission-denied counter collection, macOS reference
behavior, and interactive progress rendering.

## Measurement baseline

This section is a historical record for commit
`2206017a4f89d94176189f797722103f24da23b7`. The artifact
`bench/baseline-linux-x86_64.json` (sha256
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`) is a
historical artifact; its numbers, hashes, and host conditions do not describe
the current tree. The current-tree baseline is
`bench/baseline-phase-2-current-tree-linux-x86_64.json` (173,644 bytes, sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`) and its
measurements and conditions are in [Current-tree measurement
record](measurement.md#current-tree-measurement-record). The final-tree baseline
`bench/baseline-final-tree-linux-x86_64.json` is a historical record for commit
`c4c9f03c94e1cebdd3489ee4344f97a069034d50`, and the earlier increment 1
measurements are in
[Historical current-tree baseline](measurement.md#historical-current-tree-baseline)
and `bench/baseline-current-tree-linux-x86_64.json`. Open deferrals and
exceptions are tracked in [the findings register](FINDINGS.md).

The measurement-baseline increment ran on branch
`measurement-baseline-linux-x86_64` from `main` at
`2206017a4f89d94176189f797722103f24da23b7`. `make clean && make build && make test`
exited 0 at that baseline before measurement. No production source, test,
`Makefile`, CI workflow, `README.md`, other documentation, `STATE.md`, or
historical `bench/` file changed.

### Host and toolchain

Values below were recorded by `bench/baseline-linux-x86_64.py` in
`bench/baseline-linux-x86_64.json` during the committed run
(2026-12-20T20:43:51Z to 2026-12-20T20:44:17Z, 25.96 s).

- Kernel: `Linux 7.3.8-378.current x86_64 GNU/Linux`, Solus 4.9 Serenity,
  glibc 2.44.
- CPU: AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs. Readable
  `scaling_cur_freq` at host capture: 4,268,375 kHz (4,268.375 MHz); the
  repeatability run read 624,194 kHz (624.194 MHz), so the frequency reading
  varies with host activity.
- Memory: `/proc/meminfo` MemTotal 195,455,324 kB (200,146,251,776 bytes).
- `perf_event_paranoid`: 2.
- Load average (`/proc/loadavg`) before and after each workload block:
  `direct_true_r20` 0.57 1.15 1.09 (1/2787) to 0.57 1.15 1.09 (1/2794);
  `direct_sleep005_r10` 0.57 1.15 1.09 (1/2794) to 0.41 1.08 1.06 (1/2774);
  `shell_true_r20` 0.41 1.08 1.06 (1/2773) to 0.54 1.09 1.07 (1/2761);
  CSV observation 0.54 1.09 1.07 (1/2761) to 0.54 1.09 1.07 (1/2763).
  The repeatability run recorded 1-minute load averages between 0.43 and 0.54
  before and after its blocks.
- Python 3.14.11; GNU Fortran (Solus) 15.2.1 20260604; gcc (Solus) 15.2.1
  20260604; GNU Make 4.4.1; GNU strip (GNU Binutils) 2.47.0; file-5.48.
- Resolved system paths: `true` `/usr/bin/true`, `sleep` `/usr/bin/sleep`,
  `sh` `/usr/bin/sh`. The full `PATH` string is in the evidence JSON.
- No macOS host, macOS reference binary, or hardware-counter measurement was
  available; no macOS or counter result is claimed.

### Build, binary sizes, and provenance

Build command (run outside the script at baseline):
`make clean && make build && make test`, exit 0. Makefile flags:
`FC = gfortran`, `FFLAGS = -std=f2023 -Wall -Wextra -I src`,
`TEST_FFLAGS = $(FFLAGS) -fcheck=all` (expanded
`-std=f2023 -Wall -Wextra -I src -fcheck=all`), C compilation of
`src/spawn_actions.c` with `$(CC) $(CFLAGS) -Wall -Wextra -c $< -o $@`, and link
with `$(FC) $(FFLAGS) $(APP_OBJS) $(PLATFORM_LDFLAGS) -o $@`. The Makefile has
no production `strip` recipe. The script does not build or modify the binary;
it records the build flags from `Makefile` and the build command and gate
result from the caller.

| Binary | Path | State | Size (bytes) | sha256 |
|---|---|---|---:|---|
| hyperfart | `bin/hyperfart` | unstripped, `with debug_info, not stripped` | 1,848,072 | `47e934e39ccc1275a37c20b92d3708f2a0b3e98b0e90eb142f4f3736e7c5556c` |
| hyperfart stripped copy | temporary copy, removed after measurement | `stripped` | 1,811,400 | `4cb5a4271d08eb036ccef5405a308f3d879c40e9fe28844c0ae2f708ca593342` |
| hyperfine reference | `/tmp/hf-ref-impl/target/release/hyperfine` | `stripped` | 1,390,536 | `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf` |

The candidate `file` output is `ELF 64-bit LSB pie executable, x86-64,
version 1 (SYSV), dynamically linked, interpreter
/usr/lib64/ld-linux-x86-64.so.2,
BuildID[sha1]=c67fd40a5083d144eeccf0edcba28b0e15c7f639, for GNU/Linux 6.1.0,
with debug_info, not stripped`; `--version` prints `hyperfart 0.1.0`. The
stripped copy was produced at
`/tmp/hyperfart-baseline-heoffi6p/hyperfart.stripped` with
`strip --strip-all` (GNU strip 2.47.0), its `--version` output and exit status
matched the unstripped candidate, and the temporary copy was removed after
measurement. Its `file` output is `ELF 64-bit LSB pie executable, x86-64,
version 1 (SYSV), dynamically linked, interpreter
/usr/lib64/ld-linux-x86-64.so.2,
BuildID[sha1]=c67fd40a5083d144eeccf0edcba28b0e15c7f639, for GNU/Linux 6.1.0,
stripped`. The reference `file` output is `ELF 64-bit LSB pie executable,
x86-64, version 1 (SYSV), dynamically linked, interpreter
/usr/lib64/ld-linux-x86-64.so.2,
BuildID[sha1]=4540fa05526d843e98f509186c1494fa2e5c77ad, for GNU/Linux 6.1.0,
stripped`; `--version` prints `hyperfine 2.0.0`.

Reference provenance matches the plan: pin
`c5161524980522320c7d3425e714cc0965a869a5` (source checkout commit
`c5161524980522320c7d3425e714cc0965a869a5`), built with
`cargo +1.99.1 build --release --locked`, toolchain `rustc 1.99.1
(58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)`, with
`[profile.release]` settings `lto = true`, `strip = true`, and
`codegen-units = 1` in `Cargo.toml`.

Size comparison requires matching stripping states. The stripped candidate
copy is 420,864 bytes larger than the stripped reference binary; the unstripped
candidate is 1,848,072 bytes. These are measurements for these binaries under
the listed build commands and flags, not a general size claim.

### Procedure and instrument

Script: `bench/baseline-linux-x86_64.py` (Python 3 standard library only).
Evidence: `bench/baseline-linux-x86_64.json`. Recorded values: 15 timed
invocations per workload and tool, 2 discarded warmup invocations per workload
and tool, 30 s per-invocation timeout, 300 s global budget. Interleaving
alternates by sample index: candidate-first on even indexes, reference-first on
odd indexes; warmups and CSV observation invocations use the same policy. Timed
and warmup invocations redirect tool stdout and stderr to `/dev/null`.

Workloads:

- `direct_true_r20`: `--warmup 0 --runs 20 true`.
- `direct_sleep005_r10`: `--warmup 2 --runs 10 "sleep 0.05"`, where
  `"sleep 0.05"` is one positional argument.
- `shell_true_r20`: `-S --warmup 0 --runs 20 true`.

For each invocation the script reads `time.monotonic_ns()` immediately before
`os.posix_spawn` and immediately after `os.wait4(pid, 0)` returns. User and
system CPU are `wait4` rusage `ru_utime` and `ru_stime` in seconds; peak RSS is
`ru_maxrss * 1024` bytes on Linux. A `threading.Timer` sends `SIGKILL` to the
child process group after the per-invocation timeout; `wait4` still reaps the
child and the evidence records `timed_out`, exit status or signal, and failure
details. Any failed or timed-out invocation is recorded and the script exits 1
after writing evidence. Summary statistics use `n`, mean (`statistics.fmean`),
median (`statistics.median`), sample standard deviation with divisor `n - 1`
(`statistics.stdev`; null for `n < 2`), minimum, and maximum. Raw per-sample
values, order sequence, warmup results, load averages, and failure records are
in the evidence JSON.

### Measured external tool-process results

All values are from the committed evidence run; seconds are rounded to six
decimal places for display and raw floats are in the JSON. `n = 15` for each
row. `peak_rss_bytes` is in bytes with `stdev = 0` for every row.

| Workload | Tool | Metric | n | Mean | Median | Stdev | Min | Max |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | candidate | `wall_seconds` | 15 | 0.004283 | 0.004171 | 0.000228 | 0.004039 | 0.004649 |
| `direct_true_r20` | candidate | `user_seconds` | 15 | 0.003543 | 0.003524 | 0.000642 | 0.002649 | 0.004521 |
| `direct_true_r20` | candidate | `system_seconds` | 15 | 0.000790 | 0.000677 | 0.000526 | 0.000147 | 0.001534 |
| `direct_true_r20` | candidate | `peak_rss_bytes` | 15 | 26415104 | 26415104 | 0 | 26415104 | 26415104 |
| `direct_true_r20` | reference | `wall_seconds` | 15 | 0.004711 | 0.004716 | 0.000156 | 0.004493 | 0.005138 |
| `direct_true_r20` | reference | `user_seconds` | 15 | 0.003796 | 0.003782 | 0.000749 | 0.002725 | 0.004730 |
| `direct_true_r20` | reference | `system_seconds` | 15 | 0.001113 | 0.001055 | 0.000793 | 0.000000 | 0.002253 |
| `direct_true_r20` | reference | `peak_rss_bytes` | 15 | 26415104 | 26415104 | 0 | 26415104 | 26415104 |
| `direct_sleep005_r10` | candidate | `wall_seconds` | 15 | 0.612583 | 0.611927 | 0.003110 | 0.609565 | 0.622847 |
| `direct_sleep005_r10` | candidate | `user_seconds` | 15 | 0.004739 | 0.004496 | 0.001509 | 0.001848 | 0.007330 |
| `direct_sleep005_r10` | candidate | `system_seconds` | 15 | 0.005436 | 0.005388 | 0.001943 | 0.001863 | 0.009532 |
| `direct_sleep005_r10` | candidate | `peak_rss_bytes` | 15 | 26415104 | 26415104 | 0 | 26415104 | 26415104 |
| `direct_sleep005_r10` | reference | `wall_seconds` | 15 | 0.612322 | 0.612234 | 0.001713 | 0.609096 | 0.614976 |
| `direct_sleep005_r10` | reference | `user_seconds` | 15 | 0.005444 | 0.005436 | 0.001315 | 0.003134 | 0.007040 |
| `direct_sleep005_r10` | reference | `system_seconds` | 15 | 0.005194 | 0.004915 | 0.001659 | 0.001592 | 0.008463 |
| `direct_sleep005_r10` | reference | `peak_rss_bytes` | 15 | 26415104 | 26415104 | 0 | 26415104 | 26415104 |
| `shell_true_r20` | candidate | `wall_seconds` | 15 | 0.037116 | 0.037209 | 0.000287 | 0.036516 | 0.037524 |
| `shell_true_r20` | candidate | `user_seconds` | 15 | 0.027566 | 0.027360 | 0.001641 | 0.023283 | 0.030592 |
| `shell_true_r20` | candidate | `system_seconds` | 15 | 0.009557 | 0.009508 | 0.001808 | 0.005945 | 0.014055 |
| `shell_true_r20` | candidate | `peak_rss_bytes` | 15 | 26415104 | 26415104 | 0 | 26415104 | 26415104 |
| `shell_true_r20` | reference | `wall_seconds` | 15 | 0.038445 | 0.038426 | 0.000506 | 0.037743 | 0.039305 |
| `shell_true_r20` | reference | `user_seconds` | 15 | 0.028211 | 0.028134 | 0.002441 | 0.024894 | 0.032836 |
| `shell_true_r20` | reference | `system_seconds` | 15 | 0.010693 | 0.011131 | 0.002259 | 0.006234 | 0.013493 |
| `shell_true_r20` | reference | `peak_rss_bytes` | 15 | 26415104 | 26415104 | 0 | 26415104 | 26415104 |

### Reported CSV observation for `direct_sleep005_r10`

Separately from the external table, the script ran 3 interleaved invocations
per tool with `--warmup 2 --runs 10 --export-csv <temp-file> "sleep 0.05"`,
parsed the single CSV row with the `csv` module, and recorded the tool-reported
values. Export-file work is included in the external process measurement of
these invocations, which is recorded in the evidence JSON; these rows are not
merged into the 15-sample external table. `time_wall_clock_unit` is `s` and
`memory_peak_resident_unit` is `B`.

| Tool | Invocation | Wall mean (s) | Wall stdev (s) | Memory mean (B) | Memory stdev (B) |
|---|---:|---:|---:|---:|---:|
| candidate | 0 | 0.051005 | 0.001041 | 4370432.0 | 2730.7 |
| reference | 0 | 0.050665 | 0.000149 | 4352000.0 | 48242.9 |
| reference | 1 | 0.050936 | 0.000354 | 4322099.2 | 100827.8 |
| candidate | 1 | 0.050796 | 0.000134 | 4369203.2 | 3885.8 |
| candidate | 2 | 0.050806 | 0.000308 | 4371251.2 | 2590.5 |
| reference | 2 | 0.050682 | 0.000184 | 4362649.6 | 20746.8 |

### Repeatability comparison

Two complete runs to separate temporary outputs exited 0 with no failed or
timed-out invocation and identical reference size, sha256, and version. The
committed evidence file is a byte-identical copy of the first run
(`/tmp/baseline-run1.json`); the second run was written to
`/tmp/baseline-run2.json` and was not committed. Wall time in seconds:

| Workload | Tool | Run 1 mean | Run 1 median | Run 1 stdev | Run 2 mean | Run 2 median | Run 2 stdev |
|---|---|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | candidate | 0.004283 | 0.004171 | 0.000228 | 0.004278 | 0.004255 | 0.000125 |
| `direct_true_r20` | reference | 0.004711 | 0.004716 | 0.000156 | 0.004669 | 0.004664 | 0.000108 |
| `direct_sleep005_r10` | candidate | 0.612583 | 0.611927 | 0.003110 | 0.611011 | 0.610833 | 0.002220 |
| `direct_sleep005_r10` | reference | 0.612322 | 0.612234 | 0.001713 | 0.610575 | 0.609873 | 0.002070 |
| `shell_true_r20` | candidate | 0.037116 | 0.037209 | 0.000287 | 0.037226 | 0.037039 | 0.000792 |
| `shell_true_r20` | reference | 0.038445 | 0.038426 | 0.000506 | 0.038670 | 0.038358 | 0.001005 |

CPU time in seconds:

| Workload | Tool | Metric | Run 1 mean | Run 1 median | Run 1 stdev | Run 2 mean | Run 2 median | Run 2 stdev |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | candidate | `user_seconds` | 0.003543 | 0.003524 | 0.000642 | 0.003297 | 0.003049 | 0.000506 |
| `direct_true_r20` | candidate | `system_seconds` | 0.000790 | 0.000677 | 0.000526 | 0.000995 | 0.001135 | 0.000525 |
| `direct_true_r20` | reference | `user_seconds` | 0.003796 | 0.003782 | 0.000749 | 0.003774 | 0.003835 | 0.000735 |
| `direct_true_r20` | reference | `system_seconds` | 0.001113 | 0.001055 | 0.000793 | 0.001054 | 0.001028 | 0.000760 |
| `direct_sleep005_r10` | candidate | `user_seconds` | 0.004739 | 0.004496 | 0.001509 | 0.005559 | 0.005749 | 0.001192 |
| `direct_sleep005_r10` | candidate | `system_seconds` | 0.005436 | 0.005388 | 0.001943 | 0.003683 | 0.003772 | 0.001964 |
| `direct_sleep005_r10` | reference | `user_seconds` | 0.005444 | 0.005436 | 0.001315 | 0.005612 | 0.006041 | 0.001564 |
| `direct_sleep005_r10` | reference | `system_seconds` | 0.005194 | 0.004915 | 0.001659 | 0.003430 | 0.002797 | 0.002108 |
| `shell_true_r20` | candidate | `user_seconds` | 0.027566 | 0.027360 | 0.001641 | 0.028584 | 0.028836 | 0.001352 |
| `shell_true_r20` | candidate | `system_seconds` | 0.009557 | 0.009508 | 0.001808 | 0.008636 | 0.008411 | 0.001556 |
| `shell_true_r20` | reference | `user_seconds` | 0.028211 | 0.028134 | 0.002441 | 0.028878 | 0.029060 | 0.001977 |
| `shell_true_r20` | reference | `system_seconds` | 0.010693 | 0.011131 | 0.002259 | 0.010273 | 0.010706 | 0.001956 |

Peak RSS was 26,415,104 bytes (`stdev = 0`, `n = 15`) for every workload and
tool in run 1, and 26,640,384 bytes (`stdev = 0`, `n = 15`) in run 2. The host
section records measurement-process `VmRSS`/`VmHWM` 24,380 KiB in run 1 and
24,492 KiB in run 2; the external peak RSS is the Linux inherited-parent floor
from the Python measurement process and does not resolve tool-specific peak
RSS. The CSV observation wall means ranged 0.050665 s to 0.051005 s in run 1 and
0.050538 s to 0.052051 s in run 2; memory means ranged 4,322,099.2 B to
4,370,432.0 B in run 1 and 4,342,988.8 B to 4,370,432.0 B in run 2.

Run 1 and run 2 disagree in `direct_sleep005_r10` wall central tendency by more
than 0.001 s: candidate mean 0.612583 s versus 0.611011 s (median 0.611927 s
versus 0.610833 s), reference mean 0.612322 s versus 0.610575 s (median
0.612234 s versus 0.609873 s). Those differences are within 1.5 recorded
sample standard deviations for that row (0.0017 s to 0.0031 s). The other four workload/tool rows differ by at most 0.0003 s in
mean and median. CPU means and dispersions show `wait4` timer granularity,
especially on the `true` workloads, and are reported rather than treated as
tool-ranking evidence.

### Instrument limits

- `wait4` CPU totals include CPU used by benchmark children that the tool
  reaped, so this measurement cannot separate tool-only CPU from child CPU,
  especially in shell mode.
- Peak RSS is the tool process's `ru_maxrss`, not a separate measurement of
  descendant peak RSS. On Linux it also includes pages inherited from the
  spawning Python process before `exec`; the observed 26.4 MB floor dominated
  all external peak RSS values in this run.
- Wall time includes Python spawn and wait overhead and tool startup;
  differences near that overhead cannot be resolved by this instrument.
- The measurement reads no hardware counters or instruction counts.
- The host is shared; load average and CPU frequency are recorded where
  readable, and no CPU governor, frequency, `perf_event_paranoid`, or cache
  state is changed.
- Page cache is warm after the discarded warmup invocations; `drop_caches` is
  not used because it requires privilege and would change the system state.
- No macOS host or macOS reference binary is available; no macOS result is
  claimed.
- Small workloads such as `true` approach process and scheduler resolution;
  dispersion is reported rather than treating a single run as a claim.

### Tracked candidates (not implemented)

1. **Size and optimization flags (adopted).** The
   [Adopted optimized production build](#adopted-optimized-production-build)
   adopted `-Os` and production-only link-time stripping after the
   [Warning resolution for optimized builds](#warning-resolution-for-optimized-builds)
   resolved the optimized-build warnings. The earlier
   [Build-flag and stripping experiment](#build-flag-and-stripping-experiment)
   remains the pre-adoption record in `bench/build-variants-linux-x86_64.json`.
   No runtime superiority claim is made. Tool-specific peak RSS and
   direct-mode and shell-mode tool-only CPU methodology are recorded below
   and in the increment 7 record; shell-mode derived child CPU limits remain
   recorded.
2. **Tool-specific peak RSS measurement (methodology recorded; limits
   remain).** The Python spawn parent in the baseline artifact sets a 26.4 MB
   Linux `ru_maxrss` floor that hides tool-specific peak RSS on these
   workloads, while the tools' own CSV reports record about 4.3 MB to 4.4 MB for
   the `sleep 0.05` workload. The methodology in [Tool-specific peak RSS and
   tool-only CPU methodology](#tool-specific-peak-rss-and-tool-only-cpu-methodology)
   and `bench/tool-overhead-linux-x86_64.json` measures tool-process peak RSS
   with `/usr/bin/time -v` and records the spawner's own floor separately from
   the tool-reported child memory. It does not measure descendant peak RSS,
   and tool-process values near the spawner floor are not resolvable. The
   historical baseline artifacts remain unchanged.
3. **Tool-only CPU separation (direct-mode and shell-mode methodology
   recorded).** `wait4` CPU sums include reaped benchmark children, so the
   external CPU columns do not separate tool CPU from child CPU. The
   methodology in [Tool-specific peak RSS and tool-only CPU
   methodology](#tool-specific-peak-rss-and-tool-only-cpu-methodology)
   records external `wait4` CPU and the tools' reported child CPU for the same
   direct-mode invocations and reports the unclamped residual with its
   instrument limits. The residual includes tool CPU, CSV export work, process
   spawn/exec and kernel accounting not represented in recorded child rusage,
   and timer granularity. Shell-mode separation is recorded in
   [Shell-mode tool-only CPU separation
   methodology](measurement.md#shell-mode-tool-only-cpu-separation-methodology)
   and `bench/shell-cpu-separation-linux-x86_64.json`, produced by
   `bench/shell-cpu-separation-linux-x86_64.py`. It measures external `wait4`
   total CPU and parent-only `perf stat --no-inherit` task-clock, cycles, and
   instructions, and derives child CPU as an unclamped difference across two
   invocations. The derived child CPU retains the accounting limits recorded
   in the artifact.

Recorded plan items, in order:

1. **Measurement baselines (completed).** The historical Linux x86_64 measured
   baseline is recorded in [Measurement baseline](#measurement-baseline) and
   `bench/baseline-linux-x86_64.json`, produced by
   `bench/baseline-linux-x86_64.py`. The current-tree baseline is recorded in
   [Current-tree measurement
   record](measurement.md#current-tree-measurement-record) and
   `bench/baseline-phase-2-current-tree-linux-x86_64.json`, produced by the same
   script; `bench/baseline-final-tree-linux-x86_64.json` is a historical record
   for commit `c4c9f03c94e1cebdd3489ee4344f97a069034d50` and the earlier
   increment 1 measurements are in
   [Historical current-tree baseline](measurement.md#historical-current-tree-baseline)
   and `bench/baseline-current-tree-linux-x86_64.json`. Results are
   measurements under the stated conditions; unmeasured size, speed, or memory
   claims stay hypotheses.
2. **Tool-specific peak RSS and CPU methodology (completed).**
   The two-instrument measurement and its evidence are recorded in
   [Tool-specific peak RSS and tool-only CPU
   methodology](#tool-specific-peak-rss-and-tool-only-cpu-methodology) and
   `bench/tool-overhead-linux-x86_64.json`, produced by
   `bench/tool-overhead-linux-x86_64.py`. Shell-mode tool-only CPU separation
   is recorded in [Shell-mode tool-only CPU separation
   methodology](measurement.md#shell-mode-tool-only-cpu-separation-methodology)
   and `bench/shell-cpu-separation-linux-x86_64.json`, produced by
   `bench/shell-cpu-separation-linux-x86_64.py`.
3. **Code-overhaul candidate (completed).** The remaining item in the
   [Code overhaul](#code-overhaul) list, main-loop decomposition in
   `src/main.f90`, is recorded in the phase 2d record under [Code
   overhaul](#code-overhaul).
4. **Verification and CI cleanup (completed).** Routine `make test` runs
   `test/verify_documentation.py` on both CI platforms to check documentation
   links and anchors, the option list against `--help`, and differential
   report consistency, and the CI `test` job has `timeout-minutes: 30`; see
   [Verification and CI cleanup](#verification-and-ci-cleanup). The differential
   refresh decision and post-merge verification process rule are recorded under
   CI verification and refresh policy in this document. Deferred macOS
   reference parity and permission-denied counter probing remain tracked.

## Build-flag and stripping experiment

The build-flag and stripping experiment ran on branch
`experiment/build-variants-linux-x86_64` from `main` at
`ad96a398f15ace823e789280c4e20b4bbb0078d2`. The run used
`bench/build-variants-linux-x86_64.py` and wrote
`bench/build-variants-linux-x86_64.json` during
2026-12-20T21:11:31Z to 2026-12-20T21:24:29Z (778.77 s). No production
source, `Makefile`, test, CI workflow, `README.md`, other user documentation,
`STATE.md`, `bench/baseline-linux-x86_64.json`,
`bench/differential-linux-x86_64.json`, or historical `bench/` file changed.
The script verified the protected paths and `Makefile` hash against the
baseline source commit and confirmed that the committed baseline and
differential evidence hashes were unchanged after the run. The worktree was
clean at run start and run end; the script removed its temporary directory and
all temporary binaries and differential reports. Adoption of a build
configuration is deferred to a separate bounded PR after review.

The host and toolchain matched the measurement baseline: Solus 4.9, Linux
`7.3.8-378.current` x86_64 with glibc 2.44, AMD Ryzen 9 9950X3D 16-Core
Processor with 32 logical CPUs, GNU Fortran and GCC 15.2.1 20260604, GNU Make
4.4.1, GNU strip (GNU Binutils) 2.47.0, file-5.48, and Python 3.14.11. No
macOS host or macOS reference binary was available. The reference binary
`/tmp/hf-ref-impl/target/release/hyperfine` was re-verified as 1,390,536 bytes,
sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`--version` `hyperfine 2.0.0`, pin
`c5161524980522320c7d3425e714cc0965a869a5`, ELF stripped state, source checkout
commit matching the pin, and `[profile.release]` lines `lto = true`,
`strip = true`, and `codegen-units = 1`.

### Baseline reproduction and variant builds

Baseline reproduction matched the committed facts. `make clean && make build`
produced an unstripped `bin/hyperfart` of 1,848,072 bytes with sha256
`47e934e39ccc1275a37c20b92d3708f2a0b3e98b0e90eb142f4f3736e7c5556c`; a
temporary `strip --strip-all` copy was 1,811,400 bytes with sha256
`4cb5a4271d08eb036ccef5405a308f3d879c40e9fe28844c0ae2f708ca593342`. The full
`make clean && make build && make test` gate exited 0 with no compiler
warnings.

Each variant was built with `make clean && make build FFLAGS='<flags>'` and
gated with `make clean && make build FFLAGS='<flags>' && make test
FFLAGS='<flags>'`. `TEST_FFLAGS` expanded to `<flags> -fcheck=all` in every
gate; for example, the recorded test compile line for `Os` is
`gfortran -std=f2023 -Wall -Wextra -I src -Os -fcheck=all -J build-test/mod -I
build-test/mod -c src/statistics.f90 -o build-test/statistics.o`. Each variant
`--version` printed `hyperfart 0.1.0` with exit 0 in both the unstripped binary
and the separate stripped copy. All four full gates exited 0 and ran the
complete test suite.

| Variant | FFLAGS | Unstripped size | Unstripped sha256 | Separate stripped size | Separate stripped sha256 | Build warnings | Full gate | Viable |
| --- | --- | ---: | --- | ---: | --- | ---: | --- | --- |
| `baseline` | `-std=f2023 -Wall -Wextra -I src` | 1,848,072 | `47e934e39ccc1275a37c20b92d3708f2a0b3e98b0e90eb142f4f3736e7c5556c` | 1,811,400 | `4cb5a4271d08eb036ccef5405a308f3d879c40e9fe28844c0ae2f708ca593342` | 0 | exit 0, warnings 0, tests passed true | true |
| `O2` | `-std=f2023 -Wall -Wextra -I src -O2` | 489,904 | `c7cc6825282096bf85dab038d756473327d61e01a459a7ed619c0e2c14224b96` | 455,624 | `929a46e19ad282d4ac4c5f58125102aaf48bbf59cf66d553fd45bb669f6eb5cf` | 2 | exit 0, warnings 5, tests passed true | false |
| `O3` | `-std=f2023 -Wall -Wextra -I src -O3` | 526,728 | `ebbf520d55b3d14425d89b666f6905e15fe1e6bc891538c6190d3e2c64668ea8` | 492,488 | `f524453739c640fac30ee3163326186c5d8ea254dae7c26a559c83d9df9c2c7e` | 2 | exit 0, warnings 5, tests passed true | false |
| `Os` | `-std=f2023 -Wall -Wextra -I src -Os` | 416,632 | `71e0451275812d219d880d65ec3c8929786ddb7d1431bece7f9d3a6a6e62034f` | 381,896 | `9cd6a2f65e26428d8bab7c3471bbddd66f51d297d4af4cff6d6bd843d5016ee0` | 0 | exit 0, warnings 1, tests passed true | false |

All unstripped variant binaries had `file` state `ELF 64-bit LSB pie
executable, x86-64, version 1 (SYSV), dynamically linked, interpreter
/usr/lib64/ld-linux-x86-64.so.2, BuildID[sha1]=<id>, for GNU/Linux 6.1.0, with
debug_info, not stripped` with BuildIDs `c67fd40a5083d144eeccf0edcba28b0e15c7f639`
(baseline), `b6e5e210eee6d1be36bf179d00f8acf47a098267` (`O2`),
`61c759635fb4fb8a931268687bfb02add84a1640` (`O3`), and
`a58a09bdd5dbab75ca80c6680b5fbfb334710ad8` (`Os`). Each separate stripped copy
preserved its BuildID and had `file` state `stripped`. The warning count column
records production build warnings; the full gate warning counts include test
compilation with `-fcheck=all`.

`O2` and `O3` production builds emitted two `-Wmaybe-uninitialized` warnings
each. In `O2`, the warnings were `src/cli.f90:1543:11` on `.scan_step` and
`src/report.f90:467:59` on `.change_text`; in `O3`, they were
`src/cli.f90:2659:17` on `.scan_step` and `src/report.f90:467:59` on
`.change_text`. Their full gates emitted five warning lines, adding
`src/cli.f90:1711:38` on `output_policies.dim[0].ubound` and a repeat of the
production warning set during the test compile. `Os` production build emitted
no warnings, but its full gate test compile with `-fcheck=all` emitted one
warning: `src/cli.f90:1711:38` `Warning: 'output_policies.dim[0].ubound' may
be used uninitialized [-Wmaybe-uninitialized]`. The spelling above normalizes
the compiler's Unicode quote marks to ASCII; the exact compiler output is
recorded in `bench/build-variants-linux-x86_64.json`. The experiment did not suppress
warnings or alter tests, so `O2`, `O3`, and `Os` are marked non-viable under
the warning-clean gate criterion. All three passed all tests and all three
preserved differential parity (see below).

The optional `O2 -g0` variant was skipped. ELF section totals for the
unstripped binaries were `.debug_*` 1,665 bytes (baseline), 1,659 bytes (`O2`),
1,660 bytes (`O3`), and 1,661 bytes (`Os`), and symbol tables `.symtab` plus
`.strtab` were 34,294 bytes (baseline), 31,920 bytes (`O2`), 31,876 bytes
(`O3`), and 32,370 bytes (`Os`). The recorded materiality threshold was 65,536
bytes of debug sections; the `.debug_*` total is about 1.6 KiB in each binary,
so `-g0` would remove no material debug size. The size differences from
optimization and stripping come from code generation and symbol tables.

### Stripping policy

For the baseline and the leading size candidate `Os`, link-time stripping was
built with `make clean && make build FFLAGS='<flags>'` and then relinking the
production binary with the recorded link line plus `-Wl,-s` appended. The
exact relink commands were:

```sh
gfortran -std=f2023 -Wall -Wextra -I src build/os_linux.o build/statistics.o build/outliers.o build/tokenizer.o build/parameters.o build/environment.o build/shell_syntax.o build/metrics.o build/cli.o build/posix.o build/report.o build/string_builder.o build/export.o build/main.o build/spawn_actions.o -o bin/hyperfart -Wl,-s
gfortran -std=f2023 -Wall -Wextra -I src -Os build/os_linux.o build/statistics.o build/outliers.o build/tokenizer.o build/parameters.o build/environment.o build/shell_syntax.o build/metrics.o build/cli.o build/posix.o build/report.o build/string_builder.o build/export.o build/main.o build/spawn_actions.o -o bin/hyperfart -Wl,-s
```

The production compile and relink were warning-clean for both. The full
`make test FFLAGS='<flags>'` gate ran with the link-time stripped production
binary in `bin/hyperfart`, left the production binary hash unchanged, and
passed all tests. The baseline link-time strip gate had no compiler warnings;
the `Os` link-time strip gate had the same one `test`-compile warning on
`output_policies.dim[0].ubound`.

| Variant | Link-time size | Link-time sha256 | Link-time BuildID | Separate strip size | Separate strip sha256 | Link-time file state | Link gate | Viable |
| --- | ---: | --- | --- | ---: | --- | --- | --- | --- |
| `baseline` | 1,811,400 | `1fdf6e20b77b62c3a6ea851fabe79ad6c089b58597b73262802c1de5f111a443` | `12881697502cc7e5883e5c1449e197d8e5e7681b` | 1,811,400 | `4cb5a4271d08eb036ccef5405a308f3d879c40e9fe28844c0ae2f708ca593342` (BuildID `c67fd40a5083d144eeccf0edcba28b0e15c7f639`) | `ELF 64-bit LSB pie executable, x86-64, version 1 (SYSV), dynamically linked, interpreter /usr/lib64/ld-linux-x86-64.so.2, BuildID[sha1]=12881697502cc7e5883e5c1449e197d8e5e7681b, for GNU/Linux 6.1.0, stripped` | exit 0, link/compile clean true, test warnings 0, tests passed true | true |
| `Os` | 381,896 | `e8fa7977fe286f6b0f5c29d015017e1ccca1c8456091c366878aa6ab1817d5ef` | `d567cf21b784daf1335b6d1d81f4623abca28911` | 381,896 | `9cd6a2f65e26428d8bab7c3471bbddd66f51d297d4af4cff6d6bd843d5016ee0` (BuildID `a58a09bdd5dbab75ca80c6680b5fbfb334710ad8`) | `ELF 64-bit LSB pie executable, x86-64, version 1 (SYSV), dynamically linked, interpreter /usr/lib64/ld-linux-x86-64.so.2, BuildID[sha1]=d567cf21b784daf1335b6d1d81f4623abca28911, for GNU/Linux 6.1.0, stripped` | exit 0, link/compile clean true, test warnings 1, tests passed true | false |

Link-time strip and separate strip produced the same size for both variants:
1,811,400 bytes for baseline and 381,896 bytes for `Os`. The sha256 values
differ because the linker generated a different GNU BuildID for the stripped
link output than for the unstripped link output stripped after linking; the
evidence records both BuildIDs and notes the difference. The `Os` link-time
binary keeps the `Os` warning non-viability, so it is not adoptable as an
optimized configuration.

Passing the strip flag through `FFLAGS` was probed on the baseline with
`make clean && make build FFLAGS='-std=f2023 -Wall -Wextra -I src -Wl,-s'` and
`make test FFLAGS='-std=f2023 -Wall -Wextra -I src -Wl,-s'`. Both commands
exited 0 with no compiler warnings and all tests passed. Because `TEST_FFLAGS`
expands `FFLAGS`, the flag reached every test link: the production binary was
stripped (1,811,400 bytes, sha256
`1fdf6e20b77b62c3a6ea851fabe79ad6c089b58597b73262802c1de5f111a443`) and
`bin/test_statistics` was also stripped (67,912 bytes, sha256
`920fbd4733420fae0a80ea779c95906c6ba608bb843a158e2faaf1fa03aa3430`). The
stripping comparison therefore used the separate relink command so test
binaries remained unstripped.

### Measurement procedure and host conditions

Each measured state ran two complete passes of
`bench/baseline-linux-x86_64.py` sequentially. Each pass used 15 timed
invocations and 2 discarded warmup invocations per workload and tool,
alternating candidate-first on even sample indexes and reference-first on odd
sample indexes, with workloads `--warmup 0 --runs 20 true`,
`--warmup 2 --runs 10 "sleep 0.05"`, and `-S --warmup 0 --runs 20 true`, plus
3 interleaved invocations per tool of
`--warmup 2 --runs 10 --export-csv <temp-file> "sleep 0.05"`. The external
instrument records `time.monotonic_ns()` around `os.posix_spawn` and
`os.wait4`, `ru_utime` and `ru_stime`, and `ru_maxrss * 1024` bytes. All 12
passes exited 0 with no failed or timed-out invocation. Raw per-sample values,
order sequences, warmups, summaries, load averages, and the full instrument
description for each pass are embedded in
`bench/build-variants-linux-x86_64.json`; the committed baseline evidence is
unchanged.

| State | Pass | Host load capture | Readable CPU MHz | Measurement process VmRSS KiB | External RSS floor bytes (all tools/workloads) |
| --- | ---: | --- | ---: | ---: | ---: |
| `baseline_unstripped` | 1 | `1.89 2.14 1.90 2/2757 496101` | 624.194 | 24392 | 26,361,856 |
| `O2_unstripped` | 1 | `1.14 1.94 1.84 1/2759 499964` | 624.194 | 24500 | 25,395,200 |
| `O3_unstripped` | 1 | `1.28 1.90 1.83 3/2781 503827` | 5462.242 | 24500 | 25,841,664 |
| `Os_unstripped` | 1 | `1.78 1.97 1.86 3/2768 507697` | 5399.171 | 24392 | 25,354,240 |
| `baseline_link_stripped` | 1 | `1.51 1.89 1.83 2/2756 511560` | 5478.166 | 24404 | 26,378,240 |
| `Os_link_stripped` | 1 | `1.48 1.85 1.82 2/2753 515423` | 5490.201 | 24492 | 25,817,088 |
| `baseline_unstripped` | 2 | `1.48 1.82 1.81 4/2769 519286` | 5364.978 | 24432 | 26,529,792 |
| `O2_unstripped` | 2 | `2.87 2.11 1.90 2/2760 523149` | 3972.434 | 24428 | 26,066,944 |
| `O3_unstripped` | 2 | `2.51 2.08 1.90 2/2767 527012` | 5479.120 | 24436 | 25,165,824 |
| `Os_unstripped` | 2 | `2.00 2.00 1.88 2/2767 530875` | 5526.113 | 24440 | 25,837,568 |
| `baseline_link_stripped` | 2 | `1.72 1.93 1.86 1/2761 534745` | 624.194 | 24468 | 26,554,368 |
| `Os_link_stripped` | 2 | `1.29 1.81 1.82 1/2745 538608` | 5526.715 | 24412 | 25,919,488 |

The top-level host capture recorded load average `3.43 2.35 1.84 2/2770
205305` and readable frequency 5,436.546 MHz. Pass start load averages ranged
from `1.14 1.94 1.84` to `2.87 2.11 1.90`, and readable frequencies ranged
from 624.194 MHz to 5,526.715 MHz. The host was shared and no CPU governor,
frequency, `perf_event_paranoid`, or cache state was changed.

### Measured wall time

All 15 timed samples per row have `n = 15`; seconds are rounded to six decimal
places here and raw floats are in the evidence JSON. Pass 1 and pass 2 are
separate complete runs.

| State | Workload | Tool | Pass 1 mean | Pass 1 median | Pass 1 sd | Pass 2 mean | Pass 2 median | Pass 2 sd |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline_unstripped` | `direct_true_r20` | candidate | 0.004357 | 0.004353 | 0.000200 | 0.004091 | 0.004079 | 0.000093 |
| `baseline_unstripped` | `direct_true_r20` | reference | 0.004706 | 0.004648 | 0.000133 | 0.004449 | 0.004309 | 0.000264 |
| `baseline_unstripped` | `direct_sleep005_r10` | candidate | 0.611459 | 0.610880 | 0.001694 | 0.610321 | 0.607448 | 0.008008 |
| `baseline_unstripped` | `direct_sleep005_r10` | reference | 0.612244 | 0.612265 | 0.002878 | 0.609546 | 0.607298 | 0.004530 |
| `baseline_unstripped` | `shell_true_r20` | candidate | 0.036969 | 0.036790 | 0.000824 | 0.037662 | 0.037482 | 0.000606 |
| `baseline_unstripped` | `shell_true_r20` | reference | 0.038184 | 0.038259 | 0.000486 | 0.038365 | 0.038320 | 0.000509 |
| `O2_unstripped` | `direct_true_r20` | candidate | 0.004255 | 0.004230 | 0.000165 | 0.003998 | 0.004003 | 0.000143 |
| `O2_unstripped` | `direct_true_r20` | reference | 0.004752 | 0.004726 | 0.000153 | 0.004348 | 0.004305 | 0.000283 |
| `O2_unstripped` | `direct_sleep005_r10` | candidate | 0.611417 | 0.611756 | 0.002124 | 0.607118 | 0.606755 | 0.001389 |
| `O2_unstripped` | `direct_sleep005_r10` | reference | 0.611904 | 0.611494 | 0.004848 | 0.608149 | 0.606929 | 0.002802 |
| `O2_unstripped` | `shell_true_r20` | candidate | 0.037735 | 0.037442 | 0.000904 | 0.037005 | 0.036768 | 0.000733 |
| `O2_unstripped` | `shell_true_r20` | reference | 0.039709 | 0.039336 | 0.001542 | 0.038343 | 0.038110 | 0.001121 |
| `O3_unstripped` | `direct_true_r20` | candidate | 0.004519 | 0.004545 | 0.000290 | 0.004711 | 0.004735 | 0.000145 |
| `O3_unstripped` | `direct_true_r20` | reference | 0.004959 | 0.004984 | 0.000365 | 0.005200 | 0.005192 | 0.000124 |
| `O3_unstripped` | `direct_sleep005_r10` | candidate | 0.609879 | 0.606647 | 0.007468 | 0.608038 | 0.606819 | 0.003431 |
| `O3_unstripped` | `direct_sleep005_r10` | reference | 0.609083 | 0.607250 | 0.004591 | 0.609076 | 0.607391 | 0.004409 |
| `O3_unstripped` | `shell_true_r20` | candidate | 0.037609 | 0.037210 | 0.000875 | 0.038177 | 0.037737 | 0.001311 |
| `O3_unstripped` | `shell_true_r20` | reference | 0.038801 | 0.038079 | 0.001305 | 0.040182 | 0.039399 | 0.001732 |
| `Os_unstripped` | `direct_true_r20` | candidate | 0.004268 | 0.004285 | 0.000328 | 0.003904 | 0.003879 | 0.000117 |
| `Os_unstripped` | `direct_true_r20` | reference | 0.004590 | 0.004443 | 0.000372 | 0.004426 | 0.004320 | 0.000282 |
| `Os_unstripped` | `direct_sleep005_r10` | candidate | 0.607714 | 0.606973 | 0.002662 | 0.607734 | 0.606685 | 0.003102 |
| `Os_unstripped` | `direct_sleep005_r10` | reference | 0.608143 | 0.607651 | 0.001567 | 0.608382 | 0.607151 | 0.003186 |
| `Os_unstripped` | `shell_true_r20` | candidate | 0.036918 | 0.036620 | 0.000556 | 0.037177 | 0.037088 | 0.000680 |
| `Os_unstripped` | `shell_true_r20` | reference | 0.038078 | 0.037715 | 0.000999 | 0.038247 | 0.037903 | 0.001255 |
| `baseline_link_stripped` | `direct_true_r20` | candidate | 0.004048 | 0.004008 | 0.000149 | 0.004241 | 0.004213 | 0.000151 |
| `baseline_link_stripped` | `direct_true_r20` | reference | 0.004302 | 0.004210 | 0.000233 | 0.004710 | 0.004668 | 0.000182 |
| `baseline_link_stripped` | `direct_sleep005_r10` | candidate | 0.607677 | 0.606793 | 0.002486 | 0.613192 | 0.612615 | 0.002720 |
| `baseline_link_stripped` | `direct_sleep005_r10` | reference | 0.607319 | 0.607256 | 0.000432 | 0.612994 | 0.612162 | 0.002827 |
| `baseline_link_stripped` | `shell_true_r20` | candidate | 0.037429 | 0.037238 | 0.000867 | 0.036955 | 0.036683 | 0.001074 |
| `baseline_link_stripped` | `shell_true_r20` | reference | 0.038137 | 0.037981 | 0.000836 | 0.038245 | 0.038207 | 0.000383 |
| `Os_link_stripped` | `direct_true_r20` | candidate | 0.004276 | 0.004143 | 0.000328 | 0.004285 | 0.004263 | 0.000130 |
| `Os_link_stripped` | `direct_true_r20` | reference | 0.004591 | 0.004565 | 0.000304 | 0.004674 | 0.004680 | 0.000105 |
| `Os_link_stripped` | `direct_sleep005_r10` | candidate | 0.608121 | 0.606758 | 0.003750 | 0.612622 | 0.612691 | 0.000758 |
| `Os_link_stripped` | `direct_sleep005_r10` | reference | 0.608868 | 0.607356 | 0.004073 | 0.613915 | 0.613407 | 0.001147 |
| `Os_link_stripped` | `shell_true_r20` | candidate | 0.038009 | 0.038039 | 0.000471 | 0.036716 | 0.036585 | 0.000755 |
| `Os_link_stripped` | `shell_true_r20` | reference | 0.039295 | 0.039264 | 0.000678 | 0.038175 | 0.038245 | 0.000510 |

### Measured CPU time and peak RSS

All rows have `n = 15`; seconds are rounded to six decimal places. Peak RSS was
constant within each pass (`stdev = 0`, `min = max = mean`) for candidate and
reference alike, so the table shows the shared floor. Min and max for CPU and
RSS are in the evidence JSON.

| State | Workload | Pass | User mean (cand / ref) | User sd (cand / ref) | System mean (cand / ref) | System sd (cand / ref) | Peak RSS bytes (cand = ref, sd 0) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline_unstripped` | `direct_true_r20` | 1 | 0.003451 / 0.003914 | 0.000663 / 0.000745 | 0.000947 / 0.000986 | 0.000623 / 0.000720 | 26,361,856 |
| `baseline_unstripped` | `direct_true_r20` | 2 | 0.003400 / 0.003762 | 0.000402 / 0.000586 | 0.000689 / 0.000770 | 0.000426 / 0.000617 | 26,529,792 |
| `baseline_unstripped` | `direct_sleep005_r10` | 1 | 0.004863 / 0.005265 | 0.001436 / 0.001155 | 0.005120 / 0.004823 | 0.001842 / 0.001432 | 26,361,856 |
| `baseline_unstripped` | `direct_sleep005_r10` | 2 | 0.004666 / 0.004936 | 0.001089 / 0.001467 | 0.002714 / 0.002122 | 0.001957 / 0.001076 | 26,529,792 |
| `baseline_unstripped` | `shell_true_r20` | 1 | 0.028035 / 0.028711 | 0.001685 / 0.001710 | 0.008861 / 0.009917 | 0.001748 / 0.001693 | 26,361,856 |
| `baseline_unstripped` | `shell_true_r20` | 2 | 0.027984 / 0.030169 | 0.001599 / 0.001944 | 0.009640 / 0.008428 | 0.001895 / 0.002199 | 26,529,792 |
| `O2_unstripped` | `direct_true_r20` | 1 | 0.003442 / 0.003905 | 0.000539 / 0.000915 | 0.000832 / 0.001021 | 0.000493 / 0.000858 | 25,395,200 |
| `O2_unstripped` | `direct_true_r20` | 2 | 0.003376 / 0.003710 | 0.000456 / 0.000578 | 0.000623 / 0.000720 | 0.000502 / 0.000424 | 26,066,944 |
| `O2_unstripped` | `direct_sleep005_r10` | 1 | 0.005016 / 0.004742 | 0.001707 / 0.001154 | 0.004495 / 0.004906 | 0.002148 / 0.002182 | 25,395,200 |
| `O2_unstripped` | `direct_sleep005_r10` | 2 | 0.004102 / 0.004331 | 0.000896 / 0.000846 | 0.001929 / 0.001956 | 0.000961 / 0.000880 | 26,066,944 |
| `O2_unstripped` | `shell_true_r20` | 1 | 0.028743 / 0.029860 | 0.001947 / 0.002429 | 0.008956 / 0.009876 | 0.002037 / 0.002040 | 25,395,200 |
| `O2_unstripped` | `shell_true_r20` | 2 | 0.028363 / 0.029119 | 0.001209 / 0.001580 | 0.008559 / 0.009448 | 0.001350 / 0.001822 | 26,066,944 |
| `O3_unstripped` | `direct_true_r20` | 1 | 0.003494 / 0.004038 | 0.000550 / 0.000569 | 0.001029 / 0.001035 | 0.000573 / 0.000581 | 25,841,664 |
| `O3_unstripped` | `direct_true_r20` | 2 | 0.003689 / 0.004169 | 0.000560 / 0.000736 | 0.000997 / 0.001127 | 0.000586 / 0.000781 | 25,165,824 |
| `O3_unstripped` | `direct_sleep005_r10` | 1 | 0.004738 / 0.004093 | 0.001683 / 0.000874 | 0.002256 / 0.002778 | 0.002479 / 0.001874 | 25,841,664 |
| `O3_unstripped` | `direct_sleep005_r10` | 2 | 0.004211 / 0.004044 | 0.000818 / 0.001134 | 0.001910 / 0.002761 | 0.000901 / 0.001433 | 25,165,824 |
| `O3_unstripped` | `shell_true_r20` | 1 | 0.028275 / 0.029327 | 0.001886 / 0.002033 | 0.009294 / 0.009575 | 0.001806 / 0.002210 | 25,841,664 |
| `O3_unstripped` | `shell_true_r20` | 2 | 0.028580 / 0.029580 | 0.001776 / 0.001975 | 0.009477 / 0.010823 | 0.001667 / 0.002960 | 25,165,824 |
| `Os_unstripped` | `direct_true_r20` | 1 | 0.003630 / 0.003556 | 0.000421 / 0.000695 | 0.000638 / 0.001115 | 0.000438 / 0.000659 | 25,354,240 |
| `Os_unstripped` | `direct_true_r20` | 2 | 0.003281 / 0.003434 | 0.000438 / 0.000583 | 0.000627 / 0.001085 | 0.000438 / 0.000637 | 25,837,568 |
| `Os_unstripped` | `direct_sleep005_r10` | 1 | 0.004063 / 0.004434 | 0.000806 / 0.000948 | 0.002231 / 0.002691 | 0.001098 / 0.000977 | 25,354,240 |
| `Os_unstripped` | `direct_sleep005_r10` | 2 | 0.004084 / 0.004127 | 0.000805 / 0.001192 | 0.001870 / 0.002385 | 0.000837 / 0.001267 | 25,837,568 |
| `Os_unstripped` | `shell_true_r20` | 1 | 0.028032 / 0.028623 | 0.002275 / 0.001330 | 0.008819 / 0.009628 | 0.002347 / 0.001045 | 25,354,240 |
| `Os_unstripped` | `shell_true_r20` | 2 | 0.027994 / 0.029578 | 0.002022 / 0.002207 | 0.009087 / 0.008905 | 0.001786 / 0.001795 | 25,837,568 |
| `baseline_link_stripped` | `direct_true_r20` | 1 | 0.003426 / 0.003685 | 0.000294 / 0.000637 | 0.000622 / 0.000702 | 0.000261 / 0.000590 | 26,378,240 |
| `baseline_link_stripped` | `direct_true_r20` | 2 | 0.003294 / 0.003453 | 0.000442 / 0.000620 | 0.000980 / 0.001391 | 0.000416 / 0.000639 | 26,554,368 |
| `baseline_link_stripped` | `direct_sleep005_r10` | 1 | 0.003821 / 0.004848 | 0.000980 / 0.000863 | 0.002224 / 0.001796 | 0.000987 / 0.000753 | 26,378,240 |
| `baseline_link_stripped` | `direct_sleep005_r10` | 2 | 0.005066 / 0.004920 | 0.001818 / 0.001469 | 0.005810 / 0.006087 | 0.001867 / 0.001606 | 26,554,368 |
| `baseline_link_stripped` | `shell_true_r20` | 1 | 0.028645 / 0.028508 | 0.001488 / 0.002066 | 0.008726 / 0.009850 | 0.002074 / 0.002001 | 26,378,240 |
| `baseline_link_stripped` | `shell_true_r20` | 2 | 0.027792 / 0.028659 | 0.001904 / 0.002045 | 0.009128 / 0.010022 | 0.001920 / 0.002047 | 26,554,368 |
| `Os_link_stripped` | `direct_true_r20` | 1 | 0.003551 / 0.003468 | 0.000541 / 0.000627 | 0.000725 / 0.001216 | 0.000620 / 0.000777 | 25,817,088 |
| `Os_link_stripped` | `direct_true_r20` | 2 | 0.003400 / 0.003778 | 0.000500 / 0.000716 | 0.000916 / 0.001094 | 0.000521 / 0.000723 | 25,919,488 |
| `Os_link_stripped` | `direct_sleep005_r10` | 1 | 0.004093 / 0.004384 | 0.000748 / 0.000936 | 0.001848 / 0.002360 | 0.000766 / 0.001121 | 25,817,088 |
| `Os_link_stripped` | `direct_sleep005_r10` | 2 | 0.004747 / 0.005518 | 0.001664 / 0.002284 | 0.006112 / 0.006419 | 0.001622 / 0.002457 | 25,919,488 |
| `Os_link_stripped` | `shell_true_r20` | 1 | 0.028674 / 0.030099 | 0.001885 / 0.001945 | 0.009168 / 0.009456 | 0.001783 / 0.002075 | 25,817,088 |
| `Os_link_stripped` | `shell_true_r20` | 2 | 0.027778 / 0.027695 | 0.001877 / 0.001537 | 0.008931 / 0.010974 | 0.001973 / 0.001620 | 25,919,488 |

### Reported CSV observation

Each pass ran 3 interleaved invocations per tool with `--warmup 2 --runs 10
--export-csv <temp-file> "sleep 0.05"` and parsed the single CSV row with the
`csv` module; `time_wall_clock_unit` was `s` and
`memory_peak_resident_unit` was `B`. The table gives the minimum-to-maximum
reported mean across the 3 invocations per tool; individual rows and reported
stdev values are in the evidence JSON.

| State | Pass | Candidate wall mean range (s) | Reference wall mean range (s) | Candidate memory mean range (B) | Reference memory mean range (B) |
| --- | ---: | --- | --- | --- | --- |
| `baseline_unstripped` | 1 | 0.050739 to 0.051484 | 0.050743 to 0.050898 | 4366336.0 to 4370432.0 | 4349132.8 to 4369612.8 |
| `baseline_unstripped` | 2 | 0.050462 to 0.050844 | 0.050479 to 0.050520 | 4368793.6 to 4370841.6 | 4345446.4 to 4369612.8 |
| `O2_unstripped` | 1 | 0.050480 to 0.050878 | 0.050464 to 0.050491 | 4357734.4 to 4370432.0 | 4369612.8 to 4371251.2 |
| `O2_unstripped` | 2 | 0.050489 to 0.051530 | 0.050482 to 0.050523 | 4352819.2 to 4370841.6 | 4368384.0 to 4369612.8 |
| `O3_unstripped` | 1 | 0.050428 to 0.050890 | 0.050528 to 0.050532 | 4353228.8 to 4369612.8 | 4345036.8 to 4370841.6 |
| `O3_unstripped` | 2 | 0.050517 to 0.051338 | 0.050492 to 0.050528 | 4366745.6 to 4371660.8 | 4349542.4 to 4369612.8 |
| `Os_unstripped` | 1 | 0.050487 to 0.051042 | 0.050498 to 0.050552 | 4347904.0 to 4370022.4 | 4350361.6 to 4368384.0 |
| `Os_unstripped` | 2 | 0.050517 to 0.050958 | 0.050518 to 0.050868 | 4347494.4 to 4369612.8 | 4349542.4 to 4369612.8 |
| `baseline_link_stripped` | 1 | 0.050513 to 0.050845 | 0.050490 to 0.050577 | 4347084.8 to 4370022.4 | 4356915.2 to 4370022.4 |
| `baseline_link_stripped` | 2 | 0.051055 to 0.052672 | 0.050980 to 0.051031 | 4340531.2 to 4370841.6 | 4330700.8 to 4369203.2 |
| `Os_link_stripped` | 1 | 0.050496 to 0.051262 | 0.050459 to 0.050702 | 4367974.4 to 4370432.0 | 4365516.8 to 4370841.6 |
| `Os_link_stripped` | 2 | 0.050833 to 0.051421 | 0.050907 to 0.050986 | 4338892.8 to 4371251.2 | 4356096.0 to 4370432.0 |

### Repeatability and measured comparisons

The two passes do not establish a wall-time or CPU-time improvement for any
optimized variant or strip state. For example, `baseline_unstripped`
`direct_true_r20` candidate wall mean moved from 0.004357 s in pass 1 to
0.004091 s in pass 2 (median 0.004353 s to 0.004079 s), while `Os_unstripped`
moved from 0.004268 s to 0.003904 s and the reference moved from 0.004590 s to
0.004426 s in those same states. `baseline_unstripped` `shell_true_r20`
candidate wall mean moved from 0.036969 s to 0.037662 s, and
`baseline_link_stripped` `direct_sleep005_r10` candidate wall mean moved from
0.607677 s to 0.613192 s; the reference mean for that row moved from 0.607319 s
to 0.612994 s. The candidate and reference wall-time shifts between passes for
the optimized variants ranged from about 0.00002 s to 0.0043 s, which is on the
same scale as the differences between adjacent rows and as the recorded sample
standard deviations (0.0001 s to 0.0080 s), and the host load average changed
between passes. CPU means and sample standard
deviations also overlap across passes, and `wait4` CPU includes reaped child
CPU. Some optimized states show lower means on individual rows, such as
`Os_unstripped` `direct_true_r20` candidate means of 0.004268 s and 0.003904 s
against 0.004357 s and 0.004091 s for `baseline_unstripped`, but the pass shifts,
sample dispersion (0.0001 s to 0.0080 s), and shared host conditions do not
separate those differences from noise; no optimized or stripped state shows a
wall, user-CPU, system-CPU, or peak-RSS improvement over baseline that holds
across both passes and all three workloads with separation beyond recorded
dispersion. Peak RSS was identical for
candidate and reference in every row at the shared inherited-parent floor
(25,165,824 bytes to 26,554,368 bytes), so the external RSS measurement cannot
resolve tool differences; the tools' own CSV memory means clustered between
4,330,700.8 B and 4,371,660.8 B across all rows.

The deterministic size results are separate from those time and RSS results.
Separate stripping reduced the baseline from 1,848,072 to 1,811,400 bytes
(36,672 bytes, 1.98%); applying optimization reduced the unstripped binary to
489,904 bytes (`O2`), 526,728 bytes (`O3`), and 416,632 bytes (`Os`), and the
corresponding separate stripped sizes were 455,624, 492,488, and 381,896 bytes.
The size ordering `Os < O2 < O3` held in both unstripped and separate stripped
states. Relative to the stripped reference of 1,390,536 bytes, the matched
stripped states are `Os` 381,896 bytes (1,008,640 bytes smaller), baseline
link-stripped 1,811,400 bytes (420,864 bytes larger), `O2` separate-stripped
455,624 bytes (934,912 bytes smaller), and `O3` separate-stripped 492,488 bytes
(898,048 bytes smaller). The unstripped baseline and unstripped optimized
binaries are in a different stripping state from the stripped reference, so
their sizes are not compared as a matched stripping-state claim. These are
measurements for the listed binaries, flags, commands, host, and toolchain.

`Os` is the leading size candidate among the optimized variants, and its
time behavior was measured in both unstripped and link-stripped states. Its
wall and CPU results are not consistently better than `O2` or `O3` across both
passes: for example, `direct_true_r20` candidate wall means for `O2` were
0.004255 s and 0.003998 s, for `O3` 0.004519 s and 0.004711 s, and for `Os`
0.004268 s and 0.003904 s; `direct_sleep005_r10` candidate wall means ranged
0.6068 s to 0.6127 s across all three variants and passes. The non-viability
of `Os` comes from the test-compile warning under `-fcheck=all`, and the
non-viability of `O2` and `O3` comes from production-build warnings as well.

The baseline link-time stripped binary and the separate stripped copy have the
same size and different hashes because of the BuildID difference recorded
above. Link-time stripping avoids a separate post-link tool step and keeps the
Makefile change to the production link line; separate stripping leaves the link
line unchanged and adds a strip step that produces the same size. Both strip
the symbol tables (34,294 bytes for baseline; 32,370 bytes for `Os`) and the
`.debug_*` sections (about 1.6 KiB in every unstripped variant).

Instrument limits apply to every table in this section. The external `wait4`
peak RSS includes pages inherited from the Python measurement process, and the
observed floor was 25.2 MB to 26.6 MB, so tool-specific peak RSS differences
below that floor are not resolved. `wait4` CPU totals include benchmark-child
CPU reaped by the tool, so tool-only CPU is not separated, especially in shell
mode. Wall time includes Python spawn and wait overhead and tool startup, so
differences near that overhead are not resolved. The measurement reads no
hardware counters or instruction counts. The host was shared, load average and
readable CPU frequency varied, and no governor or cache state was changed.
Page cache was warm after the discarded warmups. No macOS host or reference
was available, and small workloads such as `true` approach process and
scheduler resolution. Two passes reduce the risk of a single-pass claim but do
not establish a general size, speed, or memory property.

### Differential parity for measured binaries

Each differential run used `test/differential_hyperfine.py` with the reference
binary, the candidate binary, a temporary report path, and the recorded
provenance flags `--reference-commit
c5161524980522320c7d3425e714cc0965a869a5`, `--reference-build-command "cargo
+1.99.1 build --release --locked"`, and `--reference-toolchain "rustc 1.99.1
(58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"`. Each run
executed 307 probes with 2 repeats per probe, exited 0, and wrote a temporary
report that was hashed and then removed. Against the committed
`bench/differential-linux-x86_64.json` (307 probes, 220 match, 83 diverge, 4
unavailable, 0 nondeterministic), every run had the same summary counts, zero
per-probe status differences, and zero nondeterministic probes.

| Candidate | Candidate size | Candidate sha256 | Probes | Match | Diverge | Unavailable | Nondeterministic | Status differences | Report sha256 |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `O2` unstripped | 489,904 | `c7cc6825282096bf85dab038d756473327d61e01a459a7ed619c0e2c14224b96` | 307 | 220 | 83 | 4 | 0 | 0 | `658d8f4386a98821bca109dc7d794f52d307c965353d9e1e04487c3e7e0ab629` |
| `O3` unstripped | 526,728 | `ebbf520d55b3d14425d89b666f6905e15fe1e6bc891538c6190d3e2c64668ea8` | 307 | 220 | 83 | 4 | 0 | 0 | `3fff22839b07b0d665025f330e3a9d5a6121bebd8afe9a290e4cd4ca217d9b9c` |
| `Os` unstripped | 416,632 | `71e0451275812d219d880d65ec3c8929786ddb7d1431bece7f9d3a6a6e62034f` | 307 | 220 | 83 | 4 | 0 | 0 | `cd9d31cdafe867dc8f2f3932dc3902282c8c1667cf55448d62dd7f7e637da238` |
| `baseline` link_stripped | 1,811,400 | `1fdf6e20b77b62c3a6ea851fabe79ad6c089b58597b73262802c1de5f111a443` | 307 | 220 | 83 | 4 | 0 | 0 | `ea6143859122c33fd637d664f5fe2435d268b0101a1797b7cee77c2cb8441ead` |
| `Os` link_stripped | 381,896 | `e8fa7977fe286f6b0f5c29d015017e1ccca1c8456091c366878aa6ab1817d5ef` | 307 | 220 | 83 | 4 | 0 | 0 | `57f9e059f6e188a6b5793286d09e84ae6e2a966a1dab0348390bcfd6e1ae7b10` |

Optimization flags and stripping did not change any probe status or introduce
nondeterminism in these runs. Parity is preserved for all five measured
binaries; the warning failures, not parity, mark `O2`, `O3`, and `Os`
non-viable.

### Recommendation

Keep the current production flags `FFLAGS = -std=f2023 -Wall -Wextra -I src`
in this PR. Do not adopt `-O2`, `-O3`, or `-Os` now: each optimized variant
fails the warning-clean gate criterion (`O2` and `O3` during production
compilation; `Os` during test compilation with `-fcheck=all`), even though all
tests passed and differential parity held. Recorded tracked next step: resolve
the `-Wmaybe-uninitialized` warnings in `src/cli.f90` and `src/report.f90` in a
separate source change, then rerun this experiment before considering an
optimization flag. The optimized variants have large measured size reductions
(489,904 to 526,728 bytes unstripped and 381,896 to 492,488 bytes stripped
against 1,848,072 and 1,811,400 bytes for baseline), so the size question is
worth revisiting after the warnings are fixed; no measured wall, CPU, or peak
RSS advantage is established by these two passes.

Recommend adopting link-time stripping of the current baseline binary in a
separate bounded PR after review. The baseline link-time stripped binary
preserves warning-clean build and full test gate, passed all 307 differential
probes with the same 220/83/4/0 split and zero status differences, and reduces
the production binary from 1,848,072 to 1,811,400 bytes (36,672 bytes, 1.98%)
as a deterministic, repeated measurement. It removes the ~34 KiB symbol tables and the ~1.6 KiB `.debug_*` sections and
has no resolved wall/CPU/peak-RSS difference from baseline unstripped. The proposed bounded `Makefile` change for
that separate PR is to append `-Wl,-s` to the production link recipe
`$(FC) $(FFLAGS) $(APP_OBJS) $(PLATFORM_LDFLAGS) -o $@`, or to pass the same
link-only flag through a dedicated link variable used in that recipe, so the
test link recipes remain unchanged and test binaries stay unstripped; then run
`make clean && make build && make test` and the full differential harness. This
PR does not make that `Makefile` change. Separate stripping reaches the same
size but produces a different BuildID and adds a post-link step; link-time
stripping is the single-command alternative recorded by the experiment. The
stripped baseline remains 420,864 bytes larger than the stripped reference
binary, so this recommendation records a measured size reduction and does not
claim reference size parity or runtime improvement. The script's final
`make clean && make build && make test` on the unmodified production
configuration exited 0 with no compiler warnings.


### Warning resolution for optimized builds

This subsection records a source increment after the PR #17 build-variant
measurements. It resolves the `-Wmaybe-uninitialized` warnings without changing
CLI behavior, diagnostics, report or export bytes, tests, `Makefile`, or
compiler warning flags. The PR #17 tables above remain the record of that run.
All commands below ran with GNU Fortran (Solus) 15.2.1 20260604 on the same
Solus 4.9 Linux x86_64 host. Compiler blocks are quoted verbatim, including the
compiler's Unicode quotation marks around symbol names.

#### Root causes and changes

- `.scan_step` in `src/cli.f90`: `scan_step` is a deferred-length allocatable
  character local. It is assigned only at the `--parameter-step-size`
  assignment sites, at the same point `step_set` becomes `.true.`, and every
  read is guarded by `if (step_set)`. `step_set` starts `.false.`, conflict
  validation returns before range generation, and the `--parameter-scan`
  conflict path stops parsing, so no reachable path reads `scan_step` before
  assignment. The warning is a compiler analysis false positive across the
  parse loop and `step_set` guard. The fix adds `scan_step = ''` with the other
  scan locals in `parse_cli`; the initialization has no observable effect
  because no path uses the empty value. Production `O2` reported the warning at
  `src/cli.f90:1543:11` and production `O3` at `src/cli.f90:2659:17`, with the
  declaration note at `src/cli.f90:1752:29` in both cases.
- `.change_text` in `src/report.f90`: `change_text` is a deferred-length
  allocatable character local in `render_report`. It is assigned at the
  comparison branch for each printed metric row and read in the styling loop
  only under `if (comparison)`; the header row exits the change and factor
  columns through `if (row_index == 0 .and. is_change) exit` before the styling
  assignment. Every reachable read follows assignment, and the warning at the
  deferred-length allocatable assignment is a compiler analysis false positive.
  The fix initializes `change_text = ''` next to `err_message = ''`. Every
  reachable use overwrites this value before reading it, so row contents,
  spacing, color placement, and output bytes are unchanged. Both `O2` and `O3`
  reported the warning at `src/report.f90:467:59` with the declaration note at
  `src/report.f90:555:32`.
- `output_policies.dim[0].ubound` in `src/cli.f90`: `output_policies` was
  allocated inside `if (output_count > 0)` before option validation, and used
  inside a later `else if (output_count > 0)` block. Every path to the use had
  `output_count > 0` and passed the allocation, but the `-fcheck=all` bounds
  check did not prove that the descriptor was allocated and warned at
  `src/cli.f90:1711:38`, with the declaration note at `src/cli.f90:339:43`.
  The fix moves `allocate(output_policies(output_count))` out of the `if` so it
  executes unconditionally before the loop that parses each `--output` policy.
  `allocate(output_policies(0))` is valid Fortran when `--output` is absent, and
  the following loop runs zero iterations; repeated or single `--output`
  handling is unchanged. The warning appeared only during test compilation with
  `-fcheck=all` for `O2`, `O3`, and `Os`, never in `Os` production compilation.

Before the fixes, the exact production warning blocks were:

`O2` production build:

```
src/cli.f90:1543:11:

 1543 |        if (step_set) then
      |           ^
Warning: ‘.scan_step’ may be used uninitialized [-Wmaybe-uninitialized]
src/cli.f90:1752:29:

 1752 |     end function integer_text
      |                             ^
note: ‘.scan_step’ was declared here
src/report.f90:467:59:

  467 |                 change_text = rows(r)%cells(ncols - 1)%text
      |                                                           ^
Warning: ‘.change_text’ may be used uninitialized [-Wmaybe-uninitialized]
src/report.f90:555:32:

  555 |   end subroutine report_unit_for
      |                                ^
note: ‘.change_text’ was declared here
```

`O3` production build:

```
src/cli.f90:2659:17:

 2659 |     n = len(text)
      |                 ^
Warning: ‘.scan_step’ may be used uninitialized [-Wmaybe-uninitialized]
src/cli.f90:1752:29:

 1752 |     end function integer_text
      |                             ^
note: ‘.scan_step’ was declared here
src/report.f90:467:59:

  467 |                 change_text = rows(r)%cells(ncols - 1)%text
      |                                                           ^
Warning: ‘.change_text’ may be used uninitialized [-Wmaybe-uninitialized]
src/report.f90:555:32:

  555 |   end subroutine report_unit_for
      |                                ^
note: ‘.change_text’ was declared here
```

The only other warning block, emitted by the `-fcheck=all` test compilation in
`O2`, `O3`, and `Os` full gates (and repeated with `.scan_step` and
`.change_text` in the `O2` and `O3` test compilation), was:

```
src/cli.f90:1711:38:

 1711 |           expanded(i)%output_policy = output_policies(policy_index)%kind
      |                                      ^
Warning: ‘output_policies.dim[0].ubound’ may be used uninitialized [-Wmaybe-uninitialized]
src/cli.f90:339:43:

  339 |     type(output_policy_t), allocatable :: output_policies(:)
      |                                           ^~~~~~~~~~~~~~~~~~
note: ‘output_policies.dim[0].ubound’ was declared here
```

Before-fix warning counts matched the PR #17 evidence: default production build
0 and full gate 0; `O2` production build 2 and full gate 5; `O3` production
build 2 and full gate 5; `Os` production build 0 and full gate 1. In the
`O2` and `O3` full gates the test compile emitted `.scan_step` at
`src/cli.f90:1543:11`, `output_policies.dim[0].ubound` at
`src/cli.f90:1711:38`, and `.change_text` at `src/report.f90:467:59`; the
`O3` test compile used the `1543:11` `.scan_step` site rather than the `2659:17`
production site.

After the fixes, all four production builds and all four full gates emitted
zero compiler warnings or errors; the compiler diagnostic output was empty.
The changes are `scan_step = ''` at `src/cli.f90:452`, unconditional
`allocate(output_policies(output_count))` at `src/cli.f90:1373` replacing the
guarded block at original lines 1372-1378, and `change_text = ''` at
`src/report.f90:280`. No warning suppression flags were added. The four
configurations were:

- default: `-std=f2023 -Wall -Wextra -I src`
- `O2`: `-std=f2023 -Wall -Wextra -I src -O2`
- `O3`: `-std=f2023 -Wall -Wextra -I src -O3`
- `Os`: `-std=f2023 -Wall -Wextra -I src -Os`

Each configuration ran both `make clean && make build FFLAGS='<flags>'` and
`make clean && make build FFLAGS='<flags>' && make test FFLAGS='<flags>'`;
all exited 0, all tests passed, and `TEST_FFLAGS` expanded to
`<flags> -fcheck=all` as shown by the test compile lines. The normal default
`make clean && make build && make test` gate also exited 0 with zero warnings
and all tests passing.

| Variant | FFLAGS | Post-fix unstripped size | Post-fix unstripped sha256 | Post-fix stripped size | Post-fix stripped sha256 | Production build warnings | Full gate warnings | Gate exit |
| --- | --- | ---: | --- | ---: | --- | ---: | ---: | ---: |
| `default` | `-std=f2023 -Wall -Wextra -I src` | 1,848,072 | `b490cfad8b74e970deb62d72932775c8cd0af0451a7dce38750c3250ee83d74f` | 1,811,400 | `4cc49855c835ad9ce51cc359725a345b031c5cf3a0088b99adb8bd11b794563f` | 0 | 0 | 0 |
| `O2` | `-std=f2023 -Wall -Wextra -I src -O2` | 489,904 | `97ff90b20646da27ca6d6380d2b605912118fb1c7f4584dcde8dac14c079c306` | 455,624 | `0b0e3cdf19977698898f2d703366e8fc328ee44da81ca0026c5fec59165d65a8` | 0 | 0 | 0 |
| `O3` | `-std=f2023 -Wall -Wextra -I src -O3` | 526,728 | `189c63a4ab23ed02abe7561db7cd783a6c37b30ec19892e8a1dbbf87e3146917` | 492,488 | `2525c59e81d1ee1e7da6952fcf418639dc5b5c58fed88aed1ad7490ffe4d3718` | 0 | 0 | 0 |
| `Os` | `-std=f2023 -Wall -Wextra -I src -Os` | 416,640 | `4e2a1264362b4d1d34b95faae6381bea67c986d80eaec3f3a50f61f9addcda8e` | 381,896 | `ce24e09701f671faa6a87898ac39d7f9184c4748b38ac62727b5258760ec8868` | 0 | 0 | 0 |

The stripped entries use a temporary `strip --strip-all` copy of each unstripped
binary. The source changes altered all binary hashes relative to PR #17. The
default, `O2`, and `O3` unstripped and stripped sizes did not change; the `Os`
unstripped size increased by 8 bytes from 416,632 to 416,640 and its stripped
size stayed 381,896 bytes.

#### Differential verification

Each differential run used `test/differential_hyperfine.py` with the same
reference binary, provenance flags, 307 probes, 2 repeats per probe, and the
committed report comparison as the PR #17 procedure. All four runs exited 0,
reported 220 match, 83 diverge, 4 unavailable, and 0 nondeterministic, and had
zero per-probe status differences from `bench/differential-linux-x86_64.json`.
The temporary reports were hashed and removed. The committed differential,
build-variant, and baseline evidence files remained unchanged at sha256
`08624d52d47b130c587fc09d11f2c3f32a1f4d934baa65949e142376d4b2ea9a`,
`51fde479c39c83c47bd3121be97a02fa52fddd49b4decf0546c26dee5dd4a8cf`, and
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`.

| Candidate | Size | Sha256 | Probes | Match | Diverge | Unavailable | Nondeterministic | Status differences | Temporary report sha256 |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `default` | 1,848,072 | `b490cfad8b74e970deb62d72932775c8cd0af0451a7dce38750c3250ee83d74f` | 307 | 220 | 83 | 4 | 0 | 0 | `838325a70d20acb09f0c36cfec8ab1884ac94e88251248f0822a6742e72bc8f8` |
| `O2` | 489,904 | `97ff90b20646da27ca6d6380d2b605912118fb1c7f4584dcde8dac14c079c306` | 307 | 220 | 83 | 4 | 0 | 0 | `93cd0dde9cea6ad17506e3cf6965eae0d4f21a7d54ebd98abd9da5b9c9cb934f` |
| `O3` | 526,728 | `189c63a4ab23ed02abe7561db7cd783a6c37b30ec19892e8a1dbbf87e3146917` | 307 | 220 | 83 | 4 | 0 | 0 | `c6fe1897394d2283385a52875e289bfb5a90e390d2c095b03676df4279a7eeb0` |
| `Os` | 416,640 | `4e2a1264362b4d1d34b95faae6381bea67c986d80eaec3f3a50f61f9addcda8e` | 307 | 220 | 83 | 4 | 0 | 0 | `ba197eadc432e9e58792698543a94f7a326d02724a219e90e024d3e334872149` |

#### Updated experiment status and next steps

`O2`, `O3`, and `Os` are now warning-clean in both production compilation and
full `-fcheck=all` test gates and preserve differential parity, so optimization
flags may be considered for adoption in a later bounded PR. The next bounded
adoption order is to re-measure size, wall time, CPU time, and RSS for these
warning-fixed variants and compare them with the baseline using the existing
experiment procedure, then adopt a named configuration only if it is
warning-clean, parity-preserving, and defensibly better on the recorded
measurements. This increment does not adopt optimization flags or stripping in
`Makefile`, and its tests and differential runs do not establish a runtime
superiority claim.

`bench/build-variants-linux-x86_64.py` hardcodes the baseline source commit
`ad96a398f15ace823e789280c4e20b4bbb0078d2`, the pre-fix baseline binary
hashes (`47e934e39ccc1275a37c20b92d3708f2a0b3e98b0e90eb142f4f3736e7c5556c`
unstripped and `4cb5a4271d08eb036ccef5405a308f3d879c40e9fe28844c0ae2f708ca593342`
stripped), and protected-path diff expectations including `src`. After this
source change the protected diff is non-empty and the baseline hashes differ,
so the adoption PR must update that baseline configuration or start a fresh
experiment run before using the script. The committed
`bench/differential-linux-x86_64.json` still describes the pre-fix default
binary with sha256
`47e934e39ccc1275a37c20b92d3708f2a0b3e98b0e90eb142f4f3736e7c5556c`; if the
production binary changes in the adoption PR, that PR should regenerate the
report with `test/differential_hyperfine.py` and keep the expected
220/83/4/0 status split.

Remaining limits are the same as recorded for the experiment: macOS is not
measured, the Linux host measurement conditions and two-pass dispersion limits
apply, and no wall-time, CPU-time, or peak-RSS superiority claim is made.


## Adopted optimized production build

The adoption increment ran on branch `adopt/optimized-production-build` from
`main` at `067bd36ea4903b8cf5422f1f48f25d69186c1baf`. The changed files are
`Makefile`, `bench/differential-linux-x86_64.json`,
`bench/adopted-build-linux-x86_64.py`,
`bench/adopted-build-linux-x86_64.json`, and this plan. Production source,
tests, CI workflow, `STATE.md`, `README.md`, other user-facing docs, and
historical `bench/` evidence files did not change.
`bench/baseline-linux-x86_64.py` and `bench/baseline-linux-x86_64.json` remain
at their previous content (`bench/baseline-linux-x86_64.json` sha256
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`), and
`bench/build-variants-linux-x86_64.py` and
`bench/build-variants-linux-x86_64.json` remain intact
(`bench/build-variants-linux-x86_64.json` sha256
`51fde479c39c83c47bd3121be97a02fa52fddd49b4decf0546c26dee5dd4a8cf`). The
committed differential report was regenerated by script execution against the
adopted production binary as recorded below.

### Makefile adoption

The production compile flags add `-Os` to the shared Fortran flags, and the
production link recipe adds a dedicated `PRODUCTION_LDFLAGS` variable set to
`-Wl,-s` on Linux and macOS. `TEST_FFLAGS` keeps `$(FFLAGS) -fcheck=all`, and
the test link recipes do not use `PRODUCTION_LDFLAGS`, so test binaries stay
unstripped. `PLATFORM_LDFLAGS`, test recipes, test flags, and target
dependencies are unchanged.

```diff
@@ -1,5 +1,5 @@
 FC = gfortran
-FFLAGS = -std=f2023 -Wall -Wextra -I src
+FFLAGS = -std=f2023 -Wall -Wextra -I src -Os
 TEST_FFLAGS = $(FFLAGS) -fcheck=all
@@ -16,6 +16,7 @@ ifeq ($(HOST_OS),Linux)
   endif
   OS_SRC = src/os_linux.f90
   PLATFORM_LDFLAGS =
+  PRODUCTION_LDFLAGS = -Wl,-s
 else ifeq ($(HOST_OS),Darwin)
@@ -26,6 +27,7 @@ else ifeq ($(HOST_OS),Darwin)
   endif
   OS_SRC = src/os_darwin.f90
   PLATFORM_LDFLAGS = -lproc
+  PRODUCTION_LDFLAGS = -Wl,-s
 else
@@ -125,7 +127,7 @@ $(BUILD_DIR)/main.o: src/main.f90 $(BUILD_DIR)/$(OS_OBJECT) $(LIB_OBJS)
 
 $(BIN_DIR)/hyperfart: $(APP_OBJS)
 	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
-	$(FC) $(FFLAGS) $(APP_OBJS) $(PLATFORM_LDFLAGS) -o $@
+	$(FC) $(FFLAGS) $(APP_OBJS) $(PLATFORM_LDFLAGS) $(PRODUCTION_LDFLAGS) -o $@
```

The production link command on Linux is
`gfortran -std=f2023 -Wall -Wextra -I src -Os <objects> -Wl,-s -o bin/hyperfart`
(compiled object list preserved). On macOS CI the recorded link command was
`gfortran -std=f2023 -Wall -Wextra -I src -Os <objects> -lproc -Wl,-s -o
bin/hyperfart`; the linker accepted the flag and the job passed.

### Build and gate verification

The Linux host is Solus 4.9 with `Linux 7.3.8-378.current x86_64`, glibc 2.44,
AMD Ryzen 9 9950X3D 16-Core Processor with 32 logical CPUs, 195,455,324 kB
`MemTotal`, and `perf_event_paranoid = 2`. Toolchain versions are GNU Fortran
(Solus) 15.2.1 20260604, gcc (Solus) 15.2.1 20260604, GNU Make 4.4.1, GNU strip
(GNU Binutils) 2.47.0, file-5.48, and Python 3.14.11. The reference binary was
re-verified at `/tmp/hf-ref-impl/target/release/hyperfine`: 1,390,536 bytes,
sha256 `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`--version` `hyperfine 2.0.0`, stripped ELF, source commit
`c5161524980522320c7d3425e714cc0965a869a5` matching the pin, built with
`cargo +1.99.1 build --release --locked` and `rustc 1.99.1 (58cf8f9c3
2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)`.

`make clean && make build` exited 0 with zero compiler warnings on the adopted
configuration and produced a stripped `bin/hyperfart` of 381,896 bytes, sha256
`d3c3a2e28bc18a318c8297a1283537ab73cdee2ff2dc949091b5ead3dd7f351c`, BuildID
`0cb0662b61d8d2c97615c2a68c3c9b8daad85fe9`, `file` state `stripped`, and
`--version` `hyperfart 0.1.0`. `make clean && make build && make test` exited 0
with zero compiler warnings or errors, all tests passed, and test compilation
used lines such as `gfortran -std=f2023 -Wall -Wextra -I src -Os -fcheck=all -J
build-test/mod -I build-test/mod -c src/statistics.f90 -o
build-test/statistics.o`. All ten test binaries were `not stripped`; for
example `bin/test_statistics` was 46,632 bytes with `with debug_info, not
stripped`. Running `make build` after the gate printed `make: Nothing to be done
for 'build'.` and left the production and test binary hashes unchanged.

All state builds and gates are recorded in
`bench/adopted-build-linux-x86_64.json`. Each state was built with `make clean
&& make build FFLAGS='<flags>'` (or plain `make clean && make build` for the
adopted `Os` state) and gated with `make clean && make build FFLAGS='<flags>'
&& make test FFLAGS='<flags>'`. All recorded builds and gates exited 0 with
zero compiler diagnostics, and test compilation carried `<flags> -fcheck=all`.

| State | Effective FFLAGS | Link-stripped size | Link-stripped sha256 | Equivalent unstripped size | Equivalent unstripped sha256 | Build warnings | Gate exit | Gate warnings | Test binaries unstripped |
| --- | --- | ---: | --- | ---: | --- | ---: | ---: | ---: | --- |
| `default` | `-std=f2023 -Wall -Wextra -I src` | 1,811,400 | `99e8717b6a4726eb2ae17ea3eb0ec4b738bf6fde2c6ba67d07b2b37951cc4393` | 1,848,072 | `b490cfad8b74e970deb62d72932775c8cd0af0451a7dce38750c3250ee83d74f` | 0 | 0 | 0 | true |
| `O2` | `-std=f2023 -Wall -Wextra -I src -O2` | 455,624 | `71ced6bfdbd00cabf4fe7bd23d1d7558247986e595a31fc6b8963a99311b7c9b` | 489,904 | `97ff90b20646da27ca6d6380d2b605912118fb1c7f4584dcde8dac14c079c306` | 0 | 0 | 0 | true |
| `Os` (adopted) | `-std=f2023 -Wall -Wextra -I src -Os` | 381,896 | `d3c3a2e28bc18a318c8297a1283537ab73cdee2ff2dc949091b5ead3dd7f351c` | 416,640 | `4e2a1264362b4d1d34b95faae6381bea67c986d80eaec3f3a50f61f9addcda8e` | 0 | 0 | 0 | true |

An additional `O3` gate at the adopted Makefile
(`FFLAGS='-std=f2023 -Wall -Wextra -I src -O3'`) exited 0 with zero compiler
warnings, used `-O3 -fcheck=all` test compilation, produced a stripped
492,488-byte `bin/hyperfart` with sha256
`5f27a6f61f05dfd3f93f08dbc52df41a529f2574724ccaf00ac2e575b8a71bc9` and an
unstripped `bin/test_statistics`, and was not included in the timing
measurements. The equivalent unstripped binaries were built with
`PRODUCTION_LDFLAGS=` cleared to record their sizes and hashes; they are not
the adopted production artifacts. The link-stripped `Os` sha256 differs from
the separate-strip `Os` sha256
`ce24e09701f671faa6a87898ac39d7f9184c4748b38ac62727b5258760ec8868` recorded
under [Warning resolution for optimized builds](#warning-resolution-for-optimized-builds)
because link-time stripping produces a different GNU BuildID, matching the
behavior recorded in the earlier experiment.

Both PR #19 CI runs at implementation commit `e33ccf3` passed: push run
`50685897575` and pull_request run `50685905704` completed with success for
`ubuntu-latest` and `macos-26`. The `macos-26` job log recorded the link command
with `-lproc -Wl,-s`, no compiler warnings or errors, and passing tests. No
local macOS host was available, so the macOS stripped `file` state was not
inspected directly; macOS behavior is observed through CI only.

### Measurements

Script `bench/adopted-build-linux-x86_64.py` builds and gates each named state,
then invokes `bench/baseline-linux-x86_64.py` for two complete measurement
passes. The baseline procedure is unchanged: 15 timed invocations and 2
discarded warmups per workload and tool, alternating candidate-first on even
sample indexes and reference-first on odd sample indexes, workloads `--warmup
0 --runs 20 true`, `--warmup 2 --runs 10 "sleep 0.05"`, and `-S --warmup 0
--runs 20 true`, plus 3 interleaved invocations per tool of `--warmup 2 --runs
10 --export-csv <temp-file> "sleep 0.05"`. The external instrument records
`time.monotonic_ns()` around `os.posix_spawn` and `os.wait4`, `ru_utime` and
`ru_stime`, and `ru_maxrss * 1024` bytes. All 6 passes exited 0 with no failed
or timed-out invocation. All measured production binaries in the three states
were link-stripped, matching the stripped reference state. Raw per-sample
values, order sequences, warmups, summaries, load averages, frequency, and the
full instrument description are in `bench/adopted-build-linux-x86_64.json`.

Top-level host capture recorded load average `1.13 0.70 0.70 3/2752 132610`,
readable CPU frequency 5,497.483 MHz, `VmRSS` 24,428 KiB in the wrapper process,
and the same toolchain and reference provenance as above. Per-pass conditions:

| State | Pass | Host load capture at pass start | Readable CPU MHz | Measurement process VmRSS KiB | External RSS floor bytes (all tools/workloads) |
| --- | ---: | --- | ---: | ---: | ---: |
| `O2` | 1 | `3.07 1.32 0.92 2/2761 171083` | 5506.511 | 24440 | 24,940,544 |
| `O2` | 2 | `2.58 1.34 0.94 2/2751 174946` | 5459.034 | 24404 | 25,300,992 |
| `Os` | 1 | `1.66 1.38 0.99 1/2753 222167` | 624.194 | 24384 | 25,747,456 |
| `Os` | 2 | `1.17 1.28 0.97 1/2762 226030` | 5470.836 | 24488 | 25,804,800 |
| `default` | 1 | `0.89 1.15 0.95 1/2742 273150` | 5446.585 | 24428 | 25,460,736 |
| `default` | 2 | `1.00 1.15 0.96 2/2748 277013` | 4367.331 | 24440 | 26,513,408 |

The host was shared. Load average and readable CPU frequency varied between
passes; no CPU governor, frequency, `perf_event_paranoid`, or cache state was
changed.

Wall time in seconds, `n = 15` per row; values rounded to six decimal places
here and raw floats are in the evidence JSON:

| State | Workload | Tool | Pass 1 mean | Pass 1 median | Pass 1 sd | Pass 2 mean | Pass 2 median | Pass 2 sd |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `O2` | `direct_true_r20` | candidate | 0.004018 | 0.003927 | 0.000189 | 0.004559 | 0.004608 | 0.000306 |
| `O2` | `direct_true_r20` | reference | 0.004299 | 0.004219 | 0.000212 | 0.004856 | 0.004750 | 0.000323 |
| `O2` | `direct_sleep005_r10` | candidate | 0.606838 | 0.606902 | 0.000264 | 0.608197 | 0.606853 | 0.003221 |
| `O2` | `direct_sleep005_r10` | reference | 0.608468 | 0.607321 | 0.003232 | 0.608147 | 0.607328 | 0.002377 |
| `O2` | `shell_true_r20` | candidate | 0.036902 | 0.036938 | 0.000733 | 0.038217 | 0.037713 | 0.001106 |
| `O2` | `shell_true_r20` | reference | 0.038599 | 0.038113 | 0.001249 | 0.040057 | 0.039979 | 0.001589 |
| `Os` | `direct_true_r20` | candidate | 0.004206 | 0.004216 | 0.000083 | 0.004261 | 0.004235 | 0.000171 |
| `Os` | `direct_true_r20` | reference | 0.004749 | 0.004774 | 0.000145 | 0.004726 | 0.004723 | 0.000155 |
| `Os` | `direct_sleep005_r10` | candidate | 0.612044 | 0.611483 | 0.002660 | 0.612316 | 0.611658 | 0.002867 |
| `Os` | `direct_sleep005_r10` | reference | 0.612955 | 0.611836 | 0.004173 | 0.611950 | 0.611991 | 0.001876 |
| `Os` | `shell_true_r20` | candidate | 0.036733 | 0.036726 | 0.000458 | 0.037002 | 0.036759 | 0.000785 |
| `Os` | `shell_true_r20` | reference | 0.038053 | 0.038040 | 0.000296 | 0.038369 | 0.038127 | 0.001028 |
| `default` | `direct_true_r20` | candidate | 0.004322 | 0.004247 | 0.000186 | 0.004169 | 0.004041 | 0.000260 |
| `default` | `direct_true_r20` | reference | 0.004695 | 0.004654 | 0.000172 | 0.004492 | 0.004466 | 0.000296 |
| `default` | `direct_sleep005_r10` | candidate | 0.607387 | 0.607087 | 0.001209 | 0.608376 | 0.607062 | 0.003651 |
| `default` | `direct_sleep005_r10` | reference | 0.607821 | 0.607327 | 0.002007 | 0.608620 | 0.607192 | 0.004779 |
| `default` | `shell_true_r20` | candidate | 0.037062 | 0.036900 | 0.000616 | 0.036716 | 0.036469 | 0.000731 |
| `default` | `shell_true_r20` | reference | 0.038107 | 0.037759 | 0.000964 | 0.037552 | 0.037556 | 0.000320 |

CPU and peak RSS, `n = 15` per row; seconds are rounded to six decimal places.
Peak RSS was constant within each pass (`stdev = 0`, `min = max = mean = median`)
for candidate and reference alike, so the table shows the shared
inherited-parent floor. Per-sample min and max values for CPU and all raw RSS
values are in the evidence JSON.

| State | Workload | Pass | User mean (cand / ref) | User sd (cand / ref) | System mean (cand / ref) | System sd (cand / ref) | Peak RSS bytes (cand = ref, n = 15, sd = 0) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `O2` | `direct_true_r20` | 1 | 0.003339 / 0.003816 | 0.000439 / 0.000592 | 0.000671 / 0.000558 | 0.000499 / 0.000494 | 24,940,544 |
| `O2` | `direct_sleep005_r10` | 1 | 0.004035 / 0.004273 | 0.000784 / 0.000904 | 0.002004 / 0.002367 | 0.000786 / 0.000946 | 24,940,544 |
| `O2` | `shell_true_r20` | 1 | 0.028791 / 0.028776 | 0.002294 / 0.001835 | 0.008026 / 0.010043 | 0.002176 / 0.002234 | 24,940,544 |
| `O2` | `direct_true_r20` | 2 | 0.003485 / 0.004055 | 0.000625 / 0.000686 | 0.001029 / 0.000900 | 0.000537 / 0.000592 | 25,300,992 |
| `O2` | `direct_sleep005_r10` | 2 | 0.003877 / 0.004521 | 0.000775 / 0.001133 | 0.002339 / 0.002206 | 0.000820 / 0.001289 | 25,300,992 |
| `O2` | `shell_true_r20` | 2 | 0.028552 / 0.028831 | 0.001217 / 0.002440 | 0.009589 / 0.011403 | 0.001362 / 0.002754 | 25,300,992 |
| `Os` | `direct_true_r20` | 1 | 0.003180 / 0.003715 | 0.000472 / 0.000748 | 0.001062 / 0.001219 | 0.000481 / 0.000704 | 25,747,456 |
| `Os` | `direct_sleep005_r10` | 1 | 0.004556 / 0.006397 | 0.001565 / 0.001803 | 0.005153 / 0.004371 | 0.001659 / 0.001734 | 25,747,456 |
| `Os` | `shell_true_r20` | 1 | 0.027176 / 0.028333 | 0.001949 / 0.001628 | 0.009515 / 0.010219 | 0.001948 / 0.001604 | 25,747,456 |
| `Os` | `direct_true_r20` | 2 | 0.003516 / 0.003788 | 0.000392 / 0.000754 | 0.000762 / 0.001084 | 0.000407 / 0.000842 | 25,804,800 |
| `Os` | `direct_sleep005_r10` | 2 | 0.004857 / 0.005333 | 0.001842 / 0.002068 | 0.005033 / 0.005197 | 0.002204 / 0.002296 | 25,804,800 |
| `Os` | `shell_true_r20` | 2 | 0.028070 / 0.029118 | 0.001995 / 0.001723 | 0.008916 / 0.009686 | 0.002127 / 0.002113 | 25,804,800 |
| `default` | `direct_true_r20` | 1 | 0.003248 / 0.004060 | 0.000540 / 0.000630 | 0.001077 / 0.000818 | 0.000547 / 0.000575 | 25,460,736 |
| `default` | `direct_sleep005_r10` | 1 | 0.004098 / 0.004121 | 0.000687 / 0.000971 | 0.002255 / 0.002511 | 0.001004 / 0.001084 | 25,460,736 |
| `default` | `shell_true_r20` | 1 | 0.028931 / 0.029164 | 0.002092 / 0.002029 | 0.008064 / 0.009081 | 0.001946 / 0.002446 | 25,460,736 |
| `default` | `direct_true_r20` | 2 | 0.003491 / 0.003793 | 0.000557 / 0.000605 | 0.000675 / 0.000778 | 0.000517 / 0.000643 | 26,513,408 |
| `default` | `direct_sleep005_r10` | 2 | 0.004021 / 0.004799 | 0.000687 / 0.001139 | 0.002139 / 0.001720 | 0.000806 / 0.001187 | 26,513,408 |
| `default` | `shell_true_r20` | 2 | 0.029198 / 0.029594 | 0.001644 / 0.002067 | 0.007443 / 0.008102 | 0.001762 / 0.002288 | 26,513,408 |

Reported CSV observation ranges across the 3 interleaved invocations per tool in
each pass (`time_wall_clock_unit = s`, `memory_peak_resident_unit = B`):

| State | Pass | Candidate wall mean range (s) | Reference wall mean range (s) | Candidate memory mean range (B) | Reference memory mean range (B) |
| --- | ---: | --- | --- | --- | --- |
| `O2` | 1 | 0.050469 to 0.051023 | 0.050489 to 0.050512 | 4351180.8 to 4369203.2 | 4366745.6 to 4370432.0 |
| `O2` | 2 | 0.050474 to 0.051983 | 0.050471 to 0.050511 | 4358963.2 to 4370432.0 | 4352819.2 to 4366336.0 |
| `Os` | 1 | 0.050920 to 0.051778 | 0.050710 to 0.050822 | 4360601.6 to 4370432.0 | 4351180.8 to 4370841.6 |
| `Os` | 2 | 0.050879 to 0.052308 | 0.050921 to 0.051139 | 4366336.0 to 4370432.0 | 4323737.6 to 4370432.0 |
| `default` | 1 | 0.050521 to 0.050823 | 0.050522 to 0.050559 | 4332748.8 to 4370841.6 | 4331520.0 to 4371251.2 |
| `default` | 2 | 0.050482 to 0.050852 | 0.050475 to 0.050528 | 4329472.0 to 4354867.2 | 4336844.8 to 4370841.6 |

The deterministic size results use matched stripping states. Against the
warning-fixed default-flags link-stripped binary (1,811,400 bytes, sha256
`99e8717b6a4726eb2ae17ea3eb0ec4b738bf6fde2c6ba67d07b2b37951cc4393`), the adopted
`Os` link-stripped binary (381,896 bytes) is 1,429,504 bytes smaller and `O2`
(455,624 bytes) is 1,355,776 bytes smaller. Against the pre-fix default
separate-stripped binary (1,811,400 bytes, sha256
`4cc49855c835ad9ce51cc359725a345b031c5cf3a0088b99adb8bd11b794563f`) the adopted
`Os` binary is also 1,429,504 bytes smaller. Against the stripped reference
(1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`), the adopted
`Os` binary is 1,008,640 bytes smaller and `O2` is 934,912 bytes smaller. The
size ordering `Os < O2 < default` holds in the matched stripped states.

### Repeatability and limits

The two passes do not establish a wall-time, CPU-time, or peak-RSS improvement
for `Os` or `O2` over default flags. Candidate wall means moved between passes
within and across states: for `direct_true_r20`, `O2` moved from 0.004018 s to
0.004559 s, `Os` from 0.004206 s to 0.004261 s, and `default` from 0.004322 s
to 0.004169 s, while reference means moved in the same runs (0.004299 s to
0.004856 s for the `O2` pass pair, 0.004749 s to 0.004726 s for `Os`, and
0.004695 s to 0.004492 s for `default`). For `direct_sleep005_r10`, candidate
means ranged from 0.606838 s to 0.612316 s across states and passes, and
sample standard deviations on that workload ranged from 0.000264 s to 0.003651
s. Differences between candidate states are comparable to pass shifts and
recorded dispersion, and the host load average and readable CPU frequency
varied between passes. CPU means and dispersions overlap across passes for all
states, and `wait4` CPU includes reaped child CPU, especially in shell mode. No
state shows a wall, user-CPU, or system-CPU difference that separates beyond
the recorded dispersion across both passes and all three workloads.

Peak RSS was identical for candidate and reference in every row at the shared
inherited-parent floor (24,940,544 to 26,513,408 bytes), so the external RSS
measurement cannot resolve tool differences. The tools' own CSV memory means
ranged from 4,323,737.6 B to 4,370,432.0 B, still far below the external floor
and without tool separation beyond spread. `wait4` CPU totals include benchmark
children, wall time includes Python spawn and wait overhead and tool startup,
and the measurement reads no hardware counters or instruction counts. The host
was shared and page cache was warm after discarded warmups; `drop_caches` and
system tuning were not used. Two passes reduce single-pass risk but do not
establish a general size, speed, or memory property.

### Differential report regeneration

The committed report `bench/differential-linux-x86_64.json` was regenerated only
by executing `test/differential_hyperfine.py` against the adopted production
binary with the recorded provenance flags `--reference-commit
c5161524980522320c7d3425e714cc0965a869a5`, `--reference-build-command "cargo
+1.99.1 build --release --locked"`, and `--reference-toolchain "rustc 1.99.1
(58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"`. The pre-adoption
report had candidate size 1,848,072 bytes, sha256
`47e934e39ccc1275a37c20b92d3708f2a0b3e98b0e90eb142f4f3736e7c5556c`, and report
sha256 `08624d52d47b130c587fc09d11f2c3f32a1f4d934baa65949e142376d4b2ea9a`. The
regenerated report records candidate path
`/home/hakim/Projects/ai/vibe/hyperfart/bin/hyperfart`, size 381,896 bytes,
sha256 `d3c3a2e28bc18a318c8297a1283537ab73cdee2ff2dc949091b5ead3dd7f351c`, report
sha256 `526612ae55b05a011d45fc8aab5c44d374fe0278b961f4b0f8bdd59c6397dda7`.

Both runs executed 307 probes with 2 repeats per probe, exited 0, and reported
220 `match`, 83 `diverge`, 4 `unavailable`, and 0 `nondeterministic`, with zero
per-probe status differences from the pre-adoption report. The second run wrote
a temporary report with sha256
`40af7de442599afcfae30092e27c403101d2614b4233ad5e846e3bcee0b22d0c`, identical
summary counts and per-probe statuses, and 0 nondeterministic probes; the
temporary report was removed. The committed report was not hand-edited.

### Decision and tracked limits

Adopt `-Os` in `FFLAGS` and production-only link-time stripping through
`PRODUCTION_LDFLAGS = -Wl,-s` because the configuration is warning-clean on the
recorded Linux build and gate, preserves all 307 differential probe statuses
with 0 nondeterministic probes, and yields the smallest measured stripped
binary among the warning-fixed configurations (381,896 bytes, 73,728 bytes
smaller than `O2` and 1,429,504 bytes smaller than the default-flags stripped
binary). The decision does not claim wall-time, CPU-time, or peak-RSS
superiority, because the two measurement passes do not separate any such
difference beyond recorded dispersion and the RSS instrument stays at the
inherited-parent floor. macOS accepted `-Wl,-s` and passed the CI test gate;
no local macOS host was available to measure timing, size, or `file` stripped
state.

Historical evidence status: `bench/baseline-linux-x86_64.py` and
`bench/baseline-linux-x86_64.json` remain intact and describe the pre-adoption
measurement baseline at `2206017a4f89d94176189f797722103f24da23b7`.
`bench/build-variants-linux-x86_64.py` and
`bench/build-variants-linux-x86_64.json` remain intact and describe the
pre-adoption experiment at `ad96a398f15ace823e789280c4e20b4bbb0078d2`. The old
experiment script hardcodes that baseline commit, the pre-fix baseline hashes
`47e934e39ccc1275a37c20b92d3708f2a0b3e98b0e90eb142f4f3736e7c5556c` and
`4cb5a4271d08eb036ccef5405a308f3d879c40e9fe28844c0ae2f708ca593342`, and
protected-path diff expectations including `src`; it is not rerunnable against
the adopted source without a baseline update. The new wrapper and evidence
record the adopted baseline and per-state builds without overwriting those
files.

Remaining tracked candidates and limits: the instrument limits documented in
[Tool-specific peak RSS and tool-only CPU
methodology](#tool-specific-peak-rss-and-tool-only-cpu-methodology) and
[Shell-mode tool-only CPU separation
methodology](measurement.md#shell-mode-tool-only-cpu-separation-methodology),
while tool-specific peak-RSS measurement, direct-mode CPU residual
methodology, and shell-mode parent/child separation are recorded there; the
code-overhaul candidates under [Code overhaul](#code-overhaul) are completed;
the manual differential report refresh policy is recorded under CI
verification and refresh policy, while routine verification and CI cleanup are
completed in [Verification and CI cleanup](#verification-and-ci-cleanup);
macOS reference parity, which remains unprobed because no macOS reference
build was run; and permission-denied counter probing, which remains unprobed
because changing `perf_event_paranoid` or using a restricted account was
outside the rules.


## Pre-overhaul verification baseline

This section is a historical record for commit
`3d5e1991b01002fecb9577c897b7e48cb4f4702f`. The artifact
`bench/verification-baseline-linux-x86_64.json` (sha256
`ad5b7c94892c2a564331af69f05cd24fb4e076d9cb15f28e69070c45c8da38a6`) is a
historical artifact; its numbers, hashes, and host conditions do not describe
the current tree. The current-tree baseline is recorded in [Current-tree
measurement record](measurement.md#current-tree-measurement-record) and
`bench/baseline-phase-2-current-tree-linux-x86_64.json`; the final-tree baseline
`bench/baseline-final-tree-linux-x86_64.json` is a historical record for commit
`c4c9f03c94e1cebdd3489ee4344f97a069034d50`, and the earlier increment 1
measurements are in
[Historical current-tree baseline](measurement.md#historical-current-tree-baseline)
and `bench/baseline-current-tree-linux-x86_64.json`.

The pre-overhaul verification increment ran on branch
`verification/pre-overhaul-baseline` from `main` at
`3d5e1991b01002fecb9577c897b7e48cb4f4702f`. No production source, test,
`Makefile`, CI workflow, `README.md`, other user-facing documentation,
`STATE.md`, or historical `bench/` file changed. The changed files are
`bench/verification-baseline-linux-x86_64.json` and this plan.

At baseline `3d5e1991b01002fecb9577c897b7e48cb4f4702f`,
`make clean && make build && make test` exited 0. Elapsed time was 60.37 s,
measured by shell `date +%s.%N` around the command. The build output and test
log contained zero lines matching `: (warning|error):`. The resulting
`bin/hyperfart` was 381,896 bytes, sha256
`27b00947005f2d5ce1b542f45494b172b1e3d251ada22aa253ea3a2d09a64dc4`,
`stripped`, and `--version` printed `hyperfart 0.1.0`.

### Reference pin re-verification

On 2026-12-20 the following commands were run:

```sh
timeout 30 git ls-remote --tags https://github.com/sharkdp/hyperfine.git 'refs/tags/v2.0.*'
curl -sS --max-time 20 https://api.github.com/repos/sharkdp/hyperfine/releases/latest
git -C /tmp/hf-ref-impl rev-parse HEAD
git -C /tmp/hf-ref-impl status --porcelain
git -C /tmp/hf-ref-impl diff --stat v2.0.0 HEAD
sha256sum /tmp/hf-ref-impl/target/release/hyperfine
stat -c %s /tmp/hf-ref-impl/target/release/hyperfine
/tmp/hf-ref-impl/target/release/hyperfine --version
```

The tag query returned only these three refs:

```text
b33755fe1fca8bcc1f182c773ca3ab040bfe517d	refs/tags/v2.0.0
ccc84495ec747e0f650ff229df21a54558c2ac80	refs/tags/v2.0.0-alpha.1
d746117b419f3303f4b6263bba5b1e4bf0e6fa8c	refs/tags/v2.0.0-alpha.2
```

The GitHub releases API `latest` response reported tag `v2.0.0`, name
`v2.0.0`, and `published_at` `2026-10-07T21:13:36Z`. No newer 2.0.X tag or
release exists, so the pin stays at
`c5161524980522320c7d3425e714cc0965a869a5`. The source checkout at
`/tmp/hf-ref-impl` was clean at commit
`c5161524980522320c7d3425e714cc0965a869a5`, matching the pin, and
`git diff --stat v2.0.0 HEAD` reported `tests/common.rs | 1 +` and
`1 file changed, 1 insertion(+)`. The reference binary
`/tmp/hf-ref-impl/target/release/hyperfine` was 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, and
`--version` printed `hyperfine 2.0.0`; the recorded build command is
`cargo +1.99.1 build --release --locked` with toolchain `rustc 1.99.1
(58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)`.

### Differential re-run

The differential probe script was re-run to a temporary report:

```sh
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/verification-differential.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

The command exited 0 in 20.73 s, measured by shell `date +%s.%N` around the
command. The temporary report `/tmp/verification-differential.json` records
`harness.generated_at` `2026-12-20T22:40:06Z`. It records candidate size
381,896 bytes with sha256
`27b00947005f2d5ce1b542f45494b172b1e3d251ada22aa253ea3a2d09a64dc4`, reference
size 1,390,536 bytes with sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, reference
commit `c5161524980522320c7d3425e714cc0965a869a5`, and the provenance flags
above. Its `summary` records 307 total probes with 220 `match`, 83 `diverge`,
and 4 `unavailable`, and 0 probes with status `nondeterministic`. Comparing
`/tmp/verification-differential.json` with
`bench/differential-linux-x86_64.json` by probe id found 0 per-probe status
differences and equal `summary` objects. The committed report
`bench/differential-linux-x86_64.json` remains unchanged with sha256
`9a81fb3e3bf363b74a7b01612b74a61f496bade73f63c156951bed455fe63917`. The
temporary report was removed after comparison.

### Fresh baseline measurement

Both runs used `bench/baseline-linux-x86_64.py` with default sampling: 15
timed invocations and 2 discarded warmups per workload and tool, 30 s
per-invocation timeout, 300 s global budget, and alternating candidate-first
on even sample indexes and reference-first on odd sample indexes. Run 1 wrote
`bench/verification-baseline-linux-x86_64.json` (sha256
`ad5b7c94892c2a564331af69f05cd24fb4e076d9cb15f28e69070c45c8da38a6`):

```sh
python3 bench/baseline-linux-x86_64.py \
  --output bench/verification-baseline-linux-x86_64.json \
  --build-gate-result "make clean && make build && make test exited 0 at main 3d5e1991b01002fecb9577c897b7e48cb4f4702f on branch verification/pre-overhaul-baseline with no source changes"
```

Run 2 wrote only the temporary report `/tmp/verification-baseline-run2.json`:

```sh
python3 bench/baseline-linux-x86_64.py \
  --output /tmp/verification-baseline-run2.json \
  --build-gate-result "make clean && make build && make test exited 0 at main 3d5e1991b01002fecb9577c897b7e48cb4f4702f on branch verification/pre-overhaul-baseline with no source changes"
```

Run 1 ran from `2026-12-20T22:40:11Z` to `2026-12-20T22:40:37Z` with
`duration_seconds` 25.80014712596312 (25.80 s in the shell wrapper). Run 2
ran from `2026-12-20T22:40:39Z` to `2026-12-20T22:41:05Z` with
`duration_seconds` 25.787413990939967 (25.79 s in the shell wrapper). Both
runs exited 0 and recorded `exit_status: 0`, `failures: []`, `aborted: false`,
and `temporary_directory_removed: true`. The recorded temporary directories
`/tmp/hyperfart-baseline-sddburby` (run 1) and `/tmp/hyperfart-baseline-d8_5jmv6`
(run 2) are absent after the runs.

Host and toolchain values are from `host`, `toolchain`, and `binaries` in
`bench/verification-baseline-linux-x86_64.json`. The host is Solus 4.9
Serenity with `Linux 7.3.8-378.current x86_64 GNU/Linux`
(`Linux-7.3.8-378.current-x86_64-with-glibc2.44`), glibc 2.44, an AMD Ryzen 9
9950X3D 16-Core Processor with 32 logical CPUs, `MemTotal` 195,455,324 kB
(200,146,251,776 bytes), and `perf_event_paranoid` 2. Resolved tool paths are
`/usr/bin/true`, `/usr/bin/sleep`, and `/usr/bin/sh`. Toolchain versions are
GNU Fortran (Solus) 15.2.1 20260604, gcc (Solus) 15.2.1 20260604, GNU Make
4.4.1, GNU strip (GNU Binutils) 2.47.0, file-5.48, and CPython 3.14.11. Run 1
host capture recorded load average `7.66 5.01 2.73 4/3088 50275`, readable
`scaling_cur_freq` 5,285,279 kHz (5,285.279 MHz), and measurement-process
`VmRSS`/`VmHWM` 24,524 KiB (25,112,576 bytes). Per-block load averages in run
1 before and after each workload were `direct_true_r20` `7.66 5.01 2.73
3/3089 50289` to `7.66 5.01 2.73 2/3084 51054`, `direct_sleep005_r10` `7.66
5.01 2.73 2/3084 51054` to `5.93 4.78 2.70 5/3060 51564`, and
`shell_true_r20` `5.93 4.78 2.70 7/3060 51564` to `5.93 4.78 2.70 3/3062
54046`. Run 2 host capture recorded load average `5.69 4.75 2.70 3/3058
54147`, readable `scaling_cur_freq` 5,367.667 MHz, and measurement-process
`VmRSS`/`VmHWM` 24,460 KiB.

Candidate metadata from `binaries.candidate` in the artifact: production
`bin/hyperfart` is 381,896 bytes, sha256
`27b00947005f2d5ce1b542f45494b172b1e3d251ada22aa253ea3a2d09a64dc4`,
BuildID `0607d291f443b25763176f7a20dabac2f892a659`, state `stripped`, and
`--version` `hyperfart 0.1.0`. The production binary is already stripped. The
script's temporary `stripped_copy` entry records a `shutil.copy2` copy and
`strip --strip-all` with GNU strip 2.47.0: size 381,896 bytes, sha256
`fc50c40f0ffd81495c962005f0bc629d557ef0328e438228acd005a5257e4e17`,
recorded BuildID `0607d291f443b25763176f7a20dabac2f892a659`, state `stripped`,
matching `--version` output, and `removed_after_measurement: true`. Reference
metadata from `binaries.reference` and `reference_provenance`: size 1,390,536
bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
BuildID `4540fa05526d843e98f509186c1494fa2e5c77ad`, state `stripped`,
`--version` `hyperfine 2.0.0`, source commit
`c5161524980522320c7d3425e714cc0965a869a5`, and
`source_commit_matches_pin`, `sha256_matches_expected`,
`size_matches_expected`, and `version_matches_expected` all true.

Run 1 measured external tool-process summaries are from `workloads` in
`bench/verification-baseline-linux-x86_64.json`; `n = 15` for every row.
Seconds are rounded to six decimal places for display, and raw floats are in
the artifact.

| Workload | Tool | Metric | n | Mean | Median | Stdev | Min | Max |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | candidate | `wall_seconds` | 15 | 0.004294 | 0.004139 | 0.000337 | 0.003963 | 0.005005 |
| `direct_true_r20` | candidate | `user_seconds` | 15 | 0.003441 | 0.003625 | 0.000424 | 0.002723 | 0.004093 |
| `direct_true_r20` | candidate | `system_seconds` | 15 | 0.000850 | 0.000771 | 0.000545 | 0.000148 | 0.001747 |
| `direct_true_r20` | candidate | `peak_rss_bytes` | 15 | 25788416 | 25788416 | 0 | 25788416 | 25788416 |
| `direct_true_r20` | reference | `wall_seconds` | 15 | 0.004670 | 0.004478 | 0.000434 | 0.004184 | 0.005568 |
| `direct_true_r20` | reference | `user_seconds` | 15 | 0.003756 | 0.003976 | 0.000635 | 0.002654 | 0.004742 |
| `direct_true_r20` | reference | `system_seconds` | 15 | 0.000997 | 0.000397 | 0.000816 | 0.000145 | 0.002229 |
| `direct_true_r20` | reference | `peak_rss_bytes` | 15 | 25788416 | 25788416 | 0 | 25788416 | 25788416 |
| `direct_sleep005_r10` | candidate | `wall_seconds` | 15 | 0.607176 | 0.606770 | 0.001106 | 0.606385 | 0.610857 |
| `direct_sleep005_r10` | candidate | `user_seconds` | 15 | 0.003829 | 0.003779 | 0.001046 | 0.002315 | 0.005828 |
| `direct_sleep005_r10` | candidate | `system_seconds` | 15 | 0.002238 | 0.002045 | 0.001219 | 0.000000 | 0.004384 |
| `direct_sleep005_r10` | candidate | `peak_rss_bytes` | 15 | 25788416 | 25788416 | 0 | 25788416 | 25788416 |
| `direct_sleep005_r10` | reference | `wall_seconds` | 15 | 0.607849 | 0.607167 | 0.002538 | 0.606604 | 0.616898 |
| `direct_sleep005_r10` | reference | `user_seconds` | 15 | 0.004200 | 0.004199 | 0.000836 | 0.002928 | 0.005691 |
| `direct_sleep005_r10` | reference | `system_seconds` | 15 | 0.002325 | 0.002347 | 0.000949 | 0.000859 | 0.003811 |
| `direct_sleep005_r10` | reference | `peak_rss_bytes` | 15 | 25788416 | 25788416 | 0 | 25788416 | 25788416 |
| `shell_true_r20` | candidate | `wall_seconds` | 15 | 0.037685 | 0.037562 | 0.000462 | 0.037208 | 0.039018 |
| `shell_true_r20` | candidate | `user_seconds` | 15 | 0.028805 | 0.028544 | 0.001312 | 0.026014 | 0.031584 |
| `shell_true_r20` | candidate | `system_seconds` | 15 | 0.008772 | 0.008984 | 0.001331 | 0.006554 | 0.011429 |
| `shell_true_r20` | candidate | `peak_rss_bytes` | 15 | 25788416 | 25788416 | 0 | 25788416 | 25788416 |
| `shell_true_r20` | reference | `wall_seconds` | 15 | 0.038760 | 0.038572 | 0.000575 | 0.038032 | 0.040138 |
| `shell_true_r20` | reference | `user_seconds` | 15 | 0.029633 | 0.029831 | 0.002128 | 0.025186 | 0.033926 |
| `shell_true_r20` | reference | `system_seconds` | 15 | 0.009301 | 0.009854 | 0.002448 | 0.004729 | 0.013874 |
| `shell_true_r20` | reference | `peak_rss_bytes` | 15 | 25788416 | 25788416 | 0 | 25788416 | 25788416 |

Run 1 `reported_csv_observation` for `direct_sleep005_r10` recorded 3
interleaved invocations per tool with `--export-csv <temp-file>` and
`time_wall_clock_unit` `s` and `memory_peak_resident_unit` `B`. Candidate
reported wall means ranged from 0.050437 s to 0.051237 s and reported memory
means from 4,370,022.4 B to 4,371,251.2 B. Reference reported wall means
ranged from 0.050473 s to 0.050498 s and reported memory means from
4,364,288.0 B to 4,370,432.0 B.

Run 2 repeatability, from `/tmp/verification-baseline-run2.json`,
`n = 15` per row, seconds rounded to six decimal places:

| Workload | Tool | Run 1 mean | Run 1 median | Run 1 stdev | Run 2 mean | Run 2 median | Run 2 stdev |
|---|---|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | candidate | 0.004294 | 0.004139 | 0.000337 | 0.004114 | 0.004008 | 0.000235 |
| `direct_true_r20` | reference | 0.004670 | 0.004478 | 0.000434 | 0.004521 | 0.004441 | 0.000337 |
| `direct_sleep005_r10` | candidate | 0.607176 | 0.606770 | 0.001106 | 0.607580 | 0.606648 | 0.002750 |
| `direct_sleep005_r10` | reference | 0.607849 | 0.607167 | 0.002538 | 0.608560 | 0.607261 | 0.002979 |
| `shell_true_r20` | candidate | 0.037685 | 0.037562 | 0.000462 | 0.037599 | 0.037497 | 0.000392 |
| `shell_true_r20` | reference | 0.038760 | 0.038572 | 0.000575 | 0.038587 | 0.038697 | 0.000588 |

Run 2 user and system CPU summaries in the same file: `direct_true_r20`
candidate user mean 0.003378 s (stdev 0.000485 s) and system mean 0.000736 s
(stdev 0.000522 s), reference user mean 0.003965 s (stdev 0.000571 s) and
system mean 0.000610 s (stdev 0.000459 s); `direct_sleep005_r10` candidate
user mean 0.004019 s (stdev 0.000732 s) and system mean 0.002033 s (stdev
0.000904 s), reference user mean 0.004228 s (stdev 0.001043 s) and system
mean 0.002301 s (stdev 0.001021 s); `shell_true_r20` candidate user mean
0.028695 s (stdev 0.001553 s) and system mean 0.008807 s (stdev 0.001495 s),
reference user mean 0.029766 s (stdev 0.001280 s) and system mean 0.008966 s
(stdev 0.001272 s). Peak RSS in run 2 was 25,354,240 bytes (`stdev = 0`,
`mean = median = min = max`) for every workload and tool, while run 1
recorded 25,788,416 bytes (`stdev = 0`). The six workload/tool rows differ
between runs by at most 0.000711 s in wall mean, within one recorded sample
standard deviation for the corresponding row.

Run 2 `reported_csv_observation` candidate wall means ranged from 0.050475 s
to 0.050982 s with memory means from 4,369,612.8 B to 4,371,251.2 B;
reference wall means ranged from 0.050482 s to 0.050502 s with memory means
from 4,367,974.4 B to 4,369,612.8 B.

The `instrument` object in the artifact records these measurement limits:

- `wait4` CPU totals include CPU used by benchmark children that the tool
  reaped, so this measurement cannot separate tool-only CPU from child CPU,
  especially in shell mode.
- Peak RSS is the tool process's `ru_maxrss`, not a separate measurement of
  descendant peak RSS. On Linux it includes pages inherited from the spawning
  Python process before `exec`; the recorded 25,788,416-byte run 1 floor and
  25,354,240-byte run 2 floor apply to candidate and reference alike and do
  not resolve tool-specific peak RSS.
- Wall time includes Python spawn and wait overhead and tool startup;
  differences near that overhead cannot be resolved by this instrument.
- The measurement reads no hardware counters or instruction counts.
- The host is shared; load average and readable CPU frequency are recorded,
  and no CPU governor, frequency, `perf_event_paranoid`, or cache state is
  changed.
- Page cache is warm after the discarded warmup invocations; `drop_caches` is
  not used because it requires privilege and would change the system state.
- The measurement covers Linux x86_64 only. No macOS host or macOS reference
  binary is available, and no macOS result is claimed. Windows and
  hardware-counter measurements are out of scope.
- Small workloads such as `true` approach process and scheduler resolution;
  dispersion is reported rather than treating a single run as a claim.

`bench/baseline-linux-x86_64.json` (sha256
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`) and
`bench/adopted-build-linux-x86_64.json` (sha256
`6c15298d2e735589a647748bba95e768e4a4d55e688ba52d288b465a6ae88558`) remain
intact and describe earlier commits `2206017a4f89d94176189f797722103f24da23b7`
and `067bd36ea4903b8cf5422f1f48f25d69186c1baf`. The remaining historical
`bench/` artifacts and scripts retain their recorded hashes. Phase 1
verification was recorded for the tree at
`3d5e1991b01002fecb9577c897b7e48cb4f4702f`. `docs/measurement.md` is unchanged
because runtime measurement semantics are unchanged. The Phase 3
[Tool-specific peak RSS and tool-only CPU
methodology](#tool-specific-peak-rss-and-tool-only-cpu-methodology) is
recorded separately. No number in this section claims tool-only CPU,
tool-specific peak RSS beyond the recorded inherited-parent floor, speed
superiority, or size superiority.


## Tool-specific peak RSS and tool-only CPU methodology

The Phase 3 measurement-methodology increment ran on branch
`measure/tool-overhead-linux-x86_64` from `main` at
`3fd8bd85c8697d91409fee6a4c9f1360f368fc9b`. It added
`bench/tool-overhead-linux-x86_64.py`, generated
`bench/tool-overhead-linux-x86_64.json`, and updated this plan. No production
source, test, `Makefile`, CI workflow, `STATE.md`, `docs/measurement.md`,
user-facing documentation, or historical `bench/` artifact changed. The
script does not build either binary.

### Host, toolchain, and binary metadata

The committed artifact records host and toolchain values comparable to
[Measurement baseline](#measurement-baseline). The committed run ran during
2026-12-20T23:35:43Z to 2026-12-20T23:36:05Z (22.496 s). The repeat run ran
during 2026-12-20T23:36:05Z to 2026-12-20T23:36:28Z (22.381 s).

- Kernel: `Linux 7.3.8-378.current x86_64 GNU/Linux`, Solus 4.9 Serenity,
  glibc 2.44.
- CPU: AMD Ryzen 9 9950X3D 16-Core Processor, 32 logical CPUs. The captured
  `scaling_cur_freq` was 5,316,066 kHz (5,316.066 MHz) in the committed run and
  5,302,033 kHz (5,302.033 MHz) in the repeat run.
- Memory: `/proc/meminfo` MemTotal 195,455,324 kB (200,146,251,776 bytes).
- `perf_event_paranoid`: 2.
- Load average (`/proc/loadavg`) before and after each workload block in the
  committed run: `direct_true_r20` `9.27 5.81 5.10` (15/3083) to
  `9.27 5.81 5.10` (14/3081); `direct_sleep005_r10` `9.27 5.81 5.10`
  (14/3081) to `10.70 6.36 5.30` (4/3056); `shell_true_r20` `10.70 6.36
  5.30` (4/3056) to `11.12 6.52 5.35` (16/3078). The repeat run recorded
  1-minute load averages from 11.12 to 12.03 around its blocks; the host is
  shared.
- Python 3.14.11 (CPython); GNU Fortran (Solus) 15.2.1 20260604; gcc (Solus)
  15.2.1 20260604; GNU Make 4.4.1; GNU strip (GNU Binutils) 2.47.0;
  file-5.48.
- `/usr/bin/time`: GNU Time 1.10, recorded path `/usr/bin/time` and version
  output in the artifact. The script resolves the path, checks GNU time `-v`
  support, and exits nonzero when the host is not Linux x86_64 or the utility
  is unavailable.

| Binary | Path | State | Size (bytes) | sha256 | Version |
|---|---|---|---:|---|---|
| hyperfart | `bin/hyperfart` | stripped | 385,992 | `e57f253ad391f22198656da34d2e128026395d5c6aff9c3cc3716b9fd91a56db` | `hyperfart 0.1.0` |
| hyperfine reference | `/tmp/hf-ref-impl/target/release/hyperfine` | stripped | 1,390,536 | `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf` | `hyperfine 2.0.0` |

Both runs recorded `file` output, size, sha256, stripped state, and version for
both binaries. Reference provenance checks were true in both runs: source
checkout commit `c5161524980522320c7d3425e714cc0965a869a5` matched the pin,
size and sha256 matched the expected values, and version matched
`hyperfine 2.0.0`. The recorded reference build command was
`cargo +1.99.1 build --release --locked` with toolchain `rustc 1.99.1
(58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)`.

### Procedure and two-instrument method

Script: `bench/tool-overhead-linux-x86_64.py` (Python 3 standard library plus
`/usr/bin/time`). Evidence: `bench/tool-overhead-linux-x86_64.json` (sha256
`808670738b8f12a17ea83494e48b721568da9bc51b518b4e2260b9c66eb79800`).
Committed evidence was generated with:

```sh
python3 bench/tool-overhead-linux-x86_64.py \
  --candidate ./bin/hyperfart \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --output bench/tool-overhead-linux-x86_64.json
```

Defaults: 10 samples per workload and tool, 30 s per-invocation timeout, 300 s
global budget, `--warmup 0`, explicit metrics list
`time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident`, and
`--style none`. Tool stdout and stderr are redirected to `/dev/null` in every
measured invocation. The script uses a fresh temporary directory and removes
it after the run. Interleaving alternates by sample index: candidate-first on
even indexes and reference-first on odd indexes.

Workload matrix:

- `direct_true_r20`: `--warmup 0 --runs 20 true`.
- `direct_sleep005_r10`: `--warmup 0 --runs 10 "sleep 0.05"`, where
  `"sleep 0.05"` is one positional argument and warmup is 0 so unrecorded
  warmup child CPU does not enter the residual.
- `shell_true_r20`: `-S --warmup 0 --runs 20 true`.

Each sample performs two bounded invocations per tool with the same
tool/workload arguments and different temporary CSV paths:

1. **External wait4 CPU and reported child CPU invocation.** Python
   `os.posix_spawn` and `os.wait4` record external wall time, `ru_utime`,
   `ru_stime`, total CPU, and the Python-wait4 peak RSS for continuity. The
   invocation writes a CSV file through `--export-csv` and the script parses
   `time_wall_clock_mean`, `time_cpu_mean`, `time_user_mean`,
   `time_system_mean`, `memory_peak_resident_mean`, and their units with
   `csv.DictReader`. For direct workloads with `N` recorded runs, the script
   records the unclamped fields:
   - `reported_child_user_seconds_total = N * time_user_mean`
   - `reported_child_system_seconds_total = N * time_system_mean`
   - `reported_child_cpu_seconds_total = N * time_cpu_mean`
   - `residual_user_seconds = external_user - reported_child_user_seconds_total`
   - `residual_system_seconds = external_system - reported_child_system_seconds_total`
   - `residual_cpu_seconds = external_cpu - reported_child_cpu_seconds_total`

   The residual is labeled an estimate that includes tool CPU, CSV export work
   in the measured invocation, process spawn/exec and kernel accounting not
   represented in recorded child rusage, and timer granularity. Negative
   residuals are recorded as observed without clamping. The Python-wait4 peak
   RSS remains the inherited-parent floor from the Python process (25,931,776
   bytes in the committed run and 25,419,776 bytes in the repeat run) and is
   recorded for continuity only.

2. **Tool-process peak RSS invocation.**
   `/usr/bin/time -o <temp-report> -v <tool> <same args>` records
   `Maximum resident set size (kbytes)`, `Exit status`, `User time`,
   `System time`, and `Elapsed`; the script converts KiB to bytes. The same
   invocation parses its CSV row and records the tool-reported child
   `memory_peak_resident_mean` for comparison. Tool-process peak RSS,
   tool-reported child memory, external wait4 CPU, and the direct-mode residual
   are distinct quantities. Tool-process peak RSS is measured with the recorded
   `/usr/bin/time` inherited-parent floor and includes no descendant-RSS
   measurement; the script does not claim that tool-process RSS equals child
   memory.

Before the workloads the script runs `/usr/bin/time -o <temp-report> -v
/bin/true` five times to measure the spawner floor. In the committed run the
individual values were 1,392 to 1,420 KiB, with min 1,392 KiB (1,425,408 B),
median 1,416 KiB (1,449,984 B), and max 1,420 KiB (1,454,080 B). In the repeat
run the values were 1,416 to 1,608 KiB, with min 1,416 KiB (1,449,984 B),
median 1,416 KiB (1,449,984 B), and max 1,608 KiB (1,646,592 B). Tool-process
peak RSS values near this floor are not resolvable. The committed run also
recorded the tool-process values below, all above the recorded floor.

Both evidence runs exited 0 with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, 10 samples per workload and tool, parsed
CSV and time rows for every invocation, and true reference provenance checks.

### Measured tool-process peak RSS and reported child memory

Values are from the committed run, `n = 10` samples per workload and tool;
bytes are rounded to one decimal place for display and raw values are in the
JSON. Tool-process peak RSS is the `/usr/bin/time` maximum resident set size.
Reported child memory is the tool CSV `memory_peak_resident_mean` from the same
invocation.

| Workload | Tool | Tool-process peak RSS mean (B) | Median (B) | Stdev (B) | Min to max (B) | Reported child memory mean (B) | Median (B) | Stdev (B) | Min to max (B) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | candidate | 3,262,873.6 | 3,270,656.0 | 120,152.4 | 3,002,368.0 to 3,502,080.0 | 3,014,656.0 | 3,002,368.0 | 67,248.7 | 2,953,216.0 to 3,194,880.0 |
| `direct_true_r20` | reference | 3,484,876.8 | 3,602,432.0 | 221,620.1 | 3,063,808.0 to 3,608,576.0 | 3,484,876.8 | 3,602,432.0 | 221,620.1 | 3,063,808.0 to 3,608,576.0 |
| `direct_sleep005_r10` | candidate | 4,373,708.8 | 4,374,528.0 | 1,727.0 | 4,370,432.0 to 4,374,528.0 | 4,363,919.4 | 4,368,793.6 | 9,976.2 | 4,345,036.8 to 4,371,251.2 |
| `direct_sleep005_r10` | reference | 4,373,299.2 | 4,374,528.0 | 1,978.6 | 4,370,432.0 to 4,374,528.0 | 4,369,039.4 | 4,370,022.4 | 3,508.7 | 4,359,372.8 to 4,371,251.2 |
| `shell_true_r20` | candidate | 6,016,204.8 | 6,008,832.0 | 15,781.3 | 5,992,448.0 to 6,041,600.0 | 5,739,417.6 | 5,730,201.6 | 39,226.3 | 5,685,248.0 to 5,799,321.6 |
| `shell_true_r20` | reference | 6,011,699.2 | 6,012,928.0 | 19,505.6 | 5,984,256.0 to 6,041,600.0 | 5,748,244.5 | 5,743,308.8 | 18,579.6 | 5,727,027.2 to 5,786,009.6 |

### Measured direct-mode external CPU, reported child CPU, and residuals

Seconds are rounded to six decimal places for display; raw floats are in the
JSON. `N = 20` for `direct_true_r20` and `N = 10` for `direct_sleep005_r10`.
Dispersion is the sample standard deviation (`n = 10`).

| Workload | Tool | External user mean ± stdev (s) | External system mean ± stdev (s) | External CPU mean ± stdev (s) | Reported child user total mean ± stdev (s) | Reported child system total mean ± stdev (s) | Reported child CPU total mean ± stdev (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| `direct_true_r20` | candidate | 0.003594 ± 0.000570 | 0.001221 ± 0.000704 | 0.004815 ± 0.000284 | 0.003090 ± 0.000207 | 0.000237 ± 0.000141 | 0.003327 ± 0.000124 |
| `direct_true_r20` | reference | 0.003631 ± 0.000704 | 0.001116 ± 0.000817 | 0.004747 ± 0.000220 | 0.002948 ± 0.000203 | 0.000380 ± 0.000325 | 0.003328 ± 0.000163 |
| `direct_sleep005_r10` | candidate | 0.004386 ± 0.000854 | 0.004406 ± 0.001362 | 0.008792 ± 0.000956 | 0.003574 ± 0.000814 | 0.002558 ± 0.000876 | 0.006132 ± 0.000672 |
| `direct_sleep005_r10` | reference | 0.004388 ± 0.000989 | 0.004054 ± 0.000804 | 0.008442 ± 0.000959 | 0.003454 ± 0.000871 | 0.002445 ± 0.000976 | 0.005900 ± 0.000786 |

| Workload | Tool | User residual mean ± stdev [min, max] (s) | System residual mean ± stdev [min, max] (s) | CPU residual mean ± stdev [min, max] (s) |
|---|---|---:|---:|---:|
| `direct_true_r20` | candidate | 0.000504 ± 0.000561 [0.000008, 0.001368] | 0.000984 ± 0.000704 [0.000000, 0.001993] | 0.001488 ± 0.000209 [0.001292, 0.002004] |
| `direct_true_r20` | reference | 0.000683 ± 0.000663 [0.000008, 0.001591] | 0.000736 ± 0.000679 [0.000000, 0.001554] | 0.001419 ± 0.000119 [0.001271, 0.001591] |
| `direct_sleep005_r10` | candidate | 0.000812 ± 0.000800 [0.000002, 0.002341] | 0.001848 ± 0.001104 [0.000002, 0.003172] | 0.002660 ± 0.000549 [0.002130, 0.004001] |
| `direct_sleep005_r10` | reference | 0.000934 ± 0.001103 [0.000002, 0.003175] | 0.001608 ± 0.000985 [0.000003, 0.002780] | 0.002542 ± 0.000308 [0.002178, 0.003178] |

All direct-mode residuals in the committed run were zero or positive; medians
are in the artifact. The repeat run preserved one negative residual:
`direct_sleep005_r10` candidate sample 6 recorded
`residual_system_seconds = -4.336808689942018e-19`, without clamping. The
residual is an estimate under the stated instrument limits and is not a
tool-only CPU claim.

### Shell-mode records and non-separable statement

The shell workload records external wait4 CPU and the tools' reported adjusted
CPU means, but sets `tool_only_cpu_separable: false` and computes no residual.
The reason recorded in the artifact is that 50 shell-calibration launches and
calibrated startup subtraction are excluded from recorded CSV means; shell-mode
tool-only CPU is not measured or claimed. Committed-run values (`n = 10`,
seconds, mean ± sample stdev):

| Tool | External user | External system | External CPU | Reported adjusted user | Reported adjusted system | Reported adjusted CPU |
|---|---:|---:|---:|---:|---:|---:|
| candidate | 0.030470 ± 0.002363 | 0.013972 ± 0.002905 | 0.044442 ± 0.001175 | 0.000112 ± 0.000029 | 0.000127 ± 0.000046 | 0.000239 ± 0.000046 |
| reference | 0.030305 ± 0.001563 | 0.016308 ± 0.002940 | 0.046613 ± 0.002224 | 0.000148 ± 0.000031 | 0.000105 ± 0.000041 | 0.000254 ± 0.000035 |

### Repeatability comparison with run 2

The repeat run used the same command with `--output /tmp/tool-overhead-run2.json`
and was not committed. Both runs exited 0 with the same failures, abort,
temporary-directory removal, sample counts, and provenance results. Means from
the two runs (`n = 10` each):

| Workload | Tool | Tool-process peak RSS run 1 / run 2 (B) | Reported child memory run 1 / run 2 (B) | External CPU run 1 / run 2 (s) | Reported child CPU total or adjusted CPU run 1 / run 2 (s) | Direct CPU residual run 1 / run 2 (s) |
|---|---|---:|---:|---:|---:|---:|
| `direct_true_r20` | candidate | 3,262,873.6 / 3,303,424.0 | 3,014,656.0 / 3,050,291.2 | 0.004815 / 0.005465 | 0.003327 / 0.003793 | 0.001488 / 0.001672 |
| `direct_true_r20` | reference | 3,484,876.8 / 3,522,969.6 | 3,484,876.8 / 3,522,969.6 | 0.004747 / 0.005715 | 0.003328 / 0.003990 | 0.001419 / 0.001725 |
| `direct_sleep005_r10` | candidate | 4,373,708.8 / 4,374,118.4 | 4,363,919.4 / 4,364,369.9 | 0.008792 / 0.008466 | 0.006132 / 0.006080 | 0.002660 / 0.002386 |
| `direct_sleep005_r10` | reference | 4,373,299.2 / 4,373,708.8 | 4,369,039.4 / 4,369,326.1 | 0.008442 / 0.008045 | 0.005900 / 0.005696 | 0.002542 / 0.002348 |
| `shell_true_r20` | candidate | 6,016,204.8 / 6,014,566.4 | 5,739,417.6 / 5,753,999.4 | 0.044442 / 0.042757 | 0.000239 / 0.000253 | not computed |
| `shell_true_r20` | reference | 6,011,699.2 / 6,013,337.6 | 5,748,244.5 / 5,744,660.5 | 0.046613 / 0.043207 | 0.000254 / 0.000224 | not computed |

For shell rows the reported column is the adjusted CSV CPU mean, not a total.
Run 2 dispersion was of the same order as run 1, and no size, speed, memory, or
tool-only-CPU superiority claim is made from these measurements.

### Instrument limits

- The `/usr/bin/time` parent sets an inherited-parent RSS floor; tool-process
  peak RSS values near the measured spawner floor are not resolvable.
- Tool-process peak RSS from `/usr/bin/time` is not a descendant-RSS
  measurement and does not claim that tool-process RSS equals child memory.
- Tool-reported `memory_peak_resident_mean` is a separate quantity from
  tool-process peak RSS.
- External wait4 CPU totals are distinct from tool-reported child CPU means;
  wait4 totals include CPU used by reaped benchmark children and kernel
  accounting.
- The direct-mode residual includes tool CPU, CSV export work in the measured
  invocation, process spawn/exec and kernel accounting not represented in
  recorded child rusage, and timer granularity.
- Residuals are not clamped; timer granularity and attribution differences can
  produce negative residuals, which are recorded as observed.
- Shell-mode tool-only CPU is unmeasured because 50 shell-calibration launches
  and calibrated startup subtraction are excluded from recorded CSV means.
- No hardware counters or instruction counts are read.
- The host is shared; load averages and readable CPU frequency are recorded,
  and no CPU governor, frequency, `perf_event_paranoid`, or cache state is
  changed. `drop_caches` is not used because it requires privilege.
- The measurement covers Linux x86_64 only; no macOS or Windows result is
  claimed.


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
./bin/hyperfart --report <macOS-report>`. Increment 4 implements the pinned
source rule that macOS accepts only `cpu_cycles` and `instructions` and rejects
cache and branch counters with the macOS-unavailable diagnostic, and macOS CI
compiles and links the `waitid`/`proc_pid_rusage` path with `-lproc`; this is a
source-derived expectation, not a measurement, because no macOS reference was
run. The report should mark the unsupported probes unavailable or record the
reference error, and permission-dependent counters need a separate environment
decision.

## Test timing hardening

The PR #15 macOS CI jobs failed two timing-sensitive assertions in
`test/cli_tests.sh` at head `98e805eac2b973b67b3ec95ef036d8ab7343eb5b`.
Job `156376561120` in run `50677881674` failed the memory-first CSV wall
mean check (`0.045 <= float(row[8]) <= 0.2`, single `sleep 0.05` sample) and
the fast-shell warning check. Job `156376548115` in run `50677877499` at the
same head passed the memory-first check and failed the fast-shell warning
check. Reruns of both workflows passed. On `main`, run `50675611081` at
`4c4c811` failed the fast-shell warning check on macOS, while runs at
`179771a` and `2206017` passed it.

The observed failures match load-dependent wall-time variance. The
memory-first check failed when one `sleep 0.05` sample measured above 0.2 s.
The fast-shell warning appears only when the measured shell-mode wall mean is
below the production 5 ms threshold, so a single `-S -r 1 -w 0 true`
invocation on a loaded macOS runner can measure above 5 ms and emit no
warning. This diagnosis is derived from the assertion ranges and the warning
condition in `src/report.f90`; the macOS runner load was not measured by this
session.

This increment changes only `test/cli_tests.sh` and this plan. It changes no
production source, warning threshold, report or export format, CLI behavior,
`Makefile`, CI workflow, user documentation, `bench/`, or `STATE.md`.

### Hardened assertions

- Benchmark mean for `--runs 5 -w 1 'sleep 0.05'` (`test/cli_tests.sh`,
  benchmark mean check): changed `[0.045, 0.2]` to `[0.045, 10.0]`. The lower
  bound is timing-safe because a `sleep 0.05` command cannot finish far below
  its requested duration. The upper bound rejects gross unit or scaling errors
  (1000x) and keeps over 100x headroom above the expected mean under host
  load. Heading, table row, unit, and precision checks are unchanged.
- Shell-mode compound mean for `-S --runs 5 --warmup 1 'sleep 0.05 && sleep
  0.05'` (`test/cli_tests.sh`, shell mode compound check): removed the
  platform-specific `0.2` and `0.5` upper bounds and use `[0.08, 10.0]` on
  both platforms. The lower bound keeps the check for a missing sleep duration
  or lost shell calibration. The upper bound rejects gross scaling errors
  without depending on macOS shell startup overhead.
- Default report single-sample `sleep 0.05` wall band (`test/cli_tests.sh`,
  default report check): changed `[0.045, 0.2]` to `[0.045, 10.0]`. Row labels,
  units, memory positivity, outliers line, and primary CI unit checks are
  unchanged.
- JSON metrics sanity single-sample `sleep 0.05` wall band
  (`test/cli_tests.sh`, JSON sanity check): changed `[0.045, 0.2]` to a finite
  check with `[0.045, 10.0]`. CPU sum, nonnegative CPU and user and system
  values, memory positivity, key order, counter shape, and single-run summary
  checks are unchanged.
- Start-time upper tolerances around the `sleep 1` JSON check
  (`test/cli_tests.sh`, JSON `start_time` check): widened the two upper bounds
  from 5.0 s to 30.0 s and kept the 0.5 s lower bound. The lower bound keeps
  the proof that the timestamp was captured before completion. The widened
  upper bounds still reject a future or session-unrelated timestamp without
  depending on CI scheduling.
- Prepare timing check (`test/cli_tests.sh`, prepare check): replaced the stale
  `Mean [s]:` parse with a parse of the current `  Wall Time` console table row
  for `--prepare 'sleep 0.5' --warmup 0 --runs 2 'true'` and a bounded check
  `0 < mean < 0.25`. The old parse selected an empty `prep_mean` because the
  report no longer prints `Mean [s]:`; `awk -v m=""` treated `m + 0` as `0`
  and passed with `prep_mean=[]` and `awk_rc=0` when measured on this host at
  `db73f334`. The new check requires a parsed table value and keeps a 0.5 s
  prepare duration at twice the upper bound, so a timed prepare fails while a
  fast benchmark with 0.5 s of preparation stays inside the bound.

### Memory-first CSV assertion

The old assertion checked exact header order, `B` and `s` units, positive
memory mean, and `0.045 <= float(row[8]) <= 0.2` on the single wall sample.
The new assertion keeps the exact header order, checks the exact command
`sleep 0.05`, keeps the `B` and `s` units, requires empty single-run stddev
fields in columns 3 and 9, parses every wall and memory statistic as a finite
number, requires equal mean, median, min, and max for each metric when count
is 1 (columns 2, 4, 5, 6 and 8, 10, 11, 12), and requires positive memory and
wall means. It rejects empty fields, malformed or non-finite numbers, wrong
units, wrong header order, and inconsistent single-run statistics. It no
longer fails because one `sleep 0.05` sample exceeds a tight wall upper bound.

### Fast-shell warning retry policy

The test keeps the exact expected stderr string with its leading blank
separator line and `  Warning: Command took less than 5 ms to complete. ...`,
keeps exit status 0, keeps the no-low-run-warning grep, and fails on any
unexpected stderr. It invokes `"$BIN" -S -r 1 -w 0 true` at most 10 times:

- An attempt passes when exit status is 0, stderr equals the exact expected
  string, and no `warning: only` line appears.
- A non-empty stderr that differs from the expected string fails immediately
  with the expected and observed strings in the diagnostic. A wrong message is
  not retried away.
- A non-zero exit status fails immediately with the attempt count, exit
  status, and stderr.
- An empty stderr with exit status 0 means the measured shell wall time did
  not cross the 5 ms threshold. The test retries until the bound is exhausted.
- When the bound is exhausted, the test fails with the attempt count, last exit
  status, and last stderr.

The production 5 ms threshold and warning text are unchanged. Deterministic
unit coverage in `test/test_export.f90` remains: `should_warn_fast_shell` is
checked at `0.004999` and the strict `0.005` boundary, with wall-metric,
shell-mode, and debug-mode exclusions; the exact warning message and
plain/yellow warning line formatting are asserted. `test/test_cli.f90` checks
warning color resolution. No deterministic unit test change was needed.

### Audit of remaining timing-sensitive assertions

| Assertion | Location in `test/cli_tests.sh` | Classification | Action |
|---|---|---|---|
| Benchmark mean `--runs 5 -w 1 'sleep 0.05'` | lines 68-111 | fragile upper bound | hardened to `[0.045, 10.0]` |
| Two-command `sleep 0.05` vs `sleep 0.10` ordering | lines 113-132 | sensitive to host-load outliers | hardened to `--runs 10` with `sleep 0.05` vs `sleep 0.50`; strict `second > first` kept |
| Shell compound mean | lines 786-804 | fragile platform-specific upper bound | hardened to `[0.08, 10.0]` |
| Prepare command not timed | lines 1465-1482 | stale vacuous parse | fixed |
| Default report `sleep 0.05` wall band | lines 2105-2150 | fragile upper bound | hardened to `[0.045, 10.0]` |
| Memory-first CSV wall band | lines 2574-2626 | fragile upper bound | replaced with format and single-run consistency checks |
| JSON sanity `sleep 0.05` wall band | lines 2701-2758 | fragile upper bound | hardened to finite `[0.045, 10.0]` |
| Unit JSON wall summary `< 5.0` | lines 3138-3139 | safe 100x upper bound | unchanged |
| Unit CSV wall mean `> 10.0` ms | lines 3172-3173 | safe lower bound | unchanged |
| Fast-shell warning single invocation | lines 4062-4095 | fragile threshold crossing | bounded retry of 10 attempts |
| Initial-run outlier `sleep 1.0` vs `sleep 0.01` | lines 4097-4117 | safe separation after PR #12 | unchanged |
| Timestamp tolerances around `sleep 1` | lines 1014-1044 | load-dependent upper bound | widened 5.0 s to 30.0 s |
| Markdown Change/Factor against JSON means | lines 449-461 | safe same-run relative check | unchanged |
| Report CI midpoint against table mean | lines 1182-1196 | safe same-run printed-precision check | unchanged |
| `--metrics time` CPU sum and positivity | lines 2154-2187 | safe positivity and same-run sum | unchanged |
| Shell export measured wall `<=` external wall | lines 927-984 | safe enclosing interval | unchanged |
| `test/test_iteration.py` and `test/test_streams.py` | those files | safe timeouts and event-count checks | unchanged |

The initial-run outlier fixture at lines 4097-4117 keeps its 1.0 s first run
and 0.01 s later runs after the PR #12 hardening. It has no absolute duration
threshold; the warning depends on the first sample remaining a clear outlier
among six runs. The two-command ordering check, Markdown Change/Factor check,
CI midpoint check, `--metrics time` CPU sum, and shell export enclosing-wall
check compare values from the same run and do not contain a tight absolute
wall band. `test/test_iteration.py` and `test/test_streams.py` use subprocess
timeouts (25 s to 90 s) and event counts without measured-duration bounds.

Remaining verification and CI limits: no macOS host is available locally, so
macOS behavior is observed only through CI. The bounded retry does not change
the 5 ms production threshold and cannot pass when every attempt measures above
the threshold; a reliable failure after 10 attempts remains a test failure. Hardware counter collection remains unavailable on hosts that deny
counter access, and the permission-denied path remains covered by deterministic
pure tests and skip-unavailable integration paths. The differential report
remains Linux x86_64 only and was not refreshed by this increment; macOS
reference parity, Windows behavior, and deferred macOS reference measurements
remain unprobed as recorded under Not probed and instrument limits.

## Verification and CI cleanup

The verification and CI cleanup increment ran on branch `verify/ci-cleanup`
from `main` at `453d576a9d2e7acee97033796181ac782f48d1b5` (tree
`0fc630e25c6f1c86fbba9cd23bfa2093d9d053be`). The changed files are
`test/verify_documentation.py`, `Makefile`, `.github/workflows/ci.yml`, and this
plan. No production source, existing test, `bench/` artifact, `STATE.md`,
`docs/measurement.md`, `README.md`, or user-facing document changed.

`test/verify_documentation.py` uses only the Python 3 standard library and no
network access. It resolves the repository root from the script path and runs
these checks:

- Markdown links and anchors: scan `README.md` and every `docs/*.md`, skip
  `http://`, `https://`, and `mailto:` targets, resolve relative targets, and
  verify GitHub-style heading anchors, including `-1`, `-2` suffixes for
  duplicate headings. The current tree reports 6 files, 43 links, and 33
  anchors checked, with 0 failures.
- Option list against `--help`: extract long options from option-definition
  lines in `--help` output and from option bullet lines in the `## Options`
  section of `docs/usage.md`, requiring every help option to be documented and
  allowing only the documented hidden/removed exceptions `--debug-mode`,
  `--min-benchmarking-time`, and `--reference`. The current tree reports 27
  help options, 30 documented options, 3 documented exceptions, and 0
  failures.
- Differential report consistency: parse `bench/differential-linux-x86_64.json`
  and check required top-level objects, total probe count, per-status and
  per-area/status summary counts, unique probe IDs, allowed statuses, zero
  `nondeterministic` statuses, and the pinned reference metadata (`commit
  c5161524980522320c7d3425e714cc0965a869a5`, version `hyperfine 2.0.0`, size
  1,390,536 bytes, sha256
  `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`). It does
  not assert a fixed probe count or candidate hash/size. The current report
  passes with 307 probes: 220 `match`, 83 `diverge`, 4 `unavailable`, and 0
  `nondeterministic`.

`make test` runs `python3 test/verify_documentation.py ./$(BIN_DIR)/hyperfart`
after the existing CLI and streams checks. The script took 0.0355 s in one
local run measured with shell `date +%s.%N` on the Linux x86_64 host. With the
new script wired into `make test`, `make clean && make build && make test`
exited 0 in 53.50 s measured by shell `date +%s.%N`; the combined build and
test log contained zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the
new check ran inside `make test`, and all existing tests passed unchanged. The
rebuilt `bin/hyperfart` measured 394,184 bytes, sha256
`0ec45918dd0a4d0ef54a4394193a5804f072a15ee445bbf4a2d82828b1603c8d`, stripped;
the source did not change, so this remains an unchanged-source observation.
The differential report sha256 remains
`e83b208318179cf2ac93d28e8d7f469b067ee70cedabc86b832cf6ec05f3dec1`, and the
five historical bench JSON hashes remain unchanged:
`verification-baseline-linux-x86_64.json`
`ad5b7c94892c2a564331af69f05cd24fb4e076d9cb15f28e69070c45c8da38a6`,
`baseline-linux-x86_64.json`
`8db997a913024e259ce36449db3dbea718de9460e225666f1a950fb8505838e2`,
`build-variants-linux-x86_64.json`
`51fde479c39c83c47bd3121be97a02fa52fddd49b4decf0546c26dee5dd4a8cf`,
`adopted-build-linux-x86_64.json`
`6c15298d2e735589a647748bba95e768e4a4d55e688ba52d288b465a6ae88558`, and
`tool-overhead-linux-x86_64.json`
`808670738b8f12a17ea83494e48b721568da9bc51b518b4e2260b9c66eb79800`.

`.github/workflows/ci.yml` adds `timeout-minutes: 30` to the existing `test`
job. No new job or matrix entry was added, and the CI steps and commands are
unchanged. The recorded job durations on the PR #25 merge and ledger runs are
76 s to 97 s for `ubuntu-latest` and 169 s to 186 s for `macos-26`. The new
check runs inside the existing `make test` step on both platforms and is
expected to add under 1 s per job (0.0355 s locally in one run). The 30-minute
limit has an 80% threshold of 24 minutes (1,440 s), which is at least 7.7 times
the recorded macOS maximum of 186 s.

CI scope decisions:

- Routine CI runs the fast deterministic documentation, option-list, and
  differential-report checks inside `make test` on `ubuntu-latest` and
  `macos-26`. No new job is added.
- The differential probe script is not added to routine CI. It requires the
  pinned hyperfine reference build and Rust `1.99.1` toolchain. Automatic-unit
  report probes now use `sleep 0.05` so the measured mean does not cross the
  1 ms automatic-unit boundary under host load; the differential report remains
  a manual Linux refresh after CLI, report, export, parameter, or probe
  changes, using up to three bounded full attempts and recording provenance and
  observed evidence instead of adding a brittle parity assertion to CI.
- The tool-overhead measurement is not added to routine CI. It requires GNU
  `/usr/bin/time`, records shared-host measurements, and produces evidence
  rather than a deterministic pass/fail gate.
- macOS reference parity and permission-denied counter probing remain
  unmeasured on this Linux host and in the current CI matrix. CI builds and
  tests hyperfart on macOS but does not build a macOS reference binary or
  provide a restricted performance-counter environment. Both remain deferred
  with no invented measurements.

## Tracked findings outside this increment

Increment 1 closed the tracked findings for child I/O, randomized offset,
environment display/unused detection, and export creation/report cleanup
ordering. Increment 4 closed the counter findings for metric names, counter
units, `--metrics all` counter inclusion, shell availability, Linux collection
with reference collection scope, per-run integer and presence storage, counter
report/CSV/Markdown/JSON fields, post-collection explicit failure, and
skip-unavailable omission. Increment 2 closed the run-bound, hidden-option,
debug mock executor, and automatic-selection findings: `-m`/`-M`/`-r`
parsing, conflicts, defaults, and validation; hidden `--min-benchmarking-time`
float parsing and edge behavior; hidden `--debug-mode` conflicts, mock timing,
no-launch and no-counter behavior, skipped pre-run availability, post-collection
counter failure, and `--metrics all` debug filtering; initial recorded run,
preparation/conclusion/shell overheads, min/max bounds, warmup exclusion, exact
`-r`, dynamic result counts, and counter collection on every recorded direct
run. Increment 3b closed the export findings: AsciiDoc and org-mode formats,
`-` stdout for all five formats with final-only emission and placement,
reference JSON schema and alphabetical summary over all complete collected
metrics, reference JSON/CSV notation, reference export labels, creation order,
and intermediate rewriting after each completed benchmark. Increment 5 closed
the report presentation findings: `--style` parsing, resolution, conflicts, and
help; reference table layout, labels, automatic units, comparison columns,
single-run layout, ANSI color placement, and compact layout below width 110;
retained `Outliers:`, `95% CI`, and Cohen's d lines with the retained-line
exception scope; reference warning policy and calibration diagnostic; the
retained-outlier-count differential normalization rule and self-check; and the
hardened report assertions in `test/cli_tests.sh`, `test_export.f90`, and
`test/test_statistics.f90`. The `hyperfart_version` metadata identity remains an
explicit compatibility exception, and `docs/usage.md`, `docs/output.md`, and
`docs/compatibility.md` describe the implemented behavior. Tracked limits
remaining outside this increment:

- Identity and limits: help/version/usage program-name substitution and the
  `exit_export_duplicate` usage line remain the identity exception; the JSON
  metadata key/version identity has its own explicit exception; the 12-decimal
  parameter scan and invalid debug-input diagnostic remain documented
  exceptions; macOS reference behavior and permission-denied counter collection
  remain unprobed instrument limits.
- Interactive terminal output: `--style` parsing, selection, colors, report
  table, and compact layout follow the reference. Interactive progress
  rendering was implemented in increment 8 and matches the nine progress
  probes under the documented timing and transient-frame normalization;
  remaining progress limits are the display-width exception and Windows
  spinner and console behavior (platform exception). The live mid-run resize
  probe `progress_resize_stderr_tty_w80_to_w40` matches, and
  `diagnostics_error_prefix_full` matches the post-clap `Error:` color. The
  `--style` help text uses the reference description of interactive elements.
- The differential report's remaining 83 divergences are accounted for by 37
  identity-substitution probes, 23 probes whose `out.json` effect differs only
  by metadata identity (seven debug probes have no other difference), 21 probes
  whose only difference is retained stdout lines (`life_failure_cleanup`,
  `life_failure_cleanup_export`, `export_stdout_csv`, the 17 report probes, and
  `fail_later_command`), `export_stdout_json` (retained stdout lines plus JSON
  metadata identity in its stdout export), and the 12-decimal scan exception
  `param_scan_decimal_12_places`. Of the 23 JSON file-effect probes, the 16
  non-debug probes also differ on the retained `Outliers:`, `95% CI`, and
  Cohen's d stdout lines. Invalid debug input has no probe and exits 1 with an
  `Error: Invalid --debug-mode ...` diagnostic where the reference panics with
  exit 101. The console single-run layout matches the reference with no
  standard-deviation cell while JSON uses null and CSV uses an empty field.

## Increment record: debug numeric notation and report probe stability

This increment ran on branch `fix/debug-notation-probe-stability` from `main`
at `e9c202dab0d8267184155b5a1566827f1071a85b`. The changed files are
`src/metrics.f90`, `src/export.f90`, `src/report.f90`, `test/test_metrics.f90`,
`test/test_export.f90`, `test/cli_tests.sh`, `test/differential_hyperfine.py`,
the new `test/test_probe_definitions.py`, `Makefile`,
`docs/compatibility.md`, `docs/output.md`, `docs/hyperfine-parity-plan.md`, and
the refreshed `bench/differential-linux-x86_64.json`. All other `bench/`
artifacts are unchanged.

The production changes are:

- `src/metrics.f90`: `is_zero` now calls `is_exact_zero`, so positive zero and
  negative zero are zero and subnormals such as `5e-324` are not. Automatic
  unit selection therefore chooses `ns` for the smallest subnormal. Fixed-width
  real buffers in `format_fixed` and `format_change_value` are 512 characters.
- `src/export.f90`: `format_shortest_decimal` handles exact zero separately,
  preserves its sign with `ieee_signbit`, and uses the same sign source for
  finite values. Negative zero emits `-0.0` in JSON and `-0` in CSV; the
  smallest subnormal emits `5e-324` in JSON and a 326-character fixed decimal
  in CSV.
- `src/report.f90`: the fixed-width real buffer in `format_effect` is 512
  characters.
- `test/differential_hyperfine.py`: the report probes with stdout focus and
  automatic unit selection use `sleep 0.05` instead of `true`:
  `report_default_nontty`, `report_single_run`, the six `report_style_*`
  probes, `report_tty_auto_narrow`, `report_tty_auto_wide`, and
  `report_outliers_line`. Probe count, normalization rules, focus fields, and
  run counts are unchanged.
- `test/test_probe_definitions.py` loads the probe definitions and fails when
  an automatic-unit report probe uses bare `true` or when the `report_style_*`
  family does not share `sleep 0.05`. `Makefile` runs it inside `make test`
  after `verify_documentation.py`.

Red-phase evidence on `e9c202d` before the production changes:

- `make bin/test_metrics bin/test_export` built the new assertions. Running
  `./bin/test_metrics` exited 2 with `At line 748 of file src/metrics.f90` and
  `Fortran runtime error: End of record`, plus assertion failures `is zero
  false at subnormal`, `is zero false at smallest subnormal`, and `wall
  smallest subnormal unit ns` (actual `s`, expected `ns`). The abort occurred
  at the first overflowing fixed-width write, before the later
  `format_change_value` assertion.
- Running `./bin/test_export` exited 1 with failures `json negative zero`
  (actual `0.0`, expected `-0.0`), `csv negative zero` (actual `0`, expected
  `-0`), `json smallest subnormal` (actual `0.0`, expected `5e-324`), and
  `csv smallest subnormal` (actual `0`, expected the 326-character decimal).
- Running `python3 test/test_probe_definitions.py` exited 1, reporting bare
  `true` for the 11 automatic-unit report probes and a non-sleep style family.
- `sh test/cli_tests.sh ./bin/hyperfart` exited 1 with failures for negative
  zero (exit 0, JSON measurement `0.0`), subnormal (exit 0, JSON `0.0`), and
  max-double console report (exit 2).

Green-phase evidence on the final tree:

- `make clean` exited 0 in 0.003 s and `make build` exited 0 in 4.106 s. The
  build log contained zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`.
  `bin/hyperfart` is 394,184 bytes, sha256
  `7314416df51e4c56a8df46bbc45a11af98a5e09172524ea2bf5cce8d61803c14`,
  stripped.
- `make test` exited 0 in 47.232 s. The test log contained zero lines matching
  `Warning:|Error:|:[0-9]+:[0-9]+:`. `test/verify_documentation.py` reported
  307 probes (220 match, 83 diverge, 4 unavailable, 0 nondeterministic), and
  `test/test_probe_definitions.py` reported that automatic-unit report probes
  use stable sleep workloads.
- Direct debug-mode checks against the reference produced: `sleep -0.0` JSON
  measurement `-0.0`, mean `0.0`, median/min/max `-0.0`; CSV mean `0`,
  median/min/max `-0`; `sleep 5e-324` JSON `5e-324`, CSV field length 326
  (`0.` plus 323 zeros plus `5`), console `0.0 ns`, Markdown
  `Mean Wall Time [ns]`; `sleep 1.7976931348623157e308` exit 0 with the
  307-character `Wall Time` value and unit `h` on stdout and empty stderr.
- The differential refresh ran once (exit 0, 44.072 s) with the pinned
  reference command recorded under CI verification and refresh policy. The
  report records 307 probes (220
  match, 83 diverge, 4 unavailable, 0 nondeterministic), reference metadata
  unchanged (1,390,536 bytes, sha256
  `81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
  version `hyperfine 2.0.0`, commit
  `c5161524980522320c7d3425e714cc0965a869a5`), candidate sha256
  `7314416df51e4c56a8df46bbc45a11af98a5e09172524ea2bf5cce8d61803c14`, and
  report sha256
  `bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65`.
  The report's automatic-unit report probes contain `sleep 0.05`.

## Correction record: two-command ordering check hardening

This correction runs on branch `fix/debug-notation-probe-stability` from
`9a130ee4c1479429874885d04311d79a27f9a940`. The new commit is
`953d73071f6952228845b31703dee79d33a6dcf1`. The changed files are
`test/cli_tests.sh` and
`docs/hyperfine-parity-plan.md`. No production source, `Makefile`, CI workflow,
`bench/`, or `STATE.md` changed.

The prior classification of the two-command ordering check as a safe relative
same-run comparison was falsified by macOS run `50712273965` at
`9a130ee4c1479429874885d04311d79a27f9a940`, which failed
`test/cli_tests.sh:113-132` with `FAIL: two-command second mean > first
(first=0.1268 second=0.1165)` for `--runs 5 'sleep 0.05' 'sleep 0.10'`. The same
commit passed both platforms in run `50712277494`. The 0.05 s separation was
smaller than the observed host-load perturbation.

`test/cli_tests.sh` now runs `--runs 10 'sleep 0.05' 'sleep 0.50'` and keeps the
exit-code check, the two-mean parser, and the strict `b + 0 > a + 0` comparison
without an ordering tolerance. The 0.45 s separation is 5.9 times the observed
macOS first-mean excess of 0.0768 s (0.1268 s measured against 0.05 s nominal),
and 10 runs halve the effect of the same total excess on the mean to about
0.038 s, leaving about 0.41 s margin. This margin calculation is a hypothesis
for the macOS runner; falsifier: a new-head macOS CI run that fails the hardened
check.

Local measured evidence on this Linux x86_64 host with `bin/hyperfart` sha256
`7314416df51e4c56a8df46bbc45a11af98a5e09172524ea2bf5cce8d61803c14` (unchanged):

| Command | Observed means (s) | Wall duration |
|---|---:|---:|
| `--runs 5 'sleep 0.05' 'sleep 0.10'` | 0.0525 / 0.1005 | 0.77 s |
| `--runs 10 'sleep 0.05' 'sleep 0.50'` | 0.0505 / 0.5005 | 5.51 s |
| `--runs 10 'sleep 0.50' 'sleep 0.05'` (falsifier) | 0.5018 / 0.0505 | not timed |

The reversed-order falsifier command exited 0 and the same `awk -v a="$first"
-v b="$second" 'BEGIN { exit !(b + 0 > a + 0) }'` guard exited 1, so the check
still rejects inverted ordering.

Local gates:

- `sh test/cli_tests.sh ./bin/hyperfart` exited 0 in 23.21 s with
  `ok: two-command second mean > first (first=0.0505 second=0.5006)`.
- `make clean && make build && make test` exited 0 in 52.84 s with zero lines
  matching `Warning:|Error:|:[0-9]+:[0-9]+:`. `bin/hyperfart` is 394,184 bytes
  with sha256
  `7314416df51e4c56a8df46bbc45a11af98a5e09172524ea2bf5cce8d61803c14`.
  `test/verify_documentation.py` reported 307 probes (220 match, 83 diverge, 4
  unavailable, 0 nondeterministic).

Pre-commit baseline on this host: `bin/hyperfart` sha256
`7314416df51e4c56a8df46bbc45a11af98a5e09172524ea2bf5cce8d61803c14`; the old
pair took 0.77 s and the new pair took 5.51 s, a 4.74 s increase.

CI evidence at commit `953d73071f6952228845b31703dee79d33a6dcf1`: push run
`50713450385` and pull_request run `50713455732` both completed with success on
`ubuntu-latest` and `macos-26`. Job durations were 90 s for `ubuntu-latest` and
197 s for `macos-26` in run `50713450385`, and 97 s for `ubuntu-latest` and
173 s for `macos-26` in run `50713455732`. The `macos-26` job in run
`50713450385` was 6 s longer than the 186 s pre-correction maximum.

## Increment record: memory-leak and resource-release audit

This increment runs on branch `fix/leak-resource-audit` from `main` at
`601c6d40ababef0b814a014e68a5698af589e6c0`. The changed files are
`src/main.f90`, `test/test_spawn_actions.c`, `test/test_posix.f90`,
`test/test_export.f90`, new `test/leak_audit.sh`, `Makefile`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and new
`bench/leak-audit-linux-x86_64.json`. Existing `bench/` files and scripts are
byte-identical, `STATE.md` is unchanged, and `.github/workflows/ci.yml` is
unchanged.

The production change is in `src/main.f90`:

- `style_raw` is removed. `resolve_output_style` receives `opts%style` when it
  is allocated and `''` otherwise, so the deferred-length copy at the old
  `main.f90:208-210` is not allocated.
- `shell_operator` is deallocated after each command's shell-syntax check, so
  the deferred-length result of `first_unquoted_operator` at the old
  `main.f90:235` is released before the loop advances or the program exits.

Test and gate changes:

- `test/leak_audit.sh` runs 11 representative executable paths under Valgrind
  Memcheck with `--leak-check=full --show-leak-kinds=all --track-fds=yes
  --error-exitcode=99`. It requires 0 bytes in 0 blocks for definitely lost,
  indirectly lost, and possibly lost, `FILE DESCRIPTORS: N open (N inherited)`
  with no listed new descriptor, the expected exit code, and
  `ERROR SUMMARY: 0 errors`.
- `Makefile` runs `sh test/leak_audit.sh` from `make test` only when
  `command -v valgrind` succeeds; otherwise it prints
  `skip: leak audit (valgrind not installed)` and continues with the
  platform-neutral tests.
- `test/test_spawn_actions.c` adds 100 create/destroy cycles for null, file,
  and pipe child I/O policies, 50 input/output open-failure cycles, a spawned
  `cat` file-policy run, a spawned `true` pipe drain and
  `after_spawn` failure path, with a full descriptor snapshot comparison for
  each section. The child commands are resolved through `PATH` (`cat` and
  `true`), so the test runs on Linux and macOS.
- `test/test_posix.f90` adds 25 prepare/run/release cycles with a descriptor
  snapshot comparison.
- `test/test_export.f90` adds 50 JSON export and creation cycles, 20 CSV write
  cycles, 50 missing-directory open-error cycles, and a `/dev/full` write-error
  check guarded by device presence, each with a descriptor count comparison.

Red evidence on the baseline head `601c6d4`:

- `sh test/leak_audit.sh ./bin/hyperfart` exited 1 with 8 failing cases of 11:
  `direct`, `exports`, `counters`, `shell`, `lifecycle`, `scan`,
  `export-error`, and `debug-error`. Each failure reported `exit 99` from
  Valgrind and the detected losses; for example `direct` reported
  `definitely lost: 2 bytes in 2 blocks`, `exports` reported 2 bytes in 2
  blocks, `export-error` and `debug-error` reported 1 byte in 1 block, and
  every case reported `FILE DESCRIPTORS: 3 open (3 inherited)`.
- Debug-build attribution on the baseline head put the definite losses at
  `main.f90:210` (`style_raw = ''`) and `main.f90:235`
  (`shell_operator = first_unquoted_operator(...)`). `--style full` reported
  5 bytes in 2 blocks (4 bytes at `main.f90:208` plus 1 byte at
  `main.f90:235`). No baseline matrix case reported indirect or possible
  losses, and no case listed a new descriptor.
- The new platform-neutral child I/O, export-release, and posix-cycle tests
  passed on the baseline head; no descriptor or allocation-release defect was
  found in those release paths.

Green evidence on the fixed tree:

- `sh test/leak_audit.sh ./bin/hyperfart` exited 0 in 3.857 s with 11 passing
  cases and `passed: leak audit (11 cases)`.
- The 47-case audit matrix in `bench/leak-audit-linux-x86_64.json` reports
  0 bytes in 0 blocks for definitely lost, indirectly lost, and possibly lost
  in every case, and `FILE DESCRIPTORS: 3 open (3 inherited) at exit` with no
  listed new descriptor in every case. The matrix includes version and help,
  CLI parse and validation errors, direct mode, `--metrics all` and
  `--metrics cpu_cycles`, all five exports, stdout export targets, intermediate
  export rewriting, export creation and write errors, parameter scans, shell
  mode and shell errors, input/output files, lifecycle success and each
  lifecycle failure, warmup and prepare/conclude overhead, report warnings,
  debug mode, shell-syntax and assignment guard errors, and missing shell
  calibration.
- Debug-build attribution for every still-reachable record in the JSON file
  resolves to a hyperfart source line under `src/` (`cli.f90`, `export.f90`,
  `main.f90`, `metrics.f90`, `posix.f90`, `tokenizer.f90`). No reported block
  resolves to gfortran runtime startup, libc, or the dynamic loader, so the
  runtime-baseline non-finding is 0 bytes in 0 blocks.
- The remaining still-reachable blocks are process-lifetime state owned by the
  `hyperfart` program (`opts`, `raw_args`, stored `results`, prepared command
  buffers, and error-message buffers on the active exit path), retained
  because `terminate_process` at `src/posix.f90:688-691` calls C `exit` to
  preserve exit codes and avoid Fortran `STOP` stderr output. The state is
  owned by the `hyperfart` main program and CLI parse state (`src/main.f90`,
  `src/cli.f90`); no external owner action is assigned. Production
  scaling measurements show bounded state: `--runs 1 true` leaves 45 blocks
  (2,376 B), `--runs 50 true` leaves 45 blocks (10,413 B) with byte growth from
  per-run samples, `--warmup 50 --runs 1 true` leaves 47 blocks (2,418 B), and
  `-P n 1 50 --runs 1 true` leaves 1,425 blocks (115,049 B) from per-command
  results. The pre-fix production values were 47 blocks (2,378 B) for
  `--runs 1 true`, 47 blocks (10,415 B) for `--runs 50 true`, 49 blocks
  (2,420 B) for `--warmup 50 --runs 1 true`, and 1,427 blocks (115,051 B) for
  `-P n 1 50 --runs 1 true`, each including the 2 definitely lost blocks.
- Behavior comparison used a baseline build from `601c6d4` (sha256
  `7314416df51e4c56a8df46bbc45a11af98a5e09172524ea2bf5cce8d61803c14`) and the
  fixed binary. Stdout, stderr, exit status, and normalized export bytes
  matched for `--version`, `--help`, invalid option, invalid runs, invalid
  min-time, invalid debug input, export creation error, shell-syntax guard,
  assignment guard, missing shell, shell counter error, and debug-mode
  JSON/CSV/Markdown/AsciiDoc/org-mode single and multi-command exports (JSON
  `start_time` normalized). A non-debug lifecycle failure differed only in its
  measured wall-time and memory values between separate runs; stderr and exit
  status matched. Falsifier: a byte difference in any deterministic stdout,
  stderr, exit status, or export file comparison.

Local gates:

- `make clean && make build` exited 0 in 3.68 s. `bin/hyperfart` is 394,184
  bytes, sha256
  `c07911ef80898f84f217caae880505cd5b62f7463c094e1d9ba49b508c02d436`,
  stripped `-Os`.
- `make test` exited 0 on the code/test head `63d75e5` in 39.95 s (50.75 s on
  the preceding head `a1ca9de`) with zero lines matching
  `Warning:|Error:|:[0-9]+:[0-9]+:`. `test/verify_documentation.py` reported
  307 probes (220 match, 83 diverge, 4 unavailable, 0 nondeterministic). The
  11-case Valgrind gate added 3.857 s on this host. On ubuntu-latest,
  `.github/workflows/ci.yml` installs valgrind with the compiler and python
  packages, so `make test` runs the 11-case gate there. On macos-26, valgrind
  is absent, so `make test` prints
  `skip: leak audit (valgrind not installed)` and still runs the
  platform-neutral tests.
- CI evidence at commit `63d75e5c653a022c4b8fcafc6e4c39ee55ee55eb`: push run
  `50716361933` and pull_request run `50716366607` both completed with success.
  Job durations were 98 s for ubuntu-latest and 122 s for macos-26 in run
  `50716361933`, and 89 s for ubuntu-latest and 190 s for macos-26 in run
  `50716366607`. At docs-only head
  `3f43799ff18c8a46bfc8bdf22baec4b96423e219`, push run `50716853458` and
  pull_request run `50716859724` both completed with success; job durations
  were 99 s for ubuntu-latest and 163 s for macos-26 in run `50716853458`, and
  97 s for ubuntu-latest and 147 s for macos-26 in run `50716859724`.
- CI evidence at commit `a4a26667f85973c01502e787f8cc57afd89a7f03`: push run
  `50717706660` and pull_request run `50717712482` both completed with success.
  Ubuntu job durations were 83 s (push) and 85 s (pull_request); macOS job
  durations were 156 s (push) and 149 s (pull_request). The Ubuntu logs contain
  `passed: leak audit (11 cases)` and no `skip: leak audit` line; the macOS logs
  contain `skip: leak audit (valgrind not installed)`.

## Increment record: performance profiling and export numeric-formatting optimization

This increment runs on branch `perf/export-numeric-formatting` from `main` at
`f94f49da9cddbbccb388aaa29f189004bd3b1738`. The changed files are
`src/export.f90`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and
the new `bench/performance-profile-linux-x86_64.json`. No existing `bench/`
artifact or script changed, `STATE.md` is unchanged, and
`.github/workflows/ci.yml`, `Makefile`, tests, and other `src/` files are
unchanged.

The production change is limited to `format_shortest_decimal` in
`src/export.f90`:

- The per-iteration `fmt = '(ES40.' // integer_to_text(p - 1) // 'E3)'`
  construction and dynamic format write are replaced by a local parameter table
  `precision_formats(17)` containing the literal `(ES40.0E3)` through
  `(ES40.16E3)` descriptors. The `p = 1..17` loop, read-back `same_real` check,
  empty-result fallback, and all conversion logic after the loop are unchanged.
  `integer_to_text` remains used for exponent formatting and other export
  diagnostics.

Profile record on this host and toolchain:

- Host: `Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9 9950X3D
  16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB,
  `perf_event_paranoid = 2`; load 1.0 to 1.8 during the runs.
- Toolchain: GNU Fortran and GCC 15.2.1 20260604, GNU Make 4.4.1, Python
  3.14.11, GNU strip 2.47.0, valgrind 3.28.1, perf 7.3.9.
- Baseline production binary at `f94f49d`: 394,184 bytes, sha256
  `c07911ef80898f84f217caae880505cd5b62f7463c094e1d9ba49b508c02d436`, built
  by `make clean && make build` in 3.74 s.
- Debug attribution build command and full profile tables are in
  `docs/measurement.md` and `bench/performance-profile-linux-x86_64.json`.
- Instruments: `perf stat --no-inherit` parent-only user-space counters;
  perf call graphs unavailable under `perf_event_paranoid = 2`; callgrind
  3.28.1 parent instructions on the `-g -Os` no-strip debug build; tool
  overhead from `bench/tool-overhead-linux-x86_64.py`; end-to-end
  `os.posix_spawn`/`os.wait4` repeats. Child exec and child CPU are outside
  callgrind and outside `perf stat --no-inherit`; callgrind distorts syscalls
  and wall time; Memcheck is not a timing instrument; tool-overhead residuals
  include CSV export, spawn/exec accounting, and timer granularity; shell-mode
  tool-only CPU remains non-separable in that protocol. Spawn-path callgrind
  totals vary with randomized environment offset length; real parameter-scan
  totals vary with measured timing values and precision iterations.

Baseline profile summary (details and per-workload shares in
`docs/measurement.md`):

- Startup: `--version` 402,045 Ir, with dynamic loader self attribution
  277,069 (68.9%), `do_lookup_x` 97,103 (24.15%), `MAIN__` inclusive 44,347
  (11.03%), and `parse_cli` inclusive 12,828 (3.19%). `--help` 1,015,823 Ir,
  with libc `memcpy` 472,680 (46.53%) and `usage_text` inclusive 603,259
  (59.39%).
- Direct spawn: `--warmup 0 --runs 50 --style none true` 3,810,134 Ir with
  `run_prepared_command` 59.74%, `set_process_environment` 37.67%, libc `setenv`
  19.49%, `to_c_string` 18.75%, `set_iteration` 12.91%, `median` 6.98%, and
  `benchmark_when` 5.69%. Perf parent-only 2.222 ± 0.261 ms and 3,561,377 ±
  82,579 instructions over 10 samples.
- Shell calibration: `-S --warmup 0 --runs 1 --style none true` 2,784,837 Ir
  with `calibrate_shell` 82.34% and `set_process_environment` 43.54%;
  `--runs 20` 3,908,702 Ir with `calibrate_shell` 54.96%. Child shell CPU is
  outside parent instructions and shell-mode tool-only CPU is not separable in
  the existing tool-overhead record.
- Statistics and report: debug 50 runs one command 1,910,667 Ir with
  `set_iteration` 26.39%, `median` 12.76%, `count_outliers` 9.11%,
  `render_report` 9.67%, `_gfortran_st_write` 14.19%; two commands 3,388,682 Ir
  with `set_iteration` 28.02%, `assemble_command_result` 16.58%, `median`
  14.38%, `render_report` 12.19%, `count_outliers` 10.27%.
- Exports: debug 10 runs five formats 2,418,824 Ir with
  `format_shortest_decimal` 57.84%, `integer_to_text_default` 17.52%,
  `_gfortran_transfer_real` 11.82%; real scan `-P n 1 5 --runs 1 --style none
  --export-csv ... true` 24,837,810 Ir with `format_shortest_decimal` 95.88%,
  `_gfortran_st_write` 27.85%, and `integer_to_text_default` 22.62%
  (5,617,619 Ir). Deterministic debug precise scan 18,219,497 Ir with
  `format_shortest_decimal` 95.06% and `integer_to_text_default` 4,045,238 Ir
  (22.20%).

Before/after optimization evidence (same host, debug build, and workloads):

- Callgrind `Ir`: `scan_real5` 24,837,810 to 19,659,444 (-20.8%);
  deterministic `scan_dbg_precise5` 18,219,497 to 13,810,780 (-24.2%); debug 10
  runs five exports 2,418,824 to 2,053,634 (-15.1%).
- Perf `--no-inherit` 10 samples: `scan_real5` instructions 22,850,722 ±
  522,886 to 17,644,063 ± 362,685 (-22.8%), task-clock 2.082 ± 0.127 ms to
  1.725 ± 0.101 ms (-17.2%), cycles 8.513 ± 0.214 M to 6.663 ± 0.168 M
  (-21.7%); exports 10 runs instructions 2,249,826 ± 57 to 1,933,417 ± 56
  (-14.1%), task-clock 0.600 ± 0.104 ms to 0.611 ± 0.100 ms (+1.8%, within
  noise); deterministic `scan_dbg5` instructions 1,733,000 ± 3 to 1,507,770 ± 9
  (-13.0%). `direct50` instructions 3,561,377 ± 82,579 to 3,576,492 ± 135,579
  (+0.4%, within noise); `shell1` 2,638,285 ± 126,073 to 2,601,576 ± 95,409
  (-1.4%, within noise); `shell20` 3,805,025 ± 161,705 to 3,799,268 ± 187,498
  (-0.2%); `--version` 379,671 and `--help` 598,636 unchanged; debug report
  instructions 1,774,104 and 3,139,973 unchanged.
- End-to-end 50 samples alternating baseline and after: `scan_real5` wall
  0.002963 ± 0.000888 s to 0.002516 ± 0.000222 s and CPU 0.002801 ± 0.000164 s
  to 0.002451 ± 0.000167 s (-12.5%); exports 10 runs wall 0.000549 ± 0.000042 s
  to 0.000521 ± 0.000031 s and CPU 0.000489 ± 0.000040 s to 0.000460 ±
  0.000024 s (-5.9%). Direct-mode wall and CPU include child and spawn time;
  exports debug mode launches no child but still includes spawn/exec/wait
  overhead.
- Export byte parity: baseline and after outputs are byte-identical for CSV,
  Markdown, AsciiDoc, and org-mode and identical in JSON after normalizing only
  the `start_time` value for the deterministic five-export workload and
  deterministic debug parameter scan; console report bytes and negative-zero
  CSV match. The falsifier was a reduction within sample variance, any output
  byte difference, or any differential probe status change; instruction
  reductions on both export workloads exceed variance and no byte or status
  changed.

Local gates:

- `make clean && make build` exited 0 in 3.82 s with zero lines matching
  `Warning:|Error:|:[0-9]+:[0-9]+:`. `bin/hyperfart` is 394,184 bytes, sha256
  `6a62f4dfae4a8c61490fed9128f04a2fea7b5d4d3e4340e07a0f394f5e97e7db`,
  stripped `-Os`.
- `make test` exited 0 in 54.45 s with zero lines matching
  `Warning:|Error:|:[0-9]+:[0-9]+:`. `test/verify_documentation.py` reported
  307 probes (220 match, 83 diverge, 4 unavailable, 0 nondeterministic); the
  11-case leak audit passed; `test/test_probe_definitions.py` passed.
- A full differential run to `/tmp/hf-prof/differential-after.json` exited 0
  with 307 probes (220 match, 83 diverge, 4 unavailable, 0 nondeterministic),
  identical per-probe statuses and `effect_numeric_formats`, and
  `repeat_consistent` values to `bench/differential-linux-x86_64.json`.
  `bench/differential-linux-x86_64.json` stayed unchanged at sha256
  `bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65`.
  The temporary run's timing-dependent stdout unit/factor differences on 8
  probes are the known normalization scope and not status changes.

CI evidence at commit `e033f6c2dbda22abd8ded8c951c0944356cb6cc4`: push run
`50720154267` and pull_request run `50720165924` both completed with success on
`ubuntu-latest` and `macos-26`. In run `50720154267`, job durations were 110 s
for `ubuntu-latest` and 154 s for `macos-26`; in run `50720165924`, job
durations were 115 s for `ubuntu-latest` and 128 s for `macos-26`. The Ubuntu
logs contain `passed: leak audit (11 cases)` and no `skip: leak audit` line;
the macOS logs contain `skip: leak audit (valgrind not installed)`. Both logs
report `ok: differential report consistency: 307 probes (220 match, 83
diverge, 4 unavailable, 0 nondeterministic)`. Durations stay within the recent
run range and far below the 1,440 s 80% threshold and 1,620 s margin for the
30-minute timeout; no new CI gate or timing-sensitive assertion was added.

Ranked follow-up bottlenecks (proposals, not implemented in this increment):

1. **Remaining export numeric formatting loop.** After the change,
   `format_shortest_decimal` remains 94.44% of `scan_real5` parent instructions
   (18,565,572 of 19,659,444) and 50.42% of the five-export workload, with
   `_gfortran_transfer_real` 24.32%, `_gfortran_st_write` 20.60%, and
   `_gfortran_st_read` 6.48% on `scan_real5`. Replacing or reducing the
   repeated formatted write/read-back loop is parity-sensitive and needs a
   separate increment with exact round-trip and notation tests.
2. **Spawn-path environment and C-string handling in `src/posix.f90` and
   `src/main.f90`.** Bulk `to_c_string` conversion (18.75% self in `direct50`,
   26.95% in `shell1`), the `set_process_environment`/`setenv` path (37.67%
   inclusive and 19.49% libc `setenv` in `direct50`; 43.54% and 17.63% in
   `shell1`), lazy failure-phrase formatting (`benchmark_when` 5.69%), and
   fast decimal iteration formatting (`set_iteration` 12.91% to 28.02%) are
   the measured parent costs. Any change must preserve child environment
   contents, diagnostics, and iteration values.
3. **Statistics in `src/main.f90` and `src/statistics.f90`.** `median`
   allocates and sorts a copy for every metric (6.98% self in `direct50`,
   12.76% in one-command debug report, 14.38% inclusive in two-command debug
   report), `count_outliers` calls `median` twice more per metric (9.11% and
   10.27%), and debug mode processes all 10 metrics even when counter metrics
   are absent. Expected gain is smaller and concentrated in debug and
   multi-metric runs.
4. **Report formatting in `src/report.f90`.** Two-command debug
   `render_report` is 12.19% inclusive with `_gfortran_st_write` 15.96% and
   `integer_to_text_default` 12.46%; lower priority than spawn and export
   paths.
5. **Startup.** `--version` is 402,045 Ir with 277,069 Ir (68.9%) in dynamic
   loader self attribution and `parse_cli` 12,828 Ir (3.19%); hyperfart source
   has little measured headroom, and changing linking or startup runtime is
   outside this increment.
6. **Shell calibration and shell-mode tool-only CPU separation.** Fifty shell
   spawns dominate shell-mode wall time; one recorded run costs 2,784,837 Ir
   with 82.34% in `calibrate_shell`, driven by the same environment/C-string
   path. Child shell CPU remains outside parent instructions and outside the
   existing shell-mode tool-only CPU record; define and implement a separation
   methodology in a later increment before attributing shell calibration gains.

The later increment 4 candidate (spawn-path and statistics) and
increment 5 candidate (shell-mode tool-only CPU separation methodology) match
items 2/3 and 6 above; items 1, 4, and 5 remain bounded proposals without
implementation in this increment. `STATE.md` was not edited.

## Increment record: bulk C-string conversion in the spawn environment path

This increment runs on branch `perf/bulk-c-string` from `main` at
`66a6f4a1100bc2a3bc7c9d1540ad59bd37b5bec0`. The changed files are
`src/posix.f90`, `test/test_posix.f90`, `docs/measurement.md`,
`docs/hyperfine-parity-plan.md`, and the new
`bench/performance-profile-increment4-linux-x86_64.json`. Existing `bench/`
artifacts and scripts are unchanged, `STATE.md` is unchanged, and
`.github/workflows/ci.yml`, `Makefile`, and other `src/` files are unchanged.

The production change is confined to `to_c_string` in `src/posix.f90`. The
scalar `do i = 1, n` loop and per-byte assignment are replaced by one call to
libc `memcpy` through a local `bind(c)` interface. The subroutine keeps the
same signature, allocates `len(text) + 1` bytes, copies `len(text)` bytes
including trailing spaces, high bytes, and empty inputs, and writes
`c_null_char` at `buffer(n + 1)`. Callers, environment mutation and ordering,
randomized offset generation, prepared command buffers, and export behavior
are unchanged.

Baseline and candidate evidence on the host and toolchain recorded in
`docs/measurement.md` and
`bench/performance-profile-increment4-linux-x86_64.json`:

- Binaries: baseline at `66a6f4a` is 394,184 bytes, sha256
  `6a62f4dfae4a8c61490fed9128f04a2fea7b5d4d3e4340e07a0f394f5e97e7db`;
  candidate is 394,184 bytes, sha256
  `a9dcebca910a9bb664264504c83e84f4cc8f38abcb77a856b4db757254c950c1`, built
  by `make clean && make build` in 3.69 s with zero warning lines. Debug
  `-g -Os` hashes are `e19ab90e...` before and `5512cfbe...` after,
  path-dependent through DWARF.
- Callgrind, five repeated runs per workload: `direct50` totals fell from
  3,741,253 ± 128,669 to 3,092,548 ± 51,196 Ir (-17.34%) and `shell1` from
  2,726,654 ± 108,785 to 1,975,180 ± 50,020 Ir (-27.56%). `to_c_string` self
  fell from 667,193 ± 59,617 to 18,992 ± 0 Ir on `direct50` and from 705,912
  ± 51,610 to 14,566 ± 0 Ir on `shell1`. Run 1 source-line evidence on
  `direct50` shows the loop and assignment cost 378,606 + 188,694 = 567,300
  Ir before; after, the call line costs 1,534 Ir and libc `memcpy` costs
  13,852 Ir over 306 calls.
- Perf `--no-inherit`, 10 samples per workload: instructions fell from
  3,606,338 ± 93,256 to 2,955,122 ± 59,029 on `direct50` (-18.06%), from
  2,589,120 ± 152,562 to 1,936,160 ± 56,915 on `shell1` (-25.22%), and from
  3,810,395 ± 167,511 to 2,912,907 ± 58,227 on `shell20` (-23.58%).
  `version` and `help` instructions rose by 274 and 275 Ir (0.07% and 0.05%)
  from the added `memcpy` startup relocation; `report1` and `report2` fell
  0.18% and 0.24% from iteration environment conversion. Full mean, sample
  standard deviation, median, minimum, and maximum rows are in
  `docs/measurement.md`.
- Task-clock hypothesis result: the 10-sample task-clock means fell 8.1% on
  `direct50` and 3.0% on `shell1` with large after-sample spread. A pinned
  60-pair alternating run gave paired task-clock reductions of 0.0183 ms
  (0.88%, t=4.58) on `direct50` and 0.0246 ms (1.56%, t=7.83) on `shell1`,
  while cycles fell 3.88% and 5.83% (t=13.52 and 22.12) and instructions fell
  17.50% and 25.55% (t=32.79 and 40.84). The similar-order task-clock
  hypothesis is not supported; the `direct50` paired task-clock difference is
  below the unpaired sample standard deviation. The change was kept because
  the compiler emits one `memcpy` call, instruction and cycle reductions
  exceed sample variance, and no parity or leak check changed.
- Tool-overhead script: 22.004 s before and 22.035 s after, candidate
  `direct_true_r20` residual 0.001325 ± 0.000071 s to 0.001355 ± 0.000053 s,
  `direct_sleep005_r10` residual 0.001393 ± 0.000093 s to 0.001518 ±
  0.000200 s (within sample noise), and `shell_true_r20` external CPU
  0.037234 ± 0.000610 s to 0.037601 ± 0.000711 s; shell-mode tool-only CPU is
  not separable in this protocol.
- Parity: child environment bytes and ordering matched between baseline and
  candidate for 12 launches across direct and shell modes after normalizing
  only `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` to a fixed marker and
  asserting all `X` and length below 4096; iterations `warmup-0`, `0`, `1`
  matched. Values with spaces, equals signs, empty values, trailing spaces,
  and inherited variables matched. `test/test_iteration.py` output matched
  between binaries, 15 diagnostic cases matched exit/stdout/stderr, five-format
  and parameter-scan exports matched (JSON after removing `start_time`),
  negative-zero and subnormal exports matched, and debug console reports
  matched byte for byte. The new `test_posix` tests verify `to_c_string`
  length, bytes, and final null for empty, plain, internal-space, tab and
  punctuation, high-byte, trailing-space, and 4,600-character inputs, plus
  child observation of an exact long environment value.
- Leak audit and differential: `make test` passed the 11-case leak audit with
  zero lost bytes/blocks and 3/3 descriptors; representative still-reachable
  counts matched baseline (`--runs 1` 45 blocks/2,376 B, `--runs 50` 45/10,413,
  `--warmup 50` 47/2,418, `-P n 1 50` 1,425/115,049, exports 60/2,963, shell
  46/2,434, report 47/10,517). A temporary differential report recorded 307
  probes (220 match, 83 diverge, 4 unavailable, 0 nondeterministic) with
  identical statuses, `effect_numeric_formats`, and `repeat_consistent` values
  to `bench/differential-linux-x86_64.json`, whose sha256
  `bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65` stayed
  unchanged.
- Local gates: `make clean && make build` exited 0 in 3.69 s with zero lines
  matching `Warning:|Error:|:[0-9]+:[0-9]+:`; `make test` exited 0 in 52.46 s
  with the 11-case leak audit passing and `verify_documentation.py` reporting
  307 probes (220 match, 83 diverge, 4 unavailable, 0 nondeterministic).

CI impact: no new CI gate or timing-sensitive assertion was added. Recent
post-merge runs are 104-110 s on `ubuntu-latest` and 189-192 s on `macos-26`;
the change is expected to stay within noise and far below the 1,440 s 80%
threshold and 1,620 s margin for the 30-minute timeout.

Ranked follow-up bottlenecks (proposals, not implemented in this increment):

1. **Lazy failure-phrase formatting and fast `set_iteration` decimal
   formatting in `src/main.f90`.** After the change, `direct50` run 1 records
   `set_iteration` inclusive 15.77% (486,640 Ir) and `benchmark_when`
   inclusive 7.04% (217,131 Ir); debug report workloads keep the same paths
   and measured shares (about 26-28% and 11-12% before this change, with
   minimal change from the `to_c_string` edit). Any change must preserve
   exact failure diagnostics and iteration values.
2. **Statistics workspace reuse and absent-metric handling.** After the
   change, `direct50` run 1 records `median` inclusive 8.61% (265,583 Ir) and
   `count_outliers` inclusive 6.10% (188,185 Ir); exact median and outlier
   parity tests are required.
3. **Remaining export numeric formatting loop.** `format_shortest_decimal`
   remains 94.44% of `scan_real5` after the increment 3 change; it is a
   parity-sensitive redesign and remains deferred.
4. **Report formatting, startup, and platform items.** Report rendering,
   `--version` startup (loader-dominated plus the 274 Ir relocation cost),
   permission-denied counter collection, macOS reference parity, and Windows
   `cmd.exe` handling remain lower priority or platform exceptions.
5. **Shell-mode tool-only CPU separation.** The environment/C-string path is
   reduced in parent instructions, but shell calibration and shell-mode
   tool-only CPU remain a measurement methodology item because child and shell
   CPU are outside the existing tool-overhead record.

`STATE.md` was not edited in this increment.

## Increment record: lazy failure phrases and fast iteration decimal formatting

This increment runs on branch `perf/lazy-iteration-format` from `main` at
`b0a9aca41fed0e53317982ef01925b74bd0ae36c`. The changed files are
`src/main.f90`, `test/cli_tests.sh`, `test/test_iteration.py`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and the new
`bench/performance-profile-increment5-linux-x86_64.json`. Existing `bench/`
artifacts and scripts are unchanged, `STATE.md` is unchanged, and
`.github/workflows/ci.yml`, `Makefile`, and other `src/` files are unchanged.

The production change is confined to `src/main.f90`:

- Failure phrase formatting is lazy. `warmup_when` and `benchmark_when` are
  replaced by phase constants (`when_phase_non_benchmark`,
  `when_phase_warmup`, `when_phase_benchmark`) and an iteration index passed
  through `run_lifecycle_command`, `run_preparation_timed`,
  `handle_child_result`, `fail_intermediate`, and `fail_benchmark`. The new
  `when_text` helper formats the existing phrases only when an error message
  is built: `the first warmup run`, `warmup iteration k`, `the first
  benchmark run`, `benchmark iteration k`, and `a non-benchmark run`.
- `set_iteration` uses a local pure `decimal_text` helper instead of
  `write(number, '(I0)')`. It produces exact nonnegative decimal strings for
  iteration indices and handles negative values with a leading minus sign via
  `int64` magnitude conversion. The `warmup-` prefix, environment variable
  name, and `restore_iteration` save and restore behavior are unchanged.

Measurements on the host and toolchain recorded in `docs/measurement.md` and
`bench/performance-profile-increment5-linux-x86_64.json`:

- Binaries: baseline at `b0a9aca` is 394,184 bytes, sha256
  `a9dcebca910a9bb664264504c83e84f4cc8f38abcb77a856b4db757254c950c1`;
  candidate is 390,088 bytes, sha256
  `64e9d23fdb915b1e048649441f0285be1b60e60aceb635dadfcd4f04d97b1096`, built
  by `make clean && make build` in 3.66 s with zero warning lines.
- Callgrind parent instructions: nine-run means fell from 3,097,540 ± 56,192
  to 2,730,515 ± 44,710 (-11.85%) on `direct50` and from 2,980,897 ± 71,604
  to 2,863,149 ± 92,142 (-3.95%) on `shell20`; three-run `shell1` moved from
  2,047,399 ± 61,728 to 1,997,112 ± 66,448 (-2.46%). Deterministic debug
  workloads fell from 1,905,866 to 1,509,890 (-20.78%) on `report1`, from
  3,379,150 to 2,613,064 (-22.67%) on `report2`, from 750,299 to 723,457
  (-3.58%) on `warmup23`, and from 3,001,093 to 2,199,902 (-26.70%) on
  `iterations100`. `benchmark_when` inclusive attribution is 0 after the
  change; `set_iteration` inclusive attribution falls from 485,215 to 299,089
  on `direct50`, 499,590 to 304,060 on `report1`, 940,126 to 584,629 on
  `report2`, and 998,927 to 619,063 on `iterations100`.
- Perf `--no-inherit`, 10 samples per workload: instructions fell from
  2,944,556 ± 68,510 to 2,620,295 ± 36,628 on `direct50` (-11.01%), from
  2,886,903 ± 64,199 to 2,739,318 ± 64,540 on `shell20` (-5.11%), from
  1,771,463 ± 31 to 1,437,088 ± 1 on `report1` (-18.88%), from 3,134,091 ±
  558 to 2,488,323 ± 1 on `report2` (-20.60%), from 698,806 ± 28 to 676,224
  ± 5 on `warmup23` (-3.23%), and from 2,797,829 ± 10 to 2,119,714 ± 8 on
  `iterations100` (-24.24%). `shell1` instructions are +0.22% (1,909,733 ±
  68,385 to 1,913,926 ± 42,074); `version` and `help` instructions are
  unchanged at 379,942 and 598,911. Full mean, sample standard deviation,
  median, minimum, and maximum rows are in `docs/measurement.md`.
- Paired pinned timing, 60 alternating pairs with `taskset -c 2`: paired
  instructions fall 11.07% (`direct50`), 18.88% (`report1`), 20.60%
  (`report2`), and 24.24% (`iterations100`), with t values 30.03, 20,432,
  21,440, and 9,568. Paired cycles fall 17.50%, 13.10%, 17.98%, and 21.00%
  (t=20.32, 26.00, 62.96, 15.18). Paired task-clock falls 5.87%, 6.89%,
  10.05%, and 10.71% (t=6.98, 13.46, 22.97, 6.81), which is smaller than the
  instruction reduction on every workload. `shell1` and `warmup23` paired
  task-clock differences are within noise (0.41%, t=0.60; -0.17%, t=-0.14).
  The hypothesis that task-clock falls proportionally with instructions is
  refuted; the measured task-clock reductions are recorded separately from
  instruction and cycle gains.
- Combined instruction hypothesis result: the expected roughly 13%
  `direct50`, 21% `report1`, 23-24% `report2`, and 27% `iterations100`
  reductions overestimated the measured 11.01%, 18.88%, 20.60%, and 24.24%
  changes by about 1.1 to 3.4 percentage points. The `shell20` 10-sample
  instruction reduction is 5.11% (paired 3.64%, callgrind 3.95%).
- Parity: 13 exact failure diagnostic cases matched baseline exit status,
  stdout, and stderr byte for byte. `test/test_iteration.py` observed the
  exact iteration boundary sequence `warmup-0`, `warmup-9`, `warmup-10`,
  `warmup-99`, `warmup-100`, `0`, `9`, `10`, `99`, `100`, `999`, `1000`
  across 101 warmup and 1001 recorded runs. Child environment bytes and
  ordering matched baseline for four scenarios across three launches after
  normalizing only `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET` to a fixed
  marker; every offset was all `X` and shorter than 4096 bytes. Exports were
  byte-identical for CSV, Markdown, AsciiDoc, and org-mode and identical in
  JSON after normalizing only `start_time`; negative-zero, subnormal, and
  parameter-scan workloads matched; debug console reports for one and two
  commands matched byte for byte.
- Leak audit and differential: `make test` passed the 11-case leak audit
  with 0 lost bytes and 3/3 descriptors, and representative still-reachable
  counts matched baseline (`--runs 1` 45 blocks/2,376 B, `--runs 50`
  45/10,413, `--warmup 50` 47/2,418, `-P n 1 50` 1,425/115,049, exports
  60/2,893, shell 46/2,434, report 47/10,517). The failure path has one fewer
  still-reachable block (39 blocks/2,555 B against 40/2,578 B) and no lost
  allocation. A temporary full differential run recorded 307 probes (220
  match, 83 diverge, 4 unavailable, 0 nondeterministic) with statuses,
  `repeat_consistent` values, candidate `effects`, and candidate
  `effect_numeric_formats` identical to `bench/differential-linux-x86_64.json`;
  the unchanged reference binary showed the known timing-dependent
  reference-side `effect_numeric_formats` toggle between `{}` and `['dec']`
  on `metrics_base_time_user`. The committed report hash stayed
  `bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65`.
- Local gates: `make clean && make build` exited 0 in 3.66 s with zero lines
  matching `Warning:|Error:|:[0-9]+:[0-9]+:`; `make test` exited 0 in 52 s
  with zero such lines, the 11-case leak audit passed, and
  `verify_documentation.py` reported 307 probes (220 match, 83 diverge, 4
  unavailable, 0 nondeterministic); `test_probe_definitions.py` passed.

Instrument limits: callgrind measures parent user-space instructions after
VEX IR on the debug build and does not see child execution; spawn-path totals
vary with randomized offset length; perf `--no-inherit` excludes child CPU
and reports parent task-clock quantized to 0.01 ms; task-clock includes
scheduling and syscall time; Memcheck does not measure performance; paired
task-clock was measured under pinned CPU 2 and does not separate scheduler or
syscall components.

CI impact: no new CI gate or timing-sensitive assertion was added. Current
post-merge runs are Ubuntu 93-99 s and macOS 186-190 s; the change is expected
to stay within noise and far below the 1,440 s 80% threshold and 1,620 s
margin for the 30-minute timeout. New-head CI run ids, conclusions, and job
durations are recorded under CI verification and refresh policy in this plan.

Ranked follow-up bottlenecks (proposals, not implemented in this increment):

1. **Statistics workspace reuse and absent-metric handling.** `median` and
   `count_outliers` remain in statistics assembly with the shares recorded in
   the increment 4 record; exact median and outlier parity tests are required.
2. **Remaining export numeric formatting loop.** `format_shortest_decimal`
   remains 94.44% of `scan_real5` and stays a parity-sensitive redesign.
3. **Report formatting, startup, and platform items.** Report rendering,
   `--version` startup (loader-dominated), permission-denied counter
   collection, macOS reference parity, and Windows `cmd.exe` handling remain
   lower priority or platform exceptions.
4. **Shell-mode tool-only CPU separation.** The methodology item remains; this
   change reduces parent instructions on shell workloads but does not separate
   shell-mode tool-only CPU.

`STATE.md` was not edited in this increment.

## Increment record: single median reuse and absent-metric statistics skip

This increment runs on branch `perf/statistics-followups` from `main` at
`68533f63dedb35b2abc790a4493652a6c5d0b5ed`. The changed files are
`src/outliers.f90`, `src/main.f90`, `test/test_statistics.f90`,
`test/cli_tests.sh`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`,
and the new `bench/performance-profile-increment6-linux-x86_64.json`.
Existing `bench/` artifacts and scripts are unchanged, `STATE.md` is unchanged,
and `.github/workflows/ci.yml`, `Makefile`, and other `src/` files are
unchanged.

The production change is confined to `src/outliers.f90` and `src/main.f90`:

- `modified_zscores`, `count_outliers`, and `is_initial_outlier` take an
  optional `precomputed_median` argument. Calls that omit it keep the previous
  behavior. `count_outliers` and `is_initial_outlier` compute the MAD with the
  same `median_absolute_deviation` helper and evaluate
  `(x - median) / MAD` without allocating a `zs` array. A shared
  `median_absolute_deviation` helper preserves the existing `epsilon` fallback
  for non-positive MAD.
- `assemble_command_result` computes one median per metric with any recorded
  `metric_present` true, stores it, and passes it to `count_outliers`.
  `render_command_report` passes the stored primary median to
  `is_initial_outlier`.
- `assemble_command_result` skips mean, standard deviation, median, minimum,
  maximum, and outlier computation for a metric with no recorded
  `metric_present` true. It still allocates and copies the sample array, keeps
  the presence flags, and leaves the `metric_statistics_t` zero defaults, so
  run counts, confidence-interval and effect-size inputs on zero samples, and
  all report/export guards are unchanged.
- Sample arrays are not sorted in place. `median`'s merge-sort comparison order
  and even-count formula are unchanged.

Measurements on the host and toolchain recorded in `docs/measurement.md` and
`bench/performance-profile-increment6-linux-x86_64.json`:

- Binaries: baseline at `68533f6` is 390,088 bytes, sha256
  `64e9d23fdb915b1e048649441f0285be1b60e60aceb635dadfcd4f04d97b1096`;
  candidate is 390,088 bytes, sha256
  `aba5c16f011be749ece02b67e94c6e3bf61636d46684d383cb7294523b6f1ff8`, built
  by `make clean && make build` in 3.75 s with zero warning lines.
- Callgrind parent instructions: five-run `direct50` fell from 2,709,206 ±
  60,831 to 2,620,456 ± 66,818 (-3.28%); three-run `shell1` moved from
  2,002,976 ± 39,258 to 1,980,421 ± 42,754 (-1.13%); three-run `shell20` fell
  from 2,897,686 ± 39,045 to 2,764,115 ± 36,708 (-4.61%); deterministic
  `report1` fell from 1,510,343 to 1,327,064 (-12.13%), `report2` from
  2,612,132 to 2,247,974 (-13.94%), and `iterations100` from 2,199,400 to
  1,810,415 (-17.69%). `version` and `help` changed by 7 and 3 Ir. Inclusive
  `median` attribution fell from 265,542 to 175,343 on `direct50`, 243,815 to
  84,238 on `report1`, 487,311 to 168,710 on `report2`, and 529,273 to 182,504
  on `iterations100`; `modified_zscores` inclusive attribution is 0 after the
  change because outlier functions evaluate the score directly.
- Counterfactual debug builds: reuse-only measured -3.45% on `direct50`, -6.21%
  on `report1`, -7.18% on `report2`, and -9.09% on `iterations100`; skip-only
  measured +0.68% on `direct50` (all metrics present, within spawn-path run
  variation), -8.75% on `report1`, -10.02% on `report2`, and -12.77% on
  `iterations100`.
- Perf `--no-inherit`, 10 samples per workload: instructions fell from
  2,617,580 ± 53,892 to 2,520,430 ± 70,266 on `direct50` (-3.71%), from
  1,436,930 ± 1 to 1,253,190 ± 15 on `report1` (-12.79%), from 2,490,020 ± 14
  to 2,125,270 ± 1 on `report2` (-14.65%), and from 2,119,350 ± 1 to
  1,728,060 ± 9 on `iterations100` (-18.46%). `shell20` instructions moved from
  2,715,540 ± 76,441 to 2,689,600 ± 77,760 (-0.96%, within spread), `shell1`
  from 1,926,090 ± 57,243 to 1,933,160 ± 66,291 (+0.37%, within spread), and
  `version` and `help` instructions are unchanged. Full mean, sample standard
  deviation, median, minimum, and maximum rows for task-clock, cycles, and
  instructions are in `docs/measurement.md`.
- Paired pinned timing, 60 alternating pairs with `taskset -c 2`: paired
  instructions fall 4.46% (`direct50`), 12.73% (`report1`), 14.73% (`report2`),
  18.39% (`iterations100`), and 2.69% (`shell20`), with t values 11.88,
  127,365, 183,942, 756,376, and 5.13. Paired cycles fall 2.34%, 3.43%, 5.17%,
  7.15%, and 1.37% (t=9.42, 34.77, 57.67, 71.62, 5.46). Paired task-clock
  changes are smaller: 0.82% (`direct50`), 1.91% (`report1`), 2.72%
  (`report2`), 3.48% (`iterations100`), and 0.44% (`shell20`), with t values
  3.05, 5.34, 9.48, 9.15, and 2.04. `shell1` paired task-clock, cycles, and
  instructions changes are within noise (0.28%, t=1.21; 0.65%, t=2.38; 0.80%,
  t=1.31). The hypothesis that task-clock falls proportionally with
  instructions is refuted; instruction and cycle gains are recorded separately
  from paired task-clock.
- Hypothesis result: the single-median 3-4% `direct50` hypothesis held (-3.28%
  callgrind, -4.46% paired instructions). The reuse-only counterfactual
  matched its 5-7%, 6-7%, and 8-9% report hypotheses at -6.21%, -7.18%, and
  -9.09%. The skip-only candidate measured -8.75%, -10.02%, and -12.77%
  against the 10-12%, 12-15%, and 15-18% hypotheses. Combined debug reductions
  are 2.9 to 5.2 percentage points below the combined 15-17%, 18-22%, and
  23-27% hypotheses. `shell20` combined callgrind is -4.61% and paired
  instructions -2.69%; `shell1` is within noise; `version`/`help` are
  unchanged.
- Parity: `test/test_statistics.f90` adds optional-median parity checks for
  odd, even, unsorted, tied, zero-MAD, single, finite-extreme, NaN, infinite,
  and empty inputs, the 600-value fixture, and input immutability; all 134
  assertions passed. The new CLI block passed debug default, two-command,
  full-style, `--metrics all`, and mock-shell reports; absent-counter JSON,
  CSV, Markdown, AsciiDoc, and org-mode exports; shell default and
  `--metrics all` reports; `Outliers:` lines, `95% CI`, Cohen's d, field
  ordering, statuses, and ignored-failure warning. Baseline and candidate
  reports, warnings, CSV, Markdown, AsciiDoc, and org-mode exports matched byte
  for byte for the deterministic debug and negative-zero/subnormal workloads;
  JSON matched after normalizing only `start_time`; shell report row and label
  structure matched while measured values differ between executions.
- Leak audit and differential: `make test` passed the 11-case leak audit with
  0 lost bytes and 3/3 descriptors, and representative still-reachable counts
  matched baseline (`--runs 1` 45 blocks/2,376 B, `--runs 50` 45/10,413,
  `--warmup 50` 47/2,418, `-P n 1 50` 1,425/115,049, five debug exports
  62/4,544 with equal-length temporary directory names, shell 46/2,434, debug
  report 47/10,517). A temporary full differential run recorded 307 probes
  (220 match, 83 diverge, 4 unavailable, 0 nondeterministic) with statuses,
  `repeat_consistent`, candidate `effects`, and candidate
  `effect_numeric_formats` identical to `bench/differential-linux-x86_64.json`;
  the committed report hash stayed
  `bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65`.
- Local gates: `make clean && make build` exited 0 in 3.75 s with zero lines
  matching `Warning:|Error:|:[0-9]+:[0-9]+:`; `make test` exited 0 in 54.06 s
  with zero such lines, the 11-case leak audit passed, and
  `verify_documentation.py` reported 307 probes (220 match, 83 diverge, 4
  unavailable, 0 nondeterministic); `test_probe_definitions.py` passed.

Instrument limits: callgrind measures parent user-space instructions after
VEX IR on the debug build and does not see child execution; spawn-path totals
vary with randomized offset length; perf `--no-inherit` excludes child CPU and
reports parent task-clock quantized to 0.01 ms; task-clock includes scheduling
and syscall time; Memcheck does not measure performance; paired task-clock was
measured under pinned CPU 2 and does not separate scheduler or syscall
components.

CI impact: no new CI gate or timing-sensitive assertion was added. Current
post-merge runs are Ubuntu 102-119 s and macOS 181-189 s; the change is expected
to stay within noise and far below the 1,440 s 80% threshold and 1,620 s
margin for the 30-minute timeout. New-head CI run ids, conclusions, and job
durations are recorded under CI verification and refresh policy in this plan.

Ranked follow-up bottlenecks (proposals, not implemented in this increment):

1. **Shell-mode tool-only CPU separation methodology.** Define and implement a
   method that separates shell-mode parent tool CPU from shell child CPU, and
   record a measurement artifact.
2. **Progress-bar/spinner/ETA implementation and PTY probes.** Implement the
   interactive rendering path and keep the existing PTY probes passing.
3. **CI policy items.** Enforce post-merge merge-commit and ledger CI
   verification, and add a scheduled/manual differential refresh path or record
   the reference-build cost decision.
4. **Remaining export numeric formatting loop.** `format_shortest_decimal`
   remains 94.44% of `scan_real5` and stays a parity-sensitive redesign.
5. **Report formatting, startup, and platform items.** Report rendering,
   `--version` startup, permission-denied counter collection, macOS reference
   parity, and Windows `cmd.exe` handling remain lower priority or platform
   exceptions.

`STATE.md` was not edited in this increment.

## Increment record: shell-mode tool-only CPU separation methodology

This increment runs on branch `measure/shell-cpu-separation` from `main` at
`8f4fb1d90040b1cbb4a5b9fdbc5e21beeaef4c37`. The changed files are the new
`bench/shell-cpu-separation-linux-x86_64.py`, the new
`bench/shell-cpu-separation-linux-x86_64.json`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. Existing `bench/` scripts and artifacts,
production source, tests, `STATE.md`, `.github/workflows/ci.yml`, and
`Makefile` are unchanged. The candidate binary remains 390,088 bytes with
sha256
`aba5c16f011be749ece02b67e94c6e3bf61636d46684d383cb7294523b6f1ff8`; the
reference binary remains 1,390,536 bytes with sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
version `hyperfine 2.0.0`, pin
`c5161524980522320c7d3425e714cc0965a869a5`.

The methodology and the recorded run are in [Shell-mode tool-only CPU
separation methodology](measurement.md#shell-mode-tool-only-cpu-separation-methodology)
and `bench/shell-cpu-separation-linux-x86_64.json`. The script is standalone
Python 3 standard library plus system perf. It uses two shell workloads
(`-S --warmup 0 --runs 20 true` and `-S --warmup 0 --runs 10 'sleep 0.05'`)
with `--style none --metrics
time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident` and a
fresh `--export-csv` path per invocation. External CPU is `os.posix_spawn`
plus `os.wait4` rusage; parent CPU is `perf stat -j --no-inherit -e
task-clock:u,cycles:u,instructions:u`; derived child CPU is external total
CPU minus parent task-clock, unclamped across two separate invocations.

The recorded run completed in 48.23 s with 20 alternating samples per
workload and tool, no failures, no abort, and the temporary directory removed.
Host conditions were `Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9
9950X3D 16-Core Processor, 32 logical CPUs, `perf_event_paranoid = 2`, perf
7.3.9, gfortran 15.2.1, and Python 3.14.11. Load averages were 0.32/0.23/0.60
at host capture, 0.37/0.25/0.60 around `shell_true_r20`, and 0.37/0.25/0.60 to
0.22/0.23/0.57 around `shell_sleep005_r10`. The measured environment removed
`LC_ALL` when present and set `LC_NUMERIC=C`; original `LANG=en_DK.utf8` and
`LC_NUMERIC=da_DK.utf8` were otherwise inherited.

Controls and locale evidence:

- Busy-grandchild control (3 repetitions): external `wait4` CPU 0.156604 ±
  0.000080 s, parent perf task-clock 0.006841 ± 0.000143 s. External CPU
  includes the waited 0.15 s grandchild; parent task-clock stays parent-only.
- No-child candidate debug control (3 repetitions, `--debug-mode --runs 50
  --style none 'sleep 0.001'`): external `wait4` CPU 0.000392 ± 0.000009 s,
  parent perf task-clock 0.000448 ± 0.000031 s, largest absolute difference
  0.0000797 s, below 1 ms.
- Locale control (5 repetitions of 70 sequential `/bin/sh` spawns: 50 `-c ''`
  plus 20 `-c true`): inherited locale 0.034625 ± 0.000275 s, `LC_NUMERIC=C`
  alone 0.034590 ± 0.000395 s, `LC_ALL=C` 0.025155 ± 0.000193 s. The
  `LC_NUMERIC=C` ratio to inherited is 0.999 and the `LC_ALL=C` ratio is
  0.727. `LC_ALL=C` would change child shell CPU and break comparability with
  the existing tool-overhead protocol; `LC_NUMERIC=C` fixes perf decimal JSON
  parsing while preserving inherited-locale child shell CPU.

Measured candidate and reference 20-sample means (full mean, sample standard
deviation, median, minimum, maximum, and per-sample values are in the artifact
and `docs/measurement.md`):

| Workload | Tool | Parent task-clock (ms) | Parent cycles | Parent instructions | External total CPU (ms) | Derived child CPU (ms) |
|---|---|---:|---:|---:|---:|---:|
| `shell_true_r20` | candidate | 2.241 ± 0.073 | 3,512,269 ± 106,727 | 5,977,260 ± 210,951 | 37.001 ± 0.599 | 34.759 ± 0.600 |
| `shell_true_r20` | reference | 3.263 ± 0.118 | 8,191,349 ± 230,715 | 15,224,510 ± 21,849 | 38.680 ± 0.796 | 35.417 ± 0.824 |
| `shell_sleep005_r10` | candidate | 2.339 ± 0.147 | 3,396,335 ± 216,312 | 5,714,180 ± 264,983 | 37.057 ± 0.887 | 34.719 ± 0.917 |
| `shell_sleep005_r10` | reference | 3.340 ± 0.149 | 7,792,234 ± 308,657 | 13,105,401 ± 18,547 | 38.333 ± 0.722 | 34.993 ± 0.707 |

Paired candidate-minus-reference differences (`n = 20` alternating pairs per
workload):

| Workload | Metric | Mean difference | Paired SD | SE | t | Percent change |
|---|---|---:|---:|---:|---:|---:|
| `shell_true_r20` | Parent task-clock (s) | -0.001021490 | 0.000167385 | 0.000037428 | -27.29 | -31.31% |
| `shell_true_r20` | Parent cycles | -4,679,079.7 | 287,772.3 | 64,347.9 | -72.72 | -57.12% |
| `shell_true_r20` | Parent instructions | -9,247,249.8 | 211,127.5 | 47,209.5 | -195.88 | -60.74% |
| `shell_true_r20` | External total CPU (s) | -0.001679350 | 0.000992336 | 0.000221893 | -7.57 | -4.34% |
| `shell_true_r20` | Derived child CPU (s) | -0.000657860 | 0.000991845 | 0.000221783 | -2.97 | -1.86% |
| `shell_sleep005_r10` | Parent task-clock (s) | -0.001001764 | 0.000193242 | 0.000043210 | -23.18 | -29.99% |
| `shell_sleep005_r10` | Parent cycles | -4,395,899.2 | 362,738.3 | 81,110.8 | -54.20 | -56.41% |
| `shell_sleep005_r10` | Parent instructions | -7,391,220.3 | 267,781.3 | 59,877.7 | -123.44 | -56.40% |
| `shell_sleep005_r10` | External total CPU (s) | -0.001275950 | 0.001190767 | 0.000266264 | -4.79 | -3.33% |
| `shell_sleep005_r10` | Derived child CPU (s) | -0.000274186 | 0.001143323 | 0.000255655 | -1.07 | -0.78% |

Hypothesis outcomes:

- **H1 held.** Candidate parent task-clock is lower by 31.31% and 29.99%
  (paired t -27.29 and -23.18) and parent instructions are lower by 60.74%
  and 56.40% (t -195.88 and -123.44). All four differences are negative,
  exceed the paired sample standard deviation, and have `|t| > 2`; the
  falsifier (within paired variance or opposite sign) is not met. The
  pre-audit expectation was about 28-30% lower task-clock and 57-61% lower
  instructions; the pre-implementation audit measured 30.39% and 27.87% lower
  task-clock and 61.41% and 57.35% lower instructions. The measured task-clock
  means differ from the audit means by 0.018 ms on each binary for
  `shell_true_r20` (0.27 and 0.15 audit sample standard deviations), and the
  `shell_sleep005_r10` instruction difference from the audit is 0.48 and 0.75
  audit sample standard deviations under load 0.37 against 0.15 in the audit.
  The direction, margin over paired variance, and near-range values hold.
- **H2 held.** Derived child CPU is 93.94% and 91.56% of external total CPU
  for candidate and reference on `shell_true_r20`, and 93.69% and 91.29% on
  `shell_sleep005_r10`. All four child means are positive and exceed twice
  their sample standard deviation. The derived child difference is -0.000658 s
  (t -2.97) on `shell_true_r20` and -0.000274 s (t -1.07) on
  `shell_sleep005_r10`; both are smaller than the child CPU magnitude and
  smaller than the parent task-clock differences (-0.001021 s and -0.001002 s).
  The falsifier (derived child negative, dominated by noise, or derived
  difference as large as the parent difference) is not met.
- **H3 held.** Derived child CPU is at least 90% of external total CPU for
  both tools and both workloads, and external total CPU does not agree with
  parent task-clock within variance. The separated parent task-clock
  difference is resolved on both workloads (H1), while the paired external
  total differences are -4.34% (t -7.57) and -3.33% (t -4.79) and mix shell
  child and parent effects. The falsifier (external total and parent
  task-clock agree within variance, making child CPU negligible) is not met.

Instrument limits: external `wait4` CPU includes waited descendants, verified
by the busy-grandchild control; parent `perf stat --no-inherit` task-clock is
parent-only CPU time (user and kernel), includes scheduling and syscall time,
excludes descendants, is recorded at 1 ns resolution in JSON `msec` (six
decimals) while perf text output is quantized to 0.01 ms, and cycles and
instructions are parent user-space counters without call graphs. Derived
child CPU spans two instruments and two separate invocations per sample, is an
estimate rather than a pure decomposition, includes accounting mismatch and
timer granularity, is unclamped, and keeps CSV export work in parent tool CPU.
The host was shared; no CPU affinity, frequency, `perf_event_paranoid`, or
cache state was changed. Results apply only to the recorded workloads, host,
locale, invocation definition, and sample count; no general speed, memory, or
size superiority claim is made, and no macOS or Windows result is claimed.

The shell-mode tool-only CPU methodology item is closed with the derived child
CPU accounting limit recorded above and in the artifact. No remaining owner
action is assigned for this item; the reproducer is
`python3 bench/shell-cpu-separation-linux-x86_64.py --samples 20 --output
bench/shell-cpu-separation-linux-x86_64.json`, and a revisit trigger is a new
parent or child CPU instrument that can observe parent and child CPU without a
two-invocation difference.

Local gates: `make clean && make build` exited 0 in 3.68 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`, and the candidate stayed 390,088
bytes with sha256
`aba5c16f011be749ece02b67e94c6e3bf61636d46684d383cb7294523b6f1ff8`.
`make test` exited 0 in 52.51 s with zero such lines, passed the 11-case leak
audit, and reported `ok: differential report consistency: 307 probes (220
match, 83 diverge, 4 unavailable, 0 nondeterministic)`; the differential report
stayed sha256
`bcd5d668635e3885eeed135c55973407cfbab9155c2262f112ee28d6e1b75a65`.
`test/verify_documentation.py` passed the markdown link and anchor check after
the documentation update. The measurement script ran in 48.23 s at 20 samples
and exited 0 with the committed artifact, no failures, no abort, and the
temporary directory removed. A repeat 20-sample run to a temporary output
exited 0 in 48.26 s with no failures or abort, all three controls passing,
H1-H3 held, and every compared candidate and reference workload mean within
one reported sample standard deviation of the committed run.

CI impact: no new CI gate or timing-sensitive test was added. The change adds
two documentation files and a benchmark script and artifact only; CI duration
change is limited to documentation verification cost and stays far below the
1,440 s 80% threshold and 1,620 s margin for the 30-minute timeout. New-head CI
run ids, conclusions, and job durations are recorded under CI verification and
refresh policy in this plan.

Ranked follow-up bottlenecks (proposals, not implemented in this increment):

1. **Progress-bar/spinner/ETA implementation and PTY probes.** Implement the
   interactive rendering path and keep the existing PTY probes passing.
2. **CI policy items.** Enforce post-merge merge-commit and ledger CI
   verification, and add a scheduled/manual differential refresh path or record
   the reference-build cost decision.
3. **Remaining export numeric formatting loop.** `format_shortest_decimal`
   remains 94.44% of `scan_real5` and stays a parity-sensitive redesign.
4. **Report formatting, startup, and platform items.** Report rendering,
   `--version` startup, permission-denied counter collection, macOS reference
   parity, and Windows `cmd.exe` handling remain lower priority or platform
   exceptions.

`STATE.md` was not edited in this increment.

## Increment record: progress rendering and PTY probes

This increment runs on branch `increment-8-progress` from `main` at
`4fad8986a10d91b2145f2cc91cdf29f44023eade`. The changed files are the new
`src/progress.f90` and `test/test_progress.f90`, plus `src/main.f90`,
`src/posix.f90`, `src/spawn_actions.c`, `Makefile`, `test/cli_tests.sh`,
`test/differential_hyperfine.py`, `bench/differential-linux-x86_64.json`,
`docs/usage.md`, `docs/output.md`, `docs/compatibility.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. Existing `bench/`
scripts and artifacts other than the differential report, `STATE.md`,
`.github/workflows/ci.yml`, and other source and test files are byte-identical.

The reference PTY baseline, pre-implementation gap, implementation mechanism,
normalization design and self-check, repeatability, differential runs, leak
evidence, gates, and tracked exceptions are recorded in the
`docs/measurement.md` section "Increment 8: progress rendering and PTY
probes".
The nine progress probes match the reference under the progress stream
normalization rule; ten reference and ten candidate repetitions per probe had
zero variants. The committed differential report records 316 probes (229
match, 83 diverge, 4 unavailable, 0 nondeterministic) with sha256
`8e1f6900641a4aef48346bfd24fdbc89d496f39a04e413e9ab93801be3a5b0c9`. A second
full run recorded the same statuses and effects with zero focused-field
differences. Existing 307 probe definitions, focus fields, args, and
normalization are unchanged; statuses, effects, effect numeric formats,
repeat-consistency, and focused observations are unchanged, while 23 unfocused
stdout/effect-numeric-format values vary with timing-dependent unit and factor
display. The candidate is 406,568 bytes with sha256
`b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5`, and `ldd`
reports the same library list as the baseline with no new dependency or
pthread linkage. The 11-case leak audit passed unchanged; the PTY progress
valgrind smoke showed 0/0/0 lost bytes and 2,672/51 still-reachable bytes and
blocks, a 0/0 delta against non-progress and baseline smoke runs.

Tracked exceptions and follow-ups at increment 8: live ETA, elapsed, and
estimate values and spinner tick timing or frame count are timing-dependent and
normalized in probes; Windows spinner and console behavior remain a platform
exception. Live mid-run resize and the full-style `Error:` prefix color
difference recorded in the increment 8 audit were later closed as F6 and F8
with the `progress_resize_stderr_tty_w80_to_w40` and
`diagnostics_error_prefix_full` probes. The PR #34 Low
documentation corrections are folded into the measurement and compatibility
text: task-clock is parent-only CPU time (user and kernel), includes scheduling
and syscall time; JSON `msec` resolution is 1 ns (six decimals) with perf text
output 0.01 ms. Historical `bench/shell-cpu-separation-linux-x86_64.*` files
remain byte-identical with their old wording.

Ranked follow-up bottlenecks (proposals, not implemented in this increment):

1. **CI policy items.** Enforce post-merge merge-commit and ledger CI
   verification, and add a scheduled/manual differential refresh path or record
   the reference-build cost decision.
2. **Remaining export numeric formatting loop.** `format_shortest_decimal`
   remains 94.4% of `scan_real5` and stays a parity-sensitive redesign.
3. **Report formatting, startup, and platform items.** Report formatting and
   startup headroom, macOS reference parity, permission-denied hardware-counter
   probing, and Windows `cmd.exe` handling remain lower-priority or platform
   exceptions.
4. **Progress follow-ups at increment 8.** Windows spinner and console behavior
   remain a platform exception; the live mid-run resize probe and full-style
   `Error:` prefix color divergence were later closed as F6 and F8.

The increment 8 decisions, measurement results, and progress follow-ups are
recorded in `docs/measurement.md`, in this plan, and in the findings register.
`STATE.md` was not edited in this increment.

## Increment record: CI policy, test hardening, and cycle verification

This increment runs on branch `increment-9-ci-policy` from `main` at
`e7b2ea1f6ee5c013e826a9434dd375cb89692eba`. The changed files are
`.github/workflows/ci.yml` (comment only), `test/cli_tests.sh`,
`test/test_progress.f90`, `docs/compatibility.md`, `docs/output.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. `src/`, `STATE.md`,
all existing `bench/` artifacts, and every other test file are byte-identical;
no workflow file was added.

CI policy and workflow guardrail: `.github/workflows/ci.yml` keeps unfiltered
`on: push:` and `on: pull_request:` triggers with no branch or path filters and
no cancelling concurrency, and adds a guardrail comment against branch or path
filters, `paths-ignore`, and `cancel-in-progress` concurrency. The comment
change parses with Python `yaml.safe_load` (PyYAML 6.0.3); `actionlint` is
absent on this host, and GitHub CI on the next push provides workflow
validation. The post-merge merge/ledger push-run verification process rule,
platform limits, PR #28 through #35 run evidence, and the motivating
`e7b2ea1f` ledger macOS incident are recorded under CI verification and refresh
policy. The differential-refresh decision (no scheduled or `workflow_dispatch`
workflow; manual Linux x86_64 pre-merge procedure) is recorded
in the same section with owner, trigger, and reproducer commands.

Flaky shell-export test: ledger push run `50738161830` on `macos-26` failed
`test/cli_tests.sh:980` with
`shell export wall out of range: 0.0 wall=2.252401113510132` for
`-S --runs 2 --export-json ... 'sleep 0.01 && true'`. The 50-shell
calibration mean can exceed the tiny measured wall on loaded macOS, and the
documented clamp `max(0, raw - calibration_mean)` legitimately yields `0.0`.
The bounded fix changes the command and expected JSON command string to
`sleep 0.05 && true` and keeps every schema, unit, upper-bound, CPU-sum,
memory, summary, and exit-code assertion. `test/cli_tests.sh` passes on local
Linux and on the new-head macOS CI run; the failed ledger run remains history.

Progress display-width exception: the renderer counts each UTF-8 scalar value
as one column and strips ANSI escapes. ASCII and single-column Unicode match
the reference; East Asian wide characters and combining marks can wrap
differently on narrow terminals. The 40-column stderr PTY reproducer with
`--style nocolor -r 1 -w 0 -n <26 CJK characters> 'sleep 0.25'` produces
four-row clears in the reference and three-row clears in hyperfart. The
exception is recorded under explicit compatibility exceptions and in the
progress sections of `docs/compatibility.md`, `docs/output.md`, and this plan.
`test/test_progress.f90` pins the scalar width (CJK scalar counts 1) and the
three-row count for the 26-character CJK header plus the 48-column template at
width 40, labeled as the documented exception. No `src/` change.

Documentation audit: `README.md`, `docs/usage.md`, `docs/output.md`,
`docs/compatibility.md`, `docs/measurement.md`, and this plan were checked for
current-state binary size/hash (406,568 bytes, sha256
`b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5`),
316-probe totals and report hash
`8e1f6900641a4aef48346bfd24fdbc89d496f39a04e413e9ab93801be3a5b0c9`,
implemented progress with timing normalization exceptions, stale
unimplemented/unprobed/tracked claims, and unmeasured superiority claims. The
PR #34 wording corrections (`parent-only CPU time (user and kernel)` and JSON
task-clock 1 ns/six decimals with perf text 0.01 ms) remain in place, and the
historical `bench/shell-cpu-separation-linux-x86_64.*` files remain unchanged
with their old wording noted as historical.

Final gates on this tree: `make clean && make build` exited 0 in 3 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`; `bin/hyperfart` is 406,568
bytes with sha256 `b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5`
(unchanged). `make test` exited 0 in 64 s with zero such lines, passed
`passed: progress rendering helpers`, `passed: leak audit (11 cases)` with no
skip line, `ok: pty progress rendering, phases, widths, and visibility`,
`ok: differential report consistency: 316 probes (229 match, 83 diverge, 4
unavailable, 0 nondeterministic)`, the repaired shell-export test, and
`test_probe_definitions.py`. `test/verify_documentation.py` reported 6 files,
48 links, 38 anchors, 27 help options, 30 documented options, 3 documented
exceptions, and the 316-probe consistency line. The differential report and
all `bench/` artifacts are byte-identical.

Deferrals and exceptions recorded at increment 9 (historical; item numbers
match F1 through F9 in the register, and items 6 and 8 were closed by the
increment record below). Current status is tracked in
[the findings register](FINDINGS.md): F1, F2, F9, and F11 are closed; F3, F4,
F5, F7, and F10 remain open.

1. **`format_shortest_decimal` precision-loop redesign.** Owner:
   implementation. Reproducer: the callgrind/perf export workload
   `-P n 1 5 --runs 1 --style none --export-csv /tmp/out.csv true` and its
   deterministic `sleep 0.12345678901234567` variant; the loop remains 94.44%
   of `scan_real5`. Trigger: an export numeric-formatting task or any change
   that reopens the precision loop. Status: deferred, parity-sensitive.
2. **Report formatting and startup headroom.** Owner: implementation.
   Reproducer: `perf stat --no-inherit` and callgrind on `--version`, `--help`,
   and `--debug-mode --runs 50 --style full 'sleep 0.001'`; `--version` is
   loader-dominated (68.9% loader self attribution). Trigger: a report or
   startup performance task. Status: deferred.
3. **macOS reference parity.** Owner: maintainer/environment. Reproducer:
   build the pinned reference on macOS with Rust `1.99.1` and run
   `test/differential_hyperfine.py`; probes `platform_macos_reference_unprobed`
   and `metrics_cache_references_darwin_unavailable` are unavailable. Trigger:
   a macOS host with a built reference. Status: unprobed environment exception.
4. **Permission-denied hardware-counter collection.** Owner:
   maintainer/environment. Reproducer: run direct counter collection with
   counter access denied (restricted account or changed
   `perf_event_paranoid`); probe `metrics_permission_denied_unprobed` is
   unavailable. Trigger: a host or account that denies counter access. Status:
   unprobed environment exception.
5. **Windows `cmd.exe` handling and progress spinner/console behavior.**
   Owner: implementation for Windows support, environment for probing.
   Reproducer: run the default shell and stderr progress on Windows against a
   Windows reference build; probe `platform_windows_reference_unprobed` is
   unavailable. Trigger: Windows support scope or a Windows reference build.
   Status: platform exception, unprobed.
7. **Progress display-width exception.** Owner: implementation. Reproducer:
   40-column stderr PTY with `--style nocolor -r 1 -w 0 -n <26 CJK characters>
   'sleep 0.25'` (reference four-row clears, candidate three-row clears).
   Trigger: East Asian wide or combining characters in command display names or
   progress messages on a narrow terminal. Revisit: Unicode display-column
   width support. Status: documented and tested compatibility exception.
9. **CI policy decisions.** Owner: architect for post-merge verification;
   architect/maintainer for refresh. Reproducer: `gh run view <run> --log` on
   the merge and ledger push runs after each merge, and the manual refresh
   commands under CI verification and refresh policy. Trigger: every merge and
   ledger commit; report refresh on CLI, report, export, parameter, probe, or
   reference-pin changes. Limits: repository code cannot force GitHub to create
   push runs, the merge run cannot verify the later ledger run, and refresh
   remains manual.

`STATE.md` was not edited in this increment. Earlier ranked follow-up lists
in increment records are historical; current status for every deferral and
exception is tracked with owner, reproducer or pointer, trigger, status, and
closure criterion in [the findings register](FINDINGS.md).

New-head CI results at implementation commit
`a372f4d4b0d796fd1dd047cc29365a31b1f834ad`: push run `50739282727` and
pull-request run `50739292825` both succeeded. Push run jobs:
`test (ubuntu-latest)` 115 s, `test (macos-26)` 191 s. Pull-request run jobs:
`test (ubuntu-latest)` 117 s, `test (macos-26)` 169 s. Logs contained Ubuntu
`passed: leak audit (11 cases)` with no skip line, macOS `skip: leak audit
(valgrind not installed)`, `ok: shell mode export JSON schema and adjusted
measurements` on both platforms, `ok: pty progress rendering, phases, widths,
and visibility`, and `ok: differential report consistency: 316 probes (229
match, 83 diverge, 4 unavailable, 0 nondeterministic)`. Documentation-commit CI
results and the final merge and ledger evidence are recorded under CI
verification and refresh policy.

## Increment record: reference confirmation, differential re-run, and current-tree baseline

This increment runs on branch `increment-1-reference-baseline` from `main` at
`abe5cf705d24a31f4f69b982bf427ff619e20bd9`. The changed files are the new
`bench/baseline-current-tree-linux-x86_64.json`, the new `docs/FINDINGS.md`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and `README.md`.
Production source, tests, `Makefile`, `.github/workflows/ci.yml`, `STATE.md`,
and all pre-existing `bench/` files are byte-identical.

Reference pin confirmation: on 2026-12-21,
`timeout 30 git ls-remote --tags https://github.com/sharkdp/hyperfine.git
'refs/tags/v2.0.*'` exited 0 and returned only `v2.0.0`,
`v2.0.0-alpha.1`, and `v2.0.0-alpha.2`; no newer 2.0.X tag exists, so the pin
stays at `c5161524980522320c7d3425e714cc0965a869a5`. The existing reference
binary `/tmp/hf-ref-impl/target/release/hyperfine` was reused, not rebuilt:
size 1,390,536 bytes, sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`,
`--version` `hyperfine 2.0.0`, and the `/tmp/hf-ref-impl` checkout was clean
at commit `c5161524980522320c7d3425e714cc0965a869a5`.

Local gates: `make clean && make build && make test` exited 0 at commit
`abe5cf705d24a31f4f69b982bf427ff619e20bd9` on the branch in 72.41 s measured
by shell `date +%s.%N`; the combined log contains zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`. The resulting `bin/hyperfart` is 406,568
bytes with sha256
`b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5` and
`--version` `hyperfart 0.1.0`. Host and toolchain: Solus 4.9 Serenity with
`Linux 7.3.8-378.current x86_64 GNU/Linux`, glibc 2.44, GNU Fortran and gcc
15.2.1 20260604, GNU Make 4.4.1, Python 3.14.11.

Differential re-run: the committed 316-probe result reproduced on the current
tree with the manual procedure under CI verification and refresh policy:

```sh
python3 test/differential_hyperfine.py \
  --reference /tmp/hf-ref-impl/target/release/hyperfine \
  --candidate ./bin/hyperfart \
  --report /tmp/increment1-differential.json \
  --reference-commit c5161524980522320c7d3425e714cc0965a869a5 \
  --reference-build-command "cargo +1.99.1 build --release --locked" \
  --reference-toolchain "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
```

The command exited 0 in 66.82 s. The temporary report recorded 316 probes with
229 `match`, 83 `diverge`, 4 `unavailable`, and 0 `nondeterministic`, equal
summary counts, zero per-probe status differences, zero `repeat_consistent`
differences, and zero focus-field differences against
`bench/differential-linux-x86_64.json`. The committed report remains
byte-identical with sha256
`8e1f6900641a4aef48346bfd24fdbc89d496f39a04e413e9ab93801be3a5b0c9`; the
temporary report was removed after comparison.

Current-tree baseline: `bench/baseline-linux-x86_64.py` exited 0 in 25.93 s
measured by shell `date +%s.%N` and wrote
`bench/baseline-current-tree-linux-x86_64.json` (173,493 bytes, sha256
`c732130d0e9507cc2f7a51617cfe19093699b63b2eb679cd76d6f308e279c9fd`). The
artifact records `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, `exit_status: 0`, and all reference
provenance checks true (`source_commit_matches_pin`,
`version_matches_expected`, `size_matches_expected`,
`sha256_matches_expected`). Default sampling was used: 15 timed invocations and
2 warmups per workload and tool, 30 s timeout, 300 s budget. Host load average
at capture was `5.53 4.59 2.58 6/3368 96311`, readable `scaling_cur_freq`
5,262,266 kHz, and measurement-process `VmRSS`/`VmHWM` 24,500 KiB. Candidate
and reference size, sha256, version, build flags, per-metric mean, median,
stdev, min, max, CSV observation, and instrument limits are recorded in
[Historical current-tree baseline](measurement.md#historical-current-tree-baseline). Every external
`peak_rss_bytes` row is the 25,395,200-byte Linux inherited-parent floor with
`stdev = 0`, so the instrument does not resolve tool-specific peak RSS; `wait4`
CPU also includes reaped children and cannot separate tool-only CPU, wall time
includes Python spawn and wait overhead, and no hardware counters are read.
No size, speed, or memory superiority claim is made.

Findings register: `docs/FINDINGS.md` records the nine current deferrals and
exceptions from the end of this plan with owner, reproducer or pointer,
trigger, status, and closure criterion (F1 through F9), the open `STATE.md`
Decisions and Open-findings ledger gap (F10, not closed because `STATE.md` is
out of scope), and the closed current-tree baseline refresh stocktake item
(F11, closed by this increment). `STATE.md` was not edited. The register is
linked from `README.md`, `docs/measurement.md`, and this plan.

Documentation verification: before the update,
`python3 test/verify_documentation.py ./bin/hyperfart` reported 6 files, 48
links, 38 anchors; 27 help options, 30 documented options, 3 documented
exceptions; and 316 probes (229 match, 83 diverge, 4 unavailable, 0
nondeterministic). After the update it reports 7 files, 58 links, 44 anchors;
27 help options, 30 documented options, 3 documented exceptions; and the same
316-probe counts.

CI: the change is documentation and one new `bench/` artifact only; no CI job
or differential CI gate was added. New-head CI results are recorded under CI
verification and refresh policy.

## Increment record: progress diagnostic color and mid-run resize parity

This increment runs on branch `increment-2-progress-parity` from `main` at
`e8100e84ee9bda066a3afbee5690b09539db2b4e`. Changed files: `src/cli.f90`,
`src/main.f90`, `test/differential_hyperfine.py`, `test/cli_tests.sh`,
`test/test_progress.f90`, `bench/differential-linux-x86_64.json`,
`docs/FINDINGS.md`, `docs/compatibility.md`, `docs/output.md`,
`docs/usage.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
`Makefile`, `.github/workflows/ci.yml`, `STATE.md`, `README.md`, and all other
`test/` and `bench/` files are byte-identical. The detailed measurements,
commands, environments, and limits are in the
`docs/measurement.md` section "Increment record: diagnostic Error prefix color
and mid-run resize parity".

F8 outcome: `diagnostics_error_prefix_full` (`--style full --metrics bogus
true`) matches the pinned reference with exit 1 and stderr beginning
`\x1b[31mError:\x1b[0m Unknown metric 'bogus'.`. `src/cli.f90` marks the
post-output-policy validation stage with `diagnostic_color_ready`, and
`src/main.f90` resolves the existing warning-color rule before post-clap
validation exits and wraps the `Error:` prefix in red when enabled. The
reference's pre-style `EmptyRunsRange` and `UnknownOutputPolicy` errors remain
plain, and exit-2 `error:` parse blocks are uncolored. `test/cli_tests.sh`
pins 11 exact-prefix cases; the temporary baseline build at
`e8100e84ee9bda066a3afbee5690b09539db2b4e` (406,568 bytes, sha256
`b0d05f2d032ed8351f894e8f9023d70c0fd5e8c17a8d14ced1f350e3e64299f5`) failed the
full validation and runtime prefix cases with plain `Error:` bytes, and the new
binary passes them.

F6 outcome: `progress_resize_stderr_tty_w80_to_w40` attaches stderr to an
80-column PTY, runs `--style nocolor -r 1 -w 0 'sleep 0.25'`, changes
`TIOCSWINSZ` to 40 columns after the wide `Initial run:` frame arrives, and
matches the reference on exit status and normalized stderr. The normalizer
validates each clear against the previous frame's row count at that frame's
inferred width (32 bar cells at 80 columns, 0 at 40 columns) and requires kept
frames at both widths. Both binaries emit the wide frame cleared with the
two-row sequence (`\x1b[1A` plus two clears), then width-40 frames cleared with
the three-row sequence (`\x1b[2A` plus three clears), and exit 0. Ten
reference and ten candidate repetitions were consistent. No `src/` change was
needed; `test/test_progress.f90` pins width-40 row count 3 and the
`test/cli_tests.sh` PTY block pins the candidate resize stream. The standalone
local PTY block measured 10.63 s before and 10.87 s after the resize case
(+0.24 s, single run), with an expected CI change of about 0.3 s per platform
against recorded jobs of about 127 s Ubuntu and 207 s macOS, far below the
1,440 s 80% threshold and 1,620 s margin.

Differential refresh: two full runs exited 0 in 66.75 s and 68.05 s with
identical per-probe statuses and zero focused-field differences: 318 probes
(231 match, 83 diverge, 4 unavailable, 0 nondeterministic). All 316 previous
statuses are unchanged, the nine existing progress probes still match, and the
two new probes match. The committed report is `bench/differential-linux-x86_64.json`
(926,692 bytes, sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`), replacing
the previous 316-probe report sha256
`8e1f6900641a4aef48346bfd24fdbc89d496f39a04e413e9ab93801be3a5b0c9`. The 83
divergences remain the recorded identity, JSON metadata identity, retained
console stdout, standard-output JSON export, and twelve-decimal parameter-scan
groups. The three historical baseline artifact hashes are unchanged and the
other `bench/` files are byte-identical.

Local gates: `make clean && make build && make test` exited 0 in 70.27 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`. `bin/hyperfart` is
406,576 bytes with sha256
`faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9` and no new
library dependency. `python3 test/verify_documentation.py ./bin/hyperfart`
reported 7 files, 58 links, 44 anchors; 27 help options, 30 documented
options, 3 documented exceptions; and 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic). `python3 test/test_probe_definitions.py`
passed; a repeat final-tree `make clean && make build && make test` after the
documentation update exited 0 in 67.81 s with zero warning/error lines and the
same verification results. `docs/measurement.md` now labels the increment 3
profile heading
`### Historical baseline profile on the current tree`, and `docs/FINDINGS.md`
closes F6 and F8 with recorded evidence while F7 remains unchanged.

Tracked findings and current deferrals: F6 and F8 are closed by this increment
and removed from the current deferrals list; F1 through F5, F7, F9, and F10
remain open as recorded in `docs/FINDINGS.md`, and F11 remains closed. The
current deferrals and exceptions section above keeps the register item numbers,
so closed items 6 and 8 leave gaps. No new finding was discovered. `STATE.md`
was not edited.

Post-merge baseline CI recheck on 2026-12-21: push run `50792690605` for
`e8100e84ee9bda066a3afbee5690b09539db2b4e` succeeded with
`test (ubuntu-latest)` 121 s and `test (macos-26)` 168 s; push run
`50792679415` for `43c1b8055934412a33e2a78c62c1eeafed8933bb` completed as
`failure` on attempt 1 with `test (ubuntu-latest)` successful in 123 s and
job `test (macos-26)` (job id `156746607595`) cancelled with zero steps after
remaining queued from `2026-12-21T11:40:49Z` to `11:55:51Z`.
`gh run rerun 50792679415 --failed` created attempt 2 with only the macOS job
requeued (job id `156755960543`, status queued, no runner, zero steps); after
bounded polling from `2026-12-21T11:57:46Z` to `12:07:35Z` the rerun remained
queued with conclusion unset, so the merge commit's final green result was
pending at that check. Attempt 2 later recorded `failure` with the macOS job
cancelled with zero steps from `2026-12-21T11:57:46Z` to `12:12:48Z`, and
attempt 3 recorded `success`; see the CI evidence table above and the
increment record below.

## Increment record: findings decisions, platform scope, and CI policy

This increment ran on branch `increment-3-findings-decisions` from `main` at
`17570dce8b434ce00218f97a7d1a6dda9b86efe6`. Changed files: `docs/FINDINGS.md`,
`docs/compatibility.md`, `docs/output.md`, `docs/usage.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. `README.md`,
`src/`, `test/`, `bench/`, `Makefile`, `.github/`, and `STATE.md` are
byte-identical; no probe, source, test, or behavior changed. Detailed host
checks, PTY commands, job timing, and gate logs are in `docs/measurement.md`
under the increment record of the same name.

F7 decision: path (b), retain the documented progress display-width exception
and the pinned test; do not implement Unicode display-column width in this
increment. The recorded rationale rests on the reference algorithm:
`indicatif 0.17.4/src/draw_target.rs:503-518` computes wrapped-row counts and
`indicatif 0.17.4/src/style.rs:41-49,407-445,681-722` and
`console 0.15.11/src/utils.rs:73-75,709-723` route width through
`unicode-width 0.2.2` (`src/lib.rs:56-122`; `src/tables.rs` 22,869 lines and
1,563,226 bytes), while hyperfine `src/output/progress_bar.rs` configures the
progress bar and `Cargo.lock` pins `indicatif 0.17.4`, `console 0.15.11`, and
`unicode-width 0.2.2` (indicatif also pins direct `unicode-width 0.1.14`).
Exact parity requires porting the generated tables and sequence rules for
East Asian wide/fullwidth, combining and zero-width, emoji
ZWJ/modifier/presentation, and script ligatures; partial support still diverges
on sequence cases. The candidate `src/progress.f90:146-178` strips ANSI CSI
sequences and UTF-8 continuation bytes and counts each remaining scalar as one
column. Direct 40-column stderr PTY comparisons on 2026-12-21 exited 0 in all
18 runs across 26 CJK characters, 25 `a\u0301` pairs, and five family-ZWJ
sequences with three repetitions per binary: the reference emitted four-row
clears against candidate three-row clears for the 26-CJK case, three-row clears
against candidate four-row clears for the 25-combining-mark case, and
three-row clears against candidate four-row clears for the five-family-ZWJ
case. ASCII and single-column progress match; the observable difference is
limited to wrapped-row clear sequences on narrow terminals, and the stripped
`-Os` size goal and the absence of a new dependency support retaining the
exception. F7 remains open with owner implementation, the recorded reproducer,
trigger, and revisit condition; `src/progress.f90` and `test/test_progress.f90`
are unchanged.

F3, F4, and F5 re-verification: host `Linux 7.3.8-378.current x86_64`;
`/tmp/hf-ref-impl` is clean at pin `c5161524980522320c7d3425e714cc0965a869a5`;
the `/tmp/hf-ref-impl` and `/tmp/hf-ref-audit` reference binaries are Linux
x86-64 ELF; no macOS host or macOS reference binary is present (F3 open);
`/proc/sys/kernel/perf_event_paranoid` is `2`, a direct `--metrics all --runs 1`
run exited 0 with all five counter CSV columns, no restricted account was
used, and no permission-denied result is claimed (F4 open); the architect
decision keeps Windows support out of scope and F5 remains an open
platform exception with owner, reproducer, and trigger. No Windows parity is
claimed.

F9 is closed by the architect acceptance recorded on 2026-12-21 of the current
process rules: unfiltered `on: push:` and `on: pull_request:` triggers with no
branch or path filters and no cancelling concurrency; post-merge verification
of merge and ledger push runs on `ubuntu-latest` and `macos-26`; and manual
pre-merge Linux x86_64 differential refresh with two full runs and provenance
flags. Limits stay recorded: workflow code cannot force GitHub to create push
runs, the merge-commit run cannot verify the later ledger run, and refresh
remains manual. Observed CI evidence, all current jobs `success` with runner
group `GitHub Actions`: PR #37 merge run `50792679415` for
`43c1b8055934412a33e2a78c62c1eeafed8933bb` attempt 3 (Ubuntu 123 s, macOS
197 s), PR #37 ledger run `50792690605` for
`e8100e84ee9bda066a3afbee5690b09539db2b4e` attempt 1 (Ubuntu 121 s, macOS
168 s), PR #38 merge run `50889901585` for
`bb6207980dd09070e7a55aa1688901ce23c2aa20` attempt 2 after attempt 1 failure
with cancelled macOS job (Ubuntu 128 s, macOS 216 s), and PR #38 ledger run
`50889914758` for `17570dce8b434ce00218f97a7d1a6dda9b86efe6` attempt 1 (Ubuntu
130 s, macOS 184 s). Logs show Ubuntu `passed: leak audit (11 cases)` with no
skip line, macOS `skip: leak audit (valgrind not installed)`, the PTY progress
marker, and 316-probe consistency for PR #37 and 318-probe consistency for PR
#38. F10 remains open because `STATE.md` still records `Decisions: None` and
`Open findings: None` and is not edited by the documentation updates.

Documentation and gates: before the update,
`python3 test/verify_documentation.py ./bin/hyperfart` reported 7 files, 58
links, and 44 anchors; 27 help options, 30 documented options, 3 documented
exceptions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). After the update it reported 7 files, 59 links, and 45
anchors with the same option and probe counts. `python3
test/test_probe_definitions.py` passed. `make clean && make build && make test`
exited 0 in 67.66 s on this host with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`; `bin/hyperfart` is 406,576 bytes with
sha256 `faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9`.
`bench/differential-linux-x86_64.json` remains 926,692 bytes with sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; the three
historical baseline artifact hashes remain unchanged and all other `bench/`
artifacts are byte-identical. The change is documentation only, so the
expected CI time change is 0 s. A final-tree repeat `make clean && make build
&& make test` after the documentation update exited 0 in 68.49 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the same binary size and
sha256, and the same verification counts.

## Increment record: format_shortest_decimal precision-loop redesign

This increment ran on branch `increment-4-format-shortest-decimal` from `main`
at `690ab7310cea04aaf52dffe240bbde198d5d5b1b`. Changed files:
`src/export.f90`, `test/test_export.f90`, `test/cli_tests.sh`,
`docs/FINDINGS.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`,
and the new `bench/performance-profile-format-shortest-decimal-linux-x86_64.json`
(sha256 `55daddbf6651157bbb85e680d422170f9f9a7983593bcf680da893bdd4a3cc86`).
`STATE.md`, `.github/`, `Makefile`, probe definitions, and all existing
historical `bench/` artifacts are byte-identical.

The production change is confined to `format_shortest_decimal` and its local
`probe_decimal_precision` helper in `src/export.f90`:

- precision 1 is tested first; precisions 2..15 use a binary search over the
  same `ES40.pE3` write/read/`same_real` predicate; when 1..15 all fail,
  precision 16 and then precision 17 are tested; a lower-bound guard probes
  `selected - 1` when its false status is not already recorded and falls back
  to the original linear `p = 1..17` scan if the boundary violation appears;
- the nonmonotone precision-16 case near powers of two (asymmetric binary64
  rounding interval against a comparable 16th-digit decimal step) is kept out
  of the binary search midpoints, and the written argument and edge
  verification are recorded in `docs/measurement.md`;
- per-probe `trim(adjustl(...))`, digit concatenation, exponent/mantissa
  substring allocations, integer/fraction string allocations, and repeated
  fractional trailing-zero slicing are replaced by fixed buffers and one
  exact-length result assignment;
- rounding, sign, exponent, zero, negative-zero, subnormal, maximum-double,
  JSON/CSV notation, and the 12-decimal parameter-scan compatibility exception
  are unchanged.

Monotonicity verification checked 1,039,954 positive finite values: explicit
edges, all powers of two with +/-200 ulp neighbours, and 200,000 random bit
patterns. The new selection and formatted text matched the linear scan with 0
mismatches; 9 nonmonotone observations were all precision 16 false after
precision 13, 14, or 15 succeeded, and precision 17 succeeded in every case.
The required edge values (negative zero, smallest subnormal, maximum double,
powers of ten, exponent-crossing `9.6` and `9.999999999999998`, nonmonotone
power-of-two `2^-645`, and precisions 1, 2, 15, 16, and 17) are covered by new
exact tests in `test/test_export.f90` and `test/cli_tests.sh` across JSON, CSV,
Markdown, AsciiDoc, and org-mode exports.

Measurements on host `Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen
9 9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB,
`perf_event_paranoid = 2`, GNU Fortran/GCC 15.2.1 20260604, GNU Make 4.4.1,
Python 3.14.11, GNU strip 2.47.0, valgrind 3.28.1, perf 7.3.9, load
0.37/1.03/1.00 to 0.58/1.04/1.01:

- Binaries: baseline production 406,576 bytes sha256
  `faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9`;
  candidate production 406,576 bytes sha256
  `d1dc765e29ce77cab23ecba05e4cfe2309eb857c74fa7d77bcb868689dff80c3`, built
  by `make clean && make build` in 3.86 s; debug baseline 711,736 bytes sha256
  `cd6c44b92ba564859e751fbce540e96db9373f1d20eea8f89c0e9fb845c44fdc`;
  debug candidate 710,824 bytes sha256
  `d45e68444b37f77ee47cfa2a794774bb9e1c6a23527340e6829f8a3c074b0f66`;
  stripped size delta 0 bytes.
- Callgrind five alternating runs per workload: total Ir
  `scan_real5` 18,778,986.2 ± 228,352.6 to 9,928,872.2 ± 232,522.8
  (-47.13%), `scan_dbg_precise5` 13,760,107 to 6,686,195 (-51.41%),
  `exports_dbg10` 1,951,421 to 1,454,572 (-25.46%);
  `format_shortest_decimal` inclusive share 95.01% to 90.57%, 93.83% to
  87.24%, and 53.51% to 37.64%.
- Perf `--no-inherit` 10 alternating samples per workload: instructions
  `scan_real5` 17,389,293.6 ± 641,540.9 to 9,976,495.9 ± 81,030.7
  (-42.63%), task-clock 1.730 ± 0.124 ms to 1.284 ± 0.082 ms (-25.78%),
  cycles 6,617,225.2 ± 214,337.9 to 4,164,603.2 ± 77,120.3 (-37.06%);
  `scan_dbg_precise5` instructions 13,053,406.1 ± 568.8 to 6,366,554.1 ±
  4.977 (-51.23%), task-clock 1.244 ± 0.085 ms to 0.796 ± 0.038 ms
  (-36.01%), cycles 4,843,554.8 ± 96,383.7 to 2,649,773.0 ± 57,290.4
  (-45.29%); `exports_dbg10` instructions 1,832,022.9 ± 96.8 to
  1,364,236.0 ± 37.8 (-25.53%), task-clock 0.588 ± 0.043 ms to 0.509 ±
  0.047 ms (-13.44%), cycles 1,257,086.7 ± 82,469.8 to 1,032,322.2 ±
  51,686.7 (-17.88%).
- Paired pinned 60 alternating pairs on CPU 2: paired differences (baseline
  minus candidate) for instructions `scan_real5` 7,579,797.7, SD 520,164.5,
  SE 67,152.9, t 112.87, 43.28%; `scan_dbg_precise5` 6,686,835.0, SD 1,214.4,
  SE 156.8, t 42,652.54, 51.23%; `exports_dbg10` 467,768.1, SD 59.9, SE 7.7,
  t 60,443.71, 25.53%; paired task-clock changes +28.30%, +36.18%, and
  +5.95% (t 59.08, 281.28, 4.39).
- End-to-end 50 alternating samples: wall/CPU `scan_real5` 0.002587 ±
  0.000311 s to 0.002075 ± 0.000101 s (-19.81%) and 0.002501 ± 0.000166 s
  to 0.002026 ± 0.000100 s (-19.00%); `scan_dbg_precise5` 0.001186 ±
  0.000082 s to 0.000782 ± 0.000054 s (-34.10%) and 0.001128 ± 0.000080 s
  to 0.000722 ± 0.000047 s (-35.98%); `exports_dbg10` 0.000511 ± 0.000033 s
  to 0.000490 ± 0.000052 s (-4.06%) and 0.000458 ± 0.000030 s to 0.000432 ±
  0.000041 s (-5.66%).

Export parity: 29 non-JSON files (CSV, Markdown, AsciiDoc, org-mode, console
reports) were byte-identical and 4 JSON files equal after normalizing only the
top-level `start_time` value across the deterministic five-export workload,
`-P n 1 5` scan, 12-decimal parameter scan across all five formats,
negative-zero all-five-format generation, negative-zero CSV, and debug one-
and two-command console reports. New exact tests were added to
`test/test_export.f90` and `test/cli_tests.sh`; existing tests were not
weakened.

Differential: two full runs with the recorded provenance flags exited 0 in
66.68 s (`/tmp/hf-f1-diff-run1.json`, sha256
`1676c168dbac7eec5515cf41bbe00a7ac366045777d00e3cf3ac712c60d7ef13`) and
66.62 s (`/tmp/hf-f1-diff-run2.json`, sha256
`830249275b613a773a637c48f0b3ba999e1cd65a7ca52694f75c054ee06238bf`). Both
recorded 318 probes: 231 match, 83 diverge, 4 unavailable, 0
nondeterministic, with 0 per-probe status, candidate-effect, and
`effect_numeric_formats` differences from
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`
unchanged). `param_scan_decimal_12_places` remained `diverge`; probe
definitions were unchanged at sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`.

Local gates on the starting tree exited 0: `make clean && make build` in
3.95 s and `make test` in 66.03 s, zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, binary size 406,576 bytes and sha256
`faf3f3a1c1752d4172e452faa75f544e92c5758374e3b683b53a94d3ac41a0d9`.
Candidate gates before the documentation update exited 0: build 3.87 s and
`make test` 64.61 s, zero such lines, binary size 406,576 bytes and sha256
`d1dc765e29ce77cab23ecba05e4cfe2309eb857c74fa7d77bcb868689dff80c3`;
`verify_documentation.py` reported 7 files, 59 links, 45 anchors; 27 help
options, 30 documented options, 3 documented exceptions; and 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic);
`test_probe_definitions.py` passed. The final-tree repeat `make clean && make
build && make test` after the documentation update exited 0 in 68.64 s (build
3.89 s, test 64.74 s) with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, the same 406,576-byte binary and sha256,
`passed: leak audit (11 cases)`, the same documentation verification counts,
and `test_probe_definitions.py` passed. Expected CI time change is
approximately 0 s because the change is bounded to the export
peak-instruction path and adds only fast local tests; local gates stay far
below the 30-minute timeout.

F1 is closed in `docs/FINDINGS.md` with this recorded evidence. F2 through F5
and F7 remained open at the end of this increment; F2 and F9 were closed by
later increments; F6, F8, and F11 are closed; and F10 remains open because
`STATE.md` still records `Decisions: None` and `Open findings: None`.

## Increment record: report startup help-text formatting

This increment ran on branch `increment-5-report-startup` from `main` at
`bdb974eddda4a5b39acdb2a2b8adc5f95513fb88`. Changed files: `src/cli.f90`,
`test/test_cli.f90`, `test/cli_tests.sh`, `docs/FINDINGS.md`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and the new
`bench/performance-profile-report-startup-linux-x86_64.json` (sha256
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`).
`STATE.md`, `.github/`, `Makefile`, probe definitions, and all existing
historical `bench/` artifacts are byte-identical. The recorded workloads were:
`version` = `--version`; `help` = `--help`; `report1` =
`--debug-mode --runs 50 --style full 'sleep 0.001'`; `report2` =
`--debug-mode --runs 50 --style full 'sleep 0.001' 'sleep 0.002'`.

The production change is confined to `src/cli.f90:usage_text`. The local
allocatable `nl` and `ell` variables become character parameters
`nl = achar(10)` and `ell = char(226) // char(128) // char(166)`. The 341-term
literal concatenation then folds to one constant string, replacing 341
dynamic concatenations and allocations with a single result allocation while
preserving all output bytes.

Measurements on host `Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen
9 9950X3D 16-Core Processor, 32 logical CPUs, `MemTotal` 195,455,324 kB,
`perf_event_paranoid = 2`, GNU Fortran/GCC 15.2.1 20260604, GNU Make 4.4.1,
Python 3.14.11, GNU strip 2.47.0, valgrind 3.28.1, callgrind_annotate 3.28.1,
perf 7.3.9, load 0.75/1.46/1.29 to 1.17/1.53/1.32:

- Binaries: baseline production 406,576 bytes sha256
  `d1dc765e29ce77cab23ecba05e4cfe2309eb857c74fa7d77bcb868689dff80c3`, built
  by `make clean && make build` in 3.99 s; candidate production 390,192 bytes
  sha256 `66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`,
  built in 3.59 s; stripped size delta -16,384 bytes; debug baseline 710,840
  bytes sha256
  `4e87dfa13717a6afcbdcb1baa1f8c8a479312eceaafd176aba4a68ed04db146a`;
  debug candidate 685,064 bytes sha256
  `124f91094611ec6e1aa6cc418f7d3c8612ec7692e8b8034e11f01bf17fa33bd8`.
- Callgrind three deterministic repeats per workload (zero SD): total Ir
  `version` 403,016 to 403,000 (-0.00%), `help` 1,016,286 to 422,526
  (-58.42%), `report1` 1,329,073 to 1,328,072 (-0.08%), `report2` 2,251,485
  to 2,250,680 (-0.04%). On `help`, `usage_text` inclusive fell 602,798 to
  9,169 Ir, `_gfortran_concat_string` fell 473,304 Ir to 0, libc
  `__memcpy_avx_unaligned_erms` fell 472,212 to 9,154, `malloc` 79,135 to
  6,618, and `free` 45,238 to 3,412. `--version` remains loader-dominated
  (`_dl_start` inclusive 328,261/403,016 = 81.45% before and
  328,247/403,000 = 81.45% after).
- Perf `--no-inherit` 10 alternating samples per workload: instructions
  `help` 599,201.3 ± 2.2 to 382,120.1 ± 8.5 (-36.23%), cycles 649,219.9 ±
  27,968.8 to 527,292.3 ± 40,230.8 (-18.78%), task-clock 0.433 ± 0.023 ms to
  0.417 ± 0.045 ms (-3.70%); `version` instructions 380,234.1 ± 0.9 to
  380,237.4 ± 8.8 (+0.00%); `report1` instructions 1,255,764.2 ± 1.3 to
  1,255,367.4 ± 1.4 (-0.03%); `report2` instructions 2,128,473.5 ± 1.3 to
  2,128,472.9 ± 1.7 (-0.00%).
- Paired pinned 60 alternating pairs on CPU 2: `help` paired instructions
  reduction 217,081.9, SD 5.8, SE 0.7, t 291,429.96 (36.23%); cycles
  121,892.3, SD 11,255.6, SE 1,453.1, t 83.88 (21.42%); task-clock 0.0280 ms,
  SD 0.0219, SE 0.0028, t 9.89 (7.39% reduction). `version`, `report1`, and
  `report2` paired instruction changes are -0.00%, +0.03%, and +0.00%.
- End-to-end 50 alternating samples: `help` wall 0.000432 ± 0.000076 s to
  0.000397 ± 0.000026 s (-8.08%) and CPU 0.000352 ± 0.000018 s to 0.000331 ±
  0.000022 s (-5.80%); `version`, `report1`, and `report2` wall changes are
  -2.73%, -2.55%, and -0.65%.
- Residual attribution: `report1` `render_report` inclusive 190,401 Ir
  (14.34%), `render_report_table` 73,894 Ir (5.56%), `format_metric_value`
  66,803 Ir (5.03%), `format_fixed` 59,883 Ir (4.51%), and
  `append_retained_report` 33,828 Ir (2.55%); `report2` `render_report`
  inclusive 418,231 Ir (18.58%), `render_report_table` 157,915 Ir (7.02%),
  `format_metric_value` 126,797 Ir (5.63%), `format_fixed` 119,525 Ir
  (5.31%), and `append_retained_report` 80,282 Ir (3.57%). No report
  formatting code changed.

Output parity: baseline and candidate matched byte for byte in exit status,
stdout, and stderr for `--version`, `--help` (9018 bytes, sha256
`9b77eb6ca3f693c78c01283cfddc20a08b0fa74154f701604df46442cbaf2d71`),
`report1`, `report2`, deterministic ignored-failure and fast-shell warnings,
runtime failure and unknown-option diagnostics, and debug `--metrics all`
console output. The deterministic debug five-export workload produced
byte-identical CSV, Markdown, AsciiDoc, org-mode, stdout, and stderr; JSON
matched raw and after parsed comparison considering only top-level
`start_time` (absent in debug JSON). New tests pin the `usage_text` length,
opening line, UTF-8 ellipsis, and final version option line in
`test/test_cli.f90` (4 new `ok:` checks, 1079 total) and the exact `--help`
byte length, newline/ellipsis counts, and sha256 digest in `test/cli_tests.sh`;
existing tests were not weakened. The new assertions also pass against the
baseline binary because output is unchanged.

Differential: two full runs with the recorded provenance flags exited 0 in
66.97 s (`/tmp/hf-inc5-diff-run1.json`, sha256
`deaf21d0b5749d44cff73b6ecbcd9f8ee044adc1e2f371aedf9e6f9b84c2b6c6`) and
66.88 s (`/tmp/hf-inc5-diff-run2.json`, sha256
`8c3799d6b21c378ace9077d41af943456d3b5518acd7eb8958463574e0c42214`). Both
recorded 318 probes: 231 match, 83 diverge, 4 unavailable, 0
nondeterministic, with 0 per-probe status, candidate-effect,
`effect_numeric_formats`, and `repeat_consistent` differences from
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`
unchanged); probe definitions were unchanged at sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`.

CI evidence: PR #39 merge run `50907266763` for
`a4c7a4ef9018a48c734d45f4d92a486419110a7c` (attempts 1 and 2 failed with
`test (macos-26)` cancelled at 22:04:08Z and 22:19:22Z; attempt 3 succeeded)
completed with `test (ubuntu-latest)` success 122 s and `test (macos-26)`
success 216 s. PR #39 ledger run `50907282116` for
`690ab7310cea04aaf52dffe240bbde198d5d5b1b` (attempt 1 failed with
`test (macos-26)` cancelled at 22:04:13Z; attempt 2 succeeded) completed with
`test (ubuntu-latest)` success 118 s and `test (macos-26)` success 205 s.
PR #40 merge run `50922466547` for
`1fae1c6f3c682c3aff10bfacf7e5b79500c1354f` attempt 1 completed success with
`test (ubuntu-latest)` success in 106 s and `test (macos-26)` success in
190 s, with no failing or cancelled job. PR #40 ledger run `50922479521` for
`bdb974eddda4a5b39acdb2a2b8adc5f95513fb88` attempt 1 completed success with
`test (ubuntu-latest)` success 131 s and `test (macos-26)` success 203 s, with
no failing or cancelled job.

Local gates before the documentation update exited 0: `make clean && make
build` in 3.58 s and `make test` in 65.34 s, zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, binary size 390,192 bytes and sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`;
`verify_documentation.py` reported 7 files, 59 links, 45 anchors; 27 help
options, 30 documented options, 3 documented exceptions; and 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic);
`test_probe_definitions.py` passed. Expected CI time change is approximately
0 s because the change is two local parameter declarations and adds only fast
local tests; local gates stay far below the 30-minute timeout.

F2 is closed in `docs/FINDINGS.md` with this recorded optimization, residual
attribution, and measurement artifact. F3, F4, F5, F7, and F10 remain open;
F1, F6, F8, F9, and F11 remain closed. The final-tree verification and
baseline are recorded in `docs/measurement.md` under Final-tree verification
and baseline.

> **End of archived historical records.**

## Current findings and pending ledger entries

The current findings register is [docs/FINDINGS.md](FINDINGS.md). F3 (macOS
reference parity) is deferred with the restore condition: a macOS host with the
pinned reference built (hyperfine 2.0.0, commit
`c5161524980522320c7d3425e714cc0965a869a5`, Rust `1.99.1`) becomes available,
and the macOS CI job's zero-step cancellations and timing failures observed on
PRs #35, #37–#39, and #42 are resolved; then restore `macos-26` to the CI
matrix and run the differential probes. F4 (permission-denied hardware-counter
collection) is closed with the recorded seccomp-filter probes, and F10 (`STATE.md`
Decisions and Open-findings ledger reconciliation) and F24 (`export_orgmode` wall
sign instability) are open; F21 (`hyperfart-plot` advanced-statistics percentiles
follow-up) is closed by the phase 4 increment 2 `--percentiles` implementation
with the evidence in `docs/FINDINGS.md` and the phase 4 increment 2 records;
F20 (residual unported Unicode display-width sequence
rules) is closed by the architect decision recorded 2026-12-29 accepting the
documented residual limit. F19 is closed with phase 1 increments 2a, 2b, 2c, 2d, 2e, 2f,
2g, 2h, 2i, 2j, 2k, and 2l: 38 of 38 helper names migrated to `bench/bench_common.py` (`utc_now`,
`sha256_file`, `parse_stripped_state`, `locale_snapshot`,
`build_effective_environment`, `order_for_index`, `order_name`,
`parse_elapsed`, `parse_perf_stderr`, `parse_time_report`, `workload_argv`,
`parse_os_release`, `summarize`, `summarize_metrics`, `record_failure`,
`version_record`, `read_cpu_frequency`, `read_cpu_model`, `read_loadavg`,
`read_total_memory`, `read_perf_event_paranoid`, `read_self_status_memory`,
`describe_binary`, `collect_locale_record`, `collect_candidate_provenance`,
`collect_reference_provenance`, `collect_host`, `collect_toolchain`,
`ExperimentError`, `extract_link_command`, `load_baseline_module`,
`run_measurement_pass`, `run_read_command`, `run_shell`, `run_command`,
`instrument_description`, `run_bounded_invocation`, and `run_workload`) with
the four `run_workload` occurrences moved by increments 2j, 2k, and 2l
(baseline, shell-cpu-separation, scoreboard, and tool-overhead), and the R2 gate allows only the
explicit `bench_common` local module; increment 2e preserved per-script
`describe_binary` field sets and dynamic-module wrappers, locale call,
newline, and rationale variants, candidate provenance key sets, and perf and
memory reader behavior; increment 2f preserved three reference-provenance
shapes, five host shapes with exact key sets, tool-path subsets, loadavg field
naming, and accuracy local callbacks and timeout, five toolchain shapes with
command order, `version_record` convention, Python fields, and accuracy clock
ticks, and baseline dynamic module attributes; increment 2g preserved shared
`ExperimentError` identity, identical `extract_link_command` parsing,
per-script baseline module names and missing-loader messages,
`run_read_command` timeout error variants, `run_shell` result-key and timeout
byte-decoding variants, and both `run_measurement_pass` signatures, argv
lists, timeout and cwd, result key orders, and nonzero/timeout/`parse_error`
handling; increment 2h preserved three `run_command` shapes (accuracy with
`command_string` in all result branches and default timeout 30.0 s; scoreboard
and shell-cpu with `environment` forwarding and default timeout 15.0 s;
baseline and tool-overhead without an `environment` parameter and default
timeout 15.0 s, with identical key orders and error strings) and three
`instrument_description` shapes (16-key baseline, 10-key shell-cpu with 8
instrument limits and script-local `DERIVED_CHILD_LABEL`, 9-key tool-overhead
with script-local `GNU_TIME_PATH`, `MIN_SPAWNER_FLOOR_RUNS`, `RESIDUAL_LABEL`,
and `SHELL_NON_SEPARABLE_REASON`); increment 2i preserved the two
`run_bounded_invocation` shapes (shell-cpu with the 5-parameter signature and
optional `stderr_path` capture adding `captured_stderr_path` as the seventh
`base` key; tool-overhead with the 4-parameter signature and no stderr
capture), both 6-key base orders, devnull and dup2 fd handling, deadline,
spawn-OSError, wait4-OSError, timeout `killpg`, and success key orders and
error strings; increment 2j preserved the baseline 7-parameter and
shell-cpu-separation 9-parameter `run_workload` signatures, both with
`__doc__` None, literal block key orders, and callback and constant wiring, with
exact old-versus-new comparisons against `d6afc4b3`; increment 2k preserved
scoreboard's 12-parameter `run_workload` signature and `__doc__` None, its
unchanged 12-positional-argument call site and provenance wiring, literal
result key order, abort conditions, and callback and constant wiring, with
exact old-versus-new comparisons against `2b91f47c`; increment 2l moved
tool-overhead's 8-parameter `run_workload` with `__doc__` None, 13 partial
callbacks/constants, unchanged call site, and exact old-versus-new comparisons
against `35e8c06f` (signatures, AST bodies, `--help` bytes, representative
`parse_args` namespaces, and 18-scenario dry-harness fixtures), closing F19
with 38 of 38 helper names defined in `bench_common.py`, 0 helper definitions
in the seven scripts, only `main` and `parse_args` repeated (2 names, 14
occurrences), zero unresolved names, and baseline dynamic attributes working;
unused helper names pruned from script import lists and partial signature/doc
metadata differences are accepted migration consequences. F1,
F2, F4, F5, F6, F7, F8, F9, F11, F12, F13, F14, F15, F16, F17, F18, F19, and F20
are closed with recorded evidence; F5 is closed by the 2026-12-29 architect
decision that
Windows support is out of scope, with the platform exception removed from
tracked deferrals. F12 closed with the increment 3b decimal formatting
redesign and remains supported by the current canonical scoreboard artifact
(sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`,
2,962,565 bytes), where `export_json` candidate parent instructions are
674,639.1 versus reference 763,706.0 and wall 0.000702323 s versus 0.000739604
s, and `export_csv` candidate instructions are 544,398.2 versus reference
728,093.0 while candidate wall mean is 0.000676754 s versus 0.000725110 s
(-6.67%). The earlier Phase 1 increment 2 artifact `6a41187...` (2,686,532 bytes)
recorded `export_json` candidate parent instructions 674,007.5 versus reference
762,787.9 and wall 0.000676857 s versus 0.000728065 s, and `export_csv`
candidate instructions 540,093.0 versus reference 725,776.3 while candidate
wall mean was 0.000782518 s versus 0.000706473 s (+10.76%, one candidate sample
0.001414945 s); that historical `export_csv` wall sign flip and outlier were
closed as F23 by the 2026-12-30 architect decision after repeat 4 recorded
candidate `export_csv` wall at or below reference without a single-sample
outlier; see the Phase 1 increment 3 export_csv repeat and F23 disposition
record in [measurement](measurement.md#phase-1-increment-3-export_csv-repeat-and-f23-disposition-record) and
[hyperfine-parity-plan](#phase-1-increment-3-export_csv-repeat-and-f23-disposition-record).

F7 is closed with the increment 20 evidence: `unicode_display_width` is wired
into `progress_display_width` after ANSI CSI stripping, U+A8FA is zero width,
`test/test_progress.f90` pins the wide/combining/ZWJ width and 40-column
row-clear counts, the 40-column PTY cases match reference clears of four, three,
and three rows, and the refreshed scoreboard (sha256
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`), accuracy
(sha256 `9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`), and
differential report (sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8`, 333 probes:
236 match, 94 diverge, 3 unavailable, 0 nondeterministic) carried the
`bin/hyperfart` identity (398,416 bytes, sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`); the
current canonical scoreboard (`bfb0e620...`, 2,962,565 bytes) and accuracy
(`d49858f8...`, 856,927 bytes) artifacts and the current differential report
carry the same candidate identity. F20 is
closed by the architect decision recorded 2026-12-29 accepting the documented
residual `unicode-width 0.2.2` sequence limit; the F20 row in
`docs/FINDINGS.md`, the explicit compatibility exception above, and the Phase 1
F20 decision record below record the evidence, rationale, and closure status.

F4 is closed with the seccomp-filter probes `metrics_permission_denied` and
`metrics_permission_denied_all_csv`: both recorded `match` in two full runs with
identical per-probe statuses, `repeat_consistent`, and focused fields; the
refreshed differential report (sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8`, 333 probes:
236 match, 94 diverge, 3 unavailable, 0 nondeterministic) records the
explicit-counter diagnostic and the all-preset CSV omission of denied counters;
the filter denies `perf_event_open` with EACCES at the syscall boundary,
`perf_event_paranoid` remained 2, no restricted account was used, and
kernel-side capability, cgroup, and paranoid checks are not exercised.

F15, F16, and F17 are closed with architect decisions recorded 2026-12-29
against the then-current 11-workload scoreboard `6a41187...` (historical for
those decisions) and profile artifact `4ddd2113...`. F15 accepts the export workload parent syscall count difference:
in `6a41187...`, candidate parent syscall totals are 126 versus 120 on
`export_json` and 125 versus 118 on `export_csv`, `export_markdown`,
`export_asciidoc`, and `export_orgmode`, with all five candidate trace pairs
identical; candidate wall mean is below reference on four of the five export
workloads (`export_json` -7.03%, `export_markdown` -3.28%, `export_asciidoc`
-6.95%, `export_orgmode` -8.62%), while `export_csv` candidate wall is above at
+10.76% and was closed as F23 by the 2026-12-30 architect decision after repeat
4 recorded candidate wall at or below reference without a single-sample
outlier; the per-syscall difference pattern is startup
initialization, valgrind lackey distorts syscall cost, and no bounded source
change to the runtime startup calls has been identified. F16 accepts the
loader-dominated startup limit: profile artifact
`4ddd2113...` records `--version` total 403,000 Callgrind Ir with `_dl_start`
inclusive 328,247 (81.45%), `MAIN__` 44,060 (10.93%), and `parse_cli` 12,686
(3.15%), and `--help` total 422,526 Ir with `_dl_start` inclusive 328,247
(77.69%), `MAIN__` 63,584 (15.05%), `usage_text` 9,169 (2.17%), and
`parse_cli` 12,566 (2.97%); source-level work is below 20% on both paths and
below 12% on `--version`. F17 accepts the GNU time tool-process peak RSS
instrument limit: in the historical `6a41187...` artifact candidate mean is
below reference on seven workloads (ratios 0.8551 to 0.9581), equal on
`direct_sleep005_r10` and `full_report_two_commands_r10` at 4,374,118.4 B each,
and above on two near-equal workloads; the `parameter_scan_r2` difference of
1,228.8 B is 0.57 candidate sample standard deviations and 0.71 reference
sample standard deviations, and the `shell_sleep005_r10` difference of 5,734.4
B is 0.65 candidate sample standard deviations and 0.78 reference sample
standard deviations; the current canonical 12-workload artifact `bfb0e620...`
records candidate below reference on nine workloads, equal on two, and above by
2,457.6 B on `shell_sleep005_r10` (0.19 candidate sample standard deviations,
0.31 reference sample standard deviations); GNU time
tool-process peak RSS does not resolve tool-specific RSS near the
inherited-parent floor.

F18 is closed because the historical 11-workload scoreboard `6a41187...` records
`parameter_scan_r2` candidate wall 0.062372763 ± 0.000233325 s versus
reference 0.063607547 ± 0.003506796 s and candidate median 0.062330426 s
versus reference 0.062472460 s, so the earlier single-sample outlier was not
reproduced; the reference row contains one sample of 0.073567046 s and
candidate wall mean remains below reference.

The historical phase 1 increment 2 scoreboard refresh (`bench/scoreboard-linux-x86_64.json`,
2,686,532 bytes, sha256
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`, exited 0 in
101.97 s) records eleven workloads, adding `full_report_two_commands_r10`
(`--warmup 1 --runs 10 --style full 'sleep 0.001' 'sleep 0.002'`) with candidate
parent instructions 1,709,712.2 ± 53,036.3 versus reference 5,803,159.5 ±
10,476.2 (-70.54%) and wall 0.041462079 ± 0.000913284 s versus reference
0.041987672 ± 0.000824312 s (-1.25%). Across the eleven workloads candidate
parent instructions are below reference on all eleven; candidate wall is below
reference on ten and above on `export_csv` (+10.76% in the canonical artifact,
closed as F23 by the 2026-12-30 architect decision after repeat 4 recorded
candidate `export_csv` wall at or below reference without a single-sample
outlier). The
refreshed accuracy artifact `bench/accuracy-linux-x86_64.json` (760,789 bytes,
sha256 `9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`)
records `phase3_input.source_artifact_sha256` `6a41187...`, all six
`host_baseline_status.checks` true, and
`satisfies_phase_2_host_baseline_refresh: true`; the baseline and differential
artifacts remain unchanged, the repeat-2 and repeat-3 artifacts remain unchanged
and scoped to their ten-workload set, and `bench/scoreboard-repeat-4-linux-x86_64.json`
(2,685,395 bytes, sha256 `823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`)
is the 11-workload repeat measurement that closes F23. Repeat 5
`bench/scoreboard-repeat-5-linux-x86_64.json` (2,685,630 bytes, sha256
`b6b1cb206ed454fff8c59b8698a987d15e69bb625e781d739a1d8b434357fcba`) and
repeat 6 `bench/scoreboard-repeat-6-linux-x86_64.json` (2,687,584 bytes, sha256
`f9e3bf815351417958d41e9beb2844764f98fe863ee0f5e7057a9b5be2fba96c`) complete
the four-run 11-workload scoreboard record, and accuracy repeat 4
`bench/accuracy-repeat-4-linux-x86_64.json` (760,846 bytes, sha256
`1c14937f9d27253113c58a26cc60dc1f4defda6e2d88c4fb7c85b9d2242bb078`) and
accuracy repeat 5 `bench/accuracy-repeat-5-linux-x86_64.json` (760,760 bytes,
sha256 `d4429d5b4af4c4de9f3a0eed282ca26045ffabb7dbc414f8ec6c4561b9b420b9`)
complete the three-run current-hash accuracy record; see the Phase 1 increment 5
record below.

The current canonical scoreboard refresh in the [Phase 1 increment 6 record:
12-workload scoreboard and accuracy
refresh](#phase-1-increment-6-record-12-workload-scoreboard-and-accuracy-refresh)
(`bench/scoreboard-linux-x86_64.json`, 2,962,565 bytes, sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`, exited 0 in
118.37 s) records twelve workloads, adding `direct_sleep010_r20`
(`--warmup 1 --runs 20 'sleep 0.01'`) with candidate parent instructions
1,402,527.9 ± 28,980.6 versus reference 5,280,231.4 ± 11,688.2 (-73.44%) and
wall 0.218812350 ± 0.000681995 s versus reference 0.219530597 ± 0.000682217 s
(-0.33%). Across the twelve workloads candidate parent instructions are below
reference on all twelve; candidate wall is below reference on all twelve. The
refreshed accuracy artifact `bench/accuracy-linux-x86_64.json` (856,927 bytes,
sha256 `d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`) records
`phase3_input.source_artifact_sha256` `bfb0e620...`, all six
`host_baseline_status.checks` true, and
`satisfies_phase_2_host_baseline_refresh: true`; the baseline and differential
artifacts remain unchanged, the repeat-2 through repeat-6 scoreboard artifacts,
the repeat-2 through repeat-5 accuracy artifacts, and the superseded canonical
scoreboard `6a41187...` and accuracy hashes `9aaf1c7e...` and `fc7844ea...`
remain unchanged and historical for their recorded artifacts. The new canonical
12-workload scoreboard and accuracy runs are single runs, and the four-run
11-workload / three-run accuracy repeatability statements remain scoped to those
historical artifacts. The [Phase 1 increment 7 record: clock-resolution
calibration and short-sleep accuracy](#phase-1-increment-7-record-clock-resolution-calibration-and-short-sleep-accuracy)
records `CLOCK_MONOTONIC` and `CLOCK_PROCESS_CPUTIME_ID` resolutions of 1 ns and
the direct `sleep 0.002` results, including candidate reported wall mean
0.002809893 s (+18.2741% against the external bracket, +36.9110% against the
sleep-only true value, with one candidate first-sample outlier of 0.015561724 s)
and reference 0.002354922 s (-0.8765% and +14.7427%). The candidate direct
0.002 s first-sample outlier and precision anomaly are tracked as open finding
F25.

F13 is closed with the increment 7 evidence. The increment 6 diagnosis artifact
`bench/performance-profile-debug-report-linux-x86_64.json` (46,023 bytes,
sha256 `6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`)
falsified the report-path hypothesis on both clauses. Increment 7 gated the
debug-mode `HYPERFINE_ITERATION` environment updates in `src/main.f90`; the
current canonical scoreboard `bfb0e620...` records `debug_report` candidate
parent instructions 964,807.8 ± 11.0 versus reference 993,836.3 ± 280.0
(candidate below reference by 29,028.5, -2.92%) with unchanged output bytes,
differential statuses, and leak audit. F14 (stale accuracy-script constants and impossible commit-interval
host-baseline assertion) is closed by the bounded `bench/accuracy-linux-x86_64.py`
host-baseline check fix and the refreshed accuracy run at clean commit
`d466031e34ec0372cbe37cbbdc961d9b45ef88f7`, artifact sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`.

F24 is open for `export_orgmode` wall sign instability. Across the historical
11-workload canonical `6a41187...`, repeat 4 `823ac135...`, repeat 5
`b6b1cb20...`, and repeat 6 `f9e3bf81...`, the observed `export_orgmode` wall
signs are `-`, `-`, `-`, `+`; repeat-6 candidate mean is 0.0006892452 s versus
reference 0.0006836661 s (+0.816%), the historical four-run candidate mean is
0.000675684 ± 0.0000215973 s versus reference 0.000704503 ± 0.0000353751 s
(-4.09%), and the extreme-sample checks give -0.962% with the candidate maximum
removed and -0.030% with the reference minimum removed, while both extreme
samples stay below the 3 SD threshold (1.579 SD and 1.614 SD). The predeclared
single-extreme rule fired STOP on repeat 6; repeat 6 remains valid and is
retained. The 2026-12-30 architect decision accepts the mixed sign for the
historical four-run record under the no-general-superiority caveat and tracks
F24. The current canonical 12-workload artifact `bfb0e620...` records
`export_orgmode` candidate wall 0.000683865 ± 0.000030716 s versus reference
0.000819092 ± 0.000293939 s (-16.51%), candidate range 0.000110780 s (min
0.000639277 s, max 0.000750057 s), reference range 0.000958626 s (min
0.000694807 s, max 0.001653433 s at sample index 5; median candidate
0.000677467 s versus reference 0.000727312 s, -6.85%; excluding the reference
maximum, candidate mean 0.000683865 s versus reference mean 0.000726387 s,
-5.85%), and parent instructions 505,015.6 ± 7,779.3 versus reference
705,121.8 ± 2,504.6 (-28.38%). F24 remains
Open because its recorded closure criterion requires candidate `export_orgmode`
wall mean at or below reference in every recorded full 11-workload run under
recorded conditions, or a recorded architect decision; the current canonical
path now holds the 12-workload artifact and `6a41187...` is historical. F23
remains closed with the repeat-4 evidence and the 2026-12-30 architect decision.

F25 is open for the very-short-sleep candidate first-run outlier and precision
anomaly recorded in the refreshed accuracy artifact
`bench/accuracy-linux-x86_64.json` (856,927 bytes, sha256
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`). The
direct 0.002 s candidate invocation-0 first sample is 0.015561724 s versus the
all-sample median 0.002352167 s; candidate mean is 0.002809893 s against
end-to-end true 0.002375746 s (+18.2741%) and sleep-only true 0.002052350 s
(+36.9110%); reference mean is 0.002354922 s (-0.8765% / +14.7427%); candidate
within-run variance is 5.758968e-06 s² versus reference 4.192412e-09 s². The
anomaly is recorded, not fixed or accepted as resolved. F25 remains Open until
a future chartered change records the candidate 0.002 s direct wall
distribution without an invocation-0 first-sample outlier and with end-to-end
signed error bounded comparably to the reference or an architect-accepted
bound, or a recorded architect decision closes, bounds, or defers the residual
with evidence.

`STATE.md` (1633 bytes, sha256
`df63741aef74eea5e5ba80bf6da4cd802479cbc6cb7e44ff8b09e5fe95889903`) records
merged PR #107 at merge commit `aacc54f7b1a2e639e2d8d2ebe46fb6740a9318c6`,
reviewed commit `a42e74a0d8cc4f741baef6e55bbe794ccad128b8`, review message 1559,
merged PR #108 at merge commit `7f3ef431a1767ddb8f1f3b01fc0c1485497313cb`,
reviewed commit `9020c32d6b01b5709308f3100b067679063bfa28`, review message 1601,
merged PR #109 at merge commit `84dfbd4734c61cb1da7236377f34f24ccce39955`,
reviewed commit `5c2daf54619dea9e5cf7cfae6aef996e66c75f25`, review message 1613,
merged PR #110 at merge commit `49828a8371116a3790c4ee6ddbcd69018894f24e`,
reviewed commit `3d6191ea287df7fb4415a5208575e41b1b92d3b1`, review message 1633,
merged PR #111 at merge commit `0b037971e253a31647b2863a7a524aaab0669e45`,
reviewed commit `0fa1af3ca393f7c8727155c8ff9dc9d4fd403936`, review message 1653,
merged PR #112 at merge commit `e4e44d8bbe294ab5ac8297d5cd6ae5a754560ad4`,
reviewed commit `4e7edc68befdefd543eaea9bbd0ef6fc85824cf8`, review message 1665,
merged PR #113 at merge commit `37927c6c9abb8a67518a64a74f15b61739cfe651`,
reviewed commit `37d4e345fab4f49b81cf1f6f3ee3ac2b5ae178e9`, review message 1677,
and merged PR #114 at merge commit `a9feb25a7fc81436053de8116890cf939de412ae`,
reviewed commit `29fb4d30ad96cde7d4d1807f8c5807cdc2497206`, review message 1689,
and merged PR #115 at merge commit `f590d595ac3bea2300404213771f749ab2459ec5`,
reviewed commit `aa0d24e7d3e5d83b36ad9800eee6114878926a8a`, review message 1713,
and merged PR #116 at merge commit `eff1b4d304e14ec176065bb4e733dfa4b75727fc`,
reviewed commit `5f96ea25fba3c8a7a2c566c7aca43b17c0c3cd61`, review message 1733,
and merged PR #117 at merge commit `a7442688ad264ad90e09a313b87c6f47fc5a9e6c`,
reviewed commit `f5e58bb9aa6182092ccfaa5cc7197abb9730fd39`, review message 1751,
and merged PR #118 at merge commit `b8c21b606dde18bf77868f1f86343bdfcd7d1c56`,
reviewed commit `0fc00241619df7029fe7b687db7b8923d980e6ce`, review message 1763,
and merged PR #119 at merge commit `9f1a597565dd81fa4b76074782a598f1fbd8b989`,
reviewed commit `4454b97eb58270cd9da5426a3b6bc3bf990120e8`, review message 1778,
and merged PR #120 at merge commit `3ba03e8b19680573fbd692e744f1f20b14219b2d`,
reviewed commit `d45e344be102dd15de4a7cfa0c37ff1100ef7ac8`, review message 1790,
`Decisions: None`, and `Open findings: None`. The pending ledger entries are the
settled decisions and
explicit compatibility exceptions recorded in this plan, the deferred finding
F3 with its restore condition, the open findings F10, F24, F25, F26, and F27, and the
closed findings F1, F2, F4, F5, F6, F7, F8, F9, F11, F12, F13, F14, F15, F16,
F17, F18, F19, F20, F21, F22, and F23 with their recorded evidence. F21, the
optional
deterministic percentiles output for `advanced_statistics.py` parity, is closed
by the phase 4 increment 2 `--percentiles` implementation. F26 tracks the
deferred measured plot size candidates `-Oz` and `-flto`. F27 tracks the
`hyperfart-plot` SVG, HTML, and summary JSON write and close failure defect on
a full device. `STATE.md` is not
edited by this documentation update, and F10 tracks this gap.

Historical final-tree baseline: `bench/baseline-final-tree-linux-x86_64.json`
(sha256 `3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`)
records the final-tree run on commit `c4c9f03c94e1cebdd3489ee4344f97a069034d50`;
its measurements and instrument limits are in
[Historical final-tree baseline](measurement.md#final-tree-baseline). The
final-tree binary is 390,192 bytes, sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`. The
current-tree baseline is `bench/baseline-phase-2-current-tree-linux-x86_64.json`
(173,644 bytes, sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`), whose
conditions and limits are in [Current-tree measurement
record](measurement.md#current-tree-measurement-record). The current
differential report is `bench/differential-linux-x86_64.json` (333 probes: 236
match, 94 diverge, 3 unavailable, 0 nondeterministic; sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8`), and probe
definitions are sha256
`6c16d6f357481b408570f67b7a2c0038757938e3360d0b4fa6ef248a6e2d9c33`.

> **Archived historical records resume.**

## Increment record: increment 1 phase 1 Linux-first scope and CI policy

This increment ran on branch `increment-1-linux-ci-policy` from `main` at
`9fb4e8996e65bf5271514e9968ad5af9fd65a90d`. Changed files:
`.github/workflows/ci.yml`, `README.md`, `docs/usage.md`,
`docs/FINDINGS.md`, `docs/hyperfine-parity-plan.md`, and
`docs/measurement.md`. `STATE.md`, `bench/**`, `src/**`, `test/**`,
`Makefile`, `docs/compatibility.md`, and `docs/output.md` are unchanged;
`src/os_darwin.f90` remains in the tree. The matrix is `os: [ubuntu-latest]`
only with unfiltered `on: push:` and `on: pull_request:`, no cancelling
concurrency, the Linux `gfortran python3 valgrind` install, `uname -a`, and
`make clean && make build && make test`; the macOS install step and Darwin
`sw_vers` branch were removed. `README.md` and `docs/usage.md` state Linux with
glibc as the supported platform and the retained macOS code as deferred and
unverified. F3 is Deferred with the restore condition above; F4, F5, F7, and
F10 remain open.

Recorded evidence: PR #42 push run `50938743131` attempt 2 (attempt 1 had
`test (macos-26)` cancelled) for merge commit
`bd1a9a5e412e782607fce55dc9eb96e994c437c2` reported `test (ubuntu-latest)`
success in 125 s and `test (macos-26)` 199 s; PR #42 ledger push run
`50938753681` attempt 2 (attempt 1 had `test (macos-26)` cancelled) for ledger
commit `9fb4e8996e65bf5271514e9968ad5af9fd65a90d` reported `test (ubuntu-latest)`
success in 126 s and `test (macos-26)` 193 s;
historical Ubuntu job durations for PR #37 through PR #41 range from 106 s to
131 s. Derived expectation: each push and pull_request run removes one
`test (macos-26)` job of 193–199 s and keeps the single `test (ubuntu-latest)`
job at about 106–131 s with no added steps, so total job time per run drops by
about 193–199 s (roughly 60%). Local gates: `make clean && make build && make
test` exited 0 in 70 s with 0 log lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, logging `passed: leak audit (11 cases)`
with no `skip: leak audit` line, `ok: pty progress rendering, phases, widths,
and visibility`, and `ok: differential report consistency: 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic)`; `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files, 73 links,
56 anchors; 27 help options, 30 documented options, 3 documented exceptions;
318 probes; `python3 test/test_probe_definitions.py` exited 0. Unchanged
artifact hashes: `bench/differential-linux-x86_64.json`
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`,
`bench/baseline-final-tree-linux-x86_64.json`
`3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`, and
`STATE.md` `083505c99d9d75d47f6384659fb5b741e59c0b70aa5b6aa7de0e7b92a57e9e75`.

Local branch cleanup: `git branch --merged main` listed `feature/macos-support`
at `e14103e85d10f5390e13e72a29c291db170343f7` before deletion; it was deleted
with `git branch -d`. Local branch count moved from 40 (39 baseline branches
plus this increment branch) to 39 (main plus 38 branches not ancestry-contained
in `main`). The remote-tracking count was 39 before pushing this branch and is
40 after pushing `origin/increment-1-linux-ci-policy`; no existing remote
branch was modified or deleted. All 38 kept branches are listed with the reason
"not ancestry-contained in `main`" in the increment record in
`docs/measurement.md`.

## Increment record: increment 2a precision and host imprint scoreboard

This increment ran on branch `increment-2a-scoreboard` from `main` at
`e5c0ab0fd938ed29eae04ae0e5237370f3cfa6a0`. Changed files:
`bench/scoreboard-linux-x86_64.py`, `bench/scoreboard-linux-x86_64.json`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. Every existing
`bench/**` file, all historical `bench/*.json` artifacts, `bench/ref_timer.c`,
`src/**`, `test/**`, `Makefile`, `.github/**`, `STATE.md`, and the other
forbidden documents are unchanged. `STATE.md` on `main` at `e5c0ab0` has
sha256 `1ee199e1ce9ba226af433045949e967bb21162719f5a3d423cd5c3aa917c7cce`;
the earlier hash `083505c99d9d75d47f6384659fb5b741e59c0b70aa5b6aa7de0e7b92a57e9e75`
is the `STATE.md` blob at `e5c0ab0~1` before the ledger commit. Historical
artifact hashes remain `bench/differential-linux-x86_64.json`
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c` and
`bench/baseline-final-tree-linux-x86_64.json`
`3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`.

The new script uses only the Python 3 standard library and recorded system
tools. It records the phase 2 precision and host-imprint dimensions for ten
fixed workloads: binary metadata; external wait4 wall time and total CPU
including spawn/wait overhead and descendant-inclusive rusage; parent-only
perf task-clock, cycles, and instructions with unclamped derived child CPU;
tool-alone peak RSS from `/usr/bin/time -v` with the GNU time parent floor and
the wait4 inherited-parent RSS floor; parent-pid-filtered valgrind lackey
syscall counts from two traces with a determinism comparison; descriptor
high-water mark; child process count; page faults, block I/O, and context
switches from wait4 and GNU time; and instruction/hardware counters with
`unavailable` and instrument error when perf counters are denied. The script
asserts provenance, structural completeness, and successful exit codes, and
asserts no performance threshold. It runs manually and is not invoked by
`make test` or CI.

The artifact is `bench/scoreboard-linux-x86_64.json` (sha256
`3b4269ba086244b362529ee979362ec323f0ff4032a7d17756fe184825a5c596`,
2,406,472 bytes). `python3 bench/scoreboard-linux-x86_64.py --output
bench/scoreboard-linux-x86_64.json` exited 0 in 97.59 s (wrapper 97.65 s) with
`failures: []`, `aborted: false`, `temporary_directory_removed: true`, all
provenance checks true, and no `unavailable` dimensions. The sleep calibration
measured true wall time for direct `sleep 0.05` as mean 0.050531 s, median
0.050492 s, sample standard deviation 0.000098 s over 20 samples after 2
warmup runs. The measurement summary, workload tables, deltas, calibration
conditions, determinism differences, and instrument limits are in
[Precision and host imprint scoreboard](measurement.md#precision-and-host-imprint-scoreboard).

Gates on the branch: before the documentation update, `make clean && make
build && make test` exited 0 in 69.95 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`. After the documentation update, `make clean
&& make build && make test` exited 0 in 70.60 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)` with no
`skip: leak audit` line, `ok: pty progress rendering, phases, widths, and
visibility`, `ok: markdown links and anchors: 7 files, 74 links, 57 anchors`,
`ok: option list matches --help: 27 help options, 30 documented options, 3
documented exceptions`, `ok: differential report consistency: 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic)`, and
`ok: automatic-unit report probes use stable sleep workloads`. The binary
remained 390,192 bytes with sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`.
`python3 test/verify_documentation.py ./bin/hyperfart` reported 7 files, 74
links, and 57 anchors; `python3 test/test_probe_definitions.py` exited 0.
Expected CI time change is 0 s because no Makefile, test, or workflow file
changed and the scoreboard script is manual. The accuracy suite for known-true
CPU and allocation workloads with `bench/ref_timer.c` remains a separate later
increment.

## Increment record: increment 2b accuracy suite

This increment ran on branch `increment-2b-accuracy` from `main` at
`4af7c782d02b3564cd2cfc5566b21ee0886e3b66`. Changed files:
`bench/accuracy-linux-x86_64.py`, `bench/accuracy-linux-x86_64.json`,
`bench/accuracy_helpers.c`, `docs/measurement.md`, `docs/FINDINGS.md`, and
`docs/hyperfine-parity-plan.md`. Every existing `bench/**` file, including
`bench/ref_timer.c`, `bench/scoreboard-linux-x86_64.py`,
`bench/scoreboard-linux-x86_64.json`, and all historical `bench/*.json`
artifacts, is unchanged. `STATE.md` (sha256
`3561a366a1148d385c8453492dfbd69f8ec8817e0df4da8c75b61816fbe2227e`),
`src/**`, `test/**`, `Makefile`, `.github/**`, `README.md`, `docs/usage.md`,
`docs/output.md`, `docs/compatibility.md`, and `LICENSE-*` are unchanged.
Existing artifact hashes remain `bench/scoreboard-linux-x86_64.json`
`3b4269ba086244b362529ee979362ec323f0ff4032a7d17756fe184825a5c596`,
`bench/differential-linux-x86_64.json`
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`, and
`bench/baseline-final-tree-linux-x86_64.json`
`3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`.

The new manual suite uses only the Python 3 standard library and recorded
system tools and is not added to `make test` or CI. It compiles
`bench/ref_timer.c` unchanged and `bench/accuracy_helpers.c` with gcc into a
script-owned temporary directory that is removed before exit. It measures four
accuracy cases against known true values: the `ref_timer` waitpid/wait4
calibration on `/bin/true` and direct `sleep 0.05`; sleeps at 0.01, 0.05, and
0.25 s against an external `posix_spawnp` plus `wait4` `CLOCK_MONOTONIC`
bracket (`end_to_end_true`) and a helper self-measured `clock_nanosleep`
span (`sleep_only_true`), with three direct tool invocations per case and
three shell-mode invocations for `sleep 0.05`; a 0.2 s user-space CPU-burn
helper child whose self-measured `getrusage` `ru_utime` and `ru_stime` are
compared with tool-reported child CPU; and 8 MiB and 32 MiB known-allocation
helper children with an `alloc 0` baseline, compared with tool-reported peak
RSS and cross-checked with GNU time and wrapper `wait4`. The script records
raw samples, sample statistics, signed error, relative error, within-run and
across-invocation variance, host, load, toolchain, provenance, instrument
limits, and all command lines. It asserts provenance, structural completeness,
successful exit codes, and the 600 s bound, and asserts no accuracy threshold.

The artifact is `bench/accuracy-linux-x86_64.json` (sha256
`d39f6aeb108d7d1b2b8597d1d3e080a5f94670546629cad8032565cd7db79d09`,
758,875 bytes). `python3 bench/accuracy-linux-x86_64.py --output
bench/accuracy-linux-x86_64.json` exited 0 in 45.35 s (wrapper 46 s) with
`failures: []`, `aborted: false`, `temporary_directory_removed: true`, exit
status 0, all provenance checks true, and the temporary directory removed. The
`ref_timer` calibration, sleep true values, sleep error and variance tables,
CPU-burn results, allocation results, cross-checks, instrument limits, host
baseline status, and Phase 3 input are in
[Accuracy suite](measurement.md#accuracy-suite).

Host baseline status: increment 2a already satisfies the Phase 2 host baseline
refresh with `bench/scoreboard-linux-x86_64.json` (sha256
`3b4269ba086244b362529ee979362ec323f0ff4032a7d17756fe184825a5c596`). The
scoreboard records host kernel, OS, libc, CPU, memory, `perf_event_paranoid`,
load average before and after the run and per workload, toolchain versions,
candidate provenance, and reference provenance with pin, clean checkout, size,
sha256, stripped state, and version, measured on a tree whose source, build
files, tests, and binary hash are unchanged at `4af7c78`. No new baseline
artifact was produced; the pointer is recorded in `host_baseline_status` and
the accuracy suite section.

Phase 3 input: the accuracy artifact records `phase3_input` with finding F12
from the scoreboard artifact. On `export_json`, candidate parent instructions
mean 3,238,631.7 versus reference 763,553.0 (+2,475,078.7, ratio 4.24), wall
mean 0.000858 s versus 0.000695 s (+0.000163 s, +23.5%), and GNU-time RSS mean
3,390,259 B versus 3,528,704 B. On `export_csv`, candidate parent instructions
mean 1,107,779 versus 724,332 (+383,447) and wall +0.000024 s. Markup exports
show lower candidate parent instructions (about 0.50M versus 0.70M) and lower
wall; `direct_true_r20`, `direct_sleep005_r10`, `shell_sleep005_r10`, and
`parameter_scan_r2` also show lower candidate parent instructions and wall.
These are measured values from the recorded artifact and are recorded as Phase
3 input; no optimization is made in increment 2b. F12 is Open in
[docs/FINDINGS.md](FINDINGS.md) with closure criterion a Phase 3 change
recording before/after scoreboard `export_json` measurements with candidate
parent instructions and wall at or below the reference under the recorded
conditions, or a recorded architect decision accepting the difference; the
falsifier is a rerun under the recorded conditions with candidate `export_json`
parent instructions and wall at or below reference.

Gates on the branch: `make clean && make build && make test` exited 0 in
68 s (make build 3.40 s, make test 63.99 s) with 0 log lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, logging `passed: leak audit (11 cases)` with
no `skip: leak audit` line, `ok: pty progress rendering, phases, widths, and
visibility`, and `ok: differential report consistency: 318 probes (231 match,
83 diverge, 4 unavailable, 0 nondeterministic)`; `bin/hyperfart` remained
390,192 bytes with sha256
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 and reported
7 files, 79 links, and 60 anchors; `python3
test/test_probe_definitions.py` exited 0. The full accuracy run finished in
45.35 s, below the 600 s bound, and the temporary directory was removed.
Expected CI time change is 0 s because no Makefile, test, or workflow file
changed and the accuracy suite is manual only.

## Increment record: increment 3a JSON export fix

This increment runs on branch `increment-3a-json-export` from `main` at
`f7635fc09e1ffaf31413d16f2fac7449d24f9826`. Commits are diagnosis `f6aa121`
(`docs/measurement.md` only, no `src/` change) and source fix `83365ca`
(`src/export.f90`). Changed files: `src/export.f90`,
`bench/scoreboard-linux-x86_64.py` (expected candidate sha256 constant only;
`WORKLOADS` remains ten), refreshed `bench/scoreboard-linux-x86_64.json`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and
`docs/FINDINGS.md`. `STATE.md` (sha256
`666273cb2a978c0cfcb3891cd80b29f75b859ae74a636fefe5d39d49fbacb9ad`),
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`),
`bench/accuracy-linux-x86_64.json` (sha256
`d39f6aeb108d7d1b2b8597d1d3e080a5f94670546629cad8032565cd7db79d09`),
`bench/accuracy-linux-x86_64.py`, `bench/accuracy_helpers.c`,
`bench/ref_timer.c`,
`bench/performance-profile-report-startup-linux-x86_64.json` (sha256
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`), and
historical `bench/` artifacts are unchanged.

The diagnosis used a `-g -Os` no-strip debug build (685,056 bytes, sha256
`d6c2f66ec92efeaacf403be4aed10e7b35429068fe98644b835d3201af50184a`) and
callgrind on the exact `export_json` workload. The detailed run recorded
3,655,831 total parent instructions, 1,174,977 on `export_csv`, and 500,436
with no export. On `export_json`, `write_json_export` was 3,159,756 inclusive
Ir (86.43%), `format_number` 3,023,868 (82.71%) over 45 calls,
`append_json_result_end` 2,736,710 (74.86%) with 40 `format_number` calls worth
2,668,840 Ir (73.00%), `probe_decimal_precision` 2,985,041 (81.65%) over 235
probes, and `string_builder` self cost 23,907 (0.65%). Inside the 235 probes,
the libgfortran internal write path contributed 1,627,476 Ir and the
list-directed read path 987,018 Ir. Two temporary counterfactual builds
reduced single-run summary formatting calls from 40 to 10 (45 to 15 total)
with byte-identical 15-file five-format fixtures including signed zero; the
byte-safe counterfactual reduced probes from 255/235/255 to 81/79/83 and total
Ir by mean 2,216,006.7 (sample SD 203,325.3) in three alternating pairs. The
source fix in `src/export.f90:append_json_result_end` formats `mean` once and,
when `count == 1` and `same_real(mean, median)` holds, reuses the mean text for
`median`, `min`, and `max`; otherwise it formats median and, for `count == 1`,
reuses median text for `min` and `max`. This preserves the signed-zero mean
`+0.0` versus median/min/max `-0.0` behavior and leaves the `count > 1` path and
`format_shortest_decimal` untouched. No regression test was added because
emitted bytes are unchanged and the existing export tests already pin the
single-run, signed-zero, subnormal, maximum-double, notation-edge, and
12-decimal scan cases; a byte-pinning test would pass on the baseline tree.

Gates after the fix: `make clean && make build && make test` exited 0 in
67.94 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, logged
`passed: leak audit (11 cases)` with no skip line,
`ok: pty progress rendering, phases, widths, and visibility`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. The final-tree gate after the documentation
update exited 0 in 71.88 s with zero warning/error lines, the same three
markers, `ok: markdown links and anchors: 7 files, 82 links, 63 anchors`, and
`ok: automatic-unit report probes use stable sleep workloads`. The new
production binary is 390,192 bytes, sha256
`287e770bff140f6d8b191b4d28c6e5d631fd5ac030ac350e0a6a2bb0e571f0a7`.
Output parity compared the rebuilt baseline binary
`66b3a36ab7f9c9b738ac7f7f056f96e05739d747f2709937239ce1ae53c6c1ba` against the
new binary on seven deterministic debug workloads covering all five formats
(debug 10-run exports, negative zero, subnormal, maximum double, 12-decimal
scan, parameter scan, and a two-command export): all 28 non-JSON files were
byte-identical and all 7 JSON files were equal after replacing only top-level
`start_time`; the two console debug reports also matched byte-for-byte. Two
full differential runs into temporary reports (66.65 s and 66.96 s) recorded
318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic) with 0
per-probe status, candidate-effect, numeric-format, or repeat-consistency
differences; `param_scan_decimal_12_places` stayed `diverge` and the committed
differential report stayed unchanged.

The refreshed scoreboard command `python3 bench/scoreboard-linux-x86_64.py
--output bench/scoreboard-linux-x86_64.json` exited 0 in 98.18 s artifact time
(wrapper 98.25 s) with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, all provenance checks true, and ten
workloads. The new artifact is 2,408,863 bytes, sha256
`11c9683af6765afdfb73bdac624916dcdf091d36fe2c4485c4e0468f2a4966dd`.
`export_json` candidate parent instructions changed from 3,238,631.7 (SD
193,451.2) to 1,480,298.0 (SD 64,398.7), -1,758,333.7 (-54.29%), against
refreshed reference 763,039.0 (SD 2,528.5); wall changed from 0.000858008 s
(SD 0.000078322) to 0.000701318 s (SD 0.000052868), -0.000156690 s (-18.26%),
against refreshed reference 0.000691452 s (SD 0.000079533); parent task-clock
changed from 0.000719883 s to 0.000618833 s, -0.000101050 s (-14.04%), against
refreshed reference 0.000595536 s; GNU-time RSS changed from 3,390,259.2 B to
3,399,270.4 B, +9,011.2 B (+0.27%), against refreshed reference 3,571,302.4 B.
Other workload instruction means changed between -2.73% and +1.26%, and the
full refreshed and before/after tables with variance are in
[JSON export fix and scoreboard refresh](measurement.md#json-export-fix-and-scoreboard-refresh).

F12 remains Open with a reduced gap: the refreshed candidate `export_json`
parent instructions and wall remain above the refreshed reference by
+717,259.0 instructions (ratio 1.94) and +0.000009866 s wall (+1.43%) under
the recorded conditions; closing the residual requires changing the F1
`format_shortest_decimal` per-value probe cost or adding a wider distinct-value
cache beyond this bounded call-site fix. Startup decision: `--version` and
`--help` were not added to the scoreboard in 3a, the ten-workload set was kept
unchanged, F2's
`bench/performance-profile-report-startup-linux-x86_64.json` remains the
startup measurement record, and any startup workload addition needs a separate
decision or charter. Expected CI time change is 0 s because no Makefile, test,
or workflow file changed. Temporary debug builds, counterfactual sources, old
source build, parity outputs, differential reports, and scoreboard captures
were removed after measurement.

## Increment record: increment 3b decimal formatting redesign

This increment runs on branch `increment-3b-decimal-format` from `main` at
`b2117d1fd8feb445c873c9ca7c090ddf85db0bf3`. Commits are diagnosis `419d443`
(`docs/measurement.md` only, no `src/` change) and production source
`0ee7b36` (`src/export.f90`). The documentation and artifact commit changes
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, `docs/FINDINGS.md`,
`bench/scoreboard-linux-x86_64.py` (expected candidate sha256 and size
constants only; `WORKLOADS` remains ten), and the refreshed
`bench/scoreboard-linux-x86_64.json`. `STATE.md` (sha256
`55db64bb91fe49a9ffdbde47c44abcbaa0e09aced53bb2d8925260373114d4ca`),
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`),
`bench/accuracy-linux-x86_64.json` (sha256
`d39f6aeb108d7d1b2b8597d1d3e080a5f94670546629cad8032565cd7db79d09`),
`bench/baseline-final-tree-linux-x86_64.json` (sha256
`3e5faf0fe716bcec27c9a9f5b5d5cf8f8a661bfc69a55144d200d80502f55c8a`),
`bench/performance-profile-report-startup-linux-x86_64.json`, all historical
`bench/` artifacts, `Makefile`, `.github/`, tests, and the reference pin are
unchanged.

The diagnosis used a `-g -Os` no-strip debug build (685,424 bytes, sha256
`39cd5689d5c151c22df5907322b2e582b3a9b708512de61ccacf56faf53f3d54`) and
callgrind on the exact scoreboard `export_json` workload, with comparison runs
for `export_csv` and no export. The detailed run recorded 1,658,630 total
parent instructions on `export_json`, 1,120,164 on `export_csv`, and 494,513
with no export. On `export_json`, `format_number` was 1,022,845 inclusive Ir
(61.67%) over 15 calls, `format_shortest_decimal` 1,021,012 (61.56%, self
8,701), and `probe_decimal_precision` 1,009,800 (60.88%, self 72,506) over 79
probes; the probe write path was 549,468 Ir including self (54.41%), the read
path 340,910 Ir (33.76%), and the blank scans 116,736 Ir (11.56%). On
`export_csv`, `format_display_number` was 604,513 inclusive Ir (53.97%) over 8
calls and `probe_decimal_precision` 596,677 (53.27%) over 44 probes. A
temporary pure-Fortran prototype under `/tmp/hf-3b-proto-src` used checked
`int128` rounding and exact binary64 rounding-interval checks to select the
same shortest precision in the same search order for guarded decimal exponents
in `[-15, 15]`, with the unchanged probe path as fallback outside the guard,
overflow, or the precision-16/17 boundary. Three alternating baseline/prototype
callgrind pairs recorded `export_json` 1,657,644.3 ± 147,412.6 to 731,405.7 ±
4,749.7 Ir (-55.88%) with probes 67/79/87 to 0/0/0, and `export_csv`
1,180,022.7 ± 7,011.5 to 571,160.0 ± 2,991.0 Ir (-51.60%) with probes 48/48/48
to 0/0/0. The prototype formatted 1,288,025 corpus values (explicit edges
including negative zero, subnormal, maximum double, notation boundaries,
`9.6`, `9.999999999999998`, `2^-645`; every power of two exponent with ±200
ulp neighbours; 200,000 random bit patterns; 200,000 guarded-range samples;
50,000 decimal-derived values) into 2,576,050 strings with zero mismatches and
identical sha256 `bd80f8df72d80ab3a498e1d2cac499625ab86bdb3e15b8cfd1b56a89410dc6eb`,
and matched the baseline on 39 deterministic fixture files including console
confidence-interval and Cohen's d reports; the sorted fixture manifest is
sha256 `4a102d1f2c44d28743ab017e9048428fb4839982fe4739cd12600efd8bdcd5d5`.
Falsifiers were disproportional Ir reduction, failure to cover the measured
workloads, or any changed formatted string; none fired.

The production change in `src/export.f90` adds the guarded pure-Fortran fast
path and shared `build_shortest_text`, keeps the existing probe search as the
fallback, and leaves all formatting policies, emitted bytes, public interfaces,
confidence intervals, Cohen's d, outliers, console reports, and
`src/string_builder.f90` unchanged. No new regression test was added because
existing tests pin the edge cases and output bytes and the corpus comparison
covers the new fast path; expected CI time change is 0 s. The production debug
build (694,816 bytes, sha256
`126a8f904bea30b675770c1fd88cde34f1a8f947e1aa3092f2adbf58ec752ec3`)
recorded 740,696 Ir on `export_json` with 0 probe calls and 573,172 Ir on
`export_csv` with 0 probe calls. `make clean && make build && make test` exited
0 in 66.80 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`,
`passed: leak audit (11 cases)` with no skip line,
`ok: pty progress rendering, phases, widths, and visibility`,
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`, `ok: markdown links and anchors: 7 files, 83
links, 64 anchors`, `ok: option list matches --help: 27 help options, 30
documented options, 3 documented exceptions`, and `ok: automatic-unit report
probes use stable sleep workloads`. The production binary is 394,320 bytes
(+4,128 B), sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`.
Output parity compared the rebuilt baseline binary
`287e770bff140f6d8b191b4d28c6e5d631fd5ac030ac350e0a6a2bb0e571f0a7` with the
new binary on seven deterministic debug workloads covering all five formats
and two console debug reports: all 39 files matched (28 non-JSON and 4 console
files byte-identical; 7 JSON files equal after replacing only top-level
`start_time` with `NORMALIZED`), with the same manifest sha256
`4a102d1f2c44d28743ab017e9048428fb4839982fe4739cd12600efd8bdcd5d5`. The
production corpus dump matched baseline at 1,288,025 lines and sha256
`bd80f8df72d80ab3a498e1d2cac499625ab86bdb3e15b8cfd1b56a89410dc6eb` with zero
mismatches. Two full differential runs into temporary reports exited 0 in
66.80 s (928,456 bytes, sha256
`9abe1d656666654c64876f49bcafa6677c9c182636f4cbb279f1e53efab92f68`) and
66.88 s (932,158 bytes, sha256
`c1e1157f09ceb1e67e793205e12ac006c1c5e31b76ad776e9652546ff85ae54c`), both
recording 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic) with 0 per-probe status, candidate-effect, numeric-format,
or repeat-consistency differences and `param_scan_decimal_12_places` still
`diverge`.

The refreshed scoreboard command `python3 bench/scoreboard-linux-x86_64.py
--output bench/scoreboard-linux-x86_64.json` exited 0 in 97.34 s (bound
900 s) with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, temporary directory
`/tmp/hyperfart-scoreboard-hlczds6c` removed, all provenance checks true, and
ten workloads. The artifact is 2,407,159 bytes, sha256
`416f03d9c5f7b59491ce13eb7008d176a98d73d4630999db5dea256b4fac0edf`.
`export_json` candidate parent instructions fell from 1,480,298.0 (SD
64,398.7) to 671,913.0 (SD 9,498.9), -808,385.0 (-54.61%), against refreshed
reference 762,012.9 (SD 2,949.8); wall fell from 0.000701318 s (SD 0.000052868)
to 0.000671768 s (SD 0.000081486), -0.000029550 s (-4.21%), against refreshed
reference 0.000728367 s (SD 0.000084053); task-clock fell from 0.000618833 s to
0.000512687 s against refreshed reference 0.000636588 s; GNU-time RSS changed
from 3,399,270.4 B to 3,182,592.0 B against refreshed reference 3,538,534.4 B.
`export_csv` candidate parent instructions fell from 1,090,669.1 (SD 32,716.0)
to 541,506.8 (SD 6,923.7), -549,162.3 (-50.35%), against refreshed reference
725,190.1 (SD 2,862.2); wall fell from 0.000695580 s (SD 0.000057796) to
0.000644280 s (SD 0.000079047), -0.000051300 s (-7.38%), against refreshed
reference 0.000695858 s (SD 0.000042102). The ten-workload scoreboard set was
unchanged; `--version` and `--help` remain covered by F2's
`bench/performance-profile-report-startup-linux-x86_64.json`, not the
scoreboard. F12 is closed in `docs/FINDINGS.md` because candidate `export_json`
parent instructions and wall are below the refreshed reference under the
recorded conditions, and the shared `export_csv` gap is also closed. The
diagnosis, refreshed scoreboard tables, and instrument limits are in
[Decimal formatting redesign and scoreboard refresh](measurement.md#decimal-formatting-redesign-and-scoreboard-refresh).
Temporary debug builds, prototype sources, baseline source build, dump
programs, corpus file, parity outputs, differential reports, and scoreboard
captures were removed after measurement.

## Increment record: increment 6 debug-report parent-instruction diagnosis

This increment runs on branch `increment-6-debug-report-diagnosis` from `main`
at `6161c01d9f3728a87d57efc6789b39782e037897`. The changed files are
`docs/measurement.md`, `docs/FINDINGS.md`, `docs/hyperfine-parity-plan.md`,
and the new artifact
`bench/performance-profile-debug-report-linux-x86_64.json` (46,023 bytes,
sha256 `6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`).
`STATE.md`, all `src/` and `test/` files, `Makefile`, `.github/`, the
reference pin, `bench/scoreboard-linux-x86_64.json` (2,407,159 bytes, sha256
`416f03d9c5f7b59491ce13eb7008d176a98d73d4630999db5dea256b4fac0edf`),
`bench/accuracy-linux-x86_64.json`, `bench/differential-linux-x86_64.json`
(sha256 `8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`),
`test/differential_hyperfine.py` (sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`), and
all historical `bench/` artifacts are unchanged. No source change was made,
so no scoreboard or accuracy refresh was run and no output-parity or
differential-status claim beyond the unchanged binary is needed.

The hypothesis was that report rendering and formatting contribute a material
share of the `debug_report` candidate-parent-instruction excess and that a
bounded byte-identical change in `src/report.f90` can reduce the exact
scoreboard `debug_report` parent instruction mean to at or below the reference
mean 992,937.0. The falsifier was that callgrind and the full-vs-none control
show report rendering and formatting do not account for the excess, or that no
byte-identical bounded `src/report.f90` change reaches the reference mean.
Both clauses fired.

The `-g -Os` no-strip debug build was 694,784 bytes, sha256
`f8dae732a49263fe3b94c42d54cd7e056b98adc41e84c3135ccce8a1e70fd697`, built in
3.97 s with zero warning/error lines. Three callgrind repeats per workload on
the scoreboard effective environment produced identical totals: `debug_report`
1,313,968 Ir, `--style none` control 1,099,916 Ir (delta 214,052 Ir, 16.29%),
`report1` 1,322,474 Ir, and `report2` 2,235,127 Ir. On `debug_report`,
`_dl_start` is 328,182 Ir (24.98%, 1 call), `MAIN__` 956,261 (72.78%, 1),
`collect_run_samples` 539,838 (41.08%, 1), `set_iteration` 285,855 (21.76%),
`set_process_environment` 274,888 (20.92%), `run_mock_command` 229,728
(17.48%), `parse_mock_sleep` 226,178 (17.21%), `parse_float_value` 203,078
(15.46%), `render_report` 190,249 (14.48%, 1), `assemble_command_result`
105,805 (8.05%, 1), `median` 84,238 (6.41%, 11), `render_report_table` 73,594
(5.60%, 1), `format_metric_value` 66,763 (5.08%, 8 calls),
`format_fixed` 72,795 (5.54%, 10 calls), `append_retained_report` 34,022
(2.59%, 1), `parse_cli` 33,424 (2.54%, 1), `write_report_text` 19,880
(1.51%, 1), `count_outliers` 44,450 (3.38%, 5), and
`median_absolute_deviation` 49,644 (3.78%, 6). The report path is
`render_report` plus `write_report_text`: 210,129 Ir (15.99%). Removing the
`format_metric_value` call (66,763 Ir) and the 12,916 Ir `format_fixed` call
inside `format_retained_ci_value` leaves a 130,450 Ir (9.93%) upper bound for
`src/report.f90` source cost. The `--style none` control records zero
`render_report` and zero `write_report_text` calls and keeps 539,838 Ir in
`collect_run_samples` (49.08%), 285,855 in `set_iteration` (25.99%), 229,728
in `run_mock_command` (20.89%), and 105,805 in `assemble_command_result`
(9.62%).

Native `perf stat --no-inherit -x,
-e task-clock:u,cycles:u,instructions:u` used 12 alternating pairs per
workload. Candidate `debug_report` parent instructions are 1,240,825.08 ± 5.07
(mean ± sample SD) versus reference 993,162.25 ± 414.93, a gap of +247,662.83
(+24.94% of the reference mean). Candidate `--style none` is 1,047,362.83 ±
1.11 versus reference 560,254.25 ± 341.79. The candidate full-vs-none delta is
193,462.25 instructions (15.59% of candidate exact) and the reference delta is
432,908.00 (43.59%). The candidate report path is 239,445.75 instructions
below the reference report path, while the candidate control is 54,200.58
above the reference full-report mean and 54,425.83 above the scoreboard
reference mean 992,937.0. The candidate control mean alone exceeds the
reference full-report mean, so eliminating all report rendering and formatting
cannot reduce the exact workload to the reference mean under the recorded
conditions; the report-path hypothesis and the bounded-`src/report.f90` claim
are falsified. The scoreboard baseline row remains candidate 1,244,586.3 ± 8.0
versus reference 992,937.0 ± 369.6.

Finding F13 is added in `docs/FINDINGS.md` with owner `implementation`, exact
reproducer commands, trigger (a report-formatting task, any scoreboard refresh,
or a `debug_report` performance task), status Open, closure criterion, and the
diagnosis evidence. Closing requires a future charter over the dominant
non-report files (`src/posix.f90`, `src/main.f90`, `src/cli.f90`,
`src/statistics.f90`, `src/outliers.f90`) or a recorded architect decision;
no output-byte, layout, rounding, warning, color, parity, or readability
tradeoff is proposed because the report path cannot close the gap. `STATE.md`
is not edited and F10 remains open.

Local gates: `make clean && make build && make test` exited 0 in 67.29 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)` with no skip line, `ok: pty progress rendering, phases, widths, and
visibility`, `ok: differential report consistency: 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic)`, `ok: markdown links and anchors:
7 files, 83 links, 64 anchors`, `ok: option list matches --help: 27 help
options, 30 documented options, 3 documented exceptions`, and `ok:
automatic-unit report probes use stable sleep workloads`. The rebuilt
`bin/hyperfart` is 394,320 bytes, sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`. Two full
differential runs into temporary reports exited 0 in 66.68 s and 66.69 s,
both recording 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic) with 0 per-probe differences against
`bench/differential-linux-x86_64.json` on `status`, `effect`,
`effect_numeric_formats`, and `repeat_consistent`; `param_scan_decimal_12_places`
remained `diverge`, and the temporary reports were removed after comparison.
`python3 test/verify_documentation.py ./bin/hyperfart`, `python3
test/test_probe_definitions.py`, and `git diff --check` exited 0. Expected CI
time change is 0 s because no Makefile, test, workflow, or source file
changed; the new artifact and documentation do not run in CI.

Ranked follow-up bottlenecks (proposals, not implemented in this increment):

1. **`debug_report` parent-instruction gap (F13).** The measured excess is
   dominated by non-report work outside `src/report.f90`: loader startup
   (24.98% of callgrind Ir), per-iteration environment `setenv` (21.76%), mock
   command float parsing (17.48%/15.46%), statistics and outliers (median
   6.41%, outliers 3.38%/3.78%), and command assembly (8.05%). A future charter
   over `src/posix.f90`, `src/main.f90`, `src/cli.f90`,
   `src/statistics.f90`, and `src/outliers.f90` can pursue this; the report
   path is 15.99% of callgrind Ir and 15.59% of native instructions and cannot
   close the gap alone.
2. **Export syscall counts.** The refreshed scoreboard records deterministic
   candidate-above-reference parent syscall counts on all five export workloads
   (`export_json` 126 versus 120, +6, +5.0%; the other four 125 versus 118,
   +7, +5.9%) with identical counts across two lackey traces, a startup and
   runtime initialization pattern (+7 `mmap`, +5 `newfstat`, +2 `newfstatat`,
   +5 `rt_sigaction`, +2 `rt_sigprocmask`, +1 `ioctl`, and lower counts on
   other calls), and candidate wall below reference on all five workloads
   (-4.6% to -8.2%). This is a real deterministic count difference with no
   measured wall cost; lackey distorts syscall cost. Treat as a bounded
   runtime-initialization task if prioritized or as an accepted tradeoff with
   the recorded evidence.
3. **Startup and loader paths.** F2 records `--version` 403,000 Ir with
   `_dl_start` inclusive 328,247 (81.45%) and `--help` 382,120.1 ± 8.5 perf
   instructions with loader inclusive 77.69%. Neither path is in the
   ten-workload scoreboard, and source-level work is below 12% on `--version`
   and below 20% on `--help`; closure would target dynamic-loader or runtime
   startup and remains an accepted limit.
4. **Scoreboard wall and RSS rows.** `parameter_scan_r2` wall is not a
   defensible gap (candidate median 0.062313513 s below reference median
   0.062626292 s; one candidate sample at 0.070424383 s raises the mean; the
   mean delta is 0.23 candidate SD), and peak RSS has no candidate-above-
   reference gap (candidate mean below reference on nine workloads and equal on
   `direct_sleep005_r10`; GNU time measures near the inherited-parent floor).
   These remain recorded measurement limits rather than optimization targets.
5. **Report formatting residual.** F2 records `render_report` inclusive at
   14.34% on `report1` and 18.58% on `report2`; this increment records 14.39%
   and 18.71%. The residual overlaps F13 and does not account for the
   `debug_report` excess; no bounded `src/report.f90` change is proposed.
6. **Open findings unchanged.** F4 (permission-denied hardware counters), F5
   (Windows `cmd.exe` handling), F7 (progress display-width exception), and
   F10 (`STATE.md` reconciliation) remain open with their recorded owners,
   reproducers, triggers, and closure criteria. F3 remains deferred with its
   restore condition.

## Increment record: increment 7 debug-report iteration-environment skip

This increment runs on branch `increment-7-debug-report-skip-iteration` from
`main` at `f13739202ea78f8cbc43e2c61ec0a763403057d7`. The changed files are
`src/main.f90`, `test/test_iteration.py`,
`bench/scoreboard-linux-x86_64.py`, refreshed
`bench/scoreboard-linux-x86_64.json`, `bench/accuracy-linux-x86_64.py`,
refreshed `bench/accuracy-linux-x86_64.json`, `docs/measurement.md`,
`docs/FINDINGS.md`, and `docs/hyperfine-parity-plan.md`. `STATE.md`,
`bench/differential-linux-x86_64.json` (sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`),
`test/differential_hyperfine.py` (sha256
`992eabaf67adb34502eabbf02592032191b53ae8768b7236b26cd68b9c49aaa6`), the
reference pin, `Makefile`, `.github/`, and all frozen historical artifacts are
unchanged. The F13 diagnosis artifact remains 46,023 bytes, sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

The hypothesis was that debug mode never spawns a child and never reads
`HYPERFINE_ITERATION` after setting it, so gating the per-iteration
`set_iteration` calls on `.not. cmd_opts%debug_mode` removes the F13
`set_iteration` cost (285,855 Ir, 21.76%, 50 `set_process_environment`
calls) and brings `debug_report` parent instructions at or below the reference
mean with unchanged output bytes and non-debug behavior. Reference evidence is
`/tmp/hf-ref-impl/src/benchmark/executor.rs:352`, where
`MockExecutor::run_command_and_measure` ignores `_iteration:
BenchmarkIteration` and does not touch the process environment. Source evidence
is that every debug path in `src/main.f90` calls `run_mock_command` and skips
all `prepare_child` and `run_prepared_command` calls; no debug path reads
`HYPERFINE_ITERATION`. `src/main.f90` gates `set_iteration` in
`run_warmup_phase`, `measure_initial_run`, and `collect_run_samples`, and gates
the top-level `get_process_environment` save and `restore_iteration` on
`.not. cmd_opts%debug_mode` with initialized dummy outputs. Non-debug iteration
values, warmup prefixes, save and restore behavior, lifecycle behavior, and
`src/posix.f90` are unchanged. `test/test_iteration.py` adds exact byte
assertions for the debug-report workload (463 bytes, sha256
`19dbea86f4eb4d18969ae34eb4cd782f682063b3304abb31265c8d5a9d7f1816`), the
invalid debug command error, and a debug lifecycle case with parent
`HYPERFINE_ITERATION=parent-sentinel` (462 bytes, sha256
`13f24afce452d147885a96b90c3653e6e027ad59c92b1065afc0ecd7fa5c472d`, exit 0).
The falsifier is a refreshed scoreboard `debug_report` candidate mean above
reference, callgrind without the `set_iteration` removal, or changed output
bytes, differential statuses, or leak audit; all checks passed.

Production baseline `make clean && make build` took 3.49 s with 0 warning or
error lines and produced `bin/hyperfart` 394,320 bytes, sha256
`b3fea464ee77f806f8a7325a7a8891cd126c714369167872253f9307d551a72a`. Candidate
production build took 3.52 s with 0 warning or error lines and produced 394,320
bytes, sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`.
Recorded no-strip debug flags were
`FFLAGS='-std=f2023 -Wall -Wextra -I src -g -Os'`, `CFLAGS='-g -Os'`, and
`PRODUCTION_LDFLAGS=`; baseline debug build took 3.97 s at
`/tmp/hf-inc7-baseline-debug/bin/hyperfart`, 694,792 bytes, sha256
`beb3a077bad2b0e39d52337d37371bb37e6fa6f101440642ab8a9219fda4efd9`;
candidate debug build took 4.07 s at
`/tmp/hf-inc7-candidate-debug/bin/hyperfart`, 695,184 bytes, sha256
`23ca725ca69540d320fc2b97aab456fa26e3ba8806374d54f7f1276ddcd1e967`. Host was
Solus 4.9 with `Linux 7.3.8-378.current x86_64`, AMD Ryzen 9 9950X3D, 32
logical CPUs, glibc 2.44, gfortran/gcc 15.2.1, Python 3.14.11, valgrind 3.28.1,
and perf 7.3.11; callgrind and perf removed `LC_ALL`, set `LC_NUMERIC=C`, kept
other variables inherited, ran from the repository root, and sent stdout to
`/dev/null`.

Callgrind three repeats per workload produced identical totals (sample SD 0):
baseline `debug_report` 1,315,758 Ir to candidate 1,021,565 Ir (-294,193,
-22.36%), and baseline `--style none` 1,102,074 Ir to candidate 807,554 Ir
(-294,520, -26.73%). `set_iteration` fell from 288,227 Ir over 50 calls to 0,
and `set_process_environment` fell from 277,260 Ir over 50 calls to 0. On
candidate `debug_report`, `_dl_start` is 328,170 Ir (32.12%), `MAIN__` 664,003
(65.00%), `collect_run_samples` 255,664 (25.03%), `run_mock_command` 229,423
(22.45%), `parse_mock_sleep` 225,873 (22.11%), `parse_float_value` 202,773
(19.85%), `render_report` 190,586 (18.66%), `assemble_command_result` 105,986
(10.37%), `median` 84,238 (8.25%), `count_outliers` 44,450 (4.35%), and
`render_report_table` 73,744 (7.22%).

Native perf used 12 alternating pairs for baseline versus candidate and 12 fresh
alternating pairs for candidate versus reference per workload. Candidate
`debug_report` parent instructions changed from 1,241,502.75 ± 1.48 to
964,047.42 ± 8.75 (-277,455.33, -22.35%), below fresh reference 993,182.33
± 332.98 by 29,134.92 (-2.93%) and below the refreshed scoreboard reference
mean 992,921.4. Candidate `--style none` instructions changed from
1,048,040.50 ± 0.90 to 770,294.67 ± 1.37 (-277,745.83, -26.50%), still above
reference control 560,054.75. Candidate full-vs-none delta is 193,752.75
(20.10%) versus reference 433,127.58 (43.61%). Task-clock sample dispersion is
large on the shared host; instruction rows are stable and task-clock is not the
closure signal.

Output parity between baseline `b3fea464...` and candidate `ce7b966c...`
matched exit status, stdout, and stderr for `debug_report`, `report1`,
`report2`, `--version`, `--help`, debug `--metrics all`, invalid debug commands,
and debug lifecycle fixtures with parent `HYPERFINE_ITERATION` and `--metrics
all`. Deterministic exports were byte-identical for CSV 346 bytes, Markdown
111, AsciiDoc 111, and org-mode 111; JSON was equal after normalizing only
top-level `start_time`. `make clean && make build && make test` exited 0 in
67.75 s with 0 warning or error lines, `passed: leak audit (11 cases)` with no
skip line, PTY marker, and 318-probe differential marker. Two full differential
runs used the recorded reference provenance flags into temporary reports,
exited 0 in 66.83 s and 66.71 s, recorded 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic), and had 0 per-probe differences against
`bench/differential-linux-x86_64.json` on `status`, `effect`,
`effect_numeric_formats`, and `repeat_consistent`; the temporary reports were
removed and the committed report and probe-definition hashes stayed unchanged.

`bench/scoreboard-linux-x86_64.py` updated `CANDIDATE_SHA256` and
`CANDIDATE_SIZE_BYTES` only. The refresh exited 0 in 97.28 s (bound 900 s) with
`failures: []`, `aborted: false`, `temporary_directory_removed: true`, all
provenance checks true, ten workloads, and artifact 2,408,060 bytes, sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`. The
`debug_report` row records candidate parent instructions 964,370.8 ± 13.1
versus reference 992,921.4 ± 336.0 (candidate below reference by 28,550.6,
-2.87%), wall 0.000448802 s versus 0.000538335 s, parent task-clock 0.000493053
s versus 0.000592758 s, and GNU-time RSS 3,264,102.4 B versus 3,326,771.2 B.
`export_json` candidate instructions 678,110.3 versus reference 763,000.6 and
wall 0.000687572 s versus 0.000742917 s, and `export_csv` candidate 540,511.8
versus 725,585.9 instructions and 0.000692273 s versus 0.000738251 s wall, remain
at or below reference; F12's closure evidence stands with the refreshed
scoreboard pointer. The ten-workload rows and variance are in
[measurement.md](measurement.md#debug-report-iteration-environment-skip-and-artifact-refresh).

F14 records the stale accuracy-script constants and impossible commit-interval
host-baseline assertion. The pre-fix script on `main` at `f137392` recorded
`host_baseline_status.sha256`, `host_baseline_status.git_diff`, and
`host_baseline_status.satisfied` failures. `bench/accuracy-linux-x86_64.py`
now sets `SCOREBOARD_SHA256` to the refreshed scoreboard hash and candidate
constants to the new binary, removes `HOST_BASELINE_COMMIT`,
`HOST_BASELINE_BASE_COMMIT`, the commit-interval `git diff` check, and
`source_unchanged_from_base`, and checks the on-disk scoreboard hash, candidate
provenance and metadata sha256/size, `all_checks_passed`, and presence of host
fields, candidate provenance, and reference provenance; it records
`repo_head_commit_at_run_time`, `repo_branch_at_run_time`,
`repo_worktree_status_at_run_time`, `repo_worktree_clean_at_run_time`, and
`candidate_source_commit_note`, and preserves failure recording. The initial
run recorded HEAD `f137392` before source/test commit; the corrected run used
clean commit `d466031e34ec0372cbe37cbbdc961d9b45ef88f7` containing the
candidate source and script label, with `bin/hyperfart` rebuilt to 394,320
bytes sha256 `ce7b966c...`. `python3 bench/accuracy-linux-x86_64.py --output
bench/accuracy-linux-x86_64.json` exited 0 in 45.23 s (bound 600 s) with
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
provenance all true, six host-baseline checks true,
`satisfies_phase_2_host_baseline_refresh: true`,
`repo_head_commit_at_run_time` `d466031e34ec0372cbe37cbbdc961d9b45ef88f7`,
`repo_branch_at_run_time` `increment-7-debug-report-skip-iteration`, empty
`repo_worktree_status_at_run_time`, `repo_worktree_clean_at_run_time: true`,
`phase3_input.source_artifact_sha256`
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`, and artifact
760,214 bytes sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`. F14 is
closed; the accuracy suite remains manual and asserts no accuracy threshold.

Final local gates after documentation edits and `git diff --check` are recorded
in the implementer report; `verify_documentation.py` and
`test_probe_definitions.py` must exit 0. Expected CI time change is near 0 s:
no Makefile, CI job, or workflow file changed, and the new regression test adds
three no-child debug-mode invocations measured under 0.01 s.

Ranked follow-up bottlenecks (proposals, not implemented in this increment):

1. **Mock-command float parsing.** After the iteration-environment removal,
   `parse_float_value` is the largest single non-loader, non-report function in
   callgrind `debug_report` at 202,773 Ir (19.85%) over 50 calls
   (`run_mock_command` 229,423, 22.45%; `parse_mock_sleep` 225,873, 22.11%).
   A charter would need a decimal-to-binary64 parser with parity for accepted
   syntax, rounding, and error diagnostics, plus exact output-byte tests; it is
   parity-sensitive and not bounded to a quick change.
2. **Statistics and outliers.** `median` is 84,238 Ir (8.25%) over 11 calls and
   `count_outliers` is 44,450 Ir (4.35%) over 5 calls in `debug_report`;
   changes need parity checks on sorting, median selection, MAD, and outlier
   counting across all workloads.
3. **Command assembly.** `assemble_command_result` is 105,986 Ir (10.37%) in
   `debug_report` and appears on every workload; a bounded task could inspect
   allocation and copy paths with the same parity and scoreboard discipline.
4. **Report formatting residual.** `render_report` is 190,586 Ir (18.66%) of
   `debug_report` after the change, and F2 records `render_report` 14.34% on
   `report1` and 18.58% on `report2`; this is below the closed F13 gap and
   overlaps existing report-layout parity constraints.
5. **Export syscall counts and startup.** The deterministic candidate-above-
   reference parent syscall counts on export workloads and the loader-dominated
   `--version`/`--help` paths remain recorded limits from prior increments; no
   wall cost was measured for the syscall count difference and source-level
   startup work is below 12% on `--version` and below 20% on `--help`.
6. **Open findings unchanged.** F4 (permission-denied hardware counters), F5
   (Windows `cmd.exe` handling), F7 (progress display-width exception), and
   F10 (`STATE.md` reconciliation) remain open with their recorded owners,
   reproducers, triggers, and closure criteria. F3 remains deferred with its
   restore condition.

## Increment record: increment 8 phase 3 dispositions and decimal property and round-trip tests

This increment runs on branch `increment-8-phase3-dispositions-roundtrip-tests`
from `main` at `ec31f983d7bcfdee811edaa4384cb52f80aa5217`. Changed files:
`test/test_export.f90`, new `test/test_export_roundtrip.py`, `Makefile` (one
new `python3 test/test_export_roundtrip.py ./$(BIN_DIR)/hyperfart` invocation
in the `test` target), `docs/measurement.md`, `docs/FINDINGS.md`, and
`docs/hyperfine-parity-plan.md`. `src/`, `bench/`, `.github/`, `STATE.md`,
`README.md`, `docs/usage.md`, `docs/output.md`, and `docs/compatibility.md`
are unchanged; `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`, and the
scoreboard, accuracy, differential, and debug-report profile artifact hashes
are unchanged from the baseline recorded in the increment 7 record.

Post-merge CI verification on `main`: run `52479355305` succeeded for merge
commit `9bd3d5526c74f9a07b5f46a1affa924fdd24fd11` (121 s), and run
`52479368108` succeeded for ledger commit
`ec31f983d7bcfdee811edaa4384cb52f80aa5217` (117 s).

Phase 3 dispositions are recorded as F15 through F18 in `docs/FINDINGS.md`:
F15 records export workload parent syscall counts above reference on all five
export workloads with candidate wall below reference and the valgrind lackey
cost-distortion limit, status open with accepted-tradeoff disposition; F16
records startup and loader-dominated `--version` and `--help` paths as an
accepted limit, status open; F17 records the GNU time tool-process peak RSS
inherited-parent floor as an accepted instrument limit with candidate mean at
or below reference on all ten scoreboard workloads, status open; and F18
closes the `parameter_scan_r2` wall outlier as not reproduced, with candidate
wall 0.062249921 ± 0.000157425 s versus reference 0.062401066 ± 0.000180453 s
and candidate median 0.062227356 s versus reference 0.062430705 s. F3 remains
deferred, F4, F5, F7, F10, F15, F16, and F17 are open, and F18 joins F1, F2,
F6, F8, F9, F11, F12, F13, and F14 as closed.

The Fortran property test in `test/test_export.f90` uses xorshift64 with shifts
13, 7, and 17 and fixed seed `88172645463325252` over 32 explicit edges and
2,048 pseudo-random finite binary64 bit patterns (2,080 values total, 994
negative random values), checking exact-bit round-trip and JSON/display grammar
and notation policies; it took 0.04 s. The new
`test/test_export_roundtrip.py` runs three bounded debug-mode invocations over
42 values (negative zero, smallest subnormal, minimum normal, maximum double,
`9.6`, `9.999999999999998`, `0.9999999999999999`, notation-threshold
neighbours around `1e-5` and `1e16`, 12-decimal values, `2^-645`, and 16
pseudo-random six-decimal values from seed `20261229`) exporting JSON, CSV,
Markdown, AsciiDoc, and org-mode together, checking exact-bit JSON and CSV
round-trips, signed zero, single-run empty/null stddev policy, table shape,
command cells, units, cross-format mean matching, and fixed display formatting;
it took 0.02 s. No production defect was exposed by either test.

Local gates: `make clean && make build && make test` exited 0 in 68.85 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)` with no skip line, the PTY progress markers, the 318-probe differential
marker (231 match, 83 diverge, 4 unavailable, 0 nondeterministic), and the new
property and round-trip lines. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 with 7 files, 88 links, 69 anchors; 27 help options,
30 documented options, 3 documented exceptions; and the 318-probe differential
line. `python3 test/test_probe_definitions.py` and `git diff --check` exited 0.
Measured added test time is 0.06 s combined, so expected CI time change is
about 0.1 s with no workflow or job change. The detailed evidence, explicit
edge list, and test protocol are in `docs/measurement.md` section "Increment 8
record: phase 3 dispositions and decimal property and round-trip tests".

## Increment record: increment 9 phase 5 ergonomics (man page, completions, install)

This increment runs on branch `increment-9-phase5-ergonomics` from `main` at
`6bb048ca5be0edfbe1f877fb305e0454c7607bab`. Changed files: new
`doc/hyperfart.1`, new `doc/completions/hyperfart.bash`,
`doc/completions/hyperfart.zsh`, and `doc/completions/hyperfart.fish`,
`Makefile` (`PREFIX ?= /usr/local`, `DESTDIR ?=`, an `install` target, and one
`sh test/test_install.sh ./$(BIN_DIR)/hyperfart` invocation in the `test`
target), `test/verify_documentation.py` (new man-page and completion
consistency check with existing checks unchanged), new `test/test_install.sh`,
`README.md` (Install section), `docs/hyperfine-parity-plan.md`, and
`docs/measurement.md`. `src/`, `bench/`, `.github/`, `STATE.md`,
`docs/usage.md`, `docs/output.md`, `docs/compatibility.md`, `docs/FINDINGS.md`,
`test/differential_hyperfine.py`, and all existing test files except the
extended `test/verify_documentation.py` are unchanged. `bin/hyperfart` remains
394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bench/scoreboard-linux-x86_64.json` remains 2,408,060 bytes sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` remains 760,214 bytes sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
`bench/performance-profile-debug-report-linux-x86_64.json` remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`. No
artifact refresh was run.

Post-merge CI verification on `main`: `gh run view 52481252201` reported
`conclusion: success` for merge commit
`6e11d6b223c307a708408079cb75c252bc2bba11` (118 s), and `gh run view
52481262593` reported `conclusion: success` for ledger commit
`6bb048ca5be0edfbe1f877fb305e0454c7607bab` (124 s).

Phase 5 first slice artifacts: `doc/hyperfart.1` is roff man-page source with
`.TH HYPERFART 1` and sections NAME, SYNOPSIS, DESCRIPTION, OPTIONS, EXIT
STATUS, ENVIRONMENT, EXAMPLES, and SEE ALSO. It documents all 27 public long
options from `--help`, the `-S` and `-N` shell aliases, direct and shell
execution, parameter scan and list, lifecycle commands, ignored failures,
automatic run selection, metrics and units, export formats, exit statuses
0/1/2, `HYPERFINE_ITERATION`, and `HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET`. It
omits hidden and removed options. The bash, zsh (`#compdef hyperfart`), and
fish completions cover all 27 public long options and 17 public short options
and omit hidden and removed options. `bash -n` and `zsh -n` passed; fish is not
installed on the host and the test prints
`skip: fish completion syntax (fish not installed)`.

`make install` defaults to `PREFIX=/usr/local` and empty `DESTDIR`, depends on
`build`, and installs `$(DESTDIR)$(PREFIX)/bin/hyperfart` mode 0755,
`$(DESTDIR)$(PREFIX)/share/man/man1/hyperfart.1` mode 0644,
`$(DESTDIR)$(PREFIX)/share/bash-completion/completions/hyperfart` mode 0644,
`$(DESTDIR)$(PREFIX)/share/zsh/site-functions/_hyperfart` mode 0644, and
`$(DESTDIR)$(PREFIX)/share/fish/vendor_completions.d/hyperfart.fish` mode 0644.
`test/test_install.sh` staged `make install DESTDIR="$stage" PREFIX=/usr` in a
temporary directory with trap cleanup and verified exit 0, all five paths and
modes, byte identity with the source files, installed `--version` output
`hyperfart 0.1.0`, installed `--help` exit 0 with usage, repeat-install
idempotence, and completion syntax markers; it exited 0 in 0.03 s (bound 1 s).
A separate staged invocation with `PREFIX=/opt/hyperfart` installed the same
five files and its binary reported `hyperfart 0.1.0`. `test/verify_documentation.py` adds the
`ok: man page and completions match --help: 27 long options, 17 short options,
8 man sections, 3 completions` summary while keeping the existing link, option
list, and differential summaries. `README.md` adds an Install section covering
`make install`, `PREFIX`, `DESTDIR`, install paths, and `man hyperfart` with a
link to `doc/hyperfart.1`.

Phase 5 remaining slices are F7 Unicode width (status unchanged and open), the
`hyperfart-plot`/statistics companion (including the Welch t-test mention),
and the help/error audit. Local gates after the documentation update:
`make clean && make build && make test` exited 0 in 69.29 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)` with no skip line, `pty progress rendering ok` and `ok: pty progress
rendering, phases, widths, and visibility`, the 318-probe differential marker
(231 match, 83 diverge, 4 unavailable, 0 nondeterministic), the install marker
and completion markers, and the extended documentation summary with 7 files,
89 links, 69 anchors; 27 help options, 30 documented options, 3 documented
exceptions. `python3 test/test_probe_definitions.py` and `git diff --check`
exited 0. Expected CI time change is about 0-2 s from the 117-121 s baseline
because the new checks are local file and syntax operations and no workflow or
job file changed.

## Increment 10 record: hyperfart-plot JSON reader, Welch statistics, and terminal summary

This increment runs on branch `increment-10-plot-reader` from `main` at
`183b54a7e5d29b5403a545eaa55b3d9dd6f40713`. Changed files: new
`src/plot_json.f90`, new `src/plot_stats.f90`, new
`src/hyperfart_plot.f90`, new `test/test_plot.f90`, new
`test/test_hyperfart_plot.py`, `Makefile` (separate plot build directories
`build/plot` and `build-test/plot`, plot build and test targets, plot install
entry, and the new plot test invocations), `test/test_install.sh` (six
installed files including `bin/hyperfart-plot`), `README.md`,
`docs/usage.md` (new `## hyperfart-plot` section), and `docs/measurement.md`.
No existing `src/` file, `bench/` artifact, `doc/` file, `.github/` file,
`STATE.md`, `docs/FINDINGS.md`, `docs/output.md`, `docs/compatibility.md`, or
existing test file other than the extended `test/test_install.sh` changed.
`LIB_SRCS`, `APP_OBJS`, and the hyperfart link command are unchanged.
`bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 64,536 bytes sha256
`0982c075bed3be1450acbdc601dad8bc4e75ac30af381b42134d58b4573833ed`. It uses
no external runtime tool and runs under `env -i PATH=/nonexistent`. The JSON
reader accepts full JSON syntax for objects, arrays, strings, numbers, booleans,
and null, including `\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r`, `\t`, and
`\uXXXX` with surrogate pairs encoded as UTF-8, raw non-ASCII bytes, strict
number grammar, and finite binary64 values. It ignores unknown fields and reads
both hyperfine 2.0 files with `hyperfine_version` and hyperfart schema-2 files
with `hyperfart_version`. It rejects malformed syntax, trailing data, leading
zeros, overflowing non-finite numbers, unescaped control characters, invalid
escapes, unpaired surrogates, nesting deeper than 64 containers including the
top-level object, schema versions other than numeric 2, missing required
fields, empty results or measurements, missing metrics, and non-numeric metric
values with exit 1 and an `Error:` diagnostic.

Statistics reuse `statistics_mod` and `outliers_mod`. Welch two-sample tests use
Welch-Satterthwaite degrees of freedom and a two-sided p-value from a
regularized incomplete beta continued fraction bounded at 400 iterations with
the Fortran `log_gamma` intrinsic. The reader and statistics unit test covers
analytic df=1 and df=2 cases within 1e-9 relative, reference cases at df=4, 7,
10, 20, and 30 within 1e-4 absolute, symmetry, p(0)=1, large-|t| behavior, and
N/A cases for n<2 or zero denominator. Output fields are `File`, `Schema`,
`Version`, `Metric`, `Command N`, `Count`, `Mean`, `StdDev`, `Median`, `Min`,
`Max`, `Ci95Lower`, `Ci95Upper`, `Outliers`, and for later commands `WelchT`,
`WelchDf`, `WelchP`, and `CohensD`, with `N/A` where unavailable. Each file has
its own section and commands are never compared across files.

Local gates after the documentation update: `make clean && make build && make
test` exited 0 in 67.15 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)` with no skip
line, the PTY progress markers, the 318-probe differential marker (231 match,
83 diverge, 4 unavailable, 0 nondeterministic), `passed: install target checks`
with six installed files and the extended plot checks, and the new plot test
markers. The Fortran plot unit test took 0.00 s and the Python CLI test took
0.03 s, 0.03 s combined against the 2 s bound. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.04 s with 7 files,
92 links, 72 anchors; 27 help options, 30 documented options, 3 documented
exceptions; and the unchanged man/completion and 318-probe summaries. `python3
test/test_probe_definitions.py` exited 0 in 0.03 s and `git diff --check`
exited 0. The measured gate total is 67.15 s versus 69.29 s recorded in increment
9, a -2.14 s difference within run-to-run variation; added test time is 0.03 s,
so expected CI time change is within the stated +2-5 s window and dominated by
compiling the plot sources and tests with no workflow or job change.

Documentation records the companion usage, options, JSON scope and limits,
output fields, Welch semantics, exit statuses, no-external-runtime-dependency
property, and install path. Deferred phase 5 work remains SVG and HTML plots,
terminal histograms, whisker/progression/parametrized plots, the gnuplot-over-CSV
fallback decision, and F7 Unicode width parity; F7 and `docs/FINDINGS.md` are
unchanged.

## Increment 11 record: hyperfart-plot terminal and SVG histograms

This increment runs on branch `increment-11-plot-histogram` from `main` at
`dd052052a9dc7e62269deed8d07afc7e977839e5`. Changed files: new
`src/plot_render.f90`, `src/hyperfart_plot.f90` (new options and SVG output),
`test/test_plot.f90` (binning, terminal, XML escaping, and SVG unit tests),
`test/test_hyperfart_plot.py` (histogram and SVG integration tests), `Makefile`
(`plot_render.o` rules and links for the plot binary and `test_plot`),
`README.md`, `docs/usage.md`, `docs/hyperfine-parity-plan.md`, and
`docs/measurement.md`. No existing hyperfart `src/` file, `src/plot_json.f90`,
`src/plot_stats.f90`, `bench/` artifact, `doc/` file, `.github/` file,
`STATE.md`, `docs/FINDINGS.md`, `docs/output.md`, `docs/compatibility.md`,
`test/differential_hyperfine.py`, or existing test file other than the extended
plot tests changed. `LIB_SRCS`, `APP_OBJS`, the hyperfart link line, `install`,
and existing test commands are unchanged. `bin/hyperfart` remains 394,320 bytes
sha256 `ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 89,240 bytes sha256
`cdea418442fa79b5872ad3bf57a17c8e0e3ad931aa0f9dd2141045a37be8e339`. It adds
deterministic histogram binning for 1..100 bins (default 10), ASCII-only
terminal histograms with 40-character maximum bars, and a self-contained SVG
histogram with escaped command and metric text. It uses only the Fortran runtime
and libc and runs under `env -i PATH=/nonexistent`. Default summary output and
existing exit behavior are unchanged when no new option is given. Deferred
phase 5 work remains whisker, progression, parametrized, and
benchmark-comparison plots, HTML output, any gnuplot-over-CSV fallback
decision, and F7 Unicode width parity; no gnuplot fallback is introduced. F7 and
`docs/FINDINGS.md` are unchanged.

Local gates after the documentation update: `make clean && make build && make
test` exited 0 in 68.92 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11 cases)` with no skip
line, the PTY progress markers, the 318-probe differential marker (231 match,
83 diverge, 4 unavailable, 0 nondeterministic), `passed: install target checks`
with six installed files, `passed: plot json, statistics, welch, and render
tests`, and `passed: hyperfart-plot cli tests`. `test/test_install.sh
./bin/hyperfart`, `python3 test/verify_documentation.py ./bin/hyperfart`,
`python3 test/test_probe_definitions.py`, and `git diff --check` exited 0.
Expected CI time change is about +1-2 s from the 110-129 s baseline because the
new plot source and tests are small and no workflow or job file changed.

## Increment 12 record: progression charts and SVG output hardening

This increment runs on branch `increment-12-plot-progression` from `main` at
`ddbb2a2f07d45b4c21d437611fab8a5d27e52dc3`. Changed files:
`src/hyperfart_plot.f90`, `src/plot_render.f90`, `src/plot_stats.f90`,
`test/test_plot.f90`, `test/test_hyperfart_plot.py`, `README.md`,
`docs/usage.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
No new source file was added and `Makefile`, all non-plot `src/` files,
`src/plot_json.f90`, `bench/` artifacts, `doc/` files, `.github/`, `STATE.md`,
`docs/FINDINGS.md`, `docs/output.md`, `docs/compatibility.md`, and non-plot
test files are unchanged. `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 109,848 bytes sha256
`09442d1756088b58be86f44d42e89b7dd2c8132dfc71555b444b5581395960e0`. It adds
deterministic ASCII progression charts with an optional moving-average curve,
self-contained SVG progression charts, validation and interaction handling for
`--progression`, `--moving-average-width`, and `--no-moving-average`, rejection
of `--svg -` and `--svg=-`, and U+FFFD replacement of XML-disallowed ASCII
control bytes in both SVG chart types. Moving-average values use the
edge-padded formula matching hyperfine 2.0.0 `scripts/plot_progression.py`;
default widths are `max(1, N / 5)`. The plot binary remains Fortran/libc-only
and runs under `env -i PATH=/nonexistent`. Default summary, histogram, and
histogram-SVG output remain byte-identical to the pre-change binary on the same
fixtures. Deferred phase 5 plotting work remains whisker, parametrized, and
benchmark-comparison plots, HTML output, any gnuplot-over-CSV fallback
decision, and F7 Unicode width parity; no gnuplot fallback is introduced, raw
non-ASCII bytes remain preserved without UTF-8 validation, and `docs/FINDINGS.md`
is unchanged.

Local gates: `make clean && make build && make test` exited 0 in 69.68 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY progress markers, the 318-probe differential marker (231
match, 83 diverge, 4 unavailable, 0 nondeterministic), `passed: install target
checks`, `passed: plot json, statistics, welch, and render tests`, and
`passed: hyperfart-plot cli tests`. The Fortran plot unit test took 0.00 s and
the Python CLI test took 0.06 s. `test/test_install.sh ./bin/hyperfart`,
`python3 test/verify_documentation.py ./bin/hyperfart`, `python3
test/test_probe_definitions.py`, and `git diff --check` exited 0. Expected CI
time change is about +1-2 s from compiling the extended plot modules and tests,
with no workflow or job file changes.

## Increment 13 record: box-and-whisker charts

This increment runs on branch `increment-13-plot-whisker` from `main` at
`b8c7062cea1f67eaeb3b032a5b531452b6c41428`. Changed files:
`src/plot_stats.f90`, `src/plot_render.f90`, `src/hyperfart_plot.f90`,
`test/test_plot.f90`, `test/test_hyperfart_plot.py`, `README.md`,
`docs/usage.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
No new source file was added and `Makefile`, all non-plot `src/` files,
`src/plot_json.f90`, `bench/` artifacts, `doc/` files, `.github/`, `STATE.md`,
`docs/FINDINGS.md`, `docs/output.md`, `docs/compatibility.md`, and non-plot
test files are unchanged. `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 146,840 bytes sha256
`6971f8679a8c0830567a14532a6caa2d6a580712ae0df45e9264e00c8dd1c196`. It adds
the `--whisker` option, terminal box-and-whisker charts, a self-contained SVG
whisker chart with one shared global value scale, Hyndman-Fan type 7 quartiles
and 1.5 IQR fences matching the NumPy and matplotlib convention used by
hyperfine 2.0.0 `scripts/plot_whisker.py`, and the documented chart ordering,
SVG selection, and `--bins` interactions. Terminal output is ASCII-only with
lines at most 80 columns and pinned markers and precedence; SVG output reuses
the existing XML escaper and control-byte replacement and contains no scripts,
external links, images, CSS imports, or fonts. The plot binary remains
Fortran/libc-only and runs under `env -i PATH=/nonexistent`. Default summary,
histogram, progression, and existing SVG output remain byte-identical to the
pre-change binary on the same fixtures. Deferred phase 5 plotting work remains
parametrized and benchmark-comparison plots, HTML output, any gnuplot-over-CSV
fallback decision, and F7 Unicode width parity; no gnuplot fallback is
introduced, raw non-ASCII bytes remain preserved without UTF-8 validation, the
reference sort, label, and title script options are not implemented, and
`docs/FINDINGS.md` is unchanged.

Local gates: `make clean && make build && make test` exited 0 in 75.44 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY progress markers, the 318-probe differential marker (231
match, 83 diverge, 4 unavailable, 0 nondeterministic), `passed: install target
checks`, `passed: plot json, statistics, welch, and render tests`, and
`passed: hyperfart-plot cli tests`. The Fortran plot unit test took 0.00 s and
the Python CLI test took 0.09 s. `test/test_install.sh ./bin/hyperfart`,
`python3 test/verify_documentation.py ./bin/hyperfart`, `python3
test/test_probe_definitions.py`, and `git diff --check` exited 0. Expected CI
time change is about +1-2 s from compiling the extended plot modules and tests,
with no workflow or job file changes.

## Increment 14 record: benchmark-comparison chart and Makefile prerequisite fix

This increment runs on branch `increment-14-plot-comparison` from `main` at
`1cef809ff01436649c9c3f706d8ee5a7fc775733`. Changed files: `Makefile` (the
two-line plot prerequisite fix adding the corresponding `plot_stats.o` to both
`plot_render.o` rules), `src/plot_stats.f90`, `src/plot_render.f90`,
`src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No new source file
was added and all non-plot `src/` files, `src/plot_json.f90`, `bench/`
artifacts, `doc/` files, `.github/`, `STATE.md`, `docs/FINDINGS.md`,
`docs/output.md`, `docs/compatibility.md`, and non-plot test files are
unchanged. `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 171,544 bytes sha256
`e82d4f0a361f6c75d2f3c1e7255b704c555d52ded839a8c3a8bfd2a37e9df837`. It adds
the `--comparison` option, deterministic ASCII terminal comparison charts with
global-maximum 40-column bar scaling, and a self-contained SVG comparison chart
with one shared value scale across commands and files. Comparison validates that
all input files resolve to the same selected metric and contain the same
commands in the same order before any SVG write or stdout, rejects repeat and
invalid option combinations with exit 2, and keeps existing file, JSON, schema,
metric, and value errors at exit 1. The two-line Makefile prerequisite fix makes
`make clean && make -j8 build` exit 0. Default summary, histogram, progression,
whisker, and existing SVG outputs remain byte-identical to the pre-change
binary on the same fixture, and repeated comparison and comparison SVG runs
produce byte-identical stdout and SVG bytes. The plot binary remains
Fortran/libc-only and runs under `env -i PATH=/nonexistent`; SVG output reuses
`xml_escape` with C0 replacement and contains no scripts, external links,
images, CSS imports, or fonts. Deferred phase 5 plotting work remains
parametrized plots, HTML output, any gnuplot-over-CSV fallback decision, and F7
Unicode width parity; no gnuplot fallback is introduced, raw non-ASCII command
and path bytes remain preserved without UTF-8 validation, the reference
`--benchmark-names`, `--title`, and `-o` script options are not implemented,
and `docs/FINDINGS.md` is unchanged.

Local gates: `make clean && make build && make test` exited 0 in 70 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY progress markers, the 318-probe differential marker (231
match, 83 diverge, 4 unavailable, 0 nondeterministic), `passed: install target
checks`, `passed: plot json, statistics, welch, and render tests`, and
`passed: hyperfart-plot cli tests`. The Fortran plot unit test took 2 ms and the
Python CLI test took 107 ms. `test/test_install.sh ./bin/hyperfart` exited 0 in
36 ms; `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 43 ms
with 7 files, 92 links, 72 anchors, 27 help options, 30 documented options, and
3 documented exceptions; `python3 test/test_probe_definitions.py` exited 0 in
35 ms; `git diff --check` exited 0. `make clean && make -j8 build` exited 0 in
2 s after the two-line prerequisite fix. Expected CI time change is about +1-2
s from compiling the extended plot modules and tests and the prerequisite fix,
with no workflow or job file changes.

## Increment 15 record: parametrized errorbar chart

This increment runs on branch `increment-15-plot-parametrized` from `main` at
`72dc6c2295314d542b4f253060c2a76b530db227`. Changed files:
`src/plot_json.f90` (optional trailing `require_parameters` argument on
`parse_export_json`, parameter presence, name, value, and validity fields on
`plot_result_t`, and strict finite-decimal parameter extraction when required),
`src/plot_stats.f90` (parametrized data types and shared terminal and SVG scale
mapping helpers), `src/plot_render.f90` (deterministic ASCII terminal
parametrized renderer and self-contained SVG parametrized renderer with shared
scales, cap half-width, and XML escaping), `src/hyperfart_plot.f90`
(`--parametrized` option, selector and `--bins` and input-file count
interactions, parameter and metric validation before SVG write or stdout, and
`--comparison` then `--parametrized` output ordering), `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No new source file
was added and `Makefile`, all non-plot `src/` files, `bench/` artifacts,
`doc/` files, `.github/`, `STATE.md`, `docs/FINDINGS.md`, `docs/output.md`,
`docs/compatibility.md`, and non-plot test files are unchanged. `bin/hyperfart`
remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
bench/scoreboard-linux-x86_64.json remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
bench/accuracy-linux-x86_64.json remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
bench/differential-linux-x86_64.json remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
bench/performance-profile-debug-report-linux-x86_64.json remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

`bin/hyperfart-plot` is 208,600 bytes sha256
`bdafaaf055dd6c64138dbee66a5fd698312fee688da5c0e94941001a0ce0bb40`. It adds
the `--parametrized` option, deterministic ASCII terminal parametrized errorbar
rows with one shared vertical scale, and a self-contained SVG parametrized
errorbar chart with one shared parameter and value scale across one or more
input files, modeled on hyperfine 2.0.0 `scripts/plot_parametrized.py`. The
optional `parameters` JSON extraction is active only when `--parametrized` is
given; every other mode ignores `parameters` exactly as before. The terminal
plot uses columns `min(31, max(0, floor((v - y_min) / (y_max - y_min) * 31)))`
with `-` over the standard-deviation span and `*` at the mean overriding on
collision. The SVG chart uses panel height 220, top 50, plot area x 40 to 760,
baseline `top + 170`, shared x and y mappings, cap half-width 5 clamped to
`[40, 760]`, and fixed palette `#ffffff`, `#4c72b0`, `#333333`, and `#000000`.
On the `a.json` and `b.json` fixture (`p=1 mean=10 stddev=1`, `p=2 mean=20
stddev=2`, `p=2 mean=30 stddev=3`, `p=4 mean=40 stddev=4`), shared bounds are
`x_min=1`, `x_max=4`, `y_min=9`, and `y_max=44`; SVG height is 510 with
baselines 220 and 440, point coordinates `(40, 218)`, `(280, 189)`, `(280,
380)`, and `(760, 352)`, and errorbars `(40, 220)-(40, 215)`,
`(280, 195)-(280, 183)`, `(280, 389)-(280, 372)`, and `(760, 363)-(760, 340)`.
A per-file scale would place `p=2` at x=760 in the first file and x=40 in the
second file, and the first file's second mean at y=136 instead of 189. A
one-sample result `p=5 mean=7 stddev=0` gives height 290, midpoint x=400, y=170,
a zero-height errorbar `(400, 170)-(400, 170)`, caps from x=395 to 405 at
y=170, and circle `(400, 170)`. Default summary, histogram, progression,
whisker, comparison, histogram SVG, progression SVG, whisker SVG, and comparison
SVG outputs remain byte-identical to the pre-change binary on the same fixtures;
files with malformed or multiple `parameters` still summarize identically
without `--parametrized`. Repeated parametrized terminal and SVG runs and
`env -i PATH=/nonexistent` and locale runs produce byte-identical output. All 14
parameter and metric validation cases exit 1 with `Error:`, empty stdout, and no
SVG file, and all 13 parametrized option-misuse cases exit 2 with lowercase
`error:`, usage, empty stdout, and no output file. The plot binary remains
Fortran/libc-only, and SVG output reuses `xml_escape` with C0 replacement and
contains no scripts, external links, images, CSS imports, or fonts.

Local gates: `make clean && make build && make test` exited 0 in 71.43 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY progress markers, the 318-probe differential marker (231
match, 83 diverge, 4 unavailable, 0 nondeterministic), `passed: install target
checks`, `passed: plot json, statistics, welch, and render tests`, and
`passed: hyperfart-plot cli tests`. The Fortran plot unit test took 0.00 s and
the Python CLI test took 0.14 s. `test/test_install.sh ./bin/hyperfart` exited 0
in 0.03 s; `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in
0.04 s with 7 files, 94 links, 74 anchors, 27 help options, 30 documented
options, and 3 documented exceptions; `python3 test/test_probe_definitions.py`
exited 0 in 0.03 s; `git diff --check` exited 0. Expected CI time change is
about +1-2 s from compiling the extended plot reader, plot modules, and tests,
with no workflow or job file changes; recent CI runs were 104-153 s and
post-merge PR #56 runs were 149 s and 150 s. Deferred work remains HTML output,
any gnuplot-over-CSV fallback decision, and F7 Unicode width parity; raw
non-ASCII command and path bytes remain preserved without UTF-8 validation, the
plot binary remains Fortran/libc-only, hyperfart JSON exports without
`parameters` are rejected in `--parametrized` mode, the reference `--log-x`,
`--log-y`, `--titles`, and deprecated `--parameter-name` script options are not
implemented, and `docs/FINDINGS.md` is unchanged.

## Increment 16 record: phase 6 runtime dependency gates

This increment runs on branch `increment-16-runtime-dependency-gates` from
`main` at `7cc6ac1d3af5c13ef408b2c242fd496ea14a37dd`. Changed files:
`test/test_runtime_dependencies.py` (new R1 gate script),
`test/test_python_imports.py` (new R2 gate script), `Makefile` (two added
recipe lines in the `test` target), `README.md` (one sentence in the build and
test section), `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No
product source, binary, benchmark artifact, existing test file, workflow or
job file, `doc/` file, `STATE.md`, `docs/FINDINGS.md`, `docs/compatibility.md`,
or `docs/output.md` changed. The `Makefile` diff is the two added recipe lines
`python3 test/test_runtime_dependencies.py ./$(BIN_DIR)/hyperfart
./$(BIN_DIR)/hyperfart-plot` and `python3 test/test_python_imports.py`.

The R1 gate accepts optional binary paths defaulting to `./bin/hyperfart` and
`./bin/hyperfart-plot`. It walks `src/` and requires every file to have
extension `.f90`, `.c`, `.h`, or `.inc`; checks that each binary exists, is a
regular file, and begins with the ELF magic bytes `\x7fELF`; runs `ldd` with a
10 s timeout and rejects a nonzero exit, `not a dynamic executable`, `not
found`, or a dependency basename outside `linux-vdso.so.1`, `libc.so.6`,
`libm.so.6`, `libgcc_s.so.*`, `libgfortran.so.*`, `libquadmath.so.*`, and
`ld-linux-*.so.*`; and runs each binary with environment `{"PATH":
"/nonexistent"}` and `--version` with a 10 s timeout, requiring exit 0, exact
stdout `hyperfart 0.1.0\n` or `hyperfart-plot 0.1.0\n` for the executable
basename, and empty stderr. The R1 gate checks product source extensions, ELF
format, linked shared libraries, and empty-environment startup; it does not
prove the absence of `dlopen` or statically linked third-party code.

The R2 gate accepts optional file or directory paths defaulting to `test/` and
`bench/`, discovers `.py` files in sorted order, parses each with `ast.parse`,
and classifies every `import` and `from ... import` top-level module name as
standard library, repository-local, or disallowed. It rejects syntax errors
and relative imports, requires Python 3.10 or newer with
`sys.stdlib_module_names`, and allows repository-local module stems found under
`test/` and `bench/` for future R3 bench-helper consolidation. The current tree
scan covers 17 Python files and 201 imports, all standard library; the gate
scans its own file and `test/test_runtime_dependencies.py`.

Positive gate evidence: `python3 test/test_runtime_dependencies.py
./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 0.02 s and printed `passed:
runtime dependency gate (2 binaries, 23 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1)`; `python3 test/test_python_imports.py` exited 0 in 0.12 s and
printed `passed: python standard-library import gate (17 files, 201 imports:
201 stdlib, 0 local)`. `ldd bin/hyperfart` and `ldd bin/hyperfart-plot` listed
only `linux-vdso.so.1`, `libgfortran.so.5`, `libm.so.6`, `libgcc_s.so.1`,
`libc.so.6`, and `/usr/lib64/ld-linux-x86-64.so.2`; `env -i
PATH=/nonexistent ./bin/hyperfart --version` printed `hyperfart 0.1.0` and
`env -i PATH=/nonexistent ./bin/hyperfart-plot --version` printed
`hyperfart-plot 0.1.0`, both exit 0. Negative evidence: `python3
test/test_runtime_dependencies.py /tmp/inc16-check/not_elf` exited 1 with
`FAIL: binary is not an ELF executable: /tmp/inc16-check/not_elf (starts with
b'not ')`; a temporary script copy under `/tmp/inc16-check/copy/test` with
`/tmp/inc16-check/copy/src/helper.py` exited 1 with `FAIL: product source
src/helper.py has disallowed extension '.py'`; `python3
test/test_python_imports.py /tmp/inc16-check/third_party.py` exited 1 with
`FAIL: /tmp/inc16-check/third_party.py:1: disallowed module import 'numpy' (not
standard library or repository-local)`; a temporary file importing `json` and
`__future__` exited 0 with `passed: python standard-library import gate (1
files, 2 imports: 2 stdlib, 0 local)`; a temporary file importing the
repository-local stem `test_iteration` exited 0 with `passed: python
standard-library import gate (1 files, 1 imports: 0 stdlib, 1 local)`; and a
temporary file importing `not_a_local_module` exited 1 with `FAIL:
/tmp/inc16-check/local_bad.py:1: disallowed module import 'not_a_local_module'
(not standard library or repository-local)`.

Baseline preservation: `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bin/hyperfart-plot` remains 208,600 bytes sha256
`bdafaaf055dd6c64138dbee66a5fd698312fee688da5c0e94941001a0ce0bb40`;
`bench/scoreboard-linux-x86_64.json` remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
`bench/performance-profile-debug-report-linux-x86_64.json` remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

Local gates: `make clean && make build && make test` exited 0 in 70.47 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY markers `ok: pty compact and wide layouts and style color
selection` and `ok: pty progress rendering, phases, widths, and visibility`,
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`, `passed: install target checks`, `passed:
plot json, statistics, welch, and render tests`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 23 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, and `passed: python
standard-library import gate (17 files, 201 imports: 201 stdlib, 0 local)`.
`sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s and printed
`passed: install target checks`; `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 94 links, 74 anchors, 27 help
options, 30 documented options, 3 documented exceptions, 27 long options, 17
short options, 8 man sections, 3 completions, and the 318-probe differential
line; `python3 test/test_probe_definitions.py` exited 0 in 0.04 s and printed
`ok: automatic-unit report probes use stable sleep workloads`; `git diff
--check` exited 0. Expected CI time change is about +0.5-1 s from the two short
Python scans, with no workflow or job file changes; recent CI runs were
104-154 s and post-merge PR #57 runs were 154 s and 131 s. `docs/FINDINGS.md`
is unchanged.

## Increment 17 record: phase 6 R4/R5 audit and disposition, R3 deferral, phase 7 consistency

This increment runs on branch `increment-17-phase6-audit-docs` from `main` at
`a1775f057c6ee7a4781cd71ef1c9209b888dc634`. Changed files: `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, bench, gate, workflow, `Makefile`, `doc/`, `bin/`, or `build/` file
changed, and no staged or untracked file exists outside the three documentation
paths. No Python test script, `Makefile` recipe, or bench file changed in this
increment.

R4: the eight Python scripts invoked by `make test` stay in Python with the
orchestration basis recorded in the increment 17 table in
`docs/measurement.md`: subprocess and environment control, JSONL event
comparison, JSON and CSV and markup parsing, regex and XML parsing, `ldd` and
ELF inspection, AST scanning, Markdown and roff and JSON document parsing, and
Python probe object inspection. `test_iteration.py` and `test_streams.py` were
assessed against POSIX shell and Fortran ports; both keep Python because a
shell port needs a JSON parser for event records and a Fortran port needs
process, stdio, environment, JSON, and temporary-directory machinery, while
both would lose byte-exact assertions or depend on an external tool.
`test/differential_hyperfine.py` stays Python for PTY, JSON, and subprocess
orchestration, and `test/rss_reference.py` stays a Python helper used by
`test/cli_tests.sh`.

R5: every bench script and helper remains in place; no bench file moved,
renamed, or edited, and all `bench/*.json` artifacts are untouched. The active
measurement drivers are `accuracy-linux-x86_64.py`, `baseline-linux-x86_64.py`,
and `scoreboard-linux-x86_64.py`; the historical one-shots kept as provenance
are `adopted-build-linux-x86_64.py`, `build-variants-linux-x86_64.py`,
`shell-cpu-separation-linux-x86_64.py`, `tool-overhead-linux-x86_64.py`, and
the six shell scripts `control-sleep.sh`, `scoreboard.sh`,
`shell-validation.sh`, `sleep005-check.sh`, `sleep010-check.sh`, and
`wait4-cost-check.sh`; `accuracy_helpers.c` and `ref_timer.c` stay helpers.
Historical measurement records reference the existing bench paths.

R3: F19 records bench-helper duplication and consolidation deferral with owner
`implementation`, pointer to the seven bench scripts and the increment 17
record, trigger `next bench-maintenance or dev-tooling increment`, status `Open;
deferred with recorded plan`, and the closure criterion recorded in
`docs/FINDINGS.md`. The scan finds 40 duplicated top-level function and class
definitions with 156 definition occurrences across the seven bench scripts
(16,513 lines), plus repeated constant assignments; the grouped names and
bounded `bench/bench_common.py` plan are in the increment 17 section of
`docs/measurement.md`. The plan moves provenance, host, locale, environment,
and filesystem metadata helpers first, then process execution and summarization
helpers, keeps `main` and `parse_args` local, and verifies syntax, the R2 local
module allowance, `--help` output, and read-only artifact schema and provenance
comparison without modifying any committed `bench/*.json` artifact.

Findings register: F19 was added, the F10 pointer was updated from PR #49 to
PR #58 after a read-only `STATE.md` check, and the scope notes now list open
findings `F4, F5, F7, F10, F15, F16, F17, F19` while keeping F3 deferred and
F1, F2, F6, F8, F9, F11, F12, F13, F14, and F18 closed. No other finding status
changed. Phase 7 consistency checked `README.md`, `docs/usage.md`,
`docs/output.md`, `docs/compatibility.md`, `docs/measurement.md`, this plan,
`docs/FINDINGS.md`, `STATE.md` read-only, and `Makefile` against the tree:
binary names, sizes, and hashes match; the plot feature list and deferred list
match; the R1 and R2 gates are listed and invoked; findings statuses match;
`STATE.md` records the merged increments table through PR #58 and merge
`66a0984fd100045203f7bc248562aef0c30ee0d8` with `Decisions: None` and
`Open findings: None`; and post-merge PR #58 CI runs took 149 s and 116 s.
No discrepancy required editing a file outside the three allowed documentation
paths.

Baseline preservation: `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bin/hyperfart-plot` remains 208,600 bytes sha256
`bdafaaf055dd6c64138dbee66a5fd698312fee688da5c0e94941001a0ce0bb40`;
`bench/scoreboard-linux-x86_64.json` remains sha256
`3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800`;
`bench/accuracy-linux-x86_64.json` remains sha256
`f2b14fdb6098299b3be770f0dc7086c383720f6c6303b56806733ee60d982d76`;
`bench/differential-linux-x86_64.json` remains sha256
`8ce1eab45bfd20a2a2e5c982f6e724cc6694afb1dd11bee7dc3acf926a8c836c`; and
`bench/performance-profile-debug-report-linux-x86_64.json` remains sha256
`6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`.

Local gates: `make clean && make build && make test` exited 0 in 71 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak
audit (11 cases)`, the PTY markers, `ok: differential report consistency: 318
probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic)`, `passed:
install target checks`, `passed: plot json, statistics, welch, and render tests`,
`passed: hyperfart-plot cli tests`, `passed: runtime dependency gate (2
binaries, 23 product source files)`, and `passed: python standard-library
import gate (17 files, 201 imports: 201 stdlib, 0 local)`. `sh
test/test_install.sh ./bin/hyperfart`, `python3 test/verify_documentation.py
./bin/hyperfart`, `python3 test/test_probe_definitions.py`, and `git diff
--check` exited 0. Expected CI time change is about 0 s because the change is
documentation only; post-merge PR #58 runs were 149 s and 116 s.

## Increment 18 record: hyperfart-plot self-contained HTML output

This increment runs on branch `increment-18-plot-html` from `main` at
`9e80637ef8ad3bdceefbcca5dca49158858c72a1`. Changed files:
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No new source file
was added; `Makefile`, non-plot `src/` files, bench artifacts, `doc/` files,
`.github/`, `STATE.md`, `docs/FINDINGS.md`, `docs/output.md`,
`docs/compatibility.md`, and non-plot test files are unchanged. The increment
adds `--html FILE` and `--html=FILE` to `hyperfart-plot`, reusing the existing
five chart renderers and validation rules to write a deterministic,
self-contained HTML5 document with the selected chart's SVG inline after
removing only the leading SVG XML declaration and newline. No new runtime
dependency was added and the plot binary remains Fortran/libc-only.

`bin/hyperfart-plot` is 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`.
`bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`; the four
bench artifacts remain byte-identical with sha256 `3bdaf18d...`,
`f2b14fdb...`, `8ce1eab4...`, and `6e680165...`.

HTML evidence: `test/test_plot.f90` checks the exact wrapper lines, doctype,
final newline, declaration removal, unchanged inline SVG bytes, title escaping
including `& < > " '` and C0 replacement, declaration-free input, and
determinism. `test/test_hyperfart_plot.py` runs all five chart types with both
`--svg` and `--html`; each HTML file has the fixed head and body structure, no
XML declaration, one inline SVG that parses with ElementTree and matches the
`--svg` bytes after declaration removal, one `http` occurrence for the SVG
`xmlns`, no script, link, image, iframe, CSS import, `url(`, `font-family`, or
other forbidden reference, and terminal stdout equal to the `--svg` run.
Repeated `--html` runs and `env -i PATH=/nonexistent` runs are byte-identical.
The HTML error matrix covers duplicate, missing, empty, `--html -`, `--html=-`,
combined `--svg` and `--html`, selector conflicts, `--bins` with progression,
whisker, comparison, or parametrized HTML, zero and multiple input files, zero
input files for comparison and parametrized HTML, unwritable paths, missing
input, and parametrized validation failure, with exit 2 for usage errors and
exit 1 with `Error:` for runtime errors and no partial stdout or file.

Baseline preservation: the pre-change `bin/hyperfart-plot` (208,600 bytes sha256
`bdafaaf0...`) and the new binary produced byte-identical default summary,
`--histogram`, `--progression`, `--whisker`, `--comparison`, `--parametrized`,
and existing SVG stdout and files on the same fixtures (`diff -r` exited 0).
`--html -` and `--html=-` exited 2 with empty stdout and created no `-` file.

Local gates: `make clean && make build && make test` exited 0 in 72 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: leak audit (11
cases)`, the PTY markers, `passed: install target checks`, `passed: plot json,
statistics, welch, and render tests`, `passed: hyperfart-plot cli tests`,
`passed: runtime dependency gate (2 binaries, 23 product source files)`,
`passed: python standard-library import gate (17 files, 201 imports: 201
stdlib, 0 local)`, and `ok: differential report consistency: 318 probes (231
match, 83 diverge, 4 unavailable, 0 nondeterministic)`. `sh
test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.04 s with 7 files,
96 links, and 76 anchors; `python3 test/test_probe_definitions.py` exited 0 in
0.04 s; `git diff --check` exited 0. Expected CI time change is about +1-2 s
from compiling the extended plot modules and tests, with no workflow or job
changes; recent CI runs were 107-154 s and the post-merge PR #59 merge run was
140 s. Findings register changes: none. Deferred work remains any
gnuplot-over-CSV fallback decision and F7 Unicode width parity; HTML output is
implemented, raw non-ASCII bytes remain preserved without UTF-8 validation, the
plot binary remains Fortran/libc-only, and the reference `--log-x`, `--log-y`,
`--titles`, and deprecated `--parameter-name` script options are not
implemented.

## Increment 19 record: F7 Unicode display-width core and range tables

This increment runs on branch `increment-19-f7-width-core` from `main` at
`d01c32b1e3f8fd967b7b093d77f8d9039b87d040`. Changed files:
`src/display_width.f90` (new `display_width_mod` with pure
`unicode_display_width`), `src/display_width_tables.inc` (new generated
Unicode 16 range tables), `test/test_progress.f90` (new
`test_unicode_display_width` subroutine with 26 unit checks; existing tests and
comments unchanged), `Makefile` (test-only `$(TEST_BUILD_DIR)/display_width.o`
rule and `$(BIN_DIR)/test_progress` prerequisite and link addition),
`docs/FINDINGS.md` (F7 pointer and evidence update), `docs/measurement.md`,
and `docs/hyperfine-parity-plan.md`. `src/progress.f90`, all other `src/`
files, product binaries, existing test assertions, all other docs, and bench
artifacts are unchanged. The module is not linked into `bin/hyperfart` or
`bin/hyperfart-plot`; `progress_display_width` still strips ANSI escapes and
counts each non-escape scalar as one column, so the documented F7 compatibility
exception remains and F7 stays Open.

Module behavior: `unicode_display_width` decodes valid UTF-8 greedily, counts
each invalid or truncated byte as one column and advances one byte, and applies
width precedence for printable ASCII, C0 and C1 controls, explicit U+2D7F,
U+115F, U+17A4, and U+17D8, zero-width Mn/Me/Cf and Hangul V/T and prepended
mark ranges, East Asian W/F width 2, and wide emoji ZWJ clusters where joined
wide emoji add 0 and intervening zero-width marks preserve the pending join.
The module header lists unported sequence rules (CRLF, VS16 and emoji
presentation, keycaps, modifiers, punctuation variation selectors, script
ligatures, and unassigned-property edge cases) as part of the F7 integration
decision. The module uses only Fortran intrinsics and the included table and
adds no runtime dependency.

Tables: generated from Python 3.14 `unicodedata.unidata_version` 16.0.0 with
the standard library only; the file has 122 East Asian W/F ranges and 368
Mn/Me/Cf ranges, 134 lines, 8,015 bytes, and sha256
`433a3cfc455ac68148a795070cefc7131eba37b4c5b2a38253da11991f8025c2`.
Generator command (run from the repository root; `cmp` exits 0 when rerun to a
temporary file):

```sh
python3 - > /tmp/display_width_tables.inc <<'PY'
import unicodedata

def collect(predicate):
    ranges = []
    start = None
    previous = None
    for code in range(0x110000):
        if predicate(code):
            if start is None:
                start = code
            elif code != previous + 1:
                ranges.append((start, previous))
                start = code
            previous = code
    if start is not None:
        ranges.append((start, previous))
    return ranges

def emit_array(target, values):
    lines = [f"  integer, parameter :: {target} = [ &"]
    width = 8
    for index in range(0, len(values), width):
        chunk = values[index:index + width]
        body = ", ".join(str(value) for value in chunk)
        if index + width < len(values):
            lines.append(f"    {body}, &")
        else:
            lines.append(f"    {body} ]")
    return lines

wide = collect(lambda code: unicodedata.east_asian_width(chr(code)) in ("W", "F"))
zero = collect(lambda code: unicodedata.category(chr(code)) in ("Mn", "Me", "Cf"))

lines = []
lines.append("! Generated Unicode 16 display-width range tables.")
lines.append(f"! Source: Unicode {unicodedata.unidata_version} data via Python standard-library unicodedata.")
lines.append(f"! East Asian Wide/Fullwidth ranges: {len(wide)}; General_Category Mn/Me/Cf ranges: {len(zero)}.")
lines.append("! Regenerate with the command recorded in docs/measurement.md; do not edit by hand.")
lines.append(f"  integer, parameter :: wide_range_count = {len(wide)}")
lines.extend(emit_array("wide_range_low(wide_range_count)", [low for low, _ in wide]))
lines.extend(emit_array("wide_range_high(wide_range_count)", [high for _, high in wide]))
lines.append(f"  integer, parameter :: zero_range_count = {len(zero)}")
lines.extend(emit_array("zero_range_low(zero_range_count)", [low for low, _ in zero]))
lines.extend(emit_array("zero_range_high(zero_range_count)", [high for _, high in zero]))
print("\n".join(lines))
PY
cmp /tmp/display_width_tables.inc src/display_width_tables.inc
```

Width evidence: `test/test_progress.f90` adds 26 checks in
`test_unicode_display_width` and keeps every existing assertion and comment.
Checks pin empty 0, ASCII `abc` 3, single-column braille/bar/micro glyphs 1,
U+4E2D 2 and 26 CJK scalars 52, U+0301 and 25 combining marks 0, `a` plus 25
combining marks 1, one family ZWJ sequence 2 and five family sequences 10,
`a` plus ZWJ plus U+1F468 3, `a` plus ZWJ plus `b` 2, Hangul V/T U+1160,
U+1161, and U+11A8 0, U+115F 2, U+17A4 2, U+17D8 3, U+2D7F 1, C0 byte 0,
invalid byte 0xFF 1, truncated E4 B8 2, and repeated-call determinism. The
test binary prints `passed: progress rendering helpers`.

Makefile wiring is test-only: it adds the `$(TEST_BUILD_DIR)/display_width.o`
rule and adds that object only to the `$(BIN_DIR)/test_progress` prerequisite
and link command. `LIB_SRCS`, `APP_OBJS`, `build`, and product targets are
unchanged.

Unchanged artifacts: `bin/hyperfart` remains 394,320 bytes sha256
`ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d`;
`bin/hyperfart-plot` remains 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; the four
bench artifacts remain byte-identical with sha256 `3bdaf18d...`,
`f2b14fdb...`, `8ce1eab4...`, and `6e680165...`. Falsifier: a changed binary
or bench hash, a changed `src/progress.f90`, or a Makefile change outside the
test rule would refute the staged test-only slice claim.

Gates: `make clean && make build && make test` exited 0 in 72 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: progress rendering
helpers`, `passed: leak audit (11 cases)`, the PTY style and progress markers,
`passed: install target checks`, plot markers, `passed: runtime dependency
gate (2 binaries, 25 product source files)`, `passed: python standard-library
import gate (17 files, 201 imports: 201 stdlib, 0 local)`, and `ok:
differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `sh test/test_install.sh ./bin/hyperfart`
exited 0 in 0.03 s; `python3 test/verify_documentation.py ./bin/hyperfart`
exited 0 in 0.04 s with 7 files, 96 links, and 76 anchors; `python3
test/test_probe_definitions.py` exited 0 in 0.03 s; `git diff --check` exited
0. Expected CI time change is about +0.5-1 s from compiling the module and
running the added unit checks, with no workflow change; recent CI runs were
107-154 s and the post-merge PR #60 runs were 147 s and 146 s. F7 remains
open; the planned next integration step wires `unicode_display_width` into
`progress_display_width`, updates progress/PTY tests and compatibility/output
docs, refreshes the differential, scoreboard, and accuracy artifacts, then
closes F7 if evidence supports it.

## Increment 20 record: F7 progress display width integration and artifact refresh

This increment ran on branch `increment-20-f7-integration` from `main` at
`78db6d8d235c9903f5cfd0383f713d1c7cbd15e1`. Changed files:
`src/progress.f90` (ANSI CSI stripping preserved, width from
`unicode_display_width`), `src/display_width.f90` (U+A8FA zero width and
residual header list), `Makefile` (`display_width.o` product rule,
`progress.o` prerequisite, `APP_OBJS`, and test `progress.o` prerequisite),
`test/test_progress.f90` (wide, combining, ZWJ, ANSI-stripped, U+A8FA, and
row-clear checks), `bench/scoreboard-linux-x86_64.py` and
`bench/accuracy-linux-x86_64.py` (candidate constants and scoreboard hash),
the refreshed `bench/scoreboard-linux-x86_64.json`,
`bench/accuracy-linux-x86_64.json`, and
`bench/differential-linux-x86_64.json`, `docs/compatibility.md`,
`docs/output.md`, `docs/usage.md`, `docs/FINDINGS.md`, `docs/measurement.md`,
and this record. `src/display_width_tables.inc` remains unchanged at sha256
`433a3cfc455ac68148a795070cefc7131eba37b4c5b2a38253da11991f8025c2`;
`bin/hyperfart-plot` remains 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`;
`bench/performance-profile-debug-report-linux-x86_64.json` remains 46,023
bytes sha256 `6e680165aa4c49efcac6950fab7be0a6caab9826c2c40d99ccfdcf42be7153b7`;
all other historical and frozen bench artifacts are unchanged.

Integration and tests: `progress_display_width` stays pure, strips ANSI CSI
sequences and standalone `ESC` bytes, and returns `unicode_display_width`;
existing ASCII, template, and ANSI behavior is preserved. New `bin/hyperfart`
is 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
reproduced by two clean builds. `test/test_progress.f90` adds U+A8FA width 0
and pins CJK width 2, ANSI-stripped CJK width 2, 25 combining `a\u0301` pairs
width 25, five family-ZWJ sequences width 10, and 40-column row counts with
the `Benchmark 1: ` header and 48-column template of 4 for 26 CJK, 3 for 25
combining pairs, and 3 for five family-ZWJ sequences; existing ASCII, template,
ANSI, bar, spinner, and micro-sign checks are unchanged.

PTY verification used a temporary 40-column stderr PTY harness (not committed)
with `--style nocolor -r 1 -w 0 -n <name> 'sleep 0.25'`: candidate and pinned
reference both exited 0 with clear-row counts 4 for 26 CJK, 3 for 25 `a\u0301`
pairs, and 3 for five family-ZWJ sequences.

Artifacts: scoreboard exited 0 in 97.26 s with `failures: []`, `aborted:
false`, `temporary_directory_removed: true`, provenance `all_checks_passed:
true`, and candidate provenance matching the new binary; artifact 2,405,268
bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`. Accuracy
exited 0 in 45.29 s with `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, provenance `all_checks_passed: true`, all
six host-baseline checks true, `repo_worktree_clean_at_run_time: true`, and
`phase3_input.source_artifact_sha256` matching the scoreboard; artifact 760,301
bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`. Two
differential runs exited 0 in 66.78 s and 66.84 s with 318 probes (231 match,
83 diverge, 4 unavailable, 0 nondeterministic), identical per-probe statuses,
and candidate provenance matching the new binary; the committed run 1 is
931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`.

Gates: baseline `make clean && make build && make test` exited 0 in 71.66 s;
the gate after code and test edits exited 0 in 72.21 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:`, `passed: progress rendering helpers`,
`passed: leak audit (11 cases)`, PTY markers `ok: pty compact and wide layouts
and style color selection` and `ok: pty progress rendering, phases, widths,
and visibility`, `passed: install target checks`, plot markers `passed: plot
json, statistics, welch, and render tests` and `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5,
libm.so.6, linux-vdso.so.1)`, `passed: python standard-library import gate (17
files, 201 imports: 201 stdlib, 0 local)`, and `ok: differential report
consistency: 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic)`. Expected CI time change is about +1-2 s with no workflow
change; post-merge PR #61 CI runs were 147 s and 152 s. Findings: F7 is closed
with the integration, width and PTY evidence, refreshed artifacts, and
exception removal from `docs/compatibility.md` and `docs/output.md`; F20
records residual unported Unicode display-width sequence rules as an open
documented limit. The register open set is F4, F5, F10, F15, F16, F17, F19,
and F20; F3 remains deferred.

## Increment 21 record: final help and error text audit, documentation consistency, and branch cleanup

This increment ran on branch `increment-21-final-audit` from `main` at
`97af151ae1d9719644832d9f876e4337774d6928`. Changed files:
`docs/compatibility.md`, `docs/FINDINGS.md`, `docs/measurement.md`, and this
record. No source, test, bench, binary, artifact, workflow, or `STATE.md`
change. Binary and artifact hashes remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`,
scoreboard `264ac8d0...`, accuracy `b696c5b5...`, differential `a257e75b...`
(318 probes: 231 match, 83 diverge, 4 unavailable, 0 nondeterministic),
performance profile `6e680165...`, and display-width tables `433a3cfc...`.

Help and error text audit: direct comparisons of candidate and reference help,
version, parse, usage, conflict, and runtime diagnostics found exit status
equality except the documented invalid `--debug-mode` diagnostic (candidate
exit 1, reference panic exit 101), program-name and version identity in help,
version, usage lines, and the guard example, shorter help prose, wrapping,
blank-line whitespace, and example set, horizontal whitespace before clap
`tip:` lines in unknown-option parse errors, retained console lines on export
write output, and exact matches for metric, environment, shell, command,
quote, export open, export write stderr, and `--reference` diagnostics. The
matched probes stay matched in the committed report. `docs/compatibility.md`
now states the raw horizontal-whitespace differences; no code or help-text
change is needed. The audit table and probe IDs are recorded in
[docs/measurement.md](measurement.md#increment-21-record-final-help-and-error-text-audit-documentation-consistency-and-branch-cleanup).

Consistency: F10 active references in `docs/FINDINGS.md` and the current
findings section above now point to PR #62 and merge
`3671cf05a74b4ddf6cce3bd4426b58df42ef97a2`, with `Decisions: None`,
`Open findings: None`, and a read-only `STATE.md` re-check in increment 21. The
open set remains F4, F5, F10, F15, F16, F17, F19, and F20, F3 remains deferred,
F7 and F18 remain closed, and no status changed. README, usage, output,
compatibility, measurement, findings, and current findings statements match the
current tree; no discrepancy outside the four allowed docs was found.

Branch cleanup: the merged-PR query returned 62 pull requests. Pre-cleanup local branch count was 59 (58 before creating this branch); 57 branches matched a merged PR `headRefOid` and branch name and were deleted with `git branch -D`, leaving 2 local branches (`main` and `increment-21-final-audit`) with 0 remaining unmatched branches. Remote refs were unchanged (61 refs including `origin/HEAD`), the current branch was unchanged, and the worktree was clean. Final acceptance: `make clean && make build && make test` exited 0 in 71.90 s (build 5.14 s, test 66.77 s) with zero warning or error lines and all markers intact; `sh test/test_install.sh ./bin/hyperfart`, `python3 test/verify_documentation.py ./bin/hyperfart`, `python3 test/test_probe_definitions.py`, and `git diff --check` exited 0. Remaining deferred items are F3, F4, F5, F10, F15, F16, F17, F19, F20, and the gnuplot-over-CSV decision.

## Phase 1 increment 2a record: bench_common bootstrap and R2 allowlist

This increment ran on branch `phase-1-increment-2a-bench-helpers` from `main`
at `b65b8d756768a2d76c14bfbf2492a85ac8b3a90b`. Changed files:
`bench/bench_common.py` (new), the seven bench scripts,
`test/test_python_imports.py`, `docs/FINDINGS.md`, `docs/measurement.md`, and
this record. No product source, other test, workflow, artifact, binary, or
`STATE.md` change. 7 of 38 helper names migrated to `bench/bench_common.py`:
`utc_now`, `sha256_file`, `parse_stripped_state`, `locale_snapshot`,
`build_effective_environment`, `order_for_index`, and `order_name`; 31 helper
names remain in the seven scripts and are listed in the measurement record.
The seven scripts import the migrated names from `bench_common` and keep
`main` and `parse_args` local; an AST scan finds 0 top-level definitions of the
migrated names in the seven scripts.

The R2 gate defines `ALLOWED_LOCAL_MODULES = frozenset({"bench_common"})`,
classifies a local module only when its stem is allowlisted and exists, and
rejects other repository-local stems, third-party modules, and relative
imports. Default and bench scans exited 0 with 18 files, 201 imports: 194
stdlib, 7 local, and 8 files, 123 imports: 116 stdlib, 7 local; positive
`bench_common` and negative `test_iteration`, `other_local`, `numpy`, and
relative-import temporary checks behaved as specified. `--help` bytes and
exit status, representative `parse_args` namespaces, helper signatures, and
helper outputs on fixed fixtures matched the `b65b8d7` baseline; all 19
`bench/*.json` artifacts, both binaries, and `STATE.md` sha256
`fadf132eb1db1e15675913c41bfbbf2a5815ba3c129d2c6a4deaa8ffa7b98df1` are
unchanged. Baseline and post-edit `make clean && make build && make test`
exited 0 in 72 s and 70 s with zero warning or error lines and all markers
intact. Expected CI change is about 0 to 1 s; observed `main` CI runs were
138-149 s overall and 129-140 s for the Linux test job. F19 remains open with
7 of 38 helper names migrated; F10 remains open and the read-only `STATE.md`
pointer records the PR #64 row (merge `fab725da7acf602a87a6dc94b54e759ffd4ca5d5`,
reviewed `549836b6cabab6f01da048fafa70bb44aa19e916`), `Decisions: None`, and
`Open findings: None`. Equivalence commands, helper list, and full remaining
names are in
[docs/measurement.md](measurement.md#phase-1-increment-2a-record-bench_common-bootstrap-and-r2-allowlist).

## Phase 1 increment 2b record: parsing helpers moved to bench_common

This increment ran on branch `phase-1-increment-2b-bench-helpers` from `main`
at `8d1fd198c4a194d9f55b1320e4cf67564b9ed868`. Changed files:
`bench/bench_common.py`, the five editable bench scripts (`accuracy`,
`baseline`, `scoreboard`, `shell-cpu-separation`, `tool-overhead`),
`docs/FINDINGS.md`, `docs/measurement.md`, and this record. Five more helper
names moved to `bench/bench_common.py`: `parse_elapsed`, `parse_perf_stderr`,
`parse_time_report`, `workload_argv`, and `parse_os_release`, bringing F19
progress to 12 of 38 helper names migrated with 26 remaining and 97 duplicate
helper occurrences left. `parse_time_report` keeps both the 13-field
scoreboard and 5-field tool-overhead schemas, `parse_os_release` keeps the
parsing result of both source forms, and `workload_argv` keeps the unchanged
metrics list while the script-visible `METRICS_LIST` constants remain. An AST
scan finds 0 top-level definitions of the moved names, 26 remaining helper
names with 97 occurrences, and only `main`, `parse_args`, and those 26 names
repeated across the seven scripts. `--help` bytes, representative `parse_args`
namespaces, and fixture outputs for all five helpers matched the `8d1fd198`
baseline. The unused `re` import in `tool-overhead` was removed. R2 scans
exited 0 with 18 files, 202 imports: 195 stdlib, 7 local and 8 files, 124
imports: 117 stdlib, 7 local. All `bench/*.json`, binary, and `STATE.md` hashes
are unchanged, and no measurement workload reran. `make clean && make build &&
make test` exited 0 in 71.60 s at baseline and 71.01 s after edits,
with zero warning or error lines and all markers intact. Expected CI change is
about 0 s; observed post-merge `main` CI for PR #65 was 116 s run / 109 s job
for merge `0690196f` and 143 s run / 134 s job for ledger commit `8d1fd198`.
F19 remains open with 12 of 38 helper names migrated and 26 remaining; F10
remains open with the read-only `STATE.md` pointer updated to the PR #64 and
PR #65 rows, merge `0690196f5d4dd02a1155975b95bce80e9e92cf96` (reviewed
`2fd0f05ab971be6799a327664d30106b17d28415`), sha256
`730ee021858b137f9cdab00013ded39f5189501ee32824a405e17b92a9c59323`,
`Decisions: None`, and `Open findings: None`.

## Phase 1 increment 2c record: summarization and version helpers moved to bench_common

This increment ran on branch `phase-1-increment-2c-bench-helpers` from `main`
at `a086b8bb43c6f30becd4b77ac298995fe5ab7995`. Changed files:
`bench/bench_common.py`, the five editable bench scripts (`accuracy`,
`baseline`, `scoreboard`, `shell-cpu-separation`, `tool-overhead`),
`docs/FINDINGS.md`, `docs/measurement.md`, and this record. Four helper names
moved to `bench/bench_common.py`: `summarize`, `summarize_metrics`,
`record_failure`, and `version_record`, bringing F19 progress to 16 of 38
helper names migrated with 22 remaining and 80 duplicate helper occurrences
left. `summarize` keeps four variants with exact keys, notes, and value types,
`summarize_metrics` keeps direct and nested lookups paired with each script's
`summarize` variant and optional extractor, `record_failure` keeps the `case`,
`workload`, and `block` to `phase` shapes and signatures including
`index: int` for tool-overhead, and `version_record` keeps all four result
shapes through a `functools.partial` binding of each script's local
`run_command`. An AST scan finds 0 top-level definitions of the 16 migrated
names, 22 remaining helper names with 80 occurrences, and only `main`,
`parse_args`, and those 22 names repeated across the seven scripts. Exact
old-versus-new fixture comparisons matched for all four helpers and all five
script bindings, helper call signatures matched, `--help` bytes and exit 0
matched the `a086b8bb` baseline for all seven scripts (the
`adopted-build-linux-x86_64.py` baseline used the old source with the repository
bench `__file__`), and representative `parse_args` namespaces matched. The
unused `statistics` import was removed from baseline and scoreboard. R2 scans
exited 0 with 18 files, 207 imports: 200 stdlib, 7 local and 8 files, 129
imports: 122 stdlib, 7 local. All `bench/*.json`, binary, and `STATE.md` hashes
are unchanged, and no measurement workload reran. `make clean && make build &&
make test` exited 0 in 71 s at baseline and 72 s after
edits, with zero warning or error lines and all markers intact. Expected CI
change is about 0 s; observed post-merge `main` CI for PR #66 was 143 s run /
134 s job for merge `26c77e21` (run `52530354049`) and 139 s run / 131 s job
for ledger commit `a086b8bb` (run `52530367932`). F19 remains open with 16 of 38
helper names migrated and 22 remaining; F10 remains open with the read-only
`STATE.md` pointer updated to the PR #64, PR #65, and PR #66 rows, merge
`26c77e21d9001b1b3ac904e1b14f9a794a07b821` (reviewed
`94ffe5ab92ab3283056915006e95d0c104f8e13c`), sha256
`f8201a0949abc9d1050453fb5fdb0d18dae5eb4884a88c7001177a011eb0bb03`,
`Decisions: None`, and `Open findings: None`. Equivalence commands, variant
results, and gate evidence are in
[docs/measurement.md](measurement.md#phase-1-increment-2c-record-summarization-and-version-helpers-moved-to-bench_common).

## Phase 1 increment 2d record: host metadata readers moved to bench_common

This increment ran on branch `phase-1-increment-2d-bench-helpers` from `main`
at `ab9e68c725c17d0b032cb23b8883c772babcb9b9`. Changed files:
`bench/bench_common.py`, the five editable bench scripts (`accuracy`,
`baseline`, `scoreboard`, `shell-cpu-separation`, `tool-overhead`),
`docs/FINDINGS.md`, `docs/measurement.md`, and this record. Four helper names
moved to `bench/bench_common.py`: `read_cpu_frequency`, `read_cpu_model`,
`read_loadavg`, and `read_total_memory`, bringing F19 progress to 20 of 38
helper names migrated with 18 remaining and 61 duplicate helper occurrences
left. The shared `read_cpu_model` and `read_cpu_frequency` helpers unify the
baseline nested-condition form and the combined-condition form while keeping
the exact keys, units, types, cpufreq-first preference, `/proc/cpuinfo`
fallback, and `None` behavior; shell-cpu-separation imports the model, loadavg,
and memory helpers but not `read_cpu_frequency`. `read_total_memory` and
`read_loadavg` keep their single shared implementations, exact result shapes,
integer/float types, partial-record loadavg return, and OSError behavior. An
AST scan finds 0 top-level definitions of the four moved names in the five
editable scripts, the expected `bench_common` bindings in each script,
18 remaining helper names with 61 occurrences, and only `main`, `parse_args`,
and those 18 names repeated across the seven scripts. Exact old-versus-new host
and fixture comparisons matched for all four helpers and applicable scripts,
`--help` bytes and exit 0 matched the `ab9e68c7` baseline for all seven scripts
(after path normalization with equal-length root paths for the unchanged
adopted-build default path), and representative `parse_args` namespaces
matched for all ten cases. R2 scans exited 0 with 18 files, 207 imports: 200
stdlib, 7 local and 8 files, 129 imports: 122 stdlib, 7 local. All
`bench/*.json`, binary, and `STATE.md` hashes are unchanged, and no measurement
workload reran. `make clean && make build && make test` exited 0 in 72.12 s at
baseline and 73.85 s after edits, with zero warning or error lines and all markers
intact. Expected CI change is about 0 s; observed post-merge `main` CI for PR
#67 was 343 s run / 334 s job (201 s setup, about 128 s build/test) for merge
`2de9b9c8` (run `52532516929`) and 166 s run / 159 s job for ledger commit
`ab9e68c7` (run `52532529289`). F19 remains open with 20 of 38 helper names
migrated and 18 remaining; F10 remains open with the read-only `STATE.md`
pointer updated to the PR #64 through PR #67 rows, merge
`2de9b9c854732d55a855a0bc980ed61c9723044d` (reviewed
`90ca205dff9e76abcc2ab0743c88252f16c85e43`), sha256
`1f792db06b6196a96d9cd391711c1c1549b21179ee5c62f8c0a1f35ff22eff58`,
`Decisions: None`, and `Open findings: None`. Equivalence commands, variant
results, and gate evidence are in
[docs/measurement.md](measurement.md#phase-1-increment-2d-record-host-metadata-readers-moved-to-bench_common).

## Phase 1 increment 2e record: provenance and metadata helpers moved to bench_common

This increment ran on branch `phase-1-increment-2e-bench-helpers` from `main`
at `b488b7e85af4ba2910781e78b4b7bb26512347d4`. Changed files:
`bench/bench_common.py`, all seven bench scripts (`accuracy`,
`adopted-build`, `baseline`, `build-variants`, `scoreboard`,
`shell-cpu-separation`, and `tool-overhead`), `docs/FINDINGS.md`,
`docs/measurement.md`, and this record. Five helper names moved to
`bench/bench_common.py`: `read_perf_event_paranoid`,
`read_self_status_memory`, `describe_binary`, `collect_locale_record`, and
`collect_candidate_provenance`, bringing F19 progress to 25 of 38 helper names
migrated with 13 remaining and 40 duplicate helper occurrences left. The
shared `describe_binary` variants keep accuracy's 10 fields and `timeout=15.0`
file call, shell-cpu-separation's 11 fields with no `version_command`,
baseline, scoreboard, and tool-overhead's 12 fields with their distinct
`version_command` sources, and the adopted-build and build-variants wrappers
continue to call the dynamic module and reset `stripped_state`; baseline keeps
`describe_binary` and `parse_stripped_state` module attributes. The shared
`collect_locale_record` variants keep accuracy's timeout and original-environment
call with unstripped output and no paths or rationale, and keep scoreboard and
shell-cpu-separation's environment calls, newline stripping, paths, and
distinct rationale strings. `collect_candidate_provenance` keeps 8 keys for
scoreboard and 6 keys for shell-cpu-separation. Script bindings use direct
imports for pure helpers and `functools.partial` with each script's runner and
`version_record` callables for runner-dependent helpers, preserving old call
signatures without local wrappers. An AST scan finds 0 top-level definitions of
the five moved names, 13 remaining helper names with 40 occurrences, and only
`main`, `parse_args`, and those 13 names repeated across the seven scripts.
Old-versus-new comparisons matched exactly for perf metadata on all five
scripts, `describe_binary` dictionaries on `bin/hyperfart` for all five direct
variants and both wrappers, locale dictionaries on a fixed environment for all
three variants, and candidate provenance dictionaries for both variants;
memory reader key sets, integer types, and `kib * 1024 == bytes` matched for
all four scripts, and controlled fixtures matched invalid-input and OSError
behavior. `--help` bytes and exit 0 matched the `b488b7e8` baseline for all
seven scripts, and representative `parse_args` namespaces matched. R2 scans
exited 0 with 18 files, 207 imports: 200 stdlib, 7 local and 8 files, 129
imports: 122 stdlib, 7 local. All 19 `bench/*.json` files, both binaries, and
`STATE.md` sha256 `0061950aaf871281947583d172696d930bd9626500871dc730d832293eb78cb6`
are unchanged, and no measurement workload reran. `make clean && make build &&
make test` exited 0 in 72.03 s at baseline, 74.75 s after code edits, and
76.57 s after documentation edits, with zero warning or error lines and all
markers intact. Expected CI change is about 0 s;
observed post-merge `main` CI for PR #68 was 142 s run / 133 s job for merge
`b18a2659` (run `52535234225`) and 158 s run / 149 s job for ledger commit
`b488b7e8` (run `52535246976`). F19 remains open with 25 of 38 helper names
migrated and 13 remaining; F10 remains open with the read-only `STATE.md`
pointer updated to the PR #64 through PR #68 rows, merge
`b18a2659509780f2cd9a85b06f93565f937ed710` (reviewed
`a97038a83d43261f0853a7d83c2ef137ad304a67`), sha256
`0061950aaf871281947583d172696d930bd9626500871dc730d832293eb78cb6`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged. Equivalence
commands, variant results, and gate evidence are in
[docs/measurement.md](measurement.md#phase-1-increment-2e-record-provenance-and-metadata-helpers-moved-to-bench_common).

## Phase 1 increment 2f record: host, toolchain, and reference-provenance helpers moved to bench_common

This increment ran on branch `phase-1-increment-2f-bench-helpers` from `main`
at `8d9684ab90ba74c4f71af02d4c6a154c19df2b4e`. Changed files:
`bench/bench_common.py`, the five editable bench scripts (`accuracy`,
`baseline`, `scoreboard`, `shell-cpu-separation`, `tool-overhead`),
`docs/FINDINGS.md`, `docs/measurement.md`, and this record. Three helper names
moved to `bench/bench_common.py`: `collect_reference_provenance`,
`collect_host`, and `collect_toolchain`, bringing F19 progress to 28 of 38
helper names migrated with 10 remaining and 26 duplicate helper occurrences
left. Script bindings use `functools.partial` with each script's
`run_command`, `version_record`, `GNU_TIME_PATH`, and accuracy's local
`read_memory_state` and `read_text_file` callbacks; baseline keeps
`collect_host` and `collect_toolchain` zero-argument module attributes for the
adopted-build and build-variants dynamic callers. `collect_reference_provenance`
keeps three shapes: baseline and tool-overhead with 15 keys including
`cargo_toml_release_profile_lines`, scoreboard with 17 keys including git
status and clean fields and `stripped_matches_expected`, and shell-cpu with 15
keys including `stripped_matches_expected`. `collect_host` keeps five shapes
with exact key sets and tool-path subsets: accuracy 21 keys with local
`read_memory_state` and `read_text_file` callbacks, `transparent_hugepage`,
`command_lines`, and `timeout=15.0` uname call; baseline 15 keys; scoreboard
18 keys; shell-cpu 15 keys (the pre-existing and enumerated key set; the
charter prose count of 16 did not match the code); and tool-overhead 17 keys.
`collect_toolchain` keeps five shapes with exact command order, baseline's
two-argument `version_record(name, argv)` convention versus one-argument calls
elsewhere, the Python block fields, and accuracy's `clock_ticks_per_second`.
An AST scan finds 0 top-level definitions of the three moved names in the five
editable scripts, the expected `bench_common` bindings, 10 remaining helper
names with 26 occurrences, and only `main`, `parse_args`, and those 10 names
repeated across the scripts. Old-versus-new equivalence matched on the pinned
reference for all four reference-provenance bindings and controlled fixtures;
host dictionaries matched structurally for volatile readings with exact key
orders and tool subsets; toolchain dictionaries matched exactly for all five
scripts with spy checks of command order and callback conventions; baseline
dynamic attributes were exercised through both wrapper `load_baseline_module`
paths. `--help` stdout, stderr, and exit 0 matched the `8d9684ab` baseline for
all seven scripts, with adopted-build differing only by archive-root path
wrapping while the file is unchanged; representative `parse_args` namespaces
matched for the five editable scripts. R2 scans exited 0 with 18 files, 208
imports: 201 stdlib, 7 local and 8 files, 130 imports: 123 stdlib, 7 local.
All 19 `bench/*.json` files, both binaries, and `STATE.md` sha256
`45ba27f54e79f8c45a56020f28a1183f8a3956490f0c67a44542a2826fb67b66` are
unchanged, and no measurement workload reran. Baseline `make clean && make
build && make test` exited 0 in 72.78 s; the post-edit run after documentation
edits exited 0 in 78.29 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, and
`python3 test/verify_documentation.py ./bin/hyperfart`, `python3
test/test_probe_definitions.py`, and `git diff --check` exited 0. F19 remains open
with 28 of 38 helper names migrated and 10 remaining; F10 remains open with
the read-only `STATE.md` pointer updated to the PR #64 through PR #69 rows,
merge `6eda62e157cf023f0a6dabb04eaf08849a817a22` (reviewed
`260fa059dbdf5ae48506abd82034b71e6d63985a`), sha256
`45ba27f54e79f8c45a56020f28a1183f8a3956490f0c67a44542a2826fb67b66`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged. Equivalence
commands, variant results, and gate evidence are in
[docs/measurement.md](measurement.md#phase-1-increment-2f-record-host-toolchain-and-reference-provenance-helpers-moved-to-bench_common).

## Phase 1 increment 2g record: build-wrapper helpers moved to bench_common

This increment ran on branch `phase-1-increment-2g-bench-helpers` from `main`
at `ca4b66ac94f550307ca5751423d9b390d53ff623`. Changed files:
`bench/bench_common.py`, the two editable bench scripts (`adopted-build` and
`build-variants`), `docs/FINDINGS.md`, `docs/measurement.md`, and this record.
Six helper names moved to `bench/bench_common.py`: `ExperimentError`,
`extract_link_command`, `load_baseline_module`, `run_measurement_pass`,
`run_read_command`, and `run_shell`, bringing F19 progress to 34 of 38 helper
names migrated with 4 remaining (`instrument_description`,
`run_bounded_invocation`, `run_command`, `run_workload`) and 14 duplicate
occurrences left. Scripts bind the helpers with direct imports, aliases, or
`functools.partial`; no local `FunctionDef` or `ClassDef` with the six moved
names remains in the two scripts, and `main` and `parse_args` stay local. The
two scripts import `functools.partial` directly, and `bench_common.py` imports
`argparse` for the `run_measurement_pass_adopted` `args` annotation.
`effective_makefile_variables` stays local in adopted-build and is
passed to the shared `run_measurement_pass_adopted` binding through
`functools.partial`, preserving the six-positional-argument call form; the
build-variants binding preserves its five-positional-argument call form.

Variant preservation: `ExperimentError` is a shared `bench_common` class that
subclasses `RuntimeError` and is the same class in both scripts.
`extract_link_command` keeps the last stripped line containing
` -o bin/hyperfart` that does not start with `make`, else `None`.
`load_baseline_module` keeps the adopted-build module name
`hyperfart_baseline_measure_adopted` and missing-loader error
`cannot load baseline script: <path>`, and the build-variants module name
`hyperfart_baseline_measure` and error `cannot load <path>`, both zero-argument
callables. `run_read_command` keeps the `cwd=REPO_ROOT` and default
`timeout=30.0` call, success keys `command`, `exit_code`, `stdout`, `stderr`,
error keys `command`, `exit_code`, `stdout`, `stderr`, `error`, adopted-build
`error = str(exc)` for both `OSError` and `TimeoutExpired`, and build-variants
`command timed out after <timeout> seconds` for timeout with `str(exc)` for
`OSError`. `run_shell` keeps `["bash", "-c", command]`, `cwd=REPO_ROOT`,
duration measurement with `time.monotonic()`, adopted-build success keys
`command`, `exit_code`, `stdout`, `stderr`, `timed_out`,
`duration_seconds`, build-variants success keys `command`, `exit_code`,
`output`, `timed_out`, `duration_seconds` with `output = stdout + stderr`, and
byte `errors="replace"` decoding on timeout into `stdout`/`stderr` or the
concatenated `output`. `run_measurement_pass` keeps both signatures and result
shapes: adopted-build writes the temporary pass output, passes the exact
argv order with the reference pin, build command, toolchain, sha256, size,
build command, and gate summary, uses timeout 360.0 s and `cwd=REPO_ROOT`,
raises `ExperimentError` with
`baseline measurement pass failed for <state> pass <index>: exit <code>:
<stderr stripped>` on nonzero exit, removes the temporary directory, and
rewrites `evidence["build"]` with the exact keys, notes text, and callback
variables and `evidence["wrapper"]` with the exact keys; build-variants passes
the exact argv without reference pin fields, uses timeout 360 s and
`cwd=REPO_ROOT`, records nonzero exit and `TimeoutExpired` without raising,
keeps exact record key order, populates candidate size and sha256 when the
binary exists and `None` otherwise, loads output JSON when the file exists,
and records `parse_error` for `OSError` or `JSONDecodeError`.

Equivalence: old snapshots from `git show ca4b66ac:bench/...` were loaded next
to the branch modules in a temporary verification script and compared with
`python3 /tmp/verify_2g.py`, which exited 0 with `PASS: 2g equivalence
checks`. The script verified signatures for five callables in both scripts,
`ExperimentError` identity via `bench_common`, `RuntimeError` subclassing,
`str(ExperimentError("x"))`, and raise/except behavior, four
`extract_link_command` fixtures across both old and new modules,
`load_baseline_module` module names, baseline attributes, and exact
missing-path `ExperimentError` messages in both scripts, `run_read_command`
results for `true`, `/usr/bin/printf x`, a nonexistent executable, and
timeout `sleep 5` at `0.1` s with exact key order and the adopted-versus-build
timeout error difference, `run_shell` results for `printf x`, combined
stdout/stderr, nonzero exit, and timeout with exact key order, timeout byte
decoding, and `cwd=REPO_ROOT`, spy checks for `cwd=REPO_ROOT` and default
`timeout=30.0`, both `run_measurement_pass` variants with spied
`subprocess.run`, exact argv lists and key orders, timeout and cwd, adopted
gate summary and notes rewrite, fixture JSON, temp-directory cleanup, exact
nonzero-exit error message, build-variants nonzero exit, timeout, invalid JSON
`parse_error`, missing output file, and missing binary candidate fields,
`--help` stdout, stderr, and exit 0 byte-equality, and representative
`parse_args` namespace equality for both scripts. An AST scan of the seven
scripts finds 0 top-level definitions of the six moved names and 0 of the 28
previously migrated names, 4 remaining names with 14 occurrences
(`instrument_description` 3, `run_bounded_invocation` 2, `run_command` 5,
`run_workload` 4), and only `main`, `parse_args`, and those 4 names repeated
across scripts. `python3 -m py_compile bench/*.py` exited 0, and no unused
imports remain in the three edited scripts; adopted-build pruned
`importlib.util`, `subprocess`, `tempfile`, and `time`; build-variants pruned
`importlib.util`; all still-used imports remain. R2 scans exited 0 with
`passed: python standard-library import gate (18 files, 210 imports: 203
stdlib, 7 local)` and `passed: python standard-library import gate (8 files,
132 imports: 125 stdlib, 7 local)`.

Artifact, binary, and ledger hashes are unchanged from the `ca4b66ac`
baseline: all 19 `bench/*.json` files, including scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`0700b0234c3722506d26d6574fae627fed7c467c63bd8c25d2b0e790660981f6`.
`STATE.md` records the PR #64 through PR #70 rows (PR #70 merge
`cfd6d1f9a3810296e43c57bc059929729be21c1b`, reviewed
`3e75ba1c3fdcd4b7e79ac57c950322de23bc0c4e`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #70 post-merge `main` CI was merge run `52540653121` success
145 s run / 136 s job and ledger run `52540671851` success 120 s run / 113 s
job. F19 remains open with 34 of 38 helper names migrated and 4 remaining; F10
remains open with the read-only `STATE.md` pointer updated to the PR #64
through PR #70 rows, merge
`cfd6d1f9a3810296e43c57bc059929729be21c1b` (reviewed
`3e75ba1c3fdcd4b7e79ac57c950322de23bc0c4e`), sha256
`0700b0234c3722506d26d6574fae627fed7c467c63bd8c25d2b0e790660981f6`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

Gates: `python3 -m py_compile bench/*.py` exited 0; R2 scans exited 0 with
`passed: python standard-library import gate (18 files, 210 imports: 203
stdlib, 7 local)` and `passed: python standard-library import gate (8 files,
132 imports: 125 stdlib, 7 local)`; `python3 test/test_probe_definitions.py`
exited 0; `git diff --check` exited 0; `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files, 117
links, 96 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic);
and `make clean && make build && make test` exited 0 in 77.22 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact,
including leak audit (11 cases), PTY style and progress rendering, install,
plot, runtime dependency, R2, the 318-probe differential, and documentation
verification. Equivalence commands, variant results, and gate evidence are in
[docs/measurement.md](measurement.md#phase-1-increment-2g-record-build-wrapper-helpers-moved-to-bench_common).

## Phase 1 increment 2h record: run_command and instrument_description moved to bench_common

This increment ran on branch `phase-1-increment-2h-bench-helpers` from `main`
at `e0b2db7926b53f6e72732bdb9a9af42bf29018e6`. Changed files:
`bench/bench_common.py`, `bench/accuracy-linux-x86_64.py`,
`bench/baseline-linux-x86_64.py`, `bench/scoreboard-linux-x86_64.py`,
`bench/shell-cpu-separation-linux-x86_64.py`,
`bench/tool-overhead-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and this record. No product source, test, workflow,
artifact, binary, `STATE.md`, `bench/*.json`, forbidden bench script, or R2 gate
file changed. Two helper names moved to `bench/bench_common.py`: `run_command`
and `instrument_description`; F19 progress is 36 of 38 helper names migrated
and 2 remaining (`run_bounded_invocation` and `run_workload`) with 6 duplicate
occurrences (2 and 4). Scripts bind the moved names with direct imports,
aliases, or `functools.partial`; no local `FunctionDef` or `ClassDef` with the
two moved names remains in the five scripts, and `main` and `parse_args` stay
local. All five scripts pruned `import subprocess`; all still-used imports
remain.

Variant differences preserved: `run_command` keeps three shapes. Accuracy
keeps signature `(argv: list[str], timeout: float = 30.0, environment:
dict[str, str] | None = None) -> dict`, forwards `env=environment`, includes
`command_string: shlex.join(argv)` in every result branch, and returns success
key order `command`, `command_string`, `exit_code`, `stdout`, `stderr` and
error key order `command`, `command_string`, `exit_code`, `stdout`, `stderr`,
`error`; `version_record_accuracy` still reads `command_string`.
Scoreboard and shell-cpu keep signature `(argv: list[str], timeout: float =
15.0, environment: dict[str, str] | None = None) -> dict`, forward
`env=environment`, and omit `command_string`. Baseline and tool-overhead keep
signature `(argv: list[str], timeout: float = 15.0) -> dict` with no
`environment` parameter and no `env` argument. All variants keep
`subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
check=False[, env=environment])` with no `cwd`, success key order `command`,
`exit_code`, `stdout`, `stderr` for the non-accuracy shapes, error key order
`command`, `exit_code`, `stdout`, `stderr`, `error`, and the exact error
strings `command not found: <exc>`, `command timed out after <timeout>
seconds`, and `str(exc)`. `instrument_description` keeps three shapes: 16
top-level keys in order for baseline (`args.samples`,
`args.warmup_invocations`, `args.timeout_seconds`, `args.max_total_seconds`,
no script-local constants); 10 top-level keys in order for shell-cpu with
`derived_child_cpu_label` equal to script-local `DERIVED_CHILD_LABEL`,
`controls`, five-key `sampling`, and 8 `instrument_limits` strings; 9
top-level keys in order for tool-overhead with `GNU_TIME_PATH`,
`MIN_SPAWNER_FLOOR_RUNS`, `RESIDUAL_LABEL`, and
`SHELL_NON_SEPARABLE_REASON` passed through `functools.partial`, `sampling`
matching shell-cpu, and exact evaluated strings (including the literal
`/usr/bin/time` in the first `instrument_limits` entry).

Equivalence: old sources were extracted from `e0b2db79` with `git show` into a
temporary tree and loaded alongside the branch modules with the verification
script `python3 /tmp/verify_2h.py`, which exited 0 with `PASS: 2h equivalence
checks`. Verified for all five scripts: `run_command` signatures, exact
old/new result dicts and key order for `true`, `printf x`, missing executable
`/nonexistent-cmd-xyz`, timeout `sleep 5` at `0.1` s, `false`, and directory
`/tmp` OSError; accuracy `command_string` presence in success, not-found,
timeout, and OSError branches equal to `shlex.join(argv)`; spy checks
confirming default timeouts 30.0 s for accuracy and 15.0 s for the other four
scripts, `env=environment` forwarding for accuracy, scoreboard, and shell-cpu
with sentinel dictionaries and no `command_string` in those two non-accuracy
results, no `environment` parameter and no `env` keyword for baseline and
tool-overhead, and identical old/new spy calls. `instrument_description`
old/new exact ordered dicts and JSON order for baseline, shell-cpu, and
tool-overhead with two distinct sentinel `argparse.Namespace` values, proving
the `args` fields are read and key counts are 16, 10, and 9 with 8 shell-cpu
`instrument_limits` strings. All 27 pre-existing partial bindings in the five
scripts (accuracy `collect_toolchain` and baseline `collect_toolchain`
included), plus the two new `instrument_description` partials for 29 total,
keep matching signatures and representative spy calls through
`version_record`, `describe_binary`, `collect_locale_record`, `collect_host`,
`collect_toolchain`, and `collect_reference_provenance`; accuracy
`version_record` reads
`command_string`, `collect_locale_record` in accuracy, scoreboard, and
shell-cpu passes `environment=`, and `collect_host` compares exact except
fixed host readings with accuracy local memory state and transparent-hugepage
values checked structurally. `--help` stdout, stderr, and exit 0 are
byte-identical to `e0b2db79` for all five scripts and representative
`parse_args` namespaces match. An AST scan of the seven scripts finds 0
top-level definitions of the 36 migrated names, 2 remaining names with 6
occurrences (`run_bounded_invocation` 2, `run_workload` 4), and only `main`,
`parse_args`, `run_bounded_invocation`, and `run_workload` repeated across
scripts; unused imports and unresolved annotation names are zero for the five
edited scripts and `bench_common.py`.

Gates: `python3 -m py_compile bench/*.py` exited 0; R2 scans exited 0 with
`passed: python standard-library import gate (18 files, 205 imports: 198
stdlib, 7 local)` and `passed: python standard-library import gate (8 files,
127 imports: 120 stdlib, 7 local)`; `python3 test/test_probe_definitions.py`
exited 0; `git diff --check` exited 0; `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files, 119 links, 98 anchors; 27 help options, 30 documented options, 3 documented exceptions; 27 long options, 17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic);
and `make clean && make build && make test` exited 0 in 71.84
s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, PTY style and progress
rendering, install, plot, runtime dependency, R1/R2, the 318-probe differential
(`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and documentation
verification.

Artifact, binary, and ledger hashes are unchanged from `e0b2db79`: all 19
`bench/*.json` files, including scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`2d1076f84e8cfaad825e3ab83499a54b5060996621b4fd8997daa194d1453a9d`.
`STATE.md` records the PR #64 through PR #71 rows (PR #71 merge
`3a18e19382c6f093d95454b5ded23a95ce887b30`, reviewed
`b5abb1d94dbb5a32453b077b1912df56f457a956`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #71 post-merge `main` CI was merge run `52543989295` success
148 s run / 139 s job and ledger run `52544001819` success 157 s run / 149 s
job. F19 remains open with 36 of 38 helper names migrated and 2 remaining; F10
remains open with the read-only `STATE.md` pointer updated to the PR #64
through PR #71 rows, merge
`3a18e19382c6f093d95454b5ded23a95ce887b30` (reviewed
`b5abb1d94dbb5a32453b077b1912df56f457a956`), sha256
`2d1076f84e8cfaad825e3ab83499a54b5060996621b4fd8997daa194d1453a9d`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.


## Phase 1 increment 2i record: run_bounded_invocation moved to bench_common

This increment ran on branch `phase-1-increment-2i-bench-helpers` from `main`
at `69c422b2bfd734e71e58501801e7d550e15505cc`. Changed files:
`bench/bench_common.py`, `bench/shell-cpu-separation-linux-x86_64.py`,
`bench/tool-overhead-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and this record. No product source, test, workflow,
artifact, binary, `STATE.md`, `bench/*.json`, forbidden bench script, or R2 gate
file changed. `run_bounded_invocation` moved to `bench/bench_common.py`; F19
progress is 37 of 38 helper names migrated and 1 remaining (`run_workload`)
with 4 duplicate occurrences. The two scripts import
`run_bounded_invocation_shell_cpu as run_bounded_invocation` and
`run_bounded_invocation_tool_overhead as run_bounded_invocation`; no local
`FunctionDef` or `ClassDef` with the moved name remains in the two scripts, and
`main` and `parse_args` stay local. `bench/bench_common.py` added
`import signal` and `import threading`; shell-cpu pruned `import signal` and
`import threading`; tool-overhead pruned `import shlex`, `import signal`, and
`import threading`; all still-used imports remain.

Variant differences preserved: shell-cpu keeps signature `(argv: list[str],
timeout_seconds: float, environment: dict[str, str], deadline: float,
stderr_path: Path | None = None) -> dict`, docstring `Spawn argv, redirect
streams, and reap with wait4.`, and the 7-key `base` order `argv`,
`argv_string`, `started_utc`, `timed_out`, `failure`, `failure_detail`,
`captured_stderr_path: str(stderr_path) if stderr_path else None`; when
`stderr_path is not None` it opens the path with `os.open(stderr_path,
os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)` and duplicates fd 2 to that fd,
otherwise fd 2 duplicates the devnull fd, and the extra fd closes after spawn
and in the spawn `OSError` path. Tool-overhead keeps signature
`(argv: list[str], timeout_seconds: float, environment: dict[str, str],
deadline: float) -> dict`, docstring `Spawn argv, redirect stdout/stderr to
/dev/null, and reap with wait4.`, and the 6-key `base` order `argv`,
`argv_string`, `started_utc`, `timed_out`, `failure`, `failure_detail` with no
`captured_stderr_path`; both fd 1 and fd 2 duplicate the devnull fd. Both
shapes keep the deadline pre-check updates and `global time budget exceeded
before spawn`, `os.posix_spawn(..., file_actions=file_actions, setsid=True)`,
spawn `OSError` updates and `spawn failed: {exc}`, `threading.Timer` with
daemon flag and `os.killpg(pid, signal.SIGKILL)` on timeout, `os.wait4(pid, 0)`
retry on `InterruptedError`, wait `OSError` updates and `wait4 failed: {exc}`,
failure-detail order for timeout, signal, nonzero exit, and the final update
key order through `completed_utc` (`utc_now()`).

Equivalence: old sources were extracted from `69c422b2` with `git show` into a
temporary tree and loaded alongside the branch modules with
`python3 /tmp/verify_2i.py`, which exited 0 with `PASS: 2i equivalence
checks`. Verified: `inspect.signature` and docstring equality for both scripts
against the old functions; exact old/new key lists and stable fields
(ignoring `wall_seconds`, `wall_ns`, `started_utc`, `completed_utc`, and
CPU/RSS noise where applicable) for `true`, `false`, timeout `sleep 5.987654`
at 0.1 s, expired deadline, and nonexistent executable
`/nonexistent-binary-xyz`; shell-cpu with `stderr_path=None`, with a temporary
`stderr_path`, and with the 4-argument call, including `captured_stderr_path`
values, `sh -c 'printf err >&2'` file content `err`, truncated reuse of an
existing file, file mode `0o600`, and fd closure; tool-overhead without a
stderr path and absent `captured_stderr_path`; success relations
`peak_rss_bytes == ru_maxrss_kib * 1024`, `cpu_total_seconds ==
user_seconds + system_seconds`, exit status and signal fields, and
`argv_string == shlex.join(argv)`; timeout fields `timed_out True`, `failure
True`, `invocation timed out after 0.1 seconds`, `terminated_by_signal True`,
`signal == signal.SIGKILL`, `exited False`, `exit_code == -9`, and no leftover
child process; deadline fields `failure True`, `deadline_exceeded True`, `None`
wall/CPU/RSS/exit fields, `timed_out False`, and no stderr file creation;
spawn-failure `spawn_error`, `failure True`, `exit_code None`, and numeric wall
fields; `--help` stdout, stderr, and exit 0 byte-identical to `69c422b2` for
both scripts; and representative `parse_args` namespaces equal. An AST scan of
the seven scripts finds 0 top-level definitions of the 37 migrated names, 1
remaining name `run_workload` with 4 occurrences (baseline, scoreboard,
shell-cpu-separation, tool-overhead), and only `main`, `parse_args`, and
`run_workload` repeated across scripts; unused imports and unresolved
annotation names are zero for `bench_common.py` and the two edited scripts.

Gates: `python3 -m py_compile bench/*.py` exited 0. `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 202 imports: 195 stdlib, 7 local)`. `python3
test/test_python_imports.py bench` exited 0 with `passed: python standard-library
import gate (8 files, 124 imports: 117 stdlib, 7 local)`. `python3
test/test_probe_definitions.py` exited 0. `git diff --check` exited 0.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
122 links, 101 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`make clean && make build && make test` exited 0 in 75.33 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including
`passed: leak audit (11 cases)`, PTY style and progress rendering, install,
plot, runtime dependency, R2, the 318-probe differential, and documentation
verification. Equivalence commands and gate evidence are
in [docs/measurement.md](measurement.md#phase-1-increment-2i-record-run_bounded_invocation-moved-to-bench_common).

Artifact, binary, and ledger hashes are unchanged from `69c422b2`: all 19
`bench/*.json` files, including scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`3ba1c91e7800b47b1fc26d2389a0a6f927d07b43517964910c612b81e5e7c10a`.
`STATE.md` records the PR #64 through PR #72 rows (PR #72 merge
`5479a86209dd9a4d62e9aa9f3e73057c51a63337`, reviewed
`5b91b846d7a706bdb73eb5d22fbb3c4dbaf1346d`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #72 post-merge `main` CI was merge run `52547274799` success
171 s run / 161 s job and ledger run `52547287837` success 120 s run / 114 s
job. F19 remains open with 37 of 38 helper names migrated and 1 remaining; F10
remains open with the read-only `STATE.md` pointer updated to the PR #64
through PR #72 rows, merge
`5479a86209dd9a4d62e9aa9f3e73057c51a63337` (reviewed
`5b91b846d7a706bdb73eb5d22fbb3c4dbaf1346d`), sha256
`3ba1c91e7800b47b1fc26d2389a0a6f927d07b43517964910c612b81e5e7c10a`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

## Phase 1 increment 2j record: run_workload for baseline and shell-cpu-separation moved to bench_common

This increment ran on branch `phase-1-increment-2j-bench-helpers` from `main`
at `d6afc4b389996abcfee416634e6f2f6335059b9d`. Changed files:
`bench/bench_common.py`, `bench/baseline-linux-x86_64.py`,
`bench/shell-cpu-separation-linux-x86_64.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and this record. No product source, test, workflow,
artifact, binary, `STATE.md`, `bench/*.json`, forbidden bench script, or R2 gate
file changed. F19 progress is 37 of 38 helper names migrated with `run_workload`
partially migrated (2 of 4 occurrences moved: baseline, shell-cpu-separation;
2 remaining occurrences in scoreboard, tool-overhead). `bench/bench_common.py`
added `run_workload_baseline` and `run_workload_shell_cpu`; `run_workload` in
baseline binds `run_timed_invocation`, `record_invocation_failure`, and
`summarize_invocations`, and `run_workload` in shell-cpu-separation binds
`METRICS_LIST`, `PERF_EVENT_SPEC`, `workload_template`, `DERIVED_CHILD_LABEL`,
`parse_perf_result`, `record_failure`, `run_bounded_invocation`,
`summarize_samples`, and `paired_comparisons`. Both script bindings use
`functools.partial` and set `__doc__ = None`; no local `FunctionDef` or
`ClassDef` named `run_workload` remains in the two scripts, `main` and
`parse_args` stay local, and scoreboard and tool-overhead are untouched.
Shell-cpu-separation pruned the four imports that became unused,
`order_for_index`, `order_name`, `read_loadavg`, and `workload_argv`; the shared
implementation calls `bench_common`'s `workload_argv`, `order_for_index`,
`order_name`, and `read_loadavg` directly. `bench_common.py` added no imports,
and unused-import and unresolved-annotation scans find zero for
`bench_common.py` and the two edited scripts.

Variant differences preserved: baseline keeps `run_workload(workload: dict,
tools: dict[str, Path], args: argparse.Namespace, environment: dict[str, str],
deadline: float, failures: list[dict], abort_state: dict) -> dict` with
`__doc__` None and the block key order `id`, `description`, `args`,
`samples_requested`, `warmup_invocations_requested`, `loadavg_before`,
`warmup`, `timed`; its warmup and timed loops keep order sequence, invocation
annotations, failure records, the four abort keys `timed_out`, `spawn_error`,
`wait_error`, and `deadline_exceeded`, and summaries over `candidate` and
`reference`. Shell-cpu-separation keeps `run_workload(workload: dict,
tools: dict[str, Path], args: argparse.Namespace, environment: dict[str, str],
perf_path: str, tmpdir: Path, deadline: float, failures: list[dict],
abort_state: dict) -> dict` with `__doc__` None and the block key order `id`,
`description`, `mode`, `recorded_runs`, `args`, `metrics_list`,
`perf_event_spec`, `argv_templates`, `samples_requested`, `order_policy`,
`two_invocation_policy`, `loadavg_before`, `order_sequence`, `samples`,
`summaries`, `paired_comparisons`, `acceptance`, `failures`, `aborted`,
`abort_reason`; its sample loop keeps the two-invocation bounded calls, stderr
path and `parse_perf_result` call, `record_failure` calls for `external_cpu`,
`parent_perf`, and `perf_parse`, derived child CPU calculation, summary value
key order, sample key order, abort conditions and reason order, summaries,
paired comparisons, and acceptance fields.

Equivalence: old sources were extracted from `d6afc4b3` with `git archive
d6afc4b3 bench` into `/tmp/hf-old-2j/bench/` and compared with the branch
modules. `python3 /tmp/sig_2j.py` printed identical signatures and `__doc__`
`None` for the baseline 7-parameter and shell-cpu 9-parameter script-visible
`run_workload` bindings; the only differences were the new `functools.partial`
bindings. An AST body comparison after callback and constant renaming matched
both old bodies, including literal block key orders and referenced names; the
baseline binding wires `run_timed_invocation`, `record_invocation_failure`, and
`summarize_invocations`; the shell-cpu binding wires the nine names listed
above. `python3 /tmp/dry_2j.py` produced byte-identical 165,080-byte JSON output
for old and new modules across 12 scenarios: baseline zero samples, pre-aborted
state, warmup candidate timeout, timed candidate nonzero exit, and timed
reference wait error; shell-cpu zero samples, pre-aborted state, one successful
sample, external candidate failure, perf failure plus parse failure, perf
timeout, and derived child `None`. The harness used spied or fixture-returning
callbacks for `run_timed_invocation`, `record_invocation_failure`,
`summarize_invocations`, `run_bounded_invocation`, `parse_perf_result`,
`record_failure`, and `read_loadavg`, and did not run real perf,
`/usr/bin/time`, valgrind, or benchmark workloads. `python3
/tmp/binding_args_2j.py` confirmed the binding identity and equal representative
`parse_args` namespaces; `--help` stdout, stderr, and exit 0 were byte-identical
to `d6afc4b3` for baseline (2,785 bytes) and shell-cpu (2,884 bytes). An AST
scan of the seven scripts finds 0 top-level definitions of the 37 migrated
names, 2 top-level definitions of `run_workload` (scoreboard and
tool-overhead), and no repeated top-level names beyond `main`, `parse_args`,
and `run_workload`.

Gates: `python3 -m py_compile bench/*.py` exited 0. `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 202 imports: 195 stdlib, 7 local)`. `python3
test/test_python_imports.py bench` exited 0 with `passed: python
standard-library import gate (8 files, 124 imports: 117 stdlib, 7 local)`.
`python3 test/test_probe_definitions.py` exited 0. `git diff --check` exited 0.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with
7 files, 124 links, 103 anchors; 27 help options, 30 documented options,
3 documented exceptions; 27 long options, 17 short options, 8 man sections,
3 completions; and 318 probes (231 match, 83 diverge, 4 unavailable,
0 nondeterministic). `make clean && make build && make test` exited 0 in
70.86 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and
all markers intact, including `passed: leak audit (11 cases)`, PTY style and
progress rendering, install, plot, runtime dependency, R2, the 318-probe
differential (`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and
documentation verification.

Artifact, binary, and ledger hashes are unchanged from `d6afc4b3`: all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), including
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`eec76c330937b31d03d017ee1734e6b39e6cb76dc7c57c142e7133c03db64fac`.
`STATE.md` records the PR #64 through PR #73 rows (PR #73 merge
`bedf97a7087a11b43929f7431546b0b80a12f6b8`, reviewed
`085d8caa00cf9a4faa45a38f7b1c9663931caaf3`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #73 post-merge `main` CI: merge CI success 138 s run / 129 s
job; ledger CI success 128 s run / 119 s job. F19 remains open with 37 of 38 helper names migrated and `run_workload`
partially migrated (2 of 4 occurrences); F10 remains open with the read-only
`STATE.md` pointer updated to the PR #64 through PR #73 rows, merge
`bedf97a7087a11b43929f7431546b0b80a12f6b8` (reviewed
`085d8caa00cf9a4faa45a38f7b1c9663931caaf3`), sha256
`eec76c330937b31d03d017ee1734e6b39e6cb76dc7c57c142e7133c03db64fac`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.


## Phase 1 increment 2k record: run_workload for scoreboard moved to bench_common

This increment ran on branch `phase-1-increment-2k-bench-helpers` from `main`
at `2b91f47c2f1c1afec392d23f725acbb87d9d5efd`. Changed files:
`bench/bench_common.py`, `bench/scoreboard-linux-x86_64.py`,
`docs/FINDINGS.md`, `docs/measurement.md`, and this record. No product source,
test, workflow, artifact, binary, `STATE.md`, `bench/*.json`, forbidden bench
script, or R2 gate file changed. F19 progress is 37 of 38 helper names migrated
with `run_workload` partially migrated (3 of 4 occurrences moved: baseline,
shell-cpu-separation, scoreboard; 1 remaining occurrence in tool-overhead).
`bench/bench_common.py` added `run_workload_scoreboard`; scoreboard's
script-visible `run_workload` is a `functools.partial` binding
`VALGRIND_TRACES_PER_TOOL`, `materialize_args`, `run_process`,
`read_text_if_exists`, `run_perf_sample`, `run_gnu_time_sample`,
`run_valgrind_trace`, `build_tool_block`, `fill_workload_deltas`,
`workload_argv_template`, and `record_failure`, with `__doc__ = None`. No local
`FunctionDef` or `ClassDef` named `run_workload` remains in scoreboard, `main`
and `parse_args` stay local, and tool-overhead remains untouched with its local
8-parameter `run_workload`. Scoreboard's call site is unchanged and still
passes 12 positional arguments with the same provenance dict construction.
`bench_common.py` added no imports; scoreboard pruned no imports; unused-import
and unresolved-annotation scans find zero for `bench_common.py` and scoreboard;
`bench_common.py` ends with a trailing newline; no stdlib symbol was re-exported
through `bench_common.py`.

Exact scoreboard shape preserved: `run_workload(workload: dict, tools:
dict[str, Path], binaries: dict[str, dict], provenance: dict, perf_path: str |
None, valgrind_path: str, tmpdir: Path, environment: dict[str, str], args:
argparse.Namespace, deadline: float, failures: list[dict], abort_state: dict)
-> dict` with `__doc__` None. The implementation keeps the warmup, sample, and
valgrind trace loops, order alternation, path naming, failure record call shapes
(the timeout form with no invocation and the invocation forms with the
invocation dict), abort conditions and reason strings, `provenance[label]
["provenance"]` and `provenance["checks"]` references, `build_tool_block` and
`fill_workload_deltas` call order, `loadavg_before` and `loadavg_after`
handling, and the literal return key order `id`, `description`, `args`,
`args_template_string`, `export_suffix`, `argv_templates`,
`samples_requested`, `warmup_invocations_requested`, `warmup_invocations`,
`warmup_policy`, `valgrind_traces_per_tool`, `sample_order`, `order_policy`,
`loadavg_before`, `loadavg_after`, `candidate`, `reference`, `aborted`, and
`abort_reason`.

Equivalence: old sources were extracted from `2b91f47c` with `git archive
2b91f47c bench` into `/tmp/hf-old-2k/bench/` and compared with the branch
modules. `python3 /tmp/check_2k.py` confirmed identical `inspect.signature` and
`__doc__` None for the 12-parameter script-visible `run_workload`; the partial's
bound callbacks and constant are identical to scoreboard's local objects in the
recorded order; scoreboard has no top-level `run_workload` definition; the
seven-script AST scan finds 0 top-level definitions of the 37 migrated names,
1 top-level `run_workload` definition (tool-overhead), and only `main` and
`parse_args` repeated across scripts; the old and new bodies match as ASTs after
callback renaming (15 statements), covering literal keys and key order, return
key order, provenance references, `record_failure` argument shapes, order and
pair strings, path patterns, and abort conditions; the scoreboard call site AST
matches with 12 positional arguments and the same provenance dict construction;
`--help` stdout, stderr, and exit 0 are byte-identical to `2b91f47c` (3,536
bytes stdout, 0 bytes stderr); and representative `parse_args` namespaces
match. `python3 /tmp/dry_2k.py` compared old and new modules with spied or
fixture-returning callbacks for `read_loadavg`, `time.monotonic`,
`run_process`, `read_text_if_exists`, `materialize_args`, `run_perf_sample`,
`run_gnu_time_sample`, `run_valgrind_trace`, `build_tool_block`,
`fill_workload_deltas`, `workload_argv_template`, and `record_failure`; it
produced byte-identical JSON results (35,274 compared bytes), failure lists,
abort states, and callback call logs across 11 scenarios: zero samples,
pre-aborted state, warmup success, warmup failure, sample success, external
failure with stderr read, per-workload deadline timeout before sample, timeout
before valgrind, perf parse failure, GNU-time failure, and valgrind parse
failure. No real perf, GNU time, valgrind, or benchmark workload ran.

Gates: `python3 -m py_compile bench/*.py` exited 0. `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 202 imports: 195 stdlib, 7 local)`. `python3
test/test_python_imports.py bench` exited 0 with `passed: python standard-library
import gate (8 files, 124 imports: 117 stdlib, 7 local)`. `python3
test/test_probe_definitions.py` exited 0 with `ok: automatic-unit report probes
use stable sleep workloads`. `git diff --check` exited 0. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files, 126 links, 105 anchors; 27 help options, 30 documented options, 3 documented exceptions; 27 long options, 17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`make clean && make build && make test` exited 0 in 70.79 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact,
including `passed: leak audit (11 cases)`, PTY style and progress rendering,
install, plot, runtime dependency, R2, the 318-probe differential (`231 match,
83 diverge, 4 unavailable, 0 nondeterministic`), and documentation verification.

Artifact, binary, and ledger hashes are unchanged from `2b91f47c`: all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), including
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and performance profile
`4ddd211375df70476cdf813aeccc1654420afd92ee9212c9baf5842ef64dabfd`;
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`27cbad4801251132f57d73bae101f4c99fac17513b1df61e63329088e22e6d76`.
`STATE.md` records the PR #64 through PR #74 rows (PR #74 merge
`4bca3288ab29cbb229cbc7bc5b6f017427fb12b7`, reviewed
`3b036fe05d6b79ad1d788073906f1a24aa862a48`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #74 post-merge `main` CI: merge CI success 160 s run / 151 s
job; ledger CI success 148 s run / 140 s job. F19 remains open with 37 of 38
helper names migrated and `run_workload` partially migrated (3 of 4
occurrences); F10 remains open with the read-only `STATE.md` pointer updated to
the PR #64 through PR #74 rows, merge
`4bca3288ab29cbb229cbc7bc5b6f017427fb12b7` (reviewed
`3b036fe05d6b79ad1d788073906f1a24aa862a48`), sha256
`27cbad4801251132f57d73bae101f4c99fac17513b1df61e63329088e22e6d76`,
`Decisions: None`, and `Open findings: None`; F20 is unchanged.

## Phase 1 increment 2l record: run_workload for tool-overhead moved to bench_common

This increment ran on branch `phase-1-increment-2l-bench-helpers` from `main`
at `35e8c06f1c80af9909cd3f92ec70e2116a23be02`. Changed files:
`bench/bench_common.py`, `bench/tool-overhead-linux-x86_64.py`,
`docs/FINDINGS.md`, `docs/measurement.md`, and `docs/hyperfine-parity-plan.md`.
No product source, test, workflow, artifact, binary, `STATE.md`, `bench/*.json`,
forbidden bench script, or R2 gate file changed. `bench/bench_common.py` added
`run_workload_tool_overhead` and changed `describe_binary_adopted_build` to call
shared `parse_stripped_state` because the baseline module no longer binds that
attribute. Tool-overhead's script-visible `run_workload` is a
`functools.partial` binding `make_direct_residual`,
`make_shell_residual_record`, `parse_csv_report`, `parse_time_report`,
`record_failure`, `run_bounded_invocation`, `summarize_metrics`,
`EXTERNAL_METRICS`, `TOOL_PROCESS_METRICS`, `DIRECT_RESIDUAL_METRICS`,
`GNU_TIME_PATH`, `RESIDUAL_LABEL`, and `SHELL_NON_SEPARABLE_REASON`, with
`__doc__ = None`. No local `FunctionDef` or `ClassDef` named `run_workload`
remains in tool-overhead, `main` and `parse_args` stay local, and tool-overhead
pruned `order_for_index`, `order_name`, `read_loadavg`, and `workload_argv`
after the move. `bench_common.py` added no imports; unused-import and
unresolved-name scans find zero for `bench_common.py` and tool-overhead;
`bench_common.py` ends with a trailing newline; no stdlib symbol was re-exported
through `bench_common.py`.

Exact tool-overhead shape preserved: `run_workload(workload: dict, tools:
dict[str, Path], args: argparse.Namespace, environment: dict[str, str], tmpdir:
Path, deadline: float, failures: list[dict], abort_state: dict) -> dict` with
`__doc__` None. The implementation keeps the block and return key orders,
policy and error strings, two-invocation external wait4/CSV and `/usr/bin/time`
flow, failure entries, abort conditions and reasons, direct and shell residual
callbacks, `summarize_metrics` and lambda extractors, and `loadavg_before` and
`loadavg_after` wiring. The unchanged call site still passes eight positional
arguments.

Equivalence: old sources were extracted from `35e8c06f` with `git archive
35e8c06f bench` into `/tmp/hf-old-2l/bench/` and compared with the branch
modules. `python3 /tmp/check_2l.py` confirmed identical `inspect.signature` and
`__doc__` None for the 8-parameter script-visible `run_workload`; the 13
partial arguments are identical to tool-overhead's local callbacks/constants
and tool-overhead-specific `bench_common` aliases in the recorded order;
tool-overhead has no top-level `run_workload` definition; the old and new
bodies match as ASTs after callback/constant renaming, including literal key
orders, strings, failure entries, abort conditions, extractors, and provenance
wiring; the call site AST matches with eight positional arguments; `--help`
stdout, stderr, and exit 0 match (2,213 bytes stdout, 0 bytes stderr); and
representative `parse_args` namespaces match. `python3 /tmp/dry_2l.py`
compared old and new modules with spied or fixture-returning callbacks for
`run_bounded_invocation`, `workload_argv`, `parse_csv_report`,
`parse_time_report`, `record_failure`, `make_direct_residual`,
`make_shell_residual_record`, `summarize_metrics`, `read_loadavg`,
`order_for_index`, and `order_name`; it produced byte-identical JSON results
(344,013 compared bytes), failure lists, abort states, and callback call logs
across 18 scenarios: zero samples, pre-aborted, direct and shell success with
two samples, external failure with and without abort, external timed-out and
deadline branches, external CSV parse failure, time invocation failure and
abort, time report exit-status/nonzero/ValueError/OSError/missing branches,
time CSV parse failure, and direct/shell residual and summary extractor
branches. No real perf, `/usr/bin/time`, valgrind, or benchmark workload ran.

Final F19 closure checks: all 38 helper names are implemented in
`bench/bench_common.py` (80 canonical or variant definitions across the
inventory); 0 top-level `FunctionDef` or `ClassDef` occurrences of those 38
names remain in the seven scripts; only `main` and `parse_args` are repeated
top-level definitions across the seven scripts (2 names, 14 occurrences: 7
each). Each of the seven scripts imports with `sys.dont_write_bytecode = True`,
has zero unresolved free or call names, and every `from bench_common import
...` name and every `partial` binding exists and is callable (accuracy 12
imports/5 partials, adopted-build 9/2, baseline 13/6, build-variants 10/2,
scoreboard 18/7, shell-cpu 18/8, tool-overhead 13/7). Baseline dynamic
attributes `collect_host` and `collect_toolchain` resolve and work with zero
arguments (returning 15-key and 2-key dicts), `collect_host_baseline`,
`collect_toolchain_baseline`, `run_command`, `version_record`,
`describe_binary`, and `collect_reference_provenance` resolve and work on
controlled fixtures, and the adopted-build `describe_binary` wrapper works with
the baseline module (12 keys). `--help` bytes and representative `parse_args`
namespaces match the `5a376cf3` pre-F19 baseline for all seven scripts, and 17
representative JSON/provenance fixture comparisons (`summarize`,
`instrument_description`, `record_failure`, `collect_candidate_provenance`,
and `collect_reference_provenance`) match old and new.

Accepted migration consequences: helper names that became unused in a script
after helper bodies moved to `bench_common.py` were pruned from script import
lists; observed missing original names per script are accuracy 8, adopted-build
0, baseline 8, build-variants 0, scoreboard 9, shell-cpu-separation 10, and
tool-overhead 14 (the 14 include the four 2l prunes `order_for_index`,
`order_name`, `read_loadavg`, and `workload_argv`, plus ten names pruned by
earlier increments). `functools.partial` bindings expose bound keyword or
positional parameters in `inspect.signature` (for `collect_reference_provenance`
the keyword-bound `run_command_fn` and `expected_reference_version` appear),
`collect_candidate_provenance` script aliases omit the `args` annotation, and
partial objects' `__doc__` is the partial type docstring rather than the
original function docstring; callable call forms, behavior, and `run_workload`
`__doc__ = None` are preserved.

Gates: `python3 -m py_compile bench/*.py` exited 0. `python3
test/test_python_imports.py` exited 0 with `passed: python standard-library
import gate (18 files, 202 imports: 195 stdlib, 7 local)`. `python3
test/test_python_imports.py bench` exited 0 with `passed: python standard-library
import gate (8 files, 124 imports: 117 stdlib, 7 local)`. `python3
test/test_probe_definitions.py` exited 0 with `ok: automatic-unit report probes
use stable sleep workloads`. `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 with 7 files, 128 links, 107 anchors; 27 help options,
30 documented options, 3 documented exceptions; 27 long options, 17 short
options, 8 man sections, 3 completions; and 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic). `git diff --check` exited 0. `make clean &&
make build && make test` exited 0 in 75 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
leak audit (11 cases)`, PTY style and progress rendering, install, plot, runtime
dependency, R2, the 318-probe differential (`231 match, 83 diverge, 4
unavailable, 0 nondeterministic`), and documentation verification.

Artifact, binary, and ledger hashes are unchanged from `35e8c06f`: all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`);
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; and
`STATE.md` sha256
`4d792c36e7e86f279db8e97f6e3a4e88a885ca49cb9639c7cc94c5035f024f51`.
`STATE.md` records the PR #64 through PR #75 rows (PR #75 merge
`03c0d4f2459bb6039afe5bec3816fcb901d98cbf`, reviewed
`08ffcc953fc0d27f63fd93462407c89520f983de`), `Decisions: None`, and `Open
findings: None`. No measurement workload reran. Expected CI change is about
0 s; observed PR #75 post-merge `main` CI: merge run `52555612156` success 151 s
run / 141 s job; ledger run `52555623977` success 151 s run / 142 s job. F19 is
closed; open findings are F4, F10, and F20, F3 remains deferred, F10 remains
open with the read-only `STATE.md` pointer updated to PR #64 through PR #75,
merge `03c0d4f2459bb6039afe5bec3816fcb901d98cbf` (reviewed
`08ffcc953fc0d27f63fd93462407c89520f983de`), sha256
`4d792c36e7e86f279db8e97f6e3a4e88a885ca49cb9639c7cc94c5035f024f51`,
`Decisions: None`, and `Open findings: None`; F20 and phase 2 are untouched.

## Phase 1 F20 decision record

Decision: the architect decision recorded 2026-12-29 accepts the documented
residual `unicode-width 0.2.2` sequence limit and closes F20. This increment is
documentation-only: no source, test, Makefile, bench script, binary, benchmark
artifact, or `STATE.md` change occurred.

Evidence:

- The pinned crate `unicode-width 0.2.2` in `/tmp/hf-ref-impl/Cargo.lock` has
  checksum `b4ac048d71ede7ee76d585517add45da530660ef4390e49b098733c6e897f254`,
  matching the cached `.crate`. Its generated `src/tables.rs` is 22,869 lines
  and 1,563,226 bytes, sha256
  `4c3e673da24634c269562ca4d3652b494542c78cafe56da69d23df9178adffd4`, and
  declares `pub const UNICODE_VERSION: (u8, u8, u8) = (17, 0, 0);`. Its
  generator `scripts/unicode.py` fetches Unicode 17.0.0 data files from
  `unicode.org` (DerivedCoreProperties.txt, UnicodeData.txt, emoji-data.txt,
  EastAsianWidth.txt, NormalizationTest.txt, emoji-variation-sequences.txt,
  emoji-test.txt); those data files are not present locally, and local Python
  3.14.11 `unicodedata.unidata_version` is `16.0.0`.
- Current `src/display_width_tables.inc` is 8,015 bytes, sha256
  `433a3cfc455ac68148a795070cefc7131eba37b4c5b2a38253da11991f8025c2`, with
  Unicode 16.0.0 data (122 East Asian W/F ranges, 368 Mn/Me/Cf ranges);
  `src/display_width.f90` is 255 lines, sha256
  `11f8256226c664962f15d8e84763c385047d1008cc0050f8e0cfb5c0d036226d`.
- The residual difference is limited to wrapped-row clear sequences on narrow
  terminals when progress display names or messages contain one of the listed
  unported sequences: CRLF, VS16 and emoji presentation, keycap and emoji
  modifier sequences, punctuation variation-selector pairs, script ligatures
  (Arabic, Buginese, Hebrew, Khmer, Kirat Rai, Lisu, Old Turkic, Tifinagh),
  `Prepend` characters outside the five prepended marks U+0605, U+070F, U+0890,
  U+0891, and U+08E2, and unassigned-property/data-version edge cases. ASCII,
  single-column, wide, combining, and family-ZWJ behavior matches the reference
  in the recorded 40-column PTY cases; no timing, statistics, export, report,
  artifact, or product dependency is affected, and no build or runtime
  dependency is added.
- Unchanged hashes: `bin/hyperfart` 398,416 bytes sha256
  `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
  `bin/hyperfart-plot` 212,696 bytes sha256
  `755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; all 19
  `bench/*.json` files (`sha256sum bench/*.json | sha256sum`)
  `8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`;
  `STATE.md` sha256
  `fc8f2a947a0bf3bfc321d01de19ea38ac6f2239416423e9bd26cdd63543df59c`.
- PR #76 post-merge `main` CI: merge run `52559579118` success 150 s run /
  142 s job; ledger run `52559592622` success 128 s run / 120 s job.

Rationale: full parity requires porting the whole `unicode-width 0.2.2`
reverse state machine (CRLF, emoji ZWJ/presentation/modifier/keycap/regional-
indicator/tag sequences, variation-selector and punctuation pairs, script
ligatures, `Prepend`, text-presentation cases, and unassigned-property
behavior) plus replacing the current Unicode 16 tables with the crate's
Unicode 17 tables. Partial rule porting without the full state machine and
matching data would create a narrower, less honest exception and require
revalidating all F7 behavior and binary-size effects. F20's closure criterion
explicitly allows an architect decision accepting the limit, and phase 2+ work
remains.

Files changed: `docs/FINDINGS.md`, `docs/measurement.md`,
`docs/hyperfine-parity-plan.md`, `docs/compatibility.md`, `docs/output.md`, and
`docs/usage.md`. No source or artifact refresh occurred; phase 2 remains
untouched and will refresh artifacts after any future source change. F10
remains open with the read-only `STATE.md` pointer updated to PR #64 through PR
#76 rows, merge `cbccfc75c892fb5ee6ea9c6f99bd8bcb9bb8a120` (reviewed
`f2500d24849c798a531423cfc6c5e883f4040b52`), sha256
`fc8f2a947a0bf3bfc321d01de19ea38ac6f2239416423e9bd26cdd63543df59c`,
`Decisions: None`, and `Open findings: None`. Expected CI change is about 0 s
(documentation-only; no source or workflow change).

Gates: `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7
files, 136 links, 115 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). `python3 test/test_python_imports.py` exited 0 with
`passed: python standard-library import gate (18 files, 202 imports: 195
stdlib, 7 local)`; `python3 test/test_python_imports.py bench` exited 0 with
`passed: python standard-library import gate (8 files, 124 imports: 117
stdlib, 7 local)`. `python3 test/test_probe_definitions.py` exited 0 with
`ok: automatic-unit report probes use stable sleep workloads`. `git diff
--check` exited 0. `make clean && make build && make test` exited 0 in 71 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, PTY style and progress
rendering, install, plot, runtime dependency, R2, the 318-probe differential
(`231 match, 83 diverge, 4 unavailable, 0 nondeterministic`), and documentation
verification. Binaries and artifacts remained unchanged after the build:
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`, all 19
`bench/*.json` files (`sha256sum bench/*.json | sha256sum`)
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`, and
`STATE.md` sha256
`fc8f2a947a0bf3bfc321d01de19ea38ac6f2239416423e9bd26cdd63543df59c`.

## Phase 2 claims record

This increment ran on branch `phase-2-increment-1-claims` from `main` at
`e11829bb04a45a784185ed6969fdec90b13acd75`. Changed files: `README.md`,
`docs/measurement.md`, `docs/FINDINGS.md`,
`docs/hyperfine-parity-plan.md`, and the new artifact
`bench/baseline-phase-2-current-tree-linux-x86_64.json`. No source, test,
Makefile, workflow, `bench/*.py`, historical `bench/*.json`, `STATE.md`,
`docs/usage.md`, or `docs/compatibility.md` change occurred.

The README `Measured record` section and `docs/measurement.md` `Current-tree
measurement record` section carry the measured claims from the current-tree
record: binary size (`bin/hyperfart` 398,416 bytes sha256 `395e9f09...` versus
reference 1,390,536 bytes sha256 `81e263a2...`, 992,120 bytes smaller, 28.65%
of reference size; whole shipped binary set 611,112 bytes, 43.95%, with the
comparison basis stated); scoreboard `264ac8d...` parent-instruction and wall
summary for ten workloads with n=10, 1 discarded warmup, sample standard
deviations, host, load, commands, build flags, candidate and reference
provenance, reference pin, and instrument limits; five export reductions
(parent instructions -11.47% to -28.64%, wall -5.30% to -7.91%) and
`debug_report` (-2.87% parent instructions, -14.63% wall); and the retained
no-superiority limits for GNU time peak RSS (F17), loader-dominated startup
(F2/F16), export parent syscall counts (F15), shared-host and Linux x86_64
scope, and instrument limits. Historical F12 and F13 records remain intact.
The claims apply to the recorded binaries, workloads, host, and conditions and
are not general superiority claims.

Current-tree baseline refresh: `python3 bench/baseline-linux-x86_64.py
--output bench/baseline-phase-2-current-tree-linux-x86_64.json --samples 15
--warmup-invocations 2 --timeout-seconds 30 --max-total-seconds 300
--build-gate-result "make clean && make build && make test exited 0 in 75 s with
zero lines matching Warning:|Error:|:[0-9]+:[0-9]+: and all markers intact
(candidate 398,416 bytes sha256 395e9f09...)"` exited 0 in 26.08 s on a clean
worktree at `e11829bb04a45a784185ed6969fdec90b13acd75` and wrote
`bench/baseline-phase-2-current-tree-linux-x86_64.json`, 173,644 bytes, sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`, with
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, candidate 398,416 bytes sha256 `395e9f09...`, reference
1,390,536 bytes sha256 `81e263a2...`, `source_commit_matches_pin: true`,
`version_matches_expected: true`, `size_matches_expected: true`, and
`sha256_matches_expected: true`. Host, build flags, sampling, workload, and
instrument-limit details are recorded in the current-tree measurement record.
Historical baseline artifacts remain unchanged: `bench/baseline-final-tree-linux-x86_64.json`
sha256 `3e5faf0f...`, `bench/baseline-current-tree-linux-x86_64.json` sha256
`c732130d...`, `bench/baseline-linux-x86_64.json` sha256 `8db997a9...`, and
`bench/verification-baseline-linux-x86_64.json` sha256 `ad5b7c94...`.

Decision and verification: scoreboard `bench/scoreboard-linux-x86_64.json`
(264ac8d...), accuracy `bench/accuracy-linux-x86_64.json` (b696c5b5...), and
differential `bench/differential-linux-x86_64.json` (a257e75b..., 318 probes:
231 match, 83 diverge, 4 unavailable, 0 nondeterministic) already match
candidate `395e9f09...` and current source in their provenance; no scoreboard,
accuracy, or differential refresh was run and their hashes are unchanged. The
baseline refresh was required because `bench/baseline-final-tree-linux-x86_64.json`
records commit `c4c9f03...` with candidate 390,192 bytes sha256 `66b3a36a...`.

Gates after the documentation edits: `make clean && make build && make test`
exited 0 in 71 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`
and all markers intact (leak audit 11 cases, PTY style and progress rendering,
install, plot, runtime dependency gate, R2, 318-probe differential, and
documentation verification). `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 with 7 files, 155 links, 131 anchors; 27 help
options, 30 documented options, 3 documented exceptions; 27 long options, 17
short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_python_imports.py` exited 0 with `18 files, 202 imports: 195 stdlib,
7 local`; `python3 test/test_python_imports.py bench` exited 0 with `8 files,
124 imports: 117 stdlib, 7 local`; `test/test_python_imports.py` is unchanged.
`python3 test/test_probe_definitions.py` exited 0 with `ok: automatic-unit
report probes use stable sleep workloads`. `git diff --check` exited 0.
Binaries, artifacts, and `STATE.md` remained unchanged after the final gates:
`bin/hyperfart` 398,416 bytes sha256 `395e9f09...`, `bin/hyperfart-plot`
212,696 bytes sha256 `755425ce...`, scoreboard `264ac8d...`, accuracy
`b696c5b5...`, differential `a257e75b...`, baseline artifacts `3e5faf0f...`,
`c732130d...`, `8db997a9...`, `ad5b7c94...`, and new baseline `80be6206...`;
`STATE.md` sha256 `3bee6391...`.

CI: post-merge `main` CI for PR #77 merge commit
`accb5ec3ffe9f16e173a5939487ed367d22344e1` was success at 125 s run / 119 s test
job; the ledger commit `e11829bb04a45a784185ed6969fdec90b13acd75` run was still
in progress at verification time. Expected CI change for this increment is
about 0 s because there is no product source, test behavior, or workflow
change. `STATE.md` remains read-only and records the PR #64 through PR #77 rows
(PR #77 merge `accb5ec3ffe9f16e173a5939487ed367d22344e1`, reviewed
`a873b3c061e8a5f993cf5ebf13e18b387aa27691`), `Decisions: None`, and `Open
findings: None`; F10 remains open, F4 remains open, F3 remains deferred, and all
other findings statuses are unchanged.

## Phase 3 increment 1 record: statistics property tests

This increment ran on branch `phase-3-increment-1-statistics-properties` from
`main` at `1d7b18d1468054332727040e08b71683ef84814a`. Changed files:
`test/test_statistics.f90`, `test/test_plot.f90`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
Makefile, workflow, other test file, `bench/*.py`, `bench/*.json`, `bin/`,
`doc/`, or `STATE.md` change occurred; all existing assertions in the two test
programs are unchanged.

`test/test_statistics.f90` adds `test_statistics_properties` with four helper
checks using fixed integer(int64) LCG seeds and explicit `mod`; no intrinsic
random seed, clock, date, environment, file, subprocess, or network call is
used. The LCG is
`seed = mod(1103515245_int64 * seed + 12345_int64, 2147483648_int64)`.

- Confidence intervals and `t_critical_95`: 126 seeded samples across seeds
  `123456789` and `987654321` for n=2..64 check validity, `lower <= mean <=
  upper`, midpoint equals mean, and width `2 * t_critical_95(n-1) *
  sample_stddev / sqrt(n)`; width scales by 2.5 under sample scale 2.5 and
  bounds shift by 3.5 under sample translation 3.5; n=0 and n=1 remain invalid
  with zero bounds. The df 1..30 table strictly decreases and stays above the
  normal 95% critical value `1.959963984540054`; the df grid 31, 40, 60, 120,
  300 strictly decreases and stays above that value; df=300 matches the
  independent Student-t critical value `1.967903011261107` within `1e-3`; and
  df=1000000 converges to the normal value within `1e-5`.
- Cohen's d: 64 seeded pairs with sizes 2..32 check validity, anti-symmetry,
  translation invariance with shift 4.25, positive scale invariance with
  factor 2.75, sign agreement with the mean difference, and increased
  magnitude after a 2.0 separation shift; empty, n<2, and zero pooled-variance
  cases remain invalid with d=0.
- Outlier detection: seeded samples of sizes 0..128 for seeds `135791357` and
  `246802468` plus deterministic ties, mixed negative/large, large-offset,
  all-zero, and constant fixtures check count bounds, zscore lengths, and
  agreement with an in-test reference insertion sorter, median, MAD with
  epsilon replacement, and threshold `1.4826 * 10.0`; translation 3.5 and
  scale 2.25 leave counts, initial flags, and zscores invariant on
  non-degenerate MAD fixtures; the signed threshold formula, optional
  precomputed median calls, and bitwise unchanged inputs are checked.

`test/test_plot.f90` adds `test_welch_properties`, `test_beta_properties`, and
`test_summary_properties` with fixed integer(int64) LCG seeds and no
environment or clock dependence.

- Welch and Student-t: 128 seeded pairs from seed `777001337` with n1,n2=2..40
  check validity, `t(A,B) = -t(B,A)`, symmetric df and p, df bounds
  `min(n1-1,n2-1) <= df <= n1+n2-2`, `0 <= p <= 1`, and common translation
  (3.25) and positive scaling (2.5) invariance; equal-mean fixtures give t=0
  and p=1; empty, constant, NaN, and infinite inputs keep the invalid or
  zero-p behavior asserted by these assertions. Student-t grid values
  t=0.1..5.0 and df=0.5..30 check bounds, symmetry, strict decrease with |t|,
  non-increase with df at fixed positive |t|, p(0,df)=1, closed forms for
  df=1 (`1 - (2/pi) atan t`), df=2 (`1 - t / sqrt(t^2 + 2)`), and df=4
  (`1 - 1.5 s + 0.5 s^3` with `s = t / sqrt(4 + t^2)`), and five additional
  references computed from a standalone Python incomplete-beta implementation;
  64 seeded positive t/df pairs from seed `777001337 + 91` check the same
  symmetry and monotonicity directions.
- Incomplete beta: a deterministic grid of seven x values in (0,1) and eight
  positive (a,b) pairs including half-integers and (25,15) and (100,50) check
  values in [0,1], the symmetry `I_x(a,b) + I_{1-x}(b,a) = 1` within `1e-9`,
  and nondecreasing values in x; x<=0 returns 0, x>=1 returns 1, and invalid
  a/b values return 0.
- Summary: 32 seeded samples from seed `864200975` with sizes 2..32 check
  translation (7.5) and positive scale (2.5) invariants for count, ci_valid,
  outliers, mean, median, stddev, minimum, maximum, and CI bounds.

Measured runtime and gates: before the test edits, `make clean && make build &&
make test` exited 0 in 74.21 s; after the test edits it exited 0 in 71.28 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all existing
markers intact, including `passed: statistics and outliers`, `passed: plot
json, statistics, welch, and render tests`, `passed: leak audit (11 cases)`,
PTY progress rendering, install checks, `passed: hyperfart-plot cli tests`,
`passed: runtime dependency gate (2 binaries, 25 product source files, ...)`,
`passed: python standard-library import gate (18 files, 202 imports: 195
stdlib, 7 local)`, the 318-probe differential (`231 match, 83 diverge, 4
unavailable, 0 nondeterministic`), and documentation verification. Ten-run
subprocess timing gave test_statistics mean 0.008798 s versus 0.000680 s before
and test_plot mean 0.001806 s versus 0.001506 s before, an added mean runtime
of 8.4 ms, below the run-to-run variation of the full suite.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
155 links, 131 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_python_imports.py` exited 0 with `18 files, 202 imports: 195
stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0 with `8
files, 124 imports: 117 stdlib, 7 local`;
`python3 test/test_probe_definitions.py` exited 0; and `git diff --check`
exited 0.

Unchanged hashes remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`, the 19
pre-existing `bench/*.json` files (`sha256sum bench/*.json` excluding
`bench/baseline-phase-2-current-tree-linux-x86_64.json` piped to `sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), the
phase 2 baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
`80be6206...`, scoreboard `264ac8d...`, accuracy `b696c5b5...`, differential
`a257e75b...`, and `STATE.md` sha256
`8eeb24a1eacc907e8e5e16327b8f4b973d88e6061f1224eaed29c3dc6abace9e`.
`git diff --name-only` lists only the five changed files. No probe or
differential artifact refresh was required because no product behavior or
source changed.

Read-only F10 pointer: `STATE.md` at `main`
`1d7b18d1468054332727040e08b71683ef84814a` records the PR #64 through PR #78
rows (PR #78 merge `bff0369a4a54af6fd4a0fb0e56bd673059e49c91`, reviewed
`33a05c77917398cb3d03a5b01ade911e0886096d`), `Decisions: None`, and `Open
findings: None`, with sha256
`8eeb24a1eacc907e8e5e16327b8f4b973d88e6061f1224eaed29c3dc6abace9e`; re-checked
read-only in phase 3 increment 1. F10 remains open, F4 remains open, F3 remains
deferred, and all other finding statuses are unchanged; `STATE.md` is not
edited.

Deferred to later phase 3 increments: signal handling and exit codes beyond
the existing child-signal, `--ignore-failure`, and CLI cases; environment and
locale independence across `LANG`, `LC_ALL`, and `LC_NUMERIC`; additional
shell-syntax edge cases such as heredocs, backticks, command substitutions, and
deeper nesting; additional malformed-input and error-diagnostic matrices for
CLI parameters, exports, plot JSON, invalid bytes or paths, and very large
inputs; remaining export and console round-trip paths including styles,
multi-command parameter exports, debug-mode console/export, and error paths;
and differential reference-defect or quirk decisions and probe changes.
Expected CI change is about 0-2 s from adding checks to existing test binaries
with no source or workflow change; recent Ubuntu CI jobs ran 127-149 s against
the 30-minute timeout.

## Phase 3 increment 2 record: environment and locale independence tests

This increment ran on branch `phase-3-increment-2-locale-independence` from
`main` at `b07346a5ac7c4c1f5b1f7a871eadb7ae5d60b66b`. Changed files:
`test/test_locale_independence.py`, `Makefile`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
workflow, other test file, `bench/*.py`, `bench/*.json`, `bin/`, `doc/`, or
`STATE.md` change occurred. The new script uses only the Python standard
library (`json`, `pathlib`, `re`, `subprocess`, `sys`, `tempfile`) and
`subprocess.run` with explicit environments, bytes capture, `timeout=30`, and
one `tempfile.TemporaryDirectory` per script run. The `Makefile` adds one
`test:` line invoking the script with both binary paths.

The environment matrix uses complete environment dictionaries and does not
skip cases based on installed locale data. Every variant is `c` with the
listed changes: `c` has `PATH=/usr/bin:/bin`, `HOME=<fixed temp home>`,
`LANG=C`, `LC_ALL=C`, `TZ=UTC`, `TERM=dumb`; `minimal` is `{}`;
`minimal_no_path` has `PATH=/nonexistent`; `c_utf8` sets `LC_ALL=C.UTF-8` and
`LANG=C.UTF-8`; `lc_all_de` sets `LC_ALL=de_DE.UTF-8` and `LANG=de_DE.UTF-8`;
`lc_all_fr` sets `LC_ALL=fr_FR.UTF-8` and `LANG=fr_FR.UTF-8`; `lang_de` omits
`LC_ALL` and `LC_NUMERIC` and sets `LANG=de_DE.UTF-8`; `lc_numeric_de` omits
`LC_ALL`, sets `LANG=C`, and sets `LC_NUMERIC=de_DE.UTF-8`;
`lc_all_c_numeric_de` sets `LC_ALL=C`, `LC_NUMERIC=de_DE.UTF-8`, and
`LANG=de_DE.UTF-8`; `tz_auckland` sets `TZ=Pacific/Auckland`.

The script defines six check groups and prints one `ok:` line per group:

- Version and help: for all ten environments including `minimal`, `--version`
  and `--help` exit 0 with empty stderr and byte-identical stdout across
  environments; `--version` is `hyperfart 0.1.0\n` and `--help` starts with
  the description and `Usage: hyperfart [OPTIONS] <command>...` heading and
  contains the `-V, --version` option.
- Debug report and five exports: for all ten environments, `--debug-mode
  --warmup 1 --runs 2 --style full` with `--export-json`, `--export-csv`,
  `--export-markdown`, `--export-asciidoc`, and `--export-orgmode` on
  `sleep 0.123` exits 0 with empty stderr; stdout and the CSV, Markdown,
  AsciiDoc, and org-mode files are byte-identical to `c`; JSON objects are
  equal to `c` after deleting `metadata.start_time`; raw JSON bytes are equal
  after replacing only the `start_time` string with a sentinel; `start_time`
  matches `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$`; JSON contains measurement
  value `0.123`; CSV and markup contain no comma-decimal rendering of the
  command or values (`sleep 0,123`, `0,123`, and `123,0` in markup); and
  stdout contains `123.0 ms`.
- Parameter scan and substitutions: for all ten environments, `--debug-mode
  --warmup 0 --runs 1 --parameter-scan d 0.1 0.3 --parameter-step-size 0.1`
  with the five exports on `sleep {d}` exits 0 with empty stderr; stdout and
  CSV, Markdown, AsciiDoc, and org-mode bytes are identical across
  environments; JSON objects are equal after removing `metadata.start_time`;
  commands are `sleep 0.1`, `sleep 0.2`, `sleep 0.3`; parameter values are
  `"0.1"`, `"0.2"`, `"0.3"`; and no output contains comma-decimal parameter
  or command values.
- Numeric parsing and diagnostics: for all ten environments, five cases exit
  1 with empty stdout and identical stderr bytes across environments:
  `--min-benchmarking-time 0,5 -r 1 true` and `--debug-mode -r 1 'sleep
  0,123'` contain `invalid float literal`; `--parameter-scan d 0,1 0,3
  --debug-mode -r 1 'sleep {d}'` contains `Invalid decimal`; a debug-mode
  `--export-json` to a fixed missing directory contains `Could not create
  export file` and `os error 2`; and `--input` on a fixed missing path with
  `-r 1 /bin/true` contains `does not exist`.
- Child locale pass-through: for `c`, `lc_all_de`, `lc_all_fr`, `lang_de`,
  `lc_numeric_de`, `lc_all_c_numeric_de`, and `c_utf8`, an executable
  `/bin/sh` script that prints `LC_ALL`, `LANG`, `LC_NUMERIC`, and `TZ` with
  explicit unset markers runs under `--shell=none --show-output -r 1`; the
  child lines equal the environment dictionary values with unset markers and
  the report contains `Benchmark 1`. One `-S` shell-mode case under
  `lc_all_de` asserts the same values.
- Plot locale independence: `hyperfart-plot --parametrized <scan.json>` and
  `hyperfart-plot <scan.json>` on the generated parameter-scan JSON exit 0
  with empty stderr and byte-identical stdout under `c`, `minimal_no_path`,
  `lc_all_de`, `lc_all_fr`, `lang_de`, and `lc_numeric_de`; the summary case
  contains `Command 1: sleep 0.1` and both outputs contain no comma-decimal
  numeric value.

Measured runtime and gates: `python3 test/test_locale_independence.py
./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 0.11 s and printed six `ok:`
lines. `make clean && make build && make test` exited 0 in 75.79 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all existing markers
intact, including `passed: statistics and outliers`, `passed: plot json,
statistics, welch, and render tests`, `passed: leak audit (11 cases)`, PTY
progress rendering, install checks, `passed: hyperfart-plot cli tests`,
`passed: runtime dependency gate (2 binaries, 25 product source files, ...)`,
`passed: python standard-library import gate (19 files, 208 imports: 201
stdlib, 7 local)`, the 318-probe differential (`231 match, 83 diverge, 4
unavailable, 0 nondeterministic`), and documentation verification.
`python3 test/test_python_imports.py` exited 0 with `19 files, 208 imports:
201 stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0
with `8 files, 124 imports: 117 stdlib, 7 local`;
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
155 links, 131 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic);
`python3 test/test_probe_definitions.py` exited 0; and `git diff --check`
exited 0.

Unchanged hashes remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`, the 19
pre-existing `bench/*.json` files (`sha256sum bench/*.json` excluding
`bench/baseline-phase-2-current-tree-linux-x86_64.json` piped to `sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), the
phase 2 baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
`80be6206...`, scoreboard `264ac8d...`, accuracy `b696c5b5...`, differential
`a257e75b...`, and `STATE.md` sha256
`aa85bb851b7ede02a4c142fc9be4071e9397a952dc2102e60fd970f5b9bf9249`.
`git diff --name-only` lists only the five changed files. No probe or
differential artifact refresh was required because no product behavior or
source changed.

Read-only F10 pointer: `STATE.md` at `main`
`b07346a5ac7c4c1f5b1f7a871eadb7ae5d60b66b` records the PR #64 through PR #79
rows (PR #79 merge `7e0d1713e95b0e0bc53515153772cce370c1411a`, reviewed
`f0a0b647bbf926ad0c1ba6450c8cff296866939a`), `Decisions: None`, and `Open
findings: None`, with sha256
`aa85bb851b7ede02a4c142fc9be4071e9397a952dc2102e60fd970f5b9bf9249`; re-checked
read-only in phase 3 increment 2. F10 remains open, F4 remains open, F3 remains
deferred, and all other finding statuses are unchanged; `STATE.md` is not
edited.

This record also applies the PR #79 wording cleanup in the phase 3 increment 1
record in both documents: the outlier fixture list now reads "ties, mixed
negative/large, large-offset, all-zero, and constant fixtures", matching the
five fixtures in `test/test_statistics.f90`, and the Welch input sentence now
reads "empty, constant, NaN, and infinite inputs keep the invalid or zero-p
behavior asserted by these assertions".

Deferred to later phase 3 increments: parent-process signal tests, which
mostly pin default termination behavior that the pinned reference also
implements with no signal handler; shell-syntax unit vectors for heredocs,
backticks, and command substitutions; malformed-input and export/console
round-trip matrices beyond the coverage in `test_cli.f90`, `test_cli.sh`,
`test_export.f90`, `test_export_roundtrip.py`, `test_streams.py`, and
`test_hyperfart_plot.py`; and differential reference-defect decisions.
Expected CI change is about 1-4 s added to the Linux job from one new Python
script with bounded subprocess calls, well below the 30-minute job timeout and
below the 80% threshold; recent Ubuntu CI jobs ran 106-137 s job time.

PR #79 was reviewed at commit `f0a0b647bbf926ad0c1ba6450c8cff296866939a` and
merged as `7e0d1713e95b0e0bc53515153772cce370c1411a`; post-merge `main` CI for
that merge and the ledger commit `b07346a5ac7c4c1f5b1f7a871eadb7ae5d60b66b`
was success. The active F10 pointers were updated to record the PR #79 row and
`STATE.md` sha256 `aa85bb851b7ede02a4c142fc9be4071e9397a952dc2102e60fd970f5b9bf9249`.

## Phase 3 increment 3 record: shell-syntax edge cases and match decisions

This increment ran on branch `phase-3-increment-3-shell-syntax-edge` from
`main` at `2626268f5eb79432beb62de19b6bdf38da274164`. Changed files:
`test/test_shell_syntax.f90`, `test/test_shell_syntax_edge.py`, `Makefile`,
`docs/FINDINGS.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No product source, workflow, other test file,
`bench/`, `bin/`, `doc/`, historical artifact, or `STATE.md` change occurred;
all existing assertions in `test/test_shell_syntax.f90` are unchanged.

`test/test_shell_syntax.f90` adds 32 vectors (6 assignment and 26 operator)
before the existing failure check, for 99 assertions total. Notation below:
`nl` is line feed, `tab` is tab, and `cr` is carriage return.

- Assignment vectors: `'\' + nl + ' A=1 command'` true;
  `A='hello` + nl + `world' command` true; `A=1` + nl + `B=2 command` true;
  `A` + nl + `=1 command` false; `A` + tab + `=1 command` false;
  `char(195) // char(169) // '=1 command'` false.
- Command substitution and arithmetic vectors:
  `echo $(echo a && echo b)` -> `&&`; `echo $(echo a || echo b)` -> `||`;
  `echo $(echo a | cat)` -> `|`; `echo $(echo a > out)` -> `>`;
  `echo $(echo $(echo a && echo b))` -> `&&`;
  `echo $(echo "a && b")` -> none; `echo $(echo 'a && b')` -> none;
  `echo $(echo a \&\& b)` -> none; `echo $((1 + 2))` -> none;
  `echo $((1 && 2))` -> `&&`; `echo $(echo a; echo b)` -> none.
- Backtick vectors: `` echo `true && false` `` -> `&&`;
  `` echo `true || false` `` -> `||`; `` echo `echo "a && b"` `` -> none;
  `` echo `echo 'a && b'` `` -> none; `` echo `echo \&\&` `` -> none.
- Heredoc vectors: `cat <<EOF` + nl + `hello && echo bad` + nl + `EOF` -> `&&`;
  `cat <<EOF` + nl + `hello | grep h` + nl + `EOF` -> `|`;
  `cat <<'EOF'` + nl + `hello` + nl + `EOF` -> none.
- Subshell and brace group vectors: `(echo a && echo b)` -> `&&`;
  `{ echo a && echo b; }` -> `&&`; `{ echo a; echo b; }` -> none.
- Nesting, quote, and continuation vectors:
  `echo "$(printf '%s' 'a && b')"` -> none;
  `echo "$(echo "a && b")"` -> `&&`;
  `echo a \` + nl + `\` + nl + ` && b` -> `&&`;
  `echo a` + cr + nl + `&& b` -> `&&`.

`test/test_shell_syntax_edge.py` uses only the standard-library imports
`pathlib`, `subprocess`, `sys`, and `tempfile`, accepts the binary path as its
one argument, runs in a temporary directory with `timeout=30`, defines
`run(args)` and `child_lines(...)`, makes 35 subprocess calls with `-r 1 -w
0`, sleeps nowhere, and makes no timing or memory assertions. It prints one
`ok:` line per group and exited 0 in 0.36 s. The groups and exact cases are:

- Guard rejection (12 cases): for each `(command, operator)` pair, exit 1,
  empty stdout, and stderr equal to `Error: Command '<command>' contains
  unquoted shell syntax ('<operator>').\nExplicitly choose how to execute
  it:\n  -S / --shell=default  Interpret shell syntax.\n  -N / --shell=none
  Run directly, passing '<operator>' as a literal argument.\n`; the pairs are
  (`echo $(echo a && echo b)`, `&&`), (`echo $(echo a || echo b)`, `||`),
  (`echo $(echo a | cat)`, `|`), (`echo $(echo a > out)`, `>`),
  (`echo $(echo $(echo a && echo b))`, `&&`),
  (`` echo `echo a && echo b` ``, `&&`),
  (`` echo `true || false` ``, `||`), (`(echo a && echo b)`, `&&`),
  (`{ echo a && echo b; }`, `&&`),
  (`cat <<EOF` + nl + `hello && echo bad` + nl + `EOF`, `&&`),
  (`cat <<EOF` + nl + `hello | grep h` + nl + `EOF`, `|`), and
  (`echo "$(echo "a && b")"`, `&&`); the redirect target `out` does not exist
  after the runs.
- Direct-mode literal and no-guard cases (7 cases): exit 0 with no guard for
  `echo $(printf hi)` -> `$(printf hi)`; `` echo `printf hi` `` ->
  `` `printf hi` ``; `echo $((1+2))` -> `$((1+2))`;
  `echo $(echo a; echo b)` -> `$(echo a; echo b)`;
  `echo $(echo "a && b")` -> `$(echo a && b)`; and
  `` echo `echo "a && b"` `` -> `` `echo a && b` ``. For
  `cat <<'EOF'` + nl + `hello` + nl + `EOF`, exit 1, nonempty stderr, no
  `Benchmark` in stdout, a nonempty child-error prefix before `Error: Command
  'cat <<'EOF'\nhello\nEOF'`, and the `terminated with non-zero exit code
  <N> in the first benchmark run.` diagnostic in stderr.
- `-N` and `--shell=none` bypass (4 cases): exit 0 with literal output for
  `-N` with `echo $(echo a && echo b)` -> `$(echo a && echo b)`, `-N` with
  `` echo `echo a && echo b` `` -> `` `echo a && echo b` ``, `--shell=none`
  with `echo $(printf hi)` -> `$(printf hi)`, and `--shell=none` with
  `` echo `printf hi` `` -> `` `printf hi` ``.
- `-S` shell execution (11 cases): exit 0 with child lines before
  `Benchmark 1:` equal to: `` echo `printf hi` `` -> `hi`;
  `echo $(printf hi)` -> `hi`; `echo $((1+2))` -> `3`;
  `cat <<EOF` + nl + `heredoc-line` + nl + `EOF` -> `heredoc-line`;
  `cat <<EOF` + nl + `hello && echo bad` + nl + `EOF` -> `hello && echo bad`;
  `cat <<'EOF'` + nl + `quoted && $(literal)` + nl + `EOF` ->
  `quoted && $(literal)`; `(echo left; echo right)` -> lines `left` and
  `right`; `{ echo a && echo b; }` -> lines `a` and `b`;
  `echo "$(printf '%s' "$(printf nested)")"` -> `nested`;
  `echo "$(printf '%s' 'a && b')"` -> `a && b`; and
  `echo 'a` + nl + `&&` + nl + `b'` -> lines `a`, `&&`, and `b`.
- `--shell=default` alias (1 case): `echo $(printf alias)` -> `alias`.

Measured runtime and gates: `python3 test/test_shell_syntax_edge.py
./bin/hyperfart` exited 0 in 0.36 s and printed five `ok:` lines covering 35
cases. `./bin/test_shell_syntax` exited 0 with 99 `ok:` assertions and
`passed: shell syntax guard`. `make clean && make build && make test` exited
0 in 71.82 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and
all existing markers intact, including `passed: statistics and outliers`,
`passed: plot json, statistics, welch, and render tests`, the six locale
`ok:` lines, `passed: progress rendering helpers`, `ok: pty progress
rendering, phases, widths, and visibility`, `passed: leak audit (11 cases)`,
`passed: install target checks`, `passed: hyperfart-plot cli tests`,
`passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 212 imports: 205 stdlib, 7 local)`,
the 318-probe differential (`231 match, 83 diverge, 4 unavailable, 0
nondeterministic`), and documentation verification. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files, 155
links, 131 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_python_imports.py` exited 0 with `20 files, 212 imports:
205 stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0
with `8 files, 124 imports: 117 stdlib, 7 local`; `python3
test/test_probe_definitions.py` exited 0; and `git diff --check` exited 0.

Unchanged hashes remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`, the 19
pre-existing `bench/*.json` files (`sha256sum bench/*.json` excluding
`bench/baseline-phase-2-current-tree-linux-x86_64.json` piped to `sha256sum`
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`), the
phase 2 baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
`80be6206...`, scoreboard `264ac8d...`, accuracy `b696c5b5...`, differential
`a257e75b...`, and `STATE.md` sha256
`147fddcb312b39b2040db5bc1a42dfec290db9e12f78ee2a372b1e5a080c9dcf`.
`git diff --name-only` lists only the seven changed files. No probe or
differential artifact refresh was required because no product behavior or
source changed.

Read-only F10 pointer: `STATE.md` at `main`
`2626268f5eb79432beb62de19b6bdf38da274164` records the PR #64 through PR #80
rows (PR #80 merge `1fe8662061368144a3bab51ff8cb77f3bb99b8c5`, reviewed
`afb810a9665479ad655453ccacb50baebbade964`), `Decisions: None`, and `Open
findings: None`, with sha256
`147fddcb312b39b2040db5bc1a42dfec290db9e12f78ee2a372b1e5a080c9dcf`; re-checked
read-only in phase 3 increment 3. F10 remains open, F4 remains open, F3
remains deferred, and all other finding statuses are unchanged; `STATE.md` is
not edited.

Match decisions: the scanner and shell-mode cases match the pinned hyperfine
2.0.0 reference binary on every checked case; no beat decisions were
recorded. The same script exited 0 against
`/tmp/hf-ref-impl/target/release/hyperfine`. The differential report was not
refreshed and no probe changed because no product behavior or probe changed.

`docs/compatibility.md` adds the shell-syntax scanner scope and match-decision
entry under `Parameters, names, shells, and guards` with no new links or
anchors; documentation verification counts are unchanged. The PR #80 review
reflow is applied to the phase 3 increment 1 record in both documents: the
outlier fixture sentence no longer orphans `scale 2.25 leave counts,`, and the
Welch input sentence wraps the overlong Student-t grid line, with wording
unchanged.

PR #80 merged as `1fe8662061368144a3bab51ff8cb77f3bb99b8c5`; post-merge
`main` CI was success for the merge commit run `52572646543` (created
`17:15:33Z`, completed `17:18:09Z`, 156 s run; job `test (ubuntu-latest)`
started `17:15:51Z`, completed `17:18:09Z`, 138 s job) and the ledger commit
`2626268f5eb79432beb62de19b6bdf38da274164` run `52572660793` (created
`17:15:38Z`, completed `17:18:10Z`, 152 s run; job `test (ubuntu-latest)`
started `17:15:46Z`, completed `17:18:10Z`, 144 s job). The active F10
pointers were updated to record the PR #80 row and `STATE.md` sha256
`147fddcb312b39b2040db5bc1a42dfec290db9e12f78ee2a372b1e5a080c9dcf`.

Deferred: the PR #80 review noted a theoretical locale export-loop path-reuse
gap in `test/test_locale_independence.py`; that file is out of scope for this
increment and is not edited. Remaining phase 3 categories are malformed-input
and error-diagnostic matrices, export and console round-trip paths,
parent-process signal tests, and differential reference-defect decisions.
Expected CI change is about 1-3 s added to the Linux job from the new Python
script and unit vectors; recent Ubuntu CI jobs ran 137-144 s job time, below
the 30-minute timeout and 80% threshold. The first PR CI run failed on Ubuntu
because the system `cat` returned child exit code 3 for the three missing file
arguments while the local system `cat` returned 1, and the script initially
pinned `1` in the reference diagnostic; the script now asserts a nonempty
numeric child exit code in that diagnostic while keeping the hyperfart process
exit 1 and the diagnostic wording, and the local rerun passed.

## Phase 4 increment 1 record: hyperfart-plot reference-script feature matrix, help audit re-check, and measured-gap ranking

This documentation-only increment ran on branch
`phase-4-increment-1-plot-matrix` from `main` at
`7130decddaceec57f42bc62ef91af97977133daa`. Changed files:
`docs/compatibility.md`, `docs/usage.md`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, probe, binary, workflow, `doc/`, `bench/`, or `STATE.md` change occurred.

Feature matrix: `docs/compatibility.md` adds `## hyperfart-plot reference
scripts` with 9 matrix rows (the eight reference scripts plus the shared
output/dependency model) and three decision groups. Reference evidence is the
eight Python files in `scripts/` at pinned hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`, 715 lines total:
`advanced_statistics.py` 66, `plot_benchmark_comparison.py` 91,
`plot_histogram.py` 131, `plot_parametrized.py` 123, `plot_progression.py` 95,
`plot_utils.py` 74, `plot_whisker.py` 76, and `welch_ttest.py` 59. Decisions:
10 match/extension items (summary statistics; two-sided Welch t and p with own
incomplete-beta implementation and all-commands-against-first degrees of
freedom; Cohen's d; 95% confidence intervals and outlier counts; type-7
quartiles and 1.5 IQR whisker fences; edge-padded moving-average math and
default `max(1, N/5)`; explicit integer histogram bin count and count-sum
rules; command-count and order comparison validation; parametrized
one-parameter, same-name, and shared-metric validation; deterministic
ASCII/SVG/HTML output and zero Python runtime dependency),
23 deliberate documented divergences accepted without follow-up (matplotlib GUI
`plt.show()`; raster `-o`/`--output` images; `--title`; `--labels`;
`--legend-location`; `--type`; `--min`/`--t-min`; `--max`/`--t-max`;
`--log-count`; `--sort-by`; `--benchmark-names`; `--titles`; `--log-x`;
`--log-y`/`--log-time`; deprecated `--parameter-name`; `-w` short form for
`--moving-average-width`; automatic histogram bins; fixed reference metric
label/unit table with MiB and counter display scaling; reference argparse
diagnostics and exit behavior with JSON schema strictness differences and
integer option bounds (`--bins` 1..100 versus unrestricted integer or auto;
`--moving-average-width` 1..10000 versus unrestricted integer); Welch
significance verdict and two-benchmark-only mode; `--time-unit` display
conversion; result `name` field handling (reference display names versus raw
`command` text); and parametrized one-sample standard deviation null handling
(`float("nan")` in the reference versus `0.0`)), and 1 follow-up tracked as F21
(optional deterministic percentiles output `P_05`, `P_25`, `P_75`, `P_95`, IQR,
with proposed phase 4 increment 2 using type-7 quantiles without changing
existing default output, charts, or unit formatting). Every table option and
behavior claim was checked against the pinned scripts, current source,
`--help`, and `test/test_hyperfart_plot.py`. The final matrix records result
name-field handling as a deliberate divergence, compares reference display
names with `hyperfart-plot` raw `command` strings in the comparison row, and
records parametrized one-sample standard deviation null handling (`float("nan")`
in the reference versus `0.0`).
`docs/usage.md` replaces the incomplete four-option deferred sentence with the
complete unimplemented reference options and behaviors, the deterministic
terminal/SVG/HTML and zero-runtime-dependency design, a link to the
compatibility matrix, and the F21 follow-up.

Findings register: `docs/FINDINGS.md` adds F21 with owner `implementation`,
item `hyperfart-plot advanced-statistics percentiles follow-up`, reproducer
pointers to the feature matrix and `scripts/advanced_statistics.py:45-60`,
trigger `a bounded plot feature increment`, status `Open; proposed as phase 4
increment 2 optional terminal percentiles output`, and closure criterion for an
optional deterministic percentiles output with type-7 quantiles, tests, and
docs or a recorded architect decision accepting the divergence. The F10 row,
Scope notes, and the current findings paragraph and pending ledger paragraph in
`docs/hyperfine-parity-plan.md` now name open findings F4, F10, and F21, with F3
deferred and existing closed statuses unchanged.

Help and error text audit re-check: no drift was found. `src/cli.f90` last
changed in `1de1796` (PR #41) by folding the `usage_text` concatenation into a
constant with unchanged `--help` bytes (9018 bytes, sha256
`9b77eb6ca3f693c78c01283cfddc20a08b0fa74154f701604df46442cbaf2d71`);
`src/main.f90` last changed in `9bd3d55` (PR #49) by gating debug-mode
`HYPERFINE_ITERATION` updates with no help or error text change; product source
last changed in `3671cf0` (PR #62, increment 20) in `src/display_width.f90` and
`src/progress.f90` only; `doc/hyperfart.1` and the three completions are
unchanged since PR #51 `5904337` (`git diff 5904337 HEAD -- doc/` is empty);
`docs/usage.md` last changed in PR #77 `accb5ec` for the F20 Unicode limit
note, with no CLI text change; and `src/hyperfart_plot.f90` and the other plot
sources last changed in `3b99095` (PR #60) with plot `--help` at 1536 bytes
sha256 `06600af3fd581b4dc79dcf62ffc58f6c627e3aaaf261c300e62bcd3dfb695ac6`.
Commands: `./bin/hyperfart --version` printed `hyperfart 0.1.0`;
`./bin/hyperfart-plot --version` printed `hyperfart-plot 0.1.0`;
`./bin/hyperfart --help` printed 182 lines and 9018 bytes; `./bin/hyperfart-plot
--help` printed the 13-option usage and option list. `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.17 s with
`ok: help, version, and usage exit statuses` and `passed: hyperfart-plot cli
tests`, pinning the usage line, all 11 long option names, version bytes, and
exit 2 for missing files, unknown options, and missing `--metric` value.

Acceptance gates: `make clean && make build && make test` exited 0 in 72 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact,
including `passed: statistics and outliers`, `passed: plot json, statistics,
welch, and render tests`, `passed: leak audit (11 cases)`, `passed: install
target checks`, `passed: hyperfart-plot cli tests`, `passed: runtime dependency
gate (2 binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`,
`passed: python standard-library import gate (20 files, 212 imports: 205
stdlib, 7 local)`, and the 318-probe differential marker. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
156 links, 132 anchors (one intended new link in `docs/usage.md` to the
compatibility matrix anchor); 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). `python3 test/test_probe_definitions.py` exited 0 in 0.04 s;
`python3 test/test_python_imports.py` exited 0 in 0.12 s with `20 files, 212
imports: 205 stdlib, 7 local`; `python3 test/test_python_imports.py bench`
exited 0 in 0.07 s with `8 files, 124 imports: 117 stdlib, 7 local`; and `git
diff --check` exited 0.

Remaining measured-gap ranking (current artifacts, no new benchmarks):

1. F15 export workload parent syscall counts (126 versus 120 on `export_json`;
   125 versus 118 on the other four export workloads; accepted architect
   limit; candidate wall below reference on all five; valgrind lackey cost
   distortion; no bounded source change identified): keep closed, no
   speculative source change, revisit only with a measured hypothesis.
2. F17 GNU time tool-process peak RSS instrument floor (candidate below
   reference on eight workloads; two near-equal rows above by 2,048 B and
   6,144 B within about one sample standard deviation; instrument cannot
   resolve tool-specific RSS): keep closed as an accepted instrument limit, use
   a different instrument only for a defined measurement question, make no user
   claim.
3. F16 loader-dominated startup (`--version` and `--help` `_dl_start`
   81.45%/77.69% inclusive; no source-level startup claim): keep closed as an
   accepted limit, no speculative optimization below the loader floor.
4. Measurement breadth limits (single shared Linux x86_64 host, n=10, single
   recorded tree; no macOS or Windows claim): record as a known limit; if
   resources allow, prefer a bounded repeated scoreboard or accuracy run or a
   second host over source work; no product change.
5. Whole-toolchain size (`bin/hyperfart` plus `bin/hyperfart-plot` is 611,112
   bytes, 43.95% of the 1,390,536-byte reference; measured win; no size ratchet
   gate): keep reported, monitor only if plot features such as F21 land, no
   size reduction needed.
6. New axes (hyperfart-plot reference-script matrix, documentation/man/
   completion/install gates, potential new scoreboard workloads): the matrix
   closes the feature-review question and F21 is the bounded follow-up; new
   scoreboard workloads only with a defined measured question.
7. Differential and accuracy limits (318 probes: 231 match, 83 diverge, 4
   unavailable, 0 nondeterministic; all divergences classified in
   compatibility; unavailable F3 macOS and F4 permission-denied; Windows out of
   scope with F5 closed): keep F3 deferred, F4 open, F5 closed, no probe or
   artifact refresh.

No current measured gap justifies a source change in this increment; F15, F16,
and F17 stay closed, and no finding reopens without new measured evidence.

Unchanged hashes: `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`; `STATE.md`
sha256 `ecbc9b4312f518c7300966147f98584fc591c3b17aa1e9deafd6d6bb5a90cbdf`;
scoreboard `bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`; accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`;
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`;
current-tree baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; and the 19
pre-existing `bench/*.json` files (all except the current-tree baseline) retain
aggregate sha256
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`.
`git diff --name-only` lists only the five changed documentation files.

Active F10 pointer: `STATE.md` at `main`
`7130decddaceec57f42bc62ef91af97977133daa` records the PR #64 through PR #81
rows (PR #81 merge `b52cfb6c8911c5694e7e05a4e8ca18c645be0a0c`, reviewed
`d674ce878043d82fd7668c1efbe4d0f44014ac32`), `Decisions: None`, and `Open
findings: None`, with sha256
`ecbc9b4312f518c7300966147f98584fc591c3b17aa1e9deafd6d6bb5a90cbdf`; re-checked
read-only in phase 4 increment 1. F10 remains open, F4 remains open, F21 is
open, F3 remains deferred, and all other finding statuses are unchanged;
`STATE.md` is not edited.

Post-merge `main` CI for PR #81 was verified before this increment: merge commit
`b52cfb6c8911c5694e7e05a4e8ca18c645be0a0c` run `52578609291` success (created
`17:48:08Z`, completed `17:50:31Z`, 143 s run; job `test (ubuntu-latest)`
started `17:48:16Z`, completed `17:50:30Z`, 134 s job) and ledger commit
`7130decddaceec57f42bc62ef91af97977133daa` run `52578620226` success (created
`17:48:12Z`, completed `17:50:50Z`, 158 s run; job `test (ubuntu-latest)`
started `17:48:21Z`, completed `17:50:50Z`, 149 s job). Expected CI change is
about 0 s from this documentation-only increment; recent Ubuntu CI jobs ran
134-149 s job time, below the 30-minute timeout. No probe or artifact refresh
is required.

Falsifier: any reference script option or behavior absent from the matrix, or
any help, man page, completion, or option-count drift, would make the feature
review or the audit re-check incomplete.

## Phase 4 increment 2 record: hyperfart-plot optional deterministic percentiles output and F21 closure

This increment ran on branch `phase-4-increment-2-plot-percentiles` from `main`
at `f0a76249dd626ff90924886db3329ce3d232cfad`. Changed files:
`src/plot_stats.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/FINDINGS.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `doc/`, `Makefile`, `.github/`, `bench/`,
`STATE.md`, `src/plot_render.f90`, `src/plot_json.f90`, `src/cli.f90`, or
`src/main.f90` change occurred; no build artifact is committed.

Starting-state verification and post-merge CI: `main` and `origin/main` were at
`f0a76249dd626ff90924886db3329ce3d232cfad` with a clean worktree; `STATE.md`
sha256 was `b321a369543902b12761e9b5c452a67aa5a433e419bea451b6135e9ad9a9119c`
with merged-increment rows PR #64 through PR #82, `Decisions: None`, and
`Open findings: None`. Post-merge `main` CI for PR #82 was verified green:
merge commit `5bca34e5c379d348ba6618497ca3d62882b8df30` run `52581763813`
success (created `18:05:40Z`, completed `18:07:44Z`, 124 s run; job
`test (ubuntu-latest)` started `18:05:47Z`, completed `18:07:44Z`, 117 s job)
and ledger commit `f0a76249dd626ff90924886db3329ce3d232cfad` run `52581781345`
success (created `18:05:46Z`, completed `18:07:47Z`, 121 s run; job
`test (ubuntu-latest)` started `18:05:52Z`, completed `18:07:46Z`, 114 s job).
The active F10 pointer now cites PR #64 through PR #82 (PR #82 merge
`5bca34e5c379d348ba6618497ca3d62882b8df30`, reviewed
`d2fd00ea91e8d4d01767551c0f499ab0734c48b7`) and `STATE.md` sha256
`b321a369543902b12761e9b5c452a67aa5a433e419bea451b6135e9ad9a9119c`;
`STATE.md` was re-checked read-only in phase 4 increment 2 and was not edited.

Implementation and exact output: `src/plot_stats.f90` adds public
`percentiles_t` (`sample_count`, `p05`, `p25`, `p75`, `p95`, `iqr`) and pure
`compute_percentiles(values, result)`, which sorts a copy of the values, calls
the existing private `type7_quantile` at p=0.05, 0.25, 0.75, and 0.95, sets
`iqr = p75 - p25`, and returns zeros without crashing for an empty input.
`src/hyperfart_plot.f90` adds the long flag `--percentiles` with no value. It is
allowed with any number of input files, `--metric`, and every chart flag; it
does not count as a chart selector or alter selector, conflict, or `--bins`
rules, and existing validation and exit statuses are unchanged. Repeating it
exits 2 with `error: option '--percentiles' specified more than once` and the
usage line; `--percentiles=...` remains an unknown-option exit 2. When set,
`write_file_analysis` prints for every command in every file these lines
immediately after `  Outliers: <n>`, before any Welch/Cohen fields and before
any chart blocks:

```text
  P_05: <format_real>
  P_25: <format_real>
  P_75: <format_real>
  P_95: <format_real>
  IQR: <format_real>
```

The values use `format_real` (`ES24.16E3`, 17 significant digits) in base
units, with no unit conversion, no range-line formatting, and no change to
comparison or parametrized sections. For a command with samples
`[1, 2, 3, 4, 5]`, `./bin/hyperfart-plot --percentiles` prints
`  P_05: 1.2000000000000000E+000`, `  P_25: 2.0000000000000000E+000`,
`  P_75: 4.0000000000000000E+000`, `  P_95: 4.7999999999999998E+000`, and
`  IQR: 2.0000000000000000E+000`. Without `--percentiles`, no percentile field
is printed. `print_help` and the `fail_cli` usage string add `[--percentiles]`
after `[--parametrized]`; help adds the exact option line
`  --percentiles  print deterministic ASCII percentiles per command`.
`hyperfart-plot --help` is now 1,619 bytes sha256
`996c323a2102f2830ee6d975689a6f0efc219032c3bacc0fd73089e0a230a7c1`
(previously 1,536 bytes sha256
`06600af3fd581b4dc79dcf62ffc58f6c627e3aaaf261c300e62bcd3dfb695ac6`). The
`hyperfart` help text, man page, and completions are unchanged.

Tests and fail-on-old-state: `test/test_plot.f90` imports `percentiles_t` and
`compute_percentiles` and adds 55 `ok: percentiles` assertions covering n=0
zeros, one sample all equal with IQR 0, `[1,2]`, `[1,2,3,4]`, `[1,2,3,4,5]`,
unsorted input, all-equal and mixed ties, negative values, large values, and
type-7 interpolation at p=5/25/75/95. `./bin/test_plot` exited 0 in 0.002 s with
819 `ok:` lines including the 55 new percentile lines and
`passed: plot json, statistics, welch, and render tests`. `test/test_hyperfart_plot.py`
updates the exact `--help` usage and option assertions for `--percentiles` and
adds a check group that runs `--percentiles` on one file and multiple files,
all commands, default and explicit metrics, ties and small-sample fixtures,
all terminal chart flags, comparison, parametrized, and single-file and
multi-file SVG/HTML chart combinations; it parses `P_05`, `P_25`, `P_75`,
`P_95`, and `IQR` with an independent Python type-7 reference, asserts exact
labels, ordering after `Outliers` and before Welch/Cohen fields, fixed
fixture values (`[1,2,3,4,5]` gives 1.2, 2, 4, 4.8, 2; `[1,2]` gives 1.05,
1.25, 1.75, 1.95, 0.5; `[5]` gives all 5 and IQR 0), repeat-run byte
determinism, no percentile fields in default output, byte-identical SVG/HTML
files with and without the flag, and exact duplicate diagnostic, anonymous
equals-form unknown option, help inclusion, and `--percentiles --help` exit 0.
The new marker is `ok: deterministic percentiles, ordering, and chart
invariance`; `python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0
in 0.17 s with 30 `ok:` lines and `passed: hyperfart-plot cli tests`. Fail-on-old-state:
the pre-change binary `/tmp/hyperfart-plot-pre-f21` (212,696 bytes sha256
`755425cee2724066e4a464b3f620e2d75c28a0074ae4303c6e8f217b555a4e5b`) exits 2
with `error: unknown option '--percentiles'` for `--percentiles x.json` and
for repeated `--percentiles --percentiles x.json`, exits 2 with
`error: unknown option '--percentiles=1'` for `--percentiles=1`, and the updated
Python test exits 1 against that binary at the help usage assertion. Compiling
the new `test/test_plot.f90` against the old `plot_stats_mod` fails with
`Error: Symbol 'percentiles_t' referenced at (1) not found in module
'plot_stats_mod'` and `Error: Symbol 'compute_percentiles' ... not found`.

Acceptance gates: `make clean && make build && make test` exited 0 in 74 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, all existing markers
intact, and the new percentile unit and CLI markers present (`passed: plot json,
statistics, welch, and render tests`, `passed: hyperfart-plot cli tests`,
`passed: install target checks`, `passed: leak audit (11 cases)`,
`passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 212 imports: 205 stdlib, 7 local)`, and
the 318-probe differential marker). `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s with 7 files, 156 links, 132 anchors; 27
help options, 30 documented options, 3 documented exceptions; 27 long options,
17 short options, 8 man sections, 3 completions; and 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic). `python3
test/test_probe_definitions.py` exited 0 in 0.04 s with `ok:
automatic-unit report probes use stable sleep workloads`; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s with
`passed: install target checks` (the Makefile test target also ran the install
target checks); `python3 test/test_python_imports.py` exited 0 in 0.13 s with
`20 files, 212 imports: 205 stdlib, 7 local`; `python3
test/test_python_imports.py bench` exited 0 in 0.07 s with `8 files, 124
imports: 117 stdlib, 7 local`; and `git diff --check` exited 0 in 0.01 s.

Size, hashes, and size-budget decision: `bin/hyperfart` remains 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`
(28.65% of the reference, -71.35%) and `bin/hyperfart-plot` is 212,760 bytes
sha256 `e4dd7c80123c37cd05bf581618849571842af0dc8e2dd0f1e819de326bb89fed`,
64 bytes above the previous 212,696 bytes (+0.03%). The whole shipped binary
set (`bin/hyperfart` plus `bin/hyperfart-plot`) is 611,176 bytes, 43.95% of
the 1,390,536-byte reference binary size (611,176 / 1,390,536 =
43.9525477945...%, rounded to the existing two-decimal style). No size ratchet
or no-growth gate was added: the 64-byte growth is allowed because it implements
the required F21 feature, `bin/hyperfart` is unchanged, the single-binary and
whole-shipped comparisons cover their stated bases, and both remain below the
reference.

Artifact no-refresh determination: before and after the build,
`grep -R -n -E "hyperfart-plot|755425ce|212696|212,696" bench/*.json` returned
no matches; the scoreboard, accuracy, baseline, and differential artifacts track
`bin/hyperfart` only and their provenance and JSON contain no `hyperfart-plot`
size or hash reference. All `bench/*.json` hashes are unchanged, including
scoreboard `bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
current-tree baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`,
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`, and the
19 pre-existing `bench/*.json` files retain aggregate sha256
`8acfd8e6f9a3977ed1e41b0f0f037dc74f85ab8293c6c0bbeee4f2c3f11d7444`. No
measurement artifact refresh is required.

Documentation and findings updates: `docs/compatibility.md` updates the
`advanced_statistics.py` row for `--percentiles` and the exact fields and
format, updates the output-model row to the new plot binary size and sha256,
records the matrix decision counts as 11 match/extension items (adding type-7
percentile bands), 23 deliberate divergences, and no open follow-up (0 items),
states F21 is closed by this implementation, and keeps `--time-unit` display
conversion, 3-decimal/range-line formatting, 17-significant-digit scientific
notation, and result `name` field handling as documented divergences.
`docs/usage.md` adds `--percentiles` to the synopsis and option list, documents
the exact output lines, field order, type-7 definition, base-unit scientific
notation, chart/SVG/HTML invariance, repeat-option error, and example values,
and replaces the F21 follow-up sentence with the implemented state and updated
matrix reference. `README.md` updates the current whole-shipped measurement and
plot usage. `docs/measurement.md` updates the current-tree shipped-binary-set
statement. `docs/FINDINGS.md` closes F21 with evidence, updates F10 to PR #64
through PR #82 and `STATE.md` sha256
`b321a369543902b12761e9b5c452a67aa5a433e419bea451b6135e9ad9a9119c`, and
records open findings F4 and F10 with F3 deferred and F21 closed.
`docs/hyperfine-parity-plan.md` updates its current findings and pending ledger
paragraphs and adds this record. Historical increment records, including old
plot hashes and the Phase 2 claims record, remain unchanged; the current-state
measurements superseded by this increment are the README Measured record, the
`docs/measurement.md` Current-tree measurement record, the
`docs/compatibility.md` output-model row, and the new phase 4 increment 2
records.

Expected CI change: about 1-3 s from compiling the changed plot sources and
running the additional unit and CLI tests, with no workflow or Makefile change.
Recent Ubuntu CI jobs ran 114-149 s job time, below the 30-minute timeout and
80% threshold. Remaining deferred items are F4 (open, unprobed
permission-denied hardware-counter collection), F3 (deferred macOS reference
parity with recorded restore condition), and F10 (open `STATE.md` ledger gap);
no open `hyperfart-plot` follow-up remains. Falsifiers: any type-7 percentile
value mismatch against the pinned reference fixtures, any default-output byte
change without `--percentiles`, any SVG or HTML byte change with the flag, any
accepted duplicate or equals form, or any documentation help/man/completion
drift would refute the feature claims; no such mismatch was observed.

## Phase 1 increment 3 record: scoreboard and accuracy repeatability

This increment ran on branch `phase-1-increment-3-measurement-repeatability`
from `main` at `4be469b608b8de6162ef329be05d4be70ace8135`. Changed files:
`bench/scoreboard-repeat-2-linux-x86_64.json`,
`bench/scoreboard-repeat-3-linux-x86_64.json`,
`bench/accuracy-repeat-2-linux-x86_64.json`,
`bench/accuracy-repeat-3-linux-x86_64.json`, `README.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
test, workflow, probe, existing `bench/` artifact, historical artifact,
`STATE.md`, `Makefile`, `doc/`, or branch change occurred. `docs/FINDINGS.md`
was unchanged because the repeat finding is a recorded measurement limit and
sign flip within the existing shared-host and no-general-superiority caveat,
not a new tracked register item; F3 remains deferred, F4 and F10 remain open,
and `STATE.md` was not edited.

Commands and durations: repeat 2 ran `PYTHONDONTWRITEBYTECODE=1 python3
bench/accuracy-linux-x86_64.py --output
bench/accuracy-repeat-2-linux-x86_64.json` in 45.25 s and exited 0, then
`PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output
bench/scoreboard-repeat-2-linux-x86_64.json` in 97.44 s and exited 0. Repeat 3
ran the same commands with `bench/accuracy-repeat-3-linux-x86_64.json` (45.22 s,
exit 0) and `bench/scoreboard-repeat-3-linux-x86_64.json` (97.58 s, exit 0).
`PYTHONDONTWRITEBYTECODE=1` prevented an untracked `bench/__pycache__` from
soiling the worktree status captured by the accuracy script; script argv and
default parameters are unchanged. All four repeat artifacts record
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, and `provenance.all_checks_passed: true`. Both accuracy repeats
record all six `host_baseline_status.checks` true,
`satisfies_phase_2_host_baseline_refresh: true`, and
`repo_worktree_clean_at_run_time: true`; repeat 2 ran at
`4be469b608b8de6162ef329be05d4be70ace8135` and repeat 3 at
`ed4f8f929c7fd7ffcf90e0b4b622d4c30712a372`. Both scoreboard repeats record 10
workloads, sample count 10 per workload and tool, the same workload set, and
unchanged candidate and reference provenance.

New repeat artifact sizes and hashes:

- `bench/scoreboard-repeat-2-linux-x86_64.json`: 2,406,579 bytes, sha256
  `d1a9d6b5d3bcbb03b281ce6f06e4b23524c3d8b3fd55bbd3242534a411379411`.
- `bench/scoreboard-repeat-3-linux-x86_64.json`: 2,408,274 bytes, sha256
  `96b34bcf6c72b4e4bd82b743ca86187775ef8489074de111807f73e7fb7c24da`.
- `bench/accuracy-repeat-2-linux-x86_64.json`: 759,335 bytes, sha256
  `f7c999ed9c751f6ba405c899ac2641dfa48134ef119cfd70a7511c76e321bcb2`.
- `bench/accuracy-repeat-3-linux-x86_64.json`: 760,542 bytes, sha256
  `95702d5c6f57ee4d60cd0c7becbf742ffa6c2c6f798de97f6793e9ae51e7d660`.

Repeatability results are recorded in [Phase 1 increment 3 record: scoreboard
and accuracy repeatability](measurement.md#phase-1-increment-3-record-scoreboard-and-accuracy-repeatability).
Across the canonical run and two repeats, candidate parent instructions are
below reference on all ten workloads in all three runs (30 of 30 workload-run
pairs). Candidate wall is below reference on 29 of 30 workload-run pairs;
`export_asciidoc` flips to +0.401% in repeat 2 (candidate 0.000676708 s versus
reference 0.000674005 s) and is negative in canonical and repeat 3, so the
canonical all-ten wall claim holds for canonical artifact `264ac8d...` but not
across every run. Sleep, CPU-burn, and allocation results record three-run mean,
sample standard deviation, and range tables; signed error against
`sleep_only_true` repeats positive on all eight sleep rows and CPU-burn signed
errors repeat positive on all four rows, while signed error against
`end_to_end_true` does not repeat for five of eight sleep rows. Three full runs
on one shared Linux x86_64 host do not support a general superiority claim.

Acceptance gates: `make clean && make build && make test` exited 0 in 78.86 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit marker
`passed: leak audit (11 cases)`, the PTY progress marker `ok: pty progress
rendering, phases, widths, and visibility`, the 318-probe differential marker
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`, and all other existing markers intact
including `passed: statistics and outliers`, `passed: plot json, statistics,
welch, and render tests`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `ok: deterministic percentiles, ordering, and chart
invariance`, `passed: runtime dependency gate (2 binaries, 25 product source
files, dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, and `passed: python
standard-library import gate (20 files, 212 imports: 205 stdlib, 7 local)`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.06 s with
7 files, 158 links, 134 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; and 318 probes (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). `python3 test/test_probe_definitions.py` exited 0 in 0.04 s
with `ok: automatic-unit report probes use stable sleep workloads`; `python3
test/test_python_imports.py` exited 0 in 0.16 s with `20 files, 212 imports:
205 stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0 in
0.08 s with `8 files, 124 imports: 117 stdlib, 7 local`; and `git diff --check`
exited 0.

Artifact hashes and refresh determination: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remains 212,760 bytes sha256
`e4dd7c80123c37cd05bf581618849571842af0dc8e2dd0f1e819de326bb89fed`. Existing
canonical measurement artifacts are unchanged: scoreboard
`bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`, and
current-tree baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`.
No scoreboard, accuracy, differential, or baseline refresh was performed:
this increment adds separate repeat artifacts and documentation, changes no
product behavior, CLI, report, export, parameter, probe, or reference pin, and
does not overwrite any existing artifact. Expected CI time change is 0 s
because no workflow, Makefile, source, or test file changed; the existing
Ubuntu job remains far below the 30-minute timeout.

## Phase 2 increment 1 record: hyperfart-plot divergence ranking

This documentation-only increment ran on branch
`phase-2-increment-1-plot-divergence-ranking` from `main` at
`2019b0ecd606c9ad968c3bbb050c613fc7919c8b`. Changed files: `docs/measurement.md`,
`docs/compatibility.md`, `docs/usage.md`, and
`docs/hyperfine-parity-plan.md`. No product source, test, workflow, `doc/`,
`bin/`, `bench/`, `STATE.md`, or `docs/FINDINGS.md` change occurred, and no
branch was deleted or merged.

Baseline verification before edits: `main` head
`2019b0ecd606c9ad968c3bbb050c613fc7919c8b` with clean worktree; candidate
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; plot binary
`bin/hyperfart-plot` 212,760 bytes sha256
`e4dd7c80123c37cd05bf581618849571842af0dc8e2dd0f1e819de326bb89fed`; reference
`/tmp/hf-ref-impl/target/release/hyperfine` 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; `/tmp/hf-ref-impl/scripts/`
eight Python files totaling 715 lines at the pinned commit; canonical
scoreboard `bench/scoreboard-linux-x86_64.json` 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`; accuracy
`bench/accuracy-linux-x86_64.json` 760,301 bytes sha256
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`;
differential `bench/differential-linux-x86_64.json` 931,424 bytes sha256
`a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`;
current-tree baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; and
`STATE.md` 306 bytes sha256
`7fd410ba9f827e596ab9182d8d23d02eeb2cee744bb8eccdd79bc8c03d3626a6`.

The record in `docs/measurement.md`
(`## Phase 2 increment 1 record: hyperfart-plot divergence ranking`) extracts
the 23 documented divergences from `docs/compatibility.md` `Matrix decisions`,
reads the eight pinned reference scripts, records reference behavior with file
and line ranges, current behavior with source and test lines, the Linux
task or observable limitation, boundedness, test surface, and documentation
impact for every item once, and assigns decision groups: 1 first extension, 13
queued, and 9 accepted divergences. No divergence status or count changed in
`docs/compatibility.md`; `docs/usage.md` gains a pointer to the ranking without
changing option semantics, and `docs/compatibility.md` gains a pointer while
keeping the 23-item list intact.

Ranking summary: the first extension candidate is `--sort-by median` for
`--whisker` (bounded option parsing and validation, stable median ordering in
`src/hyperfart_plot.f90` `write_whisker_output` plus an optional pure helper in
`src/plot_stats.f90`, clear tests in `test/test_plot.f90` and
`test/test_hyperfart_plot.py`, no new dependency, deterministic terminal, SVG,
and HTML output, and no default-output change without the option). Queued
items are result `name` handling, `--time-unit` conversion, `-w` short form,
`--min`/`--t-min`, `--max`/`--t-max`, `--title`, `--log-count`, `--log-x`,
`--log-y`/`--log-time`, `--labels`, `--benchmark-names`, `--titles`, and the
fixed metric label/unit table with MiB and counter scaling. Accepted
divergences are matplotlib GUI `plt.show()`, raster `-o`/`--output` images,
`--legend-location`, `--type`, deprecated `--parameter-name`, automatic
histogram bins, reference argparse diagnostics with schema strictness and
integer bounds, Welch significance verdict with two-benchmark-only mode, and
parametrized one-sample standard deviation null handling.

Recommendation: the first extension increment should implement `--sort-by
median` for `--whisker`, with missing, invalid, duplicate, and without-
`--whisker` values exiting 2, stable ascending median order across terminal,
SVG, and HTML whisker output, unchanged default `--whisker` bytes, and updates
to the plot tests, `docs/usage.md`, `docs/compatibility.md`, `README.md`, and
the two record documents. Expected artifact effect: `bin/hyperfart-plot` bytes
and sha256 change and require updating the plot size and hash references in
`README.md:42-44`, `docs/compatibility.md:938`, `docs/measurement.md:157-159,9154-9158`,
and `docs/hyperfine-parity-plan.md:9991-9995,10147-10148`; `bin/hyperfart` is
unchanged and the `bench/*.json` artifacts track `bin/hyperfart` only, with the
extension charter required to re-verify whether any measurement refresh is
needed.

Commands run for this increment:

```sh
make clean && make build && make test
python3 test/verify_documentation.py ./bin/hyperfart
python3 test/test_probe_definitions.py
python3 test/test_python_imports.py
python3 test/test_python_imports.py bench
git diff --check
```

Gates and CI: `make clean && make build && make test` exited 0 in 77.58 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all existing markers
intact, including `passed: statistics and outliers`, `passed: plot json,
statistics, welch, and render tests`, `passed: leak audit (11 cases)`, `ok: pty
progress rendering, phases, widths, and visibility`, `passed: install target
checks`, `passed: hyperfart-plot cli tests`, `passed: runtime dependency gate (2
binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`,
`passed: python standard-library import gate (20 files, 212 imports: 205 stdlib,
7 local)`, and `ok: differential report consistency: 318 probes (231 match, 83
diverge, 4 unavailable, 0 nondeterministic)`. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
160 links, 136 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s with `ok:
automatic-unit report probes use stable sleep workloads`; `python3
test/test_python_imports.py` exited 0 in 0.16 s with `20 files, 212 imports:
205 stdlib, 7 local`; `python3 test/test_python_imports.py bench` exited 0 in
0.08 s with `8 files, 124 imports: 117 stdlib, 7 local`; and `git diff --check`
exited 0 after the trailing blank-line cleanup. Observed CI durations on the
current `main` sequence are merge run `52601336260` `test (ubuntu-latest)`
success in 149 s (run span 156 s) and ledger run `52601350262` success in 108 s
(run span 115 s); this documentation-only increment adds no job, gate, test,
workflow step, source file, or dependency, so expected CI duration change is
0 s within the observed 108-149 s host variance and the job remains far below
the 30-minute timeout. The observed PR CI job duration is recorded in the PR
report.

No-refresh determination: no product behavior, CLI, report, export, parameter,
probe, reference pin, or product source changed, so no scoreboard, accuracy,
differential, or baseline refresh is required and none was performed; all
canonical and repeat artifact hashes remain unchanged, `STATE.md` and
`docs/FINDINGS.md` remain unchanged, and only the four allowed documentation
files changed. Expected CI duration change is 0 s within the observed 108-149
s host variance for the single `test (ubuntu-latest)` job.

## Phase 2 increment 2 record: hyperfart-plot `--sort-by median` for `--whisker`

This increment ran on branch `phase-2-increment-2-plot-whisker-sort-by-median`
from `main` at `4c4f72508f1d958362fe7fbb781e84ff07af37d0` and changed
`src/hyperfart_plot.f90`, `src/plot_stats.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred, and no branch was deleted or merged. The
pinned reference `scripts/plot_whisker.py:30,49-53` confirms `--sort-by` with
`choices=["median"]`, default none, and stable ascending summary-median order.

Implementation and behavior: `src/plot_stats.f90` adds pure
`stable_median_order(medians, order)`, an insertion sort over input indices
that preserves equal-median input order. `src/hyperfart_plot.f90` parses
`--sort-by median` and `--sort-by=median`, rejects duplicate, missing, empty,
and unsupported or wrongly cased values with exit 2 and a lowercase `error:`
plus usage line, and rejects `--sort-by` without `--whisker` with exit 2 after
existing chart-selector and input validation. `write_whisker_output` populates
`command_whisker_t` items in stable ascending type-7 median order before
`render_svg_whisker`, and `write_file_analysis` keeps summaries and optional
histogram and progression charts in input order while emitting sorted terminal
whisker panels after them with original input command indices. The default
`--whisker` path is unchanged and `src/plot_render.f90` was not modified.

Baseline and no-refresh evidence: before edits `main` was clean at
`4c4f72508f1d958362fe7fbb781e84ff07af37d0`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 212,760 bytes sha256
`e4dd7c80123c37cd05bf581618849571842af0dc8e2dd0f1e819de326bb89fed`; reference
`/tmp/hf-ref-impl/target/release/hyperfine` was 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`; canonical
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and current-tree baseline `80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`
matched the charter; `STATE.md` remained 407 bytes sha256
`80fa357e32846c1476df106a380bac8677b354a0c6845eed8d0799fa8370b392` and
`docs/FINDINGS.md` remained sha256 `f941f1fc...`. All 24 `bench/*.json` hashes
were unchanged after the work. The literal grep
`hyperfart-plot|e4dd7c80|212760|212,760` over `bench/*.json` returns only a
digit substring inside the measured value `"time_wall_clock_median":
"0.050521276000000004"` at `bench/build-variants-linux-x86_64.json:30255`,
with no plot reference in any artifact; no artifact refresh was required or
performed.

Fail-on-old-state and default byte evidence: the pre-change binary exited 2 on
`--whisker --sort-by median whisker.json` with `error: unknown option
'--sort-by'`; compiling a `stable_median_order` caller against the pre-change
`plot_stats_mod` exited 1 with `Error: Symbol 'stable_median_order' referenced
at (1) not found in module 'plot_stats_mod'`; and the updated Python CLI test
exited 1 against the pre-change binary at the help assertion. Pre-change and
post-change default output bytes were identical: terminal `--whisker` 4,863
bytes sha256 `7895b998...`, `--whisker --svg` 7,491 bytes sha256
`72529abf...`, and `--whisker --html` 7,601 bytes sha256 `51a9af0b...`. The
committed Python CLI test pins the terminal size and normalized layout sha256
`966540c9...` (3,779 normalized bytes with `ES24.16E3` tokens replaced by
`<FLOAT>`) plus the exact SVG and HTML hashes. With
`--sort-by median`, fixture command indices `1..7` with medians
`3, 3, 1.5, 5, 7, -4, 1` emit sorted panels `6, 7, 3, 1, 2, 4, 5`, preserving
input order for the equal medians at indices 1 and 2 while summaries stay `1`
through `7`.

Gates and after-state: `make clean && make build` exited 0 in 5.19 s;
`make clean && make build && make test` exited 0 in 75.59 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including
`passed: plot json, statistics, welch, and render tests` (835 `ok:` lines),
`passed: leak audit (11 cases)`, the PTY progress marker, `passed: install
target checks`, `passed: hyperfart-plot cli tests` (34 `ok:` lines, 0.19 s
standalone), the runtime dependency gate, the Python standard-library import
gate (20 files, 213 imports: 206 stdlib, 7 local; `bench` 8 files, 124 imports:
117 stdlib, 7 local), and the 318-probe differential marker. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
163 links, 139 anchors and matching option and man/completion counts; `python3
test/test_probe_definitions.py` exited 0 in 0.04 s; and `git diff --check`
exited 0 in 0.01 s. After the build `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09...` and `bin/hyperfart-plot` is 216,856 bytes sha256
`efd0de4221a8b6a3c5f0b97e51ea4a5398c575e562bdbd38a22f442a14abe99b`, 4,096
bytes above the 212,760-byte baseline. The whole shipped set is 615,272 bytes,
44.25% of the 1,390,536-byte reference.

Compatibility and findings updates: `docs/compatibility.md` moves `--sort-by`
out of the `plot_whisker.py` divergence list into match/extension for stable
ascending type-7 median ordering with default none and validation requiring
`--whisker` and rejecting missing, empty, invalid, and duplicate values with
exit 2; `Matrix decisions` records 12 match/extension items and 22 deliberate
documented divergences; the historical phase 2 increment 1 ranking record is
unchanged. `docs/usage.md` documents option syntax, ordering, validation, exit
status, and removes `--sort-by` from the deferred list; `README.md` updates the
plot example and current binary size and hash references; `docs/measurement.md`
updates the current-tree shipped-set record and adds this record. `STATE.md` and
`docs/FINDINGS.md` were not edited; F3 remains deferred, F4 and F10 remain open,
and F21 remains closed. Expected CI change is test-run overhead only with no
workflow, Makefile, gate, or dependency change; observed PR CI duration is
recorded in the PR report.

## Phase 2 increment 3 record: hyperfart-plot result `name` display handling

This increment ran on branch `phase-2-increment-3-plot-result-name` from `main`
at `8a93719ecb89acf7fbbfa69a2e296f88a707c33b` and changed `src/plot_json.f90`,
`src/hyperfart_plot.f90`, `test/test_plot.f90`, `test/test_hyperfart_plot.py`,
`README.md`, `docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`,
and `docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred, and no branch was deleted or merged. The
pinned reference behavior is `result.get("name", result["command"])` for labels,
legends, diagnostics, and comparison matching (`scripts/plot_utils.py:46`,
`plot_histogram.py:80`, `plot_whisker.py:43`, `plot_progression.py:81`,
`plot_benchmark_comparison.py:51-57`, `advanced_statistics.py:49`,
`welch_ttest.py:31`).

Implementation: `src/plot_json.f90` parses an optional string `name` per result,
rejects non-string `name` values with exit 1 and an `Error:` diagnostic naming
result field `'name'`, and exports pure `result_display_name(result)` returning
`name` when present (including an empty string without trimming) and `command`
when absent. `src/hyperfart_plot.f90` applies the display name to terminal
summary headings, comparison validation and labels, parametrized labels, and
histogram, progression, whisker, comparison, and parametrized chart item labels
through the existing renderer `command` fields; `src/plot_render.f90` is
unchanged. Comparison matching compares display names. No CLI option, help text,
usage syntax, completion, or man page changed.

Baseline and pre-change evidence: before edits `main` was clean at
`8a93719ecb89acf7fbbfa69a2e296f88a707c33b`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 216,856 bytes sha256
`efd0de4221a8b6a3c5f0b97e51ea4a5398c575e562bdbd38a22f442a14abe99b`; reference
`/tmp/hf-ref-impl/target/release/hyperfine` was 1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`; canonical
scoreboard `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
accuracy `b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and current-tree baseline `80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`
matched the charter; `STATE.md` remained 508 bytes sha256
`2df732797a40a9fb3533586c6bfdbc28af205fa36130f8163f275f5e7ad532f8` and
`docs/FINDINGS.md` remained sha256 `f941f1fc...`. The pre-change binary printed
raw `command` text for named results, exited 1 on equal display names with
different raw commands, accepted a non-string `name` with exit 0, and a
`result_display_name` caller failed to compile with `Error: Symbol
'result_display_name' referenced at (1) not found in module 'plot_json_mod'`.
The updated Python CLI test exited 1 against the pre-change binary. Direct
`cmp` confirmed identical unnamed terminal (780 bytes sha256 `9dacbf7f...`),
SVG histogram (3,905 bytes sha256 `df488106...`), and HTML (4,017 bytes sha256
`21e3662a...`) outputs and identical `--help` bytes.

Gates and after-state: `make clean && make build && make test` exited 0 in 75 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including 854 `ok:` lines in `test_plot`, 39 `ok:` lines in
`test_hyperfart_plot.py`, leak audit (11 cases), PTY progress markers, install
target checks, the runtime dependency gate, the Python standard-library import
gates (20 files, 213 imports; `bench` 8 files, 124 imports), and the 318-probe
differential marker. `python3 test/verify_documentation.py ./bin/hyperfart`
exited 0 in 0.051 s (7 files, 163 links, 139 anchors); `python3
test/test_probe_definitions.py` exited 0 in 0.037 s; `python3
test/test_python_imports.py` exited 0 in 0.136 s; `python3
test/test_python_imports.py bench` exited 0 in 0.077 s; `sh
test/test_install.sh ./bin/hyperfart` exited 0 in 0.035 s; and `git diff
--check` exited 0. After the build `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09...` and `bin/hyperfart-plot` is 216,856 bytes sha256
`38aa3f581db4e7cb665044e7619b2a507c59f39aebc7e84935f317a96f5ebf00`, unchanged in
size from the 216,856-byte baseline with a new hash. The whole shipped set is
615,272 bytes, 44.25% of the 1,390,536-byte reference. All 24 `bench/*.json`
hashes are unchanged; the grep `hyperfart-plot|38aa3f58|efd0de42|216856|216,856`
over `bench/*.json` returned no matches (exit 1), so no artifact refresh was
required or performed. The new tests cover named terminal headings, SVG/HTML
histogram/progression/whisker/comparison/parametrized labels, absent fallback,
empty name, XML/control escaping, equal display-name comparison matching,
same-command different-display-name rejection, non-string rejection, repeat
determinism, and unnamed byte invariance.

Compatibility and findings: `docs/compatibility.md` replaces the shared result
`name` divergence paragraph with the fallback display-name behavior, updates the
affected reference-script rows, moves result `name` handling into 13
match/extension items, leaves 21 deliberate documented divergences, and updates
the current plot hash; `docs/usage.md` and `README.md` document the optional
`name` field and current artifacts. `STATE.md` and `docs/FINDINGS.md` were not
edited; F3 remains deferred, F4 and F10 remain open, and F21 remains closed. No
workflow, Makefile, gate, job, or dependency changed; expected CI duration change
is small test-run overhead only within the observed 108-150 s host variance, and
the observed PR CI job duration is recorded in the PR report.

## Phase 2 increment 4 record: hyperfart-plot `--time-unit` summary conversion

This increment ran on branch `phase-2-increment-4-plot-time-unit` from `main`
at `fca9ca36ead83e1e8cc57f2747aae28cb008c2d1` and changed
`src/hyperfart_plot.f90`, `src/plot_stats.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bin/**` tracked content,
`bench/**`, `STATE.md`, or `docs/FINDINGS.md` edit occurred, and no branch was
deleted or merged. The pinned reference
`scripts/advanced_statistics.py:20-34,36-60` defines `--time-unit` with
`second` and `millisecond`, rejects a non-`time_` selected metric with exit 2,
and formats with 3-decimal unit suffixes and range lines.

Baseline verification before edits: `main` head
`fca9ca36ead83e1e8cc57f2747aae28cb008c2d1` with a clean worktree; candidate
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`; plot binary
`bin/hyperfart-plot` 216,856 bytes sha256
`38aa3f581db4e7cb665044e7619b2a507c59f39aebc7e84935f317a96f5ebf00`; shipped
set 615,272 bytes, 44.25% of the 1,390,536-byte reference; reference
1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and current-tree baseline
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; repeat
artifacts scoreboard repeat 2 `d1a9d6b5...` 2,406,579 B, repeat 3 `96b34bcf...`
2,408,274 B, accuracy repeat 2 `f7c999ed...` 759,335 B, repeat 3 `95702d5c...`
760,542 B; `STATE.md` 609 bytes sha256
`bcaad5ca33a4b3bca16150e86ca8c04541856def874a888a4746c33bfcfb0fe2`; and
`docs/FINDINGS.md` sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`.

Implementation: `src/plot_stats.f90` exports pure `is_time_metric` and
`convert_time_value` helpers; `src/hyperfart_plot.f90` parses
`--time-unit second|millisecond` in separate and equals forms, rejects missing,
empty, unsupported, case-mismatched, and duplicate values with exit 2 and
lowercase `error:` plus usage, validates every selected metric starts with
`time_` after files parse (exit 2 with empty stdout and no chart file
otherwise), and appends ` s` or ` ms` with millisecond 1000 scaling to per-file
terminal summary time fields and optional percentiles while preserving `N/A`
and all non-time fields, terminal charts, comparison and parametrized sections,
and SVG and HTML bytes. Help and usage synopsis add `[--time-unit
second|millisecond]` and the option line; `src/plot_render.f90` is unchanged.

Pre-change fail evidence with saved `/tmp/hf-plot-inc4/hyperfart-plot-pre`
(216,856 bytes sha256 `38aa3f58...`): old binary exited 2 on `--time-unit` with
`error: unknown option '--time-unit'`; compiling updated `test/test_plot.f90`
against the old `plot_stats_mod` failed with missing `is_time_metric` and
`convert_time_value`; and updated `test/test_hyperfart_plot.py` against the old
binary exited 1 at the help usage assertion. Direct `cmp` confirmed identical
pre-change and post-change default outputs for `time-unnamed.json` (terminal
1,090 bytes sha256 `ac1fa6d9...`, SVG 4,301 bytes sha256 `05e9dffc...`, HTML
4,413 bytes sha256 `94e1bcf6...`) and `non-time.json` (terminal 368 bytes
sha256 `036d0b5a...`, SVG 2,089 bytes sha256 `6fd7c980...`, HTML 2,206 bytes
sha256 `808007b7...`). Conversion tests cover separate and equals forms,
seconds and millisecond scaling and suffixes for summary and percentile fields,
`N/A` preservation, unchanged non-time fields and display names, non-time
metric exit 2 with no chart file, repeat determinism, multi-file conversion,
and byte-identical terminal charts, comparison, parametrized, SVG, and HTML
output with and without `--time-unit`.

Gates and after-state: `make clean && make build && make test` exited 0 in
73 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: plot json, statistics, welch, and render tests` (866
`ok:` lines), `passed: leak audit (11 cases)`, `passed: install target
checks`, `passed: hyperfart-plot cli tests` (46 `ok:` lines, 0.255 s
standalone), the runtime dependency gate (2 binaries, 25 product source files),
the Python standard-library import gates (20 files, 213 imports: 206 stdlib, 7
local; `bench` 8 files, 124 imports: 117 stdlib, 7 local), and the 318-probe
differential marker. `python3 test/verify_documentation.py ./bin/hyperfart`
exited 0 in 0.051 s (7 files, 163 links, 139 anchors); `python3
test/test_probe_definitions.py` exited 0 in 0.038 s; `python3
test/test_python_imports.py` exited 0 in 0.136 s; `python3
test/test_python_imports.py bench` exited 0 in 0.072 s; `sh
test/test_install.sh ./bin/hyperfart` exited 0 in 0.036 s; and `git diff
--check` exited 0. After the build `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09...` and `bin/hyperfart-plot` is 225,048 bytes sha256
`21a0ad9dcb23001082e6217264c85b5ac60cb53ecdacdc68292d65b4381af7a3`, 8,192 bytes
above the 216,856-byte baseline. The whole shipped set is 623,464 bytes, 44.84%
of the 1,390,536-byte reference.

Compatibility and findings: `docs/compatibility.md` updates the
`advanced_statistics.py` row, records 14 match/extension items with
`--time-unit` conversion added and 21 deliberate documented divergences with
the remaining 3-decimal/range-line and 17-significant-digit scientific notation
formatting difference retained, and notes this increment covers the
`--time-unit` conversion subpart; historical phase 2 increment 1 ranking and
increment 2 and 3 records remain unchanged. `docs/usage.md` and `README.md`
document the option and current plot size and hash. All 24 `bench/*.json` hashes
are unchanged; the grep `hyperfart-plot|38aa3f58|21a0ad9d|216856|216,856|225048|225,048`
over `bench/*.json` returned no matches (exit 1), so no artifact refresh was
required or performed. `STATE.md` and `docs/FINDINGS.md` were not edited; F3
remains deferred, F4 and F10 remain open, and F21 remains closed. No workflow,
Makefile, gate, job, or dependency changed; expected CI duration change is
small test-run overhead only within the observed 108-150 s host variance, and
the observed PR CI job duration is recorded in the PR report.


## Phase 2 increment 5 record: hyperfart-plot `-w` short form for `--moving-average-width`

This increment ran on branch `phase-2-increment-5-plot-short-width` from `main`
at `7212191704f4c726429e09e8b08e9c03084232b7` and changed
`src/hyperfart_plot.f90`, `test/test_hyperfart_plot.py`, `README.md`,
`docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bin/**` tracked content,
`bench/**`, `STATE.md`, or `docs/FINDINGS.md` change occurred, and no branch was
deleted or merged. Pinned `/tmp/hf-ref-impl/scripts/plot_progression.py` at
`c5161524980522320c7d3425e714cc0965a869a5` lines 38-44 register
`-w`/`--moving-average-width` with `type=int` and `metavar="num_runs"`, and
lines 66-74 select `max(1, num // 5)` by default and
`args.moving_average_width` otherwise; a standard-library `argparse` probe
accepts `-w 3`, `-w3`, and `-w=3` and rejects invalid, empty, and missing
values with exit 2.

Implementation: `src/hyperfart_plot.f90` shares the separate-value branch
between `--moving-average-width` and `-w`, keeps the long equals branch
unchanged, and adds a `-w` attached/equals branch that routes `-w N`, `-wN`,
and `-w=N` through `parse_moving_average_width_value` with the same 1..10000
bounds, default `max(1, N/5)`, duplicate rejection across all width forms, and
`--progression` requirement. Missing, empty, non-integer, negative, zero,
out-of-range, duplicate, mixed duplicate, and progression-less forms exit 2
with lowercase `error:` and usage; `--progression --no-moving-average -w 3`
still validates the width and suppresses the curve. Help and `fail_cli` add
`[-w N]` before `[--moving-average-width N]`, and help adds a `-w N` option line
with the preserved long-option description. `src/plot_render.f90` is unchanged.

Baseline and pre-change evidence: before edits `main` was clean at
`7212191704f4c726429e09e8b08e9c03084232b7`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 225,048 bytes sha256
`21a0ad9dcb23001082e6217264c85b5ac60cb53ecdacdc68292d65b4381af7a3`; shipped
set was 623,464 bytes, 44.84% of the 1,390,536-byte reference; reference was
1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`, accuracy
`b696c5b5732387c5ec357856bb97fee41747504534c7a18afeccd53961925a61`,
differential `a257e75b092e047f8fb882a094653694a5910adae6931f4c5373463275779c6e`,
and current-tree baseline
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200` matched
the charter; repeat artifacts scoreboard repeat 2 `d1a9d6b5...` 2,406,579 B,
repeat 3 `96b34bcf...` 2,408,274 B, accuracy repeat 2 `f7c999ed...` 759,335 B,
repeat 3 `95702d5c...` 760,542 B; `STATE.md` remained 710 bytes sha256
`3c12c436...` and `docs/FINDINGS.md` remained sha256 `f941f1fc...`. The saved
pre-change binary `/tmp/hf-plot-inc5/hyperfart-plot-pre` (225,048 bytes sha256
`21a0ad9d...`) exited 2 on `--progression -w 3`, `--progression -w3`, and
`--progression -w=3` with `error: unknown option '-w'`, `'-w3'`, and `'-w=3'`;
the updated Python CLI test exited 1 against that binary at the updated
`--help` usage assertion.

Default invariance, behavior, and tests: direct `cmp` confirmed identical
pre-change and post-change default progression terminal (4,701 bytes sha256
`c6571abf...`), SVG (4,133 bytes sha256 `230ca16e...`), and HTML (4,247 bytes
sha256 `6ec0925d...`) bytes and identical long-form `--moving-average-width 3`
terminal, SVG, and HTML bytes. `-w 3`, `-w3`, and `-w=3` match the long-form
terminal, SVG, and HTML bytes exactly and repeat deterministically;
`--progression --no-moving-average -w 3` matches the long form and prints
`moving_average_width=none`. `test/test_hyperfart_plot.py` updates help
assertions and adds four `ok:` groups for aliases, repeat determinism,
SVG/HTML equivalence, no-moving-average interaction, default pre-change bytes,
and validation errors; `python3 test/test_hyperfart_plot.py
./bin/hyperfart-plot` exited 0 in 0.28 s with 50 `ok:` lines, and `./bin/test_plot`
exited 0 in 0.00 s with 866 `ok:` lines.

Gates and after-state: `make clean && make build && make test` exited 0 in
77.12 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all
markers intact, including leak audit (11 cases), PTY progress rendering,
install target checks, `passed: hyperfart-plot cli tests`, the runtime
dependency gate (2 binaries, 25 product source files), the Python
standard-library import gates (20 files, 213 imports: 206 stdlib, 7 local;
`bench` 8 files, 124 imports: 117 stdlib, 7 local), and the 318-probe
differential marker. `python3 test/verify_documentation.py ./bin/hyperfart`
exited 0 in 0.05 s (7 files, 163 links, 139 anchors); `python3
test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.13 s; `python3
test/test_python_imports.py bench` exited 0 in 0.07 s; `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.04 s; and `git diff --check` exited 0 in 0.01 s.
After the build `bin/hyperfart` remains 398,416 bytes sha256 `395e9f09...` and
`bin/hyperfart-plot` is 225,048 bytes sha256
`8fec8a7592c7355e306f18216c023ae67b7e05e45a2b9f5bc85ef4f4c60a5bc9`, unchanged in
size from the 225,048-byte baseline with a changed hash. The whole shipped set
is 623,464 bytes, 44.84% of the 1,390,536-byte reference.

Compatibility and findings: `docs/compatibility.md` moves the `-w` short forms
out of the `plot_progression.py` divergence list into match/extension for
`-w N`, `-wN`, and `-w=N` aliases with the same 1..10000 bounds, default
`max(1, N/5)`, progression-only requirement, and unchanged output, keeps
reference argparse diagnostics and integer bounds recorded separately, records
15 match/extension items and 20 deliberate documented divergences, notes this
increment covers the `-w` alias subpart, and updates the current plot hash.
`docs/usage.md` and `README.md` document the aliases and current size and hash;
historical rankings and increment 2 through 4 records remain unchanged.
`STATE.md` and `docs/FINDINGS.md` were not edited; F3 remains deferred, F4 and
F10 remain open, and F21 remains closed.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts, and `STATE.md` and `docs/FINDINGS.md` hashes are unchanged. The grep
`hyperfart-plot|21a0ad9d|8fec8a75|225048|225,048` over `bench/*.json` returned
no matches (exit 1), so no artifact refresh was required or performed. This
increment changes plot source, tests, and docs only with no workflow, Makefile,
gate, job, or dependency change; expected CI duration change is small test-run
overhead only within the observed 108-150 s host variance for the single `test
(ubuntu-latest)` job, far below the 30-minute timeout, and the observed PR CI
job duration is recorded in the PR report. Falsifiers: any byte mismatch for a
`-w` alias, any accepted invalid or progression-less form, any default or
long-form output change, or any help, usage, compatibility, current-hash, or
artifact drift would refute the claims; no such mismatch was observed.

## Phase 2 increment 6 record: hyperfart-plot `--min`/`--t-min` histogram lower bound

This increment ran on branch `phase-2-increment-6-plot-histogram-min` from
`main` at `2a258b27283d6c4d53fe75a3e84cdd9d3f69943a` and changed
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `src/plot_stats.f90`,
`test/test_plot.f90`, `test/test_hyperfart_plot.py`, `README.md`,
`docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred, and no branch was deleted or merged.
Pinned `/tmp/hf-ref-impl/scripts/plot_histogram.py` at
`c5161524980522320c7d3425e714cc0965a869a5` lines 53-59 register `--min`/`--t-min`
as float options, lines 86-90 default to the data minimum, and line 106 passes
`range=(value_min, value_max)`; `--max`/`--t-max` remains queued.

Implementation: `src/plot_stats.f90` adds pure
`histogram_lower_bound_valid(lower_bound, data_max)` requiring finite values
and `data_max > lower_bound`. `src/plot_render.f90` adds optional `lower_bound`
to `compute_histogram`; without it the existing `[min, max]` and all-equal
one-bin path is unchanged, and with it bins span `[lower_bound, data_max]`,
samples strictly below the bound are excluded, endpoints are included, the
sample header stays the total input count, empty lower bins remain, and
all-equal data with `lower < data_max` uses the requested bin count with all
samples in the last bin. `src/hyperfart_plot.f90` parses `--min VALUE`,
`--min=VALUE`, `--t-min VALUE`, and `--t-min=VALUE`, validates finite decimal
syntax, rejects missing, empty, invalid, non-finite, and duplicate same or mixed
alias forms with exit 2 and lowercase `error:` plus usage, requires histogram
output like `--bins`, and after parsing all files validates `lower < data
maximum` for every command in every file before any stdout or chart file write;
the bound applies to terminal and SVG/HTML histogram output while progression,
whisker, comparison, parametrized, and non-histogram chart paths are unchanged.
Help and usage add `[--min VALUE]` and the `--min VALUE, --t-min VALUE` option
line; `src/plot_render.f90` changes otherwise stay on the optional histogram
path.

Baseline and pre-change evidence: before edits `main` was clean at
`2a258b27283d6c4d53fe75a3e84cdd9d3f69943a`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 225,048 bytes sha256
`8fec8a7592c7355e306f18216c023ae67b7e05e45a2b9f5bc85ef4f4c60a5bc9`; shipped
set was 623,464 bytes, 44.84% of the 1,390,536-byte reference; reference
1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`264ac8d...`, accuracy `b696c5b...`, differential `a257e75...`, and current-tree
baseline `80be620...`; repeat artifacts scoreboard repeat 2 `d1a9d6b5...`
2,406,579 B, repeat 3 `96b34bcf...` 2,408,274 B, accuracy repeat 2 `f7c999ed...`
759,335 B, repeat 3 `95702d5c...` 760,542 B; `STATE.md` 811 bytes sha256
`a2142afb...` and `docs/FINDINGS.md` sha256 `f941f1fc...`. The saved pre-change
binary `/tmp/hf-plot-inc6/hyperfart-plot-pre` exited 2 on `--histogram --min 0`
and `--histogram --t-min 0` with `error: unknown option`; compiling updated
`test/test_plot.f90` against saved pre-change plot modules failed with missing
`histogram_lower_bound_valid` and four-argument `compute_histogram` errors; and
updated `test/test_hyperfart_plot.py` against the old binary exited 1 at the
help usage assertion.

Default invariance, behavior, and tests: direct `cmp` confirmed identical
pre-change and post-change default histogram terminal (2,890 bytes sha256
`e3aa943c...`), SVG (4,310 bytes sha256 `68a6dd4e...`), and HTML (4,422 bytes
sha256 `b8781d36...`) bytes; the Python test pins those sizes and hashes. All
four `--min`/`--t-min` forms and `--bins`/inside/below-minimum/multi-file cases
produced expected labels, counts, exclusions, endpoint inclusion, total sample
headers, and per-command data maxima; progression and comparison sections stayed
identical; terminal, SVG, and HTML lower-bound output repeated deterministically
with valid SVG/HTML structure; validation errors for missing, empty, invalid,
`nan`, `inf`, `-inf`, overflow, duplicate same and mixed aliases,
`lower >= data_max`, missing histogram output, non-histogram selectors, and
conflicting selectors exited 2 with empty stdout, lowercase `error:`, usage, and
no chart file. `./bin/test_plot` exited 0 in 0.00 s with 907 `ok:` lines;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.29 s
with 56 `ok:` lines.

Gates and after-state: `make clean && make build && make test` exited 0 in
77.52 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all
markers intact, including leak audit (11 cases), PTY progress rendering,
install target checks, `passed: hyperfart-plot cli tests`, the runtime
dependency gate (2 binaries, 25 product source files), the Python
standard-library import gates (20 files, 213 imports: 206 stdlib, 7 local;
`bench` 8 files, 124 imports: 117 stdlib, 7 local), and the 318-probe
differential marker. `python3 test/verify_documentation.py ./bin/hyperfart`
exited 0 in 0.06 s with 7 files, 164 links, 140 anchors; 27 help options, 30
documented options, 3 documented exceptions; 27 long options, 17 short
options, 8 man sections, 3 completions; and 318 probes. `python3
test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.14 s; `python3
test/test_python_imports.py bench` exited 0 in 0.08 s; `sh
test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s; and `git diff
--check` exited 0 in 0.007 s. After the build `bin/hyperfart` remains 398,416
bytes sha256 `395e9f09...` and `bin/hyperfart-plot` is 225,048 bytes sha256
`407160afd0bb63900c67e570d231e6fcebf49c034976a280bae9431b5b32b3aa`, unchanged in
size from the 225,048-byte baseline with a changed hash. The whole shipped set
is 623,464 bytes, 44.84% of the 1,390,536-byte reference.

Compatibility, findings, and no-refresh: `docs/compatibility.md` moves
`--min`/`--t-min` out of the `plot_histogram.py` divergence list into
match/extension, records 16 match/extension items and 19 deliberate documented
divergences retaining `--max`/`--t-max`, notes this increment covers the
`--min`/`--t-min` lower bound, and updates the current plot hash; historical
phase 2 increment 1 ranking and increment 2 through 5 records remain unchanged.
`STATE.md` and `docs/FINDINGS.md` were not edited; F3 remains deferred, F4 and
F10 remain open, and F21 remains closed. All 24 `bench/*.json` hashes are
unchanged and `STATE.md`/`docs/FINDINGS.md` hashes are unchanged; the grep
`hyperfart-plot|8fec8a75|407160af|225048|225,048` over `bench/*.json` returned
no matches (exit 1), so no artifact refresh was required or performed. This
increment changes plot source, tests, and docs only with no workflow, Makefile,
gate, job, or dependency change; expected CI duration change is small test-run
overhead only, about 0-5 s within the observed 108-150 s host variance, and the
observed PR CI job duration is recorded in the PR report. Falsifiers: any
default histogram byte mismatch, changed non-histogram chart or section bytes,
wrong range, exclusion, count, or label, accepted invalid or duplicate or
`lower >= data_max` or histogram-less invocation, or help, usage, compatibility,
current-hash, or artifact drift would refute the claims; none was observed.

## Phase 2 increment 7 record: hyperfart-plot `--max`/`--t-max` histogram upper bound

This increment ran on branch `phase-2-increment-7-plot-histogram-max` from
`main` at `54118dda82cc09f33b7400f18f6453489923742b` and changed
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `src/plot_stats.f90`,
`test/test_plot.f90`, `test/test_hyperfart_plot.py`, `README.md`,
`docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred, and no branch was deleted or merged.
Pinned `/tmp/hf-ref-impl/scripts/plot_histogram.py` at
`c5161524980522320c7d3425e714cc0965a869a5` lines 60-66 register `--max`/`--t-max`
as float options, lines 91-95 default to the data maximum, and line 106 passes
`range=(value_min, value_max)`; this increment implements the upper bound and
combined range, completing the histogram display range.

Implementation: `src/plot_stats.f90` adds pure
`histogram_upper_bound_valid(upper_bound, data_min)` requiring finite values and
`data_min < upper_bound`, and pure `histogram_range_valid(lower_bound,
upper_bound)` requiring finite values and `lower_bound < upper_bound`; the existing
`histogram_lower_bound_valid` is unchanged. `src/plot_render.f90` adds optional
`upper_bound` after optional `lower_bound` to `compute_histogram`; without bounds
the existing `[min, max]` and all-equal one-bin path is unchanged, and with
bounds the effective range is `[lower_bound or data_min, upper_bound or
data_max]`, requiring upper above lower, excluding samples strictly outside the
inclusive endpoints, keeping the total sample header, keeping empty bins with
count 0, binning all-equal data with `upper > value` over `[value, upper]` with
requested bin count and values at the lower endpoint in the first bin, and
returning all-zero counts when a combined range contains no samples.
`src/hyperfart_plot.f90` parses `--max VALUE`, `--max=VALUE`, `--t-max VALUE`,
and `--t-max=VALUE` with shared finite decimal validation, rejects missing,
empty, invalid, non-finite, overflowing, and duplicate same or mixed alias forms
with exit 2 and lowercase `error:` plus usage, requires histogram output like
`--bins` and `--min`, and after parsing all files validates before any stdout or
chart file write that `lower < upper` when both bounds are set, `lower <
data_max` when only the lower bound is set, and `data_min < upper` when only the
upper bound is set. Bounds apply to terminal and SVG/HTML histogram output while
progression, whisker, comparison, parametrized, and non-histogram chart paths
are unchanged. Help and usage add `[--max VALUE]` and the `--max VALUE, --t-max
VALUE` option line.

Baseline and pre-change evidence: before edits `main` was clean at
`54118dda82cc09f33b7400f18f6453489923742b`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 225,048 bytes sha256
`407160afd0bb63900c67e570d231e6fcebf49c034976a280bae9431b5b32b3aa`; shipped
set was 623,464 bytes, 44.84% of the 1,390,536-byte reference; reference
1,390,536 bytes sha256
`81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf`, `hyperfine
2.0.0` at pin `c5161524980522320c7d3425e714cc0965a869a5`; canonical scoreboard
`264ac8d...`, accuracy `b696c5b...`, differential `a257e75...`, and current-tree
baseline `80be620...`; repeat artifacts scoreboard repeat 2 `d1a9d6b5...`
2,406,579 B, repeat 3 `96b34bcf...` 2,408,274 B, accuracy repeat 2 `f7c999ed...`
759,335 B, repeat 3 `95702d5c...` 760,542 B; `STATE.md` 912 bytes sha256
`ae47f31a...` and `docs/FINDINGS.md` sha256 `f941f1fc...`. The saved pre-change
binary `/tmp/hf-plot-inc7/hyperfart-plot-pre` exited 2 with empty stdout on
`--histogram --max 1 invariance.json` and `--histogram --t-max 1 invariance.json`
with `error: unknown option '--max'` and `error: unknown option '--t-max'`;
compiling updated `test/test_plot.f90` against saved pre-change plot modules
failed with missing `histogram_upper_bound_valid` and `histogram_range_valid`
symbols and `upper_bound` keyword errors; updated `test/test_hyperfart_plot.py`
against the old binary exited 1 at the help usage assertion.

Default invariance, behavior, and tests: direct `cmp` confirmed identical
pre-change and post-change default histogram terminal (4,028 bytes sha256
`d708bd3d...`), SVG (6,144 bytes sha256 `3b8aa41e...`), and HTML (6,256 bytes
sha256 `529ace67...`) bytes, and identical `--min 0 --bins 4` terminal (3,037
bytes sha256 `1eb109d5...`), SVG (3,778 bytes sha256 `8969a699...`), and HTML
(3,890 bytes sha256 `d8683d97...`) bytes; the Python test pins those sizes and
hashes. All four `--max`/`--t-max` forms and mixed combined `--min`/`--max` forms
produced expected ranges, counts, endpoint inclusion, exclusions, total sample
headers, and per-command data minima; all-equal data with an upper bound binned
over `[value, upper]` with values in the first bin; combined range `[11, 20]`
produced all-zero counts while retaining sample headers; multi-file runs used
each command's own minimum; progression, comparison, and parametrized sections
stayed identical; terminal, SVG, and HTML upper and combined output repeated
deterministically with valid XML/HTML structure; validation errors for missing,
empty, invalid, `nan`, `inf`, `-inf`, overflow, duplicate same and mixed aliases,
`upper <= data_min`, `min >= max`, missing histogram output, non-histogram
selectors, and conflicting selectors exited 2 with empty stdout, lowercase
`error:`, usage, and no chart file. `./bin/test_plot` exited 0 in 0.00 s with 967
`ok:` lines; `python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0
in 0.31 s with 64 `ok:` lines.

Gates and after-state: `make clean && make build && make test` exited 0 in
73.61 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all
markers intact, including leak audit (11 cases), PTY progress rendering, install
target checks, `passed: hyperfart-plot cli tests`, the runtime dependency gate (2
binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1), the
Python standard-library import gates (20 files, 213 imports: 206 stdlib, 7
local; `bench` 8 files, 124 imports: 117 stdlib, 7 local), and the 318-probe
differential marker (231 match, 83 diverge, 4 unavailable, 0
nondeterministic). `python3 test/verify_documentation.py ./bin/hyperfart` exited
0 in 0.05 s (7 files, 164 links, 140 anchors; 27 help options, 30 documented
options, 3 documented exceptions; 27 long options, 17 short options, 8 man
sections, 3 completions; 318 probes); `python3 test/test_probe_definitions.py`
exited 0 in 0.03 s; `python3 test/test_python_imports.py` exited 0 in 0.14 s;
`python3 test/test_python_imports.py bench` exited 0 in 0.07 s; `sh
test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and `git diff --check`
exited 0 in 0.00 s. After the build `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09...` and `bin/hyperfart-plot` is 225,048 bytes sha256
`3dec4e862f4c459cab2c010ebd5d05fb3f396d3062feb7c706c7963fa9c8dfa1`, unchanged in
size from the 225,048-byte baseline with a changed hash from `407160af...`. The
whole shipped set is 623,464 bytes, 44.84% of the 1,390,536-byte reference.

Compatibility, findings, and no-refresh: `docs/compatibility.md` moves
`--max`/`--t-max` out of the `plot_histogram.py` divergence list into
match/extension with finite-value validation, histogram-output requirement,
effective upper and combined bounds, out-of-range exclusion, endpoint inclusion,
empty in-range zero-count bins, and unchanged default bytes; `Matrix decisions`
records 17 match/extension items and 18 deliberate documented divergences, notes
this increment covers `--max`/`--t-max` and completes the histogram display
range, and updates the current plot hash; historical phase 2 increment 1 ranking
and increment 2 through 6 records remain unchanged. `docs/usage.md` and
`README.md` document the upper bound, combined range, validation, exit status,
examples, and current hashes. `STATE.md` and `docs/FINDINGS.md` were not edited;
F3 remains deferred, F4 and F10 remain open, and F21 remains closed. All 24
`bench/*.json` hashes are unchanged and `STATE.md`/`docs/FINDINGS.md` hashes are
unchanged; the grep `hyperfart-plot|407160af|3dec4e86|225048|225,048` over
`bench/*.json` returned no matches (exit 1), so no artifact refresh was required
or performed. This increment changes plot source, tests, and docs only with no
workflow, Makefile, gate, job, or dependency change; expected CI duration change
is small test-run overhead only, about 0-5 s within the observed 108-150 s host
variance, and the observed PR CI job duration is recorded in the PR report.
Falsifiers: any default histogram or existing `--min` byte mismatch, changed
non-histogram chart or section bytes, wrong range, exclusion, endpoint, count,
label, or all-equal behavior, accepted invalid or duplicate or `upper <=
data_min` or `min >= max` or histogram-less invocation, or help, usage,
compatibility, current-hash, or artifact drift would refute the claims; none was
observed.

## Phase 2 increment 8 record: hyperfart-plot `--title` chart title

This increment ran on branch `phase-2-increment-8-plot-title` from `main` at
`e26f9c4f169f1e733b4647d55371bd5c1f90180b` and changed
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. Pinned
`/tmp/hf-ref-impl/scripts/plot_histogram.py:25,116-117`,
`plot_whisker.py:29,63-64`, `plot_progression.py:36,76-77`, and
`plot_benchmark_comparison.py:31,78-79` register `--title` and call
`plt.title(args.title)` when truthy; `plot_parametrized.py` has no `--title`
option. The implementation matches that title role for histogram, progression,
whisker, and comparison charts and records the SVG `<title>`/HTML `<title>`
output form, stricter validation, and no terminal title as the match/extension
decision.

Implementation: `src/plot_render.f90` adds optional `title` to
`render_svg_histogram`, `render_svg_progression`, `render_svg_whisker`, and
`render_svg_comparison`; present uses exactly `xml_escape(title)` with no
prefix, absent keeps the existing fixed titles. `render_html_document` escapes
its raw title argument once, so the HTML `<title>` matches the SVG `<title>` and
the inline SVG matches `--svg` bytes apart from the XML declaration removal.
`src/hyperfart_plot.f90` parses `--title TEXT` and `--title=TEXT` verbatim,
rejects missing, empty, and duplicate same or mixed forms with exit 2 and
lowercase `error:` plus usage before reading inputs or writing files, requires
`--svg` or `--html`, and rejects `--parametrized` with or without chart output.
Default SVG/HTML bytes, terminal summary and terminal chart bytes, and
parametrized output are unchanged. Help and usage add `[--title TEXT]` and the
`  --title TEXT   set the SVG and HTML chart title (requires --svg or --html)`
line.

Baseline and pre-change evidence: before edits `main` was clean at
`e26f9c4f169f1e733b4647d55371bd5c1f90180b`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 225,048 bytes sha256
`3dec4e862f4c459cab2c010ebd5d05fb3f396d3062feb7c706c7963fa9c8dfa1`; shipped set
was 623,464 bytes, 44.84% of the 1,390,536-byte reference; canonical artifacts
scoreboard `264ac8d...`, accuracy `b696c5b...`, differential `a257e75...`, and
current-tree baseline `80be620...`; `STATE.md` 1,013 bytes sha256
`8bc373c1...` and `docs/FINDINGS.md` sha256 `f941f1fc...`. The saved pre-change
binary `/tmp/hf-plot-inc8/hyperfart-plot-pre` exited 2 with empty stdout on
`--title "x" results.json` and `--title=x results.json` with
`error: unknown option '--title'` and `error: unknown option '--title=x'`;
compiling updated `test/test_plot.f90` against saved pre-change plot modules
exited 2 with `Error: More actual than formal arguments in procedure call`;
updated `test/test_hyperfart_plot.py` against the old binary exited 1 at the
help usage assertion.

Default invariance, behavior, and tests: direct comparison against the saved
pre-change binary confirmed identical default terminal, SVG, and HTML bytes for
all five chart types. Sizes and sha256 prefixes: histogram terminal 3,030 bytes
`eb0b3f8b...`, SVG 4,689 bytes `409af0eb...`, HTML 4,801 bytes `023ed1e6...`;
progression terminal 4,701 bytes `c6571abf...`, SVG 4,133 bytes `230ca16e...`,
HTML 4,247 bytes `6ec0925d...`; whisker terminal 4,863 bytes `7895b998...`, SVG
7,491 bytes `72529abf...`, HTML 7,601 bytes `51a9af0b...`; comparison terminal
1,950 bytes `35131bc5...`, SVG 1,784 bytes `7365a04d...`, HTML 1,897 bytes
`db5fbda3...`; parametrized terminal 2,170 bytes `d4b352c4...`, SVG 2,726 bytes
`2cb36433...`, HTML 2,846 bytes `7cc405d3...`. The Python title group pins the
default SVG and HTML sizes and hashes and normalized terminal sizes and hashes
(floats replaced with `<FLOAT>`), and title tests cover both option
forms for histogram default, progression, whisker, and comparison, escaped
special characters (`& < > " '`) and a control byte as U+FFFD, no fixed prefix,
single `<title>` per SVG and document plus inline title in HTML, matching inline
SVG, repeat determinism, title bytes differing from default only on the title
text, and unchanged terminal summary and chart bytes. Fortran
`test_title_render` checks all four SVG renderers and `render_html_document`
with and without a title, exact escaped text, fixed-title equality when absent,
and deterministic repeated bytes. Validation tests cover missing, empty
separate, empty equals, duplicate separate, duplicate equals, duplicate mixed,
no `--svg`/`--html`, and parametrized combinations with exit 2, empty stdout,
lowercase `error:`, usage, and no chart file. `./bin/test_plot` exited 0 in
0.00 s with 1,004 `ok:` lines; `python3 test/test_hyperfart_plot.py
./bin/hyperfart-plot` exited 0 in 0.35 s with 67 `ok:` lines.

Gates and after-state: `make clean && make build && make test` exited 0 in
76.39 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including leak audit (11 cases), PTY progress rendering, install target
checks, `passed: hyperfart-plot cli tests`, the runtime dependency gate (2
binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1), the
Python standard-library import gates (20 files, 213 imports: 206 stdlib, 7
local; `bench` 8 files, 124 imports: 117 stdlib, 7 local), and the 318-probe
differential marker (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s (7
files, 164 links, 140 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; 318 probes); `python3 test/test_probe_definitions.py` exited 0 in
0.03 s; `python3 test/test_python_imports.py` exited 0 in 0.15 s; `python3
test/test_python_imports.py bench` exited 0 in 0.07 s; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and `git
diff --check` exited 0 in 0.01 s. After the build `bin/hyperfart`
remains 398,416 bytes sha256 `395e9f09...` and `bin/hyperfart-plot` is 229,144
bytes sha256 `6753409d33e89ede1dc1157dada81d98b58c246ec2f2681c0b1a6d302cc5711c`,
4,096 bytes above the 225,048-byte baseline. The whole shipped set is 627,560
bytes, 45.13% of the 1,390,536-byte reference.

Compatibility, findings, and no-refresh: `docs/compatibility.md` moves `--title`
out of the four chart-script divergence lists into match/extension with
escaped SVG/HTML title text, no fixed prefix, unchanged default and terminal
bytes, and stricter validation, records 18 match/extension items and 17
deliberate documented divergences, notes phase 2 increment 8 covers `--title`,
and updates the current plot hash; the 9 accepted non-goals are unchanged;
`plot_parametrized.py` remains without `--title`. `docs/usage.md` and
`README.md` document the option, validation, escaping, examples, and current
hashes. `STATE.md` and `docs/FINDINGS.md` were not edited; F3 remains deferred,
F4 and F10 remain open, and F21 remains closed. All 24 `bench/*.json` hashes are
unchanged; the grep `hyperfart-plot|6753409d|3dec4e86|229144|229,144` over
`bench/*.json` returned no matches (exit 1), so no artifact refresh was required
or performed. This increment changes plot source, tests, and docs only with no
workflow, Makefile, gate, job, or dependency change; expected CI duration change
is about 0-5 s from added tests within the observed 107-146 s host variance, and
the observed PR CI job duration is recorded in the PR report. Falsifiers: any
default terminal, SVG, or HTML byte mismatch, changed terminal bytes with
`--title`, fixed prefix or double-escaping in a title, wrong escaped character
or control replacement, accepted invalid or duplicate or chart-less or
parametrized `--title`, or help, usage, compatibility, current-hash, or artifact
drift would refute the claims; none was observed.

## Phase 2 increment 9 record: hyperfart-plot --log-count histogram logarithmic count axis

This increment ran on branch `phase-2-increment-9-plot-log-count` from `main`
at `f1fe7ce3dd1ad0bd07ef0eb6a2cfc8ca7464820f` and changed
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-8-plot-title` was deleted as housekeeping before creating the
increment branch; no remote branch was changed and no merge to `main` occurred.
Pinned `/tmp/hf-ref-impl/scripts/plot_histogram.py` at
`c5161524980522320c7d3425e714cc0965a869a5` registers `--log-count` with
`action="store_true"` at lines 67-71 and calls `plt.yscale("log")` when set and
`plt.ylim(0, None)` otherwise at lines 119-122; the other four plot scripts
have no `--log-count`. The script leaves bin counts unchanged, accepts
duplicate flags, leaves zero-count bins at 0, and has no terminal rendering.
The implementation matches the opt-in histogram log-count role and records
hyperfart's deterministic integer `log(count + 1)` terminal/SVG/HTML bar
scaling with per-command maximum normalization, unchanged counts, labels,
headers, geometry, and default bytes, and stricter validation (duplicate
rejected and histogram output required) as the match/extension decision.

Implementation: `src/plot_render.f90` adds pure public
`histogram_log_bar(count, max_count, extent)`: it returns 0 when `count <= 0`,
`max_count <= 0`, or `extent <= 0`, else
`min(extent, max(1, floor(log(count + 1) / log(max_count + 1) * extent)))` using
the natural-log intrinsic. `render_terminal_histogram` takes optional
`log_count` (default false, extent 40); `render_svg_histogram` takes optional
`log_count` after optional `title` and forwards it to `append_svg_panel`
(extent 100) with `y = baseline - height`. Absent or false keeps the existing
linear formulas byte for byte. `src/hyperfart_plot.f90` parses only the exact
`--log-count` flag, rejects a duplicate with exit 2 and
`error: option '--log-count' specified more than once`, keeps `--log-count=1`
on the unknown-option path, and validates histogram chart eligibility with the
same predicate as `--bins`/`--min`/`--max` before reading inputs or writing
files. `write_histogram_output` combines `--title` and `--log-count`. Help and
usage add `[--log-count]` and
`  --log-count    scale histogram bars by log(count + 1)`.

Baseline and pre-change evidence: before edits `main` was clean at
`f1fe7ce3dd1ad0bd07ef0eb6a2cfc8ca7464820f`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 229,144 bytes sha256
`6753409d33e89ede1dc1157dada81d98b58c246ec2f2681c0b1a6d302cc5711c`; the shipped
set was 627,560 bytes, 45.13% of the 1,390,536-byte reference; canonical
artifacts scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, and current-tree baseline `80be620...`; `STATE.md` 306 bytes
sha256 `6b8d6dee...` and `docs/FINDINGS.md` sha256 `f941f1fc...`. The saved
pre-change binary `/tmp/hf-plot-inc9/hyperfart-plot-pre` exited 2 with empty
stdout on `--log-count` and `--log-count=1` with
`error: unknown option '--log-count'` and
`error: unknown option '--log-count=1'`; compiling updated `test/test_plot.f90`
against saved pre-change plot modules exited 2 with
`Error: Symbol 'histogram_log_bar' referenced at (1) not found in module
'plot_render_mod'`; updated `test/test_hyperfart_plot.py` against the old
binary exited 1 at the updated `--help` synopsis assertion.

Default invariance, behavior, and tests: direct `cmp` against the saved
pre-change binary on `log_a.json` with `--bins 4 --max 4` confirmed identical
terminal 659 bytes `6c2a2d5e...`, SVG 1,130 bytes `c14acf13...`, and HTML 1,242
bytes `429c5821...`; progression terminal 1,971 bytes `8fc5c228...` and SVG
1,768 bytes `46270c89...` were also identical. Existing pinned default hashes
for all five chart types pass unchanged. With `--log-count --bins 4 --max 4`,
the `log_a` counts 15, 3, 1, 0 produce terminal bar lengths 40, 20, 10, 0 and
SVG rectangle `y`/`height` pairs 120/100, 170/50, 195/25, 220/0; the second
fixture with maximum 7 scales to terminal 40, 26, 13, 0 and SVG 100, 66, 33, 0,
showing per-command normalization. All-zero range bins produce empty bars and
zero-height rectangles; all-equal one-bin data gives full 40/100 extent.
Fortran `test_histogram_log_count` checks zero count, zero max, zero extent,
fixed `0,1,3,15` values, full extent, clamping, monotonicity, unchanged
headers/labels/geometry, absent-equals-false, all-equal, and all-zero cases.
The Python log-count group checks terminal/SVG/HTML output for one and multiple
files and multi-command maxima, counts and range labels unchanged with
`--bins`/`--min`/`--max`, HTML inline SVG equality, repeat determinism,
unchanged progression bytes under `--histogram --progression --log-count`,
escaped `--title` with scaled bars, and validation errors for duplicate,
equals form, histogram-less use, and progression/parametrized SVG/HTML with
exit 2, empty stdout, lowercase `error:`, usage, and no chart file. `./bin/test_plot`
exited 0 in 0.00 s with 1,086 `ok:` lines; `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.36 s with 69
`ok:` lines.

Gates and after-state: `make clean && make build && make test` exited 0 in
75.49 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all
markers intact, including leak audit (11 cases), PTY progress rendering,
install target checks, `passed: hyperfart-plot cli tests`, the runtime
dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1), the Python standard-library import gates (20 files, 213
imports: 206 stdlib, 7 local; `bench` 8 files, 124 imports: 117 stdlib, 7
local), and the 318-probe differential marker (231 match, 83 diverge, 4
unavailable, 0 nondeterministic). `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s (7 files, 164 links, 140 anchors; 27 help
options, 30 documented options, 3 documented exceptions; 27 long options, 17
short options, 8 man sections, 3 completions; 318 probes); `python3
test/test_probe_definitions.py` exited 0 in 0.03 s; `python3
test/test_python_imports.py` exited 0 in 0.15 s; `python3
test/test_python_imports.py bench` exited 0 in 0.07 s; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and `git
diff --check` exited 0 in 0.00 s. After the build `bin/hyperfart` remains
398,416 bytes sha256 `395e9f09...` and `bin/hyperfart-plot` is 229,144 bytes
sha256 `bc8a4d31fbd7ef4e8b4ddfe043c990ba2d055790671b93f0d11eb1f97631049c`;
the whole shipped set is 627,560 bytes, 45.13% of the 1,390,536-byte reference.

Compatibility, findings, and no-refresh: `docs/compatibility.md` adds
`--log-count` to the `plot_histogram.py` current-behavior and match/extension
entries, removes it from that row's divergence list, records 19 match/extension
items and 16 deliberate documented divergences, removes `--log-count` from the
divergence list, notes phase 2 increment 9 covers `--log-count`, updates the
current plot hash, leaves the 9 accepted non-goals unchanged, and keeps
`plot_parametrized.py` without `--log-count`. `docs/usage.md` and `README.md`
document the option, integer scaling rule, validation, examples, and current
hashes. `STATE.md` (306 bytes sha256 `6b8d6dee...`) and `docs/FINDINGS.md`
(82,002 bytes sha256 `f941f1fc...`) were not edited; F3 remains deferred, F4 and
F10 remain open, and F21 remains closed. All 24 `bench/*.json` hashes are
unchanged; the grep `hyperfart-plot|6753409d|bc8a4d31|229144|229,144` over
`bench/*.json` returned no matches (exit 1), so no artifact refresh was
required or performed. This increment changes plot source, tests, and docs only
with no workflow, Makefile, gate, job, or dependency change; expected CI
duration change is about 0-5 s from added tests within the observed 127-146 s
host variance, and the observed PR CI job duration is recorded in the PR
report. Falsifiers: any default terminal, SVG, or HTML byte mismatch, any bar
length or height inconsistent with the integer `log(count + 1)` rule, any
shared cross-command normalization, positive height for a zero count, changed
headers, labels, counts, geometry, titles, colors, or XML structure under
`--log-count`, changed non-histogram output, accepted duplicate or equals-form
or histogram-less `--log-count`, changed `bin/hyperfart` or `bench/*.json`
hash, or help, usage, compatibility, current-hash, or artifact drift would
refute the claims; none was observed.


## Phase 2 increment 10 record: hyperfart-plot --log-x parametrized logarithmic parameter axis

This increment ran on branch `phase-2-increment-10-plot-log-x` from `main` at
`54aab4cadd6a98aa398e7a045f18a01fad3a9839` and changed `src/plot_stats.f90`,
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-9-plot-log-count` was deleted as housekeeping before creating
the increment branch; no remote branch was changed and no merge to `main`
occurred. Pinned `/tmp/hf-ref-impl/scripts/plot_parametrized.py` at
`c5161524980522320c7d3425e714cc0965a869a5` registers `--log-x` with
`action="store_true"` and help `Use a logarithmic x (parameter) axis` at lines
31-33 and calls `plt.xscale("log")` when set at lines 110-111; `--log-y` and
`--log-time` remain separate lines 34-40 and 105-108, and the other five plot
scripts have no `--log-x`. The reference script has no non-positive parameter
validation, rejects `--log-x=...` through argparse, accepts duplicate
`--log-x`, and has no terminal output. The implementation matches the opt-in
parametrized log parameter-axis role and records hyperfart's deterministic
integer SVG/HTML x mapping, unchanged terminal output, unchanged y mapping,
labels, title, geometry, and default bytes, and stricter validation (requires
`--parametrized`, duplicate rejected, `--log-x=...` unknown, non-positive
parameters exit 1) as the match/extension decision.

Implementation: `src/plot_stats.f90` adds optional `log_x` to pure public
`parametrized_svg_x`; with `log_x=.true.` and finite positive `value`,
`minimum`, and `maximum` and `maximum > minimum`, it computes
`int(floor((log(value) - log(minimum)) / (log(maximum) - log(minimum)) * real(width, real64)))`
using the natural-log intrinsic, clamps the offset to `[0, width]`, and returns
`left + offset`; equal or reversed bounds keep `left + width / 2`, and any
non-positive or non-finite input avoids `log` and uses the existing linear
clamped mapping. Absent or false preserves the existing linear formula byte for
byte. `src/plot_render.f90` adds optional `log_x` to `render_svg_parametrized`
and `append_svg_parametrized_panel` and passes it to `parametrized_svg_x`; the
shared global `x_min`/`x_max`, y mapping, errorbar heights, cap half-width,
panel geometry, subtitle, labels, title, colors, and XML structure stay
unchanged. `src/hyperfart_plot.f90` parses only the exact `--log-x` flag,
rejects duplicates with exit 2 and
`error: option '--log-x' specified more than once`, keeps `--log-x=1` on the
unknown-option exit 2 path, requires `--parametrized` before inputs are read,
and validates in `validate_parametrized` that every result parameter in every
file is finite and strictly greater than zero, otherwise exiting 1 with
`Error: result N in 'PATH' has non-positive parameter 'NAME' for --log-x`
before `build_parametrized`, chart writing, or stdout output. Terminal
parametrized rendering remains unchanged. Help and usage add `[--log-x]` and
`  --log-x        use a logarithmic parameter x axis (requires --parametrized)`.

Baseline and pre-change evidence: before edits `main` was clean at
`54aab4cadd6a98aa398e7a045f18a01fad3a9839`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 229,144 bytes sha256
`bc8a4d31fbd7ef4e8b4ddfe043c990ba2d055790671b93f0d11eb1f97631049c`; the shipped
set was 627,560 bytes, 45.13% of the 1,390,536-byte reference; canonical
artifacts were scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, and current-tree baseline `80be620...`; `STATE.md` was 407 bytes
sha256 `ea64a534...` and `docs/FINDINGS.md` was 82,002 bytes sha256
`f941f1fc...`. The saved pre-change binary
`/tmp/hf-plot-inc10/hyperfart-plot-pre` exited 2 with empty stdout on
`--parametrized --log-x pa.json`, reporting
`error: unknown option '--log-x'` with the old usage line. Compiling updated
`test/test_plot.f90` against saved pre-change plot modules exited 1 with the
first errors `Error: More actual than formal arguments in procedure call at
(1)` on the added `parametrized_svg_x(..., log_x)` calls. Running updated
`test/test_hyperfart_plot.py` against the pre-change binary exited 1 at the
updated `--help` synopsis assertion in `main`.

Default invariance, behavior, and tests: direct `cmp` against the saved
pre-change binary on the two-file parametrized fixture `pa.json`/`pb.json`
confirmed identical default terminal 2,178 bytes sha256
`d999e548f34659e2bc28894e014ce3709a123897ec7758f4477f4b7101a83de2`, SVG 2,730
bytes sha256
`7c60f2f553ff34973102becb39b421e2c69c610a30da10f2223f45abb7f943cc`, and HTML
2,850 bytes sha256
`f657dcffa8f1a82ed01b053ff68e8f38f04e785dde5e78d7a7e20986f48af490`. Existing
pinned default hashes for all five chart types pass unchanged, including
parametrized normalized terminal 1,594 bytes `4ba3ab57...`, SVG 2,726 bytes
`2cb36433...`, and HTML 2,846 bytes `7cc405d3...`. With `--parametrized
--log-x`, terminal stdout matched default stdout byte for byte. The log-x SVG
maps shared `x_min=1`/`x_max=100` parameters `p=1, 10, 10, 100` to circle `cx`
values `40, 400, 400, 760`; error bars are `x1=40 y1=220 x2=40 y2=215`,
`x1=400 y1=195 x2=400 y2=183`, `x1=400 y1=389 x2=400 y2=372`, and
`x1=760 y1=363 x2=760 y2=340`; caps clamp at `40`-`45` and `755`-`760` or
center at `395`-`405`. Y coordinates, cap y coordinates, subtitle, labels,
title, geometry, and element counts match the linear SVG. HTML with `--log-x`
matched `--svg` log-x bytes apart from XML declaration removal, and repeated
runs were byte-identical. Without `--log-x`, parameters `-2` and `0` exited 0
with linear circles at `40` and `760`; with `--parametrized --log-x --svg` the
same fixture exited 1 with `Error:` naming result, file, and parameter, empty
stdout, and no SVG file. Fortran `test_parametrized_log_x` checks the log map
(`1 -> 40`, `10 -> 400`, `100 -> 760`), equal positive bounds midpoint `400`,
monotonicity, defensive non-positive fallbacks, absent-equals-false linear
output, unchanged terminal output, and SVG element counts, subtitle, labels, y
coordinates, caps, and determinism with only x coordinates changed. The Python
log-x group checks one-file and two-file shared global scale SVG/HTML x
coordinates, unchanged y coordinates, labels, subtitle, title, geometry, and
element counts, HTML inline SVG equality, repeat byte identity, terminal byte
identity with and without `--log-x`, default pinned hashes, non-positive linear
acceptance without `--log-x`, duplicate `--log-x`, `--log-x=1`, `--log-x`
without `--parametrized` (alone and with `--histogram`, `--svg`, `--html`,
`--whisker`, `--progression`, and `--comparison`) exiting 2 with lowercase
`error:` and usage, and zero or negative parameters in a later result or second
file with `--svg`/`--html` exiting 1 with uppercase `Error:`, empty stdout, and
no chart file. `./bin/test_plot` exited 0 in 0.00 s with 1,226 `ok:` lines;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.38 s
with 71 `ok:` lines.

Gates and after-state: `make clean && make build && make test` exited 0 in
75.13 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all
markers intact, including leak audit (11 cases), PTY progress rendering,
install target checks, `passed: hyperfart-plot cli tests`, the runtime
dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1), the Python standard-library import gates (20 files, 213
imports: 206 stdlib, 7 local; `bench` 8 files, 124 imports: 117 stdlib, 7
local), and the 318-probe differential marker (231 match, 83 diverge, 4
unavailable, 0 nondeterministic). `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s (7 files, 164 links, 140 anchors; 27 help
options, 30 documented options, 3 documented exceptions; 27 long options, 17
short options, 8 man sections, 3 completions; 318 probes); `python3
test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.16 s; `python3
test/test_python_imports.py bench` exited 0 in 0.08 s; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.03 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and `git
diff --check` exited 0 in 0.01 s. After the build `bin/hyperfart` remains
398,416 bytes sha256 `395e9f09...` and `bin/hyperfart-plot` is 233,240 bytes
sha256 `6ccb868f813cd388a3c7d1ab9c39d75575fe5713e6583e1642a93528f9b91056`;
the whole shipped set is 631,656 bytes, 45.43% of the 1,390,536-byte reference.

Compatibility, findings, and no-refresh: `docs/compatibility.md` adds
`--log-x` to the `plot_parametrized.py` current-behavior and match/extension
entries, removes it from that row's divergence list, records 20 match/extension
items and 15 deliberate documented divergences, removes `--log-x` from the
divergence list, notes phase 2 increment 10 covers `--log-x`, updates the
current plot hash, leaves the 9 accepted non-goals unchanged, and keeps
`--log-y`/`--log-time` as a divergence. `docs/usage.md` and `README.md` document
the option, deterministic log mapping, validation, examples, and current
hashes. `STATE.md` (407 bytes sha256 `ea64a534...`) and `docs/FINDINGS.md`
(82,002 bytes sha256 `f941f1fc...`) were not edited; F3 remains deferred, F4 and
F10 remain open, and F21 remains closed. All 24 `bench/*.json` hashes are
unchanged; the grep
`hyperfart-plot|bc8a4d31|6ccb868f|229144|229,144|233240|233,240` over
`bench/*.json` returned no matches (exit 1), so no artifact refresh was required
or performed. This increment changes plot source, tests, and docs only with no
workflow, Makefile, gate, job, or dependency change; expected CI duration change
is about 0-5 s from added tests within the observed 113-146 s host variance, and
the observed PR CI job duration is recorded in the PR report. Falsifiers: any
default terminal, SVG, or HTML byte mismatch, any terminal or non-parametrized
chart change under `--log-x`, any circle or errorbar or cap x coordinate
inconsistent with the log formula, changed y coordinates, subtitle, labels,
title, geometry, colors, or XML structure under `--log-x`, HTML inline SVG
mismatch, accepted duplicate or equals-form or parametrized-less `--log-x`,
accepted non-positive parameter with `--log-x`, rejected non-positive parameter
without `--log-x`, accepted `--log-y` or `--log-time`, changed
`bin/hyperfart` or `bench/*.json` hash, or help, usage, compatibility,
current-hash, or artifact drift would refute the claims; none was observed.


## Phase 2 increment 11 record: hyperfart-plot --log-y/--log-time parametrized logarithmic metric axis

This increment ran on branch `phase-2-increment-11-plot-log-y` from `main` at
`0e452d164c459bb3fcc6cc973d83cd69eca0fbc8` and changed `src/plot_stats.f90`,
`src/plot_render.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-10-plot-log-x` was deleted as housekeeping before creating
the increment branch; no remote branch or remote-tracking ref was changed and no
merge to `main` occurred. Pinned `/tmp/hf-ref-impl/scripts/plot_parametrized.py`
at `c5161524980522320c7d3425e714cc0965a869a5` registers `--log-y` and
`--log-time` in one `add_argument` call with `dest="log_y"`,
`action="store_true"`, and help `Use a logarithmic metric y axis` at lines
34-40, calls `plt.yscale("log")` when `args.log_y` is true and
`plt.ylim(0, None)` otherwise at lines 105-108, keeps `--log-x` separate at
lines 31-33 and 110-111 so both axes can be logarithmic together, passes
`yerr=stddevs` at line 100, validates neither zero nor negative y values,
accepts duplicate or alias-spelled flags through argparse, rejects
`--log-y=...` and `--log-time=...` through argparse's explicit-argument error,
and has no terminal output; the other five plot scripts have no
`--log-y`/`--log-time`. The implementation matches the opt-in parametrized
logarithmic metric y-axis flag role for both aliases in one state and records
hyperfart's deterministic integer terminal/SVG/HTML y mapping, shared global
`y_min`/`y_max`, unchanged x mapping, subtitle, labels, title, geometry,
metric label/unit handling, and default bytes, and stricter validation
(duplicate or mixed aliases exit 2, `--log-y=...`/`--log-time=...` unknown,
either alias requires `--parametrized`, and non-positive or non-finite errorbar
bounds `mean - stddev` and `mean + stddev` exit 1) as the match/extension
decision in `docs/compatibility.md`.

Implementation: `src/plot_stats.f90` extends pure public
`parametrized_terminal_column(value, minimum, maximum, log_y)` and
`parametrized_svg_y(value, minimum, maximum, baseline, log_y)` with optional
`log_y` defaulting to `.false.`; with `log_y=.true.`, finite positive `value`,
`minimum`, and `maximum`, and `maximum > minimum`, the terminal column is
`int(floor((log(value) - log(minimum)) / (log(maximum) - log(minimum)) * 31.0_real64))`
clamped to `[0, 31]` and the SVG y is `baseline - offset` with
`offset = int(floor((log(value) - log(minimum)) / (log(maximum) - log(minimum)) * 100.0_real64))`
clamped to `[0, 100]`, using the natural-log intrinsic; equal or reversed bounds
keep terminal column 0 and SVG `baseline - 50`, and non-positive or non-finite
inputs avoid `log` and fall back to the linear clamped formulas. Absent or false
preserves the linear formulas byte for byte. `src/plot_render.f90` adds optional
`log_y` to `render_terminal_parametrized`, `render_svg_parametrized`, and
`append_svg_parametrized_panel` and passes it to the three terminal column and
three SVG y calls; `log_x` stays independent so both mappings apply together,
while header/label/parameter/mean/stddev text, plot width, x coordinates, cap x
coordinates, subtitle, title, geometry, colors, XML structure, and metric
label/unit handling stay unchanged. `src/hyperfart_plot.f90` parses only exact
`--log-y` and `--log-time` into one `log_y_requested`, rejects duplicates and
mixed aliases with exit 2 and `error: option '--log-y' or '--log-time'
specified more than once`, keeps `--log-y=1` and `--log-time=1` unknown, requires
`--parametrized` before inputs are read with `error: option '--log-y' or
'--log-time' requires '--parametrized'`, validates every result's finite
positive bounds `mean - stddev` and `mean + stddev` in `validate_parametrized`
before `build_parametrized`, chart writes, or stdout output with exit 1 and
`Error: result N in 'PATH' has non-positive or non-finite y bounds for parameter
'NAME' and metric 'METRIC' for --log-y/--log-time`, and passes `log_y_requested`
to `write_parametrized_output` and terminal rendering. Help and usage add
`[--log-y|--log-time]` and
`  --log-y, --log-time  use a logarithmic metric y axis (requires --parametrized)`.

Baseline and pre-change evidence: before edits `main` was clean at
`0e452d164c459bb3fcc6cc973d83cd69eca0fbc8`; `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` was 233,240 bytes sha256
`6ccb868f813cd388a3c7d1ab9c39d75575fe5713e6583e1642a93528f9b91056`; the shipped
set was 631,656 bytes, 45.43% of the 1,390,536-byte reference; canonical
artifacts were scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, and current-tree baseline `80be620...`; `STATE.md` was 508 bytes
sha256 `282600b5...` and `docs/FINDINGS.md` was 82,002 bytes sha256
`f941f1fc...`. The saved pre-change binary
`/tmp/hf-plot-inc11/hyperfart-plot-pre` exited 2 with empty stdout on
`--parametrized --log-y pa.json` and `--parametrized --log-time pa.json`,
reporting `error: unknown option '--log-y'` and `error: unknown option
'--log-time'` with the old usage line. Compiling updated `test/test_plot.f90`
against saved pre-change `plot_stats_mod` and `plot_render_mod` modules built
from `HEAD` exited 1 with the first errors
`Error: More actual than formal arguments in procedure call at (1)` on the added
`parametrized_terminal_column(..., .true.)` calls at lines 3115, 3118, 3121, and
3124. Running updated `test/test_hyperfart_plot.py` against the pre-change
binary exited 1 at the updated `--help` synopsis assertion in `main`.

Default-byte invariance, behavior, and tests: direct `cmp` against the saved
pre-change binary on the two-file parametrized fixture `pa.json`/`pb.json`
confirmed identical default terminal 2,170 bytes sha256 `d4b352c4...`, SVG
2,726 bytes sha256 `2cb36433...`, and HTML 2,846 bytes sha256 `7cc405d3...`, and
identical `--log-x` alone output terminal 2,170 bytes `d4b352c4...`, SVG 2,726
bytes `626f7dce...`, and HTML 2,846 bytes `001c7ba7...`. Existing pinned default
hashes for all five chart types in `test/test_hyperfart_plot.py` were not
altered and still pass. With `--parametrized --log-y` on `pa.json`/`pb.json`,
terminal output was 2,170 bytes sha256 `614b9f46...` with log-y plot lines
`plot [--*-............................]`,
`plot [.............--*--..............]`,
`plot [.....................--*--......]`, and
`plot [...........................--*--]`; SVG output was 2,726 bytes sha256
`28bc1508...` with circle `cy` values `214`, `170`, `365`, and `347` for shared
`y_min=9`/`y_max=44`; HTML output was 2,846 bytes sha256 `2b14141b...`.
`--log-time` produced byte-identical terminal, SVG, and HTML output to `--log-y`
in every case, and repeated runs were byte-identical. The pure functions map
`minimum=1` and `maximum=100` values `1`, `10`, and `100` to terminal columns
`0`, `15`, and `31` and SVG offsets `0`, `50`, and `100`; equal positive bounds
map to terminal 0 and SVG `baseline - 50`; non-positive or non-finite inputs fall
back to the linear clamped mapping. On a two-file fixture with means `1`, `10`,
`100` and positive stddev bounds (`y_min=0.5`, `y_max=150`), terminal and
SVG/HTML y coordinates used the shared global range; only terminal plot columns
and SVG/HTML errorbar/cap/circle y coordinates changed, while x coordinates,
subtitle `y_min`/`y_max`, labels, title, geometry, colors, and element counts
stayed unchanged; HTML inline SVG matched `--svg --log-y` bytes apart from XML
declaration removal; `--log-x --log-y` and `--log-x --log-time` applied both
mappings independently. Without either alias, zero and negative y values exited
0 with the linear mapping; with either alias, non-positive lower or upper bounds
in a later result or second file and non-finite bounds exited 1 with uppercase
`Error:`, empty stdout, and no chart file; duplicate, mixed, equals-form, and
parametrized-less invocations exited 2 with lowercase `error:` and usage.
`./bin/test_plot` exited 0 in 0.00 s with 1,396 `ok:` lines;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.41 s
with 74 `ok:` lines.

Gates and after-state: `make clean && make build && make test` exited 0 in
75.37 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all
markers intact, including leak audit (11 cases), PTY progress rendering,
install target checks, `passed: hyperfart-plot cli tests`, the runtime
dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1), the Python standard-library import gates (20 files, 213
imports: 206 stdlib, 7 local; `bench` 8 files, 124 imports: 117 stdlib, 7
local), and the 318-probe differential marker (231 match, 83 diverge, 4
unavailable, 0 nondeterministic). `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 in 0.05 s (7 files, 164 links, 140 anchors; 27 help
options, 30 documented options, 3 documented exceptions; 27 long options, 17
short options, 8 man sections, 3 completions; 318 probes); `python3
test/test_probe_definitions.py` exited 0 in 0.03 s; `python3
test/test_python_imports.py` exited 0 in 0.16 s; `python3
test/test_python_imports.py bench` exited 0 in 0.07 s; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and `git
diff --check` exited 0 in 0.00 s. After the build `bin/hyperfart` remains
398,416 bytes sha256 `395e9f09...` and `bin/hyperfart-plot` is 233,240 bytes
sha256 `ccd33426d259bb03243e8c1f916e3196878fca53cfb8e4b7247e1615e027bed2`;
the whole shipped set is 631,656 bytes, 45.43% of the 1,390,536-byte reference.

Compatibility, findings, and no-refresh: `docs/compatibility.md` adds
`--log-y`/`--log-time` to the `plot_parametrized.py` current-behavior and
match/extension entries, removes them from that row's divergence list, records
21 match/extension items and 14 deliberate documented divergences, notes phase
2 increment 11 covers both aliases, updates the current plot hash, keeps the 9
accepted non-goals and `plot_utils.py` row unchanged, and leaves metric
label/unit handling unchanged. `docs/usage.md` and `README.md` document both
aliases, deterministic log-y mappings, validation, examples, and current hashes.
`STATE.md` (508 bytes sha256 `282600b5...`) and `docs/FINDINGS.md` (82,002 bytes
sha256 `f941f1fc...`) were not edited; F3 remains deferred, F4 and F10 remain
open, and F21 remains closed. All 24 `bench/*.json` hashes are unchanged; the
grep `hyperfart-plot|6ccb868f|ccd33426|233240|233,240` over `bench/*.json`
returned no matches (exit 1), so no artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is about
0-5 s from added Fortran and Python tests within the observed 113-147 s host
variance, and the observed PR CI job duration is recorded in the PR report.
Falsifiers: any default terminal, SVG, or HTML byte mismatch, any change to
`--log-x` alone output, any non-parametrized chart change under
`--log-y`/`--log-time`, any terminal or SVG/HTML y coordinate inconsistent with
the logarithmic formulas, changed x coordinates, subtitle, labels, title,
geometry, colors, XML structure, or metric labels and units under
`--log-y`/`--log-time`, HTML inline SVG mismatch, accepted duplicate or mixed
alias, equals-form, or parametrized-less `--log-y`/`--log-time`, accepted
non-positive or non-finite y bound with either alias, rejected non-positive y
value without either alias, changed `bin/hyperfart` or `bench/*.json` hash, or
help, usage, compatibility, current-hash, or artifact drift would refute the
claims; none was observed.



## Phase 2 increment 12 record: hyperfart-plot --labels comma-separated histogram and whisker labels

This increment ran on branch `phase-2-increment-12-plot-labels` from `main` at
`fd57866d0aa13af75c6e3a668a26a2146fd44d76` and changed `src/plot_render.f90`,
`src/hyperfart_plot.f90`, `test/test_plot.f90`, `test/test_hyperfart_plot.py`,
`README.md`, `docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`,
and `docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-11-plot-log-y` was deleted as housekeeping before creating the
increment branch; no remote branch or remote-tracking ref was changed and no
merge to `main` occurred. Pinned `/tmp/hf-ref-impl/scripts/plot_histogram.py`
at `c5161524980522320c7d3425e714cc0965a869a5` registers `--labels` as a string
at lines 26-28, splits it on commas when non-empty and otherwise falls back to
`result.get("name", result["command"])` at lines 77-80, passes labels to the
matplotlib histogram at lines 101-107, and preserves whitespace and empty
elements through Python `str.split(",")` while accepting duplicate flags and
`--labels=...`; pinned `plot_whisker.py` registers `--labels` at lines 31-33,
uses the same split and fallback at lines 40-43, reorders labels with values
under `--sort-by median` at lines 49-53, and uses labels for the legend and x
ticks at lines 65 and 68. Neither script validates label count, neither has
terminal output, and the other four plot scripts do not accept `--labels`.

Implementation: `src/plot_render.f90` adds optional `label` to
`render_terminal_histogram` and `render_terminal_whisker`, preserving exact
default headers, bin/stat lines, plots, and line counts when absent and adding
`: <label>` before the metadata parenthesis when present; SVG/HTML panels keep
`Command N: <xml_escape(item%command)>`. `src/hyperfart_plot.f90` parses
`--labels TEXT` and `--labels=TEXT`, splits on commas preserving whitespace,
rejects missing or empty values, duplicate option occurrences, empty elements,
duplicate identical labels, count mismatches after the single input parses,
multiple input files, and non-histogram/non-whisker output with exit 2, empty
stdout, and no chart file, and applies labels only to histogram and whisker
panels with median-sort labels following their commands. Help and usage add
`[--labels TEXT]` and the option line; summary headings, comparison,
parametrized, progression, metrics, ranges, titles, bins, counts, default
bytes, and absent-option result `name`/`command` fallback stay unchanged.

Baseline and pre-change evidence: `bin/hyperfart` was 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` was 233,240 bytes sha256
`ccd33426d259bb03243e8c1f916e3196878fca53cfb8e4b7247e1615e027bed2`; the saved
pre-change binary `/tmp/hf-plot-inc12/hyperfart-plot-pre` exited 2 with empty
stdout on `--histogram --labels A,B named.json` and reported
`error: unknown option '--labels'`. Compiling updated `test/test_plot.f90`
against the pre-change `plot_render_mod` exited 1 with `Error: Keyword argument
'label' at (1) is not in the procedure`, and updated
`test/test_hyperfart_plot.py` failed against the pre-change binary at the
updated `--help` synopsis assertion.

Default-byte invariance and behavior: direct `cmp` against the saved pre-change
binary on `named.json` showed identical default terminal histogram 2,059 bytes
sha256 `0b04ee64d82aed353b80178c361ebe33951a8e0358502c2d4ada9312c2f9ce0e`,
terminal whisker 1,341 bytes sha256
`b397f5b254d8c78949633a405566b8066866c5e131c2471d37e37c21a90c2fc9`, combined
terminal histogram and whisker 2,619 bytes sha256
`d9991638013908c069d8be63ccba60991bd5aa2fe9f2ca6ea4550ccb1e5f146d`, SVG
histogram 3,908 bytes sha256
`f1f97c6e6feca35f55aa3f16d8bb368675a7f17c2f663127ff1c835d8a2ed6ae`, HTML
histogram 4,020 bytes sha256
`a7d0a091e3df56670b4d83eb686aafbd4fa09963e07ee59e98361e3a96d48280`, SVG
whisker 2,132 bytes sha256
`eec829a0108ec2aa67375fa33e2d584716bd4c59ae07f37b8212cf7b107bbb3a`, and HTML
whisker 2,242 bytes sha256
`d194fafe54f5466fb10de34ba94149ed34a1ee77c9560553af9e74f9f98bed27`; existing
pinned default hashes for all five chart types were unchanged and passed. With
`--labels A,B`, terminal histogram headers were `  Histogram for Command 1: A
(bins=10, samples=2):` and `  Histogram for Command 2: B (bins=10, samples=2):`
while summary headings retained `alpha task` and `beta task`; terminal whisker
headers were `  Whisker for Command 1: A (samples=2):` and `  Whisker for Command
2: B (samples=2):`; SVG/HTML panels rendered `Command 1: A` and `Command 2: B`,
HTML inline SVG matched `--svg`, and repeated runs were byte-identical.
Whitespace was preserved (`--labels "A, B"` gave `A` and ` B`, and `--labels
"A, A"` was accepted), XML-special labels stayed raw in terminal headers and
were escaped with U+FFFD control filtering in SVG/HTML, and
`--whisker --sort-by median --labels SLOW,FAST` reordered labels with their
commands in terminal and SVG/HTML output while keeping original input command
indices in terminal headers and input-order summary headings. Labels combined
with `--log-count`, `--title`, `--bins`, `--min`, and `--max` without changing
bars, titles, ranges, or counts and left progression, comparison, and
parametrized sections unchanged after replacing only panel headers. Validation
exited 2 with empty stdout, lowercase `error:`, usage, and no chart file for
missing, empty, `--labels=`, empty-element, duplicate-option, duplicate-label,
count-mismatch, multi-file, and chart-less cases.

Tests and gates: `make clean && make build && make test` exited 0 in 74.78 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including
`passed: leak audit (11 cases)`, `ok: pty progress rendering, phases, widths,
and visibility`, `passed: install target checks`, `passed: hyperfart-plot cli
tests`, `passed: runtime dependency gate (2 binaries, 25 product source files,
dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `./bin/test_plot` exited 0 in 0.00 s with
1,432 `ok:` lines and `passed: plot json, statistics, welch, and render tests`;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.43 s
with 76 `ok:` lines and `passed: hyperfart-plot cli tests`. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
164 links, 140 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.03 s; `python3
test/test_python_imports.py` exited 0 in 0.16 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and
`git diff --check` exited 0 in 0.00 s.

After-state size and hashes: `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 245,528 bytes sha256
`fe100fc8eecd63fe8b3d8f294c1ae9b0ed7693bc7cb947c8ed17026368901e1a`; the shipped
set is 643,944 bytes, 46.31% of the 1,390,536-byte reference. `docs/usage.md`,
`README.md`, `docs/compatibility.md`, and the current-tree record document the
option, splitting and validation rules, terminal and SVG/HTML formats, XML
escaping, median-sort reordering, combinations, unchanged default bytes and
result `name` fallback, and current hashes. `STATE.md` (609 bytes sha256
`78a8505d...`) and `docs/FINDINGS.md` (82,002 bytes sha256 `f941f1fc...`) were
not edited; F3 remains deferred, F4 and F10 remain open, and F21 remains closed.
All 24 `bench/*.json` hashes are unchanged; the grep
`hyperfart-plot|ccd33426|fe100fc8|233240|233,240|245528|245,528` over
`bench/*.json` returned no matches (exit 1), so no artifact refresh was required
or performed. This increment changes plot source, tests, and docs only with no
workflow, Makefile, gate, job, or dependency change; expected CI duration change
is about 0-5 s from added tests within the observed 106-147 s host variance, and
the observed PR CI job duration is recorded in the PR report. Falsifiers: any
default terminal, SVG, or HTML byte mismatch, any result `name` fallback change
without `--labels`, any summary/comparison/parametrized/progression or
non-histogram/non-whisker chart change under `--labels`, any label order or
median-sort follow error, any terminal/SVG/HTML label format or escaping
mismatch, any HTML inline SVG mismatch, any accepted invalid `--labels` form,
any rejected valid whitespace-preserving labels, changed `bin/hyperfart` or
`bench/*.json` hash, or help, usage, compatibility, current-hash, or artifact
drift would refute the claims; none was observed.


## Phase 2 increment 13 record: hyperfart-plot --benchmark-names comparison file labels

This increment ran on branch `phase-2-increment-13-plot-benchmark-names` from
`main` at `551d6eda7043178619356358ba61378b35c551d5` and changed
`src/plot_stats.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No other `src/**`, other `test/**`,
`Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. The merged local branch
`phase-2-increment-12-plot-labels` was deleted after verifying that its tree
`b2b2035a485814a29feef4381bfcbf46ec2b4443` matched the squash merge
`5318c43872ecf27cedc5be47415f2787be93d5a6` tree and that
`git ls-remote --heads origin phase-2-increment-12-plot-labels` returned
`6b1c05b115c94dee9b1ef9a86257cee8a43c8f4a`; no remote branch or
remote-tracking ref was changed and no merge to `main` occurred. Pinned
`/tmp/hf-ref-impl/scripts/plot_benchmark_comparison.py` at
`c5161524980522320c7d3425e714cc0965a869a5` registers `--benchmark-names` with
`nargs="+"` and help `Names of the benchmark groups` at lines 32-34, asserts
`len(args.files) == len(args.benchmark_names)` with message
`Number of benchmark names must match the number of input files.` at lines
45-48 (an `AssertionError`, not argparse exit 2), builds command display names
`[b.get("name", b["command"]) for b in results]` and asserts equal command
lists across files at lines 50-57, selects `args.benchmark_names[i]` or
`filename.stem` for file labels at lines 59-62, and uses command display names
for bar legends and file labels for x ticks at lines 71-82. Reference
`--benchmark-names` tokens are space-separated argparse values: each token is
one file label, internal whitespace is preserved, an empty token is accepted
by argparse, a duplicate option occurrence keeps the last list, and
`--benchmark-names baseline,candidate` for two files supplies one label and
fails the count assertion. The script has no terminal output and no zero or
negative numeric limit. Reference default file labels use `filename.stem`;
hyperfart keeps input paths verbatim without `--benchmark-names`.

Implementation: `src/plot_stats.f90` adds the pure helper `split_label_list`
with `label_item_t`, status constants `label_list_ok`, `label_list_empty`,
`label_list_empty_element`, and `label_list_duplicate`, and duplicate index and
value outputs. It splits on commas with no trimming, preserves surrounding
whitespace, and returns empty-token, empty-element, duplicate-label, or success
status without I/O. `src/hyperfart_plot.f90` refactors `--labels` to call this
helper while preserving its exact diagnostics, statuses, and output bytes, and
adds `--benchmark-names TEXT` and `--benchmark-names=TEXT` with option-specific
exit 2 diagnostics: `option '--benchmark-names' requires a value`,
`requires a non-empty value`, `requires non-empty comma-separated labels`,
`specified more than once`, `contains duplicate label '<value>'`, and
`requires '--comparison'`; count validation exits 2 with `error: option
'--benchmark-names' count does not match input file count` against input file
count before input reads or chart writes, including zero input files.
`build_comparison` sets `data%paths(f)%text` to the supplied label when set and
keeps `analyses(f)%path` otherwise; comparison command labels, display-name
matching, per-file `File:` paths, title, metric, subtitle, bar labels,
geometry, colors, and XML structure stay unchanged. Terminal comparison rows
print the supplied label raw; SVG/HTML comparison file lines print `f: <label>`
through the existing XML escaper and control-byte filter. Help and usage add
`[--benchmark-names TEXT]` and `  --benchmark-names TEXT  comma-separated
comparison file labels (one per file)`.

Baseline and pre-change evidence: before edits `bin/hyperfart` was 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` was 245,528 bytes sha256
`fe100fc8eecd63fe8b3d8f294c1ae9b0ed7693bc7cb947c8ed17026368901e1a`, and the
shipped set was 643,944 bytes, 46.31% of the 1,390,536-byte reference binary;
canonical artifacts were scoreboard `264ac8d...`, accuracy `b696c5b...`,
differential `a257e75...`, and current-tree baseline `80be620...`; `STATE.md`
was 710 bytes sha256
`3b104f9252fecdad3233ccad6695a18067b03b40eda400a11f28c547c394ff82` and
`docs/FINDINGS.md` was 82,002 bytes sha256
`f941f1fc934cdb1b8ae060c6ef279c2c05e2303615604df17e5b8e3f166d9ca4`. The saved
pre-change binary `/tmp/hf-plot-inc13/hyperfart-plot-pre` exited 2 with empty
stdout on `--comparison --benchmark-names baseline,candidate c1.json c2.json`,
reporting `error: unknown option '--benchmark-names'` with the old usage line.
Compiling updated `test/test_plot.f90` against the pre-change `plot_stats_mod`
built from `main` exited 1 with `Error: Symbol 'split_label_list' referenced
at (1) not found in module 'plot_stats_mod'` and missing `label_item_t` and
`label_list_*` symbols starting at line 2197. Running updated
`test/test_hyperfart_plot.py` against the pre-change binary exited 1 at the
updated `--help` synopsis assertion at line 2252.

Default-byte invariance and benchmark-names behavior: direct `cmp` against the
saved pre-change binary on the two-file unnamed comparison fixture
`c1.json`/`c2.json` produced identical bytes for terminal `--comparison`
(1,950 bytes, sha256
`35131bc57b9db3d5a8c8741d9ae29dccb77d4cc0dfaf8468135d425eccad176a`), SVG
comparison (1,784 bytes, sha256
`7365a04d9e89692d0667a1719eba163b7acf99a1bb76e090c3b9f63ac9229a72`), and HTML
comparison (1,897 bytes, sha256
`db5fbda30f39cd09607844d73086b72411e08645959ea748af28533216fabd26`); existing
pinned default hashes for all five chart types in `test/test_hyperfart_plot.py`
were unchanged and passed, and no `--labels` behavior or error message changed.
With `--comparison --benchmark-names baseline,candidate named.json
named-other.json`, terminal rows printed `baseline` and `candidate`, per-file
sections kept `File: named.json` and `File: named-other.json`, summary and
comparison command headings stayed `alpha task` and `beta task`, comparison
matching and mismatch diagnostics still used display names, and `--benchmark-names=baseline,candidate`
produced identical bytes. A three-file unnamed comparison with `A,B,C` accepted
three labels, a single-file comparison with `only` succeeded, and whitespace
was preserved (`baseline, candidate` produced `baseline` and ` candidate`).
SVG and HTML comparison panels printed `1: baseline` and `2: candidate` with no
input paths in those lines, HTML inline SVG matched `--svg` after XML
declaration removal, and repeats were byte-identical. A special label
`a & <b> "c" 'd'` plus control byte `0x01` printed raw in terminal rows and
escaped as `a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;` with U+FFFD
replacement in SVG and HTML without a raw control byte. `--benchmark-names`
combined with `--title` (title text unchanged), with `--html`, and with
`--histogram --progression --comparison --labels A,B --benchmark-names solo`,
where histogram headers changed to labels `A`/`B` and the comparison row to
`solo` while every other byte matched the unlabeled output after replacing only
those labels. Validation exited 2 with empty stdout, lowercase `error:`, usage
line, and no chart file for missing, empty, `--benchmark-names=`,
empty-element, duplicate-option, duplicate-label, count-mismatch (small, large,
zero files, SVG, and HTML), and `--benchmark-names` without `--comparison`
alone or with `--histogram`, `--progression`, `--whisker`, `--parametrized`,
`--labels`, `--log-count`, `--log-x`, `--log-y`, `--log-time`, `--svg`,
`--html`, or `--histogram --svg`.

Tests and gates: `make clean && make build && make test` exited 0 in 73.51 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, `ok: pty progress rendering,
phases, widths, and visibility`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `./bin/test_plot` exited 0 in 0.00 s with
1,479 `ok:` lines and `passed: plot json, statistics, welch, and render tests`;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.53 s
with 81 `ok:` lines and `passed: hyperfart-plot cli tests`. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
164 links, 140 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.16 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s; and
`git diff --check` exited 0 in 0.01 s.

After-state size, hashes, and compatibility: `bin/hyperfart` remains 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 249,688 bytes sha256
`d56853ecaf7afbe7b0eab35a200f7802ded6f052576b7b39614d310ce4e679d8`, 32,832
bytes above the 216,856-byte Phase 2 increment 3 baseline and 16,448 bytes above
the 233,240-byte Phase 2 increment 11 baseline. The whole shipped set is
648,104 bytes, 46.61% of the 1,390,536-byte reference (648,104 / 1,390,536 =
46.6082143864...%). `docs/compatibility.md` adds `--benchmark-names` current
behavior and match/extension entries to the `plot_benchmark_comparison.py` row,
removes `--benchmark-names` from its divergence list while keeping
`filename.stem` labels, `-o`/`--output`, and `plt.show()`, records 23
match/extension items and 12 deliberate documented divergences in `Matrix
decisions`, removes `--benchmark-names` from the divergence list, notes phase 2
increment 13 covers `--benchmark-names`, updates the shared result `name`
paragraph and current plot hash, and keeps the 9 accepted non-goals and
`plot_utils.py` row unchanged. `docs/usage.md`, `README.md`, and the
current-tree record document the option, comma splitting with preserved
whitespace, validation, terminal and SVG/HTML file-label replacement, XML
escaping, option combinations, examples, unchanged default bytes and result
`name` fallback, and current plot hash; `doc/hyperfart.1` and
`doc/completions/*` stay unchanged.

Artifact no-refresh determination: all 24 `bench/*.json` hashes are unchanged,
including scoreboard `264ac8d...`, accuracy `b696c5b...`, differential
`a257e75...`, current-tree baseline `80be620...`, and the four repeat
artifacts; `STATE.md` 710 bytes sha256 `3b104f92...` and `docs/FINDINGS.md`
82,002 bytes sha256 `f941f1fc...` are unchanged, with F3 deferred, F4 and F10
open, and F21 closed. The literal grep command `grep -R -n -E
"hyperfart-plot|fe100fc8|d56853ec|245528|245,528|249688|249,688"
bench/*.json` returned no matches (exit 1), so no measurement artifact refresh
was required or performed. This increment changes plot source, tests, and docs
only with no workflow, Makefile, gate, job, or dependency change; expected CI
duration change is about 0-5 s from added Fortran and Python tests, within the
observed 106-148 s host variance for the single `test (ubuntu-latest)` job,
which remains far below the 1,800 s timeout and the 1,440 s 80% threshold; the
observed PR CI job duration is recorded in the PR report. Falsifiers: any
default terminal, SVG, or HTML byte change when `--benchmark-names` is absent,
any change to `--labels` output or diagnostics, any change to result `name`
display fallback or comparison matching, any change to per-file `File:` paths,
command or legend labels, title, metric, subtitle, bar labels, geometry, or XML
structure under `--benchmark-names`, any terminal or SVG/HTML file label
inconsistent with raw terminal or XML-escaped and control-filtered output, any
HTML inline SVG difference from `--svg`, any accepted missing, empty,
empty-element, duplicate-option, duplicate-label, count-mismatch, or
non-comparison `--benchmark-names` invocation, any rejected valid
whitespace-preserving label list, any change to `bin/hyperfart` or any
`bench/*.json` hash, or any help, usage, compatibility, current-hash, or
artifact drift would refute the behavior and documentation claims; no such
mismatch was observed.

## Phase 2 increment 14 record: hyperfart-plot --titles parametrized file titles

This increment ran on branch `phase-2-increment-14-plot-titles` from `main` at
`bd08d4e036aaf13730a5d06962bf5802fa8e6658` and changed `src/plot_stats.f90`,
`src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. No `src/plot_render.f90`, other `src/**`,
other `test/**`, `Makefile`, `.github/**`, `doc/**`, `bench/**`, `STATE.md`, or
`docs/FINDINGS.md` change occurred. Housekeeping verified the phase 2
increment 13 squash-merge tree `be2ad002d81037f065be46d2291daa18c563871b` for
`d2c3a56479002dad55dec359d200a0b1c768ceec` and
`998de3abd65c2cead7609f4279714b749ce66971`, and the remote head
`d2c3a56479002dad55dec359d200a0b1c768ceec` for
`phase-2-increment-13-plot-benchmark-names`; the local
`phase-2-increment-13-plot-benchmark-names` branch was deleted with `git branch
-D`, and no remote branch or remote-tracking ref was changed.

Pinned reference behavior at hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`:
`scripts/plot_parametrized.py:41-43` registers `--titles` as a string for the
plot legend; lines `85-100` plot one errorbar series per input file; lines
`113-114` call `plt.legend(args.titles.split(","))` when `args.titles` is
truthy. Python `str.split(",")` preserves whitespace and allows empty
elements, an empty `--titles ""` is falsy with no legend call, the count is not
validated against input files, a duplicate flag keeps the last value,
`--titles=...` is accepted, titles label per-file series and legend entries
rather than result `name` or `command`, `--titles` is distinct from `--title`,
and `plot_parametrized.py` has no terminal output or zero or negative numeric
limit. Hyperfart maps comma-separated titles to parametrized `File:` panel
labels through the shared `split_label_list` parser; this mapping and the
stricter validation are recorded as the match/extension decision in
`docs/compatibility.md`.

Implementation: `src/plot_stats.f90` exports pure
`parametrized_file_label(path, title)` with an optional title, returning a
non-empty title when present and the path otherwise while preserving raw
special, control, and whitespace bytes. `src/hyperfart_plot.f90` accepts
`--titles TEXT` and `--titles=TEXT` through `split_label_list` and
`report_label_list_error` with option name `--titles`; it rejects missing,
empty, empty-element, duplicate-option, and duplicate identical title values
with exit 2, lowercase `error:`, usage line, empty stdout, and no chart file,
and rejects `--titles` without `--parametrized` and title counts unequal to the
input file count before input files are read or output or charts are written,
including zero files. `build_parametrized` uses `parametrized_file_label` so
`data%files(f)%path` is the supplied title when set and the input path
otherwise, leaving result point display names, comparison matching, per-file
summary paths, and all other uses unchanged. `src/plot_render.f90` was not
modified because terminal rendering already prints `data%files(f)%path` raw and
SVG/HTML panel headers already apply `xml_escape` and control-byte filtering.
`print_help` and `fail_cli` add `[--titles TEXT]` and `  --titles TEXT
comma-separated parametrized file titles (one per file)`.

Baseline and pre-change failure evidence: before edits `bin/hyperfart` was
398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`,
`bin/hyperfart-plot` was 249,688 bytes sha256
`d56853ecaf7afbe7b0eab35a200f7802ded6f052576b7b39614d310ce4e679d8`, and the
shipped set was 648,104 bytes, 46.61% of the 1,390,536-byte reference binary;
canonical artifacts were scoreboard `264ac8d...`, accuracy `b696c5b...`,
differential `a257e75...`, and current-tree baseline `80be620...`; `STATE.md`
was 811 bytes sha256 `5dcc15c6...` and `docs/FINDINGS.md` was 82,002 bytes
sha256 `f941f1fc...`. The saved pre-change binary
`/tmp/hf-plot-inc14/hyperfart-plot-pre` exited 2 with empty stdout on
`--parametrized --titles baseline,candidate pa.json pb.json` with `error:
unknown option '--titles'` and the old usage line. Compiling updated
`test/test_plot.f90` against the pre-change `plot_stats_mod` built from `main`
exited 2 with `Error: Symbol 'parametrized_file_label' referenced at (1) not
found in module 'plot_stats_mod'` at line 25 and missing implicit typing errors
starting at line 3230. Running updated `test/test_hyperfart_plot.py` against the
pre-change binary exited 1 at the updated `--help` synopsis assertion at line
2252.

Default-byte invariance and titles behavior: direct `cmp` against the saved
pre-change binary on `pa.json`/`pb.json` produced identical bytes for terminal
`--parametrized` (2,170 bytes, sha256
`d4b352c408b33db4e51d10ba1eb12887bb08176aa5ed40acfc3421f25db76116`), SVG
parametrized (2,726 bytes, sha256
`2cb3643380e9188f7e2d16debecfb2e53068adb0e705de90e28b99e5d4ee0156`), and HTML
parametrized (2,846 bytes, sha256
`7cc405d3ca8a01988307d700ed3225210b544f1005474037b356901140d9107b`); existing
pinned default hashes for all five chart types in `test/test_hyperfart_plot.py`
were unchanged and passed, and `--labels` and `--benchmark-names` behavior and
messages did not change. Titled terminal output printed raw `File: baseline`
and `File: candidate` in the parametrized section while per-file summaries kept
`File: pa.json` and `File: pb.json`, summary headings and point labels kept
display names, and line counts matched the default section. SVG and HTML
parametrized panels printed `File: baseline` and `File: candidate`, HTML inline
SVG matched `--svg`, repeats were byte-identical, and
`--titles=baseline,candidate` produced identical bytes. Whitespace was
preserved (`baseline, candidate` produced `baseline` and ` candidate`), one
file with one title and three files with `A,B,C` succeeded, and a special title
`a & <b> "c" 'd'` plus control byte `0x01` printed raw in terminal and escaped
with U+FFFD replacement in SVG and HTML without a raw control byte. Named
parametrized results kept display names in summary headings, SVG/HTML point
labels, and comparison matching. `--titles` combined with `--log-x`, `--log-y`,
and `--log-time` with only `File:` headers changing and log mappings intact,
with `--comparison --benchmark-names A,B` where comparison rows and
parametrized titles stayed independent, with `--histogram --labels A,B` and
`--progression` when counts agreed, and `--title` with parametrized output
still exited 2. Validation exited 2 with empty stdout, lowercase `error:`, usage
line, and no chart file for missing, empty, `--titles=`, empty elements,
duplicate identical titles, duplicate option occurrences, count mismatch (too
few, too many, zero files, SVG and HTML targets), and `--titles` without
`--parametrized` alone or with `--histogram`, `--comparison`, `--progression`,
`--whisker`, `--labels`, `--benchmark-names`, `--log-count`, `--log-x`,
`--log-y`, `--log-time`, `--svg`, `--html`, `--histogram --svg`, or
`--progression --html`.

Tests and gates: `make clean && make build && make test` exited 0 in 75.78 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact, including `passed: leak audit (11 cases)`, `ok: pty progress rendering,
phases, widths, and visibility`, `passed: install target checks`, `passed:
hyperfart-plot cli tests`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (20 files, 213 imports: 206 stdlib, 7 local)`, and
`ok: differential report consistency: 318 probes (231 match, 83 diverge, 4
unavailable, 0 nondeterministic)`. `./bin/test_plot` exited 0 in 0.00 s with
1,516 `ok:` lines; `python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot`
exited 0 in 0.49 s with 84 `ok:` lines. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.05 s with 7 files,
164 links, 140 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
and 318 probes (231 match, 83 diverge, 4 unavailable, 0 nondeterministic).
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.17 s with 20 files, 213 imports: 206
stdlib, 7 local; `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
with 8 files, 124 imports: 117 stdlib, 7 local; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.03 s; and
`git diff --check` exited 0 in 0.01 s.

After-state and artifact no-refresh determination: `bin/hyperfart` remains
398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 249,688 bytes sha256
`d12a2331da3ad738f82bb23116d81045d0cee319cf87c21124fa815d767ad06d`, 32,832
bytes above the 216,856-byte Phase 2 increment 3 baseline and 16,448 bytes above
the 233,240-byte Phase 2 increment 11 baseline; its size matched the 249,688-byte
Phase 2 increment 13 binary and its sha256 changed. The whole shipped set is
648,104 bytes, 46.61% of the 1,390,536-byte reference (648,104 / 1,390,536 =
46.6082143864...%). `docs/compatibility.md` records 24 match/extension items
and 11 deliberate documented divergences, moves `--titles` from the divergence
list to the `plot_parametrized.py` match/extension entry, updates the shared
result `name` paragraph and current plot hash, and keeps the 9 accepted
non-goals, `plot_utils.py` row, and fixed metric table unchanged. All 24
`bench/*.json` hashes are unchanged, including scoreboard `264ac8d...`,
accuracy `b696c5b...`, differential `a257e75...`, current-tree baseline
`80be620...`, and the four repeat artifacts; `STATE.md` 811 bytes sha256
`5dcc15c6...` and `docs/FINDINGS.md` 82,002 bytes sha256 `f941f1fc...` are
unchanged, with F3 deferred, F4 and F10 open, and F21 closed. The literal grep
command `grep -R -n -E
"hyperfart-plot|d56853ec|d12a2331|249688|249,688" bench/*.json` returned no
matches (exit 1), so no measurement artifact refresh was required or performed.
This increment changes plot source, tests, and docs only with no workflow,
Makefile, gate, job, or dependency change; expected CI duration change is about
0-5 s from added Fortran and Python tests, within the observed 106-148 s host
variance for the single `test (ubuntu-latest)` job, which remains far below the
1,800 s timeout and the 1,440 s 80% threshold; the observed PR CI job duration
is recorded in the PR report. Falsifiers: any default terminal, SVG, or HTML
byte change when `--titles` is absent, any change to `--labels` or
`--benchmark-names` behavior or diagnostics, any change to result `name`
display fallback or comparison matching, any change to per-file summary `File:`
paths, command or point labels, parameter/mean/stddev or subtitle text, SVG
`<title>`, metrics, geometry, or XML structure under `--titles`, any terminal or
SVG/HTML parametrized `File:` label inconsistent with raw terminal or
XML-escaped and control-filtered output, any HTML inline SVG difference from
`--svg`, any accepted missing, empty, empty-element, duplicate-option,
duplicate-title, count-mismatch, zero-file, or non-parametrized `--titles`
invocation, any rejected valid whitespace-preserving title list, any change to
`bin/hyperfart` or any `bench/*.json` hash, or any help, usage, compatibility,
current-hash, or artifact drift would refute the behavior and documentation
claims; no such mismatch was observed.

## Phase 2 increment 15 record: hyperfart-plot --reference-metrics reference metric table labels, units, and MiB scaling

This increment ran on branch `phase-2-increment-15-plot-reference-metrics`
from `main` at `3559b38f69adb7a77ee3ce7caba6f9f4b3117654` and changed
`src/plot_stats.f90`, `src/hyperfart_plot.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. Housekeeping verified the phase 2 increment 14
squash-merge tree equality at `7da2ccbab0a2f28c41d111532e8a3dc357280193` and the
remote branch head at `3514fd374dfea18ba2ca8dc9ef898f65456ff74d`, then deleted
only the local `phase-2-increment-14-plot-titles` branch; no remote branch or
remote-tracking ref changed.

Reference behavior at pinned hyperfine 2.0.0 commit
`c5161524980522320c7d3425e714cc0965a869a5`: `scripts/plot_utils.py:7-14`
defines `Metric(label, unit="", scale=1)` and `axis_label` as `label [unit]` or
`label`; lines `17-28` define the exact 10-entry table: `time_wall_clock`
(`Wall-clock time`, `s`, 1, `Wall-clock time [s]`), `time_cpu` (`Total CPU
time`, `s`, 1, `Total CPU time [s]`), `time_user` (`User CPU time`, `s`, 1,
`User CPU time [s]`), `time_system` (`System CPU time`, `s`, 1, `System CPU
time [s]`), `memory_peak_resident` (`Peak resident memory`, `MiB`, `1024**2` =
`1048576`, `Peak resident memory [MiB]`), and unitless unscaled counters
`cpu_cycles` (`CPU cycles`), `instructions` (`Completed CPU instructions`),
`cache_references` (`Cache references`), `cache_misses` (`Cache misses`), and
`branch_misses` (`Mispredicted branches`). Lines `31-39` restrict `--metric`
choices to the table and describe times in seconds, memory in MiB, and hardware
counters as unscaled counts; lines `41-47` reject a metric absent from any
result `summary`; lines `59-69` default to `primary_metric` (or
`time_wall_clock`), reject differing primary metrics across files, and reject
unknown table names. The reference scripts divide values by `metric_info.scale`
and print `metric_info.axis_label` (`plot_histogram.py:75,82,115`,
`plot_whisker.py:38,45,66`, `plot_progression.py:53,57,86`,
`plot_benchmark_comparison.py:39,58,81`, `plot_parametrized.py:48,94-96,103`,
`advanced_statistics.py:28-43,53`). Pre-increment `hyperfart-plot` accepted
arbitrary metric names, printed raw labels and base-unit values, and had no
metric table or MiB scaling.

Baseline binaries: `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 249,688 bytes sha256
`d12a2331da3ad738f82bb23116d81045d0cee319cf87c21124fa815d767ad06d`; shipped set
648,104 bytes, 46.61% of the 1,390,536-byte reference binary. The pre-change
plot binary was saved at `/tmp/hf-plot-inc15/hyperfart-plot-pre`.

Implementation: `src/plot_stats.f90` exports pure
`reference_metric_info`, `reference_metric_axis_label`,
`reference_metric_scale`, `reference_metric_scale_values`, and
`reference_metric_count = 10` for the exact table with case-sensitive
length-checked matching and scale `1024.0_real64 ** 2` for
`memory_peak_resident`. `src/hyperfart_plot.f90` adds exact boolean
`--reference-metrics` parsing (duplicate exits 2 with `error: option
'--reference-metrics' specified more than once`; `--reference-metrics=1` is an
unknown option exit 2), validation of explicit and omitted-metric table names
with exit 2 before reads or output, value division by the table scale before all
statistics and chart computations, table axis labels in terminal, SVG, and HTML
metric labels and default titles, raw metric names in diagnostics, and
`Metric: <label> [ms]` on the terminal summary only for time metrics with
`--time-unit millisecond`; help and usage lines add `[--reference-metrics]` and
`  --reference-metrics  use reference metric labels, units, and MiB scaling (10
metrics)`. Without the flag, raw labels, base units, arbitrary metric names,
and all existing bytes are unchanged.

Pre-change failures: the saved pre-change binary exited 2 with
`error: unknown option '--reference-metrics'` and empty stdout; the updated
Fortran test failed to compile against the pre-change `plot_stats_mod` with
missing symbols `reference_metric_count`, `reference_metric_info`,
`reference_metric_axis_label`, `reference_metric_scale`, and
`reference_metric_scale_values`; the updated Python test against the pre-change
binary failed at the updated `--help` synopsis assertion.

Measured behavior: all 10 entries produced the exact axis labels and titles
listed above in terminal, SVG, and HTML output on a fixture with extra
unselected metrics; counters stayed unscaled and unitless, and times stayed in
seconds. Memory bytes `[1048576, 2097152]` produced summary mean
`1.5000000000000000E+000` MiB and `Metric: Peak resident memory [MiB]`, while
default output without the flag produced `Metric: memory_peak_resident` and mean
`1.5728640000000000E+006`. Under the flag, `--histogram --bins 4 --min 2 --max 6`
produced MiB bin ranges `[2.000000E+000, 3.000000E+000)` through
`[5.000000E+000, 6.000000E+000]`, progression and whisker values and fliers,
percentiles, `--log-count`, comparison means, parametrized means/stddev/y bounds
with `--log-x --log-y`, and HTML inline SVG matching `--svg` all used scaled
values. `--min`/`--max` values were display units: `--histogram --max 6`
succeeded under the flag and exited 2 without it. Explicit unknown `--metric`
exited 2 before reads; omitted unknown `primary_metric` exited 2 after parse
with empty stdout and no chart file; missing table metric measurement remained
exit 1 `Error:`; mixed-table independent summaries succeeded while comparison
and parametrized shared-metric mismatches remained exit 1 with raw metric names.
`--time-unit millisecond` printed `Wall-clock time [ms]` on the summary with
`1.5000000000000000E+003 ms` and kept chart/SVG/HTML labels at
`Wall-clock time [s]` with chart bytes equal to the no-time-unit run. Duplicate
`--reference-metrics` and `--reference-metrics=1` exited 2 with empty stdout,
lowercase error, usage line, and no chart file. A 19-case default invocation
comparison between the saved pre-change and new binaries matched in exit
status, stdout, stderr, and chart bytes (0 mismatches), including custom metric
`metric&<m>` raw labels and 3906-byte SVG output.

Tests and gates: `make clean && make build && make test` exited 0 in 75.59 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers
intact; `./bin/test_plot` exited 0 in 0.00 s with 1,609 `ok:` lines;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.57 s
with 86 `ok:` lines; `python3 test/verify_documentation.py ./bin/hyperfart`
exited 0 in 0.06 s with 7 files, 164 links, 140 anchors and the unchanged
27-help-option, 30-documented-option, 3-documented-exception, 27-long-option,
17-short-option, 8-man-section, 3-completion, and 318-probe counts;
`python3 test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.18 s (20 files, 213 imports: 206
stdlib, 7 local); `python3 test/test_python_imports.py bench` exited 0 in
0.07 s (8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited
0 in 0.02 s; `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.04 s; and
`git diff --check` exited 0 in 0.01 s.

After-state and artifact no-refresh determination: `bin/hyperfart` remains
398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` is 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`, 4,096
bytes above the 249,688-byte Phase 2 increment 14 binary; the whole shipped set
is 652,200 bytes, 46.90% of the 1,390,536-byte reference. `docs/compatibility.md`
records 25 match/extension items and 11 deliberate documented divergences,
moves the opt-in reference metric table into the `plot_utils.py`
match/extension entry, rewords the divergence to default raw metric
labels/base units/arbitrary metric names absent the flag, updates the current
plot hash, and keeps the 9 accepted non-goals, 17-digit formatting divergence,
and absent-option behavior unchanged. All 24 `bench/*.json` hashes are
unchanged, including scoreboard `264ac8d...`, accuracy `b696c5b...`,
differential `a257e75...`, current-tree baseline `80be620...`, and the four
repeat artifacts; `STATE.md` 912 bytes sha256 `bd2a9e45...` and
`docs/FINDINGS.md` 82,002 bytes sha256 `f941f1fc...` are unchanged, with F3
deferred, F4 and F10 open, and F21 closed. The literal grep command `grep -R -n
-E "hyperfart-plot|d12a2331|42e24c76|253784|253,784|249688|249,688"
bench/*.json` returned no matches (exit 1), so no artifact refresh was required
or performed. This increment changes plot source, tests, and docs only with no
workflow, Makefile, gate, job, or dependency change; expected CI duration change
is about 0-5 s, within the observed 104-317 s host variance for the single
`test (ubuntu-latest)` job, far below the 1,800 s timeout and 1,440 s 80%
threshold; observed PR CI duration is recorded in the PR report. Falsifiers: any
default byte, raw label, base-unit value, or arbitrary-metric behavior change
without the flag; any table label, unit, axis label, or scale differing from
the reference table; any accepted unknown or case-variant metric; any memory
value not divided by `1048576` or any scaled time/counter value; any summary,
chart, comparison, parametrized, subtitle, or display-unit bound mismatch; any
`--time-unit` chart byte or summary `[ms]` label change; any change to exit 1
schema behavior, shared-metric diagnostics, `bin/hyperfart`, any `bench/*.json`
hash, or help, usage, compatibility, current-hash, or artifact drift would
refute the claims; no such mismatch was observed.

## Phase 5 increment 1 record: hyperfart-plot man page and shell completions

The phase 5 increment 1 increment closed the companion-binary documentation and
packaging gap on branch `phase-5-increment-1-plot-man-completions` from `main`
at `5575b682c2653055be17441578db3382552d3579` (merge
`44d2d369ba0b8f5f2b4b063420ff3de656f07709` for PR #99). Changed files are the
new `doc/hyperfart-plot.1`, `doc/completions/hyperfart-plot.bash`,
`doc/completions/hyperfart-plot.zsh`, and
`doc/completions/hyperfart-plot.fish`; the `install` rules only in `Makefile`;
`test/test_install.sh`; `test/verify_documentation.py`; `README.md`;
`docs/usage.md`; `docs/FINDINGS.md` (F22 row and closure note);
`docs/measurement.md`; and `docs/hyperfine-parity-plan.md`. No product source,
binary, workflow, or benchmark artifact changes.

Before the increment, `make install` installed 6 files and the four existing
man/completion files contained 0 references to `hyperfart-plot`; the 29 long
options and `-w` from `./bin/hyperfart-plot --help` had 0/29 long-option and 0/1
short-option coverage in installed plot documentation or completions, and the
documentation gate checked only the main binary. After the increment,
`make install` installs 10 files, adding `share/man/man1/hyperfart-plot.1`,
`share/bash-completion/completions/hyperfart-plot`,
`share/zsh/site-functions/_hyperfart-plot`, and
`share/fish/vendor_completions.d/hyperfart-plot.fish` at mode 0644 with
source-matching bytes. The plot man page has `.TH HYPERFART-PLOT 1`, all 8
required sections, and all 29 long options and `-w` with escaped hyphens,
defaults, validation, exit statuses, and opt-in `--reference-metrics` behavior;
ENVIRONMENT records that no environment variables are required for normal
operation. Each of the three plot completions exposes all 29 long options and
`-w`, option arguments, `--time-unit` and `--sort-by` values, and file
completion for input files, `--svg`, and `--html`. Measured coverage is 29/29
long options and 1/1 short option in the plot man page and in each of the three
plot completions. `test/test_install.sh` checks 10 installed files with modes,
source-matched bytes, repeat-install idempotency, and 6 completion syntax
checks across both binaries (zsh and fish skipped only when those shells are
absent); `test/verify_documentation.py` preserves the existing main-binary
checks and adds the plot `--help` extraction, man page title and section
checks, and completion checks with the existing boundary-safe matcher and fish
normalization.

Acceptance gates: `make clean && make build && make test` exited 0 in 75.75 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact;
`./bin/test_plot` exited 0 in 0.00 s with 1,609 `ok:` lines; `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.61 s with 86
`ok:` lines; `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in
0.06 s with 7 files, 167 links, 142 anchors, the preserved main option-list and
man/completion summaries (27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions),
the new plot summary (29 long options, 1 short option, 8 man sections, 3
completions), and the 318-probe differential summary; `python3
test/test_probe_definitions.py` exited 0 in 0.04 s; `python3
test/test_python_imports.py` exited 0 in 0.17 s (20 files, 213 imports: 206
stdlib, 7 local); `python3 test/test_python_imports.py bench` exited 0 in 0.07 s
(8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s (2 binaries, 25 product source files); `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.05 s with the 10 file checks and bash/zsh syntax
checks for main and plot completions and `skip: fish completion syntax (fish not
installed)`; `bash -n doc/completions/hyperfart-plot.bash` and `zsh -n
doc/completions/hyperfart-plot.zsh` exited 0; `fish -n
doc/completions/hyperfart-plot.fish` was not run because fish is not installed;
`git diff --check` exited 0 in 0.01 s.

Unchanged state, artifact determination, and CI expectation: `bin/hyperfart`
remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` remains 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`;
`STATE.md` remains 1,013 bytes sha256
`f5867d1796c0e692e5c9a8eaf9b6feb57158fed66a3cb5ea01494a1270eafa7e`; all 24
`bench/*.json` hashes are unchanged, including scoreboard `264ac8d...`,
accuracy `b696c5b...`, differential `a257e75...`, and current-tree baseline
`80be620...`. Compatibility counts remain 25 match/extension items, 11
deliberate divergences, and 9 accepted non-goals; F3 remains deferred, F4 and F10
open, F21 closed, and F22 closed. The increment changes documentation,
completion files, install rules, and test gates only; expected CI duration
change is about 0-5 s over the observed 104-317 s job range (post-merge PR #99
Ubuntu jobs 146 s and 142 s), far below the 1,800 s timeout and 1,440 s 80%
threshold. Falsifiers: any of the 29 `hyperfart-plot` long options or `-w`
missing from the plot man page or any plot completion; a missing
`.TH HYPERFART-PLOT 1` or required section; `make install` installing not 10
files or wrong modes or bytes; any weakened existing main-binary option, man,
completion, link, anchor, probe, or syntax check; any bash or zsh completion
syntax failure or undocumented fish skip; any change to `bin/hyperfart`,
`bin/hyperfart-plot`, `STATE.md`, or any `bench/*.json` hash; or any CI duration
above the threshold would refute the claims; no such mismatch was observed.

## Phase 1 increment 2 record: scoreboard workload and artifact refresh

This increment ran on branch `phase-1-increment-2-scoreboard-workload` from
`main` at `abc72c649655ee10019111e9a6870e687f26dab2`. Changed files:
`bench/scoreboard-linux-x86_64.py`, `bench/scoreboard-linux-x86_64.json`,
`bench/accuracy-linux-x86_64.py`, `bench/accuracy-linux-x86_64.json`, `README.md`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`.
No product source, test, workflow, probe, `STATE.md`, `Makefile`, `doc/`,
shipped binary, or historical artifact changed. Refreshed starting facts: HEAD
was `abc72c649655ee10019111e9a6870e687f26dab2` on clean `main...origin/main`;
local merged branches were `main`,
`phase-1-increment-1-permission-denied-probes`,
`phase-4-increment-1-plot-divergence-guidance`, and
`phase-4-increment-2-user-doc-cleanup`, and the three stale merged branches
were deleted with `git branch -d`, leaving local branches `main` and the
active increment branch. `STATE.md` was 511 bytes sha256
`32633169f7c365e8556a3b22f9f75e906ec4a61ba9dc6bc2c32f317610abf053`, recording
merged PRs #101 through #103, `Decisions: None`, and `Open findings: None`; F4
is closed, F3 deferred, F10 open, and `STATE.md` was not edited. Shipped
binaries matched the baseline (`bin/hyperfart` 398,416 bytes sha256
`395e9f09...`; `bin/hyperfart-plot` 253,784 bytes sha256 `42e24c76...`;
reference 1,390,536 bytes sha256 `81e263a2...`). Prior artifacts were
scoreboard 2,405,268 bytes sha256 `264ac8d0...`, accuracy 760,301 bytes sha256
`b696c5b5...`, differential 942,299 bytes sha256 `0b7d0c12...`, and baseline
173,644 bytes sha256 `80be6206...`.

New workload question and definition: `full_report_two_commands_r10` asks
whether, on a non-debug multi-command full-style console report with two
benchmark blocks and the comparison and effect-size path, the candidate parent
user-space instruction and external wall advantage hold under the recorded
conditions. Its args are `--warmup 1 --runs 10 --style full 'sleep 0.001'
'sleep 0.002'` with no export suffix. It adds non-debug two-command console
report coverage absent from `debug_report` (debug mode, one command) and the
five `--style none` export workloads. Preflight exited 0 for both tools (22
results, `all_exit_zero: true`), both tools recorded all nine required
dimensions as `measured`, two valgrind lackey traces per tool and workload
were recorded with the repeat determinism comparison, and the row records n=10
scoreboard samples and 1 discarded external warmup per tool.

Scoreboard command: `python3 bench/scoreboard-linux-x86_64.py --output
bench/scoreboard-linux-x86_64.json`, run `2026-12-30T11:00:10Z` to
`2026-12-30T11:01:52Z` in 101.97 s, exited 0, stdout and stderr empty,
`failures: []`, `aborted: false`, `abort_reason: null`,
`temporary_directory_removed: true`, `exit_status: 0`, eleven workloads (ten
existing plus `full_report_two_commands_r10`),
`provenance.all_checks_passed: true`, candidate 398,416 bytes sha256
`395e9f09...`, reference 1,390,536 bytes sha256 `81e263a2...`. The prior run was
97.20 s and the budget is 900 s; no workload timeout or budget approach
occurred. Conditions were the unchanged shared host Solus 4.9 Serenity,
`Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9 9950X3D 16-Core,
32 logical CPUs, `MemTotal` 195,455,324 kB, `perf_event_paranoid=2`, unchanged
toolchain and locale policy, and build flags `-std=f2023 -Wall -Wextra -I src
-Os`. Host load was `1.24 1.19 1.10 2/4688 2557` before and `1.51 1.29 1.15
2/4825 13374` after; per-workload load averages are in the scoreboard artifact
and in the measurement record for this increment (`direct_true_r20` `1.24
1.19 1.10 3/4684 2935` to `1.38 1.22 1.11 3/4690 4460`, `export_csv` `1.51
1.29 1.14 3/4818 10461` to `1.51 1.29 1.14 4/4817 10699`, and
`full_report_two_commands_r10` `1.55 1.30 1.15 2/4823 11618` to `1.51 1.29
1.15 3/4825 13374`).

New workload row: candidate parent instructions 1,709,712.2 ± 53,036.3 versus
reference 5,803,159.5 ± 10,476.2 (-70.54%), and candidate wall 0.041462079 ±
0.000913284 s versus reference 0.041987672 ± 0.000824312 s (-1.25%); candidate
parent task-clock 0.001254507 ± 0.000239813 s versus reference 0.001838735 ±
0.000408800 s; GNU time peak RSS 4,374,118.4 ± 1,295.3 B for both tools; parent
syscall total 731 versus 1,073; max fd 7 versus 10; opened descriptors 128
versus 171; child processes 22 versus 26; two traces per tool recorded the
determinism comparison (candidate read 128/127 and write 15/16; reference
`clock_gettime` 135/144, `futex` 12/14, and `ioctl` 45/47; descriptor and child
fields identical). The falsifier is a rerun with candidate parent instructions
at or above reference or candidate wall at or above reference on this workload.

Existing-row before/after parent instructions (means with sample SD):

| Workload | Candidate before (SD) | Candidate after (SD) | Δ cand | Reference before (SD) | Reference after (SD) | Δ ref |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 1,389,592.3 (56,253.2) | 1,396,561.6 (30,450.8) | +0.50% | 4,915,994.6 (9,912.4) | 4,916,213.2 (10,510.1) | +0.00% |
| `direct_sleep005_r10` | 1,014,542.2 (45,952.5) | 1,022,488.7 (25,883.9) | +0.78% | 3,080,510.2 (10,614.6) | 3,086,108.0 (6,861.5) | +0.18% |
| `shell_sleep005_r10` | 2,454,181.4 (44,968.4) | 2,384,763.3 (39,860.9) | -2.83% | 13,487,015.7 (33,042.4) | 13,464,278.0 (25,495.5) | -0.17% |
| `parameter_scan_r2` | 996,847.9 (19,453.8) | 993,115.4 (13,748.9) | -0.37% | 1,770,047.8 (6,500.7) | 1,773,123.1 (2,965.9) | +0.17% |
| `export_json` | 675,794.3 (11,342.0) | 674,007.5 (7,342.7) | -0.26% | 763,379.5 (2,992.5) | 762,787.9 (2,612.2) | -0.08% |
| `export_csv` | 540,213.3 (5,876.7) | 540,093.0 (6,891.0) | -0.02% | 724,680.4 (2,943.3) | 725,776.3 (2,301.4) | +0.15% |
| `export_markdown` | 507,140.7 (7,312.0) | 503,756.7 (6,474.1) | -0.67% | 703,320.6 (2,660.9) | 704,453.1 (2,321.8) | +0.16% |
| `export_asciidoc` | 502,160.3 (5,273.0) | 503,959.4 (4,875.9) | +0.36% | 703,723.2 (1,903.8) | 701,615.5 (3,202.6) | -0.30% |
| `export_orgmode` | 506,185.5 (6,622.0) | 504,046.1 (9,261.3) | -0.42% | 702,644.3 (3,213.1) | 702,495.9 (2,758.7) | -0.02% |
| `debug_report` | 964,369.8 (11.3) | 964,364.3 (1.2) | -0.00% | 992,843.3 (195.6) | 992,970.2 (494.3) | +0.01% |

Existing-row before/after external wall time (means with sample SD in seconds):

| Workload | Candidate before (SD) | Candidate after (SD) | Δ cand | Reference before (SD) | Reference after (SD) | Δ ref |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 0.003997640 (0.000227698) | 0.003960196 (0.000166503) | -0.94% | 0.004373893 (0.000306636) | 0.004533928 (0.000332419) | +3.66% |
| `direct_sleep005_r10` | 0.556036494 (0.000198814) | 0.556462416 (0.000646009) | +0.08% | 0.556418645 (0.000252455) | 0.556657532 (0.000375809) | +0.04% |
| `shell_sleep005_r10` | 0.595678789 (0.001600400) | 0.591181919 (0.000755480) | -0.75% | 0.597037503 (0.002060427) | 0.592938433 (0.000809178) | -0.69% |
| `parameter_scan_r2` | 0.062156171 (0.000258568) | 0.062372763 (0.000233325) | +0.35% | 0.062314303 (0.000120887) | 0.063607547 (0.003506796) | +2.08% |
| `export_json` | 0.000683424 (0.000005472) | 0.000676857 (0.000069971) | -0.96% | 0.000729812 (0.000013106) | 0.000728065 (0.000085456) | -0.24% |
| `export_csv` | 0.000666528 (0.000007084) | 0.000782518 (0.000242843) | +17.40% | 0.000723748 (0.000015015) | 0.000706473 (0.000095822) | -2.39% |
| `export_markdown` | 0.000681741 (0.000015566) | 0.000658711 (0.000040816) | -3.38% | 0.000724949 (0.000027428) | 0.000681040 (0.000033470) | -6.06% |
| `export_asciidoc` | 0.000685549 (0.000018702) | 0.000677373 (0.000097166) | -1.19% | 0.000723882 (0.000025258) | 0.000727985 (0.000077764) | +0.57% |
| `export_orgmode` | 0.000674261 (0.000005134) | 0.000680425 (0.000055355) | +0.91% | 0.000725305 (0.000024429) | 0.000744618 (0.000078920) | +2.66% |
| `debug_report` | 0.000441862 (0.000022972) | 0.000464399 (0.000083804) | +5.10% | 0.000517578 (0.000014007) | 0.000531944 (0.000069949) | +2.78% |

After the refresh candidate parent instructions are below reference on all
eleven workloads; candidate wall is below reference on ten of eleven. The
`export_csv` wall row is above reference at +10.76% (candidate 0.000782518 ±
0.000242843 s versus reference 0.706473e-3 ± 0.000095822 s; one candidate
sample at index 8 is 0.001414945 s; candidate median 0.000689123 s versus
reference 0.000673538 s, +2.31%; excluding the maximum candidate sample mean is
0.000712248 s, +0.82%), tracked as open finding F23. GNU time peak-RSS rows
have candidate below reference on seven workloads (ratios 0.8551 to 0.9581),
equal on `direct_sleep005_r10` and `full_report_two_commands_r10` at
4,374,118.4 B each, and above on `parameter_scan_r2` by 1,228.8 B (0.57
candidate SD, 0.71 reference SD) and `shell_sleep005_r10` by 5,734.4 B (0.65
candidate SD, 0.78 reference SD). Export parent syscall counts remain 126 versus
120 on `export_json` and 125 versus 118 on the other four export rows. Existing
row changes are run-to-run variance, not improvement claims. Refreshed
scoreboard artifact: 2,686,532 bytes sha256
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`.

Accuracy command: before running accuracy, commit
`5f3a8f12ae1017cc540c0f8718892048013a4f23` recorded the scoreboard script,
scoreboard artifact, and the only `bench/accuracy-linux-x86_64.py` change, which
set `SCOREBOARD_SHA256` to
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`; candidate
and reference constants, checks, and schema were unchanged. Then
`PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output
bench/accuracy-linux-x86_64.json` ran `2026-12-30T11:02:36Z` to
`2026-12-30T11:03:21Z` in 45.24 s and exited 0, stdout and stderr empty,
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, `provenance.all_checks_passed: true`,
`observed_artifact_sha256` and `expected_artifact_sha256` both
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`,
`artifact_sha256_matches: true`, all six `host_baseline_status.checks` true,
`satisfies_phase_2_host_baseline_refresh: true`,
`phase3_input.source_artifact_sha256`
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`,
`repo_head_commit_at_run_time`
`5f3a8f12ae1017cc540c0f8718892048013a4f23`, `repo_branch_at_run_time`
`phase-1-increment-2-scoreboard-workload`, empty
`repo_worktree_status_at_run_time`, and
`repo_worktree_clean_at_run_time: true`; accuracy host load was `2.76 1.61 1.26
4/4954 13457` before and `4.41 2.22 1.48 4/4909 14566` after. Refreshed accuracy
artifact: 760,789 bytes sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`.

Baseline no-refresh determination: the baseline artifact remains 173,644 bytes
sha256 `80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`,
with `failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, candidate 398,416 bytes sha256 `395e9f09...`, reference
1,390,536 bytes sha256 `81e263a2...`, and reference provenance checks
`version_matches_expected`, `size_matches_expected`, `sha256_matches_expected`,
and `source_commit_matches_pin` all true; the unchanged binaries match its
provenance, so no baseline refresh was performed and the artifact is unchanged.
The differential (942,299 bytes sha256 `0b7d0c12...`) and all four repeat
artifacts also remain unchanged.

Findings changes: added open F23 for the `export_csv` wall sign flip and
candidate outlier; F12 remains closed on `export_json` wall and instruction
evidence; F17's accepted GNU time peak-RSS limit still holds with updated
counts; F4 remains closed, F3 deferred, F10 open, and `STATE.md` unchanged.
Historical evidence and closure records were preserved.

Acceptance gates: `make clean && make build && make test` exited 0 in 79 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit
marker `passed: leak audit (11 cases)`, the PTY marker `ok: pty progress
rendering, phases, widths, and visibility`, the install target marker `passed:
install target checks`, the runtime dependency marker `passed: runtime
dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1)`, the Python import marker `passed: python standard-library
import gate (20 files, 215 imports: 208 stdlib, 7 local)`, and the documentation
marker `ok: differential report consistency: 319 probes (233 match, 83 diverge,
3 unavailable, 0 nondeterministic)`. After the build, `bin/hyperfart` is 398,416
bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` is 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.06 s with
7 files, 173 links, 149 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; plot 29 long options, 1 short option, 8 man sections, 3
completions; and 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic). `python3 test/test_probe_definitions.py` exited 0 in 0.04 s;
`python3 test/test_python_imports.py` exited 0 in 0.19 s (20 files, 215 imports:
208 stdlib, 7 local); `python3 test/test_python_imports.py bench` exited 0 in
0.07 s (8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s (2 binaries, 25 product source files); `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.05 s with the 10 installed-file mode and byte
checks, bash/zsh completion syntax checks, and `skip: fish completion syntax
(fish not installed)`; and `git diff --check` exited 0 in 0.01
s. Artifact checks confirm new scoreboard and accuracy artifacts have
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, and `provenance.all_checks_passed: true`; accuracy has all six
host-baseline checks true and `phase3_input.source_artifact_sha256`
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`; differential
remains 942,299 bytes sha256 `0b7d0c12...`; baseline remains 173,644 bytes sha256
`80be6206...`; repeat artifacts remain unchanged; and shipped binaries remain
unchanged.

Expected CI change is about 0-5 s because the scoreboard and accuracy scripts
are manual and CI runs only `make clean && make build && make test`; the
observed Ubuntu job duration is 135-149 s against the 1,800 s timeout and
1,440 s 80% threshold, within host variance. No workflow, Makefile, product
source, or test file changed.

Falsifiers: a rerun with candidate parent instructions at or above reference on
any workload would refute the instruction sign statement; a rerun with
candidate wall at or above reference on more rows would narrow the wall
statement, and the current `export_csv` sign and outlier are recorded as F23;
any baseline provenance mismatch against the unchanged binaries would refute
the no-refresh determination; any accuracy run failing a host-baseline check or
recording a different `phase3_input.source_artifact_sha256` would refute the
accuracy provenance statement; any scoreboard or accuracy failure, abort, or
temporary-directory mismatch would refute the artifact validity statement.
Instrument limits: parent perf counters cover the parent user-space process
only; wall includes Python spawn and wait overhead; GNU time peak RSS has the
inherited-parent floor; valgrind lackey syscall counts are static counts with
translation and cost distortion; the host is shared and the record covers Linux
x86_64 only; n=10 samples per workload and tool across eleven workloads, and
repeatability statements remain scoped to the unchanged repeat artifacts and
their ten workloads.

## Phase 1 increment 3 export_csv repeat and F23 disposition record

This increment ran on branch `phase-1-increment-3-export-csv-repeat` from `main`
at `0a31b79aaed664a8eaa3f43af9dd981d93ec3f54`. Changed files:
`bench/scoreboard-repeat-4-linux-x86_64.json` (new), `README.md`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`.
No product source, test, workflow, probe, shipped binary, script, canonical
artifact, historical artifact, repeat-2 or repeat-3 artifact, or `STATE.md`
changed.

Baseline verification: `main` was at `0a31b79aaed664a8eaa3f43af9dd981d93ec3f54`
with clean worktree. `STATE.md` was 307 bytes sha256
`f0980ece81a28f3af9dc4a8794b773b209533ab2ece205113fb417621e39cbf1`, recording
merged PR #104 (merge commit `3bbd120af7525e6d36651c957a97614a4b8e0aea`,
reviewed commit `d9cadda27f12f77303c1ae738a22a40fa50c3e05`, review message 1512),
`Decisions: None`, and `Open findings: None`. Shipped binaries were
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`. Canonical
artifacts were scoreboard `bench/scoreboard-linux-x86_64.json` (2,686,532
bytes, sha256
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`), accuracy
`bench/accuracy-linux-x86_64.json` (760,789 bytes, sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`), baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` (173,644 bytes, sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`), and
differential `bench/differential-linux-x86_64.json` (942,299 bytes, sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`). Scripts were
`bench/scoreboard-linux-x86_64.py` sha256
`94ea0d2317f867ba50b75d54e083c0944db01a4336c9b1a8270c0e8568faceab` and
`bench/accuracy-linux-x86_64.py` sha256
`031d0205f96117031fc0e09075197b9ccb5320031517b5449898a45f0cbde164`.
Historical repeat-2 and repeat-3 artifacts were unchanged.
`bench/scoreboard-repeat-4-linux-x86_64.json` was absent before the run.

Defined question: under the recorded shared host, unchanged binaries, and
default scoreboard parameters, does one 11-workload repeat measurement record
candidate `export_csv` wall mean at or below reference without a single-sample
outlier, and thus satisfy the F23 closure condition with the recorded architect
decision?

Command and conditions: the command ran once and was not rerun:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-repeat-4-linux-x86_64.json
```

`PYTHONDONTWRITEBYTECODE=1` prevented an untracked `bench/__pycache__`. The
recorded harness argv is `/usr/bin/python3 bench/scoreboard-linux-x86_64.py
--output bench/scoreboard-repeat-4-linux-x86_64.json`. The script recorded start
`2026-12-30T11:17:51Z`, end `2026-12-30T11:19:33Z`, duration 102.12 s in the
artifact (102.18 s by the wrapper clock), exit code 0, and empty stdout and
stderr. The artifact is `bench/scoreboard-repeat-4-linux-x86_64.json`, 2,685,395
bytes, sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`. It records
`failures: []`, `aborted: false`, `abort_reason: null`,
`temporary_directory_removed: true`, `exit_status: 0`, eleven workloads,
`provenance.all_checks_passed: true`, and 22 preflight results with
`all_exit_zero: true`. Candidate provenance records `bin/hyperfart` 398,416
bytes sha256 `395e9f09...` version `hyperfart 0.1.0`; reference provenance
records 1,390,536 bytes sha256 `81e263a2...`, `hyperfine 2.0.0`, pin
`c5161524980522320c7d3425e714cc0965a869a5`, clean source checkout, and build
`cargo +1.99.1 build --release --locked`. Sampling was n=10 samples and 1
discarded external warmup per workload and tool, 2 valgrind lackey traces per
workload and tool, 11 workloads, 30 s per-invocation timeout, 180 s workload
timeout, and 900 s global budget. All nine required dimensions recorded
`measured` for candidate and reference on all eleven workloads.

Conditions: unchanged shared host Solus 4.9 Serenity,
`Linux 7.3.8-378.current x86_64`, glibc 2.44, AMD Ryzen 9 9950X3D 16-Core,
32 logical CPUs, `MemTotal` 195,455,324 kB, `perf_event_paranoid=2`, unchanged
toolchain and locale policy, and build flags `-std=f2023 -Wall -Wextra -I src
-Os`. Host load average recorded in the artifact was
`2.27 3.17 2.71 10/4895 81` before the run and `2.45 3.24 2.80 3/4793 10898`
after. Per-workload load averages were: `direct_true_r20` `3.61 3.43 2.80
7/4884 459` to `3.61 3.43 2.80 3/4873 1984`; `direct_sleep005_r10` `3.61 3.43
2.80 3/4873 1984` to `4.03 3.62 2.89 2/4781 2948`; `shell_sleep005_r10` `4.03
3.62 2.89 2/4781 2948` to `2.77 3.34 2.83 2/4799 7245`; `parameter_scan_r2`
`2.77 3.34 2.83 2/4799 7245` to `2.63 3.30 2.82 2/4792 7747`; `export_json`
`2.63 3.30 2.82 2/4792 7747` to `2.63 3.30 2.82 2/4791 7985`; `export_csv`
`2.63 3.30 2.82 2/4791 7985` to `2.58 3.27 2.81 2/4786 8223`;
`export_markdown` `2.58 3.27 2.81 2/4786 8223` to `2.58 3.27 2.81 2/4786
8461`; `export_asciidoc` `2.58 3.27 2.81 2/4786 8461` to `2.58 3.27 2.81
2/4786 8699`; `export_orgmode` `2.58 3.27 2.81 2/4786 8699` to `2.58 3.27
2.81 2/4785 8937`; `debug_report` `2.58 3.27 2.81 2/4785 8937` to `2.58 3.27
2.81 2/4783 9142`; `full_report_two_commands_r10` `2.58 3.27 2.81 2/4783
9142` to `2.45 3.24 2.80 2/4793 10898`.

New workload `full_report_two_commands_r10` in repeat 4: candidate parent
instructions 1,716,524.0 ± 45,645.9 versus reference 5,839,194.3 ± 9,561.2
(-70.60%), candidate wall 0.041345797 ± 0.000205595 s versus reference
0.042304789 ± 0.000500211 s (-2.27%), candidate parent task-clock 0.0012111175
± 0.0002006858 s versus reference 0.0019487851 ± 0.0002121377 s, and two
valgrind lackey traces per tool. Candidate trace counts differ only in `read`
(128 versus 129; parent totals 731 versus 732) while reference traces are
identical (1,079 each); descriptor high-water and child process counts are
identical across traces for both tools.

`export_csv` wall samples and summary, candidate:

| Tool | Wall samples by index 0 through 9 (s) | Mean (s) | Sample SD (s) | Median (s) | Min (s) | Max (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| candidate | 0.000709417, 0.000651587, 0.000602608, 0.000598488, 0.000623657, 0.000632767, 0.000612818, 0.000700977, 0.000584167, 0.000590678 | 0.0006307164 | 0.0000441449 | 0.0006182375 | 0.000584167 | 0.000709417 |
| reference | 0.000725777, 0.000672147, 0.000756167, 0.000642717, 0.000627258, 0.000662407, 0.000633408, 0.000684847, 0.000659427, 0.000658077 | 0.0006722232 | 0.0000407339 | 0.000660917 | 0.000627258 | 0.000756167 |

The candidate maximum sample is 0.000709417 s, 0.000078701 s above the candidate
mean and 1.78 sample SD above it; the candidate range is 0.000125250 s versus
reference 0.000128909 s. Excluding the maximum candidate sample leaves nine
samples with mean `M` = 0.0006219719 s.

F23 condition values and evaluation: `C` = candidate `export_csv` wall mean =
0.0006307164 s; `R` = reference `export_csv` wall mean = 0.0006722232 s; `M` =
candidate `export_csv` wall mean excluding the maximum candidate sample =
0.0006219719 s. `C <= R` is true (`C - R` = -0.000041508 s, -6.17%), and
`M <= R` is true (`M - R` = -0.000050251 s, -7.48%). Both parts hold, so the
F23 condition holds.

Disposition: the architect decision dated 2026-12-30 accepts the canonical
`6a41187...` `export_csv` wall difference as not reproduced run-to-run variance
under the recorded conditions, and F23 is closed with this repeat-4 evidence,
condition values, and artifact hash. F10 is the remaining open finding. The
canonical scoreboard artifact and its reported row remain unchanged; the record
continues to state plainly that canonical candidate wall is below reference on
ten of eleven workloads with `export_csv` above at +10.76% and one candidate
sample at 0.001414945 s, and that repeat 4 records the `export_csv` row at or
below reference without a single-sample outlier.

Shared ten-row and new-row comparison with canonical artifact `6a41187...`.
These are a second measurement under the recorded conditions, not an improvement
claim; Δ cand and Δ ref are repeat-4 minus canonical divided by canonical, and
Repeat-4 Δ vs reference is candidate minus reference divided by reference in
repeat 4. Parent instructions:

| Workload | Canonical candidate ± SD | Repeat-4 candidate ± SD | Δ cand | Canonical reference ± SD | Repeat-4 reference ± SD | Δ ref | Repeat-4 Δ vs reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 1,396,561.6 ± 30,450.8 | 1,403,732.8 ± 29,183.8 | +0.51% | 4,916,213.2 ± 10,510.1 | 4,947,750.5 ± 10,762.9 | +0.64% | -71.63% |
| `direct_sleep005_r10` | 1,022,488.7 ± 25,883.9 | 1,013,856.3 ± 18,189.6 | -0.84% | 3,086,108.0 ± 6,861.5 | 3,095,591.0 ± 7,027.9 | +0.31% | -67.25% |
| `shell_sleep005_r10` | 2,384,763.3 ± 39,860.9 | 2,458,203.9 ± 64,140.7 | +3.08% | 13,464,278.0 ± 25,495.5 | 13,541,407.2 ± 32,271.3 | +0.57% | -81.85% |
| `parameter_scan_r2` | 993,115.4 ± 13,748.9 | 997,989.9 ± 16,824.1 | +0.49% | 1,773,123.1 ± 2,965.9 | 1,776,002.8 ± 4,956.9 | +0.16% | -43.81% |
| `export_json` | 674,007.5 ± 7,342.7 | 674,539.8 ± 10,909.8 | +0.08% | 762,787.9 ± 2,612.2 | 762,888.0 ± 2,853.4 | +0.01% | -11.58% |
| `export_csv` | 540,093.0 ± 6,891.0 | 545,818.7 ± 5,917.7 | +1.06% | 725,776.3 ± 2,301.4 | 727,481.2 ± 2,594.9 | +0.23% | -24.97% |
| `export_markdown` | 503,756.7 ± 6,474.1 | 505,619.1 ± 7,912.0 | +0.37% | 704,453.1 ± 2,321.8 | 706,290.9 ± 1,772.0 | +0.26% | -28.41% |
| `export_asciidoc` | 503,959.4 ± 4,875.9 | 504,059.3 ± 5,955.0 | +0.02% | 701,615.5 ± 3,202.6 | 703,252.3 ± 2,298.0 | +0.23% | -28.32% |
| `export_orgmode` | 504,046.1 ± 9,261.3 | 505,398.9 ± 7,525.1 | +0.27% | 702,495.9 ± 2,758.7 | 705,300.4 ± 2,825.6 | +0.40% | -28.34% |
| `debug_report` | 964,364.3 ± 1.2 | 964,815.4 ± 11.1 | +0.05% | 992,970.2 ± 494.3 | 993,250.4 ± 411.5 | +0.03% | -2.86% |
| `full_report_two_commands_r10` | 1,709,712.2 ± 53,036.3 | 1,716,524.0 ± 45,645.9 | +0.40% | 5,803,159.5 ± 10,476.2 | 5,839,194.3 ± 9,561.2 | +0.62% | -70.60% |

Wall time:

| Workload | Canonical candidate ± SD (s) | Repeat-4 candidate ± SD (s) | Δ cand | Canonical reference ± SD (s) | Repeat-4 reference ± SD (s) | Δ ref | Repeat-4 Δ vs reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_true_r20` | 0.003960196 ± 0.000166503 | 0.004202439 ± 0.000124198 | +6.12% | 0.004533928 ± 0.000332419 | 0.004828890 ± 0.000394752 | +6.51% | -12.97% |
| `direct_sleep005_r10` | 0.556462416 ± 0.000646009 | 0.556798117 ± 0.001125896 | +0.06% | 0.556657532 ± 0.000375809 | 0.558404651 ± 0.005282355 | +0.31% | -0.29% |
| `shell_sleep005_r10` | 0.591181919 ± 0.000755480 | 0.592119719 ± 0.002072609 | +0.16% | 0.592938433 ± 0.000809178 | 0.593205820 ± 0.000896085 | +0.05% | -0.18% |
| `parameter_scan_r2` | 0.062372763 ± 0.000233325 | 0.062530051 ± 0.000179761 | +0.25% | 0.063607547 ± 0.003506796 | 0.062739877 ± 0.000157899 | -1.36% | -0.33% |
| `export_json` | 0.000676857 ± 0.000069971 | 0.000671558 ± 0.000039691 | -0.78% | 0.000728065 ± 0.000085456 | 0.000752485 ± 0.000077535 | +3.35% | -10.75% |
| `export_csv` | 0.000782518 ± 0.000242843 | 0.000630716 ± 0.000044145 | -19.40% | 0.000706473 ± 0.000095822 | 0.000672223 ± 0.000040734 | -4.85% | -6.17% |
| `export_markdown` | 0.000658711 ± 0.000040816 | 0.000650201 ± 0.000038554 | -1.29% | 0.000681040 ± 0.000033470 | 0.000713804 ± 0.000057287 | +4.81% | -8.91% |
| `export_asciidoc` | 0.000677373 ± 0.000097166 | 0.000619055 ± 0.000045632 | -8.61% | 0.000727985 ± 0.000077764 | 0.000723483 ± 0.000136007 | -0.62% | -14.43% |
| `export_orgmode` | 0.000680425 ± 0.000055355 | 0.000643889 ± 0.000040862 | -5.37% | 0.000744618 ± 0.000078920 | 0.000667250 ± 0.000026358 | -10.39% | -3.50% |
| `debug_report` | 0.000464399 ± 0.000083804 | 0.000447718 ± 0.000038185 | -3.59% | 0.000531944 ± 0.000069949 | 0.000520015 ± 0.000048056 | -2.24% | -13.90% |
| `full_report_two_commands_r10` | 0.041462079 ± 0.000913284 | 0.041345797 ± 0.000205595 | -0.28% | 0.041987672 ± 0.000824312 | 0.042304789 ± 0.000500211 | +0.76% | -2.27% |

In repeat 4 candidate parent instructions are below reference on all eleven
workloads and candidate wall is below reference on all eleven workloads;
changes from the canonical artifact column are run-to-run variance in this
second measurement, not improvement claims.

Feasibility sentence correction: in the Phase 1 increment 2 record under
"Defined question and new workload", the unrecorded sentence beginning "The
quick feasibility check on both binaries exited 0 and showed candidate parent
instructions well below reference with low wall variance;" was replaced with a
citation to the recorded preflight (`all_exit_zero: true` over the 22 results)
and the measured `full_report_two_commands_r10` row in canonical artifact
`6a41187...` (candidate parent instructions -70.54% and wall -1.25%, n=10
samples per tool with the recorded sample SDs). No other numbers, hashes, or
historical text in that record changed.

Findings changes: F23 is closed with the repeat-4 artifact hash, condition values
`C`, `R`, and `M`, and the 2026-12-30 architect decision; Scope notes record F10
as the remaining open finding and observe `STATE.md` at 307 bytes sha256
`f0980e...`. The F10 row received only the authorized current-pointer
correction to the observed `STATE.md` facts and open-finding status; its closure
criterion and all other finding rows are unchanged. Live text in
`README.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and
`docs/FINDINGS.md` states F23 closed and F10 the remaining open finding, keeps
the canonical artifact and its +10.76% `export_csv` row unchanged, and keeps
repeat-2 and repeat-3 scoped to their unchanged ten-workload artifacts while
distinguishing the new 11-workload repeat-4 artifact.

Housekeeping: `git branch --merged main` listed `main`,
`phase-1-increment-2-scoreboard-workload`, and the active increment branch;
`git branch -d phase-1-increment-2-scoreboard-workload` deleted the merged
branch (was `d9cadda`), leaving local branches `main` and
`phase-1-increment-3-export-csv-repeat`. No remote branch or remote-tracking
ref was changed.

Acceptance gates: `make clean && make build && make test` exited 0 in 74.87 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit marker
`passed: leak audit (11 cases)`, the PTY marker `ok: pty progress rendering,
phases, widths, and visibility`, the install target marker `passed: install
target checks`, the runtime dependency marker `passed: runtime dependency gate
(2 binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, the
Python import marker `passed: python standard-library import gate (20 files, 215
imports: 208 stdlib, 7 local)`, and the documentation marker `ok: differential
report consistency: 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic)` and `ok: markdown links and anchors: 7 files, 179 links, 155
anchors`. After the build, `bin/hyperfart` is 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` is 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.06 s with 7
files, 179 links, 155 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; plot 29 long options, 1 short option, 8 man sections, 3
completions; and 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic). `python3 test/test_probe_definitions.py` exited 0 in 0.04 s
with `ok: automatic-unit report probes use stable sleep workloads`; `python3
test/test_python_imports.py` exited 0 in 0.19 s (20 files, 215 imports: 208
stdlib, 7 local); `python3 test/test_python_imports.py bench` exited 0 in 0.08 s
(8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.02 s (2 binaries, 25 product source files); `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.05 s with 10 installed-file mode and byte checks,
repeat-install idempotency, bash/zsh completion syntax checks, and `skip: fish
completion syntax (fish not installed)`; and `git diff --check` exited 0 in 0.01
s. New repeat-4 artifact checks: `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, `exit_status: 0`,
`provenance.all_checks_passed: true`, 11 workloads, candidate and reference
provenance matching the unchanged binaries, 22 preflight results with
`all_exit_zero: true`, n=10 samples and 1 discarded warmup per tool, two valgrind
traces per tool and workload, and `check_artifact_structure` returned an empty
error list. Unchanged artifact checks: canonical scoreboard 2,686,532 bytes
sha256 `6a411878...`; canonical accuracy 760,789 bytes sha256 `9aaf1c7e...`;
baseline 173,644 bytes sha256 `80be6206...`; differential 942,299 bytes sha256
`0b7d0c12...`; repeat-2/3 scoreboard and accuracy hashes unchanged; shipped
binaries unchanged; `bench/scoreboard-linux-x86_64.py` and
`bench/accuracy-linux-x86_64.py` hashes unchanged; `STATE.md` unchanged at 307
bytes sha256 `f0980ece...`.

Unchanged hashes after the run: canonical scoreboard 2,686,532 bytes sha256
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`; canonical
accuracy 760,789 bytes sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`; baseline
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`;
differential 942,299 bytes sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`; repeat-2
scoreboard 2,406,579 bytes sha256 `d1a9d6b5...`; repeat-3 scoreboard 2,408,274
bytes sha256 `96b34bcf...`; repeat-2 accuracy 759,335 bytes sha256 `f7c999ed...`;
repeat-3 accuracy 760,542 bytes sha256 `95702d5c...`; shipped binaries
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`; scripts
`bench/scoreboard-linux-x86_64.py` sha256
`94ea0d2317f867ba50b75d54e083c0944db01a4336c9b1a8270c0e8568faceab` and
`bench/accuracy-linux-x86_64.py` sha256
`031d0205f96117031fc0e09075197b9ccb5320031517b5449898a45f0cbde164`; and
`STATE.md` 307 bytes sha256
`f0980ece81a28f3af9dc4a8794b773b209533ab2ece205113fb417621e39cbf1`.

Falsifiers: a repeat-4 artifact with `C > R` or `M > R`, a failed provenance or
structure check, a recorded workload timeout, an abort, a non-empty `failures`
list, or a candidate maximum sample that drives the mean above reference would
refute the F23 closure condition; any changed canonical or historical artifact
hash, binary hash, script hash, or `STATE.md` hash would refute the unchanged
baseline statement. Limits: this is one additional 11-workload scoreboard run on
the same shared Linux x86_64 host with n=10 samples per workload and tool; wall
time includes Python spawn and wait overhead; parent perf counters cover the
parent user-space process only; GNU time peak RSS has the inherited-parent floor;
valgrind lackey syscall counts are static counts with translation and cost
distortion; the comparison with the canonical artifact is a second measurement
under the recorded conditions and supports no general superiority claim.

Expected CI change is about 0 s because the repeat run is manual and no product
source, test, workflow, script, or Makefile change occurred; the observed PR CI
job duration is recorded in the implementer report or left pending with the run
state.

## Phase 1 increment 4 record: differential divergence classification gate

This increment ran on branch `phase-1-increment-4-divergence-classification-gate`
from `main` at `b04ebe683f24bcb6242bf3fda1438d60801d681b`. Changed files:
`test/differential_divergence_classification.json` (new),
`test/verify_documentation.py`, `docs/compatibility.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No product source,
workflow, probe script, shipped binary, bench script, canonical artifact,
historical artifact, repeat-2, repeat-3, or repeat-4 artifact, `Makefile`,
`doc/`, `README.md`, `docs/FINDINGS.md`, or `STATE.md` changed.

Baseline verification: `main` was at
`b04ebe683f24bcb6242bf3fda1438d60801d681b` with clean worktree. `STATE.md` was
409 bytes sha256
`73b7ade580e62e83d5150722448fa6f4ed36ab2d961a31bf1a6172c93c1911ae`, recording
merged PR #104 and PR #105, `Decisions: None`, and `Open findings: None`.
Shipped binaries were `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`. Canonical
artifacts were scoreboard `bench/scoreboard-linux-x86_64.json` 2,686,532 bytes
sha256 `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`,
accuracy `bench/accuracy-linux-x86_64.json` 760,789 bytes sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`, repeat-4
`bench/scoreboard-repeat-4-linux-x86_64.json` 2,685,395 bytes sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`, baseline
`bench/baseline-phase-2-current-tree-linux-x86_64.json` 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`, and
differential `bench/differential-linux-x86_64.json` 942,299 bytes sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`. The
differential report recorded 319 probes: 233 match, 83 diverge, 3 unavailable,
and 0 nondeterministic; the 83 diverging probes by area were cli 24, exits 12,
exports 12, failures 3, guards 1, lifecycle 2, metrics 4, parameters 1, report
17, and runs 7.

Auditor-verified gap: `test/verify_documentation.py` checked differential report
schema, status and area counts, and reference metadata but did not classify
diverging probes; the 83 divergences were recorded only in prose in
`docs/compatibility.md`. The 37 program-identity divergences were described
under CLI and parsing, but `docs/compatibility.md` had no explicit-exception
bullet for them under `## Explicit compatibility exceptions`.
`test/test_probe_definitions.py` checked automatic-unit probe definitions and
the permission-denied probes and did not classify divergences.

Classification mapping: `test/differential_divergence_classification.json` has
schema marker `differential-divergence-classification/v1`, report path
`bench/differential-linux-x86_64.json`, exception source `docs/compatibility.md`,
four class entries, and 83 probe entries. Each class entry records `label`,
`doc_markers`, `owner`, `reproducer`, `trigger`, and `status`. The four classes
and assignment counts are:

| Class | Assignments | Documented marker or markers |
| --- | ---: | --- |
| `program_identity` | 37 | `**Program identity in help, version, usage lines, and the guard example.**` |
| `json_metadata_identity` | 24 | `**JSON metadata identity.**` |
| `retained_console_lines` | 38 | `**Retained confidence interval and Cohen's d in the console report.**` and `**Retained outlier counts in the console report.**` |
| `decimal_parameter_scan` | 1 | `**12-decimal parameter scan range.**` |

The 37 `program_identity` probes are the help, version, usage-line, and guard
group. The 24 `json_metadata_identity` assignments are the 23 `out.json`
file-effect probes plus `export_stdout_json`. The 38 `retained_console_lines`
assignments are the 21 retained-only probes, the 16 non-debug JSON file-effect
probes, and `export_stdout_json`. The 16 non-debug JSON file-effect probes and
`export_stdout_json` map to both `json_metadata_identity` and
`retained_console_lines`; the other probes map to one class. The four mapped
classes cover 83 unique diverging probe IDs with no unknown IDs.

Gate behavior: `check_differential_divergence_classification` in
`test/verify_documentation.py` is called from `main` after
`check_differential_report`. It parses the classification file and the
differential report and fails when the classification file is missing,
unreadable, not a JSON object, or lacks the schema marker, report path,
exception source, `classes` object, or `probes` object; when a `diverge` probe
has no classification entry; when a mapping is empty, non-list, repeats a
class, or names an unknown class; when a mapped probe is absent from the report
or no longer has status `diverge`; when a declared class is unused, lacks a
required field, has a non-string or empty metadata value, or has an empty
`doc_markers` list; and when any class doc marker is absent from
`docs/compatibility.md`. Existing checks and failure paths are unchanged. The
pass line is `ok: differential divergence classification: 83 diverging probes,
4 exception classes`; failures print `FAIL:` lines and return 1 through the
existing failure handling. Temporary mutation checks restored the original
file and confirmed exit 1 naming each fault for a stale match-probe mapping
`cli_double_dash`, an absent probe `not_a_probe`, an unknown class
`bogus_class`, a missing exception marker, a missing `owner` field, and an
unused class.

Fail-on-old-state evidence:

1. With the new check present and
   `test/differential_divergence_classification.json` absent, `python3
   test/verify_documentation.py ./bin/hyperfart` exited 1 in 0.060 s with
   existing checks passing and:
   `FAIL: could not parse test/differential_divergence_classification.json:
   [Errno 2] No such file or directory:
   '/home/hakim/Projects/ai/vibe/hyperfart/test/differential_divergence_classification.json'`
   followed by `failed: 1 check(s) failed`.
2. After adding the mapping, the same command exited 0 in 0.063 s with
   `ok: differential divergence classification: 83 diverging probes, 4
   exception classes`.
3. Removing the `param_scan_decimal_12_places` entry from a temporary working
   copy and running the same command exited 1 with
   `FAIL: class 'decimal_parameter_scan' is declared but not used by any
   probe` and `FAIL: diverging probe 'param_scan_decimal_12_places' has no
   classification mapping`, followed by `failed: 2 check(s) failed`. Restoring
   the entry and rerunning returned exit 0 with the classification pass line
   and left the file sha256
   `62b518fb7cc54921590556f64a0be3b8eabf1cf3e7b2ff3c6efb5f40915c88c9`
   unchanged; no temporary file remains.

Program-identity exception correction: `docs/compatibility.md` adds the
explicit-exception bullet `**Program identity in help, version, usage lines,
and the guard example.**` with scope, rationale, all 37 probe IDs, tests
`test_cli.f90` and `test/cli_tests.sh`, and the falsifier that any help,
version, usage, or guard difference beyond the hyperfart/hyperfine identity
wording described in the scope would refute it. The report summary adds the
live sentence that every `diverge` probe is mapped in
`test/differential_divergence_classification.json` and checked by
`test/verify_documentation.py` against the explicit-exception markers in
`docs/compatibility.md`, and that missing, stale, or unknown mappings fail the
gate. Existing exception bullets and compatibility facts are unchanged.

Acceptance gates: `make clean && make build && make test` exited 0 in 74.38 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit
marker `passed: leak audit (11 cases)`, the PTY marker `ok: pty progress
rendering, phases, widths, and visibility`, the install target marker `passed:
install target checks`, the runtime dependency marker `passed: runtime
dependency gate (2 binaries, 25 product source files, dependencies:
ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6,
linux-vdso.so.1)`, the Python import marker `passed: python standard-library
import gate (20 files, 215 imports: 208 stdlib, 7 local)`, the markdown marker
`ok: markdown links and anchors: 7 files, 180 links, 156 anchors`, the
differential marker `ok: differential report consistency: 319 probes (233
match, 83 diverge, 3 unavailable, 0 nondeterministic)`, and the classification
marker `ok: differential divergence classification: 83 diverging probes, 4
exception classes`. After the build, `bin/hyperfart` remained 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remained 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.065 s with
7 files, 180 links, 156 anchors; 27 help options, 30 documented options, 3
documented exceptions; 27 long options, 17 short options, 8 man sections, 3
completions; plot 29 long options, 1 short option, 8 man sections, 3
completions; 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic); and `differential divergence classification: 83 diverging
probes, 4 exception classes`. `python3 test/test_probe_definitions.py` exited 0
in 0.039 s with `ok: automatic-unit report probes use stable sleep workloads`.
`python3 test/test_python_imports.py` exited 0 in 0.172 s (20 files, 215
imports: 208 stdlib, 7 local); `python3 test/test_python_imports.py bench`
exited 0 in 0.071 s (8 files, 124 imports: 117 stdlib, 7 local); `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0
in 0.023 s (2 binaries, 25 product source files); `sh test/test_install.sh
./bin/hyperfart` exited 0 in 0.050 s with 10 installed-file mode and byte
checks, repeat-install idempotency, bash and zsh completion syntax checks, and
`skip: fish completion syntax (fish not installed)`; and `git diff --check`
exited 0 in 0.005 s. The documentation gate file changed from 519 to 810 lines
and sha256 `df1edf35ea0ffcc2ae0ffcba9bf52120328e987ab6ab4a7ace5132ef2a6a3240`;
the new classification file is 10,087 bytes sha256
`62b518fb7cc54921590556f64a0be3b8eabf1cf3e7b2ff3c6efb5f40915c88c9`.

Unchanged hashes after the increment: canonical scoreboard 2,686,532 bytes
sha256 `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`;
canonical accuracy 760,789 bytes sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`; repeat-4
scoreboard 2,685,395 bytes sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`; baseline
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`;
differential 942,299 bytes sha256
`0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215` with 319
probes (233 match, 83 diverge, 3 unavailable, 0 nondeterministic); repeat-2
scoreboard sha256 `d1a9d6b5...`; repeat-3 scoreboard sha256 `96b34bcf...`;
repeat-2 accuracy sha256 `f7c999ed...`; repeat-3 accuracy sha256 `95702d5c...`;
binaries `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 253,784 bytes sha256
`42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`; bench
scripts `bench/scoreboard-linux-x86_64.py` sha256
`94ea0d2317f867ba50b75d54e083c0944db01a4336c9b1a8270c0e8568faceab` and
`bench/accuracy-linux-x86_64.py` sha256
`031d0205f96117031fc0e09075197b9ccb5320031517b5449898a45f0cbde164`; and
`STATE.md` 409 bytes sha256
`73b7ade580e62e83d5150722448fa6f4ed36ab2d961a31bf1a6172c93c1911ae`.

Expected CI change is about 0 to 2 s: the new classification check adds one
small JSON read and mapping validation inside the existing
`test/verify_documentation.py` run, and the local documentation check took
0.065 s. Recent Ubuntu jobs ran 113 to 146 s against the 1,800 s timeout with
the 1,440 s 80% threshold, so the change remains within host variance; the
observed PR CI job duration is recorded in the implementer report or left
pending with the run state.

Findings changes: none. F3 remains deferred with its restore condition, F10
remains open, and F23 remains closed; `docs/FINDINGS.md` was not edited and
`STATE.md` was not edited.

Housekeeping: `git branch --merged main` listed `main`,
`phase-1-increment-3-export-csv-repeat`, and the active increment branch;
`git branch -d phase-1-increment-3-export-csv-repeat` deleted the merged branch
(was `d62c29038f7dea07384c044d3026825d32832db7`), leaving local branches `main`
and `phase-1-increment-4-divergence-classification-gate`. No remote branch or
remote-tracking ref was changed.

Falsifiers: any `diverge` probe without a mapping, any mapped probe absent from
the report or not in status `diverge`, any empty or unknown class mapping, any
unused class, any missing or non-string class metadata, any class marker absent
from `docs/compatibility.md`, or a missing classification file would refute the
gate claim; any changed canonical, historical, repeat, or differential artifact
hash, binary hash, script hash, or `STATE.md` hash would refute the unchanged
baseline statement; and a mapping that does not match the documented
compatibility groups would refute the classification record. Limits: the gate
checks mapping structure and that each class marker is present in
`docs/compatibility.md`; it does not rerun the differential probes or verify
that each probe's runtime output matches its mapped cause, and the `owner`,
`reproducer`, and `trigger` metadata are checked as non-empty strings. The
mapping is derived from the committed differential report and the documented
groups in `docs/compatibility.md`, not from an unrecorded rerun.

## Increment record: hyperfart-plot leak audit coverage and main-state teardown

This increment runs on branch `increment-plot-leak-audit` from `main` at
`5ad5ef94b0e76eb520db673e66ca876f15b52b82`. The changed files are
`test/leak_audit.sh`, `Makefile`, `src/hyperfart_plot.f90`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. `STATE.md`,
`bench/**`, `.github/workflows/ci.yml`, `test/test_hyperfart_plot.py`, and
`test/test_plot.f90` are unchanged; `docs/FINDINGS.md` is unchanged because no
tracked finding was opened or closed.

`test/leak_audit.sh` keeps the 11 `hyperfart` cases and their assertions and
adds 16 generated-fixture `hyperfart-plot` cases: `--version`, `--help`, basic
schema-2 summary, `--histogram`, `--progression`, `--whisker --sort-by median`,
`--percentiles`, `--comparison` across two files with matching command lists,
`--parametrized`, `--svg`, `--html`, invalid option and invalid value exits 2,
missing file, malformed JSON, and unsupported schema exits 1. It fails when a
supplied binary is missing, unreadable, or not executable, or when a fixture
cannot be created. `Makefile` invokes
`sh test/leak_audit.sh ./$(BIN_DIR)/hyperfart ./$(BIN_DIR)/hyperfart-plot` when
valgrind is available.

Red evidence: on the saved pre-increment `bin/hyperfart-plot` (253,784 bytes,
sha256 `42e24c767e7ec629c3cc9f60d6654774d0911c7bd5033e600eee5567812409bd`),
`sh test/leak_audit.sh ./bin/hyperfart /tmp/hyperfart-plot-baseline` exited 1
with 45 failed assertions over 27 cases. `plot-summary` exited 99 and reported
`definitely lost 1493 bytes in 10 blocks` and `indirectly lost 1026 bytes in 20
blocks`; `plot-comparison` reported 1,693 definitely lost in 10 blocks and 2,054
indirectly lost in 40 blocks; `plot-svg` and `plot-html` reported 1,586 and
1,589 definitely lost in 11 blocks; `plot-missing-file`, `plot-malformed-json`,
and `plot-unsupported-schema` reported 1 byte definitely lost in 1 block and
exit 99. The measured allocation origins were main-program allocatable
variables in `src/hyperfart_plot.f90` and components parsed by
`src/plot_json.f90`.

Green evidence: `src/hyperfart_plot.f90` adds `release_state`, which deallocates
the main-owned allocatable arrays, deferred-length strings, and allocatable
components of `comparison` and `parametrized`; it runs before every
`exit_with_code` and at normal completion.
`sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 8.31 s
with all 27 cases logging `ok` and summary
`passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)`. Falsifier:
any nonzero definite, indirect, or possible loss, newly opened descriptor,
nonzero memcheck error summary, or changed deterministic output or exit status.

Output parity: the saved pre-increment and post-change `bin/hyperfart-plot`
matched on exit status, stdout bytes, and stderr bytes for 16 deterministic cases
(`--version`, `--help`, summary, histogram, progression, whisker sorted,
percentiles, comparison, parametrized, SVG, HTML, invalid option, invalid value,
missing file, malformed JSON, unsupported schema); the SVG (5,729 bytes) and
HTML (5,841 bytes) chart files were byte-identical.

## Phase 1 increment 5 record: repeatability record completion and F24 disposition

This documentation increment ran on branch
`phase-1-increment-5-repeatability-record` at
`1973e4a001994db9f8c5d831b747225722e7a089` with a clean worktree, two prior
artifact commits `f38890c` and `1973e4a0`, and no pull request. Changed files:
`README.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and
`docs/FINDINGS.md`. No scoreboard or accuracy rerun, new artifact, existing
artifact edit, script, source, test, workflow, `Makefile`, `doc/`, `STATE.md`,
or branch deletion occurred. The four committed new artifacts are
`bench/accuracy-repeat-4-linux-x86_64.json` (760,846 bytes, sha256
`1c14937f9d27253113c58a26cc60dc1f4defda6e2d88c4fb7c85b9d2242bb078`),
`bench/scoreboard-repeat-5-linux-x86_64.json` (2,685,630 bytes, sha256
`b6b1cb206ed454fff8c59b8698a987d15e69bb625e781d739a1d8b434357fcba`),
`bench/accuracy-repeat-5-linux-x86_64.json` (760,760 bytes, sha256
`d4429d5b4af4c4de9f3a0eed282ca26045ffabb7dbc414f8ec6c4561b9b420b9`), and
`bench/scoreboard-repeat-6-linux-x86_64.json` (2,687,584 bytes, sha256
`f9e3bf815351417958d41e9beb2844764f98fe863ee0f5e7057a9b5be2fba96c`).
Canonical scoreboard `bench/scoreboard-linux-x86_64.json` (2,686,532 bytes,
sha256 `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`),
repeat-4 scoreboard `bench/scoreboard-repeat-4-linux-x86_64.json` (2,685,395
bytes, sha256 `823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`),
canonical accuracy `bench/accuracy-linux-x86_64.json` (760,789 bytes, sha256
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`), and the
historical repeat-2 and repeat-3 artifacts remain unchanged.

Commands that produced the four new artifacts:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-repeat-4-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-repeat-5-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-repeat-5-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-repeat-6-linux-x86_64.json
```

All four new artifacts record `failures: []`, `aborted: false`,
`abort_reason: null`, `temporary_directory_removed: true`, `exit_status: 0`,
and `provenance.all_checks_passed: true` with 9 provenance checks passed. Both
new scoreboard repeats record eleven workloads including
`full_report_two_commands_r10`, 10 samples per workload and tool, 1 discarded
warmup invocation per workload and tool (warmup list length 2, one per tool), 2
valgrind traces per workload and tool, all nine required dimensions `measured`,
and expected candidate and reference metadata. Both new accuracy repeats record
`phase3_input.source_artifact_sha256`
`6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`, all six
`host_baseline_status.checks` true,
`satisfies_phase_2_host_baseline_refresh: true`, empty
`repo_worktree_status_at_run_time`, and `repo_worktree_clean_at_run_time: true`.
Accuracy repeat 4 ran at HEAD `c90d4e716b6b01100799ec9502bad5a4670fd54b` and
repeat 5 at `f38890cc13ad99416a3319739055ccfe66a4b39e`, both on
`phase-1-increment-5-repeatability-record`. Conditions, artifact tables,
four-run 11-workload scoreboard tables, three-run current-hash accuracy tables,
extreme-sample details, and falsifiers are in the [Phase 1 increment 5 record:
repeatability record completion and F24
disposition](measurement.md#phase-1-increment-5-record-repeatability-record-completion-and-f24-disposition).

The four scoreboard runs are canonical `6a41187...`, repeat 4 `823ac135...`,
repeat 5 `b6b1cb20...`, and repeat 6 `f9e3bf81...`. Candidate mean parent
instructions are below reference on 11 of 11 workloads in each run (44 of 44
workload-run pairs). Wall signs are negative in all four runs on eight
workloads; three rows are mixed. `shell_sleep005_r10` is negative in canonical,
repeat 4, and repeat 6 and positive in repeat 5 at +0.066%, resolved by the
predeclared single-extreme rule with candidate-max-excluded +0.000071% and
reference-min-excluded +0.018674% both keeping the positive sign (simultaneous
removal gives -0.047%, a sensitivity, not a second flip). `export_csv` is
positive in canonical at +10.764% and negative in repeats 4, 5, and 6
(-6.175%, -7.387%, -9.739%); F23 remains closed with its 2026-12-30 architect
decision and the canonical row unchanged. `export_orgmode` has observed wall
signs `-`, `-`, `-`, `+` across canonical, repeat 4, repeat 5, and repeat 6 and
carries no per-run sign claim: repeat-6 candidate mean is 0.0006892452 s versus
reference 0.0006836661 s (+0.816%), the four-run candidate mean is 0.000675684
± 0.0000215973 s versus reference 0.000704503 ± 0.0000353751 s (-4.09%),
candidate range is 4.5356e-05 s and reference range 7.7368e-05 s, removing the
candidate maximum gives -0.962%, removing the reference minimum gives -0.030%,
and both extreme samples stay below the 3 SD threshold (1.579 SD and 1.614 SD).
The predeclared single-extreme rule fired STOP on `export_orgmode` repeat 6;
the STOP was verified, repeat 6 remains valid and is retained, and no repeat 7
was run. The 2026-12-30 architect decision accepts the mixed sign for the
current four-run record under the no-general-superiority caveat and tracks F24.
Repeat 6 is not treated as invalid, discarded, or excluded, and no claim is made
that removing extreme samples preserves the sign.

The three current-hash accuracy runs are canonical accuracy `9aaf1c7e...`,
repeat 4 `1c14937f...`, and repeat 5 `d4429d5b...`, all bound to scoreboard hash
`6a41187...`; the historical accuracy repeat-2 and repeat-3 artifacts remain
scoped to the old scoreboard hash and ten-workload set. Across the three runs,
signed error against `sleep_only_true` is positive in all eight sleep case and
tool rows, CPU-burn signed error is positive in all four user and total rows,
and allocation excess is below N in all rows for both tools and both allocation
sizes. End-to-end sleep signed-error directions are mixed: direct 0.01 is `+++`
for both tools, direct 0.05 is `+-+` for both tools, direct 0.25 is `+++` for
candidate and `-+-` for reference, and shell 0.05 is `--+` for candidate and
`+-+` for reference in canonical, repeat 4, repeat 5 order; no end-to-end repeat
claim is made.

F24 row and architect decision: `docs/FINDINGS.md` adds F24 (`export_orgmode`
wall sign instability) with owner `implementation`, trigger `any scoreboard
refresh or export wall-timing task`, status Open with the 2026-12-30 architect
decision accepting the mixed sign for the current four-run record under the
no-general-superiority caveat, and closure criterion: a future chartered change
records candidate `export_orgmode` wall mean at or below reference in every
recorded full 11-workload run under recorded conditions, or a recorded architect
decision closes, bounds, or defers the residual. F10 remains open, F23 remains
closed, and the historical finding rows are unchanged.

Acceptance gates: `make clean && make build && make test` exited 0 in 81 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit marker
`passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)`, the PTY
progress marker `ok: pty progress rendering, phases, widths, and visibility`,
the install target marker `passed: install target checks`, the runtime
dependency marker `passed: runtime dependency gate (2 binaries, 25 product
source files, dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, the Python import marker
`passed: python standard-library import gate (20 files, 215 imports: 208 stdlib,
7 local)`, and the documentation markers `ok: markdown links and anchors: 7
files, 185 links, 161 anchors` and `ok: differential report consistency: 319
probes (233 match, 83 diverge, 3 unavailable, 0 nondeterministic)`. After the
build, `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remains 261,976 bytes sha256
`71c3c7c1cd26aa28aa4f6f9be8f19d2928607f013819e9bb83503efe6e1d614b`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
185 links, 161 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
plot 29 long options, 1 short option, 8 man sections, 3 completions; 319 probes
(233 match, 83 diverge, 3 unavailable, 0 nondeterministic); and classification
83 probes/4 classes. `python3 test/test_python_imports.py bench` exited 0 with 8
files, 124 imports: 117 stdlib, 7 local. `git diff --check` exited 0. All
existing and new artifact hashes, bench script hashes, binary hashes, and
`STATE.md` 307 bytes sha256
`4d054e6085e5134fd0e5c260a7d3ebd4e6c9d633ba15df860ac560a0d851d7a6` remain
unchanged.

Expected CI change is about 0-2 s from documentation-only edits; observed PR
#107 jobs were 122 s and 130 s, far below the 1,800 s timeout and 1,440 s 80%
threshold. No workflow, Makefile, source, test, script, binary, or artifact
change occurred.

## Phase 1 increment 6 record: 12-workload scoreboard and accuracy refresh

This measurement increment ran on branch `phase-1-increment-6-12-workload-scoreboard`
from `main` at `6624c230bb590fe5a3e39559ccba887c0590faaf` with a clean worktree
and no pull request at run time. Changed files: `bench/scoreboard-linux-x86_64.py`
(appended `direct_sleep010_r20` after the existing eleven `WORKLOADS` entries),
`bench/accuracy-linux-x86_64.py` (`SCOREBOARD_SHA256` only),
`bench/scoreboard-linux-x86_64.json` (refreshed canonical 12-workload
artifact), `bench/accuracy-linux-x86_64.json` (refreshed canonical accuracy
artifact), `README.md`, `docs/measurement.md`,
`docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`. No product source,
test, binary, workflow, Makefile, `doc/`, `STATE.md`, baseline, differential,
leak-audit, profile, or historical repeat artifact changed. The two script and
scoreboard changes were committed first at
`b6b0294e92cc9253e8a68dbcb7296b55d3025332`; docs and the accuracy artifact
followed.

The new workload `direct_sleep010_r20` runs `--warmup 1 --runs 20 'sleep 0.01'`
with no export suffix and asks whether, on a non-debug direct default console
report with 20 internal recorded runs, the candidate retains lower parent
user-space instruction mean and lower external wall mean than the pinned
reference, and what within-run sample variance and 95%
confidence-interval/outlier report the workload records under the recorded
conditions. Candidate parent instructions are 1,402,527.9 ± 28,980.6 versus
reference 5,280,231.4 ± 11,688.2 (-73.44%); candidate wall is 0.218812350 ±
0.000681995 s versus reference 0.219530597 ± 0.000682217 s (-0.33%). The
candidate preflight default report for the 20 internal runs records wall 10.5
ms ± 0.2 ms, min 10.4 ms, max 11.5 ms, `Outliers: Wall Time 1, Memory 6`, and
95% CI [ms] `10.378975 .. 10.596900`; the reference preflight report records
10.4 ms ± 0.1 ms, min 10.3 ms, max 10.7 ms. The falsifier is a rerun under the
recorded conditions with candidate parent instructions or wall at or above
reference on this workload.

Commands:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 bench/scoreboard-linux-x86_64.py --output bench/scoreboard-linux-x86_64.json
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-linux-x86_64.json
```

The canonical scoreboard artifact `bench/scoreboard-linux-x86_64.json`
(2,962,565 bytes, sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`) ran from
`2026-12-30T14:39:58Z` to `2026-12-30T14:41:57Z` in 118.37 s with `failures: []`,
`aborted: false`, `abort_reason: null`, `temporary_directory_removed: true`,
`exit_status: 0`, `provenance.all_checks_passed: true`, 12 workloads, 24
preflight entries all exit 0, all nine dimensions `measured`, 10 samples per
workload and tool, warmup list length 2 per workload, and 2 valgrind traces per
tool and workload. Across the twelve workloads candidate parent instructions
are below reference on all twelve and candidate wall is below reference on all
twelve. The `export_orgmode` reference wall includes one sample of 0.001653433 s
(candidate median 0.000677467 s versus reference median 0.000727312 s, -6.85%;
reference-max-excluded difference -5.85%). The `export_csv` row records
candidate wall 0.000676754 ± 0.000019681 s versus reference 0.000725110 ±
0.000013666 s (-6.67%). The `full_report_two_commands_r10` row remains in the
12-workload set with unchanged id and args and refreshed values 1,695,511.5 ±
37,139.1 versus reference 5,851,698.5 ± 18,988.4 parent instructions (-71.03%)
and wall 0.041699144 ± 0.001763211 s versus reference 0.041786173 ± 0.000438312
s (-0.21%).

The canonical accuracy artifact `bench/accuracy-linux-x86_64.json` (761,209
bytes, sha256 `fc7844eafdd791281f4020e4bf0ae129213f418897d9f98fe60bd78585c6e59f`)
ran from `2026-12-30T14:42:18Z` to `2026-12-30T14:43:03Z` in 45.33 s with
`failures: []`, `aborted: false`, `temporary_directory_removed: true`,
`exit_status: 0`, `provenance.all_checks_passed: true`,
`phase3_input.source_artifact_sha256` `bfb0e620...`,
`host_baseline_status.expected_artifact_sha256` and `observed_artifact_sha256`
equal to that hash, `artifact_sha256_matches: true`, all six
`host_baseline_status.checks` true,
`satisfies_phase_2_host_baseline_refresh: true`, empty
`repo_worktree_status_at_run_time`, `repo_worktree_clean_at_run_time: true`,
`repo_head_commit_at_run_time` `b6b0294e92cc9253e8a68dbcb7296b55d3025332`, and
`repo_branch_at_run_time` `phase-1-increment-6-12-workload-scoreboard`.

Historical scope and findings: `bench/scoreboard-linux-x86_64.json` and
`bench/accuracy-linux-x86_64.json` were refreshed in place; the superseded
hashes `6a41187...` and `9aaf1c7e...` and superseded script hashes
`94ea0d23...` and `031d0205...` remain historical evidence, and no separate
11-workload archive file was created. The repeat-2 through repeat-6 scoreboard
artifacts and repeat-2 through repeat-5 accuracy artifacts remain unchanged.
The four-run 11-workload scoreboard repeatability record and three-run
current-hash accuracy record remain historical for those artifacts; the new
canonical 12-workload scoreboard and accuracy runs are single runs, and no new
cross-run repeatability claim is made for the 12-workload set. F24 remains Open
with its historical 11-workload evidence and 11-workload closure criterion; the
canonical path now holds the 12-workload artifact and `6a41187...` is
historical. F23 remains Closed and F10 remains Open; `STATE.md` was not edited
and remains 409 bytes sha256
`3c04d7de992e7816120f4396bedb6275e59b8db20146d995c855dc00bb891ddd`.

The full conditions, artifact table, results, and falsifiers are in the
[Phase 1 increment 6 record: 12-workload scoreboard and accuracy
refresh](measurement.md#phase-1-increment-6-record-12-workload-scoreboard-and-accuracy-refresh).
Acceptance gates: `make clean && make build && make test` exited 0 in 79.46 s
with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit
marker `passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)`, the
PTY progress marker `ok: pty progress rendering, phases, widths, and
visibility`, the install target marker `passed: install target checks`, the
runtime dependency marker `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, the Python
import marker `passed: python standard-library import gate (20 files, 215
imports: 208 stdlib, 7 local)`, and the documentation markers `ok: markdown
links and anchors: 7 files, 192 links, 168 anchors`, `ok: differential report
consistency: 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic)`, and `ok: differential divergence classification: 83
diverging probes, 4 exception classes`. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files, 192 links,
168 anchors; 27 help options, 30 documented options, 3 documented exceptions;
27 long options, 17 short options, 8 man sections, 3 completions; plot 29 long
options, 1 short option, 8 man sections, 3 completions; 319 probes (233 match,
83 diverge, 3 unavailable, 0 nondeterministic); and classification 83 probes/4
classes. `python3 test/test_python_imports.py bench` exited 0 with 8 files, 124
imports: 117 stdlib, 7 local. `git diff --check` exited 0. After the build,
`bin/hyperfart` remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remains 261,976 bytes sha256
`71c3c7c1cd26aa28aa4f6f9be8f19d2928607f013819e9bb83503efe6e1d614b`;
`STATE.md` remains 409 bytes sha256
`3c04d7de992e7816120f4396bedb6275e59b8db20146d995c855dc00bb891ddd`, and all
historical repeat artifacts, baseline, differential, leak-audit, profile, and
`bench/bench_common.py` hashes remain unchanged.

## Phase 1 increment 7 record: clock-resolution calibration and short-sleep accuracy

This measurement increment ran on branch
`phase-1-increment-7-accuracy-clock-resolution-short-sleep` from `main` at
`fa934ec123be3e705a507668a003adbc701e70ae` with a clean worktree. Changed
files: `bench/accuracy_helpers.c` (added `clock_res` mode calling `clock_getres`
for `CLOCK_MONOTONIC` and `CLOCK_PROCESS_CPUTIME_ID`; existing modes unchanged),
`bench/accuracy-linux-x86_64.py` (added direct sleep duration `"0.002"` in
ascending order `("0.002", "0.01", "0.05", "0.25")`, recorded one helper
`clock_res` calibration invocation under `calibration.clock_resolution`, added
structural assertions for positive parsed resolutions and the new sleep case,
and updated the docstring and direct-sleep condition text),
`bench/accuracy-linux-x86_64.json` (refreshed canonical accuracy artifact),
`README.md`, `docs/measurement.md`, `docs/hyperfine-parity-plan.md`, and
`docs/FINDINGS.md`. No product source, test, binary, workflow, Makefile,
`doc/`, `STATE.md`, scoreboard artifact, baseline, differential, leak-audit,
profile, or historical repeat artifact changed. The helper and script changes
were committed first at `1eefe24210431878f17f3739388878d2d3666c88`; the accuracy
artifact and docs followed. No new CLI flags or parameter overrides were added,
and the scoreboard artifact remained 2,962,565 bytes sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`.

Defined question: what are the recorded `CLOCK_MONOTONIC` and
`CLOCK_PROCESS_CPUTIME_ID` resolutions, and how do candidate and reference
tool-reported wall means for a direct 0.002 s sleep compare with the external
spawn-to-wait true value and the helper child sleep-only true value under the
recorded shared-host conditions? Report means, signed and relative errors
against both true values, within-run and across-invocation variance, true-value
dispersion, and load conditions; assert no accuracy threshold. Rejected
alternatives were additional peak-RSS allocation sizes (the existing 0/8/32 MiB
instrument grid already covers allocation and increases runtime) and
hardware-counter cases (the accuracy script parses wall, CPU, and peak RSS only;
F4 seccomp probes cover permission denial). Before-run checks confirmed
`perf_event_paranoid=2` and no hardware-counter case selected.

Commands:

```sh
git commit -m "accuracy: record clock resolution and add 0.002 s sleep"
PYTHONDONTWRITEBYTECODE=1 python3 bench/accuracy-linux-x86_64.py --output bench/accuracy-linux-x86_64.json
```

The accuracy artifact `bench/accuracy-linux-x86_64.json` is 856,927 bytes,
sha256 `d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`. It
ran from `2026-12-30T15:09:06Z` to `2026-12-30T15:09:52Z` in 45.45 s with empty
stdout, exit status 0, `failures: []`, `aborted: false`,
`temporary_directory_removed: true`, `provenance.all_checks_passed: true`,
`phase3_input.source_artifact_sha256` `bfb0e620...`, all six
`host_baseline_status.checks` true,
`satisfies_phase_2_host_baseline_refresh: true`, empty
`repo_worktree_status_at_run_time`, `repo_worktree_clean_at_run_time: true`,
`repo_head_commit_at_run_time` `1eefe24210431878f17f3739388878d2d3666c88`, and
`repo_branch_at_run_time`
`phase-1-increment-7-accuracy-clock-resolution-short-sleep`. Run load average
was `2.46 2.14 1.55 10/4851 136` before and `3.30 2.45 1.69 3/4788 1363` after.
The helper compile record is `compiled` with exit code 0 and empty stderr, and
the helper source sha256 is
`4087cb53a2847082ab474348ea0f66d7b2ddd428f133390e18c8f41cb5e8453b`; the updated
script sha256 is
`83d1ad1e513f90bab4084e031e15044de81e06d8982cb76c4706943ea2625193`.

Clock-resolution calibration: one `accuracy_helpers clock_res` invocation
exited 0 and recorded 1 ns (0.000000001 s) for both `CLOCK_MONOTONIC` and
`CLOCK_PROCESS_CPUTIME_ID`, with both parsed values positive. The helper output,
command, exit code, source hash, and parsed values are in
`calibration.clock_resolution`. `clock_getres` reports advertised resolution
only; timer slack and wakeup latency remain inside the sleep spans and
tool-reported wall values.

The direct `sleep 0.002` true values (2 warmup + 20 runs each) are
`end_to_end_true` mean 0.002375746 s, sample sd 0.000058567 s, min
0.002298112 s, max 0.002493901 s, and `sleep_only_true` mean 0.002052350 s,
sample sd 0.000003077 s, min 0.002039553 s, max 0.002054842 s. Tool-reported
direct 0.002 s wall means are candidate 0.002809893 s (+0.000434147 s,
+18.2741% against end-to-end; +0.000757542 s, +36.9110% against sleep-only;
within-run mean variance 5.758968e-06 s²; across-invocation variance
6.432969e-07 s²) and reference 0.002354922 s (-0.000020824 s, -0.8765% against
end-to-end; +0.000302571 s, +14.7427% against sleep-only; within-run mean
variance 4.192412e-09 s²; across-invocation variance 1.932489e-10 s²). The
candidate 0.002 s distribution includes one first-sample outlier of 0.015561724 s
in invocation 0 (invocation 0 mean 0.003735950 s; invocation 1 mean 0.002357385
s; invocation 2 mean 0.002336344 s; all 30 samples mean 0.002809893 s, median
0.002352167 s, sample sd 0.002409450 s, min 0.002286472 s, max 0.015561724 s);
the reference all-30-sample median is 0.002330767 s, sample sd 0.000063534 s,
min 0.002282982 s, max 0.002543631 s. The candidate outlier and very-short-sleep
precision anomaly are tracked as open finding F25. The 0.002 s case loads were
`2.58 2.18 1.57 4/4864 255` before and `2.58 2.18 1.57 3/4837 300` after for
true values, and `3.28 2.35 1.63 5/4870 435` before and
`3.28 2.35 1.63 2/4870 507` after for the tool case. All direct sleep cases
(0.002, 0.01, 0.05, 0.25 s), the shell 0.05 s case, CPU burn, and allocations
remain measured; the outlier and first-run dispersion are recorded as observed
without rerunning to chase a different result.

Falsifier: a rerun under the recorded conditions where `clock_getres` fails,
reports a missing or non-positive resolution, either 0.002 s true value is
missing or unparsed, a 0.002 s tool invocation fails or emits a schema error,
or a provenance or host-baseline check fails would refute the structural
measurement claim; the recorded error and dispersion values are single-run
observations and would be refuted by a rerun yielding different means or
dispersion. No accuracy threshold is asserted.

Historical scope and findings: the superseded canonical accuracy hash
`fc7844eafdd791281f4020e4bf0ae129213f418897d9f98fe60bd78585c6e59f` (761,209
bytes) and superseded script/helper hashes remain historical evidence, and no
separate archive artifact was created. The scoreboard artifact, repeat-2
through repeat-6 scoreboard artifacts, repeat-2 through repeat-5 accuracy
artifacts, baseline, differential, leak-audit, profile, `bench/bench_common.py`,
`bench/scoreboard-linux-x86_64.py`, and `bench/ref_timer.c` remain unchanged.
The current accuracy and 12-workload scoreboard runs are single runs; the
four-run 11-workload / three-run accuracy repeatability statements remain scoped
to their historical artifacts. F10, F24, and F25 remain Open, and F23 remains
Closed; `STATE.md` was not edited and remains 511 bytes sha256
`7269027ae5ba8aa3727cdc0f740f8727e1bad177e254066c585c1b446c460024`. The full
conditions, true-value table, tool-reported error/variance table, and artifact
record are in the [Phase 1 increment 7 record:
clock-resolution calibration and short-sleep accuracy](measurement.md#phase-1-increment-7-record-clock-resolution-calibration-and-short-sleep-accuracy).

Acceptance gates: `make clean && make build && make test` exited 0 in 79.92 s
(start `2026-12-30T15:11:12Z`, end `2026-12-30T15:12:32Z`) with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:`, the leak-audit marker
`passed: leak audit (11 hyperfart cases, 16 hyperfart-plot cases)`, the PTY
progress marker `ok: pty progress rendering, phases, widths, and visibility`,
the install target marker `passed: install target checks`, the runtime
dependency marker `passed: runtime dependency gate (2 binaries, 25 product
source files, dependencies: ld-linux-x86-64.so.2, libc.so.6, libgcc_s.so.1,
libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, the Python import marker
`passed: python standard-library import gate (20 files, 215 imports: 208 stdlib,
7 local)`, and the documentation markers `ok: markdown links and anchors: 7
files, 195 links, 171 anchors`, `ok: differential report consistency: 319
probes (233 match, 83 diverge, 3 unavailable, 0 nondeterministic)`, and
`ok: differential divergence classification: 83 diverging probes, 4 exception
classes`. After the build, `bin/hyperfart` remains 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` remains 261,976 bytes sha256
`71c3c7c1cd26aa28aa4f6f9be8f19d2928607f013819e9bb83503efe6e1d614b`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with 7 files,
195 links, 171 anchors; 27 help options, 30 documented options, 3 documented
exceptions; 27 long options, 17 short options, 8 man sections, 3 completions;
plot 29 long options, 1 short option, 8 man sections, 3 completions; 319 probes
(233 match, 83 diverge, 3 unavailable, 0 nondeterministic); and classification
83 probes/4 classes. `python3 test/test_python_imports.py bench` exited 0 with 8
files, 124 imports: 117 stdlib, 7 local. `git diff --check` exited 0. No
differential rerun was needed because product source and binaries are unchanged
and all differential inputs are unchanged.

## Phase 5 increment 2 record: hyperfart-plot summary JSON export

This increment runs on branch `phase-5-increment-2-plot-summary-json` from
`main` at `f43a40fae551a082c94a7e67d4a304860403213e`. The changed files are
`src/hyperfart_plot.f90`, `src/plot_render.f90`, `test/test_plot.f90`,
`test/test_hyperfart_plot.py`, `test/verify_documentation.py`,
`test/leak_audit.sh`, `doc/hyperfart-plot.1`, the three
`doc/completions/hyperfart-plot.*` files, `README.md`, `docs/usage.md`,
`docs/compatibility.md`, `docs/measurement.md`, `docs/FINDINGS.md`, and this
plan. `STATE.md`, `Makefile`, `src/main.f90`, `src/cli.f90`, `bench/**`,
`docs/output.md`, and other tests are unchanged. `docs/FINDINGS.md` and the
current-state paragraph above update the read-only `STATE.md` observation to
613 bytes, sha256
`0ee458751c16289ba3b6aaccf7c84d3cef6558c2d129c389d287c6561cc6d284`, with
merged PR #110 at merge commit `49828a8371116a3790c4ee6ddbcd69018894f24e`,
reviewed commit `3d6191ea287df7fb4415a5208575e41b1b92d3b1`, review message
1633; F10, F24, and F25 remain Open and F23 remains Closed.

Feature: `--summary-json FILE` and `--summary-json=FILE` write a deterministic
`hyperfart-plot-summary/v1` JSON document with fixed key order, two-space
indentation, LF line endings, one trailing newline, 17-significant-digit
scientific numeric literals, JSON string escaping with raw bytes at or above
0x20 preserved, and `null` for unavailable optional statistics. The file is
written only after input parsing, validation, and chart writing; duplicate,
missing, empty, and `-` paths exit 2 with lowercase `error:` and no file, and
write failures exit 1 with `Error:` and no stdout summary. Existing terminal,
SVG, and HTML bytes are unchanged and summary JSON is invariant under
`--time-unit`, `--percentiles`, accepted `--log-x`/`--log-y`/`--log-time`,
`--title`, and `--labels`.

Tests and gates: `test/test_plot.f90` adds escaping, number, null, key-order,
indentation, display-name fallback, comparison, parametrized, and determinism
unit checks; `test/test_hyperfart_plot.py` adds exact schema/value checks,
multi-file independent metrics, reference scaling, byte invariance, chart and
SVG/HTML combinations, comparison and parametrized blocks, sort-order
preservation, named/unnamed and non-string display-name cases, repeat
determinism, and adversarial validation and write failures;
`test/leak_audit.sh` adds `plot-summary-json` and expects
`passed: leak audit (11 hyperfart cases, 17 hyperfart-plot cases)`;
`test/verify_documentation.py` expects 30 plot long options. Fail-on-old-state:
the saved pre-change `bin/hyperfart-plot` (261,976 bytes, sha256
`71c3c7c1cd26aa28aa4f6f9be8f19d2928607f013819e9bb83503efe6e1d614b`) exited 2
as `unknown option '--summary-json'` with empty stdout and no file, while the
new binary exits 0 and writes valid JSON.

Binary identity: `bin/hyperfart` remains 398,416 bytes, sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`.
`bin/hyperfart-plot` moved from 261,976 bytes, sha256
`71c3c7c1cd26aa28aa4f6f9be8f19d2928607f013819e9bb83503efe6e1d614b`, to 319,320
bytes, sha256
`a76321f10dbfbfebbdbd589fcc3a976127cda6c8c10fd59f7ff8a3020f012397`. Whole
shipped set moved from 660,392 bytes (47.49% of 1,390,536) to 717,736 bytes
(51.62%); the plot binary deltas above the 216,856 / 233,240 / 249,688
baselines are 102,464 / 86,080 / 69,632 bytes.

Artifact no-refresh determination: the scoreboard, accuracy, differential,
baseline, and leak-audit artifacts track `bin/hyperfart` only and contain no
`hyperfart-plot` size or hash, so no artifact was refreshed. All 29
`bench/*.json` files and `bench/bench_common.py` are unchanged, with canonical
scoreboard sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`, accuracy
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`,
differential `0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`,
baseline `80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`,
and leak-audit `3d247a7be3ddd87a5e5aced2e7594960c671a3b2aea4fdd0975a15a75bd41ce9`.
No differential rerun is required. Documentation updates cover the man page,
three completions, `docs/usage.md`, `docs/compatibility.md` (matrix count 26
match/extension items), `README.md`, and current measurement observations;
`docs/output.md` has no plot section and is unchanged.

Acceptance gates: `make clean && make build` exited 0 with no warnings;
`./bin/test_plot`, `python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot`,
`sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot`,
`python3 test/verify_documentation.py ./bin/hyperfart`,
`python3 test/test_python_imports.py bench`,
`python3 test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot`,
`sh test/test_install.sh ./bin/hyperfart`, and `git diff --check` exited 0.
Expected CI change is about 1-4 s for the added plot tests and one leak-audit
case; no workflow or CI file changed.
Final acceptance on the final tree: `make clean && make build && make test`
exited 0 in 82.63 s (build 6.34 s, test 76.29 s) with zero warning/error
matches, the 17-case plot leak-audit marker, the install target marker, the
runtime dependency marker, the Python import marker, and the updated plot
documentation summary.

## Phase 5 increment 3 record: hyperfart-plot multi-metric selection

This increment runs on branch `phase-5-increment-3-plot-multi-metric` from
`main` at `818e0d6b9df7de7dbc7a1401c845378597ab167b` (parent
`0b037971e253a31647b2863a7a524aaab0669e45`, merged PR #111). Changed files:
`src/hyperfart_plot.f90`, `test/test_hyperfart_plot.py`,
`test/leak_audit.sh`, `doc/hyperfart-plot.1`,
`doc/completions/hyperfart-plot.fish`, `doc/completions/hyperfart-plot.zsh`,
`README.md`, `docs/usage.md`, `docs/compatibility.md`, `docs/measurement.md`,
`docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`. `STATE.md`,
`Makefile`, `bench/**`, `.github/**`, `docs/output.md`, `doc/hyperfart.1`,
main completions, `src/plot_json.f90`, `src/plot_stats.f90`,
`src/plot_render.f90`, `test/test_plot.f90`, and historical records are
unchanged.

Feature: `--metric NAME` and `--metric=NAME` can be repeated with distinct names
to select an ordered metric list in command-line order, with each value one raw
metric name and no comma splitting. Duplicate exact names including mixed forms
exit 2 during option parsing with `error: option '--metric' contains duplicate
metric 'NAME'` and the usage line. One or more analyses are built per (input
file, selected metric) pair in file-major, metric-major order. Terminal output
prints the existing per-file section format for each pair separated by one blank
line, and single-metric stdout, stderr, and summary JSON bytes are unchanged.
Every selected metric must be present with a numeric value in every measurement
of every file; missing metrics exit 1 with the existing `Error: ... missing
metric 'NAME'` diagnostic and empty stdout before any summary write. Repeated
metrics combined with any chart selector or chart output (`--histogram`,
`--progression`, `--whisker`, `--comparison`, `--parametrized`, `--svg`,
`--html`) exit 2 before input reads with `error: option '<chart>' cannot be
combined with multiple metrics` and the usage line; chart-only dependent options
keep their existing validation errors when no chart selector or output is
present. `--reference-metrics` checks every selected name against the 10-entry
table before reads and scales and labels each metric independently.
`--time-unit` requires every selected metric to start with `time_` and exits 2
with the existing first-non-time-metric diagnostic otherwise, leaving summary
JSON unchanged. `--summary-json` keeps schema `hyperfart-plot-summary/v1` and all
existing keys, writing one file object per (input file, selected metric) pair in
file-major, metric-major order with existing v1 file keys; comparison and
parametrized blocks remain absent. `release_state` deallocates the new
main-owned metric list array.

Tests and gates: `test/test_hyperfart_plot.py` adds the single-metric,
repeated/mixed-form, ordering, determinism, stats, percentiles, duplicate/empty,
missing-metric, time-unit, reference-metrics, summary JSON, chart-conflict,
chart-dependent validation, and optional legacy-binary cases.
`test/leak_audit.sh` adds the two-metric fixture and `plot-multi-metric` case
using repeated `--metric` with `--percentiles` and `--summary-json`, raising the
gate to 29 cases with marker `passed: leak audit (11 hyperfart cases, 18
hyperfart-plot cases)`. `test/verify_documentation.py` was not changed and keeps
`EXPECTED_PLOT_LONG_OPTIONS = 30`.

Fail-on-old-state: the saved pre-change `bin/hyperfart-plot` (319,320 bytes,
sha256
`a76321f10dbfbfebbdbd589fcc3a976127cda6c8c10fd59f7ff8a3020f012397`) exited 2
with `error: option '--metric' specified more than once`, 0 stdout bytes, and no
summary file on `--metric time_wall_clock --metric memory_peak_resident
--summary-json <tmp>/old-summary.json <fixture>`. The new binary exits 0 with two
`File:` sections and two summary file entries `time_wall_clock` and
`memory_peak_resident` on the same command. Old and new single-metric default
stdout/stderr bytes and explicit `--metric memory_peak_resident` summary JSON
bytes matched on the same fixture; the optional legacy check in
`test/test_hyperfart_plot.py ./bin/hyperfart-plot
/tmp/hf-plot-inc3/hyperfart-plot-pre` exited 0 in 0.595 s.

Binary identity and size: `bin/hyperfart` remains 398,416 bytes, sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`.
`bin/hyperfart-plot` moved from 319,320 bytes, sha256
`a76321f10dbfbfebbdbd589fcc3a976127cda6c8c10fd59f7ff8a3020f012397`, to 319,320
bytes (+0 bytes), sha256
`22d2626613906bdb57ed7ce871a7bc96bf3f3c72e09bb152fa5f95696e13435d`. The whole
shipped set is 717,736 bytes (51.62% of the 1,390,536-byte reference binary),
unchanged in bytes; the plot binary deltas above the 216,856 / 233,240 / 249,688
baselines remain 102,464 / 86,080 / 69,632 bytes.

Artifact no-refresh determination: scoreboard, accuracy, differential, baseline,
and leak-audit artifacts track `bin/hyperfart` only and contain no
`hyperfart-plot` size or hash, so no artifact was refreshed. All 29
`bench/*.json` files and `bench/bench_common.py` are unchanged, with canonical
scoreboard sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`, accuracy
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`,
differential `0b7d0c12d50697619fd60ab72faec1a0f946b5c368348b72bd95166c024b0215`,
baseline `80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`,
and leak-audit `3d247a7be3ddd87a5e5aced2e7594960c671a3b2aea4fdd0975a15a75bd41ce9`.
No differential rerun is required. `STATE.md` is 715 bytes sha256
`1865ab69a3d4432529ce4123e1b4550f0f30b4238e07a86673663ce71f98da8e`, read only
and not edited; it records merged PR #111 at merge commit
`0b037971e253a31647b2863a7a524aaab0669e45`, reviewed commit
`0fa1af3ca393f7c8727155c8ff9dc9d4fd403936`, review message 1653. The live
observation above and the F10 row and current-state notes in `docs/FINDINGS.md`
were updated to the same observed `STATE.md` bytes, hash, and PR #111 row. F10,
F24, and F25 remain Open, F23 remains Closed, and no finding was added.

Documentation: `src/hyperfart_plot.f90` help text describes repeatable
`--metric`; `doc/hyperfart-plot.1`, the plot completion descriptions,
`docs/usage.md`, `docs/compatibility.md` (matrix count 27 match/extension items
with the repeated-metric extension and unchanged 11 divergences), `README.md`,
and `docs/measurement.md` carry the behavior, validation, schema extension,
example, and binary-hash updates.

Acceptance gates: `make clean && make build` exited 0 with no warnings;
`python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in 0.590 s;
`sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 8.736 s
with the 18-plot-case marker; `python3 test/verify_documentation.py
./bin/hyperfart` exited 0 with 7 files, 198 links, 174 anchors; 27 help options,
30 documented options, 3 documented exceptions; 27 long options, 17 short
options, 8 man sections, 3 completions; plot 30 long options, 1 short option, 8
man sections, 3 completions; 319 probes (233 match, 83 diverge, 3 unavailable, 0
nondeterministic); and classification 83 probes/4 classes; `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` exited 0;
`python3 test/test_python_imports.py bench` exited 0 with 8 files, 124 imports:
117 stdlib, 7 local; `sh test/test_install.sh ./bin/hyperfart` exited 0 with 10
installed files; and `git diff --check` exited 0. Final acceptance on the final tree: `make clean && make build && make test` exited 0 in 81 s with zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact including `passed: leak audit (11 hyperfart cases, 18 hyperfart-plot cases)`, the 18-plot-case gate, install, runtime dependency, Python import, and updated plot documentation summaries. Expected CI
time change is about 1-4 s for the added CLI groups and one leak-audit case on
the current ~2m40s Ubuntu job, far below the 1,800 s timeout and 1,440 s 80%
threshold; no workflow or CI file changed.

## Phase 5 increment 4 record: hyperfart-plot size profile and unwind-table reduction

This increment runs on branch `phase-5-increment-4-plot-size-unwind` from
`main` at `a7c0fe8ef585be4be0f3c69b3d943c77cdaef333` (parent
`e4e44d8bbe294ab5ac8297d5cd6ae5a754560ad4`, merged PR #112). Changed files:
`Makefile`, `README.md`, `docs/compatibility.md`, `docs/measurement.md`,
`docs/hyperfine-parity-plan.md`, and `docs/FINDINGS.md`. `STATE.md`, all `src/**`
and `test/**` files, all `bench/**` files, `.github/**`, `doc/**`,
`docs/usage.md`, `docs/output.md`, main completions, and historical increment
records and anchors are unchanged. No size-ratchet test or gate was added.
Backlog item 15 remains deferred, and prior increment branches including
`phase-1-increment-4-divergence-classification-gate` were not deleted because
local branch cleanup is outside the PR diff and cannot be reviewed in this
increment.

Profile: read-only `file`, `readelf -h`, `readelf -S -W`, `readelf -d`,
`readelf -p .comment`, `size -A` on `bin/hyperfart-plot` and the six objects
`build/plot/plot_json.o`, `build/plot/plot_stats.o`,
`build/plot/plot_render.o`, `build/plot/hyperfart_plot.o`,
`build/statistics.o`, and `build/outliers.o`, `nm -S --size-sort --radix=d` on
those objects, and `strings -td bin/hyperfart-plot` were run after `make clean &&
make build`. The baseline binary was 319,320 bytes, sha256
`22d2626613906bdb57ed7ce871a7bc96bf3f3c72e09bb152fa5f95696e13435d`, ELF64 PIE
x86-64, dynamically linked, stripped, with 31 section headers. The `size -A`
sections that changed were `.eh_frame_hdr` 1,420 to 132 (-1,288) and `.eh_frame`
12,316 to 748 (-11,568); the `size -A` total moved from 314,379 to 301,523
(-12,856) and the file size moved from 319,320 to 307,032 bytes (-12,288,
-3.85%), with the difference from alignment and layout. `.text` 267,753 and
`.rodata` 20,912 are unchanged, as are all other sections; `.note.gnu.build-id`
remains 36 bytes with a changed value and the binary retains its Build ID,
`.comment` `GCC: (Solus) 15.2.1 20260604`, and the four shared-library
dependencies `libgfortran.so.5`, `libm.so.6`, `libgcc_s.so.1`, and `libc.so.6`.

Object evidence: the four plot production objects carried 11,664 bytes of
`.eh_frame` before the change and none after it: `plot_json.o` total 34,130 to
32,266 (`.text` 28,219, `.rodata.str1.1` 2,697, `.rodata` 640, `.eh_frame`
1,864 to 0), `plot_stats.o` 20,623 to 18,023 (`.text` 15,430, `.rodata.str1.1`
643, `.rodata` 992, `.eh_frame` 2,600 to 0), `plot_render.o` 164,056 to 160,704
(`.text` 153,726, `.rodata.str1.1` 2,844, `.rodata` 1,168, `.eh_frame` 3,352 to
0), and `hyperfart_plot.o` 83,825 to 79,977 (`.text` 66,707, `.rodata.str1.1`
12,028, `.rodata` 60, `.eh_frame` 3,848 to 0). Shared `statistics.o` 2,724
(`.eh_frame` 360) and `outliers.o` 2,164 (`.eh_frame` 320) are unchanged. The
largest text symbols from `nm` were unchanged in size before and after,
including `MAIN__` 22,389, `json_command_record` 20,984,
`render_svg_parametrized` 17,952, `append_svg_whisker_panel` 17,823,
`parse_export_json` 15,835, `render_svg_comparison` 13,825,
`render_svg_progression` 12,561, `json_parametrized_member` 9,474,
`append_svg_panel` 7,647, `json_comparison_member` 7,027,
`render_terminal_whisker` 6,547, `json_file_record` 5,991,
`write_file_analysis.13` 5,977, and `render_terminal_progression` 5,927.

Instrument limits: the binary is stripped with `-Wl,-s`, so the final ELF has no
`.symtab` or debug sections; symbol attribution comes from pre-link `.o` files
compiled with the same flags and the shared `statistics.o` and `outliers.o`, and
object symbol sizes are not additive to final `.text` after linking, alignment,
and optimization. `strings` and section contents do not prove dead code without
relocation analysis; `size` and `readelf` cannot show runtime performance or
whether unwind metadata is used by external debuggers. Removing asynchronous
unwind tables means debuggers, backtraces, and unwind-dependent profilers cannot
unwind through those four plot objects; no runtime speed win is claimed because
no plot runtime benchmark was run.

Candidate flags: `-Wl,--build-id=none` (319,240 bytes, -80, dispatch scratch
measurement) was rejected to keep build-ID correlation; `-Oz` on plot production
objects (311,128 bytes, -8,192, sha256
`069b7b05f3b9fbe3dbf19435104bcfaea5f05289f3d0178ac62a62fa17026574`, command
`make clean && make build PLOT_FFLAGS='-std=f2023 -Wall -Wextra -I src -Os -Oz'`)
was rejected because it changes codegen optimization policy with no plot
runtime benchmark; `-flto` on plot production objects and plot link (301,640
bytes, -17,680, sha256
`516d06ef22207d499439ea7df3e68ffbbcb0770f411a9cf06cb733a1034fbce2`, link emitted
`lto-wrapper: warning: using serial compilation of 7 LTRANS jobs`) was rejected
for build complexity and the serial LTRANS warning; `-fno-stack-protector`
(315,224 bytes, -4,096, dispatch scratch measurement) was rejected because it
weakens hardening. `-Oz` and `-flto` are tracked as F26 Open under owner
`implementation` with reproducer flags and commands, trigger, and closure
criterion. Selected: `Makefile` adds `PLOT_FFLAGS = $(FFLAGS)
-fno-asynchronous-unwind-tables` and uses it only on the four plot production
object rules; `FFLAGS`, `TEST_FFLAGS`, shared `statistics.o` and `outliers.o`,
all `bin/hyperfart` rules, plot link flags, and all test rules are unchanged.

Deterministic build and parity: two `make clean && make build` runs exited 0 in
6.053 s and 6.044 s, both produced `bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562` and
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`, `cmp`
verified both binaries byte-identical across builds and `bin/hyperfart`
byte-identical to the saved pre-change binary, and both build logs had zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`. The saved pre-change
`bin/hyperfart-plot` 319,320 bytes `22d26266...` and the new binary matched exit
status, stdout bytes, stderr bytes, and generated file bytes on `--help`,
`--version`, default summary, `--summary-json` (1,979 bytes sha256
`6e372f6c...`), `--svg` (3,899 bytes sha256 `7335d3e9...`), `--html` (4,011
bytes sha256 `eb151f1f...`), repeated `--metric time_wall_clock --metric
memory_peak_resident`, and the `--metric no_such_metric` error case (exit 1,
stderr 89 B). The parity script exited 0.

Gates: `./bin/test_plot`, `python3 test/test_hyperfart_plot.py
./bin/hyperfart-plot` (0.687 s), `sh test/leak_audit.sh ./bin/hyperfart
./bin/hyperfart-plot` (8.791 s, `passed: leak audit (11 hyperfart cases, 18
hyperfart-plot cases)`), `python3 test/test_locale_independence.py
./bin/hyperfart ./bin/hyperfart-plot` (0.123 s), `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` (0.023
s, unchanged six dependencies), `python3 test/verify_documentation.py
./bin/hyperfart` (`7 files, 200 links, 176 anchors`, 27 help options/30
documented/3 exceptions, 27 long/17 short/8 man/3 completions, plot 30 long/1
short/8 man/3 completions, 319 probes with 233 match/83 diverge/3 unavailable/0
nondeterministic, 83 diverging/4 exception classes), `python3
test/test_python_imports.py bench` (8 files, 124 imports: 117 stdlib, 7 local),
`sh test/test_install.sh ./bin/hyperfart` (10 installed files, fish syntax
skipped), and `git diff --check` all exited 0.

Artifact and ledger: all 29 `bench/*.json` files and
`bench/bench_common.py` (sha256
`f6a9dd39dfacb2ea1123668992ce7c239a6b7d4dae9bfb92061cd74f805a92bb`) are
unchanged; canonical scoreboard remains sha256 `bfb0e620...`, accuracy
`d49858f8...`, differential `0b7d0c12...`, baseline `80be6206...`, and leak-audit
`3d247a7b...`, and no artifact refresh is required because those artifacts track
`bin/hyperfart` only. `STATE.md` re-measured read-only at 817 bytes sha256
`151b35c850e98be2cc3ff536bf97a491574b96a44d4a8855a5217b7c0eb1170c` records
merged PR #112 at merge commit `e4e44d8bbe294ab5ac8297d5cd6ae5a754560ad4`,
reviewed commit `4e7edc68befdefd543eaea9bbd0ef6fc85824cf8`, review message 1665,
`Decisions: None`, and `Open findings: None`; it was not edited. F10, F24, F25,
and F26 remain Open, F23 remains Closed, and F3 remains deferred.

Final acceptance on the final tree: `make clean && make build && make test`
exited 0 in 82.90 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact including `passed: leak
audit (11 hyperfart cases, 18 hyperfart-plot cases)`, `passed: install target
checks`, the runtime dependency marker, the Python import marker, and the plot
documentation summaries. Expected CI time change is about 0 s to slightly faster
because the plot binary is 12,288 bytes smaller; current CI is about 2m26s to
2m27s, far below the 1,800 s timeout and 1,440 s (80%) threshold.

## Phase 1 increment 8 record: debug invalid-input and lifecycle differential probes

This increment ran on branch `phase-1-increment-8-debug-lifecycle-probes` from
`main` at `218fe9e6865fe5ddb943b5047d6dd9a776b94643` (parent
`37927c6c9abb8a67518a64a74f15b61739cfe651`, merged PR #113). Changed files:
`test/differential_hyperfine.py`, `test/test_probe_definitions.py`,
`test/differential_divergence_classification.json`,
`bench/differential-linux-x86_64.json`, `docs/compatibility.md`,
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, `docs/FINDINGS.md`,
and `README.md`. `STATE.md`, all `src/**`, `bin/**`, `Makefile`, `.github/**`,
`doc/**`, `docs/usage.md`, `test/verify_documentation.py`, all other 28
`bench/*.json` files, and `bench/bench_common.py` are unchanged. No
`bin/hyperfart` behavior changed. Backlog item 15 remains deferred, and no
local branch was deleted.

Probe audit and additions: existing probes covered valid debug benchmark
commands and auto run-count behavior, normal lifecycle order, lifecycle
failures, ignore-failure, and prepare/conclude warmup counting, but not invalid
debug input, valid debug lifecycle commands, or lifecycle signal failures.
Fourteen probes were added. Nine invalid debug probes (`debug_invalid_command`,
`debug_invalid_sleep_parse`, `debug_invalid_sleep_empty`,
`debug_invalid_shell_overhead`, `debug_invalid_shell_overhead_parse`,
`debug_invalid_setup_command`, `debug_invalid_prepare_command`,
`debug_invalid_conclude_command`, `debug_invalid_cleanup_command`) diverge on
exit status and stderr: the reference exits 101 with a Rust panic in
`MockExecutor::extract_time` at `src/benchmark/executor.rs:341:9` or `:347:18`,
and hyperfart exits 1 with `Error: Invalid --debug-mode ...`; all nine use
`normalize_numbers=False`. `debug_valid_lifecycle_export` exits 0 in both tools
and diverges only on JSON metadata identity in `out.json`.
`life_failure_setup_signal`, `life_failure_prepare_signal`, and
`life_failure_conclude_signal` match on exit status, stdout, stderr, and
effects; `life_failure_cleanup_signal` prints the report before failing and
diverges only on the retained `Outliers:` and `95% CI` stdout lines. Both full
runs recorded 333 probes (236 match, 94 diverge, 3 unavailable, 0
nondeterministic), with the new `debug` area at 10 diverge and `lifecycle` at
16 match and 3 diverge.

Normalization and classification: `test/differential_hyperfine.py` adds a
targeted panic thread-id normalization
`r"(thread '[^'\n]+') \(\d+\)( panicked)"` to `r"\1 (<tid>)\2"` in
`normalize_text` before the `normalize_numbers` early return, preserving
`thread 'main'`, `panicked at`, the source location, assertion or unwrap
message, and the backtrace note. Its self-check proves two numeric thread ids
normalize to the same text, the location and message remain intact, and text
without a numeric thread id is unchanged; `main` calls it and
`test/test_probe_definitions.py` calls it and checks the new probe definitions.
`test/differential_divergence_classification.json` adds class
`invalid_debug_input` with marker `**Invalid debug input diagnostic.**` and has
five classes with 111 assignments over 94 unique diverging probes:
`program_identity` 37, `json_metadata_identity` 25, `retained_console_lines`
39, `decimal_parameter_scan` 1, and `invalid_debug_input` 9.
`debug_valid_lifecycle_export` maps to `json_metadata_identity` and
`life_failure_cleanup_signal` maps to `retained_console_lines`.

Refresh and fail-on-old-state: the two manual full runs exited 0 in 66.84 s and
66.72 s to 964,457 bytes sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8` and 966,266
bytes sha256 `862928f5fc0f585abf3ee997120166807973ac7a8aba474f30bbf4ef87c10f14`;
both recorded identical per-probe statuses, `repeat_consistent`, and focused
fields, and run 1 was copied to `bench/differential-linux-x86_64.json`. With
the pre-increment 319-probe report restored temporarily from `HEAD`,
`python3 test/verify_documentation.py ./bin/hyperfart` exited 1 in 0.070 s with
11 `FAIL:` lines naming each new classified probe absent from the report; the
new report was restored. The classification file is 12,067 bytes sha256
`3f38d523d6a041f83b0aaba6993c42592798a46c5705a288b4cf520c3f6e8d84`,
`test/differential_hyperfine.py` is 141,786 bytes sha256
`6c16d6f357481b408570f67b7a2c0038757938e3360d0b4fa6ef248a6e2d9c33`, and
`test/test_probe_definitions.py` is 7,641 bytes sha256
`4cba1700f40e30a7ee4c4b8ae783fb13d8dfff5f7daecfa9de43494343ea1452`.

Gates and artifacts: `make clean && make build` exited 0 in 6.052 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and unchanged `bin/hyperfart`
398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`;
`python3 test/test_probe_definitions.py` exited 0 in 0.049 s;
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.066 s with
`7 files, 200 links, 176 anchors`, 27 help options/30 documented/3 exceptions,
27 long options/17 short options/8 man sections/3 completions, plot 30 long
options/1 short option/8 man sections/3 completions, `333 probes (236 match, 94
diverge, 3 unavailable, 0 nondeterministic)`, and `94 diverging probes, 5
exception classes`; `sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot`
exited 0 in 9.590 s with `passed: leak audit (11 hyperfart cases, 18
hyperfart-plot cases)`; `git diff --check` exited 0. Canonical scoreboard
remains sha256 `bfb0e620...`, accuracy `d49858f8...`, baseline `80be6206...`,
leak-audit `3d247a7b...`, and `bench/bench_common.py` sha256 `f6a9dd39...`; all
other 28 `bench/*.json` files are unchanged.

`STATE.md` observation: re-measured read-only at 919 bytes, sha256
`d29e2458673ca94264b8c0d5d407babea4c6035f5e2ef4ed5d90bb4fee73948e`. It records
merged PR #113 at merge commit `37927c6c9abb8a67518a64a74f15b61739cfe651`,
reviewed commit `37d4e345fab4f49b81cf1f6f3ee3ac2b5ae178e9`, review message 1677,
`Decisions: None`, and `Open findings: None`; it was not edited. F10, F24, F25,
and F26 remain Open, F23 remains Closed, and F3 remains deferred.

Final acceptance on the final tree: `make clean && make build && make test`
exited 0 in 82.99 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact. Expected CI time
change is about 0–1 s; current CI is about 2m08s–2m27s, below the 1,800 s
timeout and 1,440 s (80%) threshold.

## Phase 1 increment 9 record: hyperfart-plot adversarial JSON reader and CLI tests

This increment ran on branch `phase-1-increment-9-plot-adversarial-tests` from
`main` at `a200268f1e5e37d2324253f8c64d1c3aad104e2d` (parent
`a9feb25a7fc81436053de8116890cf939de412ae`, merged PR #114). Changed files:
`test/test_plot.f90`, `test/test_hyperfart_plot.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. `STATE.md`,
`docs/usage.md`, all `src/**`, `bin/**`, `Makefile`, `.github/**`, `doc/**`,
`docs/compatibility.md`, `test/verify_documentation.py`, all 29 `bench/*.json`
files, and `bench/bench_common.py` are unchanged. No production source or
binary changed. Workspace branch cleanup deleted the stale merged local branch
`phase-1-increment-4-divergence-classification-gate` with `git branch -d`
after creating the increment branch; remote refs and `main` were unchanged.

Gap audit and added tests: existing `test_json_rejections`,
`test_json_parameters`, and `test/test_hyperfart_plot.py` coverage already
covered empty and truncated documents, trailing data, leading zeros, invalid
escapes, unpaired surrogates, schema, metadata, results, measurements, and
metric errors, parameter validation, malformed JSON files, missing paths,
options, conflicts, unwritable directories, and exit statuses 0/1/2 across
chart, comparison, parametrized, HTML, summary JSON, and multi-metric paths.
`test/test_plot.f90` adds 265 lines with the dedicated `test_json_adversarial`
call and helpers covering depth 64/65 for arrays, objects, and mixed nesting;
control bytes 0x00 through 0x1F and DEL; structural syntax, surrogate, and
literal failures; empty, whitespace-only, top-level primitive, BOM, and
trailing second-value documents; exact decoded all-escape and raw UTF-8 and
invalid-byte values; numeric token boundaries; schema numeric variants, null
required fields, and unknown empty values. `test/test_hyperfart_plot.py` adds
373 lines with one bounded adversarial group of 44 subprocess invocations near
the existing file and JSON error section covering malformed files, depth 64/65,
exact terminal and summary JSON bytes for escaped/raw/invalid-byte commands,
15 exit-1 schema, numeric, null, and empty-array cases, directory input,
empty input path, output-directory failures for `--svg`/`--html`/
`--summary-json`, non-root guarded mode-000 input and read-only output targets,
and 7 exit-2 unknown short and boolean-equals option forms. Failure cases
assert return code, empty stdout, exact `Error:` or lowercase `error:` prefix,
lowercase usage line on exit 2, expected diagnostic substring, and absence of
requested output files. No defect was found; tests pin documented reader and
CLI behavior only.

Gates and artifacts: `make clean && make build` exited 0 in 6.306 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and unchanged `bin/hyperfart`
398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`.
`make bin/test_plot && ./bin/test_plot` exited 0 in 4.479 s with 1,893 `ok:`
lines plus the `passed:` line (1,894 total output lines), 0 `FAIL:` lines, and
`passed: plot json, statistics, welch, and render tests`. `python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` exited 0 in
0.648 s with `ok: adversarial JSON reader cases`, `ok: adversarial CLI
filesystem and option errors`, and `passed: hyperfart-plot cli tests`.
`sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot` exited 0 in
9.221 s with `passed: leak audit (11 hyperfart cases, 18 hyperfart-plot
cases)`. `python3 test/test_runtime_dependencies.py ./bin/hyperfart
./bin/hyperfart-plot` exited 0 in 0.024 s with the unchanged six-dependency
list. `python3 test/test_python_imports.py bench` exited 0 in 0.080 s with
`passed: python standard-library import gate (8 files, 124 imports: 117
stdlib, 7 local)`. `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.050 s
with `passed: install target checks` and skipped fish syntax. `python3
test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.068 s
with `7 files, 200 links, 176 anchors`, 27 help options, 30 documented options, 3 documented
exceptions, 27 long options, 17 short options, 8 man sections, 3 completions,
plot 30 long options, 1 short option, 8 man sections, 3 completions, `333
probes (236 match, 94 diverge, 3 unavailable, 0 nondeterministic)`, and `94
diverging probes, 5 exception classes`. `git diff --check` exited 0. All 29
`bench/*.json` files and `bench/bench_common.py` (sha256
`f6a9dd39dfacb2ea1123668992ce7c239a6b7d4dae9bfb92061cd74f805a92bb`) are
unchanged; canonical scoreboard remains `bfb0e620...` (2,962,565 bytes),
accuracy `d49858f8...` (856,927 bytes), differential `6aa3c7e4...` (964,457
bytes), baseline `80be6206...` (173,644 bytes), and leak-audit `3d247a7b...`;
no artifact refresh is required because those artifacts track `bin/hyperfart`
only.

Documentation and ledger: `docs/FINDINGS.md` updates F10 and both current-state
`STATE.md` observations to 1021 bytes sha256
`58d20b18e60cc41eabfc1d958244eb7d456cf9009896955157e25cc37a2e8661` with the
PR #114 row (merge `a9feb25a7fc81436053de8116890cf939de412ae`, reviewed
`29fb4d30ad96cde7d4d1807f8c5807cdc2497206`, review message 1689), keeping F10,
F24, F25, and F26 Open, F23 Closed, and F3 deferred. This plan updates the live
`STATE.md` observation to the same bytes, hash, and PR #114 row and appends
this record; `docs/measurement.md` appends the matching record; `docs/usage.md`
is unchanged because no new contract was invented. `STATE.md` observation:
re-measured read-only at 1021 bytes sha256
`58d20b18e60cc41eabfc1d958244eb7d456cf9009896955157e25cc37a2e8661`; it records
merged PR #107 through PR #114, including merged PR #114 at merge commit
`a9feb25a7fc81436053de8116890cf939de412ae`, reviewed commit
`29fb4d30ad96cde7d4d1807f8c5807cdc2497206`, review message 1689,
`Decisions: None`, and `Open findings: None`; it was not edited. F10, F24, F25,
and F26 remain Open, F23 remains Closed, and F3 remains deferred.

Final acceptance on the final tree: `make clean && make build && make test`
exited 0 in 83.341 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
plot json, statistics, welch, and render tests`, `ok: adversarial JSON reader
cases`, `ok: adversarial CLI filesystem and option errors`, `passed:
hyperfart-plot cli tests`, `passed: leak audit (11 hyperfart cases, 18
hyperfart-plot cases)`, `passed: install target checks`, the runtime dependency
and Python import markers, and the documentation summaries. Expected CI time
change is about 0–2 s from the added Fortran and Python assertions; current CI
is about 2m14s–2m16s, far below the 1,800 s timeout and 1,440 s (80%) threshold.

## Phase 1 increment 10 record: export escaping and round-trip tests for special characters

This increment ran on branch `phase-1-increment-10-export-special-char-tests` from
`main` at `71bb740a2c47082c1b2f7d6aad5b945a3ede50f7` (parent
`f590d595ac3bea2300404213771f749ab2459ec5`, merged PR #115). Changed files:
`test/test_export.f90`, `test/test_export_roundtrip.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. `STATE.md`,
`docs/output.md`, `docs/usage.md`, `docs/compatibility.md`, all `src/**`,
`bin/**`, `Makefile`, `.github/**`, `doc/**`,
`test/verify_documentation.py`, all 29 `bench/*.json` files, and
`bench/bench_common.py` are unchanged. No production source or binary changed.
The remaining local increment branches were left untouched; no remote refs
changed.

Gap audit and added tests: `test/test_export.f90` adds the
`test_special_character_exports` call and fixture with 10 new `ok:` assertions
covering raw BMP and astral Unicode, quotes, commas, backslashes, pipes,
single and double backtick runs, `=`, LF, CR, tab, `0x01`, `0x1F`, and DEL in
result names, command text, parameters, and environment entries across exact
JSON escaping, JSON name omission, sorted JSON parameters and environment, exact
CSV quoting and bare-field bytes, and exact Markdown, AsciiDoc, and org-mode
rows with `\|` escaping and delimiter and wrapper rules. `test/test_export_roundtrip.py`
adds 210 lines and three CLI invocations: a special-name debug invocation
without LF or CR parsed as JSON with `json.loads`, CSV with `newline=""`, and
exact Markdown, AsciiDoc, and org-mode bytes; a newline-name debug invocation
with LF and CR checking exact JSON, raw CSV bytes with `newline=""`, and exact
escaped markup substrings without a row parser; and a real-mode invocation of
`true 'a"b,c\d|e`f=g' café 😀` checking exit 0, exact JSON `command`, exact CSV
command and quoting, and exact markup command-cell lines with timing-dependent
numeric cells and unit headers ignored. The numeric groups and marker remain
unchanged, and the added marker is `ok: export special-character round-trip
checks: JSON, CSV, Markdown, AsciiDoc, org-mode; 3 invocations; special-name
debug, newline-name debug, and real command escaping`. No defect was found;
tests pin existing `src/export.f90` behavior and documented rules only.

Gates and artifacts: `make clean && make build` exited 0 in 6.045 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and unchanged `bin/hyperfart`
398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`.
`make bin/test_export && ./bin/test_export` exited 0 in 4.158 s with 435 `ok:`
lines plus the `passed: export formatting` line (436 total output lines), 10
new `ok:` lines, and 0 `FAIL:` lines. `python3 test/test_export_roundtrip.py
./bin/hyperfart` exited 0 in 0.032 s with both markers. `sh
test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 8.772 s
with `passed: leak audit (11 hyperfart cases, 18 hyperfart-plot cases)`.
`python3 test/test_runtime_dependencies.py ./bin/hyperfart
./bin/hyperfart-plot` exited 0 in 0.023 s with the unchanged six-dependency
list. `python3 test/test_python_imports.py bench` exited 0 in 0.074 s with
`passed: python standard-library import gate (8 files, 124 imports: 117
stdlib, 7 local)`. `sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.052 s
with `passed: install target checks` and skipped fish syntax. `git diff --check`
exited 0 in 0.003 s. `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in
0.072 s with `7 files, 200 links, 176 anchors`, 27 help options, 30 documented
options, 3 documented exceptions, 27 long options, 17 short options, 8 man
sections, 3 completions, plot 30 long options, 1 short option, 8 man sections,
3 completions, `333 probes (236 match, 94 diverge, 3 unavailable, 0
nondeterministic)`, and `94 diverging probes, 5 exception classes`. All 29 `bench/*.json` files and `bench/bench_common.py`
(sha256 `f6a9dd39dfacb2ea1123668992ce7c239a6b7d4dae9bfb92061cd74f805a92bb`) are
unchanged; canonical scoreboard remains `bfb0e620...` (2,962,565 bytes),
accuracy `d49858f8...` (856,927 bytes), differential `6aa3c7e4...` (964,457
bytes), baseline `80be6206...` (173,644 bytes), and leak-audit `3d247a7b...`;
no artifact refresh is required because those artifacts track `bin/hyperfart`
only.

Documentation and ledger: `docs/FINDINGS.md` updates F10 and both current-state
`STATE.md` observations to 1123 bytes sha256
`6414cba79f57e588b781d5b98aaa01adeb3442ee0100240f5cb446685f24cdba` with the
PR #115 row (merge `f590d595ac3bea2300404213771f749ab2459ec5`, reviewed
`aa0d24e7d3e5d83b36ad9800eee6114878926a8a`, review message 1713), keeping F10,
F24, F25, and F26 Open, F23 Closed, and F3 deferred. This plan updates the live
`STATE.md` observation to the same bytes, hash, and PR #115 row and appends this
record; `docs/measurement.md` appends the matching record; `docs/output.md` is
unchanged because the added tests pin existing documented escaping and quoting
rules. `STATE.md` observation: re-measured read-only at 1123 bytes sha256
`6414cba79f57e588b781d5b98aaa01adeb3442ee0100240f5cb446685f24cdba`; it records
merged PR #107 through PR #115, including merged PR #115 at merge commit
`f590d595ac3bea2300404213771f749ab2459ec5`, reviewed commit
`aa0d24e7d3e5d83b36ad9800eee6114878926a8a`, review message 1713,
`Decisions: None`, and `Open findings: None`; it was not edited. F10, F24, F25,
and F26 remain Open, F23 remains Closed, and F3 remains deferred.

Final acceptance on the final tree: `make clean && make build && make test`
exited 0 in 81.161 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including `passed:
export formatting`, the unchanged numeric round-trip marker and the new
special-character round-trip marker, `passed: leak audit (11 hyperfart cases,
18 hyperfart-plot cases)`, `passed: install target checks`, the runtime
dependency and Python import markers, the documentation summaries, and `ok:
automatic-unit report probes use stable sleep workloads`. Expected CI time
change is about 0–1 s from the added Fortran assertions and three added Python
invocations; current CI is about 2m14s–2m25s, far below the 1,800 s timeout and
1,440 s (80%) threshold.

## Phase 1 increment 11 record: signal-handling and exit-code coverage audit

This increment ran on branch `phase-1-increment-11-signal-exit-code-audit`
from `main` at `9e63f8d4eced2f6d087cc2d2f310250bb758330f` (parent
`eff1b4d304e14ec176065bb4e733dfa4b75727fc`, merged PR #116). Changed files:
`test/test_signals_exit_codes.py` (new), `Makefile` (one line in the `test:`
target), `docs/FINDINGS.md`, `docs/measurement.md`, and
`docs/hyperfine-parity-plan.md`. `STATE.md`, `src/**`, `bin/**`,
`bench/**`, `docs/output.md`, `docs/usage.md`, `docs/compatibility.md`,
`doc/**`, existing test files, `test/verify_documentation.py`,
`test/leak_audit.sh`, `test/test_probe_definitions.py`, and `.github/**` are
unchanged. No production source or binary changed, and the other local merged
increment branches were left untouched.

Coverage audit: `hyperfart` exit 0, exit 2 (unknown option, missing option
value, `--runs 0`, no command, and option-specific parse, syntax,
repeated-option, and conflict errors), and exit 1 (runtime, guard, export,
lifecycle, and later-command failures) cases are already covered by
`test/cli_tests.sh`, `test/test_streams.py`, `test/test_iteration.py`,
`test/test_export_roundtrip.py`, `test/leak_audit.sh`, and the differential
probes. Child-signal mapping is covered by `test/test_posix.f90`
(`decode_wait_status` for exit 5, signal 9 to `137` with and without the
core-dump bit, signal 15 to `143`, and status 127; spawn integration for
`sh -c 'kill -TERM $$'` giving status 1 and exit code 143), `test/cli_tests.sh`
lines 1780–1810 and 3523–3564 (`-i` with JSON `exit_code` 143,
`--ignore-failure=137` accepting SIGKILL, and unaccepted SIGTERM exiting 1), and
the differential `fail_signal_*`, `fail_ignored_*`, and `life_failure_*_signal`
probes. `hyperfart-plot` exit 0, exit 1 (input, schema, JSON, metric,
comparison, parametrized, and output open failures), and exit 2 cases are
covered by `test/test_hyperfart_plot.py` (including the adversarial groups and
`--summary-json` validation and write failure cases) and `test/leak_audit.sh`;
`test/test_plot.f90` checks parser validation paths. Existing markers include
`passed: hyperfart-plot cli tests`, `ok: SVG write and input errors exit 1
without partial output`, `ok: HTML write and input errors exit 1 without
partial output`, `ok: file, JSON, schema, metric, and value errors exit 1`,
`ok: adversarial JSON reader cases`, and `ok: adversarial CLI filesystem and
option errors`. These paths already have coverage, so no tests were added for
them.

New bounded tests: `test/test_signals_exit_codes.py` takes the two binary paths,
uses only the Python standard library, a 10.0 s per-invocation timeout, a 0.3 s
pre-signal wait, a `tempfile.TemporaryDirectory`, and `finally` cleanup with
`kill` on timeout. Signal cases start the process with `start_new_session=True`,
send the signal to the tool PID, verify the return code, and kill the remaining
process group with `os.killpg(process.pid, signal.SIGKILL)` with
`ProcessLookupError` handling after verification and in `finally`. It covers 8
cases in 2 groups. Own-process signal cases send
SIGTERM and SIGINT after asserting the process is still running to
`hyperfart --runs 1 --warmup 0 --style none 'sleep 2'` and to
`hyperfart-plot <fifo>` blocked opening an `os.mkfifo` path; measured return
codes are `-15` and `-2` with empty stdout and stderr. SIGPIPE cases close the
read end of an `os.pipe()` before spawn with `restore_signals=True` for
`hyperfart --version`, `hyperfart --runs 1 --warmup 0 true` (default style),
`hyperfart-plot --version`, and `hyperfart-plot <minimal schema-2 JSON
fixture>`; measured return codes are `-13` with empty stderr. The markers are
`ok: own-process SIGTERM and SIGINT terminate hyperfart and hyperfart-plot by
signal`, `ok: closed stdout pipe terminates hyperfart and hyperfart-plot with
SIGPIPE`, and `passed: signal and exit-code checks (8 cases: 4 own-process
signals, 4 closed-pipe SIGPIPE)`. `python3 test/test_signals_exit_codes.py
./bin/hyperfart ./bin/hyperfart-plot` exited 0 in 1.22 s; immediately after
exit, `pgrep -af '^sleep 2$'` printed no match,
`ps -eo pid,ppid,pgid,stat,comm,args` filtered for `sleep 2` printed no row,
and `/tmp/hyperfart-signals-*` had no leftover directory. `Makefile` adds the
one line `python3 test/test_signals_exit_codes.py ./$(BIN_DIR)/hyperfart
./$(BIN_DIR)/hyperfart-plot` to `test:`; no build-rule or compile-flag change.

F27 evidence: `docs/usage.md` lines 1094 and 1295 and `doc/hyperfart-plot.1`
lines 264, 296, 305, and 336 document exit 1 with an `Error:` diagnostic and no
stdout summary for SVG, HTML, and summary JSON open, write, or close failures.
Measured on the current `bin/hyperfart-plot` with the schema-2 input fixture at
`/tmp/hf-plot-input2.json`, `--svg /dev/full`, `--html /dev/full`, and
`--summary-json /dev/full` each exited 0 with empty stderr and printed the
327-byte stdout summary; `/dev/full` is character device `crw-rw-rw- 1,7`. A
minimal Fortran stream reproducer under GNU Fortran 15.2.1 reports `ios=0` at
open, write, and close; the full source and measured output are in the Phase 1
increment 11 record in `docs/measurement.md`. This contradicts the documented
exit 1 contract; F27 is recorded Open with owner `implementation`, trigger, and
closure criterion in `docs/FINDINGS.md`, and no failing `/dev/full` test or
source change was added. Related observation: `hyperfart --runs 1 --warmup 0
true` with stdout redirected to `/dev/full` exits 0 with empty stderr; the docs
do not promise a nonzero exit for console stdout write failure, so it is
recorded only.

Gates: `make clean && make build` exited 0 in 6.02 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and unchanged `bin/hyperfart` 398,416 bytes
sha256 `395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`.
`make clean && make build && make test` exited 0 in 82.03 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:|FAIL:` and all markers intact,
including `passed: leak audit (11 hyperfart cases, 18 hyperfart-plot cases)`,
`passed: install target checks`, `passed: runtime dependency gate (2 binaries,
25 product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (21 files, 225 imports: 218 stdlib, 7 local)`,
`ok: markdown links and anchors: 7 files, 200 links, 176 anchors`, `ok: plot
man page and completions match --help: 30 long options, 1 short option, 8 man
sections, 3 completions`, `ok: differential report consistency: 333 probes (236
match, 94 diverge, 3 unavailable, 0 nondeterministic)`, and `ok: differential
divergence classification: 94 diverging probes, 5 exception classes`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 with those
counts, and `git diff --check` exited 0. Artifact no-refresh determination: no
source or binary changed, so no scoreboard, accuracy, or differential refresh
is required; all 29 `bench/*.json` files and `bench/bench_common.py` (sha256
`f6a9dd39dfacb2ea1123668992ce7c239a6b7d4dae9bfb92061cd74f805a92bb`) are
unchanged; canonical scoreboard remains `bfb0e620...` (2,962,565 bytes),
accuracy `d49858f8...` (856,927 bytes), differential `6aa3c7e4...` (964,457
bytes), and baseline `80be6206...` (173,644 bytes).

Documentation and ledger: `docs/FINDINGS.md` updates F10 and both current-state
`STATE.md` observations to 1225 bytes sha256
`2d619e518ac152895203f6469f919df591258ee313408812037e46adde3f4e38` with the
PR #116 row (merge `eff1b4d304e14ec176065bb4e733dfa4b75727fc`, reviewed
`5f96ea25fba3c8a7a2c566c7aca43b17c0c3cd61`, review message 1733), keeps F10,
F24, F25, and F26 Open, adds F27 Open with owner `implementation`, keeps F23
Closed, and keeps F3 deferred. This plan updates the live `STATE.md`
observation to the same bytes, hash, and PR #116 row, updates the live open
findings list to F10, F24, F25, F26, and F27, and appends this record;
`docs/measurement.md` appends the matching record; `STATE.md` is not edited.
Historical increment records, including the increment 10 record, were not
rewritten. `STATE.md` observation: re-measured read-only at 1225 bytes sha256
`2d619e518ac152895203f6469f919df591258ee313408812037e46adde3f4e38`; it records
merged PR #107 through PR #116, including merged PR #116 at merge commit
`eff1b4d304e14ec176065bb4e733dfa4b75727fc`, reviewed commit
`5f96ea25fba3c8a7a2c566c7aca43b17c0c3cd61`, review message 1733,
`Decisions: None`, and `Open findings: None`; it was not edited.

Final acceptance on the final tree: `make clean && make build && make test`
exited 0 in 82.03 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and all markers intact, including the two new
signal markers, `passed: leak audit (11 hyperfart cases, 18 hyperfart-plot
cases)`, `passed: install target checks`, the runtime dependency and Python
import markers, the documentation summaries, and `ok: automatic-unit report
probes use stable sleep workloads`. Immediately after the final test run,
`pgrep -af '^sleep 2$'` printed no match, `ps -eo pid,ppid,pgid,stat,comm,args`
filtered for `sleep 2` printed no row, and `/tmp/hyperfart-signals-*` had no
leftover directory. Expected CI time change is about +1–3 s
from the new bounded test script, well below the 1,800 s timeout and 1,440 s
(80%) threshold; current CI is about 2m14s–2m25s.

## Phase 1 increment 12 record: historical documentation archive policy

This increment applies an in-place archive policy to historical documentation
and adds a documentation gate check for the notices. No production source,
binary, build rule, or benchmark artifact changed. Branch
`phase-1-increment-12-historical-doc-archive` starts from `main` at
`77b9247e863938296765dadd825035cbf7acafea` (parent
`a7442688ad264ad90e09a313b87c6f47fc5a9e6c`, merged PR #117). Changed files:
`docs/measurement.md`, `docs/hyperfine-parity-plan.md`, `docs/FINDINGS.md`, 13
`bench/*.md` files (`audit-15.md`, `audit-16.md`, `metrics-17.md`,
`scoreboard-1.md` through `scoreboard-9.md`, and `validation-18.md`), and
`test/verify_documentation.py`.

Archive policy: historical records in both documents are retained in place as
archives; measurements, commands, artifact hashes, tables, headings, and
anchors are preserved. Role names, charter references, merge and review
identifiers, and CI run details inside archived records are historical
provenance, not current project state or instructions. Current behavior is
defined by the repository code, Makefile, workflow, and user-facing
documentation. Each document carries a bold `Archive policy` notice after
its H1 title with its live-section list. In `docs/measurement.md`, live
sections are `Timing`, `Shell calibration`, `Resource usage`, `Statistics`,
`Current-tree measurement record`, `Permission-denied hardware-counter probe`,
the current-tree summary in `Accuracy suite`, and `Leak and descriptor audit`,
while the `Historical ...` sections and every section from `Performance
profiling` onward are archived. In `docs/hyperfine-parity-plan.md`, live
sections are `Target and baseline` through `CI verification and refresh
policy` plus `Current findings and pending ledger entries`, while `Code
overhaul` through `Tracked findings outside this increment`, the increment
records between them, and all increment records after `Current findings and
pending ledger entries` are archived. Notices use inline code only, with no
markdown links and no new headings.

Boundary labels: `docs/measurement.md` inserts the archived-records begin
blockquote label immediately before `## Performance
profiling`; `docs/hyperfine-parity-plan.md` inserts that begin label before
`## Code overhaul`, the archived-records end blockquote label before
`## Current findings and pending ledger entries`, and the archived-records
resume blockquote label before `## Increment record: increment 1 phase 1
Linux-first scope and CI policy`. Each of the 13 `bench/*.md` files inserts
`> Historical measurement record (archived). Retained for original
measurements, commands, and artifact hashes; not current project state.
Current-state measurements are in docs/measurement.md and the current bench
artifacts.` immediately after its H1 title. No historical measurement text,
command, table, artifact hash, heading, or `<a id>` anchor was edited, moved,
or deleted.

Anchor stability: anchor sets were recorded before editing with
`verify_documentation.markdown_anchors()`: `docs/measurement.md` 205 anchors,
`docs/hyperfine-parity-plan.md` 163 anchors, and `docs/FINDINGS.md` 3 anchors.
After editing, all 205, 163, and 3 pre-existing anchors remain present with
none removed or renamed. The new increment 12 H2 heading adds one heading
anchor to each of `docs/measurement.md` and `docs/hyperfine-parity-plan.md`,
giving 206 and 164 anchors, with no anchor removed. `python3
test/verify_documentation.py ./bin/hyperfart` reports `ok: markdown links and
anchors: 7 files, 200 links, 176 anchors`, unchanged from the pre-change
summary.

Gate extension: `test/verify_documentation.py` adds the standard-library
`check_archive_notices()` check. It requires the exact archive policy marker
in `docs/measurement.md` and `docs/hyperfine-parity-plan.md`, appearing once
and before the first `## ` heading; requires the archived-records begin label
in both documents and the archived-records end and resume labels in
`docs/hyperfine-parity-plan.md`, each appearing once; and requires the exact
archive banner marker in every `bench/*.md` file, failing when a file lacks
it or when no files exist. The check counts
the actual `bench/*.md` files and prints `ok: historical archive notices: 2
docs, 13 bench records`. Existing link, option, man-page, completion,
differential, and classification checks and their output lines are unchanged.

Live documentation pointers: `docs/FINDINGS.md` updates the live F10 row, the
live current-state update paragraph, and the live F10 deferred paragraph to
the re-measured `STATE.md` 1327 bytes sha256
`e91647e0b87ec6dd9169bea8d61fe4345803e69ccf96375350fbe3bc29f366f6`, adding
the PR #117 row (merge commit
`a7442688ad264ad90e09a313b87c6f47fc5a9e6c`, reviewed commit
`f5e58bb9aa6182092ccfaa5cc7197abb9730fd39`, review message 1751); F10, F24,
F25, F26, and F27 remain Open, F23 remains Closed, and F3 remains deferred.
`docs/hyperfine-parity-plan.md` updates only its live `STATE.md` observation
to the same bytes, hash, and PR #117 row and keeps the live open-findings list
unchanged. Historical increment records, including those citing older
`STATE.md` values, were not rewritten. `STATE.md` was not edited and remains
1327 bytes sha256
`e91647e0b87ec6dd9169bea8d61fe4345803e69ccf96375350fbe3bc29f366f6`.

Gates and artifacts: `make clean && make build` exited 0 in 6.04 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and produced unchanged
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`.
`make test` exited 0 in 74.84 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:|FAIL:` and markers including `passed: leak
audit (11 hyperfart cases, 18 hyperfart-plot cases)`, `passed: install target
checks`, `passed: signal and exit-code checks (8 cases: 4 own-process signals,
4 closed-pipe SIGPIPE)`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed:
python standard-library import gate (21 files, 225 imports: 218 stdlib, 7
local)`, the documentation summaries including `ok: historical archive
notices: 2 docs, 13 bench records`, and `ok: automatic-unit report probes use
stable sleep workloads`. `python3 test/test_probe_definitions.py` exited 0
with that last line. `git diff --check` exited 0. Artifact no-refresh
determination: no source, binary, Makefile, or workflow changed, so no
scoreboard, accuracy, or differential refresh is required; `git diff
--numstat` shows 0 deletions in `docs/measurement.md` and every `bench/*.md`
(banner insertions only), and only live pointer updates in `docs/FINDINGS.md`
and `docs/hyperfine-parity-plan.md`. All 29 `bench/*.json` files and
`bench/bench_common.py` (sha256
`f6a9dd39dfacb2ea1123668992ce7c239a6b7d4dae9bfb92061cd74f805a92bb`) are
unchanged. Canonical scoreboard remains 2,962,565 bytes sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`, accuracy
856,927 bytes sha256
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`,
differential 964,457 bytes sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8`, and
baseline 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`.

Final acceptance on the final tree: `make clean && make build && make test`
exited 0 in 82.54 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:|FAIL:` and the markers above intact.
Expected CI time change is about 0–1 s from the added in-process documentation
check; current CI is about 2m14s–2m44s, below the 1,800 s timeout and 1,440 s
(80%) threshold.

## Phase 1 increment 13 record: help, man page, completion, and usage consistency

This change audits help text, man pages, shell completions, and
`docs/usage.md` for wording and option consistency across `hyperfart` and
`hyperfart-plot` and extends `test/verify_documentation.py`. Branch
`phase-1-increment-13-doc-wording-consistency` starts from `main` at
`53f52bc9ab2174c20f4b63351b9b6045d83e1b69` (parent
`b8c21b606dde18bf77868f1f86343bdfcd7d1c56`, merged PR #118). Changed files:
`docs/usage.md`, `doc/hyperfart-plot.1`,
`doc/completions/hyperfart.zsh`, `doc/completions/hyperfart.fish`,
`doc/completions/hyperfart-plot.zsh`,
`doc/completions/hyperfart-plot.fish`,
`test/verify_documentation.py`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No source,
binary, build rule, workflow, other test, or benchmark artifact changed.

Gap audit and decisions: option existence is already consistent for the 30
plot long options and `-w`, the 27 main help options, 17 short options, `-S`,
`-N`, and the three documented-only exceptions (`--debug-mode`,
`--min-benchmarking-time`, and `--reference`); each appears in the
corresponding `--help`, man page, three completions, and `docs/usage.md`
option bullets, and hidden options stay absent from help, man pages, and
completions. Value suggestions and option forms for `--style`, `--shell`,
`--metrics`, `--ignore-failure`, `--time-unit`, and `--sort-by` agree between
help, man pages, usage, and completions; the plot usage synopsis already
equals the plot `--help` usage line; `doc/hyperfart.1`, `doc/hyperfart-plot.1`,
and `docs/usage.md` agree on exit status 0/1/2 scopes; and man page examples use
only current valid options. Decision: the main `--help` wording for `--style
none` ("disable all the output of the tool") mirrors the reference clap help
and is unchanged, while `docs/usage.md`, man pages, and completions carry the
precise behavior (warnings on stderr and stdout exports still emit). No
`src/**` help change is made because it would change binary hashes and reopen
validation, and `test/test_hyperfart_plot.py` pins the exact plot `--help`
synopsis.

Documentation fixes: `docs/usage.md` line 4 synopsis changes from
`hyperfart [OPTIONS] COMMAND...` to `hyperfart [OPTIONS] <command>...` matching
`hyperfart --help`, and the `### Exit status and deferred work` implemented
extensions list adds repeated `--metric` multi-metric selection in command-line
order and deterministic summary JSON export with `--summary-json FILE`; no links
or headings are added to the file. `doc/hyperfart-plot.1` SYNOPSIS changes from
`hyperfart-plot [OPTIONS] [--summary-json FILE] FILE...` to `hyperfart-plot
[OPTIONS] FILE...`, leaving option descriptions and the option set unchanged.
The zsh and fish completions receive identical descriptions for every shared
option with the documented defaults, ranges, and requirements; the bash
completions are unchanged because they carry no descriptions. The main changed
descriptions are `-w`/`--warmup` (`Perform NUM warmup runs (default: 0)`),
`-m`/`--min-runs` (`Perform at least NUM runs for each command (default: 10)`),
`-M`/`--max-runs` (`Perform at most NUM runs for each command (default: no
limit)`), `-r`/`--runs` (`Perform exactly NUM runs for each command`),
`-s`/`--setup` (`Execute CMD once per expanded benchmark before warmup and
prepare`), `-c`/`--cleanup` (`Execute CMD once per expanded benchmark after the
recorded runs`), `--style` (`Set the console output style (default: auto)`), and
`--shell` (`Set the shell for benchmarked commands (default: none)`).

Completion description table for `hyperfart` (identical in zsh and fish):

| Option | Description | Required tokens |
| --- | --- | --- |
| `-w`, `--warmup` | `Perform NUM warmup runs (default: 0)` | `default: 0` |
| `-m`, `--min-runs` | `Perform at least NUM runs for each command (default: 10)` | `default: 10` |
| `-M`, `--max-runs` | `Perform at most NUM runs for each command (default: no limit)` | `default: no limit` |
| `-r`, `--runs` | `Perform exactly NUM runs for each command` | none |
| `-s`, `--setup` | `Execute CMD once per expanded benchmark before warmup and prepare` | `once per expanded benchmark` |
| `-c`, `--cleanup` | `Execute CMD once per expanded benchmark after the recorded runs` | `once per expanded benchmark` |
| `--style` | `Set the console output style (default: auto)` | `default: auto` |
| `--shell` | `Set the shell for benchmarked commands (default: none)` | `default: none` |

Completion description table for `hyperfart-plot` (identical in zsh and fish):

| Option | Description | Required tokens |
| --- | --- | --- |
| `--metric` | `Select NAME from every measurement; repeat for multiple metrics in command-line order (default: primary_metric)` | `default: primary_metric` |
| `--reference-metrics` | `Use reference metric labels, units, and MiB scaling (10 metrics)` | `10 metrics` |
| `--time-unit` | `Convert time_* summary fields to seconds or milliseconds` | `time_*`, `seconds or milliseconds` |
| `--bins` | `Histogram bin count, 1..100 (default: 10)` | `1..100`, `default: 10` |
| `--min`, `--t-min` | `Histogram lower bound; bins span VALUE to data maximum (default: data minimum)` | `default: data minimum` |
| `--max`, `--t-max` | `Histogram upper bound; bins span data minimum to VALUE (default: data maximum)` | `default: data maximum` |
| `-w`, `--moving-average-width` | `Moving-average window width, 1..10000 (default: samples/5)` | `1..10000`, `default: samples/5` |
| `--sort-by` | `Sort whisker panels by median (requires --whisker)` | `requires --whisker` |
| `--log-x` | `Use a logarithmic parameter x axis (requires --parametrized)` | `requires --parametrized` |
| `--log-y`, `--log-time` | `Use a logarithmic metric y axis (requires --parametrized)` | `requires --parametrized` |
| `--title` | `Set the SVG and HTML chart title (requires --svg or --html)` | `requires --svg or --html` |
| `--summary-json` | `Write a deterministic summary JSON file to FILE` | `to FILE` |
| `--labels` | `Comma-separated histogram and whisker labels (one per result)` | `one per result` |
| `--benchmark-names` | `Comma-separated comparison file labels (one per file)` | `one per file` |
| `--titles` | `Comma-separated parametrized file titles (one per file)` | `one per file` |
| `--svg` | `Write a self-contained SVG chart to FILE` | `to FILE` |
| `--html` | `Write a self-contained HTML chart to FILE` | `to FILE` |
| `--help` | `Print this help and exit 0` | `exit 0` |
| `--version` | `Print hyperfart-plot 0.1.0 and exit 0` | `0.1.0`, `exit 0` |

Verifier extensions: `test/verify_documentation.py` keeps every existing summary
line and adds three standard-library checks. `check_plot_option_list()`
extracts the 30 long options and one short option from `hyperfart-plot --help`
and the option tokens from the `docs/usage.md` `## hyperfart-plot` option
bullets before the first `###` subheading, fails on either set difference, and
prints `ok: plot option list matches --help: 30 long options, 1 short option`.
`check_synopsis()` runs both binaries `--help`, takes the `Usage: ` line, and
requires the corresponding fenced `docs/usage.md` synopsis line to equal it with
`Usage: ` stripped; it also extracts each man page `.SH SYNOPSIS` section,
normalizes roff, requires `[OPTIONS]` plus the operand (`COMMAND...` main,
`FILE...` plot), and requires no `--long` option tokens in the SYNOPSIS, printing
`ok: synopsis matches --help and man SYNOPSIS: 2 binaries, 2 man pages`.
`check_completion_descriptions()` parses zsh `[...]` descriptions and fish `-d`
descriptions for both binaries, requires identical zsh and fish descriptions
for every shared option, requires the tokens in the tables above in both
completions, and prints `ok: completion descriptions match help defaults and
requirements: 2 binaries, 4 completions`.

Fail-on-old-state evidence: running the extended verifier against the pre-fix
docs and completions exited 1 with 70 failures. The two synopsis failures were
`FAIL: docs/usage.md hyperfart synopsis 'hyperfart [OPTIONS] COMMAND...' does not
match --help usage 'hyperfart [OPTIONS] <command>...'` and `FAIL:
doc/hyperfart-plot.1 SYNOPSIS enumerates option(s): --summary-json`. The other
68 failures were missing-token failures in the completion descriptions: 16 for
main (8 per zsh/fish file) and 52 for plot (26 per zsh/fish file).
`check_plot_option_list()` already reported `ok: plot option list matches
--help: 30 long options, 1 short option` on the old state because the plot
option bullets already matched plot help, and all existing summary lines were
unchanged. After the fixes the verifier exits 0 with the existing summary lines
and the three new `ok:` lines above.

Anchor and archive preservation: anchor sets recorded before the documentation
record edits were `docs/measurement.md` 206, `docs/hyperfine-parity-plan.md`
164, and `docs/FINDINGS.md` 3. After adding the increment 13 H2 heading, all
pre-existing anchors remain present with none removed or renamed, and the new
heading adds one anchor to each of `docs/measurement.md` and
`docs/hyperfine-parity-plan.md` (207 and 165), with `docs/FINDINGS.md` unchanged
at 3. `check_markdown_links()` still reports `7 files, 200 links, 176 anchors`,
and `check_archive_notices()` still reports `2 docs, 13 bench records`. The new
record has no markdown links and no new heading beyond its record heading.

Live documentation pointers: the re-measured `STATE.md` is 1,429 bytes sha256
`2964452a56b1ec22261427b4337321e073cc6b892bb03310ebd36a7d035f9bee` with the PR
#118 row (merge `b8c21b606dde18bf77868f1f86343bdfcd7d1c56`, reviewed
`0fc00241619df7029fe7b687db7b8923d980e6ce`, review message 1763), `Decisions:
None`, and `Open findings: None`. `docs/FINDINGS.md` updates its live F10 row,
live current-state update paragraph, and live F10 deferred paragraph to that
observation, and `docs/hyperfine-parity-plan.md` updates its live `STATE.md`
observation to the same bytes, hash, and PR #118 row. F10, F24, F25, F26, and
F27 remain Open, F23 remains Closed, and F3 remains deferred; no new finding is
added. Historical increment records citing older `STATE.md` values are not
rewritten, and `STATE.md` is not edited.

Gates and artifacts: `make clean && make build` exited 0 in 6.30 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:` and produced unchanged
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`.
`python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.08 s with
the existing summary lines unchanged and the three new `ok:` lines above.
`sh test/test_install.sh ./bin/hyperfart` exited 0 in 0.05 s with completion
byte and syntax checks passing (bash and zsh syntax passed; fish syntax skipped
because fish is not installed). `python3 test/test_python_imports.py` exited 0 in
0.20 s with `21 files, 225 imports` unchanged. `python3
test/test_probe_definitions.py` exited 0 in 0.05 s with `ok: automatic-unit
report probes use stable sleep workloads`. `python3 test/test_hyperfart_plot.py
./bin/hyperfart-plot` exited 0 in 0.61 s with the exact `--help` assertions
unchanged, and `git diff --check` exited 0. No source, binary, Makefile,
workflow, or other test changed, so no scoreboard, accuracy, or differential
refresh is required: all 29 `bench/*.json` files and `bench/bench_common.py`
remain unchanged, the canonical scoreboard remains 2,962,565 bytes sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`, accuracy
856,927 bytes sha256
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`,
differential 964,457 bytes sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8`, and
baseline 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`. The
binary hashes and `STATE.md` 1,429 bytes sha256
`2964452a56b1ec22261427b4337321e073cc6b892bb03310ebd36a7d035f9bee` are
unchanged.

Full test gate: `make clean && make build && make test` exited 0 in 83.37 s with
zero lines matching `Warning:|Error:|:[0-9]+:[0-9]+:|FAIL:` and markers
including `passed: leak audit (11 hyperfart cases, 18 hyperfart-plot cases)`,
`passed: install target checks`, `passed: signal and exit-code checks (8 cases:
4 own-process signals, 4 closed-pipe SIGPIPE)`, `passed: runtime dependency
gate (2 binaries, 25 product source files, dependencies: ld-linux-x86-64.so.2,
libc.so.6, libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`,
`passed: python standard-library import gate (21 files, 225 imports: 218
stdlib, 7 local)`, the documentation summaries including the three new `ok:`
lines and `ok: historical archive notices: 2 docs, 13 bench records`, and `ok:
automatic-unit report probes use stable sleep workloads`. The install check
reported `skip: fish completion syntax (fish not installed)` while the bash and
zsh completion syntax checks passed.

Expected CI time change is about 0–1 s from the added in-process documentation
checks; current CI is about 2m14s–2m44s, below the 1,800 s timeout and 1,440 s
(80%) threshold.

## Phase 1 increment 14 record: README measured-record wording and repeatability scope

This change refreshes the README measured-record wording for the current
12-workload scoreboard record and the historical repeatability scope, and
updates live documentation pointers to the current `STATE.md` ledger. Branch
`phase-1-increment-14-readme-measured-record` starts from `main` at
`da82dfc70512d4e457a74acf9c39f2e115cf94d6` (parent
`9f1a597565dd81fa4b76074782a598f1fbd8b989`, merged PR #119; `STATE.md` ledger
commit `da82dfc`). Changed files: `README.md`, `docs/FINDINGS.md`,
`docs/measurement.md`, and `docs/hyperfine-parity-plan.md`. No source, binary,
build rule, test, workflow, or benchmark artifact changed.

Audit result: the README measured record is already current on the main
12-workload record and repeatability scope. Verified values: `bin/hyperfart`
398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f`;
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`; whole
shipped set 705,448 bytes, 50.73% of the 1,390,536-byte reference; canonical
scoreboard `bench/scoreboard-linux-x86_64.json` 2,962,565 bytes sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a` with 12
workloads, `provenance.all_checks_passed: true`, and all 12 README table rows
matching the artifact candidate and reference parent-instruction and wall
means, SD, and percent deltas (parent instructions -2.92% on `debug_report` to
-82.09% on `shell_sleep005_r10`; wall -0.06% on `direct_sleep005_r10` to
-18.62% on `debug_report`); current accuracy `bench/accuracy-linux-x86_64.json`
856,927 bytes sha256
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac` with
provenance candidate `395e9f09...`, scoreboard `bfb0e620...`, clean worktree
HEAD `1eefe242...`, branch
`phase-1-increment-7-accuracy-clock-resolution-short-sleep`, and
`host_baseline_status.satisfies_phase_2_host_baseline_refresh: true`;
differential `bench/differential-linux-x86_64.json` 964,457 bytes sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8` with 333
probes (236 match, 94 diverge, 3 unavailable, 0 nondeterministic) and 5
exception classes; baseline `bench/baseline-phase-2-current-tree-linux-x86_64.json`
173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`; GNU time
peak-RSS means equal at 4,374,118.4 B on `direct_sleep005_r10` and 4,374,528.0
B on `full_report_two_commands_r10` and +2,457.6 B on `shell_sleep005_r10`;
export parent syscall counts 126 versus 120 on `export_json` and 125 versus 118
on `export_csv`, `export_markdown`, `export_asciidoc`, and `export_orgmode`.
Historical 11-workload canonical scoreboard `6a41187...` is 2,686,532 bytes
sha256 `6a411878f3ef0d88b518c683cfec014a1c01d67e1fe127aee034fa075a541b24`,
with repeats 4-6 `bench/scoreboard-repeat-4-linux-x86_64.json` (2,685,395
bytes, sha256
`823ac135db71384b754af32d8f1991d86ad66f27485c534535460f96152f9771`),
`bench/scoreboard-repeat-5-linux-x86_64.json` (2,685,630 bytes, sha256
`b6b1cb206ed454fff8c59b8698a987d15e69bb625e781d739a1d8b434357fcba`), and
`bench/scoreboard-repeat-6-linux-x86_64.json` (2,687,584 bytes, sha256
`f9e3bf815351417958d41e9beb2844764f98fe863ee0f5e7057a9b5be2fba96c`).
Historical three-run accuracy is bound to `6a41187...`: canonical accuracy
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`, repeat 4
`bench/accuracy-repeat-4-linux-x86_64.json` (760,846 bytes, sha256
`1c14937f9d27253113c58a26cc60dc1f4defda6e2d88c4fb7c85b9d2242bb078`), and repeat
5 `bench/accuracy-repeat-5-linux-x86_64.json` (760,760 bytes, sha256
`d4429d5b4af4c4de9f3a0eed282ca26045ffabb7dbc414f8ec6c4561b9b420b9`). The
historical three-run ten-workload scoreboard record comprises the historical
10-workload canonical artifact 2,405,268 bytes sha256
`264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`,
`bench/scoreboard-repeat-2-linux-x86_64.json` (2,406,579 bytes, sha256
`d1a9d6b5d3bcbb03b281ce6f06e4b23524c3d8b3fd55bbd3242534a411379411`), and
`bench/scoreboard-repeat-3-linux-x86_64.json` (2,408,274 bytes, sha256
`96b34bcf6c72b4e4bd82b743ca86187775ef8489074de111807f73e7fb7c24da`). The older
accuracy repeats 2 and 3 are
`bench/accuracy-repeat-2-linux-x86_64.json` (759,335 bytes, sha256
`f7c999ed9c751f6ba405c899ac2641dfa48134ef119cfd70a7511c76e321bcb2`) and
`bench/accuracy-repeat-3-linux-x86_64.json` (760,542 bytes, sha256
`95702d5c6f57ee4d60cd0c7becbf742ffa6c2c6f798de97f6793e9ae51e7d660`), bound to
the historical 10-workload scoreboard `264ac8d0...`.

README edits: the open-findings line changes from `F10, F24, and F25 are the
open findings.` to `F10, F24, F25, F26, and F27 are the open findings. F3 is
deferred with its restore condition.` The historical ten-workload scoreboard
sentence changes from `The older three-run ten-workload scoreboard repeat record
(`bench/scoreboard-repeat-2-linux-x86_64.json`,
`bench/scoreboard-repeat-3-linux-x86_64.json`) remains historical and scoped to
those unchanged artifacts.` to a sentence naming the historical 10-workload
canonical artifact `264ac8d052e814fe440c6ab8954e75e1af04a7279d9d4354e6af8c1afe9a80fb`
(2,405,268 bytes), repeat 2 `bench/scoreboard-repeat-2-linux-x86_64.json`
(2,406,579 bytes, sha256
`d1a9d6b5d3bcbb03b281ce6f06e4b23524c3d8b3fd55bbd3242534a411379411`), and
repeat 3 `bench/scoreboard-repeat-3-linux-x86_64.json` (2,408,274 bytes, sha256
`96b34bcf6c72b4e4bd82b743ca86187775ef8489074de111807f73e7fb7c24da`), and
states that these are historical and not mixed into the historical 11-workload
or current 12-workload tables. The older accuracy sentence changes from `The
older accuracy repeat-2 and repeat-3 artifacts remain historical
ten-workload/old-hash records and are not mixed into current-hash tables.` to
naming `bench/accuracy-repeat-2-linux-x86_64.json` (759,335 bytes, sha256
`f7c999ed9c751f6ba405c899ac2641dfa48134ef119cfd70a7511c76e321bcb2`) and
`bench/accuracy-repeat-3-linux-x86_64.json` (760,542 bytes, sha256
`95702d5c6f57ee4d60cd0c7becbf742ffa6c2c6f798de97f6793e9ae51e7d660`), bound to
old scoreboard `264ac8d0...` and not mixed into current-hash tables. The
abbreviated hashes in README for the historical repeat artifacts are expanded:
`b6b1cb20...` to
`b6b1cb206ed454fff8c59b8698a987d15e69bb625e781d739a1d8b434357fcba`,
`f9e3bf81...` to
`f9e3bf815351417958d41e9beb2844764f98fe863ee0f5e7057a9b5be2fba96c`,
`1c14937f...` to
`1c14937f9d27253113c58a26cc60dc1f4defda6e2d88c4fb7c85b9d2242bb078`,
`d4429d5b...` to
`d4429d5b4af4c4de9f3a0eed282ca26045ffabb7dbc414f8ec6c4561b9b420b9`, and
`9aaf1c7e...` to
`9aaf1c7e04b4f9779df91e3c30da4c3a5c88f4e0aa9990dc5ee86bb45acf3546`. Existing
canonical artifact full hashes, measured values, scope statements, section
headings, explicit anchors, and links are unchanged.

Fail-before/pass-after evidence: `git show HEAD:README.md | grep -n 'F10, F24,
and F25'` printed `156:Python spawn and wait overhead. F10, F24, and F25 are the
open findings. The current` before the edit; `grep -n 'F10, F24, and F25'
README.md` after the edit exited 1 with no match, and `grep -n 'F10, F24, F25,
F26, and F27' README.md` printed line 166. A grep for the expanded abbreviated
hashes in README exited 1 with no match after the edit.

Findings and live pointers: `STATE.md` re-measured read-only at 1,531 bytes
sha256 `0616ab6ee006d69ac999c311edce7c104cb4b310f6b826fd08d868df1ed9e4b9`,
with merged PR #119 row (merge commit
`9f1a597565dd81fa4b76074782a598f1fbd8b989`, reviewed commit
`4454b97eb58270cd9da5426a3b6bc3bf990120e8`, review message 1778), `Decisions:
None`, and `Open findings: None`. `docs/FINDINGS.md` updates its live F10 row,
live current-state update paragraph, and live F10 deferred paragraph to that
observation; `docs/hyperfine-parity-plan.md` updates its live `STATE.md`
observation to the same bytes, hash, and PR #119 row. F10, F24, F25, F26, and
F27 remain Open, F23 remains Closed, F3 remains deferred, and no new finding is
added. Historical increment records citing older `STATE.md` values are not
rewritten, and `STATE.md` is not edited.

No-refresh determination and unchanged hashes: no source, binary, build rule,
test, workflow, or benchmark artifact changed, so no scoreboard, accuracy, or
differential refresh is required. All 29 `bench/*.json` files and
`bench/bench_common.py` (sha256
`f6a9dd39dfacb2ea1123668992ce7c239a6b7d4dae9bfb92061cd74f805a92bb`) are
unchanged; canonical scoreboard remains 2,962,565 bytes sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`, accuracy
856,927 bytes sha256
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`,
differential 964,457 bytes sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8`, and
baseline 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`. The
binaries remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`, and
`STATE.md` remains 1,531 bytes sha256
`0616ab6ee006d69ac999c311edce7c104cb4b310f6b826fd08d868df1ed9e4b9`. Hash
comparison over `bin/hyperfart`, `bin/hyperfart-plot`, all 29 `bench/*.json`
files, `bench/bench_common.py`, and `STATE.md` produced identical values before
and after the documentation edits.

Anchor and archive preservation: anchor sets before the appended record edits
were `docs/measurement.md` 207, `docs/hyperfine-parity-plan.md` 165,
`docs/FINDINGS.md` 3, and `README.md` 14. After adding the increment 14 H2
heading, all pre-existing anchors remain present with none removed or renamed,
the new heading adds one anchor to each of `docs/measurement.md` and
`docs/hyperfine-parity-plan.md` (208 and 166), `docs/FINDINGS.md` remains 3,
and `README.md` remains 14 with unchanged headings and no new links.
`python3 test/verify_documentation.py ./bin/hyperfart` still reports `7 files,
200 links, 176 anchors` and `2 docs, 13 bench records`.

Gates: `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.08
s with every existing summary line unchanged; `python3
test/test_python_imports.py` exited 0 in 0.19 s with `21 files, 225 imports`;
`python3 test/test_probe_definitions.py` exited 0 in 0.05 s with `ok:
automatic-unit report probes use stable sleep workloads`; `make clean && make
build` exited 0 in 6.24 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and produced unchanged binaries; `make clean
&& make build && make test` exited 0 in 83.7 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:|FAIL:` and markers including `passed: leak audit
(11 hyperfart cases, 18 hyperfart-plot cases)`, `passed: install target
checks`, `passed: signal and exit-code checks (8 cases: 4 own-process signals,
4 closed-pipe SIGPIPE)`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (21 files, 225 imports: 218 stdlib, 7 local)`, the
documentation summaries including `ok: historical archive notices: 2 docs, 13
bench records`, and `ok: automatic-unit report probes use stable sleep
workloads`; `git diff --check` exited 0.

Expected CI time change is about 0–1 s from the in-process documentation checks;
current CI is about 2m14s–2m44s, far below the 1,800 s timeout and 1,440 s (80%)
threshold.

## Phase 1 increment 15 record: CI duration and gate-cost trend review

This increment records the current `test` target composition, per-suite wall-time
measurements, CI job duration across PRs #107 through #120, and the gate-cost win
determination. Branch `phase-1-increment-15-ci-gate-cost-trends` starts from
`main` at `9700a6ef8b14659f097ef527499eca0cd6e7dd15` (parent
`3ba03e8b19680573fbd692e744f1f20b14219b2d`, merged PR #120; `STATE.md` ledger
commit `9700a6e`). Changed files: `docs/FINDINGS.md`, `docs/measurement.md`,
and `docs/hyperfine-parity-plan.md`. No source, binary, build rule, test,
workflow, or benchmark artifact changed.

Measurement commands and conditions: `make clean && make build` was timed with
bash `date +%s.%N`; `make clean && make build && make test` was timed the same
way with stdout and stderr captured to log files; each suite command from the
`test:` target was timed sequentially with Python `time.perf_counter()` and
stdout and stderr sent to `/dev/null`, after the full gate left the test
binaries present; PR job durations came from `gh pr view <N> --json
statusCheckRollup` (`completedAt` minus `startedAt` for each `test
(ubuntu-latest)` check run) for PRs #107 through #120; main push run durations
came from `gh run list --event push --branch main --limit 20` (`updatedAt` minus
`createdAt`); PR #120 job step timestamps came from the Actions jobs API.
Environment: Linux x86_64 (`Linux hakim-linux 7.3.8-378.current`, 32 CPUs), GNU
Fortran (Solus) 15.2.1 20260604, Python 3.14.11, valgrind installed, and load
average 0.45/1.07/1.40 at measurement start. Instrument limits: one run per
timing measurement on a shared host; wall time includes shell, Python, and
process startup and host-load variation; suppressed suite output removes
terminal write cost but not process work; CI job duration includes checkout and
`apt-get` setup; each PR head has two checks because the push and pull_request
workflows both run; runner scheduling outliers are recorded separately; a
single run is an anecdote, and the repeated CI series supplies run-to-run range.

Gate composition: `make test` depends on `build`, 12 Fortran unit binaries
(`test_statistics`, `test_plot`, `test_tokenizer`, `test_parameters`,
`test_environment`, `test_shell_syntax`, `test_metrics`, `test_cli`,
`test_export`, `test_posix`, `test_spawn_actions`, `test_progress`), and 14
sequential shell and Python steps: `sh test/leak_audit.sh ./bin/hyperfart
./bin/hyperfart-plot` (run when valgrind exists; CI installs valgrind), `sh
test/cli_tests.sh ./bin/hyperfart`, `sh test/test_install.sh ./bin/hyperfart`,
`python3 test/test_iteration.py ./bin/hyperfart`, `python3
test/test_streams.py ./bin/hyperfart`, `python3
test/test_signals_exit_codes.py ./bin/hyperfart ./bin/hyperfart-plot`, `python3
test/test_locale_independence.py ./bin/hyperfart ./bin/hyperfart-plot`, `python3
test/test_shell_syntax_edge.py ./bin/hyperfart`, `python3
test/test_export_roundtrip.py ./bin/hyperfart`, `python3
test/test_hyperfart_plot.py ./bin/hyperfart-plot`, `python3
test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot`,
`python3 test/test_python_imports.py`, `python3
test/verify_documentation.py ./bin/hyperfart`, and `python3
test/test_probe_definitions.py`. CI (`.github/workflows/ci.yml`) runs `make clean
&& make build && make test` on `ubuntu-latest` with job timeout 30 minutes
(1,800 s) and 80% threshold 1,440 s.

Per-suite wall times (seconds, sequential, each exit 0, outputs suppressed;
total 60.275 s):

| Step | Seconds |
|---|---|
| `./bin/test_statistics` | 0.009 |
| `./bin/test_plot` | 0.004 |
| `./bin/test_tokenizer` | 0.000 |
| `./bin/test_parameters` | 0.019 |
| `./bin/test_environment` | 0.000 |
| `./bin/test_shell_syntax` | 0.000 |
| `./bin/test_metrics` | 0.001 |
| `./bin/test_cli` | 0.002 |
| `./bin/test_export` | 0.043 |
| `./bin/test_posix` | 0.274 |
| `./bin/test_spawn_actions` | 0.032 |
| `./bin/test_progress` | 0.001 |
| `sh test/leak_audit.sh ./bin/hyperfart ./bin/hyperfart-plot` | 9.033 |
| `sh test/cli_tests.sh ./bin/hyperfart` | 35.132 |
| `sh test/test_install.sh ./bin/hyperfart` | 0.050 |
| `python3 test/test_iteration.py ./bin/hyperfart` | 8.635 |
| `python3 test/test_streams.py ./bin/hyperfart` | 4.285 |
| `python3 test/test_signals_exit_codes.py ./bin/hyperfart ./bin/hyperfart-plot` | 1.232 |
| `python3 test/test_locale_independence.py ./bin/hyperfart ./bin/hyperfart-plot` | 0.096 |
| `python3 test/test_shell_syntax_edge.py ./bin/hyperfart` | 0.378 |
| `python3 test/test_export_roundtrip.py ./bin/hyperfart` | 0.034 |
| `python3 test/test_hyperfart_plot.py ./bin/hyperfart-plot` | 0.636 |
| `python3 test/test_runtime_dependencies.py ./bin/hyperfart ./bin/hyperfart-plot` | 0.023 |
| `python3 test/test_python_imports.py` | 0.217 |
| `python3 test/verify_documentation.py ./bin/hyperfart` | 0.084 |
| `python3 test/test_probe_definitions.py` | 0.054 |

Clean production build `make clean && make build` exited 0 in 6.321 s with zero
lines matching `Warning:|Error:|:[0-9]+:[0-9]+:`, and the binaries remained
`bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`. Full gate
`make clean && make build && make test` exited 0 in 85.453 s with zero lines
matching `Warning:|Error:|:[0-9]+:[0-9]+:|FAIL:`. The full gate includes the
6.321 s production build, compilation of the 12 test binaries, and all 26 suite
steps; the per-suite total of 60.275 s excludes the production build and
test-binary compilation.

Dominant costs: the four slowest steps are `test/cli_tests.sh` 35.132 s (58.3%
of the 60.275 s suite total), `test/leak_audit.sh` 9.033 s (15.0%),
`test/test_iteration.py` 8.635 s (14.3%), and `test/test_streams.py` 4.285 s
(7.1%); these four total 57.085 s (94.7%), and the remaining 22 steps total
3.190 s (12 Fortran unit binaries 0.385 s and the other 10 shell or Python
steps 2.805 s). `test/cli_tests.sh` is dominated by load-bearing timing cases:
the two-command separation case runs 10 × `sleep 0.05` and 10 × `sleep 0.50`
(5.5 s of sleep, with 0.45 s separation to tolerate host-load outliers), the
JSON `start_time` capture case runs `sleep 1`, the prepare-not-timed case runs
`sleep 0.5` twice, and the PTY progress and style cases use fixed `sleep 0.25`
or `sleep 0.3` workloads to render and compare frames. `test/leak_audit.sh`
runs 29 valgrind cases (11 hyperfart, 18 plot). `test/test_iteration.py` includes
the decimal-boundary case with `--warmup 101 --runs 1001` over a shell recorder
to cover `HYPERFINE_ITERATION` boundary values. `test/test_streams.py` covers
child stream, lifecycle, and iteration policies with shell calibration and
fixed sleeps.

CI job duration by PR number (seconds, two checks per PR head):

| PR | Check durations (s) |
|---|---|
| #107 | 122, 130 |
| #108 | 140, 148 |
| #109 | 150, 861 |
| #110 | 142, 156 |
| #111 | 156, 161 |
| #112 | 146, 147 |
| #113 | 128, 136 |
| #114 | 134, 136 |
| #115 | 145, 181 |
| #116 | 145, 147 |
| #117 | 141, 164 |
| #118 | 160, 537 |
| #119 | 125, 142 |
| #120 | 129, 165 |

Normal checks cluster at 122–181 s; PR #109 has one 861 s check beside a 150 s
check, and PR #118 has one 537 s check beside a 160 s check, which are
runner/scheduling outliers rather than gate growth. The 20 most recent main
push runs ranged 124–181 s. PR #120's 129 s check spent 2 s on checkout, 16 s on
`apt-get install`, and 109 s on `Build and test`; its companion 165 s check
spent 14 s on `apt-get install` and 146 s on `Build and test`. PR #119 and #120
checks (125–165 s) are within the same range as PR #107 and #108 checks
(122–148 s), so the observed CI trend is flat within run-to-run and runner
variation despite the added suites. All observed checks remain below the 1,800 s
timeout and 1,440 s (80%) threshold.

Gate-cost win determination: no measured gate-cost win was found. Removing
valgrind cases would lose leak coverage; shortening the fixed sleeps in
`test/cli_tests.sh` would change timing margins or progress-frame behavior and
risk flakiness; reducing the `test/test_iteration.py` decimal-boundary runs
would lose boundary coverage; and parallelizing timing-sensitive suites would
change sleep-assertion conditions. No duplicate invocation, repeated build, or
idle sleep outside load-bearing timing assertions was identified in the `test:`
target. No code change landed and no finding was added; the no-win determination
is recorded in this increment record.

Findings and live pointers: `STATE.md` re-measured read-only at 1,633 bytes
sha256 `df63741aef74eea5e5ba80bf6da4cd802479cbc6cb7e44ff8b09e5fe95889903`,
with merged PR #120 row (merge commit
`3ba03e8b19680573fbd692e744f1f20b14219b2d`, reviewed commit
`d45e344be102dd15de4a7cfa0c37ff1100ef7ac8`, review message 1790), `Decisions:
None`, and `Open findings: None`. `docs/FINDINGS.md` updates its live F10 row,
live current-state update paragraph, and live F10 deferred paragraph to that
observation; `docs/hyperfine-parity-plan.md` updates its live `STATE.md`
observation to the same bytes, hash, and PR #120 row. F10, F24, F25, F26, and
F27 remain Open, F23 remains Closed, F3 remains deferred, and no new finding is
added. Historical increment records citing older `STATE.md` values are not
rewritten, and `STATE.md` is not edited.

No-refresh determination and unchanged hashes: no source, binary, build rule,
test, workflow, or benchmark artifact changed, so no scoreboard, accuracy, or
differential refresh is required. All 29 `bench/*.json` files and
`bench/bench_common.py` (sha256
`f6a9dd39dfacb2ea1123668992ce7c239a6b7d4dae9bfb92061cd74f805a92bb`) are
unchanged; canonical scoreboard remains 2,962,565 bytes sha256
`bfb0e620485950f8c1ecd6b766b19fec7c920a74f24973a4df092b323e3aae6a`, accuracy
856,927 bytes sha256
`d49858f8e9384d44ace3d693512877b799d9b23f208da090c803b8950a9115ac`,
differential 964,457 bytes sha256
`6aa3c7e4db5703facb34b7a2508aac0b982f90ffd66f59cb39db1a58c5bb6da8`, and
baseline 173,644 bytes sha256
`80be62060e29a1bab69f864470dc70c9a8e175e9b2e2199cdefccff42f2fd200`. The
binaries remain `bin/hyperfart` 398,416 bytes sha256
`395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f` and
`bin/hyperfart-plot` 307,032 bytes sha256
`61329ffc82219d14b74a40f0463a10dbe7f8c9dc553dd5145a603f4e2d599562`, and
`STATE.md` remains 1,633 bytes sha256
`df63741aef74eea5e5ba80bf6da4cd802479cbc6cb7e44ff8b09e5fe95889903`. Hash
comparison over `bin/hyperfart`, `bin/hyperfart-plot`, all 29 `bench/*.json`
files, `bench/bench_common.py`, and `STATE.md` produced identical values before
and after the documentation edits.

Anchor and archive preservation: pre-existing anchor sets before the appended
record edits were `docs/measurement.md` 208, `docs/hyperfine-parity-plan.md` 166,
`docs/FINDINGS.md` 3, and `README.md` 14. After adding the increment 15 H2
heading, all pre-existing anchors remain present with none removed or renamed,
the new heading adds one anchor to each of `docs/measurement.md` and
`docs/hyperfine-parity-plan.md` (209 and 167), `docs/FINDINGS.md` remains 3,
and `README.md` remains 14 with unchanged headings and no new links. `python3
test/verify_documentation.py ./bin/hyperfart` still reports `7 files, 200 links,
176 anchors` and its summary lines, including `ok: historical archive notices:
2 docs, 13 bench records`.

Gates: `python3 test/verify_documentation.py ./bin/hyperfart` exited 0 in 0.087
s with every existing summary line unchanged (`7 files, 200 links, 176
anchors`; `27 help options, 30 documented options, 3 documented exceptions`;
`27 long options, 17 short options, 8 man sections, 3 completions`; `30 long
options, 1 short option, 8 man sections, 3 completions`; `30 long options, 1
short option`; `2 binaries, 2 man pages`; `2 binaries, 4 completions`; `333
probes (236 match, 94 diverge, 3 unavailable, 0 nondeterministic)`; `94
diverging probes, 5 exception classes`; `2 docs, 13 bench records`); `python3
test/test_python_imports.py` exited 0 in 0.218 s with `21 files, 225 imports`;
`python3 test/test_probe_definitions.py` exited 0 in 0.055 s with `ok:
automatic-unit report probes use stable sleep workloads`; `make clean && make
build` exited 0 in 6.321 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:` and produced unchanged binaries; `make clean
&& make build && make test` exited 0 in 85.453 s with zero lines matching
`Warning:|Error:|:[0-9]+:[0-9]+:|FAIL:` and markers including `passed: leak audit
(11 hyperfart cases, 18 hyperfart-plot cases)`, `passed: install target
checks`, `passed: signal and exit-code checks (8 cases: 4 own-process signals,
4 closed-pipe SIGPIPE)`, `passed: runtime dependency gate (2 binaries, 25
product source files, dependencies: ld-linux-x86-64.so.2, libc.so.6,
libgcc_s.so.1, libgfortran.so.5, libm.so.6, linux-vdso.so.1)`, `passed: python
standard-library import gate (21 files, 225 imports: 218 stdlib, 7 local)`, the
documentation summaries including `ok: historical archive notices: 2 docs, 13
bench records`, and `ok: automatic-unit report probes use stable sleep
workloads`; `git diff --check` exited 0.

Expected CI time change is 0 s for this docs-only change; current CI is about
2m02s–3m01s normally (with the two noted scheduling outliers), far below the
1,800 s timeout and 1,440 s (80%) threshold.
