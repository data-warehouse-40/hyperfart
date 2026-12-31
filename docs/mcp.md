# MCP server

`bin/hyperfart-mcp` is a stateless Model Context Protocol (MCP) stdio server for
hyperfart metric discovery, schema discovery, export summary and comparison,
and benchmark runs through the sibling `bin/hyperfart`. The binary is written in
Fortran with one C POSIX helper and links only the existing libc, GNU Fortran
runtime, and loader dependencies. It does not use Python at runtime. The
`benchmark` tool spawns the sibling binary directly as an argv array without a
shell of its own; optional `shell`, `env`, and `metrics` strings,
`parameters` definitions, and `ignoreFailure` and `commandName` strings pass
through to hyperfart, and lifecycle options passed to hyperfart are run through
`sh` by hyperfart's CLI.

## Reference basis and scope

The hyperfart repository contains no MCP wire specification. The named local
reference is the `@earendil-works/pi-mcp` package:

- source and tests at `/home/hakim/Projects/ai/references/pi-latest/packages/mcp`
  (`package.json` version `1.10.0`)
- installed version `1.12.0` source and documentation at
  `/home/hakim/.pi/agent/install/releases/1.12.0/node_modules/@earendil-works/pi-mcp`

The reference files used for the stateless protocol, summary, and benchmark
surfaces are
`src/protocol/types.ts`, `src/protocol/stateless.ts`, `src/protocol/jsonrpc.ts`,
`src/protocol/content.ts`, `src/client.ts` (`validateDiscoverResult`,
`validateListPage`, `validateReadResourceResult`, `validateCallToolResult`),
`src/transports/lines.ts`, `test/client.test.ts` (stateless scenarios from line
349 onward), `packages/coding-agent/docs/mcp.md`, and
`packages/coding-agent/test/mcp-conformance/README.md`.

The official MCP `2026-07-28` specification document and the conformance suite
`@modelcontextprotocol/conformance@0.2.0-alpha.11` are not present locally. The
implemented surface covers the stateless `2026-07-28` surface exercised by the
cited local reference tests. It makes no claim of full official conformance.

The server speaks revision `2026-07-28` only. It has no `initialize` handshake,
no session, no `notifications/initialized`, and no `ping`; clients use
`server/discover` for discovery and ping. The server retains no state between
requests.

## Build, install, and command line

`make build` produces `bin/hyperfart-mcp` from `src/hyperfart_mcp.f90`, the pure
JSON helper module `src/mcp_json.f90`, the pure analysis and summary JSON
module `src/mcp_plot_tools.f90`, the benchmark module `src/mcp_bench.f90`, and
the C POSIX helper `src/mcp_bench_posix.c` with the existing `FFLAGS` and
`CFLAGS -Wall -Wextra`. The binary links the existing `src/metrics.f90` module
object, the pure plot modules `src/plot_json.f90`, `src/plot_stats.f90`,
`src/statistics.f90`, and `src/outliers.f90`, and the new `mcp_bench.o` and
`mcp_bench_posix.o` objects. It does not link `src/plot_render.f90` or
`src/hyperfart_plot.f90`, and the C helper adds no shared-library dependency.
`make install` installs `$(PREFIX)/bin/hyperfart-mcp` with mode 0755,
`$(PREFIX)/share/man/man1/hyperfart-mcp.1` with mode 0644,
`$(PREFIX)/share/bash-completion/completions/hyperfart-mcp` with mode 0644,
`$(PREFIX)/share/zsh/site-functions/_hyperfart-mcp` with mode 0644, and
`$(PREFIX)/share/fish/vendor_completions.d/hyperfart-mcp.fish` with mode 0644.
The man page and the three completions document only `--help` and `--version`,
matching this command-line surface.

- `--version` prints `hyperfart-mcp 0.1.0` and exits 0.
- `--help` prints usage, including the server description that names metric
discovery, summarize, compare, benchmark runs, and schema discovery, and exits
0.
- With no arguments, the binary reads JSON-RPC messages from stdin and writes
  responses to stdout.
- An unsupported option or extra argument writes an `error:` diagnostic to
  stderr and exits 2.
- End of input on stdin closes the server with exit status 0.

## Stdio framing and JSON-RPC shapes

The transport is newline-delimited JSON-RPC 2.0 on stdin and stdout
(`src/transports/lines.ts`, `src/protocol/jsonrpc.ts`). Messages are LF
terminated, a trailing CR is stripped, and blank lines are ignored. Each line
carries one JSON object. Batch arrays are rejected with `-32600`. Stdout carries
protocol messages only; stderr carries diagnostics only. An incomplete final
record without a trailing newline at EOF is processed like a newline-terminated
record, including when its length is below, equal to, or above the 4,096-byte
read chunk. The server writes any response and exits 0 at EOF. If the final
unterminated record is incomplete JSON, the server writes the `-32700` parse
error response and exits 0.

A request has the shape
`{"jsonrpc":"2.0","id":<string|number>,"method":<string>,"params":<object>?}`.
A success response has the shape
`{"jsonrpc":"2.0","id":...,"result":...}`. An error response has the shape
`{"jsonrpc":"2.0","id":...,"error":{"code":<int>,"message":<string>,"data":<JSON>?}}`.
String identifiers are echoed as JSON strings; numeric identifiers are echoed
as the original JSON number token.

The standard error codes are `-32700` parse error, `-32600` invalid request,
`-32601` method not found, `-32602` invalid params, and `-32603` internal error.
The stateless reserved codes are `-32020` header mismatch (HTTP only, unused
over stdio), `-32021` missing required client capability, and `-32022`
unsupported protocol version. This server does not require a client capability
and does not emit `-32021`.

Every supported request carries `params._meta` with
`"io.modelcontextprotocol/protocolVersion": "2026-07-28"`,
`"io.modelcontextprotocol/clientInfo": {"name":..., "version":...}`,
`"io.modelcontextprotocol/clientCapabilities": {...}`, and optional
`"io.modelcontextprotocol/logLevel"`. The validation rules below are local
server policy checked against the cited client reference:

