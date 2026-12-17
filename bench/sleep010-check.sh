#!/bin/sh
set -eu

HYPERFART=${HYPERFART:-./bin/hyperfart}
HYPERFINE=${HYPERFINE:-hyperfine}

if [ ! -x "$HYPERFART" ] && ! command -v "$HYPERFART" >/dev/null 2>&1; then
    echo "sleep010-check: HYPERFART binary not found or not executable: $HYPERFART" >&2
    exit 1
fi
if [ -x "$HYPERFART" ]; then
    HYPERFART_BIN=$HYPERFART
else
    HYPERFART_BIN=$(command -v "$HYPERFART")
fi

if [ ! -x "$HYPERFINE" ] && ! command -v "$HYPERFINE" >/dev/null 2>&1; then
    echo "sleep010-check: HYPERFINE binary not found: $HYPERFINE" >&2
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

run_hyperfart_block() {
    trial=$1
    position=$2
    echo "--- block: trial $trial workload: sleep 0.10 tool: hyperfart position: $position ---"
    "$HYPERFART_BIN" --runs 20 --warmup 2 'sleep 0.10'
}

run_hyperfine_block() {
    trial=$1
    position=$2
    csv=$tmp/hyperfine-t${trial}.csv
    echo "--- block: trial $trial workload: sleep 0.10 tool: hyperfine position: $position ---"
    "$HYPERFINE_BIN" --runs 20 --warmup 2 --export-csv "$csv" 'sleep 0.10'
    echo "hyperfine_csv:"
    cat "$csv"
}

for trial in $(seq 1 "${TRIALS:-3}"); do
    echo "##### trial $trial #####"

    print_environment "$trial"

    echo "=== Sleep 0.10 alternating check (trial $trial) ==="
    if [ $((trial % 2)) -eq 1 ]; then
        run_hyperfart_block "$trial" A
        run_hyperfine_block "$trial" B
    else
        run_hyperfine_block "$trial" A
        run_hyperfart_block "$trial" B
    fi

    echo "--- Section 1: Environment end (trial $trial) ---"
    echo "utc_timestamp_end: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "uptime_after: $(uptime)"
done
