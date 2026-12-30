# MCP server

`bin/hyperfart-mcp` is a stateless Model Context Protocol (MCP) stdio server for
hyperfart metric, schema, and export summary and comparison discovery. The
binary is written in Fortran and links only the existing libc, GNU Fortran
runtime, and loader dependencies. It does not invoke Python, shells, or other
external commands.

## Reference basis and scope

The hyperfart repository contains no MCP wire specification. The named local
reference is the `@earendil-works/pi-mcp` package:

- source and tests at `/home/hakim/Projects/ai/references/pi-latest/packages/mcp`
  (`package.json` version `1.10.0`)
- installed version `1.12.0` source and documentation at
  `/home/hakim/.pi/agent/install/releases/1.12.0/node_modules/@earendil-works/pi-mcp`

The files used for this increment are `src/protocol/types.ts`,
`src/protocol/stateless.ts`, `src/protocol/jsonrpc.ts`, `src/protocol/content.ts`,
`src/client.ts` (`validateDiscoverResult`, `validateListPage`,
`validateReadResourceResult`, `validateCallToolResult`),
`src/transports/lines.ts`, `test/client.test.ts` (stateless scenarios from line
349 onward), `packages/coding-agent/docs/mcp.md`, and
`packages/coding-agent/test/mcp-conformance/README.md`.

The official MCP `2026-07-28` specification document and the conformance suite
`@modelcontextprotocol/conformance@0.2.0-alpha.11` are not present locally. This
increment covers the stateless `2026-07-28` surface exercised by the cited local
reference tests. It makes no claim of full official conformance.

The server speaks revision `2026-07-28` only. It has no `initialize` handshake,
no session, no `notifications/initialized`, and no `ping`; clients use
`server/discover` for discovery and ping. The server retains no state between
requests.

## Build, install, and command line

`make build` produces `bin/hyperfart-mcp` from `src/hyperfart_mcp.f90`, the pure
JSON helper module `src/mcp_json.f90`, and the pure analysis and summary JSON
module `src/mcp_plot_tools.f90` with the existing `FFLAGS`. The binary links the
existing `src/metrics.f90` module object and the pure plot modules
`src/plot_json.f90`, `src/plot_stats.f90`, `src/statistics.f90`, and
`src/outliers.f90`. It does not link `src/plot_render.f90` or
`src/hyperfart_plot.f90`. `make install` installs `$(PREFIX)/bin/hyperfart-mcp`
with mode 0755. This increment adds no man page or shell completions.

- `--version` prints `hyperfart-mcp 0.1.0` and exits 0.
- `--help` prints usage and exits 0.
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
in this increment and does not emit `-32021`.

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
- `instructions`: a string describing read-only metric, export summary, and
  schema discovery
- `resultType`: `"complete"`
- `_meta`: `{"io.modelcontextprotocol/serverInfo": {"name": "hyperfart-mcp", "version": "0.1.0"}}`

## Tools

`tools/list` returns three tools in fixed order: `list_metrics`, `summarize`,
and `compare`.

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
input paths because `--benchmark-names` is not supported in this increment.

All inputs must select the same metric and have the same command count and
display names in order; otherwise the tool returns `isError: true` with code
`incompatible_inputs`. The artifact validates against
`hyperfart://schema/plot-summary/v1` and is semantically identical to the plot
CLI comparison summary document.

### Output schemas

Both `summarize` and `compare` declare `outputSchema` equal to the parsed JSON
object of the `hyperfart://schema/plot-summary/v1` document. The existing schema
resource is unchanged. The success output schema applies to `isError: false`
results; error results use the separate `structuredContent.error` shape defined
above.

## Resources

### Static schema resources

`resources/list` returns `{"resources": [...], "resultType": "complete"}` with
no `nextCursor`. It returns exactly two static schema resources; each entry
records `uri`, `name`, `title`, `description`, `mimeType: "application/json"`,
and the exact byte `size` of the returned document. `resources/templates/list`
returns `{"resourceTemplates": [], "resultType": "complete"}` in this increment.

The two static resources are:

- `hyperfart://schema/export-json/v2` (`export-json-schema-v2`): JSON Schema
  document for the hyperfart `--export-json` schema version 2 documented in
  `docs/output.md`.
- `hyperfart://schema/plot-summary/v1` (`plot-summary-schema-v1`): JSON Schema
  document for `hyperfart-plot --summary-json` schema
  `hyperfart-plot-summary/v1` documented in `docs/usage.md`.

The documents follow the field rules in `docs/output.md` and `docs/usage.md`;
this page does not restate those rules. Both documents are deterministic and
ASCII, and `resources/read` returns the exact text whose byte length appears as
`size` in `resources/list`. The measured sizes are 5,387 bytes for the export
schema and 4,502 bytes for the plot summary schema;
`test/test_hyperfart_mcp.py` asserts each size equals the returned text byte
length.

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

An artifact resource is the tool result's embedded resource content. Its URI
identifies the tool, input paths, and optional metric; it is stateless and
recomputable while the referenced input files remain unchanged. No server-side
artifact registry exists.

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
increment.

## Increment split and deferred work

The MCP work is split into three sequential increments:

1. Protocol core and read-only discovery (implemented): `bin/hyperfart-mcp`,
   build and install integration, runtime dependency gate coverage, stdio
   framing, `server/discover`, `tools/list`, `tools/call list_metrics`, static
   schema resources, annotation hints, tests, and documentation.
2. `summarize` and `compare` tools (implemented in this increment): pure
   `src/plot_json.f90` and `src/plot_stats.f90` reuse through
   `src/mcp_plot_tools.f90`, typed output schemas, result artifact URIs and
   `resources/read` recomputation, tests, and documentation.
3. `benchmark` tool spawning `bin/hyperfart`, host benchmark mutex, bounded wall
   time, host-load capture, safety guards, tests, and documented limits
   (deferred).

Man page, shell completions, leak-audit cases, and `subscriptions/listen`
support remain later work and are deferred beyond this increment. This
increment does not implement increment 3 or the deferred items.