- A missing or non-object `params` or `params._meta` returns `-32602`.
- A missing protocol version returns `-32022` with
  `data.supported: ["2026-07-28"]`.
- A protocol version other than `2026-07-28` returns `-32022` with
  `data.supported: ["2026-07-28"]` and `data.requested` set to the requested
  string.
- A non-string protocol version, a missing or malformed `clientInfo` (both
  `name` and `version` are required strings), a missing or non-object
  `clientCapabilities`, or an invalid optional `logLevel` returns `-32602`.

## server/discover

`server/discover` returns:

- `supportedVersions`: `["2026-07-28"]`
- `capabilities`: `{"tools": {}, "resources": {}}`
- `instructions`: a string describing stateless metric and schema discovery,
  summarize and compare export artifacts, and benchmark runs
- `resultType`: `"complete"`
- `_meta`: `{"io.modelcontextprotocol/serverInfo": {"name": "hyperfart-mcp", "version": "0.1.0"}}`

## Tools

`tools/list` returns four tools in fixed order: `list_metrics`, `summarize`,
`compare`, and `benchmark`.

### list_metrics

`list_metrics` has `title` `"List metrics"`. Its `inputSchema` is an object with
no properties, `additionalProperties: false`, and no required properties. Its
`outputSchema` describes `structuredContent.metrics` as an array of objects with
required `name`, `label`, `unit`, and `kind` strings; `kind` is one of `time`,
`memory`, or `counter`. Its `annotations` are `title: "List metrics"`,
`readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`, and
`openWorldHint: false`.

`tools/call` with `name: "list_metrics"` returns `content` with one text block,
`structuredContent`, `isError`, and `resultType: "complete"`. The text block is
the compact JSON form of `structuredContent`. The 10 metrics come from
`src/metrics.f90` and `docs/output.md` in canonical order:

| name | label | unit | kind |
| --- | --- | --- | --- |
| `time_wall_clock` | `Wall Time` | `second` | `time` |
| `time_cpu` | `CPU time` | `second` | `time` |
| `time_user` | `User time` | `second` | `time` |
| `time_system` | `System time` | `second` | `time` |
| `memory_peak_resident` | `Memory` | `byte` | `memory` |
| `cpu_cycles` | `CPU cycles` | `count` | `counter` |
| `instructions` | `Instructions` | `count` | `counter` |
| `cache_references` | `Cache references` | `count` | `counter` |
| `cache_misses` | `Cache misses` | `count` | `counter` |
| `branch_misses` | `Branch misses` | `count` | `counter` |

A missing or non-string tool name, an unknown tool name, or a non-object
`arguments` value returns `-32602`. A known tool with an unexpected argument
returns a tool result with `isError: true`, `resultType: "complete"`, and
`structuredContent` shaped as
`{"error": {"code": "invalid_arguments", "message": ...}}`; its text block is
the compact JSON form of that object. This follows the MCP tool-error
convention in `src/client.ts` (`validateCallToolResult`) and
`packages/coding-agent/docs/mcp.md`.

### Common arguments for summarize and compare

Both tools accept `params.arguments` as an object with these properties only:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["files"],
  "properties": {
    "files": {
      "type": "array",
      "minItems": 1,
      "maxItems": 16,
      "items": {"type": "string", "minLength": 1}
    },
    "metric": {"type": "string", "minLength": 1}
  }
}
```

For `compare`, `files` has `minItems: 2` and `maxItems: 16`. File order is
preserved verbatim in artifact `files` arrays, command order is export result
order, and `path` is the argument string verbatim. `metric` omits the export
file's `primary_metric` selection; when supplied it must select a metric present
in every input file. No `--reference-metrics`, `--time-unit`, `--labels`, or
`--parametrized` options are added.

Limits are at most 16 input files, at most 8 MiB (8,388,608 bytes) per file, and
at most 16 MiB (16,777,216 bytes) total input bytes per call. The server checks
sizes before reading with Fortran `inquire` and rejects the first violating file
in input order.

Protocol-level `-32602` remains for missing or non-string tool `name`, unknown
tool names, and a present non-object `arguments` value, matching `list_metrics`.
Missing `arguments` or any argument schema violation for a known tool returns a
tool result with `isError: true`.

Tool error results have `resultType: "complete"`, `isError: true`,
`structuredContent` exactly:

```json
{"error":{"code":"<code>","message":"<diagnostic>"}}
```

and `content` exactly one text block whose `text` is the compact JSON form of
that error object. No artifact resource block is returned on error. Error codes
are:

- `invalid_arguments`: missing required `files`; `files` not an array; empty
  array; `compare` fewer than two files; more than 16 files; element not a
  non-empty string; unknown argument key; `metric` not a non-empty string.
- `input_unavailable`: input file absent, unreadable, or cannot be opened or
  read.
- `input_too_large`: per-file or total byte limit exceeded.
- `invalid_input_schema`: JSON parse error, schema version not 2, missing
  required export field, missing or invalid selected metric, empty
  results or measurements, and depth or schema errors from `parse_export_json`.
- `incompatible_inputs`: `compare` inputs select different metrics, have
  different command counts, or differ in `result_display_name` at an index; the
  message names the path and command index where applicable.

Messages name the offending path or field.

### summarize

`summarize` has title `"Summarize export JSON"`. Its description states that it
parses one or more hyperfart or hyperfine schema-2 export JSON files and returns
a deterministic `hyperfart-plot-summary/v1` artifact without a `comparison`
block. Its annotations are `readOnlyHint: true`, `destructiveHint: false`,
`idempotentHint: true`, and `openWorldHint: false`.

On success, `isError` is `false`, `resultType` is `"complete"`,
`structuredContent` is the parsed artifact object, and `content` is one
embedded resource block:

```json
{"type":"resource","resource":{"uri":"hyperfart://result/summarize/v1?...","mimeType":"application/json","text":"<artifact JSON text>"}}
```

The artifact validates against `hyperfart://schema/plot-summary/v1`, keeps the
schema's `schema`, `tool`, and `tool_version` values (`hyperfart-plot-summary/v1`,
`hyperfart-plot`, `0.1.0`), includes `files` for every input in input order, and
omits `comparison` and `parametrized`. The artifact JSON object is semantically
identical to `hyperfart-plot --summary-json FILE...` output for the same input
files and metric: same keys, values, types, and array order. Byte-for-byte text
equality with the plot CLI is not required, but artifact text and embedded
resource URI are byte-deterministic across repeated identical calls.

