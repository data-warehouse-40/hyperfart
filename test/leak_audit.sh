#!/bin/sh
set -u

BIN=${1:-./bin/hyperfart}
PLOT_BIN=${2:-./bin/hyperfart-plot}
MCP_BIN=${3:-./bin/hyperfart-mcp}
failures=0
total_cases=0
hyperfart_cases=0
plot_cases=0
mcp_cases=0

if ! command -v valgrind >/dev/null 2>&1; then
    printf 'skip: leak audit (valgrind not found)\n'
    exit 0
fi

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    failures=$((failures + 1))
}

check_binary() {
    label=$1
    path=$2
    if [ ! -e "$path" ]; then
        fail "$label binary missing: $path"
        return 1
    fi
    if [ ! -f "$path" ]; then
        fail "$label binary not a regular file: $path"
        return 1
    fi
    if [ ! -r "$path" ]; then
        fail "$label binary unreadable: $path"
        return 1
    fi
    if [ ! -x "$path" ]; then
        fail "$label binary not executable: $path"
        return 1
    fi
    return 0
}

if ! check_binary hyperfart "$BIN"; then
    printf 'FAILED: leak audit cannot run hyperfart\n' >&2
    exit 1
fi
if ! check_binary hyperfart-plot "$PLOT_BIN"; then
    printf 'FAILED: leak audit cannot run hyperfart-plot\n' >&2
    exit 1
fi
if ! check_binary hyperfart-mcp "$MCP_BIN"; then
    printf 'FAILED: leak audit cannot run hyperfart-mcp\n' >&2
    exit 1
fi

work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT

write_fixture() {
    path=$1
    if ! cat >"$path"; then
        fail "could not create fixture $path"
        exit 1
    fi
    if [ ! -s "$path" ]; then
        fail "fixture is empty: $path"
        exit 1
    fi
}

write_fixture "$work/summary.json" <<'JSON'
{
  "schema_version": 2,
  "metadata": {
    "hyperfine_version": "2.0.0",
    "start_time": "2026-01-01T00:00:00Z",
    "extra": {"enabled": true, "missing": null}
  },
  "primary_metric": "time_wall_clock",
  "results": [
    {
      "command": "echo alpha",
      "name": "alpha",
      "parameters": {"size": {"value": 10}},
      "measurements": [
        {"time_wall_clock": {"value": 1.0, "unit": "second"}},
        {"time_wall_clock": {"value": 3.0, "unit": "second"}},
        {"time_wall_clock": {"value": 2.0, "unit": "second"}}
      ]
    },
    {
      "command": "echo beta",
      "name": "beta",
      "parameters": {"size": {"value": 20}},
      "measurements": [
        {"time_wall_clock": {"value": 4.0, "unit": "second"}},
        {"time_wall_clock": {"value": 6.0, "unit": "second"}},
        {"time_wall_clock": {"value": 5.0, "unit": "second"}}
      ]
    },
    {
      "command": "echo gamma",
      "name": "gamma",
      "parameters": {"size": {"value": 30}},
      "measurements": [
        {"time_wall_clock": {"value": 7.0, "unit": "second"}},
        {"time_wall_clock": {"value": 9.0, "unit": "second"}},
        {"time_wall_clock": {"value": 8.0, "unit": "second"}}
      ]
    }
  ]
}
JSON

write_fixture "$work/summary2.json" <<'JSON'
{
  "schema_version": 2,
  "metadata": {
    "hyperfine_version": "2.0.0",
    "start_time": "2026-01-01T00:00:00Z"
  },
  "primary_metric": "time_wall_clock",
  "results": [
    {
      "command": "echo alpha",
      "name": "alpha",
      "parameters": {"size": {"value": 10}},
      "measurements": [
        {"time_wall_clock": {"value": 1.5, "unit": "second"}},
        {"time_wall_clock": {"value": 3.5, "unit": "second"}},
        {"time_wall_clock": {"value": 2.5, "unit": "second"}}
      ]
    },
    {
      "command": "echo beta",
      "name": "beta",
      "parameters": {"size": {"value": 20}},
      "measurements": [
        {"time_wall_clock": {"value": 4.5, "unit": "second"}},
        {"time_wall_clock": {"value": 6.5, "unit": "second"}},
        {"time_wall_clock": {"value": 5.5, "unit": "second"}}
      ]
    },
    {
      "command": "echo gamma",
      "name": "gamma",
      "parameters": {"size": {"value": 30}},
      "measurements": [
        {"time_wall_clock": {"value": 7.5, "unit": "second"}},
        {"time_wall_clock": {"value": 9.5, "unit": "second"}},
        {"time_wall_clock": {"value": 8.5, "unit": "second"}}
      ]
    }
  ]
}
JSON

