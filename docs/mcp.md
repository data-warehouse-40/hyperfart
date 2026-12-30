# MCP server

`bin/hyperfart-mcp` is a stateless Model Context Protocol (MCP) stdio server for
hyperfart metric and schema discovery. The binary is written in Fortran and
links only the existing libc, GNU Fortran runtime, and loader dependencies. It
does not invoke Python, shells, or other external commands.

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

`make build` produces `bin/hyperfart-mcp` from `src/hyperfart_mcp.f90` and the
pure JSON helper module `src/mcp_json.f90` with the existing `FFLAGS`. The
binary links the existing `src/metrics.f90` module object for the metric names,
labels, units, and kinds. `make install` installs `$(PREFIX)/bin/hyperfart-mcp`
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
- `instructions`: a string describing read-only metric and schema discovery
- `resultType`: `"complete"`
- `_meta`: `{"io.modelcontextprotocol/serverInfo": {"name": "hyperfart-mcp", "version": "0.1.0"}}`

## Tools

### list_metrics

`tools/list` returns one tool named `list_metrics` with `title`
`"List metrics"`. Its `inputSchema` is an object with no properties,
`additionalProperties: false`, and no required properties. Its `outputSchema`
describes `structuredContent.metrics` as an array of objects with required
`name`, `label`, `unit`, and `kind` strings; `kind` is one of `time`, `memory`,
or `counter`. Its `annotations` are `title: "List metrics"`, `readOnlyHint:
true`, `destructiveHint: false`, `idempotentHint: true`, and `openWorldHint:
false`. The result has `resultType: "complete"` and no `nextCursor`.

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

## Resources

`resources/list` returns `{"resources": [...], "resultType": "complete"}` with
no `nextCursor`. Each entry records `uri`, `name`, `title`, `description`,
`mimeType: "application/json"`, and the exact byte `size` of the returned
document. `resources/templates/list` returns
`{"resourceTemplates": [], "resultType": "complete"}` in this increment.

`resources/read` takes `params.uri` and returns
`{"contents": [{"uri": ..., "mimeType": "application/json", "text": ...}], "resultType": "complete"}`.
The result satisfies `validateReadResourceResult` in `src/client.ts` (a
string `uri` plus `text` or `blob`). An unknown URI, missing `uri`, or
non-string `uri` returns `-32602`.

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
`size` in `resources/list`. On the current tree the measured sizes are 5,387
bytes for the export schema and 4,502 bytes for the plot summary schema;
`test/test_hyperfart_mcp.py` asserts each size equals the returned text byte
length.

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

1. Protocol core and read-only discovery (this increment): `bin/hyperfart-mcp`,
   build/install integration, runtime dependency gate coverage, stdio framing,
   `server/discover`, `tools/list`, `tools/call list_metrics`, static schema
   resources, annotation hints, tests, and documentation.
2. `summarize` and `compare` tools linking pure `src/plot_json.f90` and
   `src/plot_stats.f90`, typed output schemas, result artifact resources, tests,
   and documentation.
3. `benchmark` tool spawning `bin/hyperfart`, host benchmark mutex, bounded wall
   time, host-load capture, safety guards, tests, and documented limits.

Man page, shell completions, leak-audit cases, and `subscriptions/listen`
support remain later work unless a later increment includes them. This
increment does not implement the second or third increment.