`metric_label` is the raw selected metric name without reference-metric scaling;
values stay in export base units. Command analysis uses `compute_summary`,
`compute_percentiles`, and, for command index greater than 1, `welch_t_test` and
`cohens_d_effect` against command 1; command 1 has `welch: null` and
`cohens_d: null`. Commands use `result_display_name` and the same
`version_provider` mapping as the plot CLI.

### compare

`compare` has title `"Compare export JSON"`. Its description states that it
parses two or more schema-2 export files with matching metrics and command lists
and returns a deterministic `hyperfart-plot-summary/v1` artifact with a
`comparison` block. Its annotations are the same four hints as `summarize`.

Its success result has the same shape as `summarize`, with artifact URI
`hyperfart://result/compare/v1?...` and a `comparison` block matching
`hyperfart-plot --summary-json --comparison FILE...` semantics: `metric`,
`metric_label`, `commands`, and `files[{path,label,means}]`; file labels are the
input paths because `--benchmark-names` is not supported by this tool.

All inputs must select the same metric and have the same command count and
display names in order; otherwise the tool returns `isError: true` with code
`incompatible_inputs`. The artifact validates against
`hyperfart://schema/plot-summary/v1` and is semantically identical to the plot
CLI comparison summary document.

### Output schemas

`summarize` and `compare` declare `outputSchema` equal to the parsed JSON
object of the `hyperfart://schema/plot-summary/v1` document. `benchmark`
declares `outputSchema` equal to the parsed JSON object of the
`hyperfart://schema/mcp-benchmark-result/v1` document. The existing schema
resources are unchanged. The success output schema applies to `isError: false`
results; error results use the separate `structuredContent.error` shape defined
above.

### benchmark

`benchmark` has `title` `"Benchmark command"`. Its description states that it
runs one command through the sibling `bin/hyperfart` in direct mode by default,
with explicit runs and warmup, a host benchmark mutex, a bounded wall timeout,
host-load capture, and a schema-2 export artifact; optional `shell`, `env`, and
`metrics` strings pass through verbatim as hyperfart `--shell`, `--env`, and
`--metrics` options; shell selects a hyperfart shell mode, env supplies
space-separated shell-style-quoted `NAME=VALUE` overrides without shell
expansion, and metrics selects the metric preset or list and sets the export
primary metric; optional `parameters` definitions pass to hyperfart `-L`, `-P`,
and `-D` options in the same invocation, yield one export result per parameter
combination, and echo in result metadata; optional `ignoreFailure` and
`commandName` strings pass through verbatim as hyperfart `--ignore-failure` and
`--command-name` options, where `ignoreFailure` accepts `all-non-zero` or a
comma-separated decimal exit-code list and `commandName` sets the base display
name with optional `{name}` placeholders; lifecycle options are passed to
hyperfart, whose CLI runs them through `sh`; commands with unquoted shell syntax
are rejected by hyperfart's direct-mode guard when no shell is selected. Its
annotations are `title: "Benchmark command"`, `readOnlyHint: false`,
`destructiveHint: true`, `idempotentHint: false`, and `openWorldHint: true`.
The conservative hints reflect that an arbitrary user command can modify the
host or use external resources; the server itself does not invoke a shell to
construct the command.