write_fixture "$work/param.json" <<'JSON'
{
  "schema_version": 2,
  "metadata": {"hyperfine_version": "2.0.0"},
  "primary_metric": "time_wall_clock",
  "results": [
    {
      "command": "echo p10",
      "name": "p10",
      "parameters": {"size": {"value": 10}},
      "measurements": [
        {"time_wall_clock": {"value": 1.0, "unit": "second"}},
        {"time_wall_clock": {"value": 3.0, "unit": "second"}}
      ]
    },
    {
      "command": "echo p20",
      "name": "p20",
      "parameters": {"size": {"value": 20}},
      "measurements": [
        {"time_wall_clock": {"value": 2.0, "unit": "second"}},
        {"time_wall_clock": {"value": 4.0, "unit": "second"}}
      ]
    },
    {
      "command": "echo p30",
      "name": "p30",
      "parameters": {"size": {"value": 30}},
      "measurements": [
        {"time_wall_clock": {"value": 3.0, "unit": "second"}},
        {"time_wall_clock": {"value": 5.0, "unit": "second"}}
      ]
    }
  ]
}
JSON

write_fixture "$work/multi-metric.json" <<'JSON'
{
  "schema_version": 2,
  "metadata": {"hyperfine_version": "2.0.0"},
  "primary_metric": "time_wall_clock",
  "results": [
    {
      "command": "echo multi-a",
      "measurements": [
        {
          "time_wall_clock": {"value": 1.0, "unit": "second"},
          "memory_peak_resident": {"value": 1048576.0, "unit": "byte"}
        },
        {
          "time_wall_clock": {"value": 3.0, "unit": "second"},
          "memory_peak_resident": {"value": 2097152.0, "unit": "byte"}
        }
      ]
    },
    {
      "command": "echo multi-b",
      "measurements": [
        {
          "time_wall_clock": {"value": 2.0, "unit": "second"},
          "memory_peak_resident": {"value": 3145728.0, "unit": "byte"}
        },
        {
          "time_wall_clock": {"value": 4.0, "unit": "second"},
          "memory_peak_resident": {"value": 4194304.0, "unit": "byte"}
        }
      ]
    }
  ]
}
JSON

