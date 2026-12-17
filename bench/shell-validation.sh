#!/bin/sh
set -eu

HYPERFART=${HYPERFART:-./bin/hyperfart}
HYPERFINE=${HYPERFINE:-hyperfine}

if [ ! -x "$HYPERFART" ] && ! command -v "$HYPERFART" >/dev/null 2>&1; then
    echo "shell-validation: HYPERFART binary not found or not executable: $HYPERFART" >&2
    exit 1
fi
if [ -x "$HYPERFART" ]; then
    HYPERFART_BIN=$HYPERFART
else
    HYPERFART_BIN=$(command -v "$HYPERFART")
fi

if [ ! -x "$HYPERFINE" ] && ! command -v "$HYPERFINE" >/dev/null 2>&1; then
    echo "shell-validation: HYPERFINE binary not found: $HYPERFINE" >&2
    exit 1
fi
if [ -x "$HYPERFINE" ]; then
    HYPERFINE_BIN=$HYPERFINE
else
    HYPERFINE_BIN=$(command -v "$HYPERFINE")
fi

tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' 0 1 2 15

print_environment() {
    trial=$1
    echo "=== Section 1: Environment (trial $trial) ==="
    echo "utc_timestamp: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "uname_srmo: $(uname -srmo)"
    echo "cpu_model: $(awk -F': ' '/^model name/ {print $2; exit}' /proc/cpuinfo)"
    echo "nproc: $(nproc)"
    echo "gfortran_version: $(gfortran --version | head -n 1)"
    echo "hyperfine_version: $("$HYPERFINE_BIN" --version)"
    echo "hyperfart_version: $("$HYPERFART_BIN" --version)"
    echo "uptime_before: $(uptime)"
    echo "hyperfart_binary: $HYPERFART_BIN"
    echo "hyperfart_sha256: $(sha256sum "$HYPERFART_BIN" | awk '{print $1}')"
    echo "hyperfart_size_bytes: $(stat -c %s "$HYPERFART_BIN")"
    echo "hyperfine_binary: $HYPERFINE_BIN"
    echo "hyperfine_sha256: $(sha256sum "$HYPERFINE_BIN" | awk '{print $1}')"
    echo "hyperfine_size_bytes: $(stat -c %s "$HYPERFINE_BIN")"
}

for trial in 1 2 3; do
    echo "##### trial $trial #####"

    print_environment "$trial"

    echo "=== Shell validation (trial $trial, 20 runs, 2 warmup) ==="

    echo "--- block: trial $trial workload: sleep 0.1 tool: hyperfart shell: direct ---"
    "$HYPERFART_BIN" --runs 20 --warmup 2 'sleep 0.1'

    echo "--- block: trial $trial workload: sleep 0.1 tool: hyperfart shell: -S ---"
    "$HYPERFART_BIN" -S --runs 20 --warmup 2 'sleep 0.1'

    echo "--- block: trial $trial workload: sleep 0.1 tool: hyperfine shell: direct ---"
    csv="$tmp/hyperfine-t${trial}-direct.csv"
    "$HYPERFINE_BIN" --runs 20 --warmup 2 --export-csv "$csv" 'sleep 0.1'
    echo "hyperfine_csv:"
    cat "$csv"

    echo "--- block: trial $trial workload: sleep 0.1 tool: hyperfine shell: -S ---"
    csv="$tmp/hyperfine-t${trial}-shell.csv"
    "$HYPERFINE_BIN" -S --runs 20 --warmup 2 --export-csv "$csv" 'sleep 0.1'
    echo "hyperfine_csv:"
    cat "$csv"

    echo "--- block: trial $trial workload: /bin/sh -c true tool: hyperfine shell: direct ---"
    csv="$tmp/hyperfine-t${trial}-spawn.csv"
    "$HYPERFINE_BIN" --runs 20 --warmup 2 --export-csv "$csv" '/bin/sh -c true'
    echo "hyperfine_csv:"
    cat "$csv"

    echo "--- Section 1: Environment end (trial $trial) ---"
    echo "utc_timestamp_end: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "uptime_after: $(uptime)"
done
