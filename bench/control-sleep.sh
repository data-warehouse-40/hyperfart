#!/bin/sh
set -eu

HYPERFART=${HYPERFART:-./bin/hyperfart}
HYPERFINE=${HYPERFINE:-hyperfine}
REF_TIMER_SRC=${REF_TIMER_SRC:-bench/ref_timer.c}

if [ ! -x "$HYPERFART" ] && ! command -v "$HYPERFART" >/dev/null 2>&1; then
    echo "control-sleep: HYPERFART binary not found or not executable: $HYPERFART" >&2
    exit 1
fi
if [ -x "$HYPERFART" ]; then
    HYPERFART_BIN=$HYPERFART
else
    HYPERFART_BIN=$(command -v "$HYPERFART")
fi

if [ ! -x "$HYPERFINE" ] && ! command -v "$HYPERFINE" >/dev/null 2>&1; then
    echo "control-sleep: HYPERFINE binary not found: $HYPERFINE" >&2
    exit 1
fi
if [ -x "$HYPERFINE" ]; then
    HYPERFINE_BIN=$HYPERFINE
else
    HYPERFINE_BIN=$(command -v "$HYPERFINE")
fi

if [ ! -f "$REF_TIMER_SRC" ]; then
    echo "control-sleep: reference timer source not found: $REF_TIMER_SRC" >&2
    exit 1
fi

tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf "$tmpdir"' 0 1 2 15

REF_TIMER="$tmpdir/ref_timer"
if ! gcc -O2 -Wall -Wextra "$REF_TIMER_SRC" -o "$REF_TIMER"; then
    echo "control-sleep: failed to compile reference timer: $REF_TIMER_SRC" >&2
    exit 1
fi

print_environment() {
    trial=$1
    echo "=== Section 1: Environment (trial $trial) ==="
    echo "utc_timestamp: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "uname_srmo: $(uname -srmo)"
    echo "cpu_model: $(awk -F': ' '/^model name/ {print $2; exit}' /proc/cpuinfo)"
    echo "nproc: $(nproc)"
    echo "gfortran_version: $(gfortran --version | head -n 1)"
    echo "gcc_version: $(gcc --version | head -n 1)"
    echo "hyperfine_version: $("$HYPERFINE_BIN" --version)"
    echo "hyperfart_version: $("$HYPERFART_BIN" --version)"
    echo "uptime_before: $(uptime)"
    echo "hyperfart_binary: $HYPERFART_BIN"
    echo "hyperfart_sha256: $(sha256sum "$HYPERFART_BIN" | awk '{print $1}')"
    echo "hyperfine_binary: $HYPERFINE_BIN"
    echo "hyperfine_sha256: $(sha256sum "$HYPERFINE_BIN" | awk '{print $1}')"
    echo "ref_timer_binary: $REF_TIMER"
    echo "ref_timer_sha256: $(sha256sum "$REF_TIMER" | awk '{print $1}')"
}

run_hyperfart_block() {
    trial=$1
    workload=$2
    position=$3
    echo "--- block: trial $trial workload: $workload position: $position tool: hyperfart ---"
    "$HYPERFART_BIN" --runs 20 --warmup 2 "$workload"
}

run_hyperfine_block() {
    trial=$1
    workload=$2
    position=$3
    csv=$4
    echo "--- block: trial $trial workload: $workload position: $position tool: hyperfine ---"
    "$HYPERFINE_BIN" --runs 20 --warmup 2 --export-csv "$csv" "$workload"
    echo "hyperfine_csv:"
    cat "$csv"
}

for trial in 1 2 3; do
    echo "##### trial $trial #####"

    print_environment "$trial"

    for workload in "sleep 0.05" "sleep 0.10"; do
        echo "=== Trial $trial workload: $workload ==="

        run_hyperfart_block "$trial" "$workload" A
        run_hyperfine_block "$trial" "$workload" B "$tmpdir/hyperfine-t${trial}-B.csv"
        run_hyperfine_block "$trial" "$workload" C "$tmpdir/hyperfine-t${trial}-C.csv"
        run_hyperfart_block "$trial" "$workload" D

        if [ "$workload" = "sleep 0.05" ]; then
            echo "--- block: trial $trial workload: $workload position: R1 tool: ref_timer waitpid ---"
            "$REF_TIMER" waitpid 2 20 sleep 0.05
            echo "--- block: trial $trial workload: $workload position: R2 tool: ref_timer wait4 ---"
            "$REF_TIMER" wait4 2 20 sleep 0.05
        fi
    done

    echo "--- Section 1: Environment end (trial $trial) ---"
    echo "utc_timestamp_end: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "uptime_after: $(uptime)"
done