Its `inputSchema` is:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["command", "runs"],
  "properties": {
    "command": {"type": "string", "minLength": 1, "maxLength": 4096},
    "runs": {"type": "integer", "minimum": 1, "maximum": 1000},
    "warmup": {"type": "integer", "minimum": 0, "maximum": 1000},
    "timeoutSeconds": {"type": "integer", "minimum": 1, "maximum": 60},
    "shell": {"type": "string", "minLength": 1, "maxLength": 2048},
    "env": {"type": "string", "minLength": 1, "maxLength": 4096},
    "metrics": {"type": "string", "minLength": 1, "maxLength": 1024},
    "parameters": {
      "type": "array",
      "minItems": 1,
      "maxItems": 4,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["name"],
        "properties": {
          "name": {"type": "string", "minLength": 1, "maxLength": 64},
          "values": {
            "type": "array",
            "minItems": 1,
            "maxItems": 100,
            "items": {"type": "string", "minLength": 1, "maxLength": 256}
          },
          "min": {"type": "string", "minLength": 1, "maxLength": 64},
          "max": {"type": "string", "minLength": 1, "maxLength": 64},
          "step": {"type": "string", "minLength": 1, "maxLength": 64}
        }
      }
    },
    "ignoreFailure": {"type": "string", "minLength": 1, "maxLength": 256},
    "commandName": {"type": "string", "minLength": 1, "maxLength": 1024},
    "prepare": {"type": "string", "minLength": 1, "maxLength": 2048},
    "setup": {"type": "string", "minLength": 1, "maxLength": 2048},
    "conclude": {"type": "string", "minLength": 1, "maxLength": 2048},
    "cleanup": {"type": "string", "minLength": 1, "maxLength": 2048}
  }
}
```

Defaults are `warmup` 0 and `timeoutSeconds` 30. `runs` is required so every
MCP benchmark has a predictable run count and bounded output; automatic run
selection is not exposed. Integer fields require integer JSON number tokens:
fractional and exponent forms, booleans, strings, and out-of-range values are
rejected. All strings reject NUL, empty values, and values over their byte
length limits measured as decoded UTF-8 bytes. Unknown keys return
`invalid_arguments`.

Optional pass-through strings map 1:1 to hyperfart options:

- `shell` (1 to 2,048 bytes, no NUL): passed as `--shell=<value>`; accepts
  hyperfart's documented shell value (name, path, full command line,
  `default`, or `none`). When omitted, no `--shell` option is passed and
  hyperfart's direct mode applies.
- `env` (1 to 4,096 bytes, no NUL): passed as `--env=<value>`; the value uses
  hyperfart's documented space-separated, shell-style-quoted assignment syntax
  with no shell expansion. An object map and the empty string are rejected;
  omit the key for no overrides.
- `metrics` (1 to 1,024 bytes, no NUL): passed as `--metrics=<value>`; accepts
  hyperfart's preset (`default`, `time`, `all`) or a comma-separated metric
  list with optional `:unit`. The server validates only type, non-empty, NUL,
  and byte length; invalid metric names or units are rejected by hyperfart and
  returned as `benchmark_failed` with the stderr excerpt. In the JSON export
  the selected first metric becomes `primary_metric`, measurements remain in
  base units, and all collected metrics are included.
- `parameters` (1 through 4 objects): list or range parameter definitions
  passed to hyperfart in the same invocation. Each object requires a unique
  non-empty `name` (at most 64 bytes, no NUL) and has either `values` (an array
  of 1 through 100 non-empty strings, each at most 256 bytes and no NUL) or
  both `min` and `max` (non-empty strings at most 64 bytes and no NUL), with
  optional `step` (non-empty string at most 64 bytes and no NUL) only alongside
  `min` and `max`. `values` cannot combine with `min`, `max`, or `step`; an
  array cannot mix list and range parameters, and at most one range parameter
  is allowed. Unknown keys inside an item return `invalid_arguments`. Duplicate
  parameter names return `invalid_arguments` from MCP before spawn. Unused
  parameters are accepted and recorded in export `parameters`. Bounds, steps,
  and list values pass verbatim; hyperfart validates numeric syntax, positive
  step, empty range, malformed numbers, and the 100,000-value range cap,
  returning `benchmark_failed` with its stderr excerpt on rejection.
- `ignoreFailure` (1 to 256 bytes, no NUL): passed as
  `--ignore-failure=<value>`. Use `all-non-zero` to ignore all non-zero exits
  and signals; otherwise the value is a comma-separated decimal list of exit
  codes, where signals count as `128 + signal`. Omission means failures are not
  ignored. MCP validates only type, non-empty, NUL, and byte length; hyperfart
  validates mode syntax and rejects invalid modes as `benchmark_failed` with
  the stderr excerpt. With `ignoreFailure`, accepted failures remain in export
  `measurements` with the actual `exit_code` (or `128 + signal` for a signal);
  hyperfart's stderr warning `Warning: Ignoring non-zero exit code.` is not part
  of the successful tool result. Without `ignoreFailure`, a failing command
  remains `benchmark_failed`.
- `commandName` (1 to 1,024 bytes, no NUL): passed as
  `--command-name=<value>`. The value may contain `{name}` placeholders that
  hyperfart substitutes per parameter combination, and one name applies to
  every expanded benchmark. Omission leaves commands unnamed; the empty string
  is rejected by MCP (use omission for no explicit name). MCP validates only
  type, non-empty, NUL, and byte length. With `commandName`, hyperfart's
  explicit name is the base display name (substituted per combination, with no
  env prefix) and export results emit `name` when it differs from `command`;
  without it, existing env-prefix and command naming behavior is unchanged.

List parameters pass as separate `-L`, `<name>`, `<values>` tokens in input
order, with each value encoded by replacing `\` with `\\` and `,` with `\,`
and joining values with `,`; values containing commas or backslashes round-trip
verbatim. A range parameter passes as `-P`, `<name>`, `<min>`, `<max>` and, when
supplied, `-D`, `<step>`. The server spawns one hyperfart process per tool call
and hyperfart expands all combinations internally, so `timeoutSeconds` (1 to
60) bounds the whole invocation from spawn through reap, timeout kills the
process group and returns `benchmark_timeout`, and the 4 MiB stdout capture
bounds the export document. Scans that exceed the timeout or capture return
`benchmark_timeout` or `benchmark_failed`.

`env` is passed verbatim; MCP does not substitute placeholders. Hyperfart
substitutes `{name}` placeholders in `env` values, command text, explicit
command names, and lifecycle text per parameter combination and emits the
substituted `environment` object in each export result where applicable. For
example, `env: "OMP_NUM_THREADS={threads}"` with
`parameters: [{"name":"threads","values":["1","2"]}]` produces results
with `environment` `{"OMP_NUM_THREADS":"1"}` and
`{"OMP_NUM_THREADS":"2"}`.

Options not exposed are `style`, `output`, `show-output`,
multiple commands, `debug-mode`, `min-benchmarking-time`, and extra exporters.
No benchmark options remain deferred; the listed options are documented
non-goals below with reasons and a review trigger. The
exported JSON includes all collected metrics and uses `time_wall_clock` as
primary metric unless `metrics` selects another; use `summarize` or `compare`
with `metric` to analyze another metric.

#### Documented non-goals

- `style`: MCP always passes `--style none` so stdout carries only the export
  wrapper; other styles add console or progress output that is not part of the
  tool result and can contaminate stdout parsing; styles do not change JSON
  export values or `structuredContent`.
- `output`: redirects benchmarked command output to host files, a pipe, or
  inherit with no result channel; the tool contract returns only metadata and
  the schema-2 export, and host file writes are outside it. Agents can use
  shell redirection in `command` when `shell` selects a shell.
- `show-output`: command stdout and stderr are suppressed and hyperfart's
  stdout is reserved for the export wrapper; mixing command output into stdout
  would break parsing, and no result field carries it. Agents can redirect to a
  file via shell or run `hyperfart` directly.
- Multiple commands: MCP benchmark stays one command template per call;
  multiple commands multiply executions under one timeout and require
  comparison or ordering semantics already served by calling `benchmark` per
  command and `compare` on the resulting exports, or by using the hyperfart
  CLI. This keeps the result shape and timeout bounded.
- `debug-mode`: hidden mock-executor diagnostic mode writes per-iteration debug
  data to stderr, which the server keeps only as a bounded error excerpt on
  failure and discards on success; it adds no structured result and increases
  output volume. Use the hyperfart CLI for debug runs.
- `min-benchmarking-time`: hidden auto-run calibration option; MCP requires
  explicit `runs` so every benchmark has a predictable run count, and
  automatic selection is not exposed.
- Extra exporters (`--export-asciidoc`, `--export-csv`, `--export-markdown`,
  `--export-orgmode`): they write host files or extra stdout streams; the tool
  already returns the schema-2 JSON export, and `summarize` and `compare`
  derive tables from it. No host file writes are performed.

Review trigger: a concrete client or agent requirement for structured command
output, host export files, or multi-command comparison inside one tool call
that cannot be met through `shell` redirection, `compare`, or the hyperfart CLI,
or a change to the MCP benchmark result or transport contract. This disposition
is recorded as F32 in `docs/FINDINGS.md`.

#### Direct-mode invocation

The server spawns the sibling hyperfart executable directly as an argv array
with no shell:

```text
<hyperfart> --style none --export-json - --runs <R> --warmup <W>
  [--shell=<H>] [--env=<E>] [--metrics=<M>]
  [-L <name> <values>]...
  [-P <name> <min> <max>] [-D <step>]
  [--ignore-failure=<MODE>] [--command-name=<NAME>]
  [--prepare=<P>] [--setup=<S>] [--conclude=<C>] [--cleanup=<K>]
  -- <command>