write_fixture "$work/malformed.json" <<'JSON'
{"schema_version": 2, "metadata": {
JSON

write_fixture "$work/unsupported.json" <<'JSON'
{
  "schema_version": 3,
  "metadata": {"hyperfine_version": "2.0.0"},
  "primary_metric": "time_wall_clock",
  "results": []
}
JSON

check_valgrind_result() {
    label=$1
    expected=$2
    rc=$3
    log=$4

    case_ok=1
    if [ "$rc" -ne "$expected" ]; then
        fail "$label: exit $rc (expected $expected)"
        case_ok=0
    fi

    if grep -q 'All heap blocks were freed -- no leaks are possible' "$log"; then
        all_freed=1
    else
        all_freed=0
        for kind in "definitely lost" "indirectly lost" "possibly lost"; do
            line=$(grep -E "==[0-9]+== +$kind:" "$log" | tail -1)
            if [ -z "$line" ]; then
                fail "$label: missing '$kind' summary"
                case_ok=0
                continue
            fi
            bytes=$(printf '%s\n' "$line" | sed -E 's/.*lost: *([0-9,]+) bytes.*/\1/; s/,//g')
            blocks=$(printf '%s\n' "$line" | sed -E 's/.* in ([0-9,]+) blocks.*/\1/; s/,//g')
            if [ "$bytes" != "0" ] || [ "$blocks" != "0" ]; then
                fail "$label: $kind $bytes bytes in $blocks blocks"
                case_ok=0
            fi
        done
    fi

    fd_line=$(grep -E 'FILE DESCRIPTORS:' "$log" | tail -1)
    if [ -z "$fd_line" ]; then
        fail "$label: missing FILE DESCRIPTORS summary"
        case_ok=0
    else
        open_fds=$(printf '%s\n' "$fd_line" | sed -E 's/.*FILE DESCRIPTORS: *([0-9]+) open.*/\1/')
        inherited_fds=$(printf '%s\n' "$fd_line" | sed -E 's/.*\(([0-9]+) inherited\).*/\1/')
        if [ "$open_fds" != "$inherited_fds" ]; then
            fail "$label: $open_fds open descriptors ($inherited_fds inherited)"
            case_ok=0
        fi
        if grep -q 'Open file descriptor' "$log"; then
            fail "$label: newly opened descriptor listed at exit"
            case_ok=0
        fi
    fi

    if ! grep -q 'ERROR SUMMARY: 0 errors from 0 contexts' "$log"; then
        fail "$label: memcheck errors reported"
        case_ok=0
    fi

    if [ "$case_ok" -eq 0 ]; then
        tail -30 "$log" >&2
        return 1
    fi
    return 0
}

# run_case <group> <binary> <label> <expected_exit_code> [args...]
run_case() {
    group=$1
    bin_path=$2
    label=$3
    expected=$4
    shift 4
    total_cases=$((total_cases + 1))
    if [ "$group" = "hyperfart" ]; then
        hyperfart_cases=$((hyperfart_cases + 1))
    else
        plot_cases=$((plot_cases + 1))
    fi
    log="$work/$label.valgrind.log"
    out="$work/$label.stdout"
    err="$work/$label.stderr"
    valgrind --tool=memcheck --leak-check=full --show-leak-kinds=all \
        --track-fds=yes --error-exitcode=99 --log-file="$log" \
        "$bin_path" "$@" >"$out" 2>"$err"
    rc=$?

    if check_valgrind_result "$label" "$expected" "$rc" "$log"; then
        printf 'ok: leak audit %s (leaks 0, fds %s/%s)\n' "$label" "$open_fds" "$inherited_fds"
    fi
}

# run_mcp_case <label> <expected_exit_code> <request_file> <stdout_marker>...
run_mcp_case() {
    label=$1
    expected=$2
    input=$3
    shift 3
    total_cases=$((total_cases + 1))
    mcp_cases=$((mcp_cases + 1))
    log="$work/$label.valgrind.log"
    out="$work/$label.stdout"
    err="$work/$label.stderr"
    TMPDIR="$work" valgrind --tool=memcheck --leak-check=full --show-leak-kinds=all \
        --track-fds=yes --error-exitcode=99 --log-file="$log" \
        "$MCP_BIN" <"$input" >"$out" 2>"$err"
    rc=$?

    if ! check_valgrind_result "$label" "$expected" "$rc" "$log"; then
        return
    fi
    marker_ok=1
    line_count=$(grep -c . "$out")
    complete_count=$(grep -c '"resultType":"complete"' "$out")
    if [ "$line_count" -eq 0 ] || [ "$complete_count" -ne "$line_count" ]; then
        fail "$label: missing complete resultType on every response line"
        marker_ok=0
    fi
    for marker in "$@"; do
        if ! grep -Fq "$marker" "$out"; then
            fail "$label: missing stdout marker: $marker"
            marker_ok=0
        fi
    done
    if [ "$marker_ok" -eq 0 ]; then
        tail -30 "$out" >&2
        return
    fi
    printf 'ok: leak audit %s (leaks 0, fds %s/%s)\n' "$label" "$open_fds" "$inherited_fds"
}

run_case hyperfart "$BIN" version 0 --version
run_case hyperfart "$BIN" help 0 --help
run_case hyperfart "$BIN" direct 0 --runs 1 true
run_case hyperfart "$BIN" exports 0 --runs 1 \
    --export-json "$work/a.json" --export-csv "$work/a.csv" \
    --export-markdown "$work/a.md" --export-asciidoc "$work/a.adoc" \
    --export-orgmode "$work/a.org" true
run_case hyperfart "$BIN" counters 0 --metrics all --runs 1 --export-json "$work/m.json" true
run_case hyperfart "$BIN" shell 0 -S --runs 1 --export-json "$work/s.json" 'sleep 0.05'
run_case hyperfart "$BIN" lifecycle 0 --runs 1 --setup true --prepare true --conclude true \
    --cleanup true true
run_case hyperfart "$BIN" scan 0 -P n 1 3 --runs 1 --export-csv "$work/p.csv" true
run_case hyperfart "$BIN" validation 2 --runs 0 true
run_case hyperfart "$BIN" export-error 1 --export-json "$work/missing/x.json" --runs 1 true
run_case hyperfart "$BIN" debug-error 1 --debug-mode -r 1 badcmd

run_case plot "$PLOT_BIN" plot-version 0 --version
run_case plot "$PLOT_BIN" plot-help 0 --help
run_case plot "$PLOT_BIN" plot-summary 0 "$work/summary.json"
run_case plot "$PLOT_BIN" plot-summary-json 0 --summary-json "$work/summary-out.json" "$work/summary.json"
run_case plot "$PLOT_BIN" plot-multi-metric 0 --metric time_wall_clock --metric memory_peak_resident --percentiles --summary-json "$work/multi-metric-out.json" "$work/multi-metric.json"
run_case plot "$PLOT_BIN" plot-histogram 0 --histogram "$work/summary.json"
run_case plot "$PLOT_BIN" plot-progression 0 --progression "$work/summary.json"
run_case plot "$PLOT_BIN" plot-whisker-sort 0 --whisker --sort-by median "$work/summary.json"
run_case plot "$PLOT_BIN" plot-percentiles 0 --percentiles "$work/summary.json"
run_case plot "$PLOT_BIN" plot-comparison 0 --comparison \
    "$work/summary.json" "$work/summary2.json"
run_case plot "$PLOT_BIN" plot-parametrized 0 --parametrized "$work/param.json"
run_case plot "$PLOT_BIN" plot-svg 0 --svg "$work/chart.svg" "$work/summary.json"
run_case plot "$PLOT_BIN" plot-html 0 --html "$work/chart.html" "$work/summary.json"
run_case plot "$PLOT_BIN" plot-invalid-option 2 --no-such-option
run_case plot "$PLOT_BIN" plot-invalid-value 2 --bins 0 "$work/summary.json"
run_case plot "$PLOT_BIN" plot-missing-file 1 "$work/does-not-exist.json"
run_case plot "$PLOT_BIN" plot-malformed-json 1 "$work/malformed.json"
run_case plot "$PLOT_BIN" plot-unsupported-schema 1 "$work/unsupported.json"

write_fixture "$work/mcp-protocol.jsonl" <<'JSON'
{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"leak-audit","version":"1.0.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"leak-audit","version":"1.0.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
JSON
write_fixture "$work/mcp-list.jsonl" <<'JSON'
{"jsonrpc":"2.0","id":"list","method":"tools/call","params":{"name":"list_metrics","_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"leak-audit","version":"1.0.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
JSON
write_fixture "$work/mcp-summarize.jsonl" <<JSON
{"jsonrpc":"2.0","id":"summarize","method":"tools/call","params":{"name":"summarize","arguments":{"files":["$work/summary.json"]},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"leak-audit","version":"1.0.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
JSON
write_fixture "$work/mcp-compare.jsonl" <<JSON
{"jsonrpc":"2.0","id":"compare","method":"tools/call","params":{"name":"compare","arguments":{"files":["$work/summary.json","$work/summary2.json"]},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"leak-audit","version":"1.0.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
JSON
write_fixture "$work/mcp-benchmark.jsonl" <<'JSON'
{"jsonrpc":"2.0","id":"bench","method":"tools/call","params":{"name":"benchmark","arguments":{"command":"true","runs":1,"warmup":0,"timeoutSeconds":5,"shell":"none","env":"HF_MCP_LEAK_AUDIT={n}","metrics":"time","parameters":[{"name":"n","values":["1"]}],"ignoreFailure":"all-non-zero","commandName":"leak-audit"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"leak-audit","version":"1.0.0"},"io.modelcontextprotocol/clientCapabilities":{}}}}
JSON

run_mcp_case mcp-protocol 0 "$work/mcp-protocol.jsonl" '"id":1,' '"id":2,'
run_mcp_case mcp-list 0 "$work/mcp-list.jsonl" '"name":"time_wall_clock"'
run_mcp_case mcp-summarize 0 "$work/mcp-summarize.jsonl" 'hyperfart-plot-summary/v1' '"isError":false'
run_mcp_case mcp-compare 0 "$work/mcp-compare.jsonl" 'comparison' 'hyperfart-plot-summary/v1' '"isError":false'
run_mcp_case mcp-benchmark 0 "$work/mcp-benchmark.jsonl" 'hyperfart://result/benchmark/v1' '"schema_version":2'

if [ "$failures" -gt 0 ]; then
    printf 'FAILED: %d leak audit assertion(s) over %d case(s) (%d hyperfart cases, %d hyperfart-plot cases, %d hyperfart-mcp cases)\n' \
        "$failures" "$total_cases" "$hyperfart_cases" "$plot_cases" "$mcp_cases" >&2
    exit 1
fi
printf 'passed: leak audit (%d hyperfart cases, %d hyperfart-plot cases, %d hyperfart-mcp cases)\n' \
    "$hyperfart_cases" "$plot_cases" "$mcp_cases"
