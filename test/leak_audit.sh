#!/bin/sh
set -u

BIN=${1:-./bin/hyperfart}
failures=0
cases=0

if ! command -v valgrind >/dev/null 2>&1; then
    printf 'skip: leak audit (valgrind not found)\n'
    exit 0
fi

work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    failures=$((failures + 1))
}

# run_case <label> <expected_exit_code> [args...]
run_case() {
    label=$1
    expected=$2
    shift 2
    cases=$((cases + 1))
    log="$work/$label.valgrind.log"
    out="$work/$label.stdout"
    err="$work/$label.stderr"
    valgrind --tool=memcheck --leak-check=full --show-leak-kinds=all \
        --track-fds=yes --error-exitcode=99 --log-file="$log" \
        "$BIN" "$@" >"$out" 2>"$err"
    rc=$?

    if [ "$rc" -ne "$expected" ]; then
        fail "$label: exit $rc (expected $expected)"
        tail -20 "$log" >&2
        return
    fi

    case_ok=1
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
    else
        printf 'ok: leak audit %s (leaks 0, fds %s/%s)\n' "$label" "$open_fds" "$inherited_fds"
    fi
}

run_case version 0 --version
run_case help 0 --help
run_case direct 0 --runs 1 true
run_case exports 0 --runs 1 \
    --export-json "$work/a.json" --export-csv "$work/a.csv" \
    --export-markdown "$work/a.md" --export-asciidoc "$work/a.adoc" \
    --export-orgmode "$work/a.org" true
run_case counters 0 --metrics all --runs 1 --export-json "$work/m.json" true
run_case shell 0 -S --runs 1 --export-json "$work/s.json" 'sleep 0.05'
run_case lifecycle 0 --runs 1 --setup true --prepare true --conclude true \
    --cleanup true true
run_case scan 0 -P n 1 3 --runs 1 --export-csv "$work/p.csv" true
run_case validation 2 --runs 0 true
run_case export-error 1 --export-json "$work/missing/x.json" --runs 1 true
run_case debug-error 1 --debug-mode -r 1 badcmd

if [ "$failures" -gt 0 ]; then
    printf 'FAILED: %d leak audit assertion(s) over %d case(s)\n' "$failures" "$cases" >&2
    exit 1
fi
printf 'passed: leak audit (%d cases)\n' "$cases"