```

`<hyperfart>` is resolved from the running `hyperfart-mcp` path: when `argv[0]`
contains `/`, the server uses the same directory with basename `hyperfart`;
when `argv[0]` has no `/`, it spawns `hyperfart` through `PATH` with
`posix_spawnp`. The server passes `--shell=<H>`, `--env=<E>`, and `--metrics=<M>` only when
supplied; when `shell` is omitted it passes no `-S` or `--shell` option, so
hyperfart's default direct mode applies. The optional pass-through values and
lifecycle values use the equals form so values starting with `-` remain values;
the command follows `--` as one argv element. Parameter options use separate
argv tokens: each list parameter adds `-L`, `<name>`, `<escaped values>` in
input order after `--metrics=<M>` and before the `--ignore-failure=<MODE>` and
`--command-name=<NAME>` options, and a range parameter adds `-P`, `<name>`,
`<min>`, `<max>` and, when supplied, `-D`, `<step>`; `--ignore-failure=<MODE>`
and `--command-name=<NAME>` precede lifecycle options when supplied. The server does not call `sh -c`,
`system`, `popen`, or string concatenation to build a shell command; hyperfart
itself interprets `--shell`, `--env`, and `--metrics`. Lifecycle options are
passed verbatim to hyperfart, whose CLI runs them through `sh`; unquoted shell
syntax in the main command is rejected by hyperfart's direct-mode guard when no
shell is selected. A command after `--` that starts with `-` is command text
rather than an option.

Hyperfart's stdin is `/dev/null`; stdout and stderr are captured through pipes
rather than inherited from MCP stdout or stderr, keeping protocol stdout clean.
Working directory and base environment are inherited from the MCP process;
`env` assignments are applied by hyperfart to the benchmarked child process.
Hyperfart
`--export-json -` writes one leading blank line, the schema-2 export document,
and one extra trailing newline. The server strips that transport wrapper,
parses the document with `mcp_json`, and requires a JSON object with numeric
`schema_version` equal to 2; on exit 0 the export document must be present or
the tool returns `benchmark_failed`. Capture limits are 4,194,304 bytes of
stdout and 65,536 bytes of stderr retained; exceeding either limit terminates
the process group and returns `benchmark_failed`. Error diagnostics use at
most the first 2,048 bytes of stderr with trailing whitespace trimmed.

#### Result shape and artifact resource

On success the result has `isError: false`, `resultType: "complete"`, and
`structuredContent` shaped as:

```json
{
  "metadata": {
    "command": "<verbatim command argument>",
    "runs": 1,
    "warmup": 0,
    "timeoutSeconds": 30,
    "parameters": [{"name": "...", "values": ["..."]}],
    "ignoreFailure": "all-non-zero",
    "commandName": "...",
    "prepare": "...",
    "setup": "...",
    "conclude": "...",
    "cleanup": "...",
    "elapsedSeconds": 0.012345,
    "hostLoad": {
      "source": "/proc/loadavg",
      "before": {"load1": 0.12, "load5": 0.34, "load15": 0.56, "running": 1, "total": 1234, "lastPid": 5678},
      "after": {"load1": 0.12, "load5": 0.34, "load15": 0.56, "running": 1, "total": 1234, "lastPid": 5679}
    }
  },
  "export": {"schema_version": 2, "...": "schema-2 export document"}
}
```

Optional lifecycle keys appear only when their argument was supplied. Optional
`shell`, `env`, and `metrics` keys also appear only when supplied and echo the
argument strings verbatim. Optional `parameters` echoes the validated parameter
list in input order in canonical form: list items are
`{"name":"...","values":[...]}` with unescaped original values, and range
items are `{"name":"...","min":"...","max":"..."[,"step":"..."]}`. Optional
`ignoreFailure` and `commandName` keys appear only when supplied and echo the
argument strings verbatim. Metadata
keys are emitted in the fixed order `command`, `runs`, `warmup`,
`timeoutSeconds`, `[shell]`, `[env]`, `[metrics]`, `[parameters]`,
`[ignoreFailure]`, `[commandName]`, `[prepare]`, `[setup]`, `[conclude]`,
`[cleanup]`, `elapsedSeconds`, `hostLoad`.
`elapsedSeconds` is the monotonic wall duration of the hyperfart spawn through
reap, finite and non-negative. `hostLoad.source` is `"/proc/loadavg"` when at
least one sample parsed, otherwise `null`; `before` and `after` are either the
six-field load sample object (`load1`, `load5`, `load15` numbers; `running`,
`total`, `lastPid` integers) or `null` when `/proc/loadavg` cannot be read or
parsed. `before` is captured after acquiring the mutex and before spawning
hyperfart; `after` is captured after hyperfart and its process group have been
cleaned up or reaped and before releasing the mutex. Host load is reported only
on successful results; error results keep the common error shape described
above.

With `parameters`, `export.results` has one entry per parameter combination in
hyperfart order: list values are innermost in CLI order with the last list
outermost, range values ascend, and decimal ranges preserve input scale. Each
result carries `parameters` mapping each name to `{"value":"<string>"}`,
`command` is the substituted command text, and hyperfart emits `name` and
`environment` when env, explicit name, or substitution rules require them.
Hyperfart substitutes `{name}` placeholders in env values, command text,
explicit command names, and lifecycle text per combination and emits the
substituted `environment` object where applicable. The wrapper
`structuredContent` stays `{metadata, export}`, and
`structuredContent.export` stays the schema-2 export document. With
`commandName`, hyperfart's explicit name is the base display name, substituted
per parameter combination with no env prefix, and export results emit `name`
when it differs from `command`; without it, existing env-prefix and command
naming behavior is unchanged. With `ignoreFailure`, accepted failures remain in
export `measurements` with the actual `exit_code` (or `128 + signal`), and
hyperfart's stderr warning `Warning: Ignoring non-zero exit code.` is not part
of the successful tool result; without `ignoreFailure`, a failing command
remains `benchmark_failed`.

`content` has two blocks in fixed order. The first is a text block whose `text`
is the compact JSON form of `structuredContent.metadata`. The second is an
embedded resource block:

```json
{"type":"resource","resource":{"uri":"hyperfart://result/benchmark/v1","mimeType":"application/json","text":"<schema-2 export document text>"}}
```

The benchmark result artifact URI is fixed as
`hyperfart://result/benchmark/v1`. It is embedded-only and is not listed by
`resources/list` or `resources/templates/list`; the server retains no artifact
store. `resources/read` on `hyperfart://result/benchmark/v1` returns `-32602`
with a message stating that benchmark result artifacts are embedded in tool
results only and cannot be recomputed statelessly. Existing `summarize` and
`compare` result URIs and static schema reads keep their behavior.

