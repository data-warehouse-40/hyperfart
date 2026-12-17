#!/bin/sh
set -eu

HYPERFART=${HYPERFART:-./bin/hyperfart}
HYPERFINE=${HYPERFINE:-hyperfine}

if [ ! -x "$HYPERFART" ] && ! command -v "$HYPERFART" >/dev/null 2>&1; then
    echo "scoreboard: HYPERFART binary not found or not executable: $HYPERFART" >&2
    exit 1
fi
if [ -x "$HYPERFART" ]; then
    HYPERFART_BIN=$HYPERFART
else
    HYPERFART_BIN=$(command -v "$HYPERFART")
fi

if [ ! -x "$HYPERFINE" ] && ! command -v "$HYPERFINE" >/dev/null 2>&1; then
    echo "scoreboard: HYPERFINE binary not found: $HYPERFINE" >&2
    exit 1
fi
if [ -x "$HYPERFINE" ]; then
    HYPERFINE_BIN=$HYPERFINE
else
    HYPERFINE_BIN=$(command -v "$HYPERFINE")
fi

tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf "$tmpdir"' 0 1 2 15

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
    echo "hyperfart_library_count: $(ldd "$HYPERFART_BIN" | wc -l | tr -d ' ')"
    echo "hyperfart_ldd:"
    ldd "$HYPERFART_BIN"
    echo "hyperfine_binary: $HYPERFINE_BIN"
    echo "hyperfine_sha256: $(sha256sum "$HYPERFINE_BIN" | awk '{print $1}')"
    echo "hyperfine_size_bytes: $(stat -c %s "$HYPERFINE_BIN")"
    echo "hyperfine_library_count: $(ldd "$HYPERFINE_BIN" | wc -l | tr -d ' ')"
    echo "hyperfine_ldd:"
    ldd "$HYPERFINE_BIN"
}

for trial in 1 2 3; do
    echo "##### trial $trial #####"

    print_environment "$trial"

    echo "=== Section 2: Startup (trial $trial) ==="
    "$HYPERFINE_BIN" --warmup 10 --runs 50 "$HYPERFART --version" "$HYPERFINE --version"

    echo "=== Section 3: Tool overhead (trial $trial) ==="
    "$HYPERFINE_BIN" --warmup 0 --runs 20 \
        "$HYPERFART --runs 50 /bin/true" \
        "$HYPERFINE --runs 50 --warmup 0 /bin/true"

    echo "=== Section 4: Known-duration statistics (trial $trial) ==="
    for workload in "sleep 0.05" "sleep 0.10"; do
        echo "--- workload: $workload (trial $trial) ---"
        echo "hyperfart_report:"
        "$HYPERFART_BIN" --runs 20 --warmup 2 "$workload"
        csv="$tmpdir/hyperfine-$workload.csv"
        echo "hyperfine_table:"
        "$HYPERFINE_BIN" --runs 20 --warmup 2 --export-csv "$csv" "$workload"
        echo "hyperfine_csv:"
        cat "$csv"
    done

    echo "--- Section 1: Environment end (trial $trial) ---"
    echo "utc_timestamp_end: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "uptime_after: $(uptime)"
done
