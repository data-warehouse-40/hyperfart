#!/bin/sh
set -u

BIN=${1:-./bin/hyperfart}
failures=0

pass() {
    printf 'ok: %s\n' "$1"
}

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    failures=$((failures + 1))
}

check_eq() {
    label=$1
    expected=$2
    actual=$3
    if [ "$expected" = "$actual" ]; then
        pass "$label"
    else
        fail "$label (expected [$expected], got [$actual])"
    fi
}

# --version prints exact text and exits 0
version_out=$("$BIN" --version 2>/dev/null)
version_rc=$?
check_eq "--version exit code" 0 "$version_rc"
check_eq "--version output" "hyperfart 0.1.0" "$version_out"

# --help exits 0 and prints usage
help_out=$("$BIN" --help 2>/dev/null)
help_rc=$?
check_eq "--help exit code" 0 "$help_rc"
case "$help_out" in
    *"Usage: hyperfart"*) pass "--help prints usage" ;;
    *) fail "--help prints usage" ;;
esac

# unknown option: exit 2, message on stderr
err=$("$BIN" --bogus true 2>&1 >/dev/null)
rc=$?
check_eq "unknown option exit code" 2 "$rc"
if [ -n "$err" ]; then pass "unknown option writes stderr"; else fail "unknown option writes stderr"; fi

# missing option value: exit 2
"$BIN" --runs >/dev/null 2>&1
check_eq "missing --runs value exit code" 2 "$?"
"$BIN" -r >/dev/null 2>&1
check_eq "missing -r value exit code" 2 "$?"

# runs must be >= 1
"$BIN" --runs 0 true >/dev/null 2>&1
check_eq "runs 0 exit code" 2 "$?"

# no command: exit 2
"$BIN" >/dev/null 2>&1
check_eq "no command exit code" 2 "$?"

# failing command: exit 1 and stderr message
err=$("$BIN" 'false' 2>&1 >/dev/null)
rc=$?
check_eq "false command exit code" 1 "$rc"
if [ -n "$err" ]; then pass "false command writes stderr"; else fail "false command writes stderr"; fi

# successful benchmark: exit 0, report heading, table, retained lines, mean in range
out=$("$BIN" --runs 5 -w 1 'sleep 0.05' 2>/dev/null)
rc=$?
check_eq "benchmark exit code" 0 "$rc"
if printf '%s\n' "$out" | grep -Fq 'Benchmark 1: sleep 0.05 (5 runs)'; then
    pass "benchmark prints benchmark heading"
else
    fail "benchmark prints benchmark heading"
fi
if printf '%s\n' "$out" | grep -Eq "^Outliers: Wall Time [0-9]+, Memory [0-9]+$"; then
    pass "benchmark prints retained Outliers line with reference labels"
else
    fail "benchmark prints retained Outliers line with reference labels"
fi
if printf '%s\n' "$out" | grep -Eq '^Wall Time$|^Benchmark 1: sleep 0.05 \(5 runs\)$'; then
    pass "benchmark prints table heading"
else
    fail "benchmark prints table heading"
fi
if printf '%s\n' "$out" | grep -Eq '^                mean     ±       σ          min     …     max$'; then
    pass "benchmark prints reference table header"
else
    fail "benchmark prints reference table header"
fi
if printf '%s\n' "$out" | grep -Eq '^  Wall Time +[0-9]+\.[0-9] (ns|µs|ms|s|min|h) '; then
    pass "benchmark wall table row has unit and precision"
else
    fail "benchmark wall table row has unit and precision"