The static schema resource `hyperfart://schema/mcp-benchmark-result/v1`
(`mcp-benchmark-result-schema-v1`) describes the wrapper above. Its `metadata`
and `export` members are fully typed, and `export` reuses the schema-2 export
document rules with local `$defs` references at the wrapper root. Tool
`outputSchema` equals the parsed schema object; success `structuredContent`
validates against it, and `structuredContent.export` plus the embedded export
artifact validate against `hyperfart://schema/export-json/v2`.

#### Host benchmark mutex

The lock path is `<base>/hyperfart-mcp-<uid>-benchmark.lock`, where `<base>` is
the `TMPDIR` environment value when non-empty and otherwise `/tmp`, and `<uid>`
is the decimal real user id from `getuid()`. Doubled separators are
avoided. The server acquires the lock with
`open(path, O_CREAT|O_RDWR|O_CLOEXEC|O_NOFOLLOW, 0600)` and
`flock(fd, LOCK_EX|LOCK_NB)` before host-load capture and spawn, holds the
descriptor for the whole benchmark, and releases it with `close`/`flock` on
every path (success, timeout, spawn failure, malformed export, or lock setup
failure). The descriptor is close-on-exec so hyperfart does not inherit it.

Contention (`EWOULDBLOCK` or `EAGAIN`) returns `isError: true` with code
`benchmark_busy` and a message naming the lock path; no host-load capture or
spawn occurs. Other open or flock failures return `benchmark_failed` naming the
path and errno text. The lock has no stale-lock timestamp or PID heuristics:
`flock` is owned by the kernel and released when the holder exits or is killed,
so the lock file may remain as a 0-byte 0600 file and is reused. This mutex
coordinates `hyperfart-mcp` benchmark calls sharing the same user and `TMPDIR`
only; it does not coordinate with the `bin/hyperfart` CLI or external tools,
and a different `TMPDIR` or uid uses a different lock.

#### Wall timeout and process cleanup

`timeoutSeconds` bounds the single hyperfart invocation from immediately before
spawn through reap. The server spawns at most one hyperfart process per tool
call, so the per-invocation and total wall timeout are the same value (default
30 seconds, maximum 60 seconds). Hyperfart runs in its own process group whose
id equals the child pid, set with `posix_spawn` attributes
(`POSIX_SPAWN_SETPGROUP` with process group 0). The server uses `poll` and
nonblocking pipe reads while polling child exit against monotonic time so large
stdout does not deadlock; it does not use `posix_mod.run_prepared_command`,
which blocks in `wait4` without a timeout for the unchanged hyperfart CLI.

On timeout the server sends `SIGTERM` to the whole process group
(`kill(-pgid, SIGTERM)`), waits up to 500 ms while polling for exit, sends
`SIGKILL` to the group, and reaps hyperfart. It drains and closes the pipes,
ensures no descendants remain in that process group, and returns
`benchmark_timeout` with the timeout value in the message. On nonzero exit or
capture overflow the server also cleans remaining group members with
`SIGTERM`, a grace period, and `SIGKILL`. On exit 0, if members remain in the
process group, it sends `SIGKILL` to the remaining group before returning.
Descendants that call `setsid()` or `setpgid()` escape the group; this is an
explicit limit. A parent `SIGKILL` cannot run cleanup.

