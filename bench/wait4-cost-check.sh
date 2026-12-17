#!/bin/sh
set -eu

HYPERFART=${HYPERFART:-./bin/hyperfart}
OLD_HYPERFART=${OLD_HYPERFART:-/tmp/opencode/hyperfart-130a9c41}
HYPERFINE=${HYPERFINE:-hyperfine}

EXPECTED_NEW_SHA=2743a8937825db97c314ee2d1d7a6caa5de73afd19683b3fc6ad1a0e18e0fef3
EXPECTED_NEW_SIZE=445144
EXPECTED_OLD_SHA=130a9c411f15ddffae8720b81b781ab639e04ed0f3a1a291a87b2ae1ec7ecb24
EXPECTED_OLD_SIZE=424008

resolve_binary() {
    candidate=$1
    name=$2
    if [ -x "$candidate" ]; then
        printf '%s\n' "$candidate"
        return 0
    fi
    if command -v "$candidate" >/dev/null 2>&1; then
        command -v "$candidate"
        return 0
    fi
    echo "wait4-cost-check: $name binary not found or not executable: $candidate" >&2
    return 1
}

verify_binary() {
    path=$1
    name=$2
    expected_sha=$3
    expected_size=$4
    actual_sha=$(sha256sum "$path" | awk '{print $1}')
    actual_size=$(stat -c %s "$path")
    if [ "$actual_sha" != "$expected_sha" ] || [ "$actual_size" != "$expected_size" ]; then
        echo "wait4-cost-check: $name binary mismatch: $path" >&2
        echo "  expected sha256=$expected_sha size=$expected_size" >&2
        echo "  actual   sha256=$actual_sha size=$actual_size" >&2
        return 1
    fi
}

NEW_BIN=$(resolve_binary "$HYPERFART" "current") || exit 1
OLD_BIN=$(resolve_binary "$OLD_HYPERFART" "old") || exit 1
HYPERFINE_BIN=$(resolve_binary "$HYPERFINE" "hyperfine") || exit 1

verify_binary "$NEW_BIN" "current" "$EXPECTED_NEW_SHA" "$EXPECTED_NEW_SIZE" || exit 1
verify_binary "$OLD_BIN" "old" "$EXPECTED_OLD_SHA" "$EXPECTED_OLD_SIZE" || exit 1
if [ ! -x "$HYPERFINE_BIN" ]; then
    echo "wait4-cost-check: hyperfine binary not executable: $HYPERFINE_BIN" >&2
    exit 1
fi

tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' 0 1 2 15

print_environment() {
    echo "=== Environment ==="
    echo "utc_timestamp: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "uname_srmo: $(uname -srmo)"
    echo "cpu_model: $(awk -F': ' '/^model name/ {print $2; exit}' /proc/cpuinfo)"
    echo "nproc: $(nproc)"
    echo "gfortran_version: $(gfortran --version | head -n 1)"
    echo "hyperfine_version: $("$HYPERFINE_BIN" --version)"
    echo "hyperfine_binary: $HYPERFINE_BIN"
    echo "hyperfine_sha256: $(sha256sum "$HYPERFINE_BIN" | awk '{print $1}')"
    echo "hyperfine_size_bytes: $(stat -c %s "$HYPERFINE_BIN")"
    echo "current_binary: $NEW_BIN"
    echo "current_sha256: $(sha256sum "$NEW_BIN" | awk '{print $1}')"
    echo "current_size_bytes: $(stat -c %s "$NEW_BIN")"
    echo "old_binary: $OLD_BIN"
    echo "old_sha256: $(sha256sum "$OLD_BIN" | awk '{print $1}')"
    echo "old_size_bytes: $(stat -c %s "$OLD_BIN")"
    echo "uptime_before: $(uptime)"
}

print_environment

for trial in 1 2 3; do
    case "$trial" in
        1) order="A B C" ;;
        2) order="C B A" ;;
        3) order="B A C" ;;
    esac
    echo "##### trial $trial #####"
    echo "trial $trial utc_timestamp: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "trial $trial uptime_before: $(uptime)"
    echo "trial $trial order: $order"

    set --
    for config in $order; do
        case "$config" in
            A) set -- "$@" "$OLD_BIN --runs 50 /bin/true" ;;
            B) set -- "$@" "$NEW_BIN --runs 50 /bin/true" ;;
            C) set -- "$@" "$NEW_BIN --metrics time_wall_clock --runs 50 /bin/true" ;;
        esac
    done

    csv="$tmp/wait4-cost-t${trial}.csv"
    echo "trial $trial hyperfine_table:"
    "$HYPERFINE_BIN" --warmup 0 --runs 20 --export-csv "$csv" "$@"
    echo "trial $trial hyperfine_csv:"
    cat "$csv"
    echo "trial $trial hyperfine_csv_rows:"
    sed -n '2,$p' "$csv"
    echo "trial $trial utc_timestamp_end: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    echo "trial $trial uptime_after: $(uptime)"
done