fi
mean=$(printf '%s\n' "$out" | python3 -c '
import re, sys
unit = {"ns": 1e-9, "µs": 1e-6, "us": 1e-6, "ms": 1e-3, "s": 1.0, "min": 60.0, "h": 3600.0}
for line in sys.stdin:
    if line.startswith("  Wall Time"):
        match = re.search(r"([0-9.]+)\s*(ns|µs|us|ms|s|min|h)\b", line)
        if match:
            print(float(match.group(1)) * unit[match.group(2)])
        break
')
if awk -v m="$mean" 'BEGIN { exit !(m + 0 >= 0.045 && m + 0 <= 10.0) }'; then
    pass "benchmark mean in [0.045, 10] (mean=$mean)"
else
    fail "benchmark mean in [0.045, 10] (mean=$mean)"
fi

# two commands: second mean greater than first
# 0.45 s separation with 10 runs tolerates host-load outliers
out=$("$BIN" --runs 10 'sleep 0.05' 'sleep 0.50' 2>/dev/null)
rc=$?
check_eq "two-command exit code" 0 "$rc"
set -- $(printf '%s\n' "$out" | python3 -c '
import re, sys
unit = {"ns": 1e-9, "µs": 1e-6, "us": 1e-6, "ms": 1e-3, "s": 1.0, "min": 60.0, "h": 3600.0}
for line in sys.stdin:
    if line.startswith("  Wall Time"):
        match = re.search(r"([0-9.]+)\s*(ns|µs|us|ms|s|min|h)\b", line)
        if match:
            print(float(match.group(1)) * unit[match.group(2)])
')
first=${1:-0}
second=${2:-0}
if awk -v a="$first" -v b="$second" 'BEGIN { exit !(b + 0 > a + 0) }'; then
    pass "two-command second mean > first (first=$first second=$second)"
else
    fail "two-command second mean > first (first=$first second=$second)"
fi

# environment inheritance checks
env_out=$(HYPERFART_TEST_ENV=hyperfart-env-value "$BIN" --show-output --runs 1 \
    '/usr/bin/printenv HYPERFART_TEST_ENV' 2>/dev/null)
env_rc=$?
if [ "$env_rc" -eq 0 ] && printf '%s\n' "$env_out" | grep -Fxq 'hyperfart-env-value'; then
    pass "environment passes HYPERFART_TEST_ENV to child"
else
    fail "environment passes HYPERFART_TEST_ENV to child (exit $env_rc)"
fi

path_out=$("$BIN" --show-output --runs 1 '/usr/bin/printenv PATH' 2>/dev/null)
path_rc=$?
path_line=$(printf '%s\n' "$path_out" | sed -n '1p')
if [ "$path_rc" -eq 0 ] && [ "$path_line" = "${PATH:-}" ]; then
    pass "environment passes PATH to child"
else
    fail "environment passes PATH to child (exit $path_rc, got [$path_line])"
fi

if [ "${HOME+x}" = x ]; then
    home_out=$("$BIN" --show-output --runs 1 '/usr/bin/printenv HOME' 2>/dev/null)
    home_rc=$?
    home_line=$(printf '%s\n' "$home_out" | sed -n '1p')
    if [ "$home_rc" -eq 0 ] && [ "$home_line" = "$HOME" ]; then
        pass "environment passes HOME to child"
    else
        fail "environment passes HOME to child (exit $home_rc, got [$home_line])"
    fi
else
    printf 'skip: HOME unset in test environment\n'
fi

unset HYPERFART_TEST_ABSENT
absent_err=$("$BIN" --runs 1 '/usr/bin/printenv HYPERFART_TEST_ABSENT' \
    2>&1 >/dev/null)
absent_rc=$?
if [ "$absent_rc" -eq 1 ] && [ -n "$absent_err" ]; then
    pass "missing environment variable stays absent in child"
else
    fail "missing environment variable stays absent in child (exit $absent_rc)"
fi

# export checks
tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf "$tmpdir"' 0 1 2 15

# Compare wait4's result with getrusage(RUSAGE_SELF) from the same child.
"$BIN" --runs 1 --export-json "$tmpdir/rss.json" \
    "python3 test/rss_reference.py '$tmpdir/rss.txt'" >/dev/null 2>"$tmpdir/rss.err"
rss_rc=$?
if [ "$rss_rc" -eq 0 ] && python3 - "$tmpdir/rss.json" "$tmpdir/rss.txt" <<'PY'
import json
import sys

with open(sys.argv[1]) as handle:
    measurement = json.load(handle)['results'][0]['measurements'][0]
actual = measurement['memory_peak_resident']['value']
with open(sys.argv[2]) as handle:
    reference = int(handle.read())
if reference < 64 * 1024 * 1024:
    raise SystemExit('RSS reference too small: %d bytes' % reference)
if abs(actual - reference) > max(8 * 1024 * 1024, reference * 0.15):
    raise SystemExit('RSS mismatch: wait4=%r bytes getrusage=%d bytes' % (actual, reference))
print('RSS: wait4=%d bytes getrusage=%d bytes' % (actual, reference))
PY
then
    pass "peak RSS bytes match child getrusage reference"
else
    fail "peak RSS bytes match child getrusage reference (exit $rss_rc)"
fi

export_out=$("$BIN" --runs 2 --warmup 1 \
    --export-json "$tmpdir/out.json" \
    --export-csv "$tmpdir/out.csv" \
    --export-markdown "$tmpdir/out.md" \
    'sleep 0.01' 'sleep 0.02' 2>"$tmpdir/export.err")
export_rc=$?
check_eq "export two-command exit code" 0 "$export_rc"
if printf '%s\n' "$export_out" | grep -Fq 'Benchmark 1: sleep 0.01 (2 runs)' && \
   printf '%s\n' "$export_out" | grep -Fq 'Benchmark 2: sleep 0.02 (2 runs)'; then
    pass "export report still printed"
else
    fail "export report still printed"
fi

if python3 - "$tmpdir/out.json" "$(uname -s)" "$(uname -m)" <<'PY'
import datetime
import json
import math
import sys

path, expected_os, expected_arch = sys.argv[1:4]
with open(path, newline='') as handle:
    doc = json.load(handle)
if list(doc.keys()) != ['schema_version', 'metadata', 'primary_metric', 'results']:
    raise SystemExit('top-level keys differ: %r' % (list(doc.keys()),))
if doc['schema_version'] != 2:
    raise SystemExit('schema_version is not 2')
metadata = doc['metadata']
if set(metadata.keys()) != {'hyperfart_version', 'start_time', 'platform'}:
    raise SystemExit('metadata keys differ: %r' % (sorted(metadata.keys()),))
if metadata['hyperfart_version'] != '0.1.0':
    raise SystemExit('hyperfart_version differs')
start_time = metadata['start_time']
try:
    stamp = datetime.datetime.strptime(start_time, '%Y-%m-%dT%H:%M:%SZ').replace(
        tzinfo=datetime.timezone.utc)
except ValueError as exc:
    raise SystemExit('start_time format invalid: %s' % exc)
now = datetime.datetime.now(datetime.timezone.utc)
if abs((now - stamp).total_seconds()) > 120:
    raise SystemExit('start_time outside 120 seconds of now')
platform = metadata['platform']
if set(platform.keys()) != {'os', 'architecture'}:
    raise SystemExit('platform keys differ: %r' % (sorted(platform.keys()),))
if platform.get('os') != expected_os:
    raise SystemExit('platform.os differs: %r' % (platform.get('os'),))
if platform.get('architecture') != expected_arch:
    raise SystemExit('platform.architecture differs: %r' % (platform.get('architecture'),))
if doc['primary_metric'] != 'time_wall_clock':
    raise SystemExit('primary_metric differs')
base_names = ['time_wall_clock', 'time_cpu', 'time_user', 'time_system',
              'memory_peak_resident']
counter_names = ['cpu_cycles', 'instructions', 'cache_references',
                 'cache_misses', 'branch_misses']
metric_names = base_names + counter_names
time_metrics = {'time_wall_clock', 'time_cpu', 'time_user', 'time_system'}
results = doc['results']
if [entry['command'] for entry in results] != ['sleep 0.01', 'sleep 0.02']:
    raise SystemExit('result commands differ')
for result in results:
    if list(result.keys()) != ['command', 'measurements', 'summary']:
        raise SystemExit('result keys differ')
    measurements = result['measurements']
    if len(measurements) != 2:
        raise SystemExit('measurement count is not 2')
    samples = {name: [] for name in metric_names}
    present_counters = None
    for measurement in measurements:
        keys = list(measurement.keys())
        if keys[-1] != 'exit_code':
            raise SystemExit('measurement keys differ: %r' % (keys,))
        metric_keys = keys[:-1]
        if metric_keys[:5] != base_names:
            raise SystemExit('measurement base keys differ: %r' % (metric_keys,))
        counters = metric_keys[5:]
        if counters != [name for name in counter_names if name in counters]:
            raise SystemExit('measurement counter keys differ: %r' % (counters,))
        if present_counters is None:
            present_counters = set(counters)
        elif set(counters) != present_counters:
            raise SystemExit('measurement counter presence differs across runs')
        for name in base_names:
            metric = measurement[name]
            if list(metric.keys()) != ['value', 'unit']:
                raise SystemExit('%s keys differ' % name)
            expected_unit = 'second' if name in time_metrics else 'byte'
            if metric['unit'] != expected_unit:
                raise SystemExit('%s unit is not %s' % (name, expected_unit))
            value = metric['value']
            if not isinstance(value, (int, float)):
                raise SystemExit('%s value is not numeric' % name)
            if name == 'time_wall_clock' and value <= 0:
                raise SystemExit('time_wall_clock value is not positive')
            if name in time_metrics and value < 0:
                raise SystemExit('%s value is negative' % name)
            if name == 'memory_peak_resident' and value <= 0:
                raise SystemExit('memory_peak_resident value is not positive')
            samples[name].append(float(value))
        for name in counters:
            metric = measurement[name]
            if list(metric.keys()) != ['value']:
                raise SystemExit('counter %s keys differ: %r' % (name, list(metric.keys())))
            value = metric['value']
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise SystemExit('counter %s value is not a nonnegative integer: %r' % (name, value))
            samples[name].append(float(value))
        if measurement['exit_code'] != 0:
            raise SystemExit('exit_code is not 0')
    for measurement in measurements:
        cpu = measurement['time_cpu']['value']
        user = measurement['time_user']['value']
        system = measurement['time_system']['value']
        if not math.isclose(float(cpu), float(user) + float(system),
                            rel_tol=1e-9, abs_tol=1e-12):
            raise SystemExit('time_cpu is not time_user + time_system')
    summary = result['summary']
    summary_keys = list(summary.keys())
    if summary_keys != sorted(summary_keys):
        raise SystemExit('summary keys are not alphabetical: %r' % (summary_keys,))
    summary_counters = [name for name in counter_names if name in summary]
    if set(summary_counters) != (present_counters or set()):
        raise SystemExit('summary counter completion differs: %r vs %r' % (
            summary_counters, present_counters))
    if set(summary_keys) != set(base_names) | set(summary_counters):
        raise SystemExit('summary metric set differs: %r' % (summary_keys,))
    expected_keys = {'unit', 'count', 'mean', 'stddev', 'median', 'min', 'max'}
    for name in base_names:
        metric_summary = summary[name]
        if set(metric_summary.keys()) != expected_keys:
            raise SystemExit('summary keys differ for %s: %r' % (
                name, sorted(metric_summary.keys())))
        expected_unit = 'second' if name in time_metrics else 'byte'
        if metric_summary['unit'] != expected_unit:
            raise SystemExit('summary unit differs for %s' % name)
        if metric_summary['count'] != 2:
            raise SystemExit('summary count differs for %s' % name)
        if metric_summary['stddev'] is None:
            raise SystemExit('stddev is null for count 2 (%s)' % name)
        values = samples[name]
        mean = sum(values) / len(values)
        ordered = sorted(values)
        median = (ordered[0] + ordered[1]) / 2.0
        stddev = math.sqrt(sum((value - mean) ** 2 for value in values) / (len(values) - 1))
        for field, expected in [('mean', mean), ('stddev', stddev), ('median', median),
                                ('min', min(values)), ('max', max(values))]:
            actual = metric_summary[field]
            if not isinstance(actual, (int, float)):
                raise SystemExit('summary %s is not numeric for %s' % (field, name))
            if not math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12):
                raise SystemExit('summary %s mismatch for %s: %r vs %r' % (
                    field, name, actual, expected))
    for name in summary_counters:
        metric_summary = summary[name]
        if set(metric_summary.keys()) != {'count', 'mean', 'stddev', 'median', 'min', 'max'}:
            raise SystemExit('counter summary keys differ for %s: %r' % (
                name, sorted(metric_summary.keys())))
        if metric_summary['count'] != 2 or metric_summary['stddev'] is None:
            raise SystemExit('counter summary count/stddev differs for %s' % name)
        values = samples[name]
        mean = sum(values) / len(values)
        if not math.isclose(metric_summary['mean'], mean, rel_tol=1e-9, abs_tol=1e-12):
            raise SystemExit('counter summary mean mismatch for %s' % name)
PY
then
    pass "export JSON structure and values"
else
    fail "export JSON structure and values"
fi

if python3 - "$tmpdir/out.csv" "$tmpdir/out.json" <<'PY'
import csv
import json
import math
import sys

csv_path, json_path = sys.argv[1:3]
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
header = ['command',
          'time_wall_clock_unit', 'time_wall_clock_mean',
          'time_wall_clock_stddev', 'time_wall_clock_median',
          'time_wall_clock_min', 'time_wall_clock_max',
          'memory_peak_resident_unit', 'memory_peak_resident_mean',
          'memory_peak_resident_stddev', 'memory_peak_resident_median',
          'memory_peak_resident_min', 'memory_peak_resident_max']
if not rows or rows[0] != header:
    raise SystemExit('CSV header differs: %r' % (rows[0] if rows else None,))
if len(rows) != 3:
    raise SystemExit('CSV row count is not 2')
with open(json_path, newline='') as handle:
    doc = json.load(handle)
for row, result in zip(rows[1:], doc['results']):
    if len(row) != 13:
        raise SystemExit('CSV row column count is not 13')
    if row[0] != result['command'] or row[1] != 's' or row[7] != 'B':
        raise SystemExit('CSV command or unit differs')
    wall = result['summary']['time_wall_clock']
    memory = result['summary']['memory_peak_resident']
    for index, name in [(2, 'mean'), (3, 'stddev'), (4, 'median'), (5, 'min'), (6, 'max')]:
        actual = float(row[index])
        if not math.isclose(actual, wall[name], rel_tol=1e-9, abs_tol=1e-12):
            raise SystemExit('CSV wall %s mismatch' % name)
    for index, name in [(8, 'mean'), (9, 'stddev'), (10, 'median'), (11, 'min'), (12, 'max')]:
        actual = float(row[index])
        if not math.isclose(actual, memory[name], rel_tol=1e-9, abs_tol=1e-12):
            raise SystemExit('CSV memory %s mismatch' % name)
PY
then
    pass "export CSV matches JSON header and rows"
else
    fail "export CSV matches JSON header and rows"
fi

if python3 - "$tmpdir/out.md" "$tmpdir/out.json" <<'PY'
import json
import re
import sys

path, json_path = sys.argv[1:3]
with open(path, newline='') as handle:
    text = handle.read()
if not text.endswith('\n') or text.endswith('\n\n'):
    raise SystemExit('Markdown final newline is wrong')
lines = text.splitlines()
if len(lines) != 4:
    raise SystemExit('Markdown line count is not 4')
if not re.match(r'^\| Command \| Mean Wall Time \[[^\]]+\] \| Change \| Factor \|$', lines[0]):
    raise SystemExit('Markdown header differs: %r' % lines[0])
if lines[1] != '|:---|---:|---:|:---|':
    raise SystemExit('Markdown divider differs')
for line in lines[2:]:
    cells = [cell.strip() for cell in line.strip('|').split('|')]
    if len(cells) != 4:
        raise SystemExit('Markdown row cell count is not 4')
    if not cells[0].startswith('`'):
        raise SystemExit('Markdown command cell is not backtick-wrapped')
first_cells = [cell.strip() for cell in lines[2].strip('|').split('|')]
if first_cells[2] != '' or first_cells[3] != '':
    raise SystemExit('Markdown first row Change or Factor is not empty')
second_cells = [cell.strip() for cell in lines[3].strip('|').split('|')]
if not re.fullmatch(r'(?:[+-][0-9]+\.[0-9]|0\.0)%', second_cells[2]):
    raise SystemExit('Markdown Change format differs: %r' % second_cells[2])
with open(json_path, newline='') as handle:
    results = json.load(handle)['results']
reference = float(results[0]['summary']['time_wall_clock']['mean'])
current = float(results[1]['summary']['time_wall_clock']['mean'])
change = 100.0 * (current / reference - 1.0)
if abs(float(second_cells[2][:-1]) - change) > 0.051:
    raise SystemExit('Markdown Change differs from JSON means: %r' % second_cells[2])
factor = second_cells[3]
if current >= 1.3 * reference or current <= 0.7 * reference:
    match = re.fullmatch(r'\(([0-9]+\.[0-9])x (faster|slower)\)', factor)
    direction = 'faster' if current < reference else 'slower'
    expected = reference / current if current < reference else current / reference
    if not match or match.group(2) != direction or abs(float(match.group(1)) - expected) > 0.051:
        raise SystemExit('Markdown Factor differs from JSON means: %r' % factor)
elif factor:
    raise SystemExit('Markdown Factor should be empty for ratio %r: %r' % (current / reference, factor))
PY
then
    pass "export Markdown structure and change/factor"
else
    fail "export Markdown structure and change/factor"
fi

"$BIN" --runs 1 --export-json "$tmpdir/one.json" --export-csv "$tmpdir/one.csv" \
    --export-markdown "$tmpdir/one.md" 'sleep 0.001' >/dev/null 2>&1
one_rc=$?
if [ "$one_rc" -eq 0 ] && python3 - "$tmpdir/one.json" "$tmpdir/one.csv" "$tmpdir/one.md" <<'PY'
import csv
import json
import sys

json_path, csv_path, md_path = sys.argv[1:4]
with open(json_path, newline='') as handle:
    doc = json.load(handle)
summary = doc['results'][0]['summary']['time_wall_clock']
if summary['count'] != 1 or summary['stddev'] is not None:
    raise SystemExit('JSON single-run stddev is not null')
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
if len(rows) != 2 or rows[1][3] != '':
    raise SystemExit('CSV single-run stddev field is not empty')
with open(md_path, newline='') as handle:
    text = handle.read()
if '±' in text:
    raise SystemExit('Markdown single-run row contains plus-minus')
row_cells = [cell.strip() for cell in text.splitlines()[2].strip('|').split('|')]
if not row_cells[0].startswith('`sleep 0.001`'):
    raise SystemExit('Markdown single-run command differs')
PY
then
    pass "export single-run N=1 stddev null, empty, no plus-minus"
else
    fail "export single-run N=1 stddev null, empty, no plus-minus"
fi

check_export_usage() {
    label=$1
    shift
    err=$("$@" 2>&1 >/dev/null)
    rc=$?
    if [ "$rc" -eq 2 ] && [ -n "$err" ]; then
        pass "$label"
    else
        fail "$label (exit $rc)"
    fi
}

check_export_usage "export missing value exits 2 with stderr" "$BIN" --export-json
check_export_usage "asciidoc missing value exits 2 with stderr" "$BIN" --export-asciidoc
check_export_usage "orgmode missing value exits 2 with stderr" "$BIN" --export-orgmode
check_export_usage "export duplicate option exits 2 with stderr" "$BIN" \
    --export-json "$tmpdir/a.json" --export-json "$tmpdir/b.json" true
check_export_usage "asciidoc duplicate option exits 2 with stderr" "$BIN" \
    --export-asciidoc "$tmpdir/a.adoc" --export-asciidoc "$tmpdir/b.adoc" true
check_export_usage "orgmode duplicate option exits 2 with stderr" "$BIN" \
    --export-orgmode "$tmpdir/a.org" --export-orgmode "$tmpdir/b.org" true
for dupfmt in asciidoc orgmode; do
    dup_err=$("$BIN" "--export-$dupfmt" "$tmpdir/a" "--export-$dupfmt" "$tmpdir/b" true 2>&1 >/dev/null)
    if printf '%s\n' "$dup_err" | grep -Fq "the argument '--export-$dupfmt <FILE>' cannot be used multiple times"; then
        pass "$dupfmt duplicate wording matches reference"
    else
        fail "$dupfmt duplicate wording matches reference"
    fi
done

for emptyfmt in asciidoc json csv markdown orgmode; do
    empty_export_err=$("$BIN" "--export-$emptyfmt" '' true 2>&1 >/dev/null)
    empty_export_rc=$?
    if [ "$empty_export_rc" -eq 1 ] && \
       printf '%s\n' "$empty_export_err" | grep -Fq "Error: Could not create export file '': No such file or directory (os error 2)"; then
        pass "$emptyfmt export empty value exits 1 with create diagnostic"
    else
        fail "$emptyfmt export empty value exits 1 with create diagnostic (exit $empty_export_rc)"
    fi
done

help_out=$("$BIN" --help 2>/dev/null)
if printf '%s\n' "$help_out" | grep -Fq -- '--export-asciidoc' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--export-json' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--export-csv' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--export-markdown' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--export-orgmode'; then
    pass "all export options listed in help"
else
    fail "all export options listed in help"
fi

export_error=$("$BIN" --runs 1 --export-json "$tmpdir/missing-dir/out.json" true 2>&1 >/dev/null)
export_error_rc=$?
if [ "$export_error_rc" -eq 1 ] && printf '%s\n' "$export_error" | grep -Fq "Error: Could not create export file '$tmpdir/missing-dir/out.json': No such file or directory (os error 2)"; then
    pass "export unwritable path exits 1 with diagnostic"
else
    fail "export unwritable path exits 1 with diagnostic (exit $export_error_rc)"
fi

if [ -e /dev/full ] && [ -w /dev/full ]; then
    for fmt in asciidoc json csv markdown orgmode; do
        full_err=$("$BIN" --runs 1 "--export-$fmt" /dev/full true 2>&1 >/dev/null)
        full_rc=$?
        if [ "$full_rc" -eq 1 ] && \
           printf '%s\n' "$full_err" | grep -Fq "Error: Failed to export results to '/dev/full': No space left on device (os error 28)"; then
            pass "$fmt export write failure exits 1 with reference diagnostic"
        else
            fail "$fmt export write failure exits 1 with reference diagnostic (exit $full_rc)"
        fi
    done
    full_multi_err=$("$BIN" --runs 1 --export-json /dev/full true true 2>&1 >/dev/null)
    full_multi_rc=$?
    if [ "$full_multi_rc" -eq 1 ] && \
       printf '%s\n' "$full_multi_err" | grep -Fq "Error: Failed to export results to '/dev/full': No space left on device (os error 28)"; then
        pass "multi-command intermediate write failure exits 1"
    else
        fail "multi-command intermediate write failure exits 1 (exit $full_multi_rc)"
    fi
fi

fresh="$tmpdir/fresh"
mkdir "$fresh"
"$BIN" --runs 1 --export-json "$fresh/out.json" --export-csv "$fresh/out.csv" \
    --export-markdown "$fresh/out.md" 'false' >/dev/null 2>"$tmpdir/false.err"
false_rc=$?
if [ "$false_rc" -eq 1 ] && [ -s "$tmpdir/false.err" ] && \
   [ -f "$fresh/out.json" ] && [ ! -s "$fresh/out.json" ] && \
   [ -f "$fresh/out.csv" ] && [ ! -s "$fresh/out.csv" ] && \
   [ -f "$fresh/out.md" ] && [ ! -s "$fresh/out.md" ]; then
    pass "failing command leaves empty export files"
else
    fail "failing command leaves empty export files (exit $false_rc)"
fi

invalid_direct_json="$tmpdir/direct-invalid.json"
invalid_direct_err=$("$BIN" --export-json "$invalid_direct_json" -r 1 \
    "echo 'unterminated" 2>&1 >/dev/null)
invalid_direct_rc=$?
if [ "$invalid_direct_rc" -eq 1 ] && \
   printf '%s\n' "$invalid_direct_err" | grep -Fq "Failed to parse command" && \
   [ -f "$invalid_direct_json" ] && [ ! -s "$invalid_direct_json" ]; then
    pass "direct tokenization failure leaves empty export file"
else
    fail "direct tokenization failure leaves empty export file (exit $invalid_direct_rc)"
fi

empty_direct_json="$tmpdir/direct-empty.json"
empty_direct_err=$("$BIN" --export-json "$empty_direct_json" -r 1 '   ' \
    2>&1 >/dev/null)
empty_direct_rc=$?
if [ "$empty_direct_rc" -eq 1 ] && \
   [ "$empty_direct_err" = "Error: Can not execute empty command" ] && \
   [ -f "$empty_direct_json" ] && [ ! -s "$empty_direct_json" ]; then
    pass "whitespace-only direct command leaves empty export file"
else
    fail "whitespace-only direct command leaves empty export file (exit $empty_direct_rc)"
fi

# increment 3b export checks: AsciiDoc, org-mode, stdout, intermediate writes
case "$BIN" in
    /*) BIN_ABS="$BIN" ;;
    *) BIN_ABS="$(pwd)/$BIN" ;;
esac
adoc_file="$tmpdir/simple.adoc"
"$BIN" --debug-mode -r 1 --export-asciidoc "$adoc_file" 'sleep 0.123' >/dev/null 2>&1
adoc_rc=$?
adoc_eq="$tmpdir/simple-eq.adoc"
"$BIN" --debug-mode -r 1 "--export-asciidoc=$adoc_eq" 'sleep 0.123' >/dev/null 2>&1
adoc_eq_rc=$?
if [ "$adoc_rc" -eq 0 ] && [ "$adoc_eq_rc" -eq 0 ] && python3 - "$adoc_file" "$adoc_eq" <<'PY'
import sys
expected = ('[cols="<,>,>,<"]\n|===\n| Command\n| Mean Wall Time [ms]\n'
            '| Change\n| Factor\n\n| `sleep 0.123`\n| 123.0\n|\n|\n|===\n')
path, eq_path = sys.argv[1:3]
for candidate in (path, eq_path):
    text = open(candidate, newline='').read()
    if text != expected:
        raise SystemExit('AsciiDoc content differs: %r' % (text,))
PY
then
    pass "AsciiDoc export structure and equals form"
else
    fail "AsciiDoc export structure and equals form (exit $adoc_rc/$adoc_eq_rc)"
fi

org_file="$tmpdir/simple.org"
"$BIN" --debug-mode -r 1 --export-orgmode "$org_file" 'sleep 0.123' >/dev/null 2>&1
org_rc=$?
org_eq="$tmpdir/simple-eq.org"
"$BIN" --debug-mode -r 1 "--export-orgmode=$org_eq" 'sleep 0.123' >/dev/null 2>&1
org_eq_rc=$?
if [ "$org_rc" -eq 0 ] && [ "$org_eq_rc" -eq 0 ] && python3 - "$org_file" "$org_eq" <<'PY'
import sys
expected = ('| Command  |  Mean Wall Time [ms] |  Change |  Factor |\n'
            '|--+--+--+--|\n| =sleep 0.123=  |  123.0 |   |   |\n')
path, eq_path = sys.argv[1:3]
for candidate in (path, eq_path):
    text = open(candidate, newline='').read()
    if text != expected:
        raise SystemExit('org-mode content differs: %r' % (text,))
PY
then
    pass "org-mode export structure and equals form"
else
    fail "org-mode export structure and equals form (exit $org_rc/$org_eq_rc)"
fi

stdout_dir="$tmpdir/stdout"
mkdir "$stdout_dir"
stdout_rc=0
for fmt in asciidoc json csv markdown orgmode; do
    (cd "$stdout_dir" && "$BIN_ABS" --debug-mode -r 1 "--export-$fmt" "$stdout_dir/file-$fmt" \
        'sleep 0.123' >/dev/null 2>&1)
    file_rc=$?
    (cd "$stdout_dir" && "$BIN_ABS" --debug-mode -r 1 "--export-$fmt" - \
        'sleep 0.123' > "$stdout_dir/out-$fmt" 2>/dev/null)
    dash_rc=$?
    if [ "$file_rc" -ne 0 ] || [ "$dash_rc" -ne 0 ]; then
        stdout_rc=1
    fi
done
if [ "$stdout_rc" -eq 0 ] && [ ! -e "$stdout_dir/-" ] && python3 - "$stdout_dir" <<'PY'
import re
import sys
from pathlib import Path
root = Path(sys.argv[1])
for fmt in ("asciidoc", "json", "csv", "markdown", "orgmode"):
    content = (root / ("file-" + fmt)).read_text(encoding="utf-8")
    stdout = (root / ("out-" + fmt)).read_text(encoding="utf-8")
    content_n = re.sub(r'"start_time": "[^"]*"', '"start_time": "T"', content)
    stdout_n = re.sub(r'"start_time": "[^"]*"', '"start_time": "T"', stdout)
    if not stdout_n.endswith("\n" + content_n + "\n"):
        raise SystemExit("stdout %s placement differs" % fmt)
PY
then
    pass "all five export formats write stdout with leading and trailing newlines"
else
    fail "all five export formats write stdout with leading and trailing newlines (exit $stdout_rc)"
fi

dash_help_err=$("$BIN" --export-json - --help 2>&1 >/dev/null)
dash_help_rc=$?
if [ "$dash_help_rc" -eq 0 ] && [ -z "$dash_help_err" ]; then
    pass "dash stdout export accepted by parser"
else
    fail "dash stdout export accepted by parser (exit $dash_help_rc)"
fi

multi_stdout_file="$tmpdir/multi-stdout.txt"
(cd "$tmpdir" && "$BIN_ABS" --debug-mode -r 1 --export-markdown - --export-json - \
    --export-asciidoc - --export-orgmode - --export-csv - 'sleep 0.123' \
    > "$multi_stdout_file" 2>/dev/null)
multi_stdout_rc=$?
if [ "$multi_stdout_rc" -eq 0 ] && [ ! -e "$tmpdir/-" ] && \
   python3 - "$multi_stdout_file" <<'PY'
import sys
text = open(sys.argv[1], encoding="utf-8").read()
markers = [
    '[cols="<,>,>,<"]',
    '"schema_version": 2',
    'command,time_wall_clock_unit',
    '| Command | Mean Wall Time [ms]',
    '| Command  |  Mean Wall Time [ms]',
]
positions = [text.find(marker) for marker in markers]
if any(pos < 0 for pos in positions):
    raise SystemExit('multiple stdout export markers missing: %r' % (positions,))
if positions != sorted(positions):
    raise SystemExit('multiple stdout export order differs: %r' % (positions,))
if not text.endswith('\n\n'):
    raise SystemExit('multiple stdout export trailing newline differs')
PY
then
    pass "multiple stdout exporters emit in reference order"
else
    fail "multiple stdout exporters emit in reference order (exit $multi_stdout_rc)"
fi

partial_json="$tmpdir/partial.json"
partial_csv="$tmpdir/partial.csv"
partial_md="$tmpdir/partial.md"
partial_adoc="$tmpdir/partial.adoc"
partial_org="$tmpdir/partial.org"
"$BIN" -r 1 --export-json "$partial_json" --export-csv "$partial_csv" \
    --export-markdown "$partial_md" --export-asciidoc "$partial_adoc" \
    --export-orgmode "$partial_org" true false >/dev/null 2>"$tmpdir/partial.err"
partial_rc=$?
if [ "$partial_rc" -eq 1 ] && python3 - "$partial_json" "$partial_csv" "$partial_md" \
        "$partial_adoc" "$partial_org" <<'PY'
import json
import sys
json_path, csv_path, md_path, adoc_path, org_path = sys.argv[1:6]
with open(json_path, newline='') as handle:
    doc = json.load(handle)
if len(doc['results']) != 1 or doc['results'][0]['command'] != 'true':
    raise SystemExit('partial JSON results differ: %r' % (doc['results'],))
csv_lines = open(csv_path, newline='').read().splitlines()
if len(csv_lines) != 2 or not csv_lines[1].startswith('true,'):
    raise SystemExit('partial CSV differs: %r' % (csv_lines,))
for path, needle in ((md_path, '| `true` |'), (adoc_path, '| `true`'),
                     (org_path, '| =true=  |')):
    text = open(path, encoding='utf-8').read()
    if needle not in text or 'false' in text:
        raise SystemExit('partial markup differs for %s: %r' % (path, text))
PY
then
    pass "later command failure leaves completed benchmark results in all export formats"
else
    fail "later command failure leaves completed benchmark results in all export formats (exit $partial_rc)"
fi

cleanup_multi_csv="$tmpdir/cleanup-multi.csv"
cleanup_multi_out=$("$BIN" --cleanup false -r 1 --export-json "$tmpdir/cleanup-multi.json" \
    --export-csv "$cleanup_multi_csv" true 2>"$tmpdir/cleanup-multi.err")
cleanup_multi_rc=$?
if [ "$cleanup_multi_rc" -eq 1 ] && [ -f "$cleanup_multi_csv" ] && \
   [ ! -s "$cleanup_multi_csv" ] && [ ! -s "$tmpdir/cleanup-multi.json" ]; then
    pass "cleanup failure leaves first-command export files empty"
else
    fail "cleanup failure leaves first-command export files empty (exit $cleanup_multi_rc)"
fi

# shell mode checks
shell_mean_out=$("$BIN" -S --runs 5 --warmup 1 'sleep 0.05 && sleep 0.05' 2>/dev/null)
shell_mean_rc=$?
check_eq "shell mode compound command exit code" 0 "$shell_mean_rc"
shell_mean=$(printf '%s\n' "$shell_mean_out" | python3 -c '
import re, sys
unit = {"ns": 1e-9, "µs": 1e-6, "us": 1e-6, "ms": 1e-3, "s": 1.0, "min": 60.0, "h": 3600.0}
for line in sys.stdin:
    if line.startswith("  Wall Time"):
        match = re.search(r"([0-9.]+)\s*(ns|µs|us|ms|s|min|h)\b", line)
        if match:
            print(float(match.group(1)) * unit[match.group(2)])
        break
')
shell_mean_max=10.0
if awk -v m="$shell_mean" -v hi="$shell_mean_max" 'BEGIN { exit !(m + 0 >= 0.08 && m + 0 <= hi) }'; then
    pass "shell mode compound sleep mean in [0.08, $shell_mean_max] (mean=$shell_mean)"
else
    fail "shell mode compound sleep mean in [0.08, $shell_mean_max] (mean=$shell_mean)"
fi

shell_printf_out=$("$BIN" --show-output -S --runs 1 'printf "shell:%s\n" "$((1+2))"' 2>/dev/null)
shell_printf_rc=$?
if [ "$shell_printf_rc" -eq 0 ] && printf '%s\n' "$shell_printf_out" | grep -Fxq 'shell:3'; then
    pass "-S executes shell arithmetic and printf"
else
    fail "-S executes shell arithmetic and printf (exit $shell_printf_rc)"
fi

append_file="$tmpdir/shell-append-lines"
: > "$append_file"
"$BIN" -S --warmup 2 --runs 3 "echo x >> $append_file" >/dev/null 2>&1
append_rc=$?
append_lines=$(wc -l < "$append_file" | tr -d ' ')
if [ "$append_rc" -eq 0 ] && [ "$append_lines" = "5" ]; then
    pass "shell mode warmup and runs execute redirection (lines=$append_lines)"
else
    fail "shell mode warmup and runs execute redirection (exit $append_rc, lines=$append_lines)"
fi

logsh="$tmpdir/logsh"
logsh_log="$tmpdir/logsh.log"
cat > "$logsh" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$LOGSH_FILE"
exec /bin/sh "$@"
SH
chmod +x "$logsh"
LOGSH_FILE="$logsh_log" "$BIN" --shell "$logsh" --warmup 1 --runs 2 'true' >/dev/null 2>&1
logsh_rc=$?
if [ "$logsh_rc" -eq 0 ] && python3 - "$logsh_log" <<'PY'
import sys

with open(sys.argv[1]) as handle:
    lines = handle.read().splitlines()
if len(lines) != 53:
    raise SystemExit('shell wrapper log line count is %d' % len(lines))
for index, line in enumerate(lines, 1):
    if index <= 50:
        if line != '-c ':
            raise SystemExit('calibration line %d is %r' % (index, line))
    elif line != '-c true':
        raise SystemExit('benchmark line %d is %r' % (index, line))
PY
then
    pass "shell calibration runs 50 empty commands then warmup and 2 runs"
else
    fail "shell calibration runs 50 empty commands then warmup and 2 runs (exit $logsh_rc)"
fi

calc_cmd="printf '%s\\n' \"\$((1+2))\""
default_out=$("$BIN" --show-output --shell=default --runs 1 "$calc_cmd" 2>/dev/null)
default_rc=$?
if [ "$default_rc" -eq 0 ] && printf '%s\n' "$default_out" | grep -Fxq '3'; then
    pass "--shell=default executes shell syntax"
else
    fail "--shell=default executes shell syntax (exit $default_rc)"
fi

none_out=$("$BIN" --show-output --shell none --runs 1 "$calc_cmd" 2>/dev/null)
none_rc=$?
if [ "$none_rc" -eq 0 ] && printf '%s\n' "$none_out" | grep -Fq '$((1+2))' && \
   ! printf '%s\n' "$none_out" | grep -Fxq '3'; then
    pass "--shell none passes shell syntax as literal arguments"
else
    fail "--shell none passes shell syntax as literal arguments (exit $none_rc)"
fi

n_out=$("$BIN" --show-output -N --runs 1 "$calc_cmd" 2>/dev/null)
n_rc=$?
if [ "$n_rc" -eq 0 ] && printf '%s\n' "$n_out" | grep -Fq '$((1+2))' && \
   ! printf '%s\n' "$n_out" | grep -Fxq '3'; then
    pass "-N passes shell syntax as literal arguments"
else
    fail "-N passes shell syntax as literal arguments (exit $n_rc)"
fi

n_env_out=$(HYPERFART_TEST_ENV=hyperfart-n-value "$BIN" --show-output -N --runs 1 \
    '/usr/bin/printenv HYPERFART_TEST_ENV' 2>/dev/null)
n_env_rc=$?
if [ "$n_env_rc" -eq 0 ] && printf '%s\n' "$n_env_out" | grep -Fxq 'hyperfart-n-value'; then
    pass "-N direct execution inherits environment"
else
    fail "-N direct execution inherits environment (exit $n_env_rc)"
fi

s_calc_out=$("$BIN" --show-output -S --runs 1 "$calc_cmd" 2>/dev/null)
s_calc_rc=$?
if [ "$s_calc_rc" -eq 0 ] && printf '%s\n' "$s_calc_out" | grep -Fxq '3'; then
    pass "-S evaluates arithmetic command to 3"
else
    fail "-S evaluates arithmetic command to 3 (exit $s_calc_rc)"
fi

bad_shell_err=$("$BIN" --shell /nonexistent-shell --runs 1 true 2>&1 >/dev/null)
bad_shell_rc=$?
bad_shell_expected="Error: Could not measure shell execution time. Make sure you can run '/nonexistent-shell -c \"\"'."
if [ "$bad_shell_rc" -eq 1 ] && [ "$bad_shell_err" = "$bad_shell_expected" ] && \
   ! printf '%s\n' "$bad_shell_err" | grep -Fq 'warning'; then
    pass "missing shell fails calibration with exit 1 and exact reference stderr"
else
    fail "missing shell fails calibration with exit 1 and exact reference stderr (exit $bad_shell_rc)"
fi

missing_err=$("$BIN" -S --runs 1 '/nonexistent-command' 2>&1 >/dev/null)
missing_rc=$?
if [ "$missing_rc" -eq 1 ] && [ -n "$missing_err" ]; then
    pass "-S missing command exits 1 with stderr"
else
    fail "-S missing command exits 1 with stderr (exit $missing_rc)"
fi

exit3_err=$("$BIN" -S --runs 1 'exit 3' 2>&1 >/dev/null)
exit3_rc=$?
if [ "$exit3_rc" -eq 1 ] && \
   printf '%s\n' "$exit3_err" | grep -Fq 'terminated with non-zero exit code 3' && \
   printf '%s\n' "$exit3_err" | grep -Fq "Command 'exit 3'"; then
    pass "-S exit 3 exits 1 with command text and exit code 3"
else
    fail "-S exit 3 exits 1 with command text and exit code 3 (exit $exit3_rc)"
fi

shell_json="$tmpdir/shell.json"
wall_before=$(python3 -c 'import time; print(time.time())')
"$BIN" -S --runs 2 --export-json "$shell_json" 'sleep 0.05 && true' >/dev/null 2>&1
shell_export_rc=$?
wall_after=$(python3 -c 'import time; print(time.time())')
if [ "$shell_export_rc" -eq 0 ] && python3 - "$shell_json" "$wall_before" "$wall_after" <<'PY'
import json
import math
import sys

path, before, after = sys.argv[1:4]
wall = float(after) - float(before)
with open(path, newline='') as handle:
    doc = json.load(handle)
if list(doc.keys()) != ['schema_version', 'metadata', 'primary_metric', 'results']:
    raise SystemExit('shell export top-level keys differ')
if doc['schema_version'] != 2:
    raise SystemExit('shell export schema_version is not 2')
metadata = doc['metadata']
if set(metadata.keys()) != {'hyperfart_version', 'start_time', 'platform'}:
    raise SystemExit('shell export metadata keys differ')
platform = metadata['platform']
if set(platform.keys()) != {'os', 'architecture'}:
    raise SystemExit('shell export platform keys differ')
if doc['primary_metric'] != 'time_wall_clock':
    raise SystemExit('shell export primary_metric differs')
metric_names = ['time_wall_clock', 'time_cpu', 'time_user', 'time_system',
                'memory_peak_resident']
time_metrics = {'time_wall_clock', 'time_cpu', 'time_user', 'time_system'}
results = doc['results']
if len(results) != 1 or results[0]['command'] != 'sleep 0.05 && true':
    raise SystemExit('shell export command differs')
result = results[0]
if list(result.keys()) != ['command', 'measurements', 'summary']:
    raise SystemExit('shell export result keys differ')
measurements = result['measurements']
if len(measurements) != 2:
    raise SystemExit('shell export measurement count is not 2')
samples = {name: [] for name in metric_names}
for measurement in measurements:
    if list(measurement.keys()) != metric_names + ['exit_code']:
        raise SystemExit('shell export measurement keys differ')
    for name in metric_names:
        metric = measurement[name]
        expected_unit = 'second' if name in time_metrics else 'byte'
        if list(metric.keys()) != ['value', 'unit'] or metric['unit'] != expected_unit:
            raise SystemExit('shell export %s unit differs' % name)
        value = metric['value']
        if not isinstance(value, (int, float)):
            raise SystemExit('shell export %s value is not numeric' % name)
        if name == 'time_wall_clock':
            if value <= 0 or value > wall:
                raise SystemExit('shell export wall out of range: %r wall=%r' % (value, wall))
        elif name in time_metrics:
            if value < 0:
                raise SystemExit('shell export %s value is negative' % name)
        elif value <= 0:
            raise SystemExit('shell export memory value is not positive')
        samples[name].append(float(value))
    cpu = float(measurement['time_cpu']['value'])
    user = float(measurement['time_user']['value'])
    system = float(measurement['time_system']['value'])
    if not math.isclose(cpu, user + system, rel_tol=1e-9, abs_tol=1e-12):
        raise SystemExit('shell export cpu is not user + system')
    if measurement['exit_code'] != 0:
        raise SystemExit('shell export exit_code is not 0')
summary = result['summary']
if list(summary.keys()) != sorted(metric_names):
    raise SystemExit('shell export summary keys differ')
for name in metric_names:
    metric_summary = summary[name]
    if set(metric_summary.keys()) != {'unit', 'count', 'mean', 'stddev', 'median', 'min', 'max'}:
        raise SystemExit('shell export summary inner keys differ for %s' % name)
    expected_unit = 'second' if name in time_metrics else 'byte'
    if metric_summary['unit'] != expected_unit or metric_summary['count'] != 2:
        raise SystemExit('shell export summary unit or count differs for %s' % name)
    expected_mean = sum(samples[name]) / len(samples[name])
    if not math.isclose(metric_summary['mean'], expected_mean,
                        rel_tol=1e-9, abs_tol=1e-12):
        raise SystemExit('shell export summary mean differs for %s' % name)
PY
then
    pass "shell mode export JSON schema and adjusted measurements"
else
    fail "shell mode export JSON schema and adjusted measurements (exit $shell_export_rc)"
fi

start_json="$tmpdir/start.json"
epoch_before=$(python3 -c 'import time; print(time.time())')
"$BIN" --runs 1 --warmup 0 --export-json "$start_json" 'sleep 1' >/dev/null 2>&1
start_capture_rc=$?
epoch_after=$(python3 -c 'import time; print(time.time())')
if [ "$start_capture_rc" -eq 0 ] && python3 - "$start_json" "$epoch_before" "$epoch_after" <<'PY'
import datetime
import json
import sys

path, before, after = sys.argv[1:4]
before = float(before)
after = float(after)
with open(path, newline='') as handle:
    doc = json.load(handle)
stamp = doc['metadata']['start_time']
epoch = datetime.datetime.strptime(stamp, '%Y-%m-%dT%H:%M:%SZ').replace(
    tzinfo=datetime.timezone.utc).timestamp()
if after - epoch < 0.5:
    raise SystemExit('start_time is less than 0.5 s before completion: %r' % (after - epoch,))
if after - epoch > 30.0:
    raise SystemExit('start_time is more than 30 s before completion: %r' % (after - epoch,))
if abs(epoch - before) > 30.0:
    raise SystemExit('start_time is more than 30 s from session start: %r' % (epoch - before,))
PY
then
    pass "JSON start_time is captured before benchmark"
else
    fail "JSON start_time is captured before benchmark (exit $start_capture_rc)"
fi

guard_err=$("$BIN" 'rm -rf cache/ && ./my_command' 2>&1 >/dev/null)
guard_rc=$?
if [ "$guard_rc" -eq 1 ] && \
   printf '%s\n' "$guard_err" | grep -Fq "Error: Command 'rm -rf cache/ && ./my_command' contains unquoted shell syntax ('&&')" && \
   printf '%s\n' "$guard_err" | grep -Fq -- '-S / --shell=default  Interpret shell syntax.' && \
   printf '%s\n' "$guard_err" | grep -Fq -- '-N / --shell=none     Run directly' && \
   printf '%s\n' "$guard_err" | grep -Fq "passing '&&' as a literal argument"; then
    pass "default direct unquoted operator exits 1 with reference guidance"
else
    fail "default direct unquoted operator exits 1 with reference guidance (exit $guard_rc)"
fi

assign_err=$("$BIN" 'A=1 echo hi' 2>&1 >/dev/null)
assign_rc=$?
if [ "$assign_rc" -eq 1 ] && \
   printf '%s\n' "$assign_err" | grep -Fq "Error: Cannot run 'A=1 echo hi' directly because it starts with a variable assignment." && \
   printf '%s\n' "$assign_err" | grep -Fq "hyperfart --env 'OMP_NUM_THREADS=8 CFLAGS=\"-O3 -march=native\"' 'my_command'" && \
   printf '%s\n' "$assign_err" | grep -Fq -- '-S / --shell=default'; then
    pass "default direct leading assignment exits 1 with --env guidance"
else
    fail "default direct leading assignment exits 1 with --env guidance (exit $assign_rc)"
fi

n_literal_out=$("$BIN" --show-output -N --runs 1 'echo hello && echo world' 2>/dev/null)
n_literal_rc=$?
if [ "$n_literal_rc" -eq 0 ] && \
   printf '%s\n' "$n_literal_out" | grep -Fxq 'hello && echo world'; then
    pass "-N bypasses guard and passes operator literally"
else
    fail "-N bypasses guard and passes operator literally (exit $n_literal_rc)"
fi

none_literal_out=$("$BIN" --show-output --shell=none --runs 1 'echo hello && echo world' 2>/dev/null)
none_literal_rc=$?
if [ "$none_literal_rc" -eq 0 ] && \
   printf '%s\n' "$none_literal_out" | grep -Fxq 'hello && echo world'; then
    pass "--shell=none bypasses guard and passes operator literally"
else
    fail "--shell=none bypasses guard and passes operator literally (exit $none_literal_rc)"
fi

shell_interpreted_out=$("$BIN" --show-output -S --runs 1 'echo hello && echo world' 2>/dev/null)
shell_interpreted_rc=$?
if [ "$shell_interpreted_rc" -eq 0 ] && \
   printf '%s\n' "$shell_interpreted_out" | grep -Fxq 'hello' && \
   printf '%s\n' "$shell_interpreted_out" | grep -Fxq 'world' && \
   ! printf '%s\n' "$shell_interpreted_out" | grep -Fxq 'hello && echo world'; then
    pass "-S guard bypass executes shell interpretation"
else
    fail "-S guard bypass executes shell interpretation (exit $shell_interpreted_rc)"
fi

quoted_out=$("$BIN" --show-output --runs 1 'echo "a && b"' 2>/dev/null)
quoted_rc=$?
if [ "$quoted_rc" -eq 0 ] && printf '%s\n' "$quoted_out" | grep -Fxq 'a && b'; then
    pass "default direct accepts quoted operator"
else
    fail "default direct accepts quoted operator (exit $quoted_rc)"
fi

escaped_out=$("$BIN" --show-output --runs 1 'echo \&\&' 2>/dev/null)
escaped_rc=$?
if [ "$escaped_rc" -eq 0 ] && printf '%s\n' "$escaped_out" | grep -Fxq '&&'; then
    pass "default direct accepts escaped operator"
else
    fail "default direct accepts escaped operator (exit $escaped_rc)"
fi

attached_out=$("$BIN" --show-output --runs 1 'echo hello>out' 2>/dev/null)
attached_rc=$?
if [ "$attached_rc" -eq 0 ] && \
   printf '%s\n' "$attached_out" | grep -Fxq 'hello>out'; then
    pass "default direct accepts attached operator"
else
    fail "default direct accepts attached operator (exit $attached_rc)"
fi

guard_json="$tmpdir/guard.json"
"$BIN" --runs 1 --export-json "$guard_json" 'true && true' >/dev/null 2>&1
guard_export_rc=$?
if [ "$guard_export_rc" -eq 1 ] && [ ! -e "$guard_json" ]; then
    pass "guard failure creates no export file"
else
    fail "guard failure creates no export file (exit $guard_export_rc)"
fi

guard_help_out=$("$BIN" --help 'a && b' 2>/dev/null)
guard_help_rc=$?
if [ "$guard_help_rc" -eq 0 ] && \
   printf '%s\n' "$guard_help_out" | grep -Fq 'Usage: hyperfart'; then
    pass "--help bypasses guard"
else
    fail "--help bypasses guard (exit $guard_help_rc)"
fi

report_out_file="$tmpdir/report.out"
report_err="$tmpdir/report.err"
"$BIN" --runs 10 --warmup 1 'sleep 0.02' 'sleep 0.04' > "$report_out_file" 2> "$report_err"
report_rc=$?
if [ "$report_rc" -eq 0 ] && ! grep -Fq 'warning: only' "$report_err" && \
   python3 - "$report_out_file" <<'PY'
import re
import sys

text = open(sys.argv[1], encoding='utf-8').read()
lines = text.splitlines()
if any(line.startswith('Command: ') for line in lines):
    raise SystemExit('legacy Command line remains in report')
if any(line.startswith('Mean [') or line.startswith('Std. Dev. [') or
       line.startswith('Median [') or line.startswith('Wall Time [') or
       line.startswith('Memory Peak Resident [') for line in lines):
    raise SystemExit('legacy block layout remains in report')
titles = [line for line in lines if line.startswith('Benchmark ')]
if titles != ['Benchmark 1: sleep 0.02 (10 runs)', 'Benchmark 2: sleep 0.04 (10 runs)']:
    raise SystemExit('benchmark titles differ: %r' % (titles,))
if not any(re.match(r'^  Wall Time\s+[0-9]+\.[0-9] (ns|µs|ms|s|min|h)\b', line) for line in lines):
    raise SystemExit('missing wall table row')
if not any(re.match(r'^  Memory\s+[0-9]+\.[0-9] (B|KiB|MiB|GiB|TiB)\b', line) for line in lines):
    raise SystemExit('missing memory table row')
if sum(line.startswith('  Wall Time') for line in lines) != 2:
    raise SystemExit('expected two wall rows')
if sum(line.startswith('  Memory') for line in lines) != 2:
    raise SystemExit('expected two memory rows')
headers = [line for line in lines if 'mean' in line and 'min' in line and 'max' in line]
if len(headers) != 2 or any('\u00b1' not in line for line in headers):
    raise SystemExit('table headers differ: %r' % (headers,))
outliers = [line for line in lines if line.startswith('Outliers: ')]
if len(outliers) != 2 or not all(
        re.match(r'^Outliers: Wall Time [0-9]+, Memory [0-9]+$', line) for line in outliers):
    raise SystemExit('retained outliers lines differ: %r' % (outliers,))
ci_lines = [(i, line) for i, line in enumerate(lines) if line.startswith('95% CI ')]
if len(ci_lines) != 2:
    raise SystemExit('CI line count differs: %r' % (ci_lines,))
unit_info = {"ns": 1e-9, "µs": 1e-6, "ms": 1e-3, "s": 1.0, "min": 60.0, "h": 3600.0}
wall_rows = [line for line in lines if line.startswith('  Wall Time')]
for index, (line_no, line) in enumerate(ci_lines):
    match = re.match(r'^95% CI \[([^\]]+)\]: ([-0-9]+\.[0-9]{6}) \.\. ([-0-9]+\.[0-9]{6})$', line)
    if not match:
        raise SystemExit('CI format differs: %r' % line)
    unit, lower, upper = match.group(1), float(match.group(2)), float(match.group(3))
    if lower > upper:
        raise SystemExit('CI lower exceeds upper: %r' % line)
    row = wall_rows[index]
    row_match = re.search(r'([0-9]+\.[0-9]+) (' + '|'.join(re.escape(u) for u in unit_info) + r')\b', row)
    if not row_match or row_match.group(2) != unit:
        raise SystemExit('CI unit does not match table row unit: %r vs %r' % (line, row))
    table_value = float(row_match.group(1))
    decimals = len(row_match.group(1).split('.')[1])
    tolerance = 10.0 ** (-decimals)
    midpoint = (lower + upper) / 2.0
    if abs(midpoint - table_value) > tolerance + 1e-9:
        raise SystemExit('CI midpoint does not bracket table mean: %r vs %r' % (line, row))
effects = [(i, line) for i, line in enumerate(lines) if line.startswith("Effect size vs first (Cohen's d):")]
if len(effects) != 1:
    raise SystemExit('effect line count differs: %r' % (effects,))
effect_match = re.match(r"^Effect size vs first \(Cohen's d\): (N/A|[+-][0-9]+\.[0-9]{2})$", effects[0][1])
if not effect_match:
    raise SystemExit('effect line format differs: %r' % (effects[0][1],))
for i, line in enumerate(lines):
    if line.startswith('Outliers: '):
        if not lines[i + 1].startswith('95% CI '):
            raise SystemExit('CI line does not immediately follow Outliers line')
        following = lines[i + 2]
        if following.startswith("Effect size") and following != effects[0][1]:
            raise SystemExit('unexpected effect line after first command')
if lines[effects[0][0] - 1] != ci_lines[1][1]:
    raise SystemExit('effect line does not follow second CI line')
if lines[-1] != ' ':
    raise SystemExit('report does not end with reference separator line')
PY
then
    pass "report table, retained lines, and comparison columns with 10 runs"
else
    fail "report table, retained lines, and comparison columns with 10 runs (exit $report_rc)"
fi

low_out_file="$tmpdir/low.out"
low_err="$tmpdir/low.err"
"$BIN" --runs 1 'true' 'true' > "$low_out_file" 2> "$low_err"
low_rc=$?
if [ "$low_rc" -eq 0 ] && [ ! -s "$low_err" ] && \
   python3 - "$low_out_file" <<'PY'
import re
import sys

lines = open(sys.argv[1], encoding='utf-8').read().splitlines()
titles = [line for line in lines if line.startswith('Benchmark ')]
if titles != ['Benchmark 1: true (1 run)', 'Benchmark 2: true (1 run)']:
    raise SystemExit('single-run titles differ: %r' % (titles,))
if sum(line.strip() == 'Value' for line in lines) != 2:
    raise SystemExit('single-run Value headers differ')
ci_lines = [line for line in lines if line.startswith('95% CI ')]
if len(ci_lines) != 2 or not all(re.match(r'^95% CI \[[^\]]+\]: N/A$', line) for line in ci_lines):
    raise SystemExit('single-run CI lines are not N/A: %r' % (ci_lines,))
effects = [line for line in lines if line.startswith("Effect size vs first (Cohen's d):")]
if effects != ["Effect size vs first (Cohen's d): N/A"]:
    raise SystemExit('single-run effect line differs: %r' % (effects,))
outliers = [line for line in lines if line.startswith('Outliers: ')]
if len(outliers) != 2:
    raise SystemExit('single-run Outliers lines differ: %r' % (outliers,))
PY
then
    pass "runs 1 prints no warning and N/A CI and effect lines"
else
    fail "runs 1 prints no warning and N/A CI and effect lines (exit $low_rc)"
fi

"$BIN" --runs 9 'true' >/dev/null 2> "$tmpdir/runs9.err"
runs9_rc=$?
"$BIN" --runs 10 'true' >/dev/null 2> "$tmpdir/runs10.err"
runs10_rc=$?
if [ "$runs9_rc" -eq 0 ] && ! grep -Fq 'warning: only' "$tmpdir/runs9.err" && \
   ! grep -Fq 'recorded run' "$tmpdir/runs9.err" && \
   [ "$runs10_rc" -eq 0 ] && ! grep -Fq 'warning: only' "$tmpdir/runs10.err" && \
   ! grep -Fq 'recorded run' "$tmpdir/runs10.err"; then
    pass "low-run warning removed at 9 and 10 runs"
else
    fail "low-run warning removed at 9 and 10 runs (exit $runs9_rc/$runs10_rc)"
fi

"$BIN" --runs 1 --help > "$tmpdir/help1.out" 2> "$tmpdir/help1.err"
help1_rc=$?
if [ "$help1_rc" -eq 0 ] && grep -Fq 'Usage: hyperfart' "$tmpdir/help1.out" && \
   [ ! -s "$tmpdir/help1.err" ]; then
    pass "--help does not print warnings"
else
    fail "--help does not print warnings (exit $help1_rc)"
fi

"$BIN" --help > "$tmpdir/help-exact.out" 2> "$tmpdir/help-exact.err"
help_exact_rc=$?
if [ "$help_exact_rc" -eq 0 ] && [ ! -s "$tmpdir/help-exact.err" ] && \
   python3 - "$tmpdir/help-exact.out" <<'PY'
import hashlib
import sys

data = open(sys.argv[1], 'rb').read()
if len(data) != 9018 or data.count(b'\n') != 182 or data.count(b'\xe2\x80\xa6') != 1:
    raise SystemExit('help size or structure changed: %d bytes' % len(data))
if hashlib.sha256(data).hexdigest() != '9b77eb6ca3f693c78c01283cfddc20a08b0fa74154f701604df46442cbaf2d71':
    raise SystemExit('help bytes changed')
PY
then
    pass "--help emits exact pinned bytes"
else
    fail "--help emits exact pinned bytes (exit $help_exact_rc)"
fi

guard_low_err=$("$BIN" --runs 1 'true && true' 2>&1 >/dev/null)
guard_low_rc=$?
guard_low_lines=$(printf '%s\n' "$guard_low_err" | wc -l | tr -d ' ')
if [ "$guard_low_rc" -eq 1 ] && [ "$guard_low_lines" = "4" ] && \
   printf '%s\n' "$guard_low_err" | grep -Fq "unquoted shell syntax ('&&')" && \
   ! printf '%s\n' "$guard_low_err" | grep -Fq 'warning:'; then
    pass "guard failure does not print low-run warning"
else
    fail "guard failure does not print low-run warning (exit $guard_low_rc, lines=$guard_low_lines)"
fi

list_out_file="$tmpdir/list-order.out"
"$BIN" --show-output -L x a,b --runs 1 "printf '%s\n' {x}" > "$list_out_file" 2>/dev/null
list_rc=$?
if [ "$list_rc" -eq 0 ] && python3 - "$list_out_file" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
values = [line for line in lines if line in ('a', 'b')]
if values != ['a', 'b']:
    raise SystemExit('list output order is %r' % (values,))
PY
then
    pass "-L runs two benchmarks in listed order"
else
    fail "-L runs two benchmarks in listed order (exit $list_rc)"
fi

ref_out_file="$tmpdir/reference-order.out"
"$BIN" --show-output --runs 1 -L par1 a,b -L par2 z,y \
    "printf 'c0:%s:%s\n' {par1} {par2}" \
    "printf 'c1:%s:%s\n' {par1} {par2}" > "$ref_out_file" 2>/dev/null
ref_rc=$?
if [ "$ref_rc" -eq 0 ] && python3 - "$ref_out_file" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
values = [line for line in lines if line.startswith(('c0:', 'c1:'))]
expected = [
    'c0:a:z', 'c1:a:z', 'c0:b:z', 'c1:b:z',
    'c0:a:y', 'c1:a:y', 'c0:b:y', 'c1:b:y',
]
if values != expected:
    raise SystemExit('reference expansion order is %r' % (values,))
PY
then
    pass "two lists and two commands follow reference expansion order"
else
    fail "two lists and two commands follow reference expansion order (exit $ref_rc)"
fi

param_json="$tmpdir/param.json"
param_csv="$tmpdir/param.csv"
param_md="$tmpdir/param.md"
"$BIN" -L x 1,2 --runs 1 --export-json "$param_json" --export-csv "$param_csv" \
    --export-markdown "$param_md" 'true' >/dev/null 2>&1
param_export_rc=$?
if [ "$param_export_rc" -eq 0 ] && python3 - "$param_json" "$param_csv" "$param_md" <<'PY'
import csv
import json
import sys

json_path, csv_path, md_path = sys.argv[1:4]
with open(json_path, newline='') as handle:
    doc = json.load(handle)
results = doc['results']
if len(results) != 2:
    raise SystemExit('parameter JSON result count is %d' % len(results))
if [entry['command'] for entry in results] != ['true', 'true']:
    raise SystemExit('parameter JSON commands differ')
for entry, expected in zip(results, ['1', '2']):
    if list(entry.keys()) != ['command', 'measurements', 'parameters', 'summary']:
        raise SystemExit('parameter JSON keys differ: %r' % (list(entry.keys()),))
    if entry['parameters'] != {'x': {'value': expected}}:
        raise SystemExit('parameter JSON object differs: %r' % (entry['parameters'],))
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
header = ['command', 'time_wall_clock_unit', 'time_wall_clock_mean',
          'time_wall_clock_stddev', 'time_wall_clock_median',
          'time_wall_clock_min', 'time_wall_clock_max',
          'memory_peak_resident_unit', 'memory_peak_resident_mean',
          'memory_peak_resident_stddev', 'memory_peak_resident_median',
          'memory_peak_resident_min', 'memory_peak_resident_max', 'parameter_x']
if rows[0] != header:
    raise SystemExit('parameter CSV header differs: %r' % (rows[0],))
if [row[0] for row in rows[1:]] != ['true', 'true']:
    raise SystemExit('parameter CSV commands differ')
if [row[-1] for row in rows[1:]] != ['1', '2']:
    raise SystemExit('parameter CSV values differ')
with open(md_path, newline='') as handle:
    lines = handle.read().splitlines()
cells1 = [cell.strip() for cell in lines[2].strip('|').split('|')]
cells2 = [cell.strip() for cell in lines[3].strip('|').split('|')]
if cells1[0] != '`true (x = 1)`' or cells2[0] != '`true (x = 2)`':
    raise SystemExit('parameter Markdown cells differ: %r %r' % (cells1[0], cells2[0]))
PY
then
    pass "parameter exports JSON CSV Markdown shapes"
else
    fail "parameter exports JSON CSV Markdown shapes (exit $param_export_rc)"
fi

scan_json="$tmpdir/scan.json"
scan_csv="$tmpdir/scan.csv"
"$BIN" -P n 1 3 --runs 1 --export-json "$scan_json" --export-csv "$scan_csv" \
    'true' >/dev/null 2>&1
scan_rc=$?
if [ "$scan_rc" -eq 0 ] && python3 - "$scan_json" "$scan_csv" <<'PY'
import csv
import json
import sys

json_path, csv_path = sys.argv[1:3]
with open(json_path, newline='') as handle:
    doc = json.load(handle)
values = [entry['parameters']['n']['value'] for entry in doc['results']]
if values != ['1', '2', '3']:
    raise SystemExit('integer scan JSON values differ: %r' % (values,))
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
if rows[0][-1] != 'parameter_n':
    raise SystemExit('integer scan CSV header differs: %r' % (rows[0],))
if [row[-1] for row in rows[1:]] != ['1', '2', '3']:
    raise SystemExit('integer scan CSV values differ')
PY
then
    pass "-P integer scan exports values 1, 2, 3"
else
    fail "-P integer scan exports values 1, 2, 3 (exit $scan_rc)"
fi

dec_json="$tmpdir/decimal.json"
dec_csv="$tmpdir/decimal.csv"
"$BIN" -P d 0.30 0.90 -D 0.30 --runs 1 --export-json "$dec_json" \
    --export-csv "$dec_csv" 'true' >/dev/null 2>&1
dec_rc=$?
if [ "$dec_rc" -eq 0 ] && python3 - "$dec_json" "$dec_csv" <<'PY'
import csv
import json
import sys

json_path, csv_path = sys.argv[1:3]
with open(json_path, newline='') as handle:
    doc = json.load(handle)
values = [entry['parameters']['d']['value'] for entry in doc['results']]
if values != ['0.30', '0.60', '0.90']:
    raise SystemExit('decimal scan JSON values differ: %r' % (values,))
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
if rows[0][-1] != 'parameter_d':
    raise SystemExit('decimal scan CSV header differs: %r' % (rows[0],))
if [row[-1] for row in rows[1:]] != ['0.30', '0.60', '0.90']:
    raise SystemExit('decimal scan CSV values differ')
PY
then
    pass "-P decimal scan preserves 0.30, 0.60, 0.90 formatting"
else
    fail "-P decimal scan preserves 0.30, 0.60, 0.90 formatting (exit $dec_rc)"
fi

escaped_csv="$tmpdir/escaped.csv"
"$BIN" -L x 'a\,b,c' --runs 1 --export-csv "$escaped_csv" 'true' >/dev/null 2>&1
escaped_rc=$?
if [ "$escaped_rc" -eq 0 ] && python3 - "$escaped_csv" <<'PY'
import csv
import sys

with open(sys.argv[1], newline='') as handle:
    rows = list(csv.reader(handle))
if rows[0][-1] != 'parameter_x':
    raise SystemExit('escaped list CSV header differs')
if [row[-1] for row in rows[1:]] != ['a,b', 'c']:
    raise SystemExit('escaped list CSV values differ: %r' % ([row[-1] for row in rows[1:]],))
PY
then
    pass "-L escaped comma list values and CSV quoting"
else
    fail "-L escaped comma list values and CSV quoting (exit $escaped_rc)"
fi

prep_file="$tmpdir/prep-lines"
: > "$prep_file"
"$BIN" --prepare "echo prep >> $prep_file" --warmup 1 --runs 2 'true' >/dev/null 2>&1
prep_rc=$?
prep_lines=$(wc -l < "$prep_file" | tr -d ' ')
if [ "$prep_rc" -eq 0 ] && [ "$prep_lines" = "3" ]; then
    pass "prepare runs before each warmup and recorded run"
else
    fail "prepare runs before each warmup and recorded run (exit $prep_rc, lines=$prep_lines)"
fi

prep_timed_out=$("$BIN" --prepare 'sleep 0.5' --warmup 0 --runs 2 'true' 2>/dev/null)
prep_timed_rc=$?
prep_mean=$(printf '%s\n' "$prep_timed_out" | python3 -c '
import re, sys
unit = {"ns": 1e-9, "µs": 1e-6, "us": 1e-6, "ms": 1e-3, "s": 1.0, "min": 60.0, "h": 3600.0}
for line in sys.stdin:
    if line.startswith("  Wall Time"):
        match = re.search(r"([0-9.]+)\s*(ns|µs|us|ms|s|min|h)\b", line)
        if match:
            print(float(match.group(1)) * unit[match.group(2)])
        break
')
if [ "$prep_timed_rc" -eq 0 ] && [ -n "$prep_mean" ] && \
   awk -v m="$prep_mean" 'BEGIN { exit !(m + 0 > 0.0 && m + 0 < 0.25) }'; then
    pass "prepare command is not timed (mean=$prep_mean)"
else
    fail "prepare command is not timed (exit $prep_timed_rc, mean=[$prep_mean])"
fi

prep_fail_json="$tmpdir/prep-fail.json"
prep_fail_out=$("$BIN" --prepare 'false' --runs 1 --export-json "$prep_fail_json" \
    'true' 2>"$tmpdir/prep-fail.err")
prep_fail_rc=$?
if [ "$prep_fail_rc" -eq 1 ] && [ -z "$prep_fail_out" ] && \
   [ -f "$prep_fail_json" ] && [ ! -s "$prep_fail_json" ] && \
   grep -Fq "Error: The preparation command failed: Command 'false' terminated with non-zero exit code 1" "$tmpdir/prep-fail.err"; then
    pass "prepare failure exits 1 with diagnostic, no report, and empty export file"
else
    fail "prepare failure exits 1 with diagnostic, no report, and empty export file (exit $prep_fail_rc)"
fi

prep_list_file="$tmpdir/prep-list"
: > "$prep_list_file"
"$BIN" -L x 1,2 --prepare "echo {x} >> $prep_list_file" --runs 1 --warmup 0 \
    'true' >/dev/null 2>&1
prep_list_rc=$?
if [ "$prep_list_rc" -eq 0 ] && python3 - "$prep_list_file" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
if lines != ['1', '2']:
    raise SystemExit('prepare parameter substitutions differ: %r' % (lines,))
PY
then
    pass "prepare substitutes per-benchmark parameter values"
else
    fail "prepare substitutes per-benchmark parameter values (exit $prep_list_rc)"
fi

"$BIN" -p a -p b 'true' >/dev/null 2>&1
prep_count_fail_rc=$?
"$BIN" -p true --runs 1 'true' 'true' >/dev/null 2>&1
prep_count_ok_rc=$?
if [ "$prep_count_fail_rc" -eq 1 ] && [ "$prep_count_ok_rc" -eq 0 ]; then
    pass "prepare count validation accepts one or N values"
else
    fail "prepare count validation accepts one or N values (exit $prep_count_fail_rc/$prep_count_ok_rc)"
fi

param_guard_err=$("$BIN" -L x 'a && b' --runs 1 'echo {x}' 2>&1 >/dev/null)
param_guard_rc=$?
param_literal_out=$("$BIN" --show-output -N -L x 'a && b' --runs 1 'echo {x}' 2>/dev/null)
param_literal_rc=$?
if [ "$param_guard_rc" -eq 1 ] && \
   printf '%s\n' "$param_guard_err" | grep -Fq "unquoted shell syntax ('&&')" && \
   [ "$param_literal_rc" -eq 0 ] && \
   printf '%s\n' "$param_literal_out" | grep -Fxq 'a && b'; then
    pass "guard checks expanded command lines and -N bypasses"
else
    fail "guard checks expanded command lines and -N bypasses (exit $param_guard_rc/$param_literal_rc)"
fi

shell_param_file="$tmpdir/shell-param.out"
"$BIN" --show-output -S -L x '1,2' --runs 1 'echo $(({x}+1))' > "$shell_param_file" 2>/dev/null
shell_param_rc=$?
if [ "$shell_param_rc" -eq 0 ] && python3 - "$shell_param_file" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
values = [line for line in lines if line in ('2', '3')]
if values != ['2', '3']:
    raise SystemExit('shell parameter output differs: %r' % (values,))
PY
then
    pass "shell mode passes substituted raw text to the shell"
else
    fail "shell mode passes substituted raw text to the shell (exit $shell_param_rc)"
fi

help_out=$("$BIN" --help 2>/dev/null)
if printf '%s\n' "$help_out" | grep -Fq -- '-S' && \
   printf '%s\n' "$help_out" | grep -Fq -- '-N' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--shell'; then
    pass "shell options listed in help"
else
    fail "shell options listed in help"
fi

# --env checks
unset A10ENV B10ENV P
env_one=$("$BIN" --show-output --env 'A10ENV=one B10ENV="two words"' --runs 1 \
    '/usr/bin/printenv A10ENV' 2>/dev/null)
env_one_rc=$?
if [ "$env_one_rc" -eq 0 ] && printf '%s\n' "$env_one" | grep -Fxq 'one'; then
    pass "--env assigns A10ENV=one in direct mode"
else
    fail "--env assigns A10ENV=one in direct mode (exit $env_one_rc)"
fi

env_both=$("$BIN" --show-output --env 'A10ENV=one B10ENV="two words"' --runs 1 \
    '/usr/bin/env' 2>/dev/null)
env_both_rc=$?
if [ "$env_both_rc" -eq 0 ] && \
   printf '%s\n' "$env_both" | grep -Fxq 'A10ENV=one' && \
   printf '%s\n' "$env_both" | grep -Fxq 'B10ENV=two words'; then
    pass "--env quoted value reaches direct child"
else
    fail "--env quoted value reaches direct child (exit $env_both_rc)"
fi

shell_env_both=$("$BIN" --show-output -S --env 'A10ENV=one B10ENV="two words"' --runs 1 \
    '/usr/bin/env' 2>/dev/null)
shell_env_rc=$?
if [ "$shell_env_rc" -eq 0 ] && \
   printf '%s\n' "$shell_env_both" | grep -Fxq 'A10ENV=one' && \
   printf '%s\n' "$shell_env_both" | grep -Fxq 'B10ENV=two words'; then
    pass "--env values reach shell mode child"
else
    fail "--env values reach shell mode child (exit $shell_env_rc)"
fi

env_prep_file="$tmpdir/env-prep"
: > "$env_prep_file"
env_prep_out=$("$BIN" --show-output --env 'A10ENV=prepone' \
    --prepare "printenv A10ENV >> $env_prep_file" --runs 1 \
    '/usr/bin/printenv A10ENV' 2>/dev/null)
env_prep_rc=$?
if [ "$env_prep_rc" -eq 0 ] && \
   printf '%s\n' "$env_prep_out" | grep -Fxq 'prepone' && \
   [ "$(cat "$env_prep_file")" = "prepone" ]; then
    pass "--env applies to prepare and benchmark child"
else
    fail "--env applies to prepare and benchmark child (exit $env_prep_rc)"
fi

shell_env_prep_file="$tmpdir/shell-env-prep"
: > "$shell_env_prep_file"
"$BIN" -S --env 'A10ENV=shellprep' \
    --prepare "printenv A10ENV >> $shell_env_prep_file" --runs 1 'true' \
    >/dev/null 2>&1
shell_env_prep_rc=$?
if [ "$shell_env_prep_rc" -eq 0 ] && \
   [ "$(cat "$shell_env_prep_file")" = "shellprep" ]; then
    pass "--env applies to shell mode prepare and benchmark child"
else
    fail "--env applies to shell mode prepare and benchmark child (exit $shell_env_prep_rc)"
fi

restore_out=$(A10ENV=original "$BIN" --show-output --env 'A10ENV=first' --env '' --runs 1 \
    '/usr/bin/printenv A10ENV' '/usr/bin/printenv A10ENV' 2>/dev/null)
restore_rc=$?
restore_lines=$(printf '%s\n' "$restore_out" | grep -Ex 'first|original')
restore_expected=$(printf 'first\noriginal')
if [ "$restore_rc" -eq 0 ] && [ "$restore_lines" = "$restore_expected" ]; then
    pass "--env restores original value between commands"
else
    fail "--env restores original value between commands (exit $restore_rc)"
fi

absent_restore_out=$(env -u A10ENV "$BIN" --show-output -S --env 'A10ENV=only1' --env '' --runs 1 \
    'if [ -n "${A10ENV+x}" ]; then echo "set:$A10ENV"; else echo unset; fi' \
    'if [ -n "${A10ENV+x}" ]; then echo "set:$A10ENV"; else echo unset; fi' \
    2>/dev/null)
absent_restore_rc=$?
absent_restore_lines=$(printf '%s\n' "$absent_restore_out" | grep -Ex 'set:only1|unset')
absent_restore_expected=$(printf 'set:only1\nunset')
if [ "$absent_restore_rc" -eq 0 ] && \
   [ "$absent_restore_lines" = "$absent_restore_expected" ]; then
    pass "--env restores absent variable between commands"
else
    fail "--env restores absent variable between commands (exit $absent_restore_rc)"
fi

kept_out=$(HYPERFART_TEST_ENV=kept "$BIN" --show-output --env '' --runs 1 \
    '/usr/bin/printenv HYPERFART_TEST_ENV' 2>/dev/null)
kept_rc=$?
if [ "$kept_rc" -eq 0 ] && printf '%s\n' "$kept_out" | grep -Fxq 'kept'; then
    pass "--env empty text leaves inherited environment unchanged"
else
    fail "--env empty text leaves inherited environment unchanged (exit $kept_rc)"
fi
env -u A10ENV "$BIN" --env '' --runs 1 '/usr/bin/printenv A10ENV' >/dev/null 2>&1
check_eq "--env empty text leaves absent variable absent" 1 "$?"

p_out=$(env -u P "$BIN" --show-output --env 'P={x}' -L x 1,2 --runs 1 \
    '/usr/bin/printenv P' 2>/dev/null)
p_rc=$?
p_lines=$(printf '%s\n' "$p_out" | grep -Ex '1|2')
p_expected=$(printf '1\n2')
if [ "$p_rc" -eq 0 ] && [ "$p_lines" = "$p_expected" ]; then
    pass "--env substitutes placeholders per expanded command"
else
    fail "--env substitutes placeholders per expanded command (exit $p_rc)"
fi

two_env_out=$(env -u A10ENV "$BIN" --show-output --env 'A10ENV=one' --env 'A10ENV=two' \
    -L x 1,2 --runs 1 '/usr/bin/printenv A10ENV' 2>/dev/null)
two_env_rc=$?
two_env_lines=$(printf '%s\n' "$two_env_out" | grep -Ex 'one|two')
two_env_expected=$(printf 'one\ntwo')
if [ "$two_env_rc" -eq 0 ] && [ "$two_env_lines" = "$two_env_expected" ]; then
    pass "--env accepted once per expanded command"
else
    fail "--env accepted once per expanded command (exit $two_env_rc)"
fi

"$BIN" --env A=1 --env A=2 'true' >/dev/null 2>&1
check_eq "--env count mismatch exits 1" 1 "$?"
"$BIN" --env A=1 --env A=2 --env A=3 -L x 1,2 'true' >/dev/null 2>&1
check_eq "--env count mismatch after expansion exits 1" 1 "$?"
"$BIN" --env bad 'true' >/dev/null 2>&1
check_eq "invalid --env syntax exits 1" 1 "$?"

# --ignore-failure checks
ignored_json="$tmpdir/ignored.json"
ignored_out=$("$BIN" -i --runs 1 --export-json "$ignored_json" 'false' \
    2>"$tmpdir/ignored.err")
ignored_rc=$?
if [ "$ignored_rc" -eq 0 ] && \
   printf '%s\n' "$ignored_out" | grep -Fq 'Benchmark 1: false (1 run)' && \
   [ "$(sed -n '1p' "$tmpdir/ignored.err")" = " " ] && \
   [ "$(sed -n '2p' "$tmpdir/ignored.err")" = "  Warning: Ignoring non-zero exit code." ] && \
   [ "$(wc -l < "$tmpdir/ignored.err" | tr -d ' ')" = "2" ] && \
   python3 - "$ignored_json" <<'PY'
import json
import sys

with open(sys.argv[1], newline='') as handle:
    doc = json.load(handle)
measurements = doc['results'][0]['measurements']
if len(measurements) != 1:
    raise SystemExit('ignored failure measurement count differs')
if measurements[0]['exit_code'] != 1:
    raise SystemExit('ignored failure exit_code is not 1: %r' % (measurements[0]['exit_code'],))
value = measurements[0]['time_wall_clock']['value']
if not isinstance(value, (int, float)) or value < 0:
    raise SystemExit('ignored failure time is not numeric')
PY
then
    pass "-i false exits 0 with measurement, warning, and JSON exit_code 1"
else
    fail "-i false exits 0 with measurement, warning, and JSON exit_code 1 (exit $ignored_rc)"
fi

"$BIN" --ignore-failure=1 --runs 1 'false' >/dev/null 2>&1
check_eq "--ignore-failure=1 false exits 0" 0 "$?"

spec_fail_err=$("$BIN" --ignore-failure=2 --runs 1 'false' 2>&1 >/dev/null)
spec_fail_rc=$?
if [ "$spec_fail_rc" -eq 1 ] && \
   printf '%s\n' "$spec_fail_err" | grep -Fq 'terminated with non-zero exit code 1'; then
    pass "--ignore-failure=2 false exits 1 as before"
else
    fail "--ignore-failure=2 false exits 1 as before (exit $spec_fail_rc)"
fi

spec_sh_err=$("$BIN" --ignore-failure=1 --runs 1 'sh -c "exit 2"' 2>&1 >/dev/null)
spec_sh_rc=$?
if [ "$spec_sh_rc" -eq 1 ] && \
   printf '%s\n' "$spec_sh_err" | grep -Fq 'terminated with non-zero exit code 2'; then
    pass "--ignore-failure=1 rejects exit code 2"
else
    fail "--ignore-failure=1 rejects exit code 2 (exit $spec_sh_rc)"
fi

"$BIN" -i --warmup 1 --runs 1 'false' >/dev/null 2>"$tmpdir/warmup-ignore.err"
warmup_ignore_rc=$?
if [ "$warmup_ignore_rc" -eq 0 ] && \
   [ "$(sed -n '2p' "$tmpdir/warmup-ignore.err")" = "  Warning: Ignoring non-zero exit code." ] && \
   [ "$(grep -c 'Warning: Ignoring non-zero exit code.' "$tmpdir/warmup-ignore.err")" = "1" ]; then
    pass "-i ignores warmup failure and warns once for recorded failure"
else
    fail "-i ignores warmup failure and warns once for recorded failure (exit $warmup_ignore_rc)"
fi

"$BIN" -i --runs 2 'false' >/dev/null 2>"$tmpdir/plural-ignore.err"
plural_ignore_rc=$?
if [ "$plural_ignore_rc" -eq 0 ] && \
   [ "$(sed -n '2p' "$tmpdir/plural-ignore.err")" = "  Warning: Ignoring non-zero exit code." ] && \
   [ "$(grep -c 'Warning: Ignoring non-zero exit code.' "$tmpdir/plural-ignore.err")" = "1" ]; then
    pass "ignored failure warning appears once per command for count 2"
else
    fail "ignored failure warning appears once per command for count 2 (exit $plural_ignore_rc)"
fi

signal_json="$tmpdir/signal.json"
"$BIN" -i --runs 1 --export-json "$signal_json" 'sh -c "kill -TERM $$"' \
    >/dev/null 2>"$tmpdir/signal-ignore.err"
signal_rc=$?
if [ "$signal_rc" -eq 0 ] && \
   grep -Fq '  Warning: Ignoring non-zero exit code.' "$tmpdir/signal-ignore.err" && \
   python3 - "$signal_json" <<'PY'
import json
import sys

with open(sys.argv[1], newline='') as handle:
    doc = json.load(handle)
measurement = doc['results'][0]['measurements'][0]
if measurement['exit_code'] != 143:
    raise SystemExit('signal exit_code is not 143: %r' % (measurement['exit_code'],))
PY
then
    pass "-i ignores signal termination and JSON exit_code is 143"
else
    fail "-i ignores signal termination and JSON exit_code is 143 (exit $signal_rc)"
fi

signal_spec_err=$("$BIN" --ignore-failure=1 --runs 1 'sh -c "kill -TERM $$"' \
    2>&1 >/dev/null)
signal_spec_rc=$?
if [ "$signal_spec_rc" -eq 1 ] && \
   printf '%s\n' "$signal_spec_err" | grep -Fq 'was terminated by a signal'; then
    pass "--ignore-failure=1 rejects signal termination"
else
    fail "--ignore-failure=1 rejects signal termination (exit $signal_spec_rc)"
fi

shown_out=$("$BIN" --show-output --runs 1 "printf 'shown\n'" 2>/dev/null)
shown_rc=$?
default_shown_out=$("$BIN" --runs 1 "printf 'shown\n'" 2>/dev/null)
default_shown_rc=$?
if [ "$shown_rc" -eq 0 ] && [ "$default_shown_rc" -eq 0 ] && \
   printf '%s\n' "$shown_out" | grep -Fxq 'shown' && \
   ! printf '%s\n' "$default_shown_out" | grep -Fxq 'shown'; then
    pass "--show-output inherits output and default suppresses it"
else
    fail "--show-output inherits output and default suppresses it (exit $shown_rc/$default_shown_rc)"
fi

help_out=$("$BIN" --help 2>/dev/null)
if printf '%s\n' "$help_out" | grep -Fq -- '--env' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--ignore-failure' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--show-output'; then
    pass "environment and failure options listed in help"
else
    fail "environment and failure options listed in help"
fi

# lifecycle checks
lifecycle_log="$tmpdir/lifecycle.log"
: > "$lifecycle_log"
bench_cmd="$tmpdir/bench-log"
printf '#!/bin/sh\necho bench >> "%s"\n' "$lifecycle_log" > "$bench_cmd"
chmod +x "$bench_cmd"
"$BIN" --warmup 1 --runs 1 \
    --setup "echo setup >> $lifecycle_log" \
    --prepare "echo prep >> $lifecycle_log" \
    --conclude "echo conclude >> $lifecycle_log" \
    --cleanup "echo cleanup >> $lifecycle_log" \
    "$bench_cmd" >/dev/null 2>&1
seq_rc=$?
if [ "$seq_rc" -eq 0 ] && python3 - "$lifecycle_log" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
expected = ['setup', 'prep', 'bench', 'conclude', 'prep', 'bench', 'conclude', 'cleanup']
if lines != expected:
    raise SystemExit('lifecycle sequence differs: %r' % (lines,))
PY
then
    pass "lifecycle sequence setup prep bench conclude prep bench conclude cleanup"
else
    fail "lifecycle sequence setup prep bench conclude prep bench conclude cleanup (exit $seq_rc)"
fi

param_log="$tmpdir/lifecycle-param.log"
: > "$param_log"
bench_param="$tmpdir/bench-param"
cat > "$bench_param" <<SH
#!/bin/sh
printf 'bench:%s\n' "\$1" >> "$param_log"
SH
chmod +x "$bench_param"
"$BIN" -L x 1,2 --warmup 0 --runs 1 \
    -s "echo setup:{x} >> $param_log" \
    -p "echo prep:{x} >> $param_log" \
    -C "echo conclude:{x} >> $param_log" \
    -c "echo cleanup:{x} >> $param_log" \
    "$bench_param {x}" >/dev/null 2>&1
param_life_rc=$?
if [ "$param_life_rc" -eq 0 ] && python3 - "$param_log" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
expected = [
    'setup:1', 'prep:1', 'bench:1', 'conclude:1', 'cleanup:1',
    'setup:2', 'prep:2', 'bench:2', 'conclude:2', 'cleanup:2',
]
if lines != expected:
    raise SystemExit('parameter lifecycle sequence differs: %r' % (lines,))
PY
then
    pass "lifecycle substitutes parameters and runs setup/cleanup once per command"
else
    fail "lifecycle substitutes parameters and runs setup/cleanup once per command (exit $param_life_rc)"
fi

life_env_log="$tmpdir/lifecycle-env.log"
: > "$life_env_log"
env -u LIFECYCLE_ENV "$BIN" --env 'LIFECYCLE_ENV=visible' --warmup 1 --runs 1 \
    --setup "printenv LIFECYCLE_ENV >> $life_env_log" \
    --conclude "printenv LIFECYCLE_ENV >> $life_env_log" \
    --cleanup "printenv LIFECYCLE_ENV >> $life_env_log" \
    'true' >/dev/null 2>&1
life_env_rc=$?
if [ "$life_env_rc" -eq 0 ] && python3 - "$life_env_log" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
if lines != ['visible'] * 4:
    raise SystemExit('lifecycle env output differs: %r' % (lines,))
PY
then
    pass "lifecycle commands see --env overrides"
else
    fail "lifecycle commands see --env overrides (exit $life_env_rc)"
fi

lifesh="$tmpdir/lifesh"
lifesh_log="$tmpdir/lifesh.log"
: > "$lifesh_log"
cat > "$lifesh" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$LIFESHELL_LOG"
exec /bin/sh "$@"
SH
chmod +x "$lifesh"
life_shell_out=$(LIFESHELL_LOG="$lifesh_log" "$BIN" --show-output --shell "$lifesh" \
    --setup 'echo setup-ran' --cleanup 'echo cleanup-ran' \
    --warmup 0 --runs 1 'true' 2>/dev/null)
life_shell_rc=$?
if [ "$life_shell_rc" -eq 0 ] && \
   printf '%s\n' "$life_shell_out" | grep -Fxq 'setup-ran' && \
   printf '%s\n' "$life_shell_out" | grep -Fxq 'cleanup-ran' && \
   python3 - "$lifesh_log" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
expected = ['-c '] * 50 + ['-c echo setup-ran', '-c true', '-c echo cleanup-ran']
if lines != expected:
    raise SystemExit('custom shell lifecycle log differs: %r' % (lines,))
PY
then
    pass "lifecycle commands use the selected custom shell in shell mode"
else
    fail "lifecycle commands use the selected custom shell in shell mode (exit $life_shell_rc)"
fi

empty_life_log="$tmpdir/empty-life.log"
: > "$empty_life_log"
LIFESHELL_LOG="$empty_life_log" "$BIN" --shell "$lifesh" \
    --setup= --prepare= --conclude= --cleanup= --warmup 0 --runs 1 'true' >/dev/null 2>&1
empty_life_rc=$?
if [ "$empty_life_rc" -eq 0 ] && python3 - "$empty_life_log" <<'PY'
import sys

lines = open(sys.argv[1]).read().splitlines()
expected = ['-c '] * 50 + ['-c ', '-c ', '-c true', '-c ', '-c ']
if lines != expected:
    raise SystemExit('empty lifecycle shell log differs: %r' % (lines,))
PY
then
    pass "empty lifecycle values run through the selected shell"
else
    fail "empty lifecycle values run through the selected shell (exit $empty_life_rc)"
fi

fail_setup_json="$tmpdir/fail-setup.json"
fail_setup_out=$("$BIN" --setup 'false' --runs 1 --export-json "$fail_setup_json" \
    'true' 2>"$tmpdir/fail-setup.err")
fail_setup_rc=$?
if [ "$fail_setup_rc" -eq 1 ] && [ -f "$fail_setup_json" ] && [ ! -s "$fail_setup_json" ] && \
   ! printf '%s\n' "$fail_setup_out" | grep -Fq 'Benchmark ' && \
   grep -Fq "Error: The setup command failed: Command 'false' terminated with non-zero exit code 1" \
       "$tmpdir/fail-setup.err"; then
    pass "setup failure exits 1 with message, no report, and empty export file"
else
    fail "setup failure exits 1 with message, no report, and empty export file (exit $fail_setup_rc)"
fi

fail_conclude_json="$tmpdir/fail-conclude.json"
fail_conclude_out=$("$BIN" --conclude 'false' --warmup 1 --runs 1 \
    --export-json "$fail_conclude_json" 'true' 2>"$tmpdir/fail-conclude.err")
fail_conclude_rc=$?
if [ "$fail_conclude_rc" -eq 1 ] && [ -f "$fail_conclude_json" ] && [ ! -s "$fail_conclude_json" ] && \
   ! printf '%s\n' "$fail_conclude_out" | grep -Fq 'Benchmark ' && \
   grep -Fq "Error: The conclusion command failed: Command 'false' terminated with non-zero exit code 1" \
       "$tmpdir/fail-conclude.err"; then
    pass "conclusion failure exits 1 with message, no report, and empty export file"
else
    fail "conclusion failure exits 1 with message, no report, and empty export file (exit $fail_conclude_rc)"
fi

fail_cleanup_json="$tmpdir/fail-cleanup.json"
fail_cleanup_out=$("$BIN" --cleanup 'false' --runs 1 --export-json "$fail_cleanup_json" \
    'true' 2>"$tmpdir/fail-cleanup.err")
fail_cleanup_rc=$?
if [ "$fail_cleanup_rc" -eq 1 ] && [ -f "$fail_cleanup_json" ] && [ ! -s "$fail_cleanup_json" ] && \
   printf '%s\n' "$fail_cleanup_out" | grep -Fq 'Benchmark 1: true (1 run)' && \
   grep -Fq "Error: The cleanup command failed: Command 'false' terminated with non-zero exit code 1" \
       "$tmpdir/fail-cleanup.err"; then
    pass "cleanup failure prints report, leaves empty export file, and exits 1"
else
    fail "cleanup failure prints report, leaves empty export file, and exits 1 (exit $fail_cleanup_rc)"
fi

fail_ignore_err=$("$BIN" -i --conclude 'false' --runs 1 'true' 2>&1 >/dev/null)
fail_ignore_rc=$?
if [ "$fail_ignore_rc" -eq 1 ] && \
   printf '%s\n' "$fail_ignore_err" | grep -Fq "Error: The conclusion command failed: Command 'false' terminated with non-zero exit code 1"; then
    pass "-i does not ignore a failing conclusion command"
else
    fail "-i does not ignore a failing conclusion command (exit $fail_ignore_rc)"
fi

"$BIN" -C a -C b 'true' >/dev/null 2>&1
check_eq "--conclude count mismatch exits 1" 1 "$?"

# increment 5 exact failure diagnostics
check_failure_diagnostic() {
    label=$1
    expected=$2
    shift 2
    out=$("$@" 2>"$tmpdir/failure-diagnostic.err")
    rc=$?
    err=$(cat "$tmpdir/failure-diagnostic.err")
    if [ "$rc" -eq 1 ] && [ -z "$out" ] && [ "$err" = "$expected" ]; then
        pass "$label"
    else
        fail "$label (exit $rc, stdout [$out], stderr [$err])"
    fi
}
fail_iter_script="$tmpdir/fail-at-iteration-1.sh"
fail_warmup_script="$tmpdir/fail-at-warmup-1.sh"
cat > "$fail_iter_script" <<'SH'
#!/bin/sh
[ "${HYPERFINE_ITERATION:-}" = "1" ] && exit 1
exit 0
SH
chmod +x "$fail_iter_script"
cat > "$fail_warmup_script" <<'SH'
#!/bin/sh
[ "${HYPERFINE_ITERATION:-}" = "warmup-1" ] && exit 1
exit 0
SH
chmod +x "$fail_warmup_script"
bench_i1_cmd="sh $fail_iter_script"
warmup_i1_cmd="sh $fail_warmup_script"
bench_help="Use the '-i'/'--ignore-failure' option if you want to ignore this. Alternatively, use the '--show-output' option to debug what went wrong."
lifecycle_help="Use the '--show-output' option to debug what went wrong. Append ' || true' to the command if this failure can be ignored."

check_failure_diagnostic "first benchmark failure wording is exact" \
    "Error: Command 'false' terminated with non-zero exit code 1 in the first benchmark run. $bench_help" \
    "$BIN" --runs 1 --style none false

check_failure_diagnostic "benchmark iteration 1 failure wording is exact" \
    "Error: Command '$bench_i1_cmd' terminated with non-zero exit code 1 in benchmark iteration 1. $bench_help" \
    "$BIN" --runs 3 --style none "$bench_i1_cmd"

check_failure_diagnostic "warmup iteration 1 failure wording is exact" \
    "Error: Command '$warmup_i1_cmd' terminated with non-zero exit code 1 in warmup iteration 1. $bench_help" \
    "$BIN" --warmup 2 --runs 1 --style none "$warmup_i1_cmd"

check_failure_diagnostic "prepare failure wording is exact" \
    "Error: The preparation command failed: Command 'false' terminated with non-zero exit code 1 in the first benchmark run. $lifecycle_help" \
    "$BIN" --prepare false --runs 1 --style none true

check_failure_diagnostic "conclude failure wording is exact" \
    "Error: The conclusion command failed: Command 'false' terminated with non-zero exit code 1 in the first benchmark run. $lifecycle_help" \
    "$BIN" --conclude false --runs 1 --style none true

check_failure_diagnostic "setup failure wording is exact" \
    "Error: The setup command failed: Command 'false' terminated with non-zero exit code 1 in a non-benchmark run. $lifecycle_help" \
    "$BIN" --setup false --runs 1 --style none true

check_failure_diagnostic "cleanup failure wording is exact" \
    "Error: The cleanup command failed: Command 'false' terminated with non-zero exit code 1 in a non-benchmark run. $lifecycle_help" \
    "$BIN" --cleanup false --runs 1 --style none true

check_failure_diagnostic "shell first-run failure wording is exact" \
    "Error: Command 'false' terminated with non-zero exit code 1 in the first benchmark run. $bench_help" \
    "$BIN" -S --runs 1 --style none false

check_failure_diagnostic "debug command failure wording is exact" \
    "Error: Invalid --debug-mode command 'badcmd': expected 'sleep <seconds>'" \
    "$BIN" --debug-mode -r 1 badcmd

check_failure_diagnostic "prepare warmup iteration 1 failure wording is exact" \
    "Error: The preparation command failed: Command '$warmup_i1_cmd' terminated with non-zero exit code 1 in warmup iteration 1. $lifecycle_help" \
    "$BIN" --prepare "$warmup_i1_cmd" --warmup 2 --runs 1 --style none true

check_failure_diagnostic "prepare benchmark iteration 1 failure wording is exact" \
    "Error: The preparation command failed: Command '$bench_i1_cmd' terminated with non-zero exit code 1 in benchmark iteration 1. $lifecycle_help" \
    "$BIN" --prepare "$bench_i1_cmd" --warmup 0 --runs 3 --style none true

check_failure_diagnostic "conclude warmup iteration 1 failure wording is exact" \
    "Error: The conclusion command failed: Command '$warmup_i1_cmd' terminated with non-zero exit code 1 in warmup iteration 1. $lifecycle_help" \
    "$BIN" --conclude "$warmup_i1_cmd" --warmup 2 --runs 1 --style none true

check_failure_diagnostic "conclude benchmark iteration 1 failure wording is exact" \
    "Error: The conclusion command failed: Command '$bench_i1_cmd' terminated with non-zero exit code 1 in benchmark iteration 1. $lifecycle_help" \
    "$BIN" --conclude "$bench_i1_cmd" --warmup 0 --runs 3 --style none true

help_out=$("$BIN" --help 2>/dev/null)
if printf '%s\n' "$help_out" | grep -Fq -- '--setup' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--conclude' && \
   printf '%s\n' "$help_out" | grep -Fq -- '--cleanup'; then
    pass "lifecycle options listed in help"
else
    fail "lifecycle options listed in help"
fi

# --metrics checks
metrics_usage_fail() {
    label=$1
    shift
    err=$("$@" 2>&1 >/dev/null)
    rc=$?
    if [ "$rc" -eq 2 ] && [ -n "$err" ]; then
        pass "$label"
    else
        fail "$label (exit $rc)"
    fi
}

metrics_validation_error() {
    label=$1
    expected=$2
    shift 2
    err=$("$@" 2>&1 >/dev/null)
    rc=$?
    if [ "$rc" -eq 1 ] && printf '%s\n' "$err" | grep -Fq "$expected"; then
        pass "$label"
    else
        fail "$label (exit $rc)"
    fi
}

"$BIN" --metrics time --runs 1 'true' >/dev/null 2>&1
check_eq "--metrics time exits 0" 0 "$?"
"$BIN" --metrics=time --runs 1 'true' >/dev/null 2>&1
check_eq "--metrics=time exits 0" 0 "$?"
"$BIN" --metrics all --runs 1 'true' >/dev/null 2>&1
check_eq "--metrics all exits 0" 0 "$?"
"$BIN" --metrics memory_peak_resident,time_wall_clock --runs 1 'true' >/dev/null 2>&1
check_eq "--metrics memory-first list exits 0" 0 "$?"
metrics_usage_fail "missing --metrics value exits 2" "$BIN" --metrics
metrics_usage_fail "repeated --metrics option exits 2" "$BIN" \
    --metrics time --metrics=all 'true'
metrics_validation_error "empty --metrics value exits 1 with reference diagnostic" \
    "Error: Unknown metric ''. Expected one of:" "$BIN" --metrics '' 'true'
metrics_validation_error "empty --metrics= value exits 1 with reference diagnostic" \
    "Error: Unknown metric ''. Expected one of:" "$BIN" --metrics= 'true'
metrics_validation_error "unknown --metrics name exits 1 with reference diagnostic" \
    "Error: Unknown metric 'bogus'. Expected one of:" "$BIN" --metrics bogus 'true'
shell_counter_err=$("$BIN" -S --metrics cpu_cycles -r 1 'true' 2>&1 >/dev/null)
shell_counter_rc=$?
if [ "$shell_counter_rc" -eq 1 ] && \
   [ "$shell_counter_err" = "Error: Metric 'cpu_cycles' is unavailable when a shell is enabled" ]; then
    pass "explicit counter with shell exits 1 with reference diagnostic"
else
    fail "explicit counter with shell exits 1 with reference diagnostic (exit $shell_counter_rc: $shell_counter_err)"
fi
metrics_validation_error "counter rejects time unit" \
    "Error: Unit 'ms' is not valid for metric 'cpu_cycles'. Expected one of: count, k, M, B" \
    "$BIN" --metrics cpu_cycles:ms 'true'
metrics_validation_error "time rejects counter unit" \
    "Error: Unit 'count' is not valid for metric 'time_wall_clock'. Expected one of:" \
    "$BIN" --metrics time_wall_clock:count 'true'
metrics_validation_error "memory rejects counter unit" \
    "Error: Unit 'k' is not valid for metric 'memory_peak_resident'. Expected one of:" \
    "$BIN" --metrics memory_peak_resident:k 'true'
counter_probe_err=$("$BIN" --metrics cpu_cycles --runs 1 'true' 2>&1 >/dev/null)
counter_probe_rc=$?
counters_available=0
if [ "$counter_probe_rc" -eq 0 ]; then
    counters_available=1
    pass "explicit cpu_cycles direct run exits 0"
elif [ "$counter_probe_rc" -eq 1 ] && \
     printf '%s\n' "$counter_probe_err" | grep -Fq "Error: Metric 'cpu_cycles' is unavailable for 'true'. Check platform support and hardware-counter permissions."; then
    pass "explicit counter collection unavailable with reference post-collection diagnostic"
    printf 'skip: hardware counter access unavailable on this host; counter collection checks skipped\n'
else
    fail "explicit cpu_cycles direct run or unavailable diagnostic (exit $counter_probe_rc: $counter_probe_err)"
fi
metrics_validation_error "duplicate --metrics name exits 1 with reference diagnostic" \
    "Error: Metric 'time_cpu' was selected more than once" "$BIN" \
    --metrics time_cpu,time_cpu 'true'
metrics_validation_error "preset mixed --metrics exits 1 with reference diagnostic" \
    "Error: Unknown metric 'time'. Expected one of:" "$BIN" \
    --metrics time,time_cpu 'true'
metrics_validation_error "preset repeated --metrics exits 1 with reference diagnostic" \
    "Error: Unknown metric 'time'. Expected one of:" "$BIN" \
    --metrics time,time 'true'
"$BIN" --metrics time_wall_clock:ms --runs 1 'true' >/dev/null 2>&1
check_eq "metric unit suffix exits 0" 0 "$?"
metrics_validation_error "metric empty unit exits 1 with reference diagnostic" \
    "Error: Unit '' is not valid for metric 'time_wall_clock'. Expected one of:" "$BIN" \
    --metrics time_wall_clock: 'true'
metrics_validation_error "metric mismatched unit exits 1 with reference diagnostic" \
    "Error: Unit 'MiB' is not valid for metric 'time_wall_clock'. Expected one of:" "$BIN" \
    --metrics time_wall_clock:MiB 'true'
metrics_validation_error "memory mismatched unit exits 1 with reference diagnostic" \
    "Error: Unit 'ms' is not valid for metric 'memory_peak_resident'. Expected one of:" "$BIN" \
    --metrics memory_peak_resident:ms 'true'
metrics_validation_error "metric duplicate different units exits 1 with reference diagnostic" \
    "Error: Metric 'time_wall_clock' was selected more than once" "$BIN" \
    --metrics time_wall_clock:ms,time_wall_clock:s 'true'
metrics_validation_error "preset metric unit exits 1 with reference diagnostic" \
    "Error: Unknown metric 'time'. Expected one of:" "$BIN" \
    --metrics time:ms 'true'
metrics_validation_error "empty --metrics element exits 1 with reference diagnostic" \
    "Error: Unknown metric ''. Expected one of:" "$BIN" \
    --metrics time_wall_clock,,time_cpu 'true'

"$BIN" --runs 1 'sleep 0.05' > "$tmpdir/metrics-default.out" 2>/dev/null
metrics_default_rc=$?
if [ "$metrics_default_rc" -eq 0 ] && python3 - "$tmpdir/metrics-default.out" <<'PY'
import re
import sys

lines = open(sys.argv[1], encoding='utf-8').read().splitlines()
if any(line.startswith('Command: ') or line.endswith(']:') for line in lines):
    raise SystemExit('legacy report layout remains')
labels = [line[2:].split()[0:1] for line in lines if line.startswith('  ')]
def row_value(label):
    for line in lines:
        if line.startswith('  ' + label) and (len(line) == 2 + len(label) or line[2 + len(label)] == ' '):
            return line[2 + len(label):]
    raise SystemExit('missing row %s' % label)
def parse_time(text):
    match = re.search(r'([0-9]+\.[0-9]+) (ns|µs|ms|s|min|h)\b', text)
    if not match:
        raise SystemExit('time row format differs: %r' % text)
    units = {'ns': 1e-9, 'µs': 1e-6, 'ms': 1e-3, 's': 1.0, 'min': 60.0, 'h': 3600.0}
    return float(match.group(1)) * units[match.group(2)], match.group(2)
def parse_memory(text):
    match = re.search(r'([0-9]+\.[0-9]+) (B|KiB|MiB|GiB|TiB)\b', text)
    if not match:
        raise SystemExit('memory row format differs: %r' % text)
    units = {'B': 1.0, 'KiB': 1024.0, 'MiB': 1048576.0, 'GiB': 1073741824.0, 'TiB': 1099511627776.0}
    return float(match.group(1)) * units[match.group(2)]
if not any(line.startswith('  Wall Time') for line in lines) or not any(line.startswith('  Memory') for line in lines):
    raise SystemExit('default report missing wall or memory row')
if any(line.startswith('  CPU time') or line.startswith('  User time') or line.startswith('  System time') for line in lines):
    raise SystemExit('default report has non-default time metric row')
wall_value, wall_unit = parse_time(row_value('Wall Time'))
if not (0.045 <= wall_value <= 10.0):
    raise SystemExit('default report wall mean out of range: %r' % wall_value)
if parse_memory(row_value('Memory')) <= 0:
    raise SystemExit('default report memory mean is not positive')
outliers = [line for line in lines if line.startswith('Outliers: ')]
if outliers != ['Outliers: Wall Time 0, Memory 0'] and not (
        len(outliers) == 1 and re.match(r'^Outliers: Wall Time [0-9]+, Memory [0-9]+$', outliers[0])):
    raise SystemExit('default report outliers line differs: %r' % (outliers,))
ci_lines = [line for line in lines if line.startswith('95% CI ')]
if len(ci_lines) != 1 or not ci_lines[0].startswith('95% CI [' + wall_unit + ']: '):
    raise SystemExit('default report CI lines differ: %r' % (ci_lines,))
PY
then
    pass "default report prints wall and wait4 memory table rows"
else
    fail "default report prints wall and wait4 memory table rows (exit $metrics_default_rc)"
fi

"$BIN" --metrics time --runs 1 'sleep 0.05' > "$tmpdir/metrics-time.out" 2>/dev/null
metrics_time_rc=$?
if [ "$metrics_time_rc" -eq 0 ] && python3 - "$tmpdir/metrics-time.out" <<'PY'
import re
import sys

lines = open(sys.argv[1], encoding='utf-8').read().splitlines()
labels = ['Wall Time', 'CPU time', 'User time', 'System time']
units = {'ns': 1e-9, 'µs': 1e-6, 'ms': 1e-3, 's': 1.0, 'min': 60.0, 'h': 3600.0}
means = {}
resolutions = {}
for label in labels:
    for line in lines:
        if line.startswith('  ' + label) and (len(line) == 2 + len(label) or line[2 + len(label)] == ' '):
            match = re.search(r'([0-9]+\.[0-9]+) (ns|µs|ms|s|min|h)\b', line[2 + len(label):])
            if not match:
                raise SystemExit('%s row format differs: %r' % (label, line))
            decimals = len(match.group(1).split('.')[1])
            scale = units[match.group(2)]
            means[label] = float(match.group(1)) * scale
            resolutions[label] = 0.5 * (10.0 ** (-decimals)) * scale
            break
    else:
        raise SystemExit('missing %s row' % label)
if list(means) != labels:
    raise SystemExit('--metrics time row order differs: %r' % (list(means),))
if means['Wall Time'] <= 0:
    raise SystemExit('--metrics time wall mean is not positive')
if means['CPU time'] < 0 or means['User time'] < 0 or means['System time'] < 0:
    raise SystemExit('--metrics time CPU or user or system is negative')
tolerance = resolutions['CPU time'] + resolutions['User time'] + resolutions['System time'] + 1e-9
if abs(means['CPU time'] - (means['User time'] + means['System time'])) > tolerance:
    raise SystemExit('--metrics time CPU mean is not user + system')
outliers = [line for line in lines if line.startswith('Outliers: ')]
if len(outliers) != 1 or not re.match(
        r'^Outliers: Wall Time [0-9]+, CPU time [0-9]+, User time [0-9]+, System time [0-9]+$',
        outliers[0]):
    raise SystemExit('--metrics time retained outliers line differs: %r' % (outliers,))
ci_lines = [line for line in lines if line.startswith('95% CI ')]
if len(ci_lines) != 1 or not ci_lines[0].startswith('95% CI ['):
    raise SystemExit('--metrics time CI line count differs: %r' % (ci_lines,))
PY
then
    pass "--metrics time report has four table rows with primary wall CI"
else
    fail "--metrics time report has four table rows with primary wall CI (exit $metrics_time_rc)"
fi

"$BIN" --metrics all --runs 1 'true' > "$tmpdir/metrics-all.out" 2>/dev/null
metrics_all_rc=$?
if [ "$metrics_all_rc" -eq 0 ] && python3 - "$tmpdir/metrics-all.out" <<'PY'
import re
import sys

lines = [line for line in open(sys.argv[1], encoding='utf-8').read().splitlines() if line.strip()]
base_labels = ['Wall Time', 'CPU time', 'User time', 'System time', 'Memory']
counter_labels = ['CPU cycles', 'Instructions', 'Cache references',
                  'Cache misses', 'Branch misses']
row_labels = []
for line in lines:
    if not line.startswith('  '):
        continue
    remainder = line[2:]
    for label in base_labels + counter_labels:
        if remainder == label or remainder.startswith(label + ' '):
            row_labels.append(label)
            break
if row_labels[:5] != base_labels:
    raise SystemExit('--metrics all base row order differs: %r' % (row_labels,))
remaining = row_labels[5:]
if remaining != [label for label in counter_labels if label in remaining]:
    raise SystemExit('--metrics all counter row order differs: %r' % (remaining,))
if len(remaining) > 5:
    raise SystemExit('--metrics all too many counter rows: %r' % (remaining,))
outliers = [line for line in lines if line.startswith('Outliers: ')]
if len(outliers) != 1:
    raise SystemExit('--metrics all Outliers line count differs')
for label in row_labels:
    if (label + ' ') not in outliers[0]:
        raise SystemExit('--metrics all Outliers line misses %s: %r' % (label, outliers[0]))
ci_lines = [line for line in lines if line.startswith('95% CI ')]
if len(ci_lines) != 1 or not ci_lines[0].startswith('95% CI ['):
    raise SystemExit('--metrics all CI line count differs: %r' % (ci_lines,))
memory_row = [line for line in lines if line.startswith('  Memory ')][0]
match = re.search(r'([0-9]+\.[0-9]+) (B|KiB|MiB|GiB|TiB)\b', memory_row)
if not match or float(match.group(1)) <= 0:
    raise SystemExit('--metrics all memory row format differs: %r' % memory_row)
PY
then
    pass "--metrics all report has base rows and ordered optional counter rows with primary wall CI"
else
    fail "--metrics all report has base rows and ordered optional counter rows with primary wall CI (exit $metrics_all_rc)"
fi

"$BIN" -S --metrics all --runs 1 'true' > "$tmpdir/metrics-all-shell.out" 2>/dev/null
metrics_all_shell_rc=$?
if [ "$metrics_all_shell_rc" -eq 0 ] && python3 - "$tmpdir/metrics-all-shell.out" <<'PY'
import sys

lines = [line for line in open(sys.argv[1], encoding='utf-8').read().splitlines() if line.strip()]
base_labels = ['Wall Time', 'CPU time', 'User time', 'System time', 'Memory']
row_labels = []
for line in lines:
    if not line.startswith('  '):
        continue
    remainder = line[2:]
    for label in base_labels + ['CPU cycles', 'Instructions', 'Cache references', 'Cache misses', 'Branch misses']:
        if remainder == label or remainder.startswith(label + ' '):
            row_labels.append(label)
            break
if row_labels != base_labels:
    raise SystemExit('shell --metrics all rows differ: %r' % (row_labels,))
PY
then
    pass "shell --metrics all report omits counter rows"
else
    fail "shell --metrics all report omits counter rows (exit $metrics_all_shell_rc)"
fi

"$BIN" --metrics memory_peak_resident,time_wall_clock --runs 1 \
    'sleep 0.05' 'true' > "$tmpdir/metrics-memory-first.out" 2>/dev/null
metrics_memfirst_rc=$?
if [ "$metrics_memfirst_rc" -eq 0 ] && python3 - "$tmpdir/metrics-memory-first.out" <<'PY'
import re
import sys

lines = open(sys.argv[1], encoding='utf-8').read().splitlines()
titles = [line for line in lines if line.startswith('Benchmark ')]
if titles != ['Benchmark 1: sleep 0.05 (1 run)', 'Benchmark 2: true (1 run)']:
    raise SystemExit('memory-first titles differ: %r' % (titles,))
sections = []
current = None
for line in lines:
    if line.startswith('Benchmark '):
        current = {'title': line, 'lines': []}
        sections.append(current)
    elif current is not None:
        current['lines'].append(line)
if len(sections) != 2:
    raise SystemExit('memory-first sections count differs: %d' % len(sections))
effect_count = 0
for index, section in enumerate(sections, 1):
    block = [line for line in section['lines'] if line.strip()]
    rows = []
    for line in block:
        if line.startswith('  Memory'):
            rows.append('Memory')
        elif line.startswith('  Wall Time'):
            rows.append('Wall Time')
    if rows != ['Memory', 'Wall Time']:
        raise SystemExit('section %d memory-first rows differ: %r' % (index, rows))
    outliers = [line for line in block if line.startswith('Outliers: ')]
    if len(outliers) != 1 or not re.match(r'^Outliers: Memory [0-9]+, Wall Time [0-9]+$', outliers[0]):
        raise SystemExit('section %d memory-first Outliers line differs: %r' % (index, outliers))
    ci_lines = [line for line in block if line.startswith('95% CI ')]
    if len(ci_lines) != 1:
        raise SystemExit('section %d memory CI line count differs: %r' % (index, ci_lines))
    mem_row = [line for line in block if line.startswith('  Memory')][0]
    match = re.search(r'([0-9]+\.[0-9]+) (B|KiB|MiB|GiB|TiB)\b', mem_row)
    if not match or not ci_lines[0].startswith('95% CI [' + match.group(2) + ']: '):
        raise SystemExit('section %d memory CI unit differs: %r / %r' % (index, ci_lines[0], mem_row))
    if float(match.group(1)) <= 0:
        raise SystemExit('section %d memory mean is not positive' % index)
    effects = [line for line in block if line.startswith("Effect size vs first (Cohen's d):")]
    if index == 1:
        if effects:
            raise SystemExit('first section has an effect line')
    else:
        if effects != ["Effect size vs first (Cohen's d): N/A"]:
            raise SystemExit('second section effect line differs: %r' % (effects,))
        effect_count += 1
if effect_count != 1:
    raise SystemExit('memory-first effect count differs: %d' % effect_count)
if any(line.startswith('95% CI [s]:') for line in lines):
    raise SystemExit('memory-first report has wall CI line')
PY
then
    pass "--metrics memory-first report order, primary CI and effect"
else
    fail "--metrics memory-first report order, primary CI and effect (exit $metrics_memfirst_rc)"
fi

sel_json="$tmpdir/metrics-sel.json"
sel_csv="$tmpdir/metrics-sel.csv"
sel_md="$tmpdir/metrics-sel.md"
"$BIN" --metrics memory_peak_resident --runs 1 \
    --export-json "$sel_json" --export-csv "$sel_csv" --export-markdown "$sel_md" \
    'sleep 0.05' >/dev/null 2>&1
sel_rc=$?
if [ "$sel_rc" -eq 0 ] && python3 - "$sel_json" "$sel_csv" "$sel_md" <<'PY'
import csv
import json
import math
import re
import sys

json_path, csv_path, md_path = sys.argv[1:4]
base_names = ['time_wall_clock', 'time_cpu', 'time_user', 'time_system',
              'memory_peak_resident']
counter_names = ['cpu_cycles', 'instructions', 'cache_references',
                 'cache_misses', 'branch_misses']
with open(json_path, newline='') as handle:
    doc = json.load(handle)
if doc['primary_metric'] != 'memory_peak_resident':
    raise SystemExit('selected JSON primary_metric differs')
measurement = doc['results'][0]['measurements'][0]
keys = list(measurement.keys())
if keys[-1] != 'exit_code' or keys[:5] != base_names:
    raise SystemExit('selected JSON measurement keys differ')
if keys[5:-1] != [name for name in counter_names if name in keys[5:-1]]:
    raise SystemExit('selected JSON measurement counters differ')
for name in keys[5:-1]:
    if list(measurement[name].keys()) != ['value']:
        raise SystemExit('selected JSON counter keys differ')
    if not isinstance(measurement[name]['value'], int):
        raise SystemExit('selected JSON counter value is not int')
summary_keys = list(doc['results'][0]['summary'].keys())
if summary_keys != sorted(summary_keys):
    raise SystemExit('selected JSON summary keys are not alphabetical: %r' % (summary_keys,))
if not set(base_names).issubset(set(summary_keys)):
    raise SystemExit('selected JSON summary base keys differ')
if any(name not in base_names + counter_names for name in summary_keys):
    raise SystemExit('selected JSON summary unknown keys differ')
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
header = ['command',
          'memory_peak_resident_unit', 'memory_peak_resident_mean',
          'memory_peak_resident_stddev', 'memory_peak_resident_median',
          'memory_peak_resident_min', 'memory_peak_resident_max']
if rows[0] != header:
    raise SystemExit('selected CSV header differs: %r' % (rows[0],))
if len(rows) != 2 or len(rows[1]) != 7:
    raise SystemExit('selected CSV shape differs')
if rows[1][0] != 'sleep 0.05' or rows[1][1] != 'B':
    raise SystemExit('selected CSV command or unit differs')
memory = doc['results'][0]['summary']['memory_peak_resident']
if rows[1][3] != '':
    raise SystemExit('selected CSV stddev is not empty for count 1')
for index, name in [(2, 'mean'), (4, 'median'), (5, 'min'), (6, 'max')]:
    if not math.isclose(float(rows[1][index]), memory[name], rel_tol=1e-9, abs_tol=1e-12):
        raise SystemExit('selected CSV %s mismatch' % name)
with open(md_path, newline='') as handle:
    md_lines = handle.read().splitlines()
if not re.match(r'^\| Command \| Mean Memory \[[^\]]+\] \| Change \| Factor \|$',
                md_lines[0]):
    raise SystemExit('selected Markdown header differs: %r' % md_lines[0])
PY
then
    pass "--metrics selection: JSON all five, CSV selected, Markdown primary"
else
    fail "--metrics selection: JSON all five, CSV selected, Markdown primary (exit $sel_rc)"
fi

time_csv="$tmpdir/metrics-time.csv"
"$BIN" --metrics=time -L x 1,2 --runs 1 --export-csv "$time_csv" 'true' >/dev/null 2>&1
time_csv_rc=$?
if [ "$time_csv_rc" -eq 0 ] && python3 - "$time_csv" <<'PY'
import csv
import sys

with open(sys.argv[1], newline='') as handle:
    rows = list(csv.reader(handle))
metrics = ['time_wall_clock', 'time_cpu', 'time_user', 'time_system']
header = ['command']
for name in metrics:
    header += [name + '_unit', name + '_mean', name + '_stddev',
               name + '_median', name + '_min', name + '_max']
header.append('parameter_x')
if rows[0] != header:
    raise SystemExit('--metrics=time CSV header differs: %r' % (rows[0],))
if len(rows) != 3:
    raise SystemExit('--metrics=time CSV row count differs')
for row in rows[1:]:
    if len(row) != 26:
        raise SystemExit('--metrics=time CSV column count differs')
    for unit_index in (1, 7, 13, 19):
        if row[unit_index] != 's':
            raise SystemExit('--metrics=time CSV unit differs')
    if row[-1] not in ('1', '2'):
        raise SystemExit('--metrics=time CSV parameter differs')
if 'memory_peak_resident' in rows[0]:
    raise SystemExit('--metrics=time CSV has memory column')
PY
then
    pass "--metrics=time CSV header has four time metrics and params"
else
    fail "--metrics=time CSV header has four time metrics and params (exit $time_csv_rc)"
fi

all_csv="$tmpdir/metrics-all.csv"
"$BIN" --metrics all --runs 1 --export-csv "$all_csv" 'true' >/dev/null 2>&1
all_csv_rc=$?
if [ "$all_csv_rc" -eq 0 ] && python3 - "$all_csv" <<'PY'
import csv
import sys

with open(sys.argv[1], newline='') as handle:
    rows = list(csv.reader(handle))
base_metrics = ['time_wall_clock', 'time_cpu', 'time_user', 'time_system',
                'memory_peak_resident']
counter_metrics = ['cpu_cycles', 'instructions', 'cache_references',
                   'cache_misses', 'branch_misses']
expected_header = ['command']
for name in base_metrics:
    expected_header += [name + '_unit', name + '_mean', name + '_stddev',
                        name + '_median', name + '_min', name + '_max']
if rows[0][:len(expected_header)] != expected_header:
    raise SystemExit('--metrics all base CSV header differs: %r' % (rows[0],))
rest = rows[0][len(expected_header):]
expected_rest = []
for name in counter_metrics:
    expected_rest += [name + '_unit', name + '_mean', name + '_stddev',
                      name + '_median', name + '_min', name + '_max']
if rest != expected_rest[:len(rest)]:
    raise SystemExit('--metrics all counter CSV header differs: %r' % (rest,))
if len(rows) != 2 or len(rows[1]) != len(rows[0]):
    raise SystemExit('--metrics all CSV shape differs')
for unit_index in range(1, len(rows[0]), 6):
    unit = rows[1][unit_index]
    if rows[0][unit_index].endswith('_unit'):
        if rows[0][unit_index].startswith(('cpu_cycles', 'instructions', 'cache_references', 'cache_misses', 'branch_misses')):
            if unit != 'count':
                raise SystemExit('--metrics all counter CSV unit differs: %r' % unit)
        elif rows[0][unit_index].startswith('time_'):
            if unit != 's':
                raise SystemExit('--metrics all time CSV unit differs: %r' % unit)
        elif rows[0][unit_index].startswith('memory_peak_resident'):
            if unit != 'B':
                raise SystemExit('--metrics all memory CSV unit differs: %r' % unit)
PY
then
    pass "--metrics all CSV header has base metrics and ordered optional counters"
else
    fail "--metrics all CSV header has base metrics and ordered optional counters (exit $all_csv_rc)"
fi

if [ "$counters_available" -eq 1 ]; then
    counter_csv="$tmpdir/metrics-counters.csv"
    counter_json="$tmpdir/metrics-counters.json"
    if [ "$(uname -s)" = "Darwin" ]; then
        counter_metrics='cpu_cycles,instructions'
    else
        counter_metrics='cpu_cycles,instructions,cache_references,cache_misses,branch_misses'
    fi
    "$BIN" --metrics "$counter_metrics" --runs 2 \
        --export-csv "$counter_csv" --export-json "$counter_json" 'true' >/dev/null 2>&1
    counter_export_rc=$?
    if [ "$counter_export_rc" -eq 0 ] && python3 - "$counter_csv" "$counter_json" <<'PY'
import csv
import json
import sys

csv_path, json_path = sys.argv[1:3]
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
counter_names = ['cpu_cycles', 'instructions', 'cache_references',
                 'cache_misses', 'branch_misses']
selected = [name for name in counter_names if name + '_unit' in rows[0]]
if not selected or selected[0] != 'cpu_cycles':
    raise SystemExit('counter CSV has no selected counters: %r' % (rows[0],))
expected_header = ['command']
for name in selected:
    expected_header += [name + '_unit', name + '_mean', name + '_stddev',
                        name + '_median', name + '_min', name + '_max']
if rows[0] != expected_header:
    raise SystemExit('counter CSV header differs: %r' % (rows[0],))
if len(rows) != 2:
    raise SystemExit('counter CSV row count differs')
for row in rows[1:]:
    if len(row) != len(rows[0]):
        raise SystemExit('counter CSV column count differs')
    for index in range(1, len(row), 6):
        if row[index] != 'count':
            raise SystemExit('counter CSV default unit is not count: %r' % row[index])
        for field in row[index + 1:index + 6]:
            if field == '':
                raise SystemExit('counter CSV has empty statistic field')
with open(json_path, newline='') as handle:
    doc = json.load(handle)
base_names = ['time_wall_clock', 'time_cpu', 'time_user', 'time_system',
              'memory_peak_resident']
for result in doc['results']:
    for measurement in result['measurements']:
        keys = list(measurement.keys())
        if keys[-1] != 'exit_code' or keys[:5] != base_names:
            raise SystemExit('counter JSON measurement keys differ: %r' % (keys,))
        counters = keys[5:-1]
        if counters != [name for name in counter_names if name in counters]:
            raise SystemExit('counter JSON measurement counter order differs: %r' % (counters,))
        if set(counters) != set(selected):
            raise SystemExit('counter JSON selected counters differ: %r vs %r' % (counters, selected))
        for name in counters:
            metric = measurement[name]
            if list(metric.keys()) != ['value']:
                raise SystemExit('counter JSON measurement keys differ for %s' % name)
            value = metric['value']
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise SystemExit('counter JSON value is not a nonnegative integer: %r' % (value,))
    summary = result['summary']
    for name in selected:
        if name not in summary:
            raise SystemExit('counter JSON summary missing %s' % name)
        summary_keys = set(summary[name].keys())
        if summary_keys != {'count', 'mean', 'stddev', 'median', 'min', 'max'}:
            raise SystemExit('counter JSON summary keys differ for %s: %r' % (name, sorted(summary_keys)))
        if summary[name]['count'] != 2 or summary[name]['stddev'] is None:
            raise SystemExit('counter JSON summary count or stddev differs for %s' % name)
PY
    then
        pass "counter CSV columns/units and JSON integer values without unit"
    elif [ "$counter_export_rc" -eq 1 ] && \
         printf '%s\n' "$("$BIN" --metrics "$counter_metrics" --runs 1 'true' 2>&1 >/dev/null)" | \
         grep -Fq "Check platform support and hardware-counter permissions."; then
        printf 'skip: some hardware counters unavailable during collection; counter export test skipped\n'
    else
        fail "counter CSV/JSON collection export (exit $counter_export_rc)"
    fi
fi

memwall_csv="$tmpdir/metrics-memwall.csv"
"$BIN" --metrics memory_peak_resident,time_wall_clock --runs 1 \
    --export-csv "$memwall_csv" 'sleep 0.05' >/dev/null 2>&1
memwall_rc=$?
if [ "$memwall_rc" -eq 0 ] && python3 - "$memwall_csv" <<'PY'
import csv
import math
import sys

with open(sys.argv[1], newline='') as handle:
    rows = list(csv.reader(handle))
header = ['command',
          'memory_peak_resident_unit', 'memory_peak_resident_mean',
          'memory_peak_resident_stddev', 'memory_peak_resident_median',
          'memory_peak_resident_min', 'memory_peak_resident_max',
          'time_wall_clock_unit', 'time_wall_clock_mean',
          'time_wall_clock_stddev', 'time_wall_clock_median',
          'time_wall_clock_min', 'time_wall_clock_max']
if not rows or rows[0] != header:
    raise SystemExit('memory-first CSV header differs: %r' % (rows[0] if rows else None,))
if len(rows) != 2 or len(rows[1]) != 13:
    raise SystemExit('memory-first CSV shape differs')
row = rows[1]
if row[0] != 'sleep 0.05':
    raise SystemExit('memory-first CSV command differs: %r' % (row[0],))
if row[1] != 'B' or row[7] != 's':
    raise SystemExit('memory-first CSV units differ')
if row[3] != '' or row[9] != '':
    raise SystemExit('memory-first CSV single-run stddev fields are not empty')
def parse_number(field, label):
    if field == '':
        raise SystemExit('memory-first CSV %s is empty' % label)
    try:
        value = float(field)
    except ValueError:
        raise SystemExit('memory-first CSV %s is not numeric: %r' % (label, field))
    if not math.isfinite(value):
        raise SystemExit('memory-first CSV %s is not finite: %r' % (label, field))
    return value
memory_values = [parse_number(row[index], 'memory ' + name)
                 for index, name in [(2, 'mean'), (4, 'median'), (5, 'min'), (6, 'max')]]
wall_values = [parse_number(row[index], 'wall ' + name)
               for index, name in [(8, 'mean'), (10, 'median'), (11, 'min'), (12, 'max')]]
if memory_values[0] <= 0:
    raise SystemExit('memory-first CSV memory mean is not positive')
if wall_values[0] <= 0:
    raise SystemExit('memory-first CSV wall mean is not positive')
for label, values in (('memory', memory_values), ('wall', wall_values)):
    if len(set(values)) != 1:
        raise SystemExit('memory-first CSV single-run %s statistics differ: %r' % (label, values))
PY
then
    pass "--metrics memory-first CSV header order, units, and values"
else
    fail "--metrics memory-first CSV header order, units, and values (exit $memwall_rc)"
fi

mem_cmd='python3 -c "x = b\"a\" * 50000000"'
more_md="$tmpdir/metrics-mem-more.md"
less_md="$tmpdir/metrics-mem-less.md"
more_json="$tmpdir/metrics-mem-more.json"
less_json="$tmpdir/metrics-mem-less.json"
"$BIN" --metrics memory_peak_resident --runs 1 --export-json "$more_json" --export-markdown "$more_md" \
    'true' "$mem_cmd" >/dev/null 2>&1
more_rc=$?
"$BIN" --metrics memory_peak_resident --runs 1 --export-json "$less_json" --export-markdown "$less_md" \
    "$mem_cmd" 'true' >/dev/null 2>&1
less_rc=$?
if [ "$more_rc" -eq 0 ] && [ "$less_rc" -eq 0 ] && \
   python3 - "$more_md" "$less_md" "$more_json" "$less_json" "$(uname -s)" <<'PY'
import json
import re
import sys

more_path, less_path, more_json, less_json, os_name = sys.argv[1:6]
for path in (more_path, less_path):
    text = open(path).read()
    if not text.endswith('\n') or text.endswith('\n\n'):
        raise SystemExit('memory Markdown final newline differs')
lines_more = open(more_path).read().splitlines()
lines_less = open(less_path).read().splitlines()
if len(lines_more) != 4 or len(lines_less) != 4:
    raise SystemExit('memory Markdown line count differs')
header_re = re.compile(
    r'^\| Command \| Mean Memory \[(B|KiB|MiB|GiB|TiB)\] \| Change \| Factor \|$')
for lines, json_path in ((lines_more, more_json), (lines_less, less_json)):
    match = header_re.match(lines[0])
    if not match:
        raise SystemExit('memory Markdown header differs: %r' % lines[0])
    with open(json_path) as handle:
        value = json.load(handle)['results'][0]['summary']['memory_peak_resident']['mean']
    units = ('B', 'KiB', 'MiB', 'GiB', 'TiB')
    expected_unit = units[min(4, max(0, int(value).bit_length() - 1) // 10)]
    if match.group(1) != expected_unit:
        raise SystemExit('memory Markdown unit %s differs from expected %s' % (match.group(1), expected_unit))
if os_name != 'Darwin' and lines_more[0] != lines_less[0]:
    raise SystemExit('memory Markdown headers differ on Linux')
if lines_more[1] != '|:---|---:|---:|:---|' or lines_less[1] != '|:---|---:|---:|:---|':
    raise SystemExit('memory Markdown divider differs')
rows_more = [[cell.strip() for cell in line.strip('|').split('|')] for line in lines_more[2:]]
rows_less = [[cell.strip() for cell in line.strip('|').split('|')] for line in lines_less[2:]]
for row in rows_more + rows_less:
    if len(row) != 4:
        raise SystemExit('memory Markdown cell count differs')
    if not re.match(r'^[0-9]+\.[0-9]$', row[1]):
        raise SystemExit('memory Markdown mean format differs: %r' % row[1])
if rows_more[0][0] != '`true`' or rows_more[0][2] != '' or rows_more[0][3] != '':
    raise SystemExit('memory Markdown first row differs')
if not re.match(r'^\+[0-9]+\.[0-9]%$', rows_more[1][2]):
    raise SystemExit('memory Markdown more Change differs: %r' % rows_more[1][2])
if not re.match(r'^\([0-9]+\.[0-9]x more\)$', rows_more[1][3]):
    raise SystemExit('memory Markdown more Factor differs: %r' % rows_more[1][3])
if rows_less[0][2] != '' or rows_less[0][3] != '':
    raise SystemExit('memory Markdown less first row differs')
if rows_less[1][0] != '`true`':
    raise SystemExit('memory Markdown less second command differs: %r' % rows_less[1][0])
if not re.match(r'^-[0-9]+\.[0-9]%$', rows_less[1][2]):
    raise SystemExit('memory Markdown less Change differs: %r' % rows_less[1][2])
if not re.match(r'^\([0-9]+\.[0-9]x less\)$', rows_less[1][3]):
    raise SystemExit('memory Markdown less Factor differs: %r' % rows_less[1][3])
PY
then
    pass "--metrics memory Markdown header, units, less and more factors"
else
    fail "--metrics memory Markdown header, units, less and more factors (exit $more_rc/$less_rc)"
fi

sanity_json="$tmpdir/metrics-sleep.json"
"$BIN" --runs 1 --export-json "$sanity_json" 'sleep 0.05' >/dev/null 2>&1
sanity_rc=$?
if [ "$sanity_rc" -eq 0 ] && python3 - "$sanity_json" <<'PY'
import json
import math
import sys

with open(sys.argv[1], newline='') as handle:
    doc = json.load(handle)
base_names = ['time_wall_clock', 'time_cpu', 'time_user', 'time_system',
              'memory_peak_resident']
counter_names = ['cpu_cycles', 'instructions', 'cache_references',
                 'cache_misses', 'branch_misses']
if doc['primary_metric'] != 'time_wall_clock':
    raise SystemExit('sleep 0.05 primary metric differs')
measurement = doc['results'][0]['measurements'][0]
keys = list(measurement.keys())
if keys[-1] != 'exit_code' or keys[:5] != base_names:
    raise SystemExit('sleep 0.05 measurement keys differ')
if keys[5:-1] != [name for name in counter_names if name in keys[5:-1]]:
    raise SystemExit('sleep 0.05 measurement counters differ')
for name in keys[5:-1]:
    if list(measurement[name].keys()) != ['value']:
        raise SystemExit('sleep 0.05 counter keys differ')
    if not isinstance(measurement[name]['value'], int):
        raise SystemExit('sleep 0.05 counter value is not int')
wall = float(measurement['time_wall_clock']['value'])
cpu = float(measurement['time_cpu']['value'])
user = float(measurement['time_user']['value'])
system = float(measurement['time_system']['value'])
memory = float(measurement['memory_peak_resident']['value'])
if not (math.isfinite(wall) and 0.045 <= wall <= 10.0):
    raise SystemExit('sleep 0.05 wall out of range: %r' % wall)
if cpu < 0 or user < 0 or system < 0:
    raise SystemExit('sleep 0.05 CPU or user or system negative')
if not math.isclose(cpu, user + system, rel_tol=1e-9, abs_tol=1e-12):
    raise SystemExit('sleep 0.05 CPU is not user + system')
if memory <= 0:
    raise SystemExit('sleep 0.05 memory is not positive: %r' % memory)
if measurement['exit_code'] != 0:
    raise SystemExit('sleep 0.05 exit_code is not 0')
summary = doc['results'][0]['summary']
summary_keys = list(summary.keys())
if summary_keys != sorted(summary_keys):
    raise SystemExit('sleep 0.05 summary keys are not alphabetical: %r' % (summary_keys,))
if not set(base_names).issubset(set(summary_keys)):
    raise SystemExit('sleep 0.05 summary base keys differ')
if {name for name in summary_keys if name in counter_names} != \
   {name for name in keys[5:-1] if name in counter_names}:
    raise SystemExit('sleep 0.05 summary counters differ')
if summary['memory_peak_resident']['unit'] != 'byte':
    raise SystemExit('sleep 0.05 memory summary unit differs')
if summary['memory_peak_resident']['count'] != 1 or \
   summary['memory_peak_resident']['stddev'] is not None:
    raise SystemExit('sleep 0.05 memory summary count or stddev differs')
PY
then
    pass "sleep 0.05 JSON metrics sanity: wall range, CPU sum, positive memory"
else
    fail "sleep 0.05 JSON metrics sanity: wall range, CPU sum, positive memory (exit $sanity_rc)"
fi

shell_metrics_json="$tmpdir/shell-metrics.json"
"$BIN" -S --runs 1 --export-json "$shell_metrics_json" 'sleep 0.01 && true' \
    >/dev/null 2>&1
shell_metrics_rc=$?
if [ "$shell_metrics_rc" -eq 0 ] && python3 - "$shell_metrics_json" <<'PY'
import json
import sys

with open(sys.argv[1], newline='') as handle:
    doc = json.load(handle)
metric_names = ['time_wall_clock', 'time_cpu', 'time_user', 'time_system',
                'memory_peak_resident']
measurement = doc['results'][0]['measurements'][0]
if list(measurement.keys()) != metric_names + ['exit_code']:
    raise SystemExit('shell metrics measurement keys differ')
wall = float(measurement['time_wall_clock']['value'])
cpu = float(measurement['time_cpu']['value'])
user = float(measurement['time_user']['value'])
system = float(measurement['time_system']['value'])
memory = float(measurement['memory_peak_resident']['value'])
if wall < 0 or cpu < 0 or user < 0 or system < 0:
    raise SystemExit('shell metrics negative value')
if cpu != user + system:
    raise SystemExit('shell metrics CPU is not user + system')
if memory <= 0:
    raise SystemExit('shell metrics memory is not positive')
PY
then
    pass "shell mode metrics nonnegative and CPU equals user + system"
else
    fail "shell mode metrics nonnegative and CPU equals user + system (exit $shell_metrics_rc)"
fi

# command-name checks
names_json="$tmpdir/names.json"
names_csv="$tmpdir/names.csv"
names_md="$tmpdir/names.md"
names_out="$tmpdir/names.out"
"$BIN" -L x 1,2 -n same --runs 1 --export-json "$names_json" \
    --export-csv "$names_csv" --export-markdown "$names_md" 'true' \
    > "$names_out" 2>/dev/null
names_rc=$?
if [ "$names_rc" -eq 0 ] && python3 - "$names_out" "$names_json" "$names_csv" "$names_md" <<'PY'
import csv
import json
import sys

report_path, json_path, csv_path, md_path = sys.argv[1:5]
lines = [line for line in open(report_path).read().splitlines()
         if line.startswith('Benchmark ')]
if lines != ['Benchmark 1: same (x = 1) (1 run)', 'Benchmark 2: same (x = 2) (1 run)']:
    raise SystemExit('named parameter report commands differ: %r' % (lines,))
with open(json_path, newline='') as handle:
    doc = json.load(handle)
results = doc['results']
if len(results) != 2:
    raise SystemExit('named parameter JSON count differs: %d' % len(results))
for entry, expected in zip(results, ['1', '2']):
    if list(entry.keys()) != ['command', 'name', 'measurements', 'parameters', 'summary']:
        raise SystemExit('named parameter JSON keys differ: %r' % (list(entry.keys()),))
    if entry['command'] != 'true' or entry['name'] != 'same':
        raise SystemExit('named parameter JSON command or name differs: %r' % (entry,))
    if entry['parameters'] != {'x': {'value': expected}}:
        raise SystemExit('named parameter JSON parameter differs: %r' % (entry['parameters'],))
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
if rows[0] != ['command', 'time_wall_clock_unit', 'time_wall_clock_mean',
               'time_wall_clock_stddev', 'time_wall_clock_median',
               'time_wall_clock_min', 'time_wall_clock_max',
               'memory_peak_resident_unit', 'memory_peak_resident_mean',
               'memory_peak_resident_stddev', 'memory_peak_resident_median',
               'memory_peak_resident_min', 'memory_peak_resident_max', 'parameter_x']:
    raise SystemExit('named CSV header differs: %r' % (rows[0],))
if [row[0] for row in rows[1:]] != ['same', 'same']:
    raise SystemExit('named CSV first column differs: %r' % ([row[0] for row in rows[1:]],))
with open(md_path, newline='') as handle:
    md_lines = handle.read().splitlines()
cell1 = [cell.strip() for cell in md_lines[2].strip('|').split('|')][0]
cell2 = [cell.strip() for cell in md_lines[3].strip('|').split('|')][0]
if cell1 != '`same (x = 1)`' or cell2 != '`same (x = 2)`':
    raise SystemExit('named Markdown cells differ: %r %r' % (cell1, cell2))
PY
then
    pass "command-name applies to parameterized benchmarks and exports display names"
else
    fail "command-name applies to parameterized benchmarks and exports display names (exit $names_rc)"
fi

ph_json="$tmpdir/name-placeholder.json"
ph_csv="$tmpdir/name-placeholder.csv"
ph_md="$tmpdir/name-placeholder.md"
ph_out="$tmpdir/name-placeholder.out"
"$BIN" -L x 1,2 -n 'name-{x}' --runs 1 --export-json "$ph_json" \
    --export-csv "$ph_csv" --export-markdown "$ph_md" 'true' \
    > "$ph_out" 2>/dev/null
ph_rc=$?
if [ "$ph_rc" -eq 0 ] && python3 - "$ph_out" "$ph_json" "$ph_csv" "$ph_md" <<'PY'
import csv
import json
import sys

report_path, json_path, csv_path, md_path = sys.argv[1:5]
lines = [line for line in open(report_path).read().splitlines()
         if line.startswith('Benchmark ')]
if lines != ['Benchmark 1: name-1 (x = 1) (1 run)', 'Benchmark 2: name-2 (x = 2) (1 run)']:
    raise SystemExit('placeholder name report commands differ: %r' % (lines,))
with open(json_path, newline='') as handle:
    names = [entry.get('name') for entry in json.load(handle)['results']]
if names != ['name-1', 'name-2']:
    raise SystemExit('placeholder JSON names differ: %r' % (names,))
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
if [row[0] for row in rows[1:]] != ['name-1', 'name-2']:
    raise SystemExit('placeholder CSV first column differs: %r' % ([row[0] for row in rows[1:]],))
with open(md_path, newline='') as handle:
    md_lines = handle.read().splitlines()
cells = [[cell.strip() for cell in line.strip('|').split('|')][0] for line in md_lines[2:]]
if cells != ['`name-1 (x = 1)`', '`name-2 (x = 2)`']:
    raise SystemExit('placeholder Markdown cells differ: %r' % (cells,))
PY
then
    pass "command-name placeholders substitute per benchmark"
else
    fail "command-name placeholders substitute per benchmark (exit $ph_rc)"
fi

scan_name_json="$tmpdir/scan-name.json"
scan_name_out="$tmpdir/scan-name.out"
"$BIN" -P n 1 2 -n 'scan-{n}' --runs 1 --export-json "$scan_name_json" \
    'echo {n}' > "$scan_name_out" 2>/dev/null
scan_name_rc=$?
if [ "$scan_name_rc" -eq 0 ] && python3 - "$scan_name_out" "$scan_name_json" <<'PY'
import json
import sys

report_path, json_path = sys.argv[1:3]
lines = [line for line in open(report_path).read().splitlines()
         if line.startswith('Benchmark ')]
if lines != ['Benchmark 1: scan-1 (1 run)', 'Benchmark 2: scan-2 (1 run)']:
    raise SystemExit('named scan report commands differ: %r' % (lines,))
with open(json_path, newline='') as handle:
    results = json.load(handle)['results']
if [entry.get('name') for entry in results] != ['scan-1', 'scan-2']:
    raise SystemExit('named scan JSON names differ')
if [entry['command'] for entry in results] != ['echo 1', 'echo 2']:
    raise SystemExit('named scan JSON commands differ')
PY
then
    pass "command-name works with parameter scan placeholders"
else
    fail "command-name works with parameter scan placeholders (exit $scan_name_rc)"
fi

pos_json="$tmpdir/positional-name.json"
pos_csv="$tmpdir/positional-name.csv"
pos_md="$tmpdir/positional-name.md"
pos_out="$tmpdir/positional-name.out"
"$BIN" -n only --runs 1 --export-json "$pos_json" --export-csv "$pos_csv" \
    --export-markdown "$pos_md" 'true' 'true' > "$pos_out" 2>/dev/null
pos_rc=$?
if [ "$pos_rc" -eq 0 ] && python3 - "$pos_out" "$pos_json" "$pos_csv" "$pos_md" <<'PY'
import csv
import json
import sys

report_path, json_path, csv_path, md_path = sys.argv[1:5]
lines = [line for line in open(report_path).read().splitlines()
         if line.startswith('Benchmark ')]
if lines != ['Benchmark 1: only (1 run)', 'Benchmark 2: true (1 run)']:
    raise SystemExit('positional command-name report differs: %r' % (lines,))
with open(json_path, newline='') as handle:
    results = json.load(handle)['results']
if list(results[0].keys()) != ['command', 'name', 'measurements', 'summary']:
    raise SystemExit('positional first JSON keys differ: %r' % (list(results[0].keys()),))
if results[0].get('name') != 'only':
    raise SystemExit('positional first JSON name differs')
if list(results[1].keys()) != ['command', 'measurements', 'summary']:
    raise SystemExit('positional second JSON keys differ: %r' % (list(results[1].keys()),))
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
if [row[0] for row in rows[1:]] != ['only', 'true']:
    raise SystemExit('positional CSV first column differs')
with open(md_path, newline='') as handle:
    md_lines = handle.read().splitlines()
cells = [[cell.strip() for cell in line.strip('|').split('|')][0] for line in md_lines[2:]]
if cells != ['`only`', '`true`']:
    raise SystemExit('positional Markdown cells differ: %r' % (cells,))
PY
then
    pass "command-name without parameters assigns positionally and leaves extras unnamed"
else
    fail "command-name without parameters assigns positionally and leaves extras unnamed (exit $pos_rc)"
fi

eq_name_json="$tmpdir/equal-name.json"
"$BIN" -n 'true' --runs 1 --export-json "$eq_name_json" 'true' >/dev/null 2>&1
eq_name_rc=$?
if [ "$eq_name_rc" -eq 0 ] && python3 - "$eq_name_json" <<'PY'
import json
import sys

with open(sys.argv[1], newline='') as handle:
    entry = json.load(handle)['results'][0]
if list(entry.keys()) != ['command', 'measurements', 'summary']:
    raise SystemExit('equal name JSON keys differ: %r' % (list(entry.keys()),))
PY
then
    pass "JSON omits name when it equals the command"
else
    fail "JSON omits name when it equals the command (exit $eq_name_rc)"
fi

empty_name_json="$tmpdir/empty-name.json"
"$BIN" --command-name= --runs 1 --export-json "$empty_name_json" 'true' >/dev/null 2>&1
empty_name_rc=$?
if [ "$empty_name_rc" -eq 0 ] && python3 - "$empty_name_json" <<'PY'
import json
import sys

with open(sys.argv[1], newline='') as handle:
    entry = json.load(handle)['results'][0]
if entry.get('name') != '':
    raise SystemExit('empty command name not preserved in JSON: %r' % (entry,))
PY
then
    pass "empty command-name value is accepted"
else
    fail "empty command-name value is accepted (exit $empty_name_rc)"
fi

"$BIN" -n a -n b -n c --runs 1 true true >/dev/null 2>&1
check_eq "too many command-name values exits 1" 1 "$?"
"$BIN" -L x 1,2 -n a -n b -n c --runs 1 true >/dev/null 2>&1
check_eq "parameterized command-name count mismatch exits 1" 1 "$?"
check_export_usage "missing -n value exits 2" "$BIN" -n
"$BIN" -n=x -r 1 true >/dev/null 2>&1
check_eq "-n= equals form exits 0" 0 "$?"

# equals-form checks
eq_json="$tmpdir/equals.json"
eq_csv="$tmpdir/equals.csv"
eq_md="$tmpdir/equals.md"
eq_out="$tmpdir/equals.out"
"$BIN" --runs=1 --warmup=0 --prepare=true --setup=true --conclude=true \
    --cleanup=true --env=HYPERFART_EQ=1 --command-name=eq-name \
    --export-json="$eq_json" --export-csv="$eq_csv" --export-markdown="$eq_md" \
    'true' > "$eq_out" 2>/dev/null
eq_rc=$?
if [ "$eq_rc" -eq 0 ] && python3 - "$eq_out" "$eq_json" "$eq_csv" <<'PY'
import csv
import json
import sys

report_path, json_path, csv_path = sys.argv[1:4]
lines = [line for line in open(report_path).read().splitlines()
         if line.startswith('Benchmark ')]
if lines != ['Benchmark 1: eq-name (1 run)']:
    raise SystemExit('equals-form report command differs: %r' % (lines,))
with open(json_path, newline='') as handle:
    entry = json.load(handle)['results'][0]
if entry.get('name') != 'eq-name':
    raise SystemExit('equals-form JSON name differs: %r' % (entry.get('name'),))
with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
if rows[1][0] != 'eq-name':
    raise SystemExit('equals-form CSV first column differs: %r' % (rows[1][0],))
PY
then
    pass "long equals forms accepted for runs warmup lifecycle env name exports"
else
    fail "long equals forms accepted for runs warmup lifecycle env name exports (exit $eq_rc)"
fi

eq_env_out=$("$BIN" --show-output --runs=1 --env=HYPERFART_EQ_VALUE=present \
    '/usr/bin/printenv HYPERFART_EQ_VALUE' 2>/dev/null)
eq_env_rc=$?
if [ "$eq_env_rc" -eq 0 ] && printf '%s\n' "$eq_env_out" | grep -Fxq 'present'; then
    pass "--env= equals form applies environment assignment"
else
    fail "--env= equals form applies environment assignment (exit $eq_env_rc)"
fi

"$BIN" --runs=1 --env= --export-json "$tmpdir/env-empty.json" 'true' >/dev/null 2>&1
check_eq "--env= empty equals form exits 0" 0 "$?"
for opt in --prepare= --setup= --conclude= --cleanup= -p= -s= -C= -c=; do
    "$BIN" "$opt" --runs 1 true >/dev/null 2>&1
    check_eq "$opt empty equals value exits 0" 0 "$?"
done
for opt in --prepare --setup --conclude --cleanup -p -s -C -c; do
    "$BIN" "$opt" '' --runs 1 true >/dev/null 2>&1
    check_eq "$opt empty separate value exits 0" 0 "$?"
done
"$BIN" --env=bad true >/dev/null 2>&1
check_eq "--env= invalid value exits 1" 1 "$?"
"$BIN" --runs=0 true >/dev/null 2>&1
check_eq "--runs= invalid value exits 2" 2 "$?"
"$BIN" --warmup=-1 true >/dev/null 2>&1
check_eq "--warmup= invalid value exits 2" 2 "$?"
"$BIN" --export-json= true >/dev/null 2>&1
check_eq "--export-json= empty value exits 1" 1 "$?"
"$BIN" --export-csv= true >/dev/null 2>&1
check_eq "--export-csv= empty value exits 1" 1 "$?"
"$BIN" --export-markdown= true >/dev/null 2>&1
check_eq "--export-markdown= empty value exits 1" 1 "$?"
"$BIN" -r=1 true >/dev/null 2>&1
check_eq "-r= equals form exits 0" 0 "$?"
"$BIN" -p=true true >/dev/null 2>&1
check_eq "-p= equals form exits 0" 0 "$?"
"$BIN" -s=true true >/dev/null 2>&1
check_eq "-s= equals form exits 0" 0 "$?"
"$BIN" -c=true true >/dev/null 2>&1
check_eq "-c= equals form exits 0" 0 "$?"
"$BIN" -C=true true >/dev/null 2>&1
check_eq "-C= equals form exits 0" 0 "$?"
check_export_usage "--show-output= equals form exits 2" "$BIN" --show-output=true true
check_export_usage "--parameter-scan= equals form exits 2" "$BIN" \
    --parameter-scan=n 1 2 true
check_export_usage "--parameter-list= equals form exits 2" "$BIN" \
    --parameter-list=x 1,2 true
"$BIN" --parameter-step-size=1 -P n 1 2 -r 1 true >/dev/null 2>&1
check_eq "--parameter-step-size= equals form exits 0" 0 "$?"

# metric unit output checks
unit_json="$tmpdir/units.json"
unit_csv="$tmpdir/units.csv"
unit_md="$tmpdir/units.md"
unit_out="$tmpdir/units.out"
"$BIN" --metrics time_wall_clock:ms,memory_peak_resident:MiB --runs 2 \
    --export-json "$unit_json" --export-csv "$unit_csv" --export-markdown "$unit_md" \
    'sleep 0.05' > "$unit_out" 2>/dev/null
unit_rc=$?
if [ "$unit_rc" -eq 0 ] && python3 - "$unit_out" "$unit_json" "$unit_csv" "$unit_md" <<'PY'
import csv
import json
import math
import re
import sys

report_path, json_path, csv_path, md_path = sys.argv[1:5]
lines = open(report_path, encoding='utf-8').read().splitlines()
if not any(line == 'Benchmark 1: sleep 0.05 (2 runs)' for line in lines):
    raise SystemExit('unit report title differs')
if any(line.startswith('Command: ') or line.endswith(']:') for line in lines):
    raise SystemExit('unit report retains legacy layout')
wall_row = [line for line in lines if line.startswith('  Wall Time')]
memory_row = [line for line in lines if line.startswith('  Memory')]
if len(wall_row) != 1 or not re.match(
        r'^  Wall Time\s+[0-9]+\.[0-9] ms\s+±\s+[0-9]+\.[0-9] ms', wall_row[0]):
    raise SystemExit('ms report wall row differs: %r' % (wall_row,))
if len(memory_row) != 1 or not re.match(
        r'^  Memory\s+[0-9]+\.[0-9] MiB\s+±\s+[0-9]+\.[0-9] MiB', memory_row[0]):
    raise SystemExit('MiB report memory row differs: %r' % (memory_row,))
ci_lines = [line for line in lines if line.startswith('95% CI [ms]:')]
if len(ci_lines) != 1 or not re.match(
        r'^95% CI \[ms\]: [-0-9]+\.[0-9]{6} \.\. [-0-9]+\.[0-9]{6}$', ci_lines[0]):
    raise SystemExit('ms report CI format differs: %r' % (ci_lines,))
if [line for line in lines if line.startswith('95% CI')] != ci_lines:
    raise SystemExit('unit report has unexpected non-primary CI line')
outliers = [line for line in lines if line.startswith('Outliers: ')]
if len(outliers) != 1 or not re.match(r'^Outliers: Wall Time [0-9]+, Memory [0-9]+$', outliers[0]):
    raise SystemExit('unit report Outliers line differs: %r' % (outliers,))

with open(json_path, newline='') as handle:
    doc = json.load(handle)
summary = doc['results'][0]['summary']
measurement = doc['results'][0]['measurements'][0]
if doc['primary_metric'] != 'time_wall_clock':
    raise SystemExit('unit JSON primary metric differs')
for name, expected_unit in [('time_wall_clock', 'second'),
                            ('memory_peak_resident', 'byte')]:
    if summary[name]['unit'] != expected_unit:
        raise SystemExit('unit JSON summary unit differs for %s' % name)
    if measurement[name]['unit'] != expected_unit:
        raise SystemExit('unit JSON measurement unit differs for %s' % name)
if not (summary['time_wall_clock']['mean'] < 5.0):
    raise SystemExit('unit JSON wall summary is not canonical seconds')
if not (summary['memory_peak_resident']['mean'] > 1000.0):
    raise SystemExit('unit JSON memory summary is not canonical bytes')

with open(csv_path, newline='') as handle:
    rows = list(csv.reader(handle))
if rows[0] != ['command', 'time_wall_clock_unit', 'time_wall_clock_mean',
               'time_wall_clock_stddev', 'time_wall_clock_median',
               'time_wall_clock_min', 'time_wall_clock_max',
               'memory_peak_resident_unit', 'memory_peak_resident_mean',
               'memory_peak_resident_stddev', 'memory_peak_resident_median',
               'memory_peak_resident_min', 'memory_peak_resident_max']:
    raise SystemExit('unit CSV header differs: %r' % (rows[0],))
row = rows[1]
if row[0] != 'sleep 0.05' or row[1] != 'ms' or row[7] != 'MiB':
    raise SystemExit('unit CSV command or symbols differ: %r' % (row,))
if row[3] == '' or row[9] == '':
    raise SystemExit('unit CSV two-run stddev is empty')
for index, name, field, scale in [
        (2, 'time_wall_clock', 'mean', 1e-3),
        (3, 'time_wall_clock', 'stddev', 1e-3),
        (4, 'time_wall_clock', 'median', 1e-3),
        (5, 'time_wall_clock', 'min', 1e-3),
        (6, 'time_wall_clock', 'max', 1e-3),
        (8, 'memory_peak_resident', 'mean', 1048576.0),
        (9, 'memory_peak_resident', 'stddev', 1048576.0),
        (10, 'memory_peak_resident', 'median', 1048576.0),
        (11, 'memory_peak_resident', 'min', 1048576.0),
        (12, 'memory_peak_resident', 'max', 1048576.0)]:
    expected = summary[name][field] / scale
    if not math.isclose(float(row[index]), expected, rel_tol=1e-9, abs_tol=1e-12):
        raise SystemExit('unit CSV %s %s value differs: %r vs %r' % (
            name, field, row[index], expected))
if not (float(row[2]) > 10.0):
    raise SystemExit('unit CSV wall mean is not scaled to ms')

with open(md_path, newline='') as handle:
    md_lines = handle.read().splitlines()
if md_lines[0] != '| Command | Mean Wall Time [ms] | Change | Factor |':
    raise SystemExit('unit Markdown header differs: %r' % (md_lines[0],))
cells = [cell.strip() for cell in md_lines[2].strip('|').split('|')]
if cells[0] != '`sleep 0.05`' or not re.match(
        '^[0-9]+\\.[0-9]( \u00b1 [0-9]+\\.[0-9])?$', cells[1]):
    raise SystemExit('unit Markdown row differs: %r' % (cells,))
PY
then
    pass "metric unit suffixes scale report CSV and keep JSON canonical"
else
    fail "metric unit suffixes scale report CSV and keep JSON canonical (exit $unit_rc)"
fi

us_csv="$tmpdir/units-us.csv"
us_out="$tmpdir/units-us.out"
"$BIN" --metrics time_wall_clock:us --runs 1 --export-csv "$us_csv" \
    'true' > "$us_out" 2>/dev/null
us_rc=$?
if [ "$us_rc" -eq 0 ] && python3 - "$us_csv" "$us_out" <<'PY'
import csv
import sys

with open(sys.argv[1], newline='') as handle:
    rows = list(csv.reader(handle))
if rows[1][1] != '\u00b5s':
    raise SystemExit('ASCII us CSV unit is not micro sign: %r' % (rows[1][1],))
report = open(sys.argv[2], encoding='utf-8').read()
if '95% CI [\u00b5s]:' not in report:
    raise SystemExit('ASCII us report CI bracket is not micro sign')
if '\u00b5s' not in report:
    raise SystemExit('ASCII us report unit is not micro sign')
PY
then
    pass "ASCII us maps to canonical micro sign in CSV and report"
else
    fail "ASCII us maps to canonical micro sign in CSV and report (exit $us_rc)"
fi

mem_unit_md="$tmpdir/units-mem.md"
"$BIN" --metrics memory_peak_resident:KiB --runs 1 --export-markdown \
    "$mem_unit_md" 'true' >/dev/null 2>&1
mem_unit_rc=$?
if [ "$mem_unit_rc" -eq 0 ] && python3 - "$mem_unit_md" <<'PY'
import re
import sys

lines = open(sys.argv[1]).read().splitlines()
if lines[0] != '| Command | Mean Memory [KiB] | Change | Factor |':
    raise SystemExit('memory unit Markdown header differs: %r' % (lines[0],))
cells = [cell.strip() for cell in lines[2].strip('|').split('|')]
if not re.match(r'^[0-9]+\.[0-9]$', cells[1]):
    raise SystemExit('memory unit Markdown value precision differs: %r' % (cells[1],))
PY
then
    pass "explicit memory unit overrides Markdown auto-selection"
else
    fail "explicit memory unit overrides Markdown auto-selection (exit $mem_unit_rc)"
fi

# Increment 3a regression checks: parser forms, diagnostics, exit split,
# signals, parameter edge cases, and identity.
short_help_out=$("$BIN" -h 2>/dev/null)
short_help_rc=$?
short_ver_out=$("$BIN" -V 2>/dev/null)
short_ver_rc=$?
if [ "$short_help_rc" -eq 0 ] && [ "$short_ver_rc" -eq 0 ] && \
   printf '%s\n' "$short_help_out" | grep -Fq 'Usage: hyperfart [OPTIONS] <command>...' && \
   [ "$short_ver_out" = "hyperfart 0.1.0" ]; then
    pass "-h and -V print hyperfart help and version with exit 0"
else
    fail "-h and -V print hyperfart help and version with exit 0 (exit $short_help_rc/$short_ver_rc)"
fi
if ! printf '%s\n' "$short_help_out" | grep -Fq -- '-m, --min-runs <NUM>' || \
   ! printf '%s\n' "$short_help_out" | grep -Fq -- '-M, --max-runs <NUM>' || \
   printf '%s\n' "$short_help_out" | grep -Fq -- '--min-benchmarking-time' || \
   printf '%s\n' "$short_help_out" | grep -Fq -- '--debug-mode' || \
   ! printf '%s\n' "$short_help_out" | grep -Fq -- '--style <TYPE>' || \
   ! printf '%s\n' "$short_help_out" | grep -Fq -- 'Set output style type (default: auto).' || \
   ! printf '%s\n' "$short_help_out" | grep -Fq -- '--export-asciidoc' || \
   ! printf '%s\n' "$short_help_out" | grep -Fq -- '--export-orgmode' || \
   ! printf '%s\n' "$short_help_out" | grep -Fq -- '--output <WHERE>' || \
   ! printf '%s\n' "$short_help_out" | grep -Fq -- '--input <WHERE>' || \
   ! python3 - "$short_help_out" <<'PY'
import sys
text = sys.argv[1]
ignore = text.find('--ignore-failure[=<MODE>]')
style = text.find('--style <TYPE>')
export = text.find('--export-asciidoc <FILE>')
if not (0 <= ignore < style < export):
    raise SystemExit('style help order differs: %r' % ((ignore, style, export),))
if '[possible values:' in text:
    raise SystemExit('style possible values should be hidden from help')
PY
then
    fail "help lists implemented options and omits hidden options"
else
    pass "help lists implemented options and omits hidden options"
fi

"$BIN" -r 10 -- true >/dev/null 2>&1
check_eq "-- terminates options and runs command" 0 "$?"
"$BIN" -r 10 -- -x >/dev/null 2>"$tmpdir/dashdash.err"
dashdash_rc=$?
if [ "$dashdash_rc" -eq 1 ] && \
   grep -Fq "Error: Failed to run command '-x': No such file or directory (os error 2)" "$tmpdir/dashdash.err"; then
    pass "-- passes leading-dash command to runtime"
else
    fail "-- passes leading-dash command to runtime (exit $dashdash_rc)"
fi

short_form_out=$("$BIN" -r10 -w=0 -n=foo -ptrue true 2>/dev/null)
short_form_rc=$?
if [ "$short_form_rc" -eq 0 ] && printf '%s\n' "$short_form_out" | grep -Fq 'Benchmark 1: foo (10 runs)'; then
    pass "short attached and equals forms parse and run"
else
    fail "short attached and equals forms parse and run (exit $short_form_rc)"
fi

rep_err=$("$BIN" -r 1 -r 2 true 2>&1 >/dev/null)
rep_rc=$?
if [ "$rep_rc" -eq 2 ] && \
   printf '%s\n' "$rep_err" | grep -Fq "error: the argument '--runs <NUM>' cannot be used multiple times"; then
    pass "repeated --runs exits 2 with reference diagnostic"
else
    fail "repeated --runs exits 2 with reference diagnostic (exit $rep_rc)"
fi
"$BIN" --show-output --show-output -r 10 true >/dev/null 2>&1
check_eq "repeated --show-output exits 2" 2 "$?"
"$BIN" --shell sh --shell sh -r 10 true >/dev/null 2>&1
check_eq "repeated --shell uses last value and exits 0" 0 "$?"
conflict_err=$("$BIN" -S -N -r 1 true 2>&1 >/dev/null)
conflict_rc=$?
if [ "$conflict_rc" -eq 2 ] && \
   printf '%s\n' "$conflict_err" | grep -Fq "error: the argument '-S' cannot be used with '-N'"; then
    pass "-S and -N conflict exits 2 with reference diagnostic"
else
    fail "-S and -N conflict exits 2 with reference diagnostic (exit $conflict_rc)"
fi
ref_err=$("$BIN" --reference true true 2>&1 >/dev/null)
ref_rc=$?
if [ "$ref_rc" -eq 2 ] && \
   printf '%s\n' "$ref_err" | grep -Fq "error: invalid value 'true' for '--reference [<CMD>]': The --reference option has been removed."; then
    pass "--reference returns removal guidance with parse error exit 2"
else
    fail "--reference returns removal guidance with parse error exit 2 (exit $ref_rc)"
fi

parse_err=$("$BIN" --bogus true 2>&1 >/dev/null)
parse_rc=$?
if [ "$parse_rc" -eq 2 ] && \
   printf '%s\n' "$parse_err" | grep -Fq "error: unexpected argument '--bogus' found" && \
   printf '%s\n' "$parse_err" | grep -Fq "Usage: hyperfart [OPTIONS] <command>..."; then
    pass "unknown option exits 2 with reference parse structure"
else
    fail "unknown option exits 2 with reference parse structure (exit $parse_rc)"
fi
empty_arg_err=$("$BIN" -r 1 '' 2>&1 >/dev/null)
empty_arg_rc=$?
if [ "$empty_arg_rc" -eq 2 ] && \
   printf '%s\n' "$empty_arg_err" | grep -Fq "error: a value is required for '<command>...' but none was supplied"; then
    pass "empty command argument exits 2 with reference parse diagnostic"
else
    fail "empty command argument exits 2 with reference parse diagnostic (exit $empty_arg_rc)"
fi
white_err=$("$BIN" -r 1 '   ' 2>&1 >/dev/null)
white_rc=$?
if [ "$white_rc" -eq 1 ] && [ "$white_err" = "Error: Can not execute empty command" ]; then
    pass "whitespace-only command exits 1 with reference diagnostic"
else
    fail "whitespace-only command exits 1 with reference diagnostic (exit $white_rc)"
fi
shell_empty_err=$("$BIN" --shell '' -r 1 true 2>&1 >/dev/null)
shell_empty_rc=$?
if [ "$shell_empty_rc" -eq 1 ] && \
   printf '%s\n' "$shell_empty_err" | grep -Fq "Error: An empty command has been specified for the '--shell <command>' option" && \
   ! printf '%s\n' "$shell_empty_err" | grep -Fq 'warning:'; then
    pass "empty shell value is validation error exit 1 before warnings"
else
    fail "empty shell value is validation error exit 1 before warnings (exit $shell_empty_rc)"
fi
metric_val_err=$("$BIN" --metrics bogus -r 1 true 2>&1 >/dev/null)
metric_val_rc=$?
if [ "$metric_val_rc" -eq 1 ] && \
   printf '%s\n' "$metric_val_err" | grep -Fq "Error: Unknown metric 'bogus'. Expected one of: time_wall_clock"; then
    pass "unknown metric is validation error exit 1 with reference diagnostic"
else
    fail "unknown metric is validation error exit 1 with reference diagnostic (exit $metric_val_rc)"
fi
range_err=$("$BIN" -P n 3 1 -r 1 true 2>&1 >/dev/null)
range_rc=$?
if [ "$range_rc" -eq 1 ] && [ "$range_err" = "Error: Empty parameter range" ]; then
    pass "empty parameter range exits 1 with reference diagnostic"
else
    fail "empty parameter range exits 1 with reference diagnostic (exit $range_rc)"
fi

duplicate_name_err=$("$BIN" -L x a,b -L x c,d -r 1 true 2>&1 >/dev/null)
duplicate_name_rc=$?
if [ "$duplicate_name_rc" -eq 1 ] && \
   [ "$duplicate_name_err" = "Error: Duplicate parameter names: x" ]; then
    pass "duplicate -L names exit 1 with reference diagnostic"
else
    fail "duplicate -L names exit 1 with reference diagnostic (exit $duplicate_name_rc)"
fi
empty_name_out=$("$BIN" -L '' a,b -r 10 true 2>/dev/null)
empty_name_rc=$?
if [ "$empty_name_rc" -eq 0 ] && \
   printf '%s\n' "$empty_name_out" | grep -Fq 'Benchmark 1: true ( = a) (10 runs)' && \
   printf '%s\n' "$empty_name_out" | grep -Fq 'Benchmark 2: true ( = b) (10 runs)'; then
    pass "empty -L parameter name accepted with reference suffix"
else
    fail "empty -L parameter name accepted with reference suffix (exit $empty_name_rc)"
fi

ignore_empty_err=$("$BIN" -r 1 -i= false 2>&1 >/dev/null)
ignore_empty_rc=$?
if [ "$ignore_empty_rc" -eq 0 ] && \
   printf '%s\n' "$ignore_empty_err" | grep -Fq '  Warning: Ignoring non-zero exit code.'; then
    pass "-i= accepts all-non-zero mode"
else
    fail "-i= accepts all-non-zero mode (exit $ignore_empty_rc)"
fi
"$BIN" --ignore-failure=' 1 , 2 ' -r 1 "sh -c 'exit 1'" >/dev/null 2>&1
check_eq "--ignore-failure trims whitespace around code list" 0 "$?"
ignore_bad_err=$("$BIN" --ignore-failure=abc -r 1 false 2>&1 >/dev/null)
ignore_bad_rc=$?
if [ "$ignore_bad_rc" -eq 1 ] && \
   printf '%s\n' "$ignore_bad_err" | grep -Fq "Error: Could not read numeric integer argument to '--ignore-failure': invalid digit found in string"; then
    pass "--ignore-failure invalid code is exit 1 validation error"
else
    fail "--ignore-failure invalid code is exit 1 validation error (exit $ignore_bad_rc)"
fi
ignore_256_err=$("$BIN" --ignore-failure=256 -r 1 false 2>&1 >/dev/null)
ignore_256_rc=$?
if [ "$ignore_256_rc" -eq 1 ] && \
   printf '%s\n' "$ignore_256_err" | grep -Fq "Error: Command 'false' terminated with non-zero exit code 1"; then
    pass "--ignore-failure accepts integer 256 and rejects exit code 1 at runtime"
else
    fail "--ignore-failure accepts integer 256 and rejects exit code 1 at runtime (exit $ignore_256_rc)"
fi

signal_json_143="$tmpdir/signal-143.json"
"$BIN" -r 10 -i --export-json "$signal_json_143" "sh -c 'kill -TERM \$\$'" >/dev/null 2>&1
signal_json_rc=$?
if [ "$signal_json_rc" -eq 0 ] && python3 - "$signal_json_143" <<'PY'
import json
import sys
with open(sys.argv[1], newline='') as handle:
    doc = json.load(handle)
codes = [m['exit_code'] for m in doc['results'][0]['measurements']]
if codes != [143] * 10:
    raise SystemExit('signal exit codes differ: %r' % (codes,))
PY
then
    pass "ignored signal JSON exit_code records 128 + signal"
else
    fail "ignored signal JSON exit_code records 128 + signal (exit $signal_json_rc)"
fi
signal_json_137="$tmpdir/signal-137.json"
"$BIN" -r 1 --ignore-failure=137 --export-json "$signal_json_137" \
    "sh -c 'kill -KILL \$\$'" >/dev/null 2>&1
signal_137_rc=$?
if [ "$signal_137_rc" -eq 0 ] && python3 - "$signal_json_137" <<'PY'
import json
import sys
with open(sys.argv[1], newline='') as handle:
    doc = json.load(handle)
if doc['results'][0]['measurements'][0]['exit_code'] != 137:
    raise SystemExit('specific signal exit_code is not 137')
PY
then
    pass "specific ignore code 137 accepts SIGKILL and records 137"
else
    fail "specific ignore code 137 accepts SIGKILL and records 137 (exit $signal_137_rc)"
fi
signal_reject_err=$("$BIN" -r 10 "sh -c 'kill -TERM \$\$'" 2>&1 >/dev/null)
signal_reject_rc=$?
if [ "$signal_reject_rc" -eq 1 ] && \
   printf '%s\n' "$signal_reject_err" | grep -Fq "was terminated by a signal in the first benchmark run" && \
   printf '%s\n' "$signal_reject_err" | grep -Fq "the '-i'/'--ignore-failure' option"; then
    pass "signal failure exits 1 with reference phase and hint diagnostic"
else
    fail "signal failure exits 1 with reference phase and hint diagnostic (exit $signal_reject_rc)"
fi

tiny_csv="$tmpdir/tiny-scan.csv"
"$BIN" -P d 0.123456789012 0.123456789013 -D 0.000000000001 -r 1 \
    --export-csv "$tiny_csv" true >/dev/null 2>&1
tiny_rc=$?
if [ "$tiny_rc" -eq 0 ] && python3 - "$tiny_csv" <<'PY'
import csv
import sys
with open(sys.argv[1], newline='') as handle:
    rows = list(csv.reader(handle))
values = [row[-1] for row in rows[1:]]
if values != ['0.123456789012', '0.123456789013']:
    raise SystemExit('12-decimal scan values differ: %r' % (values,))
PY
then
    pass "12-decimal parameter scan accepted as documented compatibility exception"
else
    fail "12-decimal parameter scan accepted as documented compatibility exception (exit $tiny_rc)"
fi

# increment 1 child policy, environment display, and export checks
input_err=$("$BIN" --input missing-file-xyz -r 1 true 2>&1 >/dev/null)
input_rc=$?
if [ "$input_rc" -eq 1 ] && \
   [ "$input_err" = "Error: The file 'missing-file-xyz' specified as '--input' does not exist" ]; then
    pass "--input missing file exits 1 with reference diagnostic"
else
    fail "--input missing file exits 1 with reference diagnostic (exit $input_rc)"
fi
input_eq_err=$("$BIN" --input=missing-file-xyz -r 1 true 2>&1 >/dev/null)
input_eq_rc=$?
if [ "$input_eq_rc" -eq 1 ] && \
   [ "$input_eq_err" = "Error: The file 'missing-file-xyz' specified as '--input' does not exist" ]; then
    pass "--input= missing file exits 1 with reference diagnostic"
else
    fail "--input= missing file exits 1 with reference diagnostic (exit $input_eq_rc)"
fi
output_bad_err=$("$BIN" --output foo -r 1 true 2>&1 >/dev/null)
output_bad_rc=$?
if [ "$output_bad_rc" -eq 1 ] && \
   [ "$output_bad_err" = "Error: Unknown output policy 'foo'. Use './foo' to output to a file named 'foo'." ]; then
    pass "--output single-component path exits 1 with reference diagnostic"
else
    fail "--output single-component path exits 1 with reference diagnostic (exit $output_bad_rc)"
fi
output_count_err=$("$BIN" --output null --output null -r 1 true true true 2>&1 >/dev/null)
output_count_rc=$?
if [ "$output_count_rc" -eq 1 ] && \
   printf '%s\n' "$output_count_err" | grep -Fq "The '--output' option has to be provided just once or N times, where N=3"; then
    pass "--output count mismatch exits 1 with reference diagnostic"
else
    fail "--output count mismatch exits 1 with reference diagnostic (exit $output_count_rc)"
fi
conflict_output_err=$("$BIN" --show-output --output null -r 1 true 2>&1 >/dev/null)
conflict_output_rc=$?
if [ "$conflict_output_rc" -eq 2 ] && \
   printf '%s\n' "$conflict_output_err" | grep -Fq "error: the argument '--show-output' cannot be used with '--output <WHERE>'"; then
    pass "--show-output conflicts with --output with exit 2"
else
    fail "--show-output conflicts with --output with exit 2 (exit $conflict_output_rc)"
fi
repeated_input_err=$("$BIN" --input null --input null -r 1 true 2>&1 >/dev/null)
repeated_input_rc=$?
if [ "$repeated_input_rc" -eq 2 ] && \
   printf '%s\n' "$repeated_input_err" | grep -Fq "the argument '--input <WHERE>' cannot be used multiple times"; then
    pass "repeated --input exits 2 with reference diagnostic"
else
    fail "repeated --input exits 2 with reference diagnostic (exit $repeated_input_rc)"
fi
missing_output_err=$("$BIN" --output 2>&1 >/dev/null)
missing_output_rc=$?
if [ "$missing_output_rc" -eq 2 ] && \
   printf '%s\n' "$missing_output_err" | grep -Fq "a value is required for '--output <WHERE>'"; then
    pass "missing --output value exits 2"
else
    fail "missing --output value exits 2 (exit $missing_output_rc)"
fi

out_input_file="$tmpdir/cli-input.txt"
printf 'CLI-INPUT' > "$out_input_file"
input_read_out=$("$BIN" --input "$out_input_file" --show-output -r 1 cat 2>/dev/null)
input_read_rc=$?
if [ "$input_read_rc" -eq 0 ] && printf '%s\n' "$input_read_out" | grep -Fq 'CLI-INPUT'; then
    pass "--input FILE feeds each child from the file"
else
    fail "--input FILE feeds each child from the file (exit $input_read_rc)"
fi
out_policy_file="$tmpdir/cli-captured.log"
"$BIN" "--output=$out_policy_file" -r 1 'echo CLI-FIRST' >/dev/null 2>&1
out_policy_rc=$?
"$BIN" "--output=$out_policy_file" -r 1 'echo CLI-SECOND' >/dev/null 2>&1
out_policy_rc2=$?
if [ "$out_policy_rc" -eq 0 ] && [ "$out_policy_rc2" -eq 0 ] && \
   [ "$(cat "$out_policy_file")" = "CLI-SECOND" ]; then
    pass "--output FILE captures stdout and truncates per launch"
else
    fail "--output FILE captures stdout and truncates per launch (exit $out_policy_rc/$out_policy_rc2)"
fi
cat > "$tmpdir/emit-pipe" <<'SH'
#!/bin/sh
printf 'PIPE-MARKER\n'
SH
chmod +x "$tmpdir/emit-pipe"
pipe_out=$("$BIN" --output=pipe -r 1 "$tmpdir/emit-pipe" 2>/dev/null)
pipe_rc=$?
if [ "$pipe_rc" -eq 0 ] && ! printf '%s\n' "$pipe_out" | grep -Fq 'PIPE-MARKER'; then
    pass "--output=pipe drains and discards stdout"
else
    fail "--output=pipe drains and discards stdout (exit $pipe_rc)"
fi
cat > "$tmpdir/emit-inherit" <<'SH'
#!/bin/sh
printf 'INHERIT-MARKER\n'
SH
chmod +x "$tmpdir/emit-inherit"
inherit_out=$("$BIN" --output=inherit -r 1 "$tmpdir/emit-inherit" 2>/dev/null)
inherit_rc=$?
if [ "$inherit_rc" -eq 0 ] && printf '%s\n' "$inherit_out" | grep -Fq 'INHERIT-MARKER'; then
    pass "--output=inherit passes child stdout through"
else
    fail "--output=inherit passes child stdout through (exit $inherit_rc)"
fi
cat > "$tmpdir/emit-one" <<'SH'
#!/bin/sh
printf 'ONE'
SH
cat > "$tmpdir/emit-two" <<'SH'
#!/bin/sh
printf 'TWO'
SH
chmod +x "$tmpdir/emit-one" "$tmpdir/emit-two"
per_cmd_one="$tmpdir/per-one.log"
per_cmd_two="$tmpdir/per-two.log"
"$BIN" "--output=$per_cmd_one" "--output=$per_cmd_two" -r 1 "$tmpdir/emit-one" "$tmpdir/emit-two" >/dev/null 2>&1
per_cmd_rc=$?
if [ "$per_cmd_rc" -eq 0 ] && [ "$(cat "$per_cmd_one")" = "ONE" ] && \
   [ "$(cat "$per_cmd_two")" = "TWO" ]; then
    pass "per-command --output policies apply to each command"
else
    fail "per-command --output policies apply to each command (exit $per_cmd_rc)"
fi

env_json="$tmpdir/env-display.json"
"$BIN" -r 1 --env 'A=1 PROBE_B=two' --export-json "$env_json" true >/dev/null 2>&1
env_json_rc=$?
if [ "$env_json_rc" -eq 0 ] && python3 - "$env_json" <<'PY'
import json
import sys
raw = open(sys.argv[1], encoding='utf-8').read()
doc = json.loads(raw)
result = doc['results'][0]
if result['command'] != 'true':
    raise SystemExit('json command differs')
if result.get('name') != 'A=1 PROBE_B=two true':
    raise SystemExit('json environment name differs: %r' % (result.get('name'),))
if result.get('environment') != {'A': '1', 'PROBE_B': 'two'}:
    raise SystemExit('json environment object differs: %r' % (result.get('environment'),))
if '"environment": {\n        "A": "1",\n        "PROBE_B": "two"\n      },' not in raw:
    raise SystemExit('json environment object order differs')
if doc['metadata'].get('hyperfart_version') != '0.1.0' or doc['schema_version'] != 2:
    raise SystemExit('json metadata changed unexpectedly')
PY
then
    pass "JSON environment object, name, and metadata unchanged"
else
    fail "JSON environment object, name, and metadata unchanged (exit $env_json_rc)"
fi
env_md="$tmpdir/env-display.md"
"$BIN" -L x 1,2 --env 'PROBE_A={x}' -r 5 --export-markdown "$env_md" 'sleep 0.02' >/dev/null 2>&1
env_md_rc=$?
env_md_fixed="$tmpdir/env-display-fixed.md"
"$BIN" -L x 1,2 --env 'PROBE_A=fixed' -r 5 --export-markdown "$env_md_fixed" 'sleep 0.02' >/dev/null 2>&1
env_md_fixed_rc=$?
if [ "$env_md_rc" -eq 0 ] && [ "$env_md_fixed_rc" -eq 0 ] && \
   python3 - "$env_md" "$env_md_fixed" <<'PY'
import sys
used = open(sys.argv[1], encoding='utf-8').read()
fixed = open(sys.argv[2], encoding='utf-8').read()
if '| `PROBE_A=1 sleep 0.02` |' not in used or '(x = 1)' in used:
    raise SystemExit('env placeholder markdown differs: %r' % (used,))
if '| `PROBE_A=fixed sleep 0.02 (x = 1)` |' not in fixed:
    raise SystemExit('fixed env markdown differs: %r' % (fixed,))
PY
then
    pass "environment-prefixed display names and unused placeholder detection"
else
    fail "environment-prefixed display names and unused placeholder detection (exit $env_md_rc/$env_md_fixed_rc)"
fi
early_json="$tmpdir/early.json"
early_err=$("$BIN" --export-json "$early_json" --export-csv "$tmpdir/missing/out.csv" -r 1 true 2>&1 >/dev/null)
early_rc=$?
if [ "$early_rc" -eq 1 ] && [ -f "$early_json" ] && [ ! -s "$early_json" ] && \
   printf '%s\n' "$early_err" | grep -Fq "Could not create export file"; then
    pass "later exporter failure leaves earlier export file truncated"
else
    fail "later exporter failure leaves earlier export file truncated (exit $early_rc)"
fi
later_out=$("$BIN" -r 1 true false 2>/dev/null)
later_rc=$?
if [ "$later_rc" -eq 1 ] && printf '%s\n' "$later_out" | grep -Fq 'Benchmark 1: true (1 run)' && \
   ! printf '%s\n' "$later_out" | grep -Fq 'Benchmark 2: false'; then
    pass "later command failure leaves earlier report printed"
else
    fail "later command failure leaves earlier report printed (exit $later_rc)"
fi


# Increment 2 regression checks: run bounds, automatic selection, hidden
# min-benchmarking-time, and debug-mode mock executor.
bounds_help=$("$BIN" --help 2>/dev/null)
if python3 - "$bounds_help" <<'PY'
import sys
text = sys.argv[1]
positions = [
    text.find('-w, --warmup <NUM>'),
    text.find('-m, --min-runs <NUM>'),
    text.find('-M, --max-runs <NUM>'),
    text.find('-r, --runs <NUM>'),
]
if any(p < 0 for p in positions) or positions != sorted(positions):
    raise SystemExit('help run option order differs: %r' % (positions,))
if '--min-benchmarking-time' in text or '--debug-mode' in text:
    raise SystemExit('hidden option appears in help')
if 'automatically determines the number of runs' not in text:
    raise SystemExit('runs help lacks automatic selection text')
PY
then
    pass "help orders -w -m -M -r and omits hidden options"
else
    fail "help orders -w -m -M -r and omits hidden options"
fi

"$BIN" -m 0 true >/dev/null 2>"$tmpdir/minzero.err"
m0_rc=$?
"$BIN" -M 0 true >/dev/null 2>"$tmpdir/maxzero.err"
M0_rc=$?
"$BIN" -m=-1 true >/dev/null 2>"$tmpdir/mm1.err"
mm1_rc=$?
"$BIN" -m abc true >/dev/null 2>"$tmpdir/mabc.err"
mabc_rc=$?
"$BIN" -M >/dev/null 2>"$tmpdir/missingM.err"
missingM_rc=$?
"$BIN" -m 1 -m 2 true >/dev/null 2>"$tmpdir/repMmin.err"
repMmin_rc=$?
"$BIN" -M 18446744073709551616 true >/dev/null 2>"$tmpdir/Moverflow.err"
Moverflow_rc=$?
"$BIN" -r 1 -m 2 true >/dev/null 2>"$tmpdir/rmin.err"
rmin_rc=$?
"$BIN" -r 1 -M 2 true >/dev/null 2>"$tmpdir/rM.err"
rM_rc=$?
"$BIN" -m 5 -M 1 true >/dev/null 2>"$tmpdir/minmax.err"
minmax_rc=$?
if [ "$m0_rc" -eq 2 ] && grep -Fq "invalid value '0' for '--min-runs <NUM>': 0 is not in 1..18446744073709551615" "$tmpdir/minzero.err" && \
   [ "$M0_rc" -eq 2 ] && grep -Fq "invalid value '0' for '--max-runs <NUM>': 0 is not in 1..18446744073709551615" "$tmpdir/maxzero.err" && \
   [ "$mm1_rc" -eq 2 ] && grep -Fq "invalid value '-1' for '--min-runs <NUM>': invalid digit found in string" "$tmpdir/mm1.err" && \
   [ "$mabc_rc" -eq 2 ] && grep -Fq "invalid value 'abc' for '--min-runs <NUM>': invalid digit found in string" "$tmpdir/mabc.err" && \
   [ "$missingM_rc" -eq 2 ] && grep -Fq "a value is required for '--max-runs <NUM>' but none was supplied" "$tmpdir/missingM.err" && \
   [ "$repMmin_rc" -eq 2 ] && grep -Fq "the argument '--min-runs <NUM>' cannot be used multiple times" "$tmpdir/repMmin.err" && \
   [ "$Moverflow_rc" -eq 2 ] && grep -Fq "invalid value '18446744073709551616' for '--max-runs <NUM>': number too large to fit in target type" "$tmpdir/Moverflow.err" && \
   [ "$rmin_rc" -eq 2 ] && grep -Fq "the argument '--runs <NUM>' cannot be used with '--min-runs <NUM>'" "$tmpdir/rmin.err" && \
   [ "$rM_rc" -eq 2 ] && grep -Fq "the argument '--runs <NUM>' cannot be used with '--max-runs <NUM>'" "$tmpdir/rM.err" && \
   [ "$minmax_rc" -eq 1 ] && grep -Fq "Error: Conflicting requirements for the number of runs (empty range, min is larger than max)" "$tmpdir/minmax.err"; then
    pass "run bounds parse errors, overflow, conflicts, and min>max validation"
else
    fail "run bounds parse errors, overflow, conflicts, and min>max validation (rc=$m0_rc/$M0_rc/$mm1_rc/$mabc_rc/$missingM_rc/$repMmin_rc/$Moverflow_rc/$rmin_rc/$rM_rc/$minmax_rc)"
    for bound_case in minzero maxzero mm1 mabc missingM repMmin Moverflow rmin rM minmax; do
        printf 'bound stderr %s: ' "$bound_case" >&2
        tr '\n' ' ' < "$tmpdir/$bound_case.err" >&2
        printf '\n' >&2
    done
fi

"$BIN" --min-benchmarking-time 0 -m2 -M=2 --debug-mode 'sleep 0.1' >/dev/null 2>&1
bounds_forms_rc=$?
"$BIN" --min-benchmarking-time 0 --min-runs=1 --max-runs=1 --debug-mode 'sleep 0.1' >/dev/null 2>&1
bounds_long_forms_rc=$?
if [ "$bounds_forms_rc" -eq 0 ] && [ "$bounds_long_forms_rc" -eq 0 ]; then
    pass "run bound attached and equals forms accepted"
else
    fail "run bound attached and equals forms accepted (rc=$bounds_forms_rc/$bounds_long_forms_rc)"
fi

"$BIN" --min-benchmarking-time >/dev/null 2>"$tmpdir/mbtmissing.err"
mbtmissing_rc=$?
"$BIN" --min-benchmarking-time 1 --min-benchmarking-time 2 -r 1 true >/dev/null 2>"$tmpdir/mbtrepeat.err"
mbtrepeat_rc=$?
"$BIN" --min-benchmarking-time abc -r 1 true >/dev/null 2>"$tmpdir/mbtbad.err"
mbtbad_rc=$?
"$BIN" --min-benchmarking-time= -r 1 true >/dev/null 2>"$tmpdir/mbtempty.err"
mbtempty_rc=$?
"$BIN" --min-benchmarking-time=-1 -r 1 true >/dev/null 2>"$tmpdir/mbtneg.err"
mbtneg_rc=$?
"$BIN" --min-benchmarking-time 0 -r 1 true >/dev/null 2>"$tmpdir/mbtzero.err"
mbtzero_rc=$?
if [ "$mbtmissing_rc" -eq 2 ] && grep -Fq "a value is required for '--min-benchmarking-time <min-benchmarking-time>' but none was supplied" "$tmpdir/mbtmissing.err" && \
   [ "$mbtrepeat_rc" -eq 2 ] && grep -Fq "the argument '--min-benchmarking-time <min-benchmarking-time>' cannot be used multiple times" "$tmpdir/mbtrepeat.err" && \
   [ "$mbtbad_rc" -eq 1 ] && grep -Fq "Error: Could not read numeric floating point argument to '--min-benchmarking-time': invalid float literal" "$tmpdir/mbtbad.err" && \
   [ "$mbtempty_rc" -eq 1 ] && grep -Fq "Error: Could not read numeric floating point argument to '--min-benchmarking-time': cannot parse float from empty string" "$tmpdir/mbtempty.err" && \
   [ "$mbtneg_rc" -eq 0 ] && [ "$mbtzero_rc" -eq 0 ]; then
    pass "--min-benchmarking-time parsing, missing, repeated, and float diagnostics"
else
    fail "--min-benchmarking-time parsing, missing, repeated, and float diagnostics (rc=$mbtmissing_rc/$mbtrepeat_rc/$mbtbad_rc/$mbtempty_rc/$mbtneg_rc/$mbtzero_rc)"
fi

# Debug-mode JSON selection and metric fields.
dbgdir="$tmpdir/increment2"
mkdir -p "$dbgdir"
"$BIN" --debug-mode --export-json "$dbgdir/auto.json" 'sleep 0.1' >/dev/null 2>&1
dbg_auto_rc=$?
"$BIN" --debug-mode --min-benchmarking-time 0.25 -m 5 -M 10 --export-json "$dbgdir/minmax.json" 'sleep 0.1' >/dev/null 2>&1
dbg_minmax_rc=$?
"$BIN" --debug-mode --min-benchmarking-time 3 -M 20 --export-json "$dbgdir/maxbound.json" 'sleep 0.1' >/dev/null 2>&1
dbg_max_rc=$?
"$BIN" --debug-mode --min-benchmarking-time 0 -m 2 -M 4 --export-json "$dbgdir/range.json" 'sleep 0.1' >/dev/null 2>&1
dbg_range_rc=$?
"$BIN" --debug-mode --min-benchmarking-time 1 -m 1 -M 5 --prepare 'sleep 0.4' --export-json "$dbgdir/prep.json" 'sleep 0.2' >/dev/null 2>&1
dbg_prep_rc=$?
"$BIN" --debug-mode --min-benchmarking-time 1 -m 1 -M 5 --conclude 'sleep 0.4' --export-json "$dbgdir/concl.json" 'sleep 0.2' >/dev/null 2>&1
dbg_concl_rc=$?
"$BIN" --debug-mode --min-benchmarking-time 1 -m 1 -M 5 --shell 'sleep 0.3' --export-json "$dbgdir/shelloh.json" 'sleep 0.2' >/dev/null 2>&1
dbg_shell_rc=$?
"$BIN" --debug-mode --min-benchmarking-time 0 -m 2 -M 4 -w 2 --export-json "$dbgdir/warm.json" 'sleep 0.1' >/dev/null 2>&1
dbg_warm_rc=$?
"$BIN" --debug-mode --runs 3 --export-json "$dbgdir/exact.json" 'sleep 0.1' >/dev/null 2>&1
dbg_exact_rc=$?
"$BIN" --debug-mode -M 1 --export-json "$dbgdir/fields.json" 'sleep 0.1' >/dev/null 2>&1
dbg_fields_rc=$?
"$BIN" --debug-mode --min-benchmarking-time=-1 -m 1 -M 2 --export-json "$dbgdir/neg.json" 'sleep 0.1' >/dev/null 2>&1
dbg_neg_rc=$?
"$BIN" --debug-mode --min-benchmarking-time NaN -m 1 -M 2 --export-json "$dbgdir/nan.json" 'sleep 0.1' >/dev/null 2>&1
dbg_nan_rc=$?
"$BIN" --debug-mode --min-benchmarking-time inf -m 1 -M 2 --export-json "$dbgdir/inf.json" 'sleep 0.1' >/dev/null 2>&1
dbg_inf_rc=$?
if python3 - "$dbgdir" "$dbg_auto_rc" "$dbg_minmax_rc" "$dbg_max_rc" "$dbg_range_rc" "$dbg_prep_rc" "$dbg_concl_rc" "$dbg_shell_rc" "$dbg_warm_rc" "$dbg_exact_rc" "$dbg_fields_rc" "$dbg_neg_rc" "$dbg_nan_rc" "$dbg_inf_rc" <<'PY'
import json
import os
import sys

base = sys.argv[1]
rcs = [int(v) for v in sys.argv[2:]]
if any(rc != 0 for rc in rcs):
    raise SystemExit('debug selection command failed: %r' % (rcs,))
expected = {
    'auto.json': 30,
    'minmax.json': 5,
    'maxbound.json': 20,
    'range.json': 2,
    'prep.json': 1,
    'concl.json': 1,
    'shelloh.json': 2,
    'warm.json': 2,
    'exact.json': 3,
    'fields.json': 1,
    'neg.json': 1,
    'nan.json': 1,
    'inf.json': 2,
}
for name, count in expected.items():
    doc = json.load(open(os.path.join(base, name)))
    measurements = doc['results'][0]['measurements']
    if len(measurements) != count:
        raise SystemExit('%s count %d != %d' % (name, len(measurements), count))
fields = json.load(open(os.path.join(base, 'fields.json')))['results'][0]['measurements'][0]
if fields['time_wall_clock'] != {'value': 0.1, 'unit': 'second'}:
    raise SystemExit('debug wall time differs: %r' % (fields['time_wall_clock'],))
for key in ('time_cpu', 'time_user', 'time_system'):
    if fields[key] != {'value': 0.0, 'unit': 'second'}:
        raise SystemExit('debug %s differs: %r' % (key, fields[key]))
if fields['memory_peak_resident'] != {'value': 0.0, 'unit': 'byte'}:
    raise SystemExit('debug memory differs: %r' % (fields['memory_peak_resident'],))
if fields['exit_code'] != 0:
    raise SystemExit('debug exit code differs: %r' % (fields['exit_code'],))
if set(fields) != {'time_wall_clock', 'time_cpu', 'time_user', 'time_system', 'memory_peak_resident', 'exit_code'}:
    raise SystemExit('debug measurement contains unexpected fields: %r' % (sorted(fields),))
PY
then
    pass "debug selection counts, overheads, warmup exclusion, and fake metric fields"
else
    fail "debug selection counts, overheads, warmup exclusion, and fake metric fields"
fi

"$BIN" --debug-mode --debug-mode 'sleep 0.1' >/dev/null 2>"$tmpdir/dbgrep.err"
dbgrep_rc=$?
"$BIN" --debug-mode=true 'sleep 0.1' >/dev/null 2>"$tmpdir/dbgeq.err"
dbgeq_rc=$?
"$BIN" --debug-mode -S 'sleep 0.1' >/dev/null 2>"$tmpdir/dbgS.err"
dbgS_rc=$?
"$BIN" -S --debug-mode 'sleep 0.1' >/dev/null 2>"$tmpdir/Sdbg.err"
Sdbg_rc=$?
"$BIN" --debug-mode -N 'sleep 0.1' >/dev/null 2>"$tmpdir/dbgN.err"
dbgN_rc=$?
"$BIN" --debug-mode -M 1 true >/dev/null 2>"$tmpdir/dbgbadcmd.err"
dbgbadcmd_rc=$?
"$BIN" --debug-mode --metrics cpu_cycles -M 1 'sleep 0.1' >/dev/null 2>"$tmpdir/dbgcounter.err"
dbgcounter_rc=$?
"$BIN" --debug-mode --shell 'sleep 0.3' --metrics cpu_cycles -M 1 'sleep 0.1' >/dev/null 2>"$tmpdir/dbgcounterS.err"
dbgcounterS_rc=$?
if [ "$dbgrep_rc" -eq 2 ] && grep -Fq "the argument '--debug-mode' cannot be used multiple times" "$tmpdir/dbgrep.err" && \
   [ "$dbgeq_rc" -eq 2 ] && grep -Fq "unexpected value 'true' for '--debug-mode' found; no more were expected" "$tmpdir/dbgeq.err" && \
   [ "$dbgS_rc" -eq 2 ] && grep -Fq "the argument '--debug-mode' cannot be used with '-S'" "$tmpdir/dbgS.err" && \
   [ "$Sdbg_rc" -eq 2 ] && grep -Fq "the argument '-S' cannot be used with '--debug-mode'" "$tmpdir/Sdbg.err" && \
   [ "$dbgN_rc" -eq 2 ] && grep -Fq "the argument '--debug-mode' cannot be used with '-N'" "$tmpdir/dbgN.err" && \
   [ "$dbgbadcmd_rc" -eq 1 ] && grep -Fq "Invalid --debug-mode command 'true': expected 'sleep <seconds>'" "$tmpdir/dbgbadcmd.err" && \
   [ "$dbgcounter_rc" -eq 1 ] && grep -Fq "Metric 'cpu_cycles' is unavailable for 'sleep 0.1'. Check platform support and hardware-counter permissions." "$tmpdir/dbgcounter.err" && \
   [ "$dbgcounterS_rc" -eq 1 ] && grep -Fq "Metric 'cpu_cycles' is unavailable for 'sleep 0.1'. Check platform support and hardware-counter permissions." "$tmpdir/dbgcounterS.err"; then
    pass "debug mode conflicts, value/repeat errors, invalid command, and post-collection counter check"
else
    fail "debug mode conflicts, value/repeat errors, invalid command, and post-collection counter check (rc=$dbgrep_rc/$dbgeq_rc/$dbgS_rc/$Sdbg_rc/$dbgN_rc/$dbgbadcmd_rc/$dbgcounter_rc/$dbgcounterS_rc)"
fi

# Debug mode leaves child output files absent and labels --metrics all with no counters.
BIN_ABS="$BIN"
case "$BIN" in
    /*) ;;
    *) BIN_ABS="$(pwd)/$BIN" ;;
esac
(
    cd "$dbgdir" || exit 1
    rm -f ./debug-child-output
    "$BIN_ABS" --debug-mode --min-benchmarking-time 0 -m 1 -M 1 --output=./debug-child-output 'sleep 0.1' >/dev/null 2>&1
    rc=$?
    [ "$rc" -eq 0 ] && [ ! -e ./debug-child-output ]
)
dbg_side_rc=$?
"$BIN" --debug-mode --metrics all --export-csv "$dbgdir/dbg-all-direct.csv" -M 1 'sleep 0.1' >/dev/null 2>&1
dbg_all_direct_rc=$?
"$BIN" --debug-mode --shell 'sleep 0.3' --metrics all --export-csv "$dbgdir/dbg-all-shell.csv" -M 1 'sleep 0.1' >/dev/null 2>&1
dbg_all_shell_rc=$?
if [ "$dbg_side_rc" -eq 0 ] && [ "$dbg_all_direct_rc" -eq 0 ] && [ "$dbg_all_shell_rc" -eq 0 ] && \
   python3 - "$dbgdir" <<'PY'
import sys
for name in ('dbg-all-direct.csv', 'dbg-all-shell.csv'):
    header = open(sys.argv[1] + '/' + name).readline()
    if 'cpu_cycles' in header or 'instructions' in header:
        raise SystemExit('debug --metrics all CSV contains counters: %r' % (header,))
    for metric in ('time_wall_clock', 'time_cpu', 'time_user', 'time_system',
                   'memory_peak_resident'):
        if metric + '_unit' not in header:
            raise SystemExit('debug --metrics all CSV missing %s' % metric)
PY
then
    pass "debug mode creates no child output files and metrics all exports base metrics only"
else
    fail "debug mode creates no child output files and metrics all exports base metrics only (rc=$dbg_side_rc/$dbg_all_direct_rc/$dbg_all_shell_rc)"
fi

# Debug-mode numeric notation and extreme value boundaries.
"$BIN" --debug-mode -r 1 --export-json "$dbgdir/negzero.json" \
    --export-csv "$dbgdir/negzero.csv" 'sleep -0.0' \
    >"$dbgdir/negzero.out" 2>"$dbgdir/negzero.err"
negzero_rc=$?
if [ "$negzero_rc" -eq 0 ] && python3 - "$dbgdir" <<'PY'
import csv
import json
import sys
from pathlib import Path
root = Path(sys.argv[1])
doc = json.loads((root / 'negzero.json').read_text())
result = doc['results'][0]
measurement = result['measurements'][0]['time_wall_clock']['value']
if json.dumps(measurement) != '-0.0':
    raise SystemExit('negative zero JSON measurement differs: %r' % (measurement,))
summary = result['summary']['time_wall_clock']
if json.dumps(summary['mean']) != '0.0':
    raise SystemExit('negative zero JSON mean differs: %r' % (summary['mean'],))
for key in ('median', 'min', 'max'):
    if json.dumps(summary[key]) != '-0.0':
        raise SystemExit('negative zero JSON %s differs: %r' % (key, summary[key]))
rows = list(csv.reader((root / 'negzero.csv').open(newline='')))
header = rows[0]
row = rows[1]
if row[header.index('time_wall_clock_mean')] != '0':
    raise SystemExit('negative zero CSV mean differs: %r' % (row,))
for key in ('median', 'min', 'max'):
    value = row[header.index('time_wall_clock_' + key)]
    if value != '-0':
        raise SystemExit('negative zero CSV %s differs: %r' % (key, value))
PY
then
    pass "debug sleep -0.0 preserves negative zero in JSON and CSV"
else
    fail "debug sleep -0.0 preserves negative zero in JSON and CSV (exit $negzero_rc)"
fi

"$BIN" --debug-mode -r 1 --export-json "$dbgdir/subnormal.json" \
    --export-csv "$dbgdir/subnormal.csv" --export-markdown "$dbgdir/subnormal.md" \
    'sleep 5e-324' >"$dbgdir/subnormal.out" 2>"$dbgdir/subnormal.err"
subnormal_rc=$?
if [ "$subnormal_rc" -eq 0 ] && python3 - "$dbgdir" <<'PY'
import csv
import json
import sys
from pathlib import Path
root = Path(sys.argv[1])
doc = json.loads((root / 'subnormal.json').read_text())
result = doc['results'][0]
measurement = result['measurements'][0]['time_wall_clock']['value']
if json.dumps(measurement) != '5e-324':
    raise SystemExit('subnormal JSON measurement differs: %r' % (measurement,))
summary = result['summary']['time_wall_clock']
for key in ('mean', 'median', 'min', 'max'):
    if json.dumps(summary[key]) != '5e-324':
        raise SystemExit('subnormal JSON %s differs: %r' % (key, summary[key]))
rows = list(csv.reader((root / 'subnormal.csv').open(newline='')))
header = rows[0]
row = rows[1]
expected_csv = '0.' + '0' * 323 + '5'
for key in ('mean', 'median', 'min', 'max'):
    value = row[header.index('time_wall_clock_' + key)]
    if value != expected_csv:
        raise SystemExit('subnormal CSV %s differs: len=%d %r' % (key, len(value), value))
stdout = (root / 'subnormal.out').read_text()
if not any('Wall Time' in line and '0.0 ns' in line for line in stdout.splitlines()):
    raise SystemExit('subnormal console unit differs: %r' % (stdout,))
markdown = (root / 'subnormal.md').read_text().splitlines()
if not markdown or markdown[0] != '| Command | Mean Wall Time [ns] | Change | Factor |':
    raise SystemExit('subnormal markdown header differs: %r' % (markdown[:1],))
PY
then
    pass "debug sleep 5e-324 preserves subnormal notation and ns unit"
else
    fail "debug sleep 5e-324 preserves subnormal notation and ns unit (exit $subnormal_rc)"
fi

"$BIN" --debug-mode -r 1 'sleep 1.7976931348623157e308' \
    >"$dbgdir/maxdouble.out" 2>"$dbgdir/maxdouble.err"
maxdouble_rc=$?
if [ "$maxdouble_rc" -eq 0 ] && python3 - "$dbgdir" <<'PY'
import sys
from pathlib import Path
root = Path(sys.argv[1])
huge = (
    '499359204128420987594097371823627218899908287048749236513871'
    '566928292940697642260696350031975029859737377876807006377774'
    '878368544557423530845803327958572366532682860995307556253339'
    '045996221161407438024166808370347541168504135569095074419478'
    '647109537068054658746685117374565927537255850158175485885729'
    '99680.0'
)
stdout = (root / 'maxdouble.out').read_text()
lines = stdout.splitlines()
expected = '  Wall Time  ' + huge + ' h'
if expected not in lines:
    raise SystemExit('max-double Wall Time line differs')
if not any('Memory' in line for line in lines):
    raise SystemExit('max-double report missing Memory row')
stderr = (root / 'maxdouble.err').read_text()
if 'Fortran runtime error' in stderr:
    raise SystemExit('max-double report emitted Fortran runtime error')
PY
then
    pass "debug max-double console report renders without runtime error"
else
    fail "debug max-double console report renders without runtime error (exit $maxdouble_rc)"
fi


# Export numeric notation across all five formats and precision boundaries.
notation_dir="$tmpdir/notation-edges"
mkdir -p "$notation_dir"
"$BIN" --debug-mode -r 1 --style none \
    --export-json "$notation_dir/e.json" --export-csv "$notation_dir/e.csv" \
    --export-markdown "$notation_dir/e.md" --export-asciidoc "$notation_dir/e.adoc" \
    --export-orgmode "$notation_dir/e.org" \
    'sleep -0.0' 'sleep 5e-324' 'sleep 1.7976931348623157e308' \
    'sleep 1e-7' 'sleep 1e16' 'sleep 1e20' 'sleep 0.5' 'sleep 9.6' \
    'sleep 6.84940421565126e-195' 'sleep 9.999999999999998' \
    'sleep 0.9999999999999999' \
    >"$notation_dir/stdout" 2>"$notation_dir/stderr"
notation_rc=$?
if [ "$notation_rc" -eq 0 ] && python3 - "$notation_dir" <<'PY'
import csv
import re
import sys
from pathlib import Path
root = Path(sys.argv[1])
commands = [
    'sleep -0.0',
    'sleep 5e-324',
    'sleep 1.7976931348623157e308',
    'sleep 1e-7',
    'sleep 1e16',
    'sleep 1e20',
    'sleep 0.5',
    'sleep 9.6',
    'sleep 6.84940421565126e-195',
    'sleep 9.999999999999998',
    'sleep 0.9999999999999999',
]
expected_json = {
    'sleep -0.0': '-0.0',
    'sleep 5e-324': '5e-324',
    'sleep 1.7976931348623157e308': '1.7976931348623157e+308',
    'sleep 1e-7': '1e-7',
    'sleep 1e16': '1e+16',
    'sleep 1e20': '1e+20',
    'sleep 0.5': '0.5',
    'sleep 9.6': '9.6',
    'sleep 6.84940421565126e-195': '6.84940421565126e-195',
    'sleep 9.999999999999998': '9.999999999999998',
    'sleep 0.9999999999999999': '0.9999999999999999',
}
expected_csv_value = {
    'sleep -0.0': '-0',
    'sleep 5e-324': '0.' + '0' * 323 + '5',
    'sleep 1.7976931348623157e308': '17976931348623157' + '0' * 292,
    'sleep 1e-7': '0.0000001',
    'sleep 1e16': '10000000000000000',
    'sleep 1e20': '1' + '0' * 20,
    'sleep 0.5': '0.5',
    'sleep 9.6': '9.6',
    'sleep 6.84940421565126e-195': '0.' + '0' * 194 + '684940421565126',
    'sleep 9.999999999999998': '9.999999999999998',
    'sleep 0.9999999999999999': '0.9999999999999999',
}
raw = (root / 'e.json').read_text()
blocks = {}
for match in re.finditer(
        r'"command": "([^"]+)",(.*?)(?=\n      "command":|\n    }\n  \]|\Z)',
        raw, re.S):
    blocks[match.group(1)] = match.group(2)
if list(blocks) != commands:
    raise SystemExit('JSON command blocks differ: %r' % (list(blocks),))
for command in commands:
    match = re.search(r'^\s*"value": ([^,\n]+),', blocks[command], re.M)
    if not match or match.group(1) != expected_json[command]:
        raise SystemExit('JSON measurement notation differs for %r: %r' % (
            command, match.group(1) if match else None))
rows = list(csv.reader((root / 'e.csv').open(newline='')))
header = [
    'command', 'time_wall_clock_unit', 'time_wall_clock_mean',
    'time_wall_clock_stddev', 'time_wall_clock_median',
    'time_wall_clock_min', 'time_wall_clock_max',
    'memory_peak_resident_unit', 'memory_peak_resident_mean',
    'memory_peak_resident_stddev', 'memory_peak_resident_median',
    'memory_peak_resident_min', 'memory_peak_resident_max',
]
if rows[0] != header:
    raise SystemExit('CSV header differs: %r' % (rows[0],))
expected_rows = []
for command in commands:
    if command == 'sleep -0.0':
        row = [command, 's', '0', '', '-0', '-0', '-0', 'B', '0', '', '0', '0', '0']
    else:
        value = expected_csv_value[command]
        row = [command, 's', value, '', value, value, value, 'B', '0', '', '0', '0', '0']
    expected_rows.append(row)
if rows[1:] != expected_rows:
    raise SystemExit('CSV rows differ')
expected_md = '| Command | Mean Wall Time [ns] | Change | Factor |\n|:---|---:|---:|:---|\n| `sleep -0.0` | 0.0 |  |  |\n| `sleep 5e-324` | 0.0 | N/A |  |\n| `sleep 1.7976931348623157e308` | Inf | N/A |  |\n| `sleep 1e-7` | 100.0 | N/A |  |\n| `sleep 1e16` | 9999999999999998758486016.0 | N/A |  |\n| `sleep 1e20` | 99999999999999991433150857216.0 | N/A |  |\n| `sleep 0.5` | 500000000.0 | N/A |  |\n| `sleep 9.6` | 9600000000.0 | N/A |  |\n| `sleep 6.84940421565126e-195` | 0.0 | N/A |  |\n| `sleep 9.999999999999998` | 10000000000.0 | N/A |  |\n| `sleep 0.9999999999999999` | 1000000000.0 | N/A |  |\n'
expected_adoc = '[cols="<,>,>,<"]\n|===\n| Command\n| Mean Wall Time [ns]\n| Change\n| Factor\n\n| `sleep -0.0`\n| 0.0\n|\n|\n\n| `sleep 5e-324`\n| 0.0\n| N/A\n|\n\n| `sleep 1.7976931348623157e308`\n| Inf\n| N/A\n|\n\n| `sleep 1e-7`\n| 100.0\n| N/A\n|\n\n| `sleep 1e16`\n| 9999999999999998758486016.0\n| N/A\n|\n\n| `sleep 1e20`\n| 99999999999999991433150857216.0\n| N/A\n|\n\n| `sleep 0.5`\n| 500000000.0\n| N/A\n|\n\n| `sleep 9.6`\n| 9600000000.0\n| N/A\n|\n\n| `sleep 6.84940421565126e-195`\n| 0.0\n| N/A\n|\n\n| `sleep 9.999999999999998`\n| 10000000000.0\n| N/A\n|\n\n| `sleep 0.9999999999999999`\n| 1000000000.0\n| N/A\n|\n|===\n'
expected_org = '| Command  |  Mean Wall Time [ns] |  Change |  Factor |\n|--+--+--+--|\n| =sleep -0.0=  |  0.0 |   |   |\n| =sleep 5e-324=  |  0.0 |  N/A |   |\n| =sleep 1.7976931348623157e308=  |  Inf |  N/A |   |\n| =sleep 1e-7=  |  100.0 |  N/A |   |\n| =sleep 1e16=  |  9999999999999998758486016.0 |  N/A |   |\n| =sleep 1e20=  |  99999999999999991433150857216.0 |  N/A |   |\n| =sleep 0.5=  |  500000000.0 |  N/A |   |\n| =sleep 9.6=  |  9600000000.0 |  N/A |   |\n| =sleep 6.84940421565126e-195=  |  0.0 |  N/A |   |\n| =sleep 9.999999999999998=  |  10000000000.0 |  N/A |   |\n| =sleep 0.9999999999999999=  |  1000000000.0 |  N/A |   |\n'
for name, expected in (('e.md', expected_md), ('e.adoc', expected_adoc),
                       ('e.org', expected_org)):
    actual = (root / name).read_text()
    if actual != expected:
        raise SystemExit('%s notation differs:\n%r\n%r' % (name, actual, expected))
PY
then
    pass "export numeric notation covers edge values across all five formats"
else
    fail "export numeric notation covers edge values across all five formats (exit $notation_rc)"
fi

# 12-decimal parameter scan notation across all five formats.
tiny_desc_dir="$tmpdir/tiny-scan-all"
mkdir -p "$tiny_desc_dir"
"$BIN" --debug-mode -P d 0.123456789012 0.123456789013 -D 0.000000000001 \
    --runs 1 --style none \
    --export-json "$tiny_desc_dir/e.json" --export-csv "$tiny_desc_dir/e.csv" \
    --export-markdown "$tiny_desc_dir/e.md" --export-asciidoc "$tiny_desc_dir/e.adoc" \
    --export-orgmode "$tiny_desc_dir/e.org" 'sleep {d}' \
    >"$tiny_desc_dir/stdout" 2>"$tiny_desc_dir/stderr"
tiny_desc_rc=$?
if [ "$tiny_desc_rc" -eq 0 ] && python3 - "$tiny_desc_dir" <<'PY'
import csv
import re
import sys
from pathlib import Path
root = Path(sys.argv[1])
raw = (root / 'e.json').read_text()
for command, value in (
        ('sleep 0.123456789012', '0.123456789012'),
        ('sleep 0.123456789013', '0.123456789013')):
    block_match = re.search(
        r'"command": "%s",(.*?)(?=\n      "command":|\n    }\n  \]|\Z)' % re.escape(command),
        raw, re.S)
    if not block_match:
        raise SystemExit('JSON command block missing: %r' % (command,))
    block = block_match.group(1)
    if not re.search(r'^\s*"value": %s,' % re.escape(value), block, re.M):
        raise SystemExit('JSON measurement notation differs for %r' % (command,))
    if '"value": "%s"' % value not in block:
        raise SystemExit('JSON parameter string differs for %r' % (command,))
rows = list(csv.reader((root / 'e.csv').open(newline='')))
expected_rows = [
    ['sleep 0.123456789012', 's', '0.123456789012', '', '0.123456789012',
     '0.123456789012', '0.123456789012', 'B', '0', '', '0', '0', '0',
     '0.123456789012'],
    ['sleep 0.123456789013', 's', '0.123456789013', '', '0.123456789013',
     '0.123456789013', '0.123456789013', 'B', '0', '', '0', '0', '0',
     '0.123456789013'],
]
if rows[1:] != expected_rows:
    raise SystemExit('12-decimal CSV rows differ: %r' % (rows[1:],))
expected_md = '| Command | Mean Wall Time [ms] | Change | Factor |\n|:---|---:|---:|:---|\n| `sleep 0.123456789012` | 123.5 |  |  |\n| `sleep 0.123456789013` | 123.5 | 0.0% |  |\n'
expected_adoc = '[cols="<,>,>,<"]\n|===\n| Command\n| Mean Wall Time [ms]\n| Change\n| Factor\n\n| `sleep 0.123456789012`\n| 123.5\n|\n|\n\n| `sleep 0.123456789013`\n| 123.5\n| 0.0%\n|\n|===\n'
expected_org = '| Command  |  Mean Wall Time [ms] |  Change |  Factor |\n|--+--+--+--|\n| =sleep 0.123456789012=  |  123.5 |   |   |\n| =sleep 0.123456789013=  |  123.5 |  0.0% |   |\n'
for name, expected in (('e.md', expected_md), ('e.adoc', expected_adoc),
                       ('e.org', expected_org)):
    actual = (root / name).read_text()
    if actual != expected:
        raise SystemExit('12-decimal %s notation differs' % name)
PY
then
    pass "12-decimal parameter scan preserves notation across all five formats"
else
    fail "12-decimal parameter scan preserves notation across all five formats (exit $tiny_desc_rc)"
fi

# Real bounded automatic selection and counter collection on every recorded run.
autodir="$tmpdir/auto-real"
mkdir -p "$autodir"
autochild="$autodir/autochild.sh"
cat > "$autochild" <<'SH'
#!/bin/sh
printf '%s\n' "${HYPERFINE_ITERATION:-none}" >> "$AUTO_LOG"
SH
chmod +x "$autochild"
: > "$autodir/max.log"
AUTO_LOG="$autodir/max.log" "$BIN" -M 2 "$autochild" >/dev/null 2>&1
auto_max_rc=$?
: > "$autodir/min.log"
AUTO_LOG="$autodir/min.log" "$BIN" -m 3 --min-benchmarking-time 0 "$autochild" >/dev/null 2>&1
auto_min_rc=$?
max_lines=$(tr '\n' ',' < "$autodir/max.log")
min_lines=$(tr '\n' ',' < "$autodir/min.log")
if [ "$auto_max_rc" -eq 0 ] && [ "$auto_min_rc" -eq 0 ] && \
   [ "$max_lines" = "0,1," ] && [ "$min_lines" = "0,1,2," ]; then
    pass "real bounded automatic selection records -M 2 and -m 3 runs"
else
    fail "real bounded automatic selection records -M 2 and -m 3 runs (rc=$auto_max_rc/$auto_min_rc lines=[$max_lines]/[$min_lines])"
fi

"$BIN" -M 2 --export-json "$autodir/counters.json" true >/dev/null 2>&1
auto_counter_rc=$?
if [ "$auto_counter_rc" -eq 0 ] && python3 - "$autodir/counters.json" <<'PY'
import json
import sys
doc = json.load(open(sys.argv[1]))
measurements = doc['results'][0]['measurements']
if len(measurements) != 2:
    raise SystemExit('expected 2 measurements, got %d' % len(measurements))
names = ['cpu_cycles', 'instructions', 'cache_references', 'cache_misses', 'branch_misses']
present = [name for name in names if name in measurements[0]]
if present and len(present) != len(names):
    raise SystemExit('partial counter presence on initial run: %r' % present)
for measurement in measurements:
    for name in present:
        if name not in measurement:
            raise SystemExit('counter %s missing from an auto-selected run' % name)
PY
then
    pass "auto-selected direct runs collect counters on every measurement when available"
elif [ "$auto_counter_rc" -eq 1 ] && \
     printf '%s\n' "$("$BIN" --metrics cpu_cycles --runs 1 'true' 2>&1 >/dev/null)" | \
     grep -Fq "Check platform support and hardware-counter permissions."; then
    printf 'skip: hardware counters unavailable during collection; auto-selected counter test skipped\n'
else
    fail "auto-selected direct runs collect counters on every measurement when available (exit $auto_counter_rc)"
fi


# Increment 5: --style parsing, colors, compact pty layout, and warnings.
style_values="auto basic full nocolor color none"
for style_value in $style_values; do
    "$BIN" -r 1 --style "$style_value" true >/dev/null 2>&1
    check_eq "--style $style_value exits 0" 0 "$?"
    "$BIN" -r 1 "--style=$style_value" true >/dev/null 2>&1
    check_eq "--style=$style_value exits 0" 0 "$?"
done

esc=$(printf '\033')
full_out=$("$BIN" -r 1 --style full true 2>/dev/null)
color_out=$("$BIN" -r 1 --style color true 2>/dev/null)
basic_out=$("$BIN" -r 1 --style basic true 2>/dev/null)
nocolor_out=$("$BIN" -r 1 --style nocolor true 2>/dev/null)
auto_out=$("$BIN" -r 1 --style auto true 2>/dev/null)
none_out=$("$BIN" -r 1 --style none true 2>/dev/null)
if printf '%s' "$full_out" | grep -Fq "${esc}[32m" && \
   printf '%s' "$color_out" | grep -Fq "${esc}[32m" && \
   printf '%s' "$full_out" | grep -Fq "${esc}[1mBenchmark 1${esc}[0m" && \
   ! printf '%s' "$basic_out" | grep -Fq "${esc}[" && \
   ! printf '%s' "$nocolor_out" | grep -Fq "${esc}[" && \
   ! printf '%s' "$auto_out" | grep -Fq "${esc}[" && \
   printf '%s\n' "$basic_out" | grep -Fq 'Benchmark 1: true (1 run)' && \
   [ -z "$none_out" ]; then
    pass "--style full/color emit ANSI and basic/nocolor/auto/none suppress it on non-TTY"
else
    fail "--style full/color emit ANSI and basic/nocolor/auto/none suppress it on non-TTY"
fi

none_md_out=$("$BIN" -r 1 --style none --export-markdown - true 2>"$tmpdir/none-md.err")
none_md_rc=$?
if [ "$none_md_rc" -eq 0 ] && [ ! -s "$tmpdir/none-md.err" ] && \
   printf '%s\n' "$none_md_out" | grep -Fq '| Command | Mean Wall Time [' && \
   ! printf '%s\n' "$none_md_out" | grep -Fq 'Benchmark '; then
    pass "--style none suppresses report and keeps stdout export block"
else
    fail "--style none suppresses report and keeps stdout export block (exit $none_md_rc)"
fi

none_ignore_out=$("$BIN" -r 1 --style none -i false 2>"$tmpdir/none-ignore.err")
none_ignore_rc=$?
if [ "$none_ignore_rc" -eq 0 ] && [ -z "$none_ignore_out" ] && \
   [ "$(sed -n '1p' "$tmpdir/none-ignore.err")" = " " ] && \
   [ "$(sed -n '2p' "$tmpdir/none-ignore.err")" = "  Warning: Ignoring non-zero exit code." ]; then
    pass "--style none keeps warnings on stderr and stdout empty"
else
    fail "--style none keeps warnings on stderr and stdout empty (exit $none_ignore_rc)"
fi

style_missing_err=$("$BIN" --style 2>&1 >/dev/null)
style_missing_rc=$?
style_empty_err=$("$BIN" --style= true 2>&1 >/dev/null)
style_empty_rc=$?
style_invalid_err=$("$BIN" --style foo true 2>&1 >/dev/null)
style_invalid_rc=$?
if [ "$style_missing_rc" -eq 2 ] && \
   printf '%s\n' "$style_missing_err" | grep -Fq "error: a value is required for '--style <TYPE>' but none was supplied" && \
   printf '%s\n' "$style_missing_err" | grep -Fq '  [possible values: auto, basic, full, nocolor, color, none]' && \
   ! printf '%s\n' "$style_missing_err" | grep -Fq 'Usage:' && \
   [ "$style_empty_rc" -eq 2 ] && \
   printf '%s\n' "$style_empty_err" | grep -Fq "error: a value is required for '--style <TYPE>' but none was supplied" && \
   [ "$style_invalid_rc" -eq 2 ] && \
   printf '%s\n' "$style_invalid_err" | grep -Fq "error: invalid value 'foo' for '--style <TYPE>'" && \
   printf '%s\n' "$style_invalid_err" | grep -Fq '  [possible values: auto, basic, full, nocolor, color, none]' && \
   ! printf '%s\n' "$style_invalid_err" | grep -Fq 'Usage:'; then
    pass "--style missing, empty, and invalid diagnostics match reference"
else
    fail "--style missing, empty, and invalid diagnostics match reference (rc=$style_missing_rc/$style_empty_rc/$style_invalid_rc)"
fi

style_rep_err=$("$BIN" --style none --style basic true 2>&1 >/dev/null)
style_rep_rc=$?
style_show_style_err=$("$BIN" --show-output --style none true 2>&1 >/dev/null)
style_show_style_rc=$?
style_style_show_err=$("$BIN" --style none --show-output true 2>&1 >/dev/null)
style_style_show_rc=$?
if [ "$style_rep_rc" -eq 2 ] && \
   printf '%s\n' "$style_rep_err" | grep -Fq "error: the argument '--style <TYPE>' cannot be used multiple times" && \
   printf '%s\n' "$style_rep_err" | grep -Fq 'Usage: hyperfart [OPTIONS] <command>...' && \
   [ "$style_show_style_rc" -eq 2 ] && \
   printf '%s\n' "$style_show_style_err" | grep -Fq "the argument '--show-output' cannot be used with '--style <TYPE>'" && \
   printf '%s\n' "$style_show_style_err" | grep -Fq 'Usage: hyperfart --show-output <command>...' && \
   [ "$style_style_show_rc" -eq 2 ] && \
   printf '%s\n' "$style_style_show_err" | grep -Fq "the argument '--style <TYPE>' cannot be used with '--show-output'" && \
   printf '%s\n' "$style_style_show_err" | grep -Fq 'Usage: hyperfart --style <TYPE> <command>...'; then
    pass "--style repeated and --show-output conflicts match reference"
else
    fail "--style repeated and --show-output conflicts match reference (rc=$style_rep_rc/$style_show_style_rc/$style_style_show_rc)"
fi
"$BIN" --output inherit --style none -r 1 true >/dev/null 2>&1
check_eq "--output inherit with --style accepted" 0 "$?"

full_ignore_err=$("$BIN" -r 1 --style full -i false 2>&1 >/dev/null)
basic_ignore_err=$("$BIN" -r 1 --style basic -i false 2>&1 >/dev/null)
if printf '%s' "$full_ignore_err" | grep -Fq "${esc}[33mWarning${esc}[0m" && \
   ! printf '%s' "$basic_ignore_err" | grep -Fq "${esc}[" && \
   printf '%s\n' "$basic_ignore_err" | grep -Fq '  Warning: Ignoring non-zero exit code.'; then
    pass "warning color follows effective style"
else
    fail "warning color follows effective style"
fi

if python3 - "$BIN" <<'PY'
import os
import subprocess
import sys

binary = sys.argv[1]
base_env = dict(os.environ)
for key in ('CLICOLOR', 'CLICOLOR_FORCE', 'NO_COLOR'):
    base_env.pop(key, None)
RED = b'\x1b[31mError:\x1b[0m '
PLAIN = b'Error: '
cases = [
    ('full validation prefix',
     ['--style', 'full', '--metrics', 'bogus', 'true'], {}, 1, RED + b"Unknown metric 'bogus'."),
    ('color validation prefix',
     ['--style', 'color', '--metrics', 'bogus', 'true'], {}, 1, RED + b"Unknown metric 'bogus'."),
    ('basic validation prefix',
     ['--style', 'basic', '--metrics', 'bogus', 'true'], {}, 1, PLAIN + b"Unknown metric 'bogus'."),
    ('nocolor validation prefix',
     ['--style', 'nocolor', '--metrics', 'bogus', 'true'], {}, 1, PLAIN + b"Unknown metric 'bogus'."),
    ('none validation plain pipe',
     ['--style', 'none', '--metrics', 'bogus', 'true'], {}, 1, PLAIN + b"Unknown metric 'bogus'."),
    ('none validation forced color',
     ['--style', 'none', '--metrics', 'bogus', 'true'],
     {'CLICOLOR_FORCE': '1'}, 1, RED + b"Unknown metric 'bogus'."),
    ('auto validation plain pipe',
     ['--metrics', 'bogus', 'true'], {}, 1, PLAIN + b"Unknown metric 'bogus'."),
    ('full pre-style runs range plain',
     ['--style', 'full', '--min-runs', '5', '--max-runs', '2', 'true'], {},
     1, PLAIN + b'Conflicting requirements for the number of runs'),
    ('full pre-style output policy plain',
     ['--style', 'full', '--output', 'foo', 'true'], {},
     1, PLAIN + b"Unknown output policy 'foo'."),
    ('full runtime failure prefix',
     ['--style', 'full', '-r', '1', 'false'], {},
     1, RED + b"Command 'false' terminated"),
    ('basic runtime failure prefix',
     ['--style', 'basic', '-r', '1', 'false'], {},
     1, PLAIN + b"Command 'false' terminated"),
]
for label, args, extra, expected_rc, expected_prefix in cases:
    env = dict(base_env)
    env.update(extra)
    result = subprocess.run([binary] + args, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if result.returncode != expected_rc or result.stdout != b'' or not result.stderr.startswith(expected_prefix):
        raise SystemExit('%s: rc=%d stdout=%r stderr=%r' % (
            label, result.returncode, result.stdout[:80], result.stderr[:120]))
PY
then
    pass "diagnostic Error prefix color follows the reference style points"
else
    fail "diagnostic Error prefix color follows the reference style points"
fi

fast_expected=$(printf " \n  Warning: Command took less than 5 ms to complete. Note that the wall-clock measurements might be inaccurate because hyperfine can not calibrate the shell startup time much more precise than this limit. You can try to use the \`-N\`/\`--shell=none\` option to disable the shell completely.")
fast_bound=10
fast_attempts=0
fast_passed=0
fast_failed=0
fast_last_rc=0
fast_last_err=""
while [ "$fast_attempts" -lt "$fast_bound" ]; do
    fast_attempts=$((fast_attempts + 1))
    fast_err=$("$BIN" -S -r 1 -w 0 true 2>&1 >/dev/null)
    fast_rc=$?
    fast_last_rc=$fast_rc
    fast_last_err=$fast_err
    if [ "$fast_rc" -ne 0 ]; then
        fail "fast shell warning matches reference and has no low-run warning (attempt $fast_attempts/$fast_bound, exit $fast_rc, stderr=[$fast_err])"
        fast_failed=1
        break
    fi
    if [ "$fast_err" = "$fast_expected" ] && \
       ! printf '%s\n' "$fast_err" | grep -Fq 'warning: only'; then
        fast_passed=1
        break
    fi
    if [ -n "$fast_err" ]; then
        fail "fast shell warning matches reference and has no low-run warning (attempt $fast_attempts/$fast_bound, unexpected stderr, expected=[$fast_expected], got=[$fast_err])"
        fast_failed=1
        break
    fi
done
if [ "$fast_passed" -eq 1 ]; then
    pass "fast shell warning matches reference and has no low-run warning (attempts=$fast_attempts)"
elif [ "$fast_failed" -eq 0 ]; then
    fail "fast shell warning matches reference and has no low-run warning (attempts=$fast_attempts/$fast_bound exhausted, exit $fast_last_rc, stderr=[$fast_last_err])"
fi

outlier_dir="$tmpdir/outlier"
mkdir -p "$outlier_dir"
rm -f "$outlier_dir/outlier-state"
outlier_err=$( (cd "$outlier_dir" && "$BIN_ABS" -r 6 "sh -c 'if [ ! -f outlier-state ]; then touch outlier-state; sleep 1.0; else sleep 0.01; fi'" >/dev/null) 2>&1 )
outlier_rc=$?
if [ "$outlier_rc" -eq 0 ] && \
   printf '%s\n' "$outlier_err" | grep -Fq '  Warning: The first benchmarking run for this command was significantly slower than the rest (' && \
   printf '%s\n' "$outlier_err" | grep -Fq "You should consider using the '--warmup' option"; then
    pass "initial-run outlier warning uses reference message and default hints"
else
    fail "initial-run outlier warning uses reference message and default hints (exit $outlier_rc)"
fi
rm -f "$outlier_dir/outlier-state"
outlier_prepare_err=$( (cd "$outlier_dir" && "$BIN_ABS" -r 6 --prepare true "sh -c 'if [ ! -f outlier-state ]; then touch outlier-state; sleep 1.0; else sleep 0.01; fi'" >/dev/null) 2>&1 )
outlier_prepare_rc=$?
if [ "$outlier_prepare_rc" -eq 0 ] && \
   printf '%s\n' "$outlier_prepare_err" | grep -Fq "You are already using the '--prepare' option which can be used"; then
    pass "initial-run outlier warning selects prepare hint"
else
    fail "initial-run outlier warning selects prepare hint (exit $outlier_prepare_rc)"
fi

if python3 - "$BIN_ABS" <<'PY'
import fcntl
import os
import pty
import select
import struct
import subprocess
import sys
import termios
import time

binary = sys.argv[1]

def run_pty(args, width):
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ,
                struct.pack('HHHH', 24, width, 0, 0))
    env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'),
           'HOME': os.environ.get('HOME', '/tmp'),
           'TERM': 'xterm-256color', 'LANG': 'C', 'LC_ALL': 'C'}
    proc = subprocess.Popen([binary] + args, stdin=subprocess.DEVNULL,
                            stdout=slave, stderr=subprocess.PIPE,
                            env=env, start_new_session=True)
    os.close(slave)
    out = bytearray()
    err = bytearray()
    closed = set()
    err_fd = proc.stderr.fileno()
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        watched = [fd for fd in (master, err_fd) if fd not in closed]
        if not watched:
            break
        ready, _, _ = select.select(watched, [], [], 0.05)
        for fd in ready:
            try:
                data = os.read(fd, 4096)
            except OSError:
                data = b''
            if not data:
                closed.add(fd)
                continue
            if fd == master:
                out.extend(data)
            else:
                err.extend(data)
        if proc.poll() is not None and all(
                not select.select([fd], [], [], 0)[0]
                for fd in (master, err_fd) if fd not in closed):
            break
    if proc.poll() is None:
        proc.kill()
    proc.wait()
    return (proc.returncode,
            bytes(out).replace(b'\r\n', b'\n'),
            bytes(err).replace(b'\r\n', b'\n'))

def check(name, condition, detail=''):
    if not condition:
        raise SystemExit('%s failed %s' % (name, detail))

rc, out, err = run_pty(['-r', '2', '--style', 'auto', 'true'], 60)
check('narrow auto', rc == 0 and b'\x1b[' in out and
      b'Wall Time [' in out and b'Memory [' in out and err == b'', (rc, out, err))
rc, out, err = run_pty(['-r', '2', '--style', 'auto', 'true'], 120)
check('wide auto', rc == 0 and b'\x1b[' in out and
      b'Wall Time [' not in out and b'mean' in out, (rc, out))
rc, out, err = run_pty(['-r', '2', '--style', 'basic', 'true'], 60)
check('narrow basic', rc == 0 and b'\x1b[' not in out and
      b'Wall Time [' in out, (rc, out))
rc, out, err = run_pty(['-r', '2', '--style', 'basic', 'true'], 120)
check('wide basic', rc == 0 and b'\x1b[' not in out and
      b'Wall Time [' not in out, (rc, out))
rc, out, err = run_pty(['-r', '1', '--style', 'full', 'true'], 60)
check('narrow full', rc == 0 and b'\x1b[' in out, (rc, out))
rc, out, err = run_pty(['-r', '1', '--style', 'color', 'true'], 120)
check('wide color', rc == 0 and b'\x1b[' in out, (rc, out))
rc, out, err = run_pty(['-r', '1', '--style', 'nocolor', 'true'], 60)
check('narrow nocolor', rc == 0 and b'\x1b[' not in out, (rc, out))
rc, out, err = run_pty(['-r', '1', '--style', 'none', 'true'], 60)
check('narrow none', rc == 0 and out == b'', (rc, out))
rc, out, err = run_pty(['-r', '1', '--style', 'auto', '--output', 'inherit', 'true'], 60)
check('inherit auto', rc == 0 and b'\x1b[' not in out and
      b'Wall Time [' in out, (rc, out))
print('pty style layouts ok')
PY
then
    pass "pty compact and wide layouts and style color selection"
else
    fail "pty compact and wide layouts and style color selection"
fi

# Increment 8: deterministic PTY progress rendering, phases, widths, and cleanup.
if python3 - "$BIN_ABS" <<'PY'
import fcntl
import os
import pty
import select
import struct
import subprocess
import sys
import termios
import time
from pathlib import Path

sys.dont_write_bytecode = True
binary = sys.argv[1]
root = Path(binary).resolve().parent.parent
test_dir = root / 'test'
if not (test_dir / 'differential_hyperfine.py').is_file():
    test_dir = Path.cwd() / 'test'
sys.path.insert(0, str(test_dir))
import differential_hyperfine as dh

ESC = '\x1b'


def check(name, condition, detail=''):
    if not condition:
        raise SystemExit('%s failed %s' % (name, detail))


def run_case(args, width=80, stderr_tty=True, stdout_tty=False, term='xterm-256color',
             extra_env=None, timeout=25.0, resize_width=None,
             resize_trigger=None):
    master_fds = []
    slaves = {}
    resize_fd = None
    if stdout_tty:
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack('HHHH', 24, width, 0, 0))
        master_fds.append((master, 'stdout'))
        slaves['stdout'] = slave
    if stderr_tty:
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack('HHHH', 24, width, 0, 0))
        master_fds.append((master, 'stderr'))
        slaves['stderr'] = slave
        if resize_width is not None:
            resize_fd = slave
    env = {
        'PATH': os.environ.get('PATH', '/usr/bin:/bin'),
        'HOME': os.environ.get('HOME', '/tmp'),
        'TMPDIR': '/tmp',
        'TERM': term,
        'LANG': 'C',
        'LC_ALL': 'C',
        'TZ': 'UTC',
    }
    for key, value in (extra_env or {}).items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    proc = subprocess.Popen(
        [binary] + args, stdin=subprocess.DEVNULL,
        stdout=slaves.get('stdout') if stdout_tty else subprocess.PIPE,
        stderr=slaves.get('stderr') if stderr_tty else subprocess.PIPE,
        env=env, start_new_session=True)
    for name, slave in slaves.items():
        if name == 'stderr' and resize_fd is not None:
            continue
        os.close(slave)
    read_fds = dict(master_fds)
    if not stdout_tty:
        read_fds[proc.stdout.fileno()] = 'stdout'
    if not stderr_tty:
        read_fds[proc.stderr.fileno()] = 'stderr'
    buffers = {'stdout': bytearray(), 'stderr': bytearray()}
    closed = set()
    resized = False
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        watched = [fd for fd in read_fds if fd not in closed]
        if not watched:
            break
        ready, _, _ = select.select(watched, [], [], 0.05)
        for fd in ready:
            try:
                data = os.read(fd, 4096)
            except OSError:
                data = b''
            if not data:
                closed.add(fd)
                continue
            buffers[read_fds[fd]].extend(data)
            if (resize_fd is not None and not resized and
                    read_fds[fd] == 'stderr' and
                    resize_trigger is not None and
                    resize_trigger in buffers['stderr']):
                fcntl.ioctl(resize_fd, termios.TIOCSWINSZ,
                            struct.pack('HHHH', 24, resize_width, 0, 0))
                resized = True
        if proc.poll() is not None and all(
                not select.select([fd], [], [], 0)[0]
                for fd in read_fds if fd not in closed):
            break
    if proc.poll() is None:
        proc.kill()
    proc.wait()
    for master, _name in master_fds:
        os.close(master)
    if resize_fd is not None:
        os.close(resize_fd)
    for stream in (proc.stdout, proc.stderr):
        if stream is not None:
            stream.close()
    return (proc.returncode, bytes(buffers['stdout']), bytes(buffers['stderr']))


def norm_progress(raw, width):
    text = raw.decode('utf-8', 'replace').replace('\r\n', '\n')
    normalized, issues = dh.normalize_progress_stream(text, width)
    check('progress normalization validation', not issues, issues)
    second, issues2 = dh.normalize_progress_stream(normalized, width)
    check('progress normalization idempotence', second == normalized and not issues2,
          (normalized, second, issues2))
    return normalized


def bar(cells, filled):
    return '█' * filled + '░' * (cells - filled)


def header(number, name, color):
    if color:
        return (ESC + '[1mBenchmark %d' % number + ESC + '[0m: ' +
                ESC + '[1;37m' + name + ESC + '[0m')
    return 'Benchmark %d: %s' % (number, name)


def field_initial():
    return 'Initial run: <elapsed>'.ljust(30)


def field_estimate(color):
    if color:
        content = 'Current estimate: ' + ESC + '[32m<est> ms' + ESC + '[0m'
    else:
        content = 'Current estimate: <est> ms'
    return content + ' ' * 4


def pline(field, cells, filled):
    return ' S ' + field + ' ' + bar(cells, filled) + ' ETA <eta~~~> '


def pframe(head, line):
    return (head + '\n' + line) if head else line


def frame_rows(head, line, width):
    effective = 80 if width <= 0 else width

    def rows(text):
        if text == '':
            return 1
        w = dh.progress_display_width(text)
        return (w + effective - 1) // effective if w > 0 else 0

    return rows(head) + rows(line)


def clear(rows):
    return dh.progress_clear_sequence(rows)


def expected_simple(width, color):
    cells = max(0, (80 if width <= 0 else width) - 48)
    head = header(1, 'sleep 0.25', color)
    initial = pframe(head, pline(field_initial(), cells, 0))
    estimate0 = pframe(head, pline(field_estimate(color), cells, 0))
    half = cells // 2
    estimate_half = pframe(head, pline(field_estimate(color), cells, half))
    frames = [initial, estimate0]
    if estimate_half != estimate0:
        frames.append(estimate_half)
    rows = frame_rows(head, pline(field_initial(), cells, 0), width)
    output = frames[0]
    for frame in frames[1:]:
        output += clear(rows) + frame
    output += clear(rows)
    return output


def expect_normalized(name, raw, width, expected):
    normalized = norm_progress(raw, width)
    check(name, normalized == expected, (normalized, expected))


# Full and nocolor progress on an 80-column stderr TTY with stdout pipe.
rc, out, err = run_case(['--style', 'full', '-r', '2', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=False)
check('full stderr progress exit', rc == 0, rc)
full_expected = expected_simple(80, True)
expect_normalized('full stderr progress normalized', err, 80, full_expected)
check('full stderr progress ANSI',
      ESC + '[1mBenchmark 1' in full_expected and ESC + '[1;37msleep 0.25' in full_expected
      and ESC + '[32m' in full_expected)
check('full stderr progress leaves no raw trailing residue',
      not err.decode('utf-8', 'replace').endswith('ETA 00:00:00 '))

rc, out, err = run_case(['--style', 'nocolor', '-r', '2', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=False)
check('nocolor stderr progress exit', rc == 0, rc)
nocolor_expected = expected_simple(80, False)
expect_normalized('nocolor stderr progress normalized', err, 80, nocolor_expected)
check('nocolor stderr progress has no color ANSI',
      not any(code in nocolor_expected for code in
              (ESC + '[32m', ESC + '[1m', ESC + '[1;37m', ESC + '[0m')))

# Hidden progress for basic/color/none, stderr pipe, and auto with stdout pipe.
for style in ('basic', 'color', 'none'):
    rc, out, err = run_case(['--style', style, '-r', '1', '-w', '0', 'sleep 0.05'],
                            width=80, stderr_tty=True, stdout_tty=False)
    check('hidden progress style ' + style, rc == 0 and err == b'', (rc, err))
rc, out, err = run_case(['--style', 'full', '-r', '1', '-w', '0', 'sleep 0.05'],
                        width=80, stderr_tty=False, stdout_tty=False)
check('hidden progress stderr pipe', rc == 0 and err == b'', (rc, err))
rc, out, err = run_case(['-r', '2', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=False)
check('auto stdout pipe stderr tty hidden', rc == 0 and err == b'', (rc, err))

# Auto and default style with both streams on TTYs.
rc, out, err = run_case(['-r', '2', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=True)
check('default both tty exit', rc == 0, rc)
check('default both tty stdout color', ESC.encode() + b'[' in out, out[:200])
expect_normalized('default both tty progress', err, 80, full_expected)
rc, out, err = run_case(['--style', 'auto', '-r', '2', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=True)
check('auto both tty exit', rc == 0, rc)
expect_normalized('auto both tty progress', err, 80, full_expected)
plain_expected = expected_simple(80, False)
rc, out, err = run_case(['-r', '2', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=True, term='dumb')
check('TERM dumb both tty exit', rc == 0, rc)
expect_normalized('TERM dumb both tty progress', err, 80, plain_expected)
rc, out, err = run_case(['-r', '2', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=True,
                        extra_env={'NO_COLOR': '1'})
check('NO_COLOR both tty exit', rc == 0, rc)
expect_normalized('NO_COLOR both tty progress', err, 80, plain_expected)

# Terminal widths, bar sizes, wrapping row counts, and clear sequences.
for width in (60, 80, 48, 47, 20):
    rc, out, err = run_case(['--style', 'full', '-r', '2', '-w', '0', 'sleep 0.25'],
                            width=width, stderr_tty=True, stdout_tty=False)
    check('width %d exit' % width, rc == 0, rc)
    expected = expected_simple(width, True)
    expect_normalized('width %d progress normalized' % width, err, width, expected)
    cells = max(0, width - 48)
    if cells == 0:
        check('width %d has no bar glyphs' % width,
              '█' not in expected and '░' not in expected, expected)
    else:
        check('width %d bar cells' % width,
              expected.count('░') >= cells and expected.count('█') >= cells // 2,
              (cells, expected.count('█'), expected.count('░')))
    if width == 47:
        check('width 47 clear sequence', clear(3) in expected, clear(3))
    if width == 20:
        check('width 20 clear sequence', clear(5) in expected, clear(5))

# Mid-run terminal resize: 80 columns to 40 after the wide initial frame.
rc, out, err = run_case(['--style', 'nocolor', '-r', '1', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=False,
                        resize_width=40, resize_trigger=b'Initial run:')
check('resize progress exit', rc == 0, rc)
resize_text = err.decode('utf-8', 'replace').replace('\r\n', '\n')
resize_norm, resize_issues = dh.normalize_progress_stream(
    resize_text, 80, widths=(80, 40))
check('resize progress normalization validation', not resize_issues,
      resize_issues)
resize_second, resize_issues2 = dh.normalize_progress_stream(
    resize_norm, 80, widths=(80, 40))
check('resize progress normalization idempotence',
      resize_second == resize_norm and not resize_issues2,
      (resize_norm, resize_second, resize_issues2))
resize_head = header(1, 'sleep 0.25', False)
resize_expected = (
    pframe(resize_head, pline(field_initial(), 32, 0)) + clear(2) +
    pframe(resize_head, pline(field_initial(), 0, 0)) + clear(3) +
    pframe(resize_head, pline(field_estimate(False), 0, 0)) + clear(3))
check('resize progress frames and clear widths', resize_norm == resize_expected,
      (resize_norm, resize_expected))

# Shell calibration message and clear before the benchmark bar.
rc, out, err = run_case(['--style', 'full', '-S', '-r', '2', '-w', '0', 'sleep 0.25'],
                        width=80, stderr_tty=True, stdout_tty=False, timeout=25.0)
check('shell progress exit', rc == 0, rc)
calibration_line = pline('Measuring shell spawning time'.ljust(30), 32, 0)
shell_expected = calibration_line + clear(1) + full_expected
expect_normalized('shell progress normalized', err, 80, shell_expected)

# Warmup and prepare phase messages.
rc, out, err = run_case(
    ['--style', 'full', '--prepare', 'sleep 0.25', '--conclude', 'sleep 0.25',
     '-w', '2', '-r', '2', 'sleep 0.25'],
    width=80, stderr_tty=True, stdout_tty=False, timeout=30.0)
check('warmup prepare progress exit', rc == 0, rc)
head = header(1, 'sleep 0.25', True)
warm0 = pframe(head, pline('Performing warmup runs'.ljust(30), 32, 0))
warm16 = pframe(head, pline('Performing warmup runs'.ljust(30), 32, 16))
prep0 = pframe(head, pline('Running preparation command'.ljust(30), 32, 0))
initial = pframe(head, pline(field_initial(), 32, 0))
estimate0 = pframe(head, pline(field_estimate(True), 32, 0))
estimate16 = pframe(head, pline(field_estimate(True), 32, 16))
warm_frames = [warm0, warm16, prep0, initial, estimate0, estimate16]
warm_expected = warm_frames[0]
for frame in warm_frames[1:]:
    warm_expected += clear(2) + frame
warm_expected += clear(2)
expect_normalized('warmup prepare progress normalized', err, 80, warm_expected)

# Two-command headers and per-command clear.
rc, out, err = run_case(
    ['--style', 'full', '-r', '1', '-w', '0', 'sleep 0.25', 'sleep 0.3'],
    width=80, stderr_tty=True, stdout_tty=False, timeout=25.0)
check('two-command progress exit', rc == 0, rc)
head1 = header(1, 'sleep 0.25', True)
head2 = header(2, 'sleep 0.3', True)
two_frames = [
    pframe(head1, pline(field_initial(), 32, 0)),
    pframe(head1, pline(field_estimate(True), 32, 0)),
    pframe(head2, pline(field_initial(), 32, 0)),
    pframe(head2, pline(field_estimate(True), 32, 0)),
]
two_expected = two_frames[0]
for frame in two_frames[1:]:
    two_expected += clear(2) + frame
two_expected += clear(2)
expect_normalized('two-command progress normalized', err, 80, two_expected)

# Failure clears progress before the plain error line and exits 1.
rc, out, err = run_case(
    ['--style', 'nocolor', '-r', '2', '-w', '0', 'sh -c "sleep 0.25; exit 1"'],
    width=80, stderr_tty=True, stdout_tty=False)
check('failure progress exit', rc == 1 and out == b'', (rc, out))
fail_head = header(1, 'sh -c "sleep 0.25; exit 1"', False)
fail_initial = pframe(fail_head, pline(field_initial(), 32, 0))
fail_error = (
    "Error: Command 'sh -c \"sleep 0.25; exit 1\"' terminated with non-zero exit "
    "code 1 in the first benchmark run. Use the '-i'/'--ignore-failure' option if "
    "you want to ignore this. Alternatively, use the '--show-output' option to debug "
    "what went wrong.\n")
fail_expected = fail_initial + clear(2) + fail_error
expect_normalized('failure progress normalized', err, 80, fail_expected)
check('failure progress plain error',
      not any(code in fail_expected for code in
              (ESC + '[32m', ESC + '[1m', ESC + '[1;37m', ESC + '[0m')))
print('pty progress rendering ok')
PY
then
    pass "pty progress rendering, phases, widths, and visibility"
else
    fail "pty progress rendering, phases, widths, and visibility"
fi

# Increment 6: statistics parity for precomputed medians and absent metrics.
stats_dir="$tmpdir/increment6"
mkdir -p "$stats_dir"
"$BIN" --debug-mode --runs 3 --style basic 'sleep 0.001' \
    >"$stats_dir/debug-default.out" 2>"$stats_dir/debug-default.err"
stats_debug_default_rc=$?
"$BIN" --debug-mode --runs 3 --style basic 'sleep 0.001' 'sleep 0.002' \
    >"$stats_dir/debug-two.out" 2>"$stats_dir/debug-two.err"
stats_debug_two_rc=$?
"$BIN" --debug-mode --metrics all --runs 3 --style basic \
    --export-json "$stats_dir/all.json" --export-csv "$stats_dir/all.csv" \
    --export-markdown "$stats_dir/all.md" --export-asciidoc "$stats_dir/all.adoc" \
    --export-orgmode "$stats_dir/all.org" 'sleep 0.001' \
    >"$stats_dir/debug-all.out" 2>"$stats_dir/debug-all.err"
stats_debug_all_rc=$?
"$BIN" --debug-mode --shell 'sleep 0.3' --metrics all --runs 3 --style basic \
    'sleep 0.001' >"$stats_dir/debug-mock-shell-all.out" \
    2>"$stats_dir/debug-mock-shell-all.err"
stats_debug_mock_shell_rc=$?
"$BIN" -S --warmup 0 --runs 3 --style basic 'sleep 0.02' \
    >"$stats_dir/shell-default.out" 2>"$stats_dir/shell-default.err"
stats_shell_default_rc=$?
"$BIN" -S --warmup 0 --runs 3 --style basic --metrics all 'sleep 0.02' \
    >"$stats_dir/shell-all.out" 2>"$stats_dir/shell-all.err"
stats_shell_all_rc=$?
"$BIN" --runs 1 --warmup 0 --style none -i false \
    >"$stats_dir/warning.out" 2>"$stats_dir/warning.err"
stats_warning_rc=$?
if python3 - "$stats_dir" "$stats_debug_default_rc" "$stats_debug_two_rc" \
       "$stats_debug_all_rc" "$stats_debug_mock_shell_rc" \
       "$stats_shell_default_rc" "$stats_shell_all_rc" "$stats_warning_rc" <<'PY'
import csv
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
rcs = [int(value) for value in sys.argv[2:]]
if any(rcs):
    raise SystemExit('increment 6 statistics command failed: %r' % (rcs,))

base_labels = ['Wall Time', 'CPU time', 'User time', 'System time', 'Memory']
counter_labels = ['CPU cycles', 'Instructions', 'Cache references',
                  'Cache misses', 'Branch misses']


def read(name):
    return (root / name).read_text()


def nonempty_lines(text):
    return [line for line in text.splitlines() if line.strip()]


def table_rows(lines):
    labels = []
    for line in lines:
        if not line.startswith('  '):
            continue
        remainder = line[2:]
        for label in base_labels + counter_labels:
            if remainder == label or remainder.startswith(label + ' '):
                labels.append(label)
                break
    return labels


def check(condition, message):
    if not condition:
        raise SystemExit(message)


default_lines = nonempty_lines(read('debug-default.out'))
check(read('debug-default.err') == '', 'debug default report wrote stderr')
check(table_rows(default_lines) == ['Wall Time', 'Memory'],
      'debug default rows differ: %r' % (table_rows(default_lines),))
check('Outliers: Wall Time 0, Memory 0' in default_lines,
      'debug default outliers line differs: %r' % (default_lines,))
check([line for line in default_lines if line.startswith('95% CI ')] ==
      ['95% CI [ms]: 1.000000 .. 1.000000'],
      'debug default CI line differs: %r' % (default_lines,))

two_text = read('debug-two.out')
two_lines = nonempty_lines(two_text)
check(read('debug-two.err') == '', 'debug two-command report wrote stderr')
sections = two_text.split('Benchmark ')
check(len(sections) == 3, 'debug two-command section count differs')
first_lines = nonempty_lines(sections[1])
second_lines = nonempty_lines(sections[2])
check(not any(line.startswith('Effect size ') for line in first_lines),
      'first command unexpectedly has an effect line')
effect_lines = [line for line in second_lines if line.startswith('Effect size ')]
check(effect_lines == ["Effect size vs first (Cohen's d): N/A"],
      'debug two-command effect line differs: %r' % (effect_lines,))
ci_positions = [i for i, line in enumerate(second_lines) if line.startswith('95% CI ')]
effect_positions = [i for i, line in enumerate(second_lines) if line.startswith('Effect size ')]
check(len(ci_positions) == 1 and len(effect_positions) == 1 and
      effect_positions[0] == ci_positions[0] + 1,
      'debug two-command CI and effect ordering differs')
check(any('+100.0%' in line and '(2.0x slower)' in line for line in second_lines),
      'debug two-command comparison cells differ: %r' % (second_lines,))
check(any(line.startswith('Outliers: Wall Time 0, Memory 0') for line in second_lines),
      'debug two-command outliers line differs')

all_lines = nonempty_lines(read('debug-all.out'))
check(read('debug-all.err') == '', 'debug metrics all report wrote stderr')
check(table_rows(all_lines) == base_labels,
      'debug metrics all rows differ: %r' % (table_rows(all_lines),))
check('Outliers: Wall Time 0, CPU time 0, User time 0, System time 0, Memory 0'
      in all_lines, 'debug metrics all outliers line differs')
check(len([line for line in all_lines if line.startswith('95% CI ')]) == 1,
      'debug metrics all CI line count differs')
for label in counter_labels:
    check(not any(label in line for line in all_lines),
          'debug metrics all report contains absent counter %s' % label)

with (root / 'all.csv').open(newline='') as handle:
    csv_rows = list(csv.reader(handle))
header = csv_rows[0]
check(len(csv_rows) == 2, 'debug metrics all CSV row count differs')
expected_header = ['command']
for metric in ('time_wall_clock', 'time_cpu', 'time_user', 'time_system',
               'memory_peak_resident'):
    expected_header.extend([
        metric + '_unit', metric + '_mean', metric + '_stddev',
        metric + '_median', metric + '_min', metric + '_max'])
check(header == expected_header,
      'debug metrics all CSV header differs: %r' % (header,))
check(len(csv_rows[1]) == len(header), 'debug metrics all CSV row width differs')
check(all('cpu_cycles' not in column and 'instructions' not in column
          for column in header), 'debug metrics all CSV contains counters')

doc = json.loads(read('all.json'))
result = doc['results'][0]
measurements = result['measurements']
check(len(measurements) == 3, 'debug metrics all JSON measurement count differs')
expected_measurement_keys = [
    'time_wall_clock', 'time_cpu', 'time_user', 'time_system',
    'memory_peak_resident', 'exit_code']
for measurement in measurements:
    check(list(measurement) == expected_measurement_keys,
          'debug metrics all JSON measurement keys differ: %r' % (list(measurement),))
    check(measurement['time_wall_clock'] == {'value': 0.001, 'unit': 'second'},
          'debug metrics all JSON wall measurement differs')
check(list(result['summary']) == [
    'memory_peak_resident', 'time_cpu', 'time_system', 'time_user',
    'time_wall_clock'], 'debug metrics all JSON summary key order differs: %r' %
    (list(result['summary']),))
check(all(summary['count'] == 3 and summary['mean'] == 0.0 and
          summary['stddev'] == 0.0 and summary['median'] == 0.0 and
          summary['min'] == 0.0 and summary['max'] == 0.0
          for name, summary in result['summary'].items() if name != 'time_wall_clock'),
      'debug metrics all JSON absent metric summary differs')
check(result['summary']['time_wall_clock']['mean'] == 0.001,
      'debug metrics all JSON wall summary differs')
for name in ('cpu_cycles', 'instructions', 'cache_references', 'cache_misses',
             'branch_misses'):
    check(name not in read('all.json'), 'debug metrics all JSON contains %s' % name)

markdown = read('all.md').splitlines()
check(markdown[0] == '| Command | Mean Wall Time [ms] | Change | Factor |',
      'debug metrics all markdown header differs: %r' % (markdown[:1],))
check(len([line for line in markdown if line.startswith('| `')]) == 1,
      'debug metrics all markdown row count differs')
asciidoc = read('all.adoc')
orgmode = read('all.org')
for name, text in (('markdown', read('all.md')), ('asciidoc', asciidoc),
                   ('orgmode', orgmode)):
    check('Mean Wall Time [ms]' in text, '%s missing wall header' % name)
    for label in counter_labels:
        check(label not in text, '%s contains absent counter %s' % (name, label))

mock_shell_lines = nonempty_lines(read('debug-mock-shell-all.out'))
check(read('debug-mock-shell-all.err') == '',
      'debug mock shell metrics all report wrote stderr')
check(table_rows(mock_shell_lines) == base_labels,
      'debug mock shell metrics all rows differ')
check('Outliers: Wall Time 0, CPU time 0, User time 0, System time 0, Memory 0'
      in mock_shell_lines, 'debug mock shell metrics all outliers line differs')

shell_default_lines = nonempty_lines(read('shell-default.out'))
check('Error:' not in read('shell-default.err'), 'shell default report wrote error')
check(table_rows(shell_default_lines) == ['Wall Time', 'Memory'],
      'shell default rows differ: %r' % (table_rows(shell_default_lines),))
shell_default_outliers = [line for line in shell_default_lines
                          if line.startswith('Outliers: ')]
check(len(shell_default_outliers) == 1 and re.match(
    r'^Outliers: Wall Time [0-9]+, Memory [0-9]+$', shell_default_outliers[0]),
    'shell default outliers line differs: %r' % (shell_default_outliers,))
check(len([line for line in shell_default_lines if line.startswith('95% CI ')]) == 1,
      'shell default CI line count differs')

shell_all_lines = nonempty_lines(read('shell-all.out'))
check('Error:' not in read('shell-all.err'), 'shell metrics all report wrote error')
check(table_rows(shell_all_lines) == base_labels,
      'shell metrics all rows differ: %r' % (table_rows(shell_all_lines),))
shell_all_outliers = [line for line in shell_all_lines
                      if line.startswith('Outliers: ')]
check(len(shell_all_outliers) == 1 and re.match(
    r'^Outliers: Wall Time [0-9]+, CPU time [0-9]+, User time [0-9]+, '
    r'System time [0-9]+, Memory [0-9]+$', shell_all_outliers[0]),
    'shell metrics all outliers line differs: %r' % (shell_all_outliers,))
check(len([line for line in shell_all_lines if line.startswith('95% CI ')]) == 1,
      'shell metrics all CI line count differs')

check(read('warning.out') == '', 'ignored-failure warning wrote stdout')
check(read('warning.err') == " \n  Warning: Ignoring non-zero exit code.\n",
      'ignored-failure warning text differs: %r' % (read('warning.err'),))
PY
then
    pass "increment 6 debug, shell, absent-metric reports and exports keep statistics parity"
else
    fail "increment 6 debug, shell, absent-metric reports and exports keep statistics parity"
fi

if [ "$failures" -gt 0 ]; then
    printf 'FAILED: %s CLI integration check(s)\n' "$failures" >&2
    exit 1
fi
printf 'passed: CLI integration checks\n'