Spawn failure or wait or pipe failure returns `benchmark_failed` naming the
executable or error. On hyperfart exit code N other than 0 the message is
`hyperfart exited with status N: <stderr excerpt>`; signal termination includes
the signal number; exit 2 parse errors from hyperfart also use
`benchmark_failed` with the stderr excerpt. A benchmark command that exits
nonzero makes hyperfart exit 1 and follows the same `benchmark_failed` path
unless `ignoreFailure` accepts that exit code (or all non-zero exits); accepted
failures return success with the actual `exit_code` in each measurement.

Benchmark error results use the common tool error contract: `isError: true`,
`resultType: "complete"`,
`structuredContent: {"error":{"code":"<code>","message":"<diagnostic>"}}`,
and one text content block with compact JSON of that error object. Codes are
`invalid_arguments` for input schema, type, range, length, NUL, unknown-key,
missing `command` or `runs`, or `parameters` structural, type, empty, NUL,
over-limit, duplicate, conflict, and range/list mixing errors, or
`ignoreFailure` or `commandName` type, empty, NUL, or over-limit errors;
`benchmark_busy` when the host benchmark lock is held; `benchmark_timeout` when
wall timeout is reached and the process group is cleaned up; and
`benchmark_failed` for missing executable, spawn/wait/pipe/lock-open failure,
output cap exceeded, hyperfart rejection of invalid `shell`, `env`, `metrics`,
or `ignoreFailure` values, malformed parameter range bounds, non-positive
steps, or empty or oversized ranges, hyperfart's direct-mode shell-syntax guard
when no `shell` is selected, hyperfart nonzero or signal exit, or missing or
invalid schema-2 export output. Hyperfart validates `ignoreFailure` mode syntax
and its rejections (`Error: Could not read numeric integer argument to
'--ignore-failure': ...`) return `benchmark_failed` with the stderr excerpt,
not `invalid_arguments`. Hyperfart parameter rejections return `benchmark_failed`
with the stderr excerpt, not `invalid_arguments`. Protocol-level
`-32602` remains for missing or non-string tool name, unknown tool name, and a
present non-object `arguments` value; missing `arguments` or argument validation
errors return `invalid_arguments`.

## Resources

### Static schema resources

`resources/list` returns `{"resources": [...], "resultType": "complete"}` with
no `nextCursor`. It returns exactly three static schema resources; each entry
records `uri`, `name`, `title`, `description`, `mimeType: "application/json"`,
and the exact byte `size` of the returned document. `resources/templates/list`
returns `{"resourceTemplates": [], "resultType": "complete"}`.

The three static resources are, in fixed order:

- `hyperfart://schema/export-json/v2` (`export-json-schema-v2`): JSON Schema
  document for the hyperfart `--export-json` schema version 2 documented in
  `docs/output.md`.
- `hyperfart://schema/plot-summary/v1` (`plot-summary-schema-v1`): JSON Schema
  document for `hyperfart-plot --summary-json` schema
  `hyperfart-plot-summary/v1` documented in `docs/usage.md`.
- `hyperfart://schema/mcp-benchmark-result/v1`
  (`mcp-benchmark-result-schema-v1`): JSON Schema document for the benchmark
  tool `structuredContent` wrapper defined above.

The documents follow the field rules in `docs/output.md` and `docs/usage.md`;
this page does not restate those rules. All documents are deterministic and
ASCII, and `resources/read` returns the exact text whose byte length appears as
`size` in `resources/list`. The measured sizes are 5,387 bytes for the export
schema, 4,502 bytes for the plot summary schema, and 8,826 bytes for the
benchmark result schema; `test/test_hyperfart_mcp.py` asserts each size equals
the returned text byte length.

### Result artifact resources

Result artifact resources use stateless recomputable URIs; the server holds no
in-memory or session artifact storage and writes no temporary files. Canonical
forms are:

- `hyperfart://result/summarize/v1?file=<pct1>[&file=<pct2>...][&metric=<pct>]`
- `hyperfart://result/compare/v1?file=<pct1>&file=<pct2>[&file=...][&metric=<pct>]`

`<pct>` is RFC 3986 percent-encoding of UTF-8 bytes: only `A-Z`, `a-z`, `0-9`,
`-`, `.`, `_`, and `~` remain literal; all other bytes are encoded as uppercase
`%XX`, including `/`, spaces, `&`, `=`, `?`, `#`, `%`, and non-ASCII bytes. The
`metric` parameter appears only when the argument was supplied. `file`
parameters stay in input order.

An artifact resource is the tool result's embedded resource content. For
`summarize` and `compare`, its URI identifies the tool, input paths, and
optional metric; it is stateless and recomputable while the referenced input
files remain unchanged. No server-side artifact registry exists. The
`benchmark` tool uses the fixed embedded-only URI
`hyperfart://result/benchmark/v1`; `resources/read` on that URI returns
`-32602` stating that benchmark result artifacts are embedded in tool results
only and cannot be recomputed statelessly.

`resources/read` accepts canonical result artifact URIs by decoding and
validating the arguments, reading the referenced files, and recomputing the
artifact. It returns
`{"contents":[{"uri":<uri>,"mimeType":"application/json","text":<artifact>}],"resultType":"complete"}`.
If the URI is malformed (bad prefix, bad percent escape, unknown or duplicate
key, missing or empty `file`, wrong file count, empty `metric`) or recomputation
fails (missing, unreadable, oversized, or invalid input, or metric or command
mismatch), `resources/read` returns JSON-RPC `-32602` with `Invalid params: ...`
naming the reason. Unknown static or result URIs remain `-32602`. Since
recomputation depends on the input files, `resources/read` can return changed
content or fail after an input file changes or is removed after the tool call.
The URI returned in a tool result is accepted by `resources/read` in the same
server process and returns the same artifact text when inputs are unchanged.

