# Hyperfine compatibility

hyperfart implements a subset of hyperfine 2.0.0 (commit
`c5161524980522320c7d3425e714cc0965a869a5`) in Fortran. Environment overrides,
failure policies, lifecycle options, and `--show-output` follow the referenced
`src/cli.rs`, `src/command.rs`, `src/benchmark/mod.rs`, and
`src/benchmark/executor.rs`, subject to the differences below. Parameter,
prepare, and command-name behavior is detailed in [usage](usage.md); schemas
and formatting are in [output](output.md).

## Divergences from hyperfine

- `--runs` defaults to 10; hyperfine estimates the run count automatically when
  it is not given. The default warmup count is 0.
- Sample standard deviation is reported as 0 when n = 1; hyperfine divides by
  n - 1 without a guard.
- The direct-mode shell-syntax guard follows hyperfine 2.0.0 for leading
  assignments and unquoted standalone operators. hyperfart uses its own
  diagnostic wording, exits 2 where hyperfine exits 1, and its diagnostic does
  not mention `--env` even though `--env` is implemented. Explicit `-N` and
  `--shell=none` bypass the guard in both tools.
- `--show-output` is a compatibility no-op: hyperfart inherits child stdout
  and stderr on every run. hyperfine 2.0.0 suppresses child output by default
  and inherits it only with `--show-output` or `--output=inherit`. hyperfart
  has no output-suppression option.
- Windows `cmd.exe` shell handling is not implemented; the Unix default shell
  is `sh`.
- `--output`, `--input`, hardware-counter metrics (CPU cycles, instructions,
  cache references, cache misses, branch misses), progress display, color, and
  signal handling are not implemented.
- `--metrics` supports the five time and memory metrics, presets, and optional
  unit suffixes. Invalid selections and units exit 2, whereas hyperfine exits 1.
- Single-value long options accept `--option=value`; the parameter options
  require separate values. Short options require separate values except the
  `-i=MODE` failure-policy form. Prepare commands run through a shell, with
  `sh` as the fallback in direct mode or `--shell=none`.
- A command that begins with `-` is parsed as an option, and `--` is not
  implemented.

## Export compatibility

- JSON metadata uses `hyperfart_version` instead of `hyperfine_version`. The
  five shared metrics use the same names, units, measurement structure, and
  summary fields as hyperfine 2.0.0. The first selected metric is primary.
- CSV numeric fields use normalized scientific notation, for example
  `5.0462653511203825e1`, at full real64 round-trip precision; hyperfine 2.0.0
  emits decimal notation. Numeric values and units are equivalent, but the
  output is not byte-for-byte identical. The default CSV header matches
  hyperfine's default wall-clock plus memory columns.
- Hardware counters are not implemented: JSON omits `cpu_cycles`,
  `instructions`, `cache_references`, `cache_misses`, and `branch_misses`;
  CSV cannot select them. Such metric names are rejected as unknown. Unit
  suffixes for the supported metrics follow hyperfine 2.0.0 unit tables and
  canonical symbol rules.
- There is no `--unit`, export to stdout (`-`), AsciiDoc, or org-mode output.
  Exports are written only after commands succeed. There are no additional
  parameter-related export divergences beyond the documented subset.
- Command and platform strings are assumed to be UTF-8. JSON escaping passes
  bytes above 0x7F unchanged and escapes control bytes below 0x20.