## Unsupported methods

`initialize` is rejected with `-32022` and data containing `supported:
["2026-07-28"]` plus `requested` when the request supplies a protocol version
string in `params.protocolVersion` or
`params._meta["io.modelcontextprotocol/protocolVersion"]`. This matches the
stateless server and client scenarios in `test/client.test.ts`.

`ping`, `prompts/*`, `subscriptions/listen`, notifications, and unknown methods
return `-32601`. This server sends a JSON-RPC error with `id: null` for a
notification (a message without an `id`), which is local policy for this
server.

`subscriptions/listen` is a recorded non-goal for `hyperfart-mcp` on the
stateless `2026-07-28` surface. Sources checked: the local
`@earendil-works/pi-mcp` 1.12.0 client exposes `listen()` as an opt-in request
(`src/client.ts:617-634`, `README.md` line 65); the local
`@earendil-works/pi-coding-agent` 1.12.0 runtime calls
`watchToolChanges(client)` only when
`client.protocolVersion === STATELESS_PROTOCOL_VERSION` and
`client.serverCapabilities?.tools?.listChanged`
(`packages/coding-agent/src/extensions/mcp/runtime.ts:437-439`), and
`watchToolChanges` calls `client.listen({toolsListChanged: true})`;
`hyperfart-mcp` `server/discover` returns `capabilities`
`{"tools":{},"resources":{}}` without `tools.listChanged`,
`prompts.listChanged`, `resources.listChanged`, or `resources.subscribe`, and
the server retains no state between requests and sends no notifications. The
official `2026-07-28` specification document and conformance suite are not
present locally (see the Reference basis and scope section).
The server keeps returning `-32601` for `subscriptions/listen` and implements
no speculative streams, acknowledgements, or subscription state. Review
trigger: a current client opens `subscriptions/listen` to `hyperfart-mcp`
without a server-advertised `tools.listChanged`, `prompts.listChanged`,
`resources.listChanged`, or `resources.subscribe`; or `hyperfart-mcp` begins
advertising such a capability or sending notifications; or an obtainable
official `2026-07-28` specification or conformance suite requires the method
from every server. On any trigger, reopen F31 and implement bounded support.

## Implementation status and non-goals

The server implements the full stateless `2026-07-28` surface:

1. Protocol core and read-only discovery: `bin/hyperfart-mcp`, build and
   install integration, runtime dependency gate coverage, stdio framing,
   `server/discover`, `tools/list`, `tools/call list_metrics`, static schema
   resources, annotation hints, tests, and documentation.
2. `summarize` and `compare` tools: pure `src/plot_json.f90` and
   `src/plot_stats.f90` reuse through `src/mcp_plot_tools.f90`, typed output
   schemas, result artifact URIs and `resources/read` recomputation, tests,
   and documentation.
3. `benchmark` tool: spawning `bin/hyperfart`, host benchmark mutex, bounded
   wall time, host-load capture, safety guards, tests, and documented limits.

All four tools are implemented: `list_metrics`, `summarize`, `compare`, and
`benchmark`. All benchmark options `shell`, `env`, `metrics`, `parameters`,
`ignoreFailure`, and `commandName` are implemented, with no benchmark options
deferred. `subscriptions/listen` is a recorded non-goal for `hyperfart-mcp`
retained as `-32601`; see the Unsupported methods section for the decision,
sources checked, and review trigger recorded as F31 in `docs/FINDINGS.md`.
The remaining benchmark options are documented non-goals with reasons and a
review trigger recorded as F32 in `docs/FINDINGS.md`. `test/leak_audit.sh` runs five
Valgrind Memcheck `hyperfart-mcp` cases through the normal argv path: two
protocol lines (`server/discover` and `tools/list`), `tools/call list_metrics`,
`tools/call summarize` on the schema-2 `summary.json` fixture, `tools/call
compare` on the schema-2 `summary.json` and `summary2.json` fixtures, and
`tools/call benchmark` with `command: "true"`, `runs: 1`, `warmup: 0`,
`timeoutSeconds: 5`, `shell: "none"`, `env: "HF_MCP_LEAK_AUDIT={n}"`,
`metrics: "time"`, `parameters: [{"name":"n","values":["1"]}]`,
`ignoreFailure: "all-non-zero"`, and `commandName: "leak-audit"` under
`TMPDIR` set to the temporary work directory. Each case uses the `2026-07-28`
protocol version and `leak-audit` client metadata from the stdio framing
section and checks exit 0, zero lost bytes in zero blocks, matching open and
inherited descriptor counts, zero memcheck errors, and expected stdout response
markers. `make test` invokes `sh test/leak_audit.sh ./bin/hyperfart
./bin/hyperfart-plot ./bin/hyperfart-mcp`; the suite runs 34 cases (11
`hyperfart`, 18 `hyperfart-plot`, 5 `hyperfart-mcp`) and measured 10.53 s on the
current tree in one run on the Linux x86_64 host with Valgrind 3.28.1.
`parameters` supports list and range validation, list escaping, `-L`/`-P`/`-D`
argv construction, metadata echo, and multi-result export tests.
`ignoreFailure` and `commandName` pass `--ignore-failure=<MODE>` and
`--command-name=<NAME>` through with validation, metadata echo,
accepted-failure exit-code tests, and placeholder substitution tests. All four
tools are implemented and no benchmark options remain deferred; the remaining
benchmark options (`style`, `output`, `show-output`, multiple commands,
`debug-mode`, `min-benchmarking-time`, and extra exporters) are documented
non-goals in the benchmark section, recorded as F32 in `docs/FINDINGS.md`,
with reasons and review trigger. `subscriptions/listen` remains retained as
`-32601` and is recorded as F31 in `docs/FINDINGS.md`.
