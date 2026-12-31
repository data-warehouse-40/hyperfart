#!/usr/bin/env python3
"""Deterministic CLI integration checks for hyperfart-plot."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BINARY = ROOT / "bin" / "hyperfart-plot"
PLOT_ENV = {"PATH": "/nonexistent"}
TABLE_HEADER_RE = re.compile(r"^Command( +)Field( +)Value$")
TABLE_SEPARATOR_RE = re.compile(r"^(-+)  (-+)  (-+)$")
TABLE_COMMAND_RE = re.compile(r"^(\d+):(?: (.*))?$")
HIST_HEADER_RE = re.compile(r"^  Histogram for Command (\d+) \(bins=(\d+), samples=(\d+)\):$")
HIST_LABELED_HEADER_RE = re.compile(
    r"^  Histogram for Command (\d+): (.*) \(bins=(\d+), samples=(\d+)\):$"
)
HIST_BIN_RE = re.compile(r"^    bin (\d+) (\[[^\]]*[\)\]]) count=(-?\d+) \|(#*)$")
PROG_HEADER_RE = re.compile(r"^  Progression for Command (\d+):$")
PROG_META_RE = re.compile(r"^    samples=(\d+) moving_average_width=(none|\d+)$")
PROG_RANGE_RE = re.compile(r"^    min=([^ ]+) max=([^ ]+)$")
PROG_COLS_RE = re.compile(r"^ +index +sample(?: +moving_avg)? \|plot$")
PROG_ROW_RE = re.compile(r"^ +(\d+) +([^ ]+)(?: +([^ ]+))? \|([.*o]+)$")
WHISK_HEADER_RE = re.compile(r"^  Whisker for Command (\d+) \(samples=(\d+)\):$")
WHISK_LABELED_HEADER_RE = re.compile(r"^  Whisker for Command (\d+): (.*) \(samples=(\d+)\):$")
WHISK_FIRST_RE = re.compile(r"^    min=(\S+) q1=(\S+) median=(\S+)$")
WHISK_SECOND_RE = re.compile(r"^    q3=(\S+) max=(\S+)$")
WHISK_ENDS_RE = re.compile(r"^    lower_whisker=(\S+) upper_whisker=(\S+)$")
WHISK_IQR_RE = re.compile(r"^    iqr=(\S+)$")
WHISK_FLIERS_RE = re.compile(r"^    fliers=(\d+)(.*)$")
WHISK_PLOT_RE = re.compile(r"^    plot \[([.=<>|x-]{32})\]$")
COMPARISON_HEADER_RE = re.compile(r"^Comparison \(metric: (.*)\):$")
COMPARISON_COMMAND_RE = re.compile(r"^  Command (\d+): (.*)$")
COMPARISON_ROW_RE = re.compile(r"^    (.*)  (\S+) \|([#.]{40})$")
PERCENTILE_FIELDS = ("P_05", "P_25", "P_75", "P_95", "IQR")
SUMMARY_FIELD_ORDER = (
    "Count",
    "Mean",
    "StdDev",
    "Median",
    "Min",
    "Max",
    "Ci95Lower",
    "Ci95Upper",
    "Outliers",
)
WELCH_FIELD_ORDER = ("WelchT", "WelchDf", "WelchP", "CohensD")
ALL_TABLE_FIELDS = SUMMARY_FIELD_ORDER + PERCENTILE_FIELDS + WELCH_FIELD_ORDER
HUMAN_FIXED_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
HUMAN_SCI_RE = re.compile(r"^-?\d(?:\.\d+)?E[+-]\d{2,}$")
T_CRITICAL_95_DF1 = 12.7062
T_CRITICAL_95_TABLE = (
    12.7062,
    4.3027,
    3.1824,
    2.7764,
    2.5706,
    2.4469,
    2.3646,
    2.3060,
    2.2622,
    2.2281,
    2.2010,
    2.1788,
    2.1604,
    2.1448,
    2.1314,
    2.1199,
    2.1098,
    2.1009,
    2.0930,
    2.0860,
    2.0796,
    2.0739,
    2.0687,
    2.0639,
    2.0595,
    2.0555,
    2.0518,
    2.0484,
    2.0452,
    2.0423,
)
OUTLIER_THRESHOLD = 1.4826 * 10.0
DEFAULT_WHISKER_TERMINAL_NORMALIZED_SHA256 = (
    "6795cad419a0ae0d9a110a23e0af91cdf149c72b282b331f51b1939dc0c931b4"
)
DEFAULT_WHISKER_TERMINAL_SIZE = 5243
DEFAULT_WHISKER_TERMINAL_NORMALIZED_SIZE = 5243
TERMINAL_FLOAT_RE = re.compile(rb"-?\d\.\d{16}E[+-]\d{3}")
DEFAULT_WHISKER_SVG_SHA256 = "1ee961b58f22a6ebdcceab94ea36944c130de4aa8b3196d0d1c5a63556f302c4"
DEFAULT_WHISKER_SVG_SIZE = 9813
DEFAULT_WHISKER_HTML_SHA256 = "540aa1bfceb2c1be33ae0517aca8d2966a7e2f51239fb82c9981be6b865cc818"
DEFAULT_WHISKER_HTML_SIZE = 9923
SVG_FORBIDDEN = (
    "<script",
    "xlink",
    "<image",
    "@import",
    "url(",
    "font-family",
    "<foreignObject",
)


def resolve_binary(argument: str | None) -> Path:
    if argument is None:
        return DEFAULT_BINARY
    candidate = Path(argument)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / candidate).resolve()


def run_plot(binary: Path, args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        env=PLOT_ENV,
        cwd=cwd,
    )


def run_checked(
    binary: Path, args: list[str], cwd: Path | None = None, label=None
) -> subprocess.CompletedProcess:
    result = run_plot(binary, args, cwd=cwd)
    message = result.stderr if label is None else (label, result.stderr)
    assert result.returncode == 0, message
    return result


def run_ok(
    binary: Path, args: list[str], cwd: Path | None = None, label=None
) -> subprocess.CompletedProcess:
    result = run_checked(binary, args, cwd=cwd, label=label)
    message = result.stderr if label is None else (label, result.stderr)
    assert result.stderr == "", message
    return result


def plot_args(*items: str | Path) -> list[str]:
    return [str(item) for item in items]


def assert_same_stdout(
    binary: Path,
    args: list[str],
    first: subprocess.CompletedProcess,
    *,
    cwd: Path | None = None,
    label=None,
    message=None,
    runner=run_checked,
) -> subprocess.CompletedProcess:
    repeat = runner(binary, args, cwd=cwd, label=label)
    detail = message if message is not None else (label, repeat.stdout)
    assert repeat.stdout == first.stdout, detail
    return repeat


def assert_same_file_bytes(
    binary: Path,
    args: list[str],
    output_path: Path,
    reference_path: Path,
    *,
    cwd: Path | None = None,
    label=None,
    expected_stdout: str | None = None,
    runner=run_checked,
) -> subprocess.CompletedProcess:
    repeat = runner(binary, args, cwd=cwd, label=label)
    assert output_path.read_bytes() == reference_path.read_bytes(), (label, output_path)
    if expected_stdout is not None:
        assert repeat.stdout == expected_stdout, (label, repeat.stdout)
    return repeat


def write_json(path: Path, document: dict, indent: int | None = None) -> None:
    path.write_text(json.dumps(document, indent=indent), encoding="utf-8")


def check_pinned_bytes(data: bytes, size: int, digest: str, label: str) -> None:
    assert len(data) == size, (label, len(data))
    assert hashlib.sha256(data).hexdigest() == digest, label


def _markers(value):
    if isinstance(value, str):
        return (value,)
    return tuple(value or ())


def expect_usage_error(
    binary: Path,
    args: list[str],
    label,
    *,
    cwd: Path | None = None,
    stderr_prefix: str | None = None,
    stderr_contains=None,
    stderr_excludes=None,
    usage: str | None = "Usage:",
    target: Path | None = None,
    targets=(),
) -> subprocess.CompletedProcess:
    failed = run_plot(binary, args, cwd=cwd)
    assert failed.returncode == 2, (label, failed.returncode)
    assert failed.stdout == "", (label, failed.stdout)
    if stderr_prefix is not None:
        assert failed.stderr.startswith(stderr_prefix), (label, failed.stderr)
    for marker in _markers(stderr_contains):
        assert marker in failed.stderr, (label, failed.stderr)
    for marker in _markers(stderr_excludes):
        assert marker not in failed.stderr, (label, failed.stderr)
    if usage is not None:
        assert usage in failed.stderr, (label, failed.stderr)
    if target is not None:
        assert not target.exists(), (label, target)
    for item in targets:
        assert not item.exists(), (label, item)
    return failed


def expect_runtime_error(
    binary: Path,
    args: list[str],
    label,
    *,
    cwd: Path | None = None,
    stderr_prefix: str | None = None,
    stderr_contains=None,
    stderr_excludes=None,
    target: Path | None = None,
    targets=(),
) -> subprocess.CompletedProcess:
    failed = run_plot(binary, args, cwd=cwd)
    assert failed.returncode == 1, (label, failed.returncode)
    assert failed.stdout == "", (label, failed.stdout)
    if stderr_prefix is not None:
        assert failed.stderr.startswith(stderr_prefix), (label, failed.stderr)
    for marker in _markers(stderr_contains):
        assert marker in failed.stderr, (label, failed.stderr)
    for marker in _markers(stderr_excludes):
        assert marker not in failed.stderr, (label, failed.stderr)
    if target is not None:
        assert not target.exists(), (label, target)
    for item in targets:
        assert not item.exists(), (label, item)
    return failed


def _failure_targets(value):
    if value is None:
        return ()
    if isinstance(value, (list, tuple)):
        return tuple(value)
    return (value,)


def _common_case(shape, item, message):
    if shape == "label":
        args, label = item
        return args, label, None, message
    if shape == "target":
        args, label, target = item
        return args, label, target, message
    if shape == "target_label":
        args, target, label = item
        return args, label, target, message
    return None


def usage_case(args, label, message, target=None):
    return (args, label, message, target)


def check_usage_cases(
    binary: Path,
    cases,
    *,
    cwd: Path | None = None,
    shape: str = "target",
    stderr_prefix: str | None = None,
    stderr_contains=None,
    usage: str | None = "Usage:",
    forbidden=(),
) -> None:
    for item in cases:
        common = _common_case(shape, item, stderr_contains)
        if common is not None:
            args, label, target, message = common
        elif shape == "message_target":
            args, label, message, target = item
        elif shape == "message_targets":
            args, label, message, targets = item
            target = targets
        else:
            raise ValueError(shape)
        expect_usage_error(
            binary,
            args,
            label,
            cwd=cwd,
            stderr_prefix=stderr_prefix,
            stderr_contains=message,
            usage=usage,
            targets=_failure_targets(target) + tuple(forbidden),
        )


def check_runtime_cases(
    binary: Path,
    cases,
    *,
    cwd: Path | None = None,
    shape: str = "target",
    stderr_prefix: str | None = None,
    stderr_contains=None,
    forbidden=(),
) -> None:
    for item in cases:
        extra = ()
        common = _common_case(shape, item, stderr_contains)
        if common is not None:
            args, label, target, message = common
        elif shape == "marker":
            args, label, marker = item
            target = None
            message = marker
        elif shape == "file_target":
            args, label, expected_file, target = item
            message = stderr_contains
            extra = (expected_file,)
        elif shape == "file_result_target":
            args, label, expected_file, expected_result, target = item
            message = stderr_contains
            extra = (expected_file, expected_result)
        elif shape == "result_bounds_target":
            args, label, expected_file, expected_result, target = item
            message = stderr_contains
            extra = (
                expected_file,
                "result %d in '%s' has non-positive or non-finite y bounds"
                % (expected_result, expected_file),
            )
        else:
            raise ValueError(shape)
        markers = ()
        if isinstance(message, str):
            markers = (message,)
        elif message:
            markers = tuple(message)
        expect_runtime_error(
            binary,
            args,
            label,
            cwd=cwd,
            stderr_prefix=stderr_prefix,
            stderr_contains=markers + extra,
            targets=_failure_targets(target) + tuple(forbidden),
        )


def measurement(metric: str, value: float, unit: str) -> dict:
    return {metric: {"value": value, "unit": unit}}


def make_measurement(
    wall: float, memory: float | None = None, cpu: float = 0.001, cycles: int = 123
) -> dict:
    item = measurement("time_wall_clock", wall, "second")
    if memory is not None:
        item["memory_peak_resident"] = {"value": memory, "unit": "byte"}
    item["time_cpu"] = {"value": cpu, "unit": "second"}
    item["cpu_cycles"] = {"value": cycles}
    item["exit_code"] = 0
    return item


def hyperfine_fixture() -> tuple[dict, list[str], dict[str, list[float]]]:
    commands = [
        'echo "caf\u00e9" \\ path',
        'printf "a\\b"',
        "echo second",
        "echo single",
    ]
    time_values = {
        commands[0]: [1.0, 3.0],
        commands[1]: [0.0, 0.0],
        commands[2]: [4.0, 6.0],
        commands[3]: [7.0],
    }
    memory_values = {
        commands[0]: [1000.0, 2000.0],
        commands[1]: [1000.0, 1000.0],
        commands[2]: [2000.0, 2000.0],
        commands[3]: [1500.0],
    }
    results = []
    for index, command in enumerate(commands):
        measurements = []
        memory = memory_values[command]
        for sample_index, wall in enumerate(time_values[command]):
            mem = memory[sample_index] if sample_index < len(memory) else memory[-1]
            measurements.append(
                make_measurement(
                    wall,
                    mem,
                    cpu=0.001 * (index + 1),
                    cycles=100 * (index + 1) + sample_index,
                )
            )
        results.append(
            {
                "command": command,
                "name": "command-%d" % (index + 1),
                "measurements": measurements,
                "summary": {},
                "parameters": {"mode": {"value": "fixture"}},
                "environment": {"FIXTURE": "1"},
            }
        )
    document = {
        "schema_version": 2,
        "metadata": {
            "hyperfine_version": "2.0.0",
            "start_time": "2026-01-01T00:00:00Z",
            "platform": {"os": "Linux", "architecture": "x86_64"},
            "extra": {
                "enabled": True,
                "disabled": False,
                "missing": None,
                "nested": {"values": [1, 2, 3]},
            },
        },
        "primary_metric": "time_wall_clock",
        "results": results,
    }
    return (
        document,
        commands,
        {"time_wall_clock": time_values, "memory_peak_resident": memory_values},
    )


def hyperfart_fixture() -> tuple[dict, list[str], dict[str, list[float]]]:
    commands = ['say "hi" \\ there', "echo memory-two", "echo memory-three"]
    memory_values = {
        commands[0]: [100.0, 100.0],
        commands[1]: [200.0, 200.0],
        commands[2]: [100.0, 200.0],
    }
    time_values = {
        commands[0]: [0.1, 0.1],
        commands[1]: [0.2, 0.2],
        commands[2]: [0.1, 0.2],
    }
    results = []
    for command in commands:
        measurements = []
        for index, memory in enumerate(memory_values[command]):
            measurements.append(
                {
                    "memory_peak_resident": {"value": memory, "unit": "byte"},
                    "time_wall_clock": {
                        "value": time_values[command][index],
                        "unit": "second",
                    },
                    "exit_code": 0,
                }
            )
        results.append({"command": command, "measurements": measurements, "summary": {}})
    document = {
        "schema_version": 2,
        "metadata": {
            "hyperfart_version": "0.1.0",
            "start_time": "2026-01-01T00:00:00Z",
            "platform": {"os": "Linux", "architecture": "x86_64"},
            "extra": [True, False, None, {"nested": "value"}],
        },
        "primary_metric": "memory_peak_resident",
        "results": results,
    }
    return (
        document,
        commands,
        {"memory_peak_resident": memory_values, "time_wall_clock": time_values},
    )


def median(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    if n % 2 == 1:
        return ordered[n // 2]
    return (ordered[n // 2 - 1] + ordered[n // 2]) / 2.0


def expected_summary(values: list[float]) -> dict:
    n = len(values)
    mean = sum(values) / n
    if n > 1:
        variance = sum((value - mean) ** 2 for value in values) / (n - 1)
        stddev = math.sqrt(variance)
    else:
        stddev = 0.0
    med = median(values)
    mad = median([abs(value - med) for value in values])
    if not mad > 0.0:
        mad = sys.float_info.epsilon
    outliers = sum(1 for value in values if abs((value - med) / mad) > OUTLIER_THRESHOLD)
    if n >= 2:
        df = n - 1
        if df <= 30:
            critical = T_CRITICAL_95_TABLE[df - 1]
        else:
            z = 1.959963984540054
            z3 = z * z * z
            z5 = z3 * z * z
            critical = (
                z + (z3 + z) / (4.0 * df) + (5.0 * z5 + 16.0 * z3 + 3.0 * z) / (96.0 * df * df)
            )
        half = critical * stddev / math.sqrt(n)
        ci_lower = mean - half
        ci_upper = mean + half
    else:
        ci_lower = None
        ci_upper = None
    return {
        "count": n,
        "mean": mean,
        "stddev": stddev,
        "median": med,
        "min": min(values),
        "max": max(values),
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
        "outliers": outliers,
    }


def expected_percentiles(values: list[float]) -> dict[str, float]:
    if not values:
        return {field: 0.0 for field in PERCENTILE_FIELDS}
    ordered = sorted(values)
    n = len(ordered)

    def quantile(p: float) -> float:
        h = 1.0 + (n - 1) * p
        k = math.floor(h)
        fraction = h - k
        if k >= n:
            return ordered[n - 1]
        return ordered[k - 1] + fraction * (ordered[k] - ordered[k - 1])

    p05 = quantile(0.05)
    p25 = quantile(0.25)
    p75 = quantile(0.75)
    p95 = quantile(0.95)
    return {"P_05": p05, "P_25": p25, "P_75": p75, "P_95": p95, "IQR": p75 - p25}


def expected_cohens_d(sample: list[float], reference: list[float]) -> float | None:
    n1 = len(sample)
    n2 = len(reference)
    if n1 < 2 or n2 < 2:
        return None
    m1 = sum(sample) / n1
    m2 = sum(reference) / n2
    s1_sq = sum((value - m1) ** 2 for value in sample) / (n1 - 1)
    s2_sq = sum((value - m2) ** 2 for value in reference) / (n2 - 1)
    pooled = ((n1 - 1) * s1_sq + (n2 - 1) * s2_sq) / (n1 + n2 - 2)
    if pooled <= 0.0:
        return None
    return (m1 - m2) / math.sqrt(pooled)


def expected_welch(sample: list[float], reference: list[float]) -> dict | None:
    n1 = len(sample)
    n2 = len(reference)
    if n1 < 2 or n2 < 2:
        return None
    m1 = sum(sample) / n1
    m2 = sum(reference) / n2
    s1_sq = sum((value - m1) ** 2 for value in sample) / (n1 - 1)
    s2_sq = sum((value - m2) ** 2 for value in reference) / (n2 - 1)
    v1 = s1_sq / n1
    v2 = s2_sq / n2
    se2 = v1 + v2
    if se2 <= 0.0:
        return None
    t_value = (m1 - m2) / math.sqrt(se2)
    denom = (v1 * v1) / (n1 - 1) + (v2 * v2) / (n2 - 1)
    df = se2 * se2 / denom
    if abs(df - 1.0) < 1.0e-9:
        p_value = 1.0 - (2.0 / math.pi) * math.atan(abs(t_value))
    elif abs(df - 2.0) < 1.0e-9:
        p_value = 1.0 - abs(t_value) / math.sqrt(t_value * t_value + 2.0)
    else:
        raise AssertionError("fixture Welch df %r has no closed form" % df)
    return {"t": t_value, "df": df, "p": p_value}


def expected_histogram(
    values: list[float],
    bins: int,
    lower: float | None = None,
    upper: float | None = None,
) -> list[int]:
    if lower is not None or upper is not None:
        range_lower = lower if lower is not None else min(values)
        range_upper = upper if upper is not None else max(values)
        span = range_upper - range_lower
        counts = [0] * bins
        for value in values:
            if value < range_lower or value > range_upper:
                continue
            index = min(bins - 1, max(0, math.floor((value - range_lower) / span * bins)))
            counts[index] += 1
        return counts
    maximum = max(values)
    minimum = min(values)
    if maximum == minimum:
        return [len(values)]
    span = maximum - minimum
    counts = [0] * bins
    for value in values:
        index = min(bins - 1, math.floor((value - minimum) / span * bins))
        counts[index] += 1
    return counts


def expected_bar_length(count: int, max_count: int) -> int:
    if count <= 0:
        return 0
    return min(40, max(1, count * 40 // max_count))


def expected_log_bar_length(count: int, max_count: int, extent: int) -> int:
    if count <= 0 or max_count <= 0 or extent <= 0:
        return 0
    size = math.floor(math.log(count + 1) / math.log(max_count + 1) * extent)
    return min(extent, max(1, size))


LOG_BAR_RECT_RE = re.compile(
    r'(<rect x="\d+" y=")\d+(" width="\d+" height=")\d+('
    r'" fill="#4c72b0"/>)'
)
LOG_TEXT_Y_RE = re.compile(
    r'(<text x="\d+" y=")\d+(" font-size="(?:9|10)" fill="#000000" '
    r'text-anchor="(?:middle|end)")'
)


def normalized_log_svg(svg_text: str) -> str:
    text = LOG_BAR_RECT_RE.sub(r"\1Y\2H\3", svg_text)
    return LOG_TEXT_Y_RE.sub(r"\1T\2", text)


def without_histogram_lines(text: str) -> str:
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    in_histogram = False
    for line in lines:
        if line.startswith("  Histogram for Command "):
            in_histogram = True
            continue
        if in_histogram and line.startswith("    bin "):
            continue
        in_histogram = False
        out.append(line)
    return "".join(out)


def default_moving_average_width(sample_count: int) -> int:
    return max(1, sample_count // 5)


def expected_moving_average(values: list[float], width: int) -> list[float]:
    n = len(values)
    result = []
    for index in range(1, n + 1):
        total = 0.0
        for k in range(width):
            source = max(1, min(n, index + k - width // 2))
            total += values[source - 1]
        result.append(total / width)
    return result


def expected_progression_plot(values: list[float], average: list[float] | None) -> list[str]:
    minimum = min(values)
    maximum = max(values)

    def column(value: float) -> int:
        if not maximum > minimum:
            return 0
        position = math.floor((value - minimum) / (maximum - minimum) * 31)
        return max(0, min(31, position))

    rows = []
    for index, value in enumerate(values):
        chars = ["."] * 32
        chars[column(value)] = "*"
        if average is not None:
            avg_column = column(average[index])
            if chars[avg_column] != "*":
                chars[avg_column] = "o"
        rows.append("".join(chars))
    return rows


def expected_whisker(values: list[float]) -> dict:
    ordered = sorted(values)
    n = len(ordered)

    def quantile(p: float) -> float:
        h = 1.0 + (n - 1) * p
        k = math.floor(h)
        fraction = h - k
        if k >= n:
            return ordered[n - 1]
        return ordered[k - 1] + fraction * (ordered[k] - ordered[k - 1])

    q1 = quantile(0.25)
    med = quantile(0.5)
    q3 = quantile(0.75)
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    whisker_low = next(value for value in ordered if value >= lower_fence)
    whisker_high = next(value for value in reversed(ordered) if value <= upper_fence)
    fliers = [value for value in ordered if value < lower_fence or value > upper_fence]
    return {
        "min": ordered[0],
        "q1": q1,
        "median": med,
        "q3": q3,
        "max": ordered[-1],
        "iqr": iqr,
        "lower_fence": lower_fence,
        "upper_fence": upper_fence,
        "lower_whisker": whisker_low,
        "upper_whisker": whisker_high,
        "fliers": fliers,
    }


def expected_whisker_plot(whisker: dict) -> str:
    minimum = whisker["min"]
    maximum = whisker["max"]

    def column(value: float) -> int:
        if not maximum > minimum:
            return 0
        position = math.floor((value - minimum) / (maximum - minimum) * 31)
        return max(0, min(31, position))

    chars = ["."] * 32
    low_col = column(whisker["lower_whisker"])
    high_col = column(whisker["upper_whisker"])
    for index in range(min(low_col, high_col), max(low_col, high_col) + 1):
        chars[index] = "-"
    q1_col = column(whisker["q1"])
    q3_col = column(whisker["q3"])
    for index in range(min(q1_col, q3_col), max(q1_col, q3_col) + 1):
        chars[index] = "="
    chars[low_col] = "<"
    chars[high_col] = ">"
    for flier in whisker["fliers"]:
        chars[column(flier)] = "x"
    chars[column(whisker["median"])] = "|"
    return "".join(chars)


def check_whisker(command: dict, values: list[float], label: str) -> None:
    def close_printed(actual: float, expected: float, what: str) -> None:
        tolerance = max(1.0e-6, 1.0e-6 * abs(expected))
        assert abs(actual - expected) <= tolerance, "%s %s: actual %.17g expected %.17g" % (
            label,
            what,
            actual,
            expected,
        )

    assert "whisker" in command, label
    whisker = command["whisker"]
    expected = expected_whisker(values)
    assert whisker["samples"] == len(values), (label, whisker["samples"])
    for key in (
        "min",
        "q1",
        "median",
        "q3",
        "max",
        "lower_whisker",
        "upper_whisker",
        "iqr",
    ):
        assert key in whisker, (label, key)
        close_printed(float(whisker[key]), expected[key], key)
    assert whisker["flier_count"] == len(expected["fliers"]), (
        label,
        whisker["flier_count"],
        len(expected["fliers"]),
    )
    assert len(whisker["fliers"]) == len(expected["fliers"]), (
        label,
        whisker["fliers"],
        expected["fliers"],
    )
    for index, (actual, expected_flier) in enumerate(zip(whisker["fliers"], expected["fliers"])):
        close_printed(actual, expected_flier, "flier %d" % (index + 1))
    assert whisker["plot"] == expected_whisker_plot(expected), (
        label,
        whisker["plot"],
        expected_whisker_plot(expected),
    )


def check_progression(command: dict, values: list[float], width: int | None, label: str) -> None:
    def close_printed(actual: float, expected: float, what: str) -> None:
        tolerance = max(1.0e-6, 1.0e-6 * abs(expected))
        assert abs(actual - expected) <= tolerance, "%s %s: actual %.17g expected %.17g" % (
            label,
            what,
            actual,
            expected,
        )

    assert "progression" in command, label
    progression = command["progression"]
    assert progression["samples"] == len(values), label
    assert progression["moving_average_width"] == width, (
        label,
        progression["moving_average_width"],
        width,
    )
    close_printed(float(progression["min"]), min(values), "min")
    close_printed(float(progression["max"]), max(values), "max")
    has_average = width is not None
    assert progression["has_average_column"] == has_average, label
    rows = progression["rows"]
    assert len(rows) == len(values), (label, len(rows), len(values))
    average = expected_moving_average(values, width) if has_average else None
    expected_plots = expected_progression_plot(values, average)
    for index, row in enumerate(rows):
        assert row["index"] == index + 1, (label, row["index"])
        close_printed(float(row["sample"]), values[index], "sample %d" % (index + 1))
        if has_average:
            assert row["moving_avg"] is not None, label
            close_printed(
                float(row["moving_avg"]),
                average[index],
                "moving average %d" % (index + 1),
            )
        else:
            assert row["moving_avg"] is None, label
        assert row["plot"] == expected_plots[index], (
            label,
            index + 1,
            row["plot"],
            expected_plots[index],
        )


def _check_histogram_command(
    command: dict,
    values: list[float],
    bins: int,
    label: str,
    lower: float | None,
    upper: float | None,
    log_count: bool,
) -> None:
    assert "histogram" in command, label
    histogram = command["histogram"]
    expected = expected_histogram(values, bins, lower, upper)
    assert histogram["bins"] == len(expected), (label, histogram["bins"], len(expected))
    assert histogram["samples"] == len(values), label
    rows = histogram["rows"]
    assert len(rows) == len(expected), (label, len(rows), len(expected))
    if lower is None and upper is None:
        in_range = len(values)
    else:
        range_lower = lower if lower is not None else min(values)
        range_upper = upper if upper is not None else max(values)
        in_range = sum(1 for value in values if range_lower <= value <= range_upper)
    assert sum(row["count"] for row in rows) == in_range, label
    max_count = max(expected)
    for index, row in enumerate(rows):
        assert row["index"] == index + 1, (label, row["index"])
        assert row["count"] == expected[index], (label, row["count"], expected[index])
        assert row["range"].startswith("["), (label, row["range"])
        if log_count:
            bar_length = expected_log_bar_length(expected[index], max_count, 40)
        else:
            bar_length = expected_bar_length(expected[index], max_count)
        assert len(row["bar"]) == bar_length, (label, row["bar"], expected[index])
        assert set(row["bar"]) <= {"#"}, (label, row["bar"])
    raw = "\n".join(
        [
            "Histogram for Command %d (bins=%d, samples=%d):"
            % (command["index"], histogram["bins"], histogram["samples"]),
            *(
                "bin %d %s count=%d |%s" % (row["index"], row["range"], row["count"], row["bar"])
                for row in rows
            ),
        ]
    )
    assert all(ord(char) < 128 for char in raw), label


def check_histogram(
    command: dict,
    values: list[float],
    bins: int,
    label: str,
    lower: float | None = None,
    upper: float | None = None,
) -> None:
    _check_histogram_command(command, values, bins, label, lower, upper, False)


def check_log_histogram(
    command: dict,
    values: list[float],
    bins: int,
    label: str,
    lower: float | None = None,
    upper: float | None = None,
) -> None:
    _check_histogram_command(command, values, bins, label, lower, upper, True)


def read_svg_text(svg_path: Path, label: str) -> str:
    data = svg_path.read_bytes()
    assert data.endswith(b"\n"), label
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), label
    assert text.count("http") == 1, label
    for forbidden in SVG_FORBIDDEN:
        assert forbidden not in text, (label, forbidden)
    return text


def parse_svg(text: str, label: str) -> tuple[ET.Element, str]:
    root = ET.fromstring(text)
    namespace = "{http://www.w3.org/2000/svg}"
    assert root.tag == namespace + "svg", (label, root.tag)
    return root, namespace


def metric_unit_suffix(metric: str) -> str:
    match = re.search(r"\[([^\]]+)\]", metric)
    if match:
        return match.group(1)
    if metric.startswith("time_"):
        return "s"
    if metric == "memory_peak_resident":
        return "B"
    return ""


def format_fixed_tick(value: float) -> str:
    if abs(value) < 2.220446049250313e-16:
        return "0"
    text = "%.4f" % value
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text == "-0" or not text:
        return "0"
    return text


def expected_tick_label(value: float, metric: str) -> str:
    text = format_fixed_tick(value)
    unit = metric_unit_suffix(metric)
    return text + (" " + unit if unit else "")


def expected_histogram_range(
    values: list[float],
    lower: float | None,
    upper: float | None,
) -> tuple[float, float, bool]:
    if lower is None and upper is None:
        minimum = min(values)
        maximum = max(values)
        return minimum, maximum, minimum == maximum
    range_lower = lower if lower is not None else min(values)
    range_upper = upper if upper is not None else max(values)
    return range_lower, range_upper, False


def expected_y_ticks(max_count: int) -> list[int]:
    counts: list[int] = []
    for count in (0, max_count // 2, max_count):
        if count not in counts:
            counts.append(count)
    return counts


def expected_svg_bar_height(count: int, max_count: int, log_scale: bool) -> int:
    if max_count <= 0:
        return 0
    if log_scale:
        return expected_log_bar_length(count, max_count, 100)
    height = (count * 100) // max_count
    if count > 0 and height < 1:
        height = 1
    return height


def svg_text_box(text: str, font_size: int, x: int, y: int, anchor: str) -> tuple[int, int, int, int]:
    width = (len(text) * 3 * font_size + 4) // 5 + 4
    if anchor == "middle":
        left2, right2 = 2 * x - width, 2 * x + width
    elif anchor == "end":
        left2, right2 = 2 * x - 2 * width, 2 * x
    else:
        left2, right2 = 2 * x, 2 * x + 2 * width
    top5, bottom5 = 5 * y - 4 * font_size, 5 * y + font_size
    return left2, right2, top5, bottom5


def file_basename(path: str) -> str:
    slash = path.rfind("/")
    return path[slash + 1 :] if 0 <= slash < len(path) - 1 else path


def svg_tick_gutter(labels: list[str]) -> int:
    return min(300, max(40, 12 + 6 * max((len(label) for label in labels), default=0) + 6))


def svg_anchor(label: str, x: int, font_size: int = 10) -> str | None:
    width = (len(label) * 3 * font_size + 4) // 5 + 4
    if 2 * x - width >= 0 and 2 * x + width <= 1600:
        return "middle"
    if 2 * x >= 0 and 2 * (x + width) <= 1600:
        return "start"
    if 2 * (x - width) >= 0 and 2 * x <= 1600:
        return "end"
    return None


def svg_tick_order(count: int) -> list[int]:
    return [0] + ([count - 1] if count > 1 else []) + list(range(1, count - 1))


def svg_select_y_ticks( candidates: list[tuple[str, int]], plot_left: int ) -> list[tuple[str, int, int]]:
    kept: dict[int, tuple[str, int]] = {}
    boxes: list[tuple[int, int, int, int]] = []
    for index in svg_tick_order(len(candidates)):
        label, y = candidates[index]
        box = svg_text_box(label, 10, plot_left - 6, y + 3, "end")
        if box[0] < 0 or box[1] > 1600 or box[2] < 0:
            continue
        if any(label == kept[i][0] for i in kept):
            continue
        if any(box[0] < b[1] and box[1] > b[0] and box[2] < b[3] and box[3] > b[2] for b in boxes):
            continue
        kept[index] = (label, y)
        boxes.append(box)
    return [(kept[index][0], kept[index][1], plot_left - 6) for index in sorted(kept)]


def svg_select_x_ticks( candidates: list[tuple[str, int]], tick_y: int ) -> list[tuple[str, int, str]]:
    kept: dict[int, tuple[str, int, str]] = {}
    boxes: list[tuple[int, int, int, int]] = []
    for index in svg_tick_order(len(candidates)):
        label, x = candidates[index]
        anchor = svg_anchor(label, x)
        if anchor is None:
            continue
        box = svg_text_box(label, 10, x, tick_y, anchor)
        if box[0] < 0 or box[1] > 1600 or box[2] < 0:
            continue
        if any(label == kept[i][0] for i in kept):
            continue
        if any(box[0] < b[1] and box[1] > b[0] and box[2] < b[3] and box[3] > b[2] for b in boxes):
            continue
        kept[index] = (label, x, anchor)
        boxes.append(box)
    return [(kept[index][0], kept[index][1], kept[index][2]) for index in sorted(kept)]


def check_svg_geometry( text: str, label: str, plot_rects: list[tuple[int, int]] | None = None, ) -> None:
    root, namespace = parse_svg(text, label)
    view_width = int(root.attrib["width"])
    view_height = int(root.attrib["height"])
    groups = root.findall(namespace + "g")
    if plot_rects is not None:
        assert len(plot_rects) == len(groups), (label, len(plot_rects), len(groups))
    for group_index, group in enumerate(groups):
        boxes: list[tuple[str, tuple[int, int, int, int]]] = []
        for element in group.iter(namespace + "text"):
            content = element.text or ""
            font_size = int(element.attrib.get("font-size", "10"))
            x = int(element.attrib["x"])
            y = int(element.attrib["y"])
            anchor = element.attrib.get("text-anchor", "start")
            box = svg_text_box(content, font_size, x, y, anchor)
            assert box[0] >= 0 and box[1] <= 2 * view_width, (label, group_index, content, box)
            assert box[2] >= 0 and box[3] <= 5 * view_height, (label, group_index, content, box)
            if plot_rects is not None:
                plot_left, baseline = plot_rects[group_index]
                assert not ( box[0] < 2 * 760 and box[1] > 2 * plot_left and box[2] < 5 * baseline and box[3] > 5 * (baseline - 100) ), (label, group_index, "plot-rect", content, box, plot_left, baseline)
            boxes.append((content, box))
        for first_index in range(len(boxes)):
            first_text, first_box = boxes[first_index]
            for second_index in range(first_index + 1, len(boxes)):
                second_text, second_box = boxes[second_index]
                if ( first_box[0] < second_box[1] and first_box[1] > second_box[0] and first_box[2] < second_box[3] and first_box[3] > second_box[2] ):
                    raise AssertionError( (label, group_index, "overlap", first_text, second_text) )


def check_histogram_svg(
    svg_path: Path,
    metric: str,
    commands: list[str],
    values: dict[str, list[float]],
    bins: int,
    label: str,
    log_scale: bool,
    display_commands: list[str] | None = None,
    lower: float | None = None,
    upper: float | None = None,
    require_metric_in_title: bool = True,
) -> str:
    text = read_svg_text(svg_path, label)
    root, namespace = parse_svg(text, label)
    assert root.attrib["width"].isdigit(), root.attrib
    assert root.attrib["height"].isdigit(), root.attrib
    assert root.attrib["viewBox"].startswith("0 0 "), root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1, label
    if require_metric_in_title:
        assert metric in (titles[0].text or ""), label
    else:
        assert (titles[0].text or ""), label
    groups = root.findall(namespace + "g")
    assert len(groups) == len(commands), (label, len(groups))
    expected_bars = sum(
        len(expected_histogram(values[command], bins, lower, upper)) for command in commands
    )
    bars = [
        rect
        for rect in root.findall(".//" + namespace + "rect")
        if rect.attrib.get("fill") == "#4c72b0"
    ]
    assert len(bars) == expected_bars, (label, len(bars), expected_bars)
    lines = root.findall(".//" + namespace + "line")
    assert len(lines) == 2 * len(commands), (label, len(lines))
    assert "count=" not in text, label
    assert not re.search(r"\[[^\]]*,\s*[^\]]*[\)\]]", text), label
    texts = [element.text or "" for element in root.iter(namespace + "text")]
    joined = "\n".join(texts)
    assert metric in joined, (label, metric)
    for index, command in enumerate(commands):
        display = display_commands[index] if display_commands is not None else command
        assert "Command %d: %s" % (index + 1, display) in joined, (label, display)
        group = groups[index]
        group_bars = [
            rect
            for rect in group.findall(namespace + "rect")
            if rect.attrib.get("fill") == "#4c72b0"
        ]
        expected = expected_histogram(values[command], bins, lower, upper)
        assert len(group_bars) == len(expected), (label, len(group_bars), len(expected))
        baseline = 50 + index * 220 + 170
        group_lines = group.findall(namespace + "line")
        assert len(group_lines) == 2, (label, index, len(group_lines))
        vertical_lines = [
            line for line in group_lines if line.attrib.get("x1") == line.attrib.get("x2")
        ]
        horizontal_lines = [
            line for line in group_lines if line.attrib.get("y1") == line.attrib.get("y2")
        ]
        assert len(vertical_lines) == 1 and len(horizontal_lines) == 1, (label, index)
        assert horizontal_lines[0].attrib["y1"] == str(baseline), (label, index)
        assert horizontal_lines[0].attrib["x1"] == vertical_lines[0].attrib["x1"], (label, index)
        assert vertical_lines[0].attrib["y1"] == str(baseline - 100), (label, index)
        assert vertical_lines[0].attrib["y2"] == str(baseline), (label, index)
        plot_left = int(vertical_lines[0].attrib["x1"])
        plot_right = 760
        plot_width = plot_right - plot_left
        assert plot_width > 0, (label, index, plot_left)
        max_count = max(expected)
        bin_width = max(1, plot_width // len(expected))
        rect_width = bin_width - 2
        if rect_width < 1:
            rect_width = 1
        if rect_width > plot_width:
            rect_width = plot_width
        for bin_index, (rect, count) in enumerate(zip(group_bars, expected)):
            height = expected_svg_bar_height(count, max_count, log_scale)
            x = plot_left + bin_index * bin_width
            assert rect.attrib.get("x") == str(x), (label, rect.attrib)
            assert rect.attrib.get("width") == str(rect_width), (label, rect.attrib)
            assert rect.attrib.get("height") == str(height), (label, rect.attrib, count)
            assert rect.attrib.get("y") == str(baseline - height), (
                label,
                rect.attrib,
                count,
            )
        group_texts = list(group.iter(namespace + "text"))
        y_ticks = [
            element
            for element in group_texts
            if element.attrib.get("font-size") == "10"
            and element.attrib.get("text-anchor") == "end"
            and int(element.attrib["y"]) < baseline + 10
        ]
        x_ticks = [
            element
            for element in group_texts
            if element.attrib.get("font-size") == "10"
            and int(element.attrib["y"]) == baseline + 16
        ]
        bar_labels = [
            element
            for element in group_texts
            if element.attrib.get("font-size") == "9"
            and element.attrib.get("text-anchor") == "middle"
        ]
        expected_counts = expected_y_ticks(max_count)
        assert [element.text or "" for element in y_ticks] == [
            str(count) for count in expected_counts
        ], (label, index, [element.text for element in y_ticks], expected_counts)
        for element, count in zip(y_ticks, expected_counts):
            height = expected_svg_bar_height(count, max_count, log_scale)
            assert int(element.attrib["y"]) == baseline - height + 3, (label, index, count)
            assert element.attrib["x"] == str(plot_left - 6), (label, index)
        range_lower, range_upper, all_equal = expected_histogram_range(
            values[command], lower, upper
        )
        first_label = expected_tick_label(range_lower, metric)
        last_label = expected_tick_label(range_upper, metric)
        x_texts = [element.text or "" for element in x_ticks]
        for element in x_ticks:
            assert int(element.attrib["y"]) == baseline + 16, (label, index)
        if all_equal:
            assert len(x_ticks) == 1, (label, index, x_texts)
            assert x_texts == [first_label], (label, x_texts, first_label)
        else:
            assert first_label in x_texts, (label, index, first_label, x_texts)
            assert last_label in x_texts, (label, index, last_label, x_texts)
            assert len(x_ticks) <= 5, (label, len(x_ticks))
            assert int(x_ticks[0].attrib["x"]) == plot_left, (label, index)
            assert int(x_ticks[-1].attrib["x"]) == plot_left + len(expected) * bin_width, (
                label,
                index,
            )
        label_by_x = {}
        for bin_index, count in enumerate(expected):
            if count > 0:
                x = plot_left + bin_index * bin_width
                label_by_x[x + rect_width // 2] = count
        seen_x = set()
        for element in bar_labels:
            x = int(element.attrib["x"])
            assert x in label_by_x, (label, index, x, label_by_x)
            assert x not in seen_x, (label, index, x)
            seen_x.add(x)
            count = label_by_x[x]
            assert (element.text or "") == str(count), (label, index, element.text, count)
            height = expected_svg_bar_height(count, max_count, log_scale)
            assert int(element.attrib["y"]) == baseline - height - 3, (label, index, count)
        if bins == 10:
            assert seen_x == set(label_by_x), (label, index, seen_x, label_by_x)
    check_svg_geometry(text, label)
    return text


def check_svg(
    svg_path: Path,
    metric: str,
    commands: list[str],
    values: dict[str, list[float]],
    bins: int,
    label: str,
    display_commands: list[str] | None = None,
    lower: float | None = None,
    upper: float | None = None,
) -> str:
    return check_histogram_svg(
        svg_path,
        metric,
        commands,
        values,
        bins,
        label,
        False,
        display_commands=display_commands,
        lower=lower,
        upper=upper,
    )


def check_log_svg(
    svg_path: Path,
    metric: str,
    commands: list[str],
    values: dict[str, list[float]],
    bins: int,
    label: str,
    display_commands: list[str] | None = None,
    lower: float | None = None,
    upper: float | None = None,
) -> str:
    return check_histogram_svg(
        svg_path,
        metric,
        commands,
        values,
        bins,
        label,
        True,
        display_commands=display_commands,
        lower=lower,
        upper=upper,
        require_metric_in_title=False,
    )


def check_html_file(html_path: Path, svg_path: Path, expected_title: str, label: str) -> str:
    data = html_path.read_bytes()
    assert data.endswith(b"\n"), label
    text = data.decode("utf-8")
    assert text.startswith("<!DOCTYPE html>\n"), label
    assert text.count("<!DOCTYPE html>") == 1, label
    assert "<?xml" not in text, label
    head = (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        "<title>" + expected_title + "</title>\n"
        "</head>\n"
        "<body>\n"
    )
    assert text.startswith(head), (label, text[:200])
    svg_data = svg_path.read_bytes()
    assert svg_data.endswith(b"\n"), label
    declaration = b'<?xml version="1.0" encoding="UTF-8"?>\n'
    assert svg_data.startswith(declaration), label
    expected_svg = svg_data[len(declaration) :]
    assert expected_svg.startswith(b"<svg "), label
    assert data == head.encode("utf-8") + expected_svg + b"</body>\n</html>\n", label
    inline_text = expected_svg.decode("utf-8")
    root = ET.fromstring(inline_text)
    assert root.tag == "{http://www.w3.org/2000/svg}svg", label
    assert text.count("http") == 1, label
    assert 'xmlns="http://www.w3.org/2000/svg"' in text, label
    for forbidden in (
        "<script",
        "<link",
        "<img",
        "<iframe",
        "<image",
        "xlink",
        "@import",
        "url(",
        "font-family",
        "<foreignObject",
    ):
        assert forbidden not in text, (label, forbidden)
    return inline_text


def assert_xml_without_control_bytes(data: bytes, label: str) -> ET.Element:
    assert data.endswith(b"\n"), label
    assert b"\x01" not in data, label
    for byte in data:
        if byte < 32:
            assert byte in (9, 10, 13), (label, byte)
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), label
    return ET.fromstring(text)


def svg_text_attrs( x: int, y: int, font_size: int, fill: str = "#000000", anchor: str | None = None ) -> dict[str, str]:
    result = {"x": str(x), "y": str(y), "font-size": str(font_size), "fill": fill}
    if anchor is not None:
        result["text-anchor"] = anchor
    return result


def progression_svg_x(index: int, count: int, left: int, width: int) -> int:
    if count <= 1:
        return left + width // 2
    return left + ((index - 1) * width) // (count - 1)


def progression_svg_y(value: float, minimum: float, span: float, baseline: int) -> int:
    if not span > 0.0:
        return baseline - 50
    offset = math.floor((value - minimum) / span * 100.0)
    return baseline - max(0, min(100, offset))


def check_progression_svg( svg_path: Path, metric: str, commands: list[str], values: dict[str, list[float]], widths: list[int | None], label: str, display_commands: list[str] | None = None, require_metric_in_title: bool = True, ) -> str:
    text = read_svg_text(svg_path, label)
    root, namespace = parse_svg(text, label)
    total_height = 50 + len(commands) * 240 + 20
    assert root.attrib["width"] == "800", root.attrib
    assert root.attrib["height"] == str(total_height), root.attrib
    assert root.attrib["viewBox"] == "0 0 800 %d" % total_height, root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1 and (metric in (titles[0].text or "") or not require_metric_in_title), label
    groups = root.findall(namespace + "g")
    assert len(groups) == len(commands), (label, len(groups))
    circles = root.findall(".//" + namespace + "circle")
    assert len(circles) == sum(len(values[command]) for command in commands), (label, len(circles))
    lines = root.findall(".//" + namespace + "line")
    assert len(lines) == 2 * len(commands), (label, len(lines))
    polylines = root.findall(".//" + namespace + "polyline")
    expected_polylines = sum(1 for width in widths if width is not None)
    assert len(polylines) == expected_polylines, (label, len(polylines), expected_polylines)
    texts = [element.text or "" for element in root.iter(namespace + "text")]
    joined = "\n".join(texts)
    assert metric in joined, (label, metric)
    for key in ("min=", "max=", "E+"):
        assert key not in joined, (label, key)
    plot_rects: list[tuple[int, int]] = []
    for index, command in enumerate(commands):
        display = display_commands[index] if display_commands is not None else command
        assert "Command %d: %s" % (index + 1, display) in joined, (label, display)
        width_text = "none" if widths[index] is None else str(widths[index])
        metadata = "samples=%d moving_average_width=%s" % (len(values[command]), width_text)
        assert metadata in joined, (label, metadata)
        top = 50 + index * 240
        baseline = top + 200
        vals = values[command]
        n = len(vals)
        minimum, maximum = min(vals), max(vals)
        span = maximum - minimum
        if span > 0.0:
            y_candidates = [ ( expected_tick_label(minimum + span * k / 4.0, metric), progression_svg_y(minimum + span * k / 4.0, minimum, span, baseline), ) for k in range(5) ]
        else:
            y_candidates = [(expected_tick_label(minimum, metric), baseline - 50)]
        plot_left = svg_tick_gutter([item[0] for item in y_candidates])
        plot_width = 760 - plot_left
        plot_rects.append((plot_left, baseline))
        y_ticks = svg_select_y_ticks(y_candidates, plot_left)
        if n == 1:
            indices = [1]
        elif n > 1:
            stride = max(1, (n - 1 + 3) // 4)
            indices = [1]
            idx = 1 + stride
            while idx < n and len(indices) < 4:
                indices.append(idx)
                idx += stride
            if indices[-1] != n:
                indices.append(n)
        else:
            indices = []
        x_candidates = [ (str(i), progression_svg_x(i, n, plot_left, plot_width)) for i in indices ]
        x_ticks = svg_select_x_ticks(x_candidates, baseline + 16)
        expected_texts = [ ("Command %d: %s" % (index + 1, display), svg_text_attrs(40, top + 24, 14)), ("Metric: %s" % metric, svg_text_attrs(40, top + 44, 12, "#333333")), (metadata, svg_text_attrs(40, top + 66, 10, "#333333")), ]
        expected_texts.extend( (label_text, svg_text_attrs(x, y + 3, 10, anchor="end")) for label_text, y, x in y_ticks )
        expected_texts.extend( (label_text, svg_text_attrs(x, baseline + 16, 10, anchor=anchor)) for label_text, x, anchor in x_ticks )
        panel = groups[index]
        actual_texts = [ (element.text or "", dict(element.attrib)) for element in panel.findall(namespace + "text") ]
        assert actual_texts == expected_texts, (label, index, actual_texts, expected_texts)
        expected_lines = [ {"x1": str(plot_left), "y1": str(baseline), "x2": "760", "y2": str(baseline), "stroke": "#333333", "stroke-width": "1"}, {"x1": str(plot_left), "y1": str(baseline - 100), "x2": str(plot_left), "y2": str(baseline), "stroke": "#333333", "stroke-width": "1"}, ]
        actual_lines = [dict(element.attrib) for element in panel.findall(namespace + "line")]
        assert actual_lines == expected_lines, (label, index, actual_lines, expected_lines)
        expected_circles = [ { "cx": str(progression_svg_x(i, n, plot_left, plot_width)), "cy": str(progression_svg_y(vals[i - 1], minimum, span, baseline)), "r": "3", "fill": "#4c72b0", } for i in range(1, n + 1) ]
        actual_circles = [dict(element.attrib) for element in panel.findall(namespace + "circle")]
        assert actual_circles == expected_circles, (label, index, actual_circles, expected_circles)
        panel_polylines = panel.findall(namespace + "polyline")
        if widths[index] is None:
            assert panel_polylines == [], (label, index)
        else:
            average = expected_moving_average(vals, widths[index])
            points = " ".join( "%d,%d" % ( progression_svg_x(i, n, plot_left, plot_width), progression_svg_y(average[i - 1], minimum, span, baseline), ) for i in range(1, n + 1) )
            assert [dict(p.attrib) for p in panel_polylines] == [ {"fill": "none", "stroke": "#dd8452", "stroke-width": "2", "points": points} ], (label, index)
    check_svg_geometry(text, label, plot_rects)
    return text


def whisker_svg_y(value: float, minimum: float, span: float, baseline: int) -> int:
    if not span > 0.0:
        return baseline - 50
    offset = math.floor((value - minimum) / span * 100.0)
    return baseline - max(0, min(100, offset))


def expected_whisker_svg_ticks(
    metric: str,
    commands: list[str],
    values: dict[str, list[float]],
    baseline: int,
) -> tuple[int, list[tuple[str, int, int]], float, float]:
    sample_values = [value for command in commands for value in values[command]]
    has_values = bool(sample_values)
    global_min = min(sample_values) if has_values else 0.0
    global_max = max(sample_values) if has_values else 0.0
    span = global_max - global_min
    candidates: list[tuple[str, int]] = []
    if has_values:
        if span > 0.0:
            for k in range(5):
                value = global_min + (span * k) / 4.0
                candidates.append(
                    (
                        expected_tick_label(value, metric),
                        whisker_svg_y(value, global_min, span, baseline),
                    )
                )
        else:
            candidates.append(
                (expected_tick_label(global_min, metric), baseline - 50)
            )
    max_len = max((len(label) for label, _ in candidates), default=0)
    plot_left = min(300, max(40, 12 + 6 * max_len + 6))
    kept: dict[int, tuple[str, int]] = {}
    boxes: list[tuple[int, int, int, int]] = []
    order = [0, 4, 1, 2, 3] if len(candidates) == 5 else list(range(len(candidates)))
    for index in order:
        label, y = candidates[index]
        box = svg_text_box(label, 10, plot_left - 6, y + 3, "end")
        if box[0] < 0 or box[1] > 2 * 800 or box[2] < 0:
            continue
        if any(label == existing[0] for existing in kept.values()):
            continue
        if any(
            box[0] < other[1]
            and box[1] > other[0]
            and box[2] < other[3]
            and box[3] > other[2]
            for other in boxes
        ):
            continue
        kept[index] = (label, y)
        boxes.append(box)
    ticks = [(kept[index][0], kept[index][1], plot_left - 6) for index in sorted(kept)]
    return plot_left, ticks, global_min, span


def check_whisker_svg(
    svg_path: Path,
    metric: str,
    commands: list[str],
    values: dict[str, list[float]],
    label: str,
    display_commands: list[str] | None = None,
) -> str:
    text = read_svg_text(svg_path, label)
    root, namespace = parse_svg(text, label)
    total_height = 50 + len(commands) * 240 + 20
    assert root.attrib["width"] == "800", root.attrib
    assert root.attrib["height"] == str(total_height), root.attrib
    assert root.attrib["viewBox"] == "0 0 800 %d" % total_height, root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1 and metric in (titles[0].text or ""), label
    groups = root.findall(namespace + "g")
    assert len(groups) == len(commands), (label, len(groups))
    background = root.findall(namespace + "rect")
    assert len(background) == 1 and background[0].attrib == {
        "x": "0",
        "y": "0",
        "width": "800",
        "height": str(total_height),
        "fill": "#ffffff",
    }, (label, background)
    expected_box_count = sum(1 for command in commands if values[command])
    expected_fliers = sum(
        len(expected_whisker(values[command])["fliers"]) if values[command] else 0
        for command in commands
    )
    rects = root.findall(".//" + namespace + "rect")
    assert len(rects) == expected_box_count + 1, (label, len(rects), expected_box_count)
    circles = root.findall(".//" + namespace + "circle")
    assert len(circles) == expected_fliers, (label, len(circles), expected_fliers)
    lines = root.findall(".//" + namespace + "line")
    expected_lines = sum(7 if values[command] else 2 for command in commands)
    assert len(lines) == expected_lines, (label, len(lines), expected_lines)
    joined = "\n".join(element.text or "" for element in root.iter(namespace + "text"))
    for key in (
        "min=",
        "q1=",
        "median=",
        "q3=",
        "max=",
        "lower_whisker=",
        "upper_whisker=",
        "iqr=",
        "flier_values=",
    ):
        assert key not in joined, (label, key)
    for key in SVG_FORBIDDEN:
        assert key not in text, (label, key)
    for index, command in enumerate(commands):
        display = display_commands[index] if display_commands is not None else command
        top = 50 + index * 240
        baseline = top + 200
        plot_left, ticks, global_min, span = expected_whisker_svg_ticks(
            metric, commands, values, baseline
        )
        sample_count = len(values[command])
        expected = expected_whisker(values[command]) if sample_count else None
        fliers = expected["fliers"] if expected else []
        expected_texts = [
            (
                "Command %d: %s" % (index + 1, display),
                {"x": "40", "y": str(top + 24), "font-size": "14", "fill": "#000000"},
            ),
            (
                "Metric: %s" % metric,
                {"x": "40", "y": str(top + 44), "font-size": "12", "fill": "#333333"},
            ),
            (
                "samples=%d fliers=%d" % (sample_count, len(fliers)),
                {"x": "40", "y": str(top + 66), "font-size": "10", "fill": "#333333"},
            ),
        ]
        for tick_label, tick_y, tick_x in ticks:
            expected_texts.append(
                (
                    tick_label,
                    {
                        "x": str(tick_x),
                        "y": str(tick_y + 3),
                        "font-size": "10",
                        "fill": "#000000",
                        "text-anchor": "end",
                    },
                )
            )
        actual_texts = [
            (element.text or "", dict(element.attrib))
            for element in groups[index].findall(namespace + "text")
        ]
        assert actual_texts == expected_texts, (label, index, actual_texts, expected_texts)
        expected_lines = [
            {
                "x1": str(plot_left),
                "y1": str(baseline),
                "x2": "760",
                "y2": str(baseline),
                "stroke": "#333333",
                "stroke-width": "1",
            },
            {
                "x1": str(plot_left),
                "y1": str(baseline - 100),
                "x2": str(plot_left),
                "y2": str(baseline),
                "stroke": "#333333",
                "stroke-width": "1",
            },
        ]
        expected_rects: list[dict[str, str]] = []
        expected_circles: list[dict[str, str]] = []
        if expected is not None:
            y_q1 = whisker_svg_y(expected["q1"], global_min, span, baseline)
            y_q3 = whisker_svg_y(expected["q3"], global_min, span, baseline)
            y_med = whisker_svg_y(expected["median"], global_min, span, baseline)
            y_low = whisker_svg_y(expected["lower_whisker"], global_min, span, baseline)
            y_high = whisker_svg_y(expected["upper_whisker"], global_min, span, baseline)
            box_y = min(y_q1, y_q3)
            box_height = abs(y_q1 - y_q3)
            if box_height < 6:
                box_height = 6
                box_y = (y_q1 + y_q3) // 2 - 3
            box_y = max(baseline - 100, min(box_y, baseline - box_height))
            expected_lines.extend(
                [
                    {
                        "x1": "400",
                        "y1": str(y_q1),
                        "x2": "400",
                        "y2": str(y_low),
                        "stroke": "#333333",
                        "stroke-width": "1",
                    },
                    {
                        "x1": "400",
                        "y1": str(y_q3),
                        "x2": "400",
                        "y2": str(y_high),
                        "stroke": "#333333",
                        "stroke-width": "1",
                    },
                    {
                        "x1": "300",
                        "y1": str(y_low),
                        "x2": "500",
                        "y2": str(y_low),
                        "stroke": "#333333",
                        "stroke-width": "2",
                    },
                    {
                        "x1": "300",
                        "y1": str(y_high),
                        "x2": "500",
                        "y2": str(y_high),
                        "stroke": "#333333",
                        "stroke-width": "2",
                    },
                    {
                        "x1": "320",
                        "y1": str(y_med),
                        "x2": "480",
                        "y2": str(y_med),
                        "stroke": "#000000",
                        "stroke-width": "2",
                    },
                ]
            )
            expected_rects = [
                {
                    "x": "320",
                    "y": str(box_y),
                    "width": "160",
                    "height": str(box_height),
                    "fill": "#4c72b0", "stroke": "#333333", "stroke-width": "1",
                }
            ]
            for flier_index, flier in enumerate(fliers):
                offset = (0, 10, -10)[flier_index % 3]
                expected_circles.append(
                    {
                        "cx": str(400 + offset),
                        "cy": str(whisker_svg_y(flier, global_min, span, baseline)),
                        "r": "3",
                        "fill": "#dd8452",
                    }
                )
        actual_lines = [dict(element.attrib) for element in groups[index].findall(namespace + "line")]
        assert actual_lines == expected_lines, (label, index, actual_lines, expected_lines)
        actual_rects = [dict(element.attrib) for element in groups[index].findall(namespace + "rect")]
        assert actual_rects == expected_rects, (label, index, actual_rects, expected_rects)
        actual_circles = [
            dict(element.attrib) for element in groups[index].findall(namespace + "circle")
        ]
        assert actual_circles == expected_circles, (label, index, actual_circles, expected_circles)
        order = [child.tag.split("}")[-1] for child in groups[index] if child.tag != namespace + "text"]
        want_order = ["line", "line"] + (["rect"] + ["line"] * 5 + ["circle"] * len(expected_circles) if expected is not None else [])
        assert order == want_order, (label, index, order, want_order)
        if expected is not None:
            box = actual_rects[0]
            assert box["stroke"] == "#333333" and box["stroke-width"] == "1", (label, box)
            left, right = int(box["x"]), int(box["x"]) + int(box["width"])
            caps = actual_lines[4:6]
            assert all(cap["stroke"] == "#333333" and cap["stroke-width"] == "2" and cap["x1"] == "300" and cap["x2"] == "500" and int(cap["x1"]) < left and int(cap["x2"]) > right for cap in caps), (label, caps)
    check_svg_geometry(text, label)
    return text


def table_display_width(text: str) -> int:
    width, active, pending = 0, False, False
    for char in text:
        code = ord(char)
        if code == 0x200D:
            pending = active or pending
            continue
        if code < 32 or 0x7F <= code <= 0x9F or unicodedata.combining(char) or unicodedata.category(char) in ("Mn", "Me", "Cf"):
            continue
        wide = unicodedata.east_asian_width(char) in ("W", "F")
        if wide and pending:
            active, pending = True, False
        else:
            width, active, pending = width + (2 if wide else 1), wide, False
    return width


def split_table_row(line: str, table: dict) -> tuple[str, str, str]:
    field_width = table["field_width"]
    matches = []
    for field in ALL_TABLE_FIELDS:
        if len(field) > field_width:
            continue
        token = "  " + field + " " * (field_width - len(field)) + "  "
        start = 0
        while True:
            index = line.find(token, start)
            if index < 0:
                break
            matches.append((index, field, token))
            start = index + 1
    assert len(matches) == 1, (line, matches)
    index, field, token = matches[0]
    prefix = line[:index]
    value = line[index + len(token) :]
    assert value != "", line
    assert line == line.rstrip(" "), line
    assert table_display_width(prefix) == table["command_width"], (line, table)
    return prefix, field, value


def parse_output(text: str) -> list[dict]:
    sections: list[dict] = []
    current = None
    command = None
    chart = None
    table = None
    pending_header = None
    last_field_index = -1

    def current_chart_line(chart_name: str) -> None:
        assert command is not None, line
        assert chart_name in command, line
        assert all(ord(char) < 128 for char in line), line

    def match_chart_line(pattern, chart_name: str):
        current_chart_line(chart_name)
        match = pattern.match(line)
        assert match is not None, line
        return match

    for line in text.splitlines():
        if line.startswith("File: "):
            current = {
                "file": line[len("File: ") :],
                "schema": None,
                "version": None,
                "metric": None,
                "commands": [],
            }
            sections.append(current)
            command = None
            chart = None
            table = None
            pending_header = None
            last_field_index = -1
        elif line.startswith("Schema: "):
            assert current is not None
            current["schema"] = int(line[len("Schema: ") :])
        elif line.startswith("Version: "):
            assert current is not None
            current["version"] = line[len("Version: ") :]
        elif line.startswith("Metric: "):
            assert current is not None
            current["metric"] = line[len("Metric: ") :]
        elif TABLE_HEADER_RE.match(line):
            assert current is not None, line
            pending_header = TABLE_HEADER_RE.match(line)
            table = None
            command = None
            chart = None
            last_field_index = -1
        elif pending_header is not None:
            match = TABLE_SEPARATOR_RE.match(line)
            assert match is not None, line
            command_width = len(match.group(1))
            field_width = len(match.group(2))
            value_width = len(match.group(3))
            assert len(pending_header.group(1)) == command_width - 5, (line, pending_header.group(1))
            assert len(pending_header.group(2)) == field_width - 3, (line, pending_header.group(2))
            table = {
                "command_width": command_width,
                "field_width": field_width,
                "value_width": value_width,
                "expect_command": True,
            }
            pending_header = None
        elif line.startswith("  Histogram for Command "):
            assert command is not None, line
            chart = "histogram"
            match = HIST_HEADER_RE.match(line)
            label = None
            if match is None:
                match = HIST_LABELED_HEADER_RE.match(line)
                assert match is not None, line
                label = match.group(2)
                bins = int(match.group(3))
                samples = int(match.group(4))
            else:
                bins = int(match.group(2))
                samples = int(match.group(3))
            assert int(match.group(1)) == command["index"], line
            command["histogram"] = {"bins": bins, "samples": samples, "rows": []}
            if label is not None:
                command["histogram"]["label"] = label
        elif line.startswith("    bin "):
            match = match_chart_line(HIST_BIN_RE, "histogram")
            command["histogram"]["rows"].append(
                {
                    "index": int(match.group(1)),
                    "range": match.group(2),
                    "count": int(match.group(3)),
                    "bar": match.group(4),
                }
            )
        elif line.startswith("  Progression for Command "):
            assert command is not None, line
            assert all(ord(char) < 128 for char in line), line
            chart = "progression"
            match = PROG_HEADER_RE.match(line)
            assert match is not None, line
            assert int(match.group(1)) == command["index"], line
            command["progression"] = {
                "samples": None,
                "moving_average_width": None,
                "min": None,
                "max": None,
                "has_average_column": False,
                "rows": [],
            }
        elif line.startswith("  Whisker for Command "):
            assert current is not None, line
            chart = "whisker"
            match = WHISK_HEADER_RE.match(line)
            label = None
            if match is None:
                match = WHISK_LABELED_HEADER_RE.match(line)
                assert match is not None, line
                label = match.group(2)
                whisker_samples = int(match.group(3))
            else:
                whisker_samples = int(match.group(2))
            whisker_index = int(match.group(1))
            matching = [item for item in current["commands"] if item["index"] == whisker_index]
            assert len(matching) == 1, line
            command = matching[0]
            assert "whisker" not in command, line
            command["whisker"] = {
                "samples": whisker_samples,
                "fliers": [],
                "plot": None,
            }
            if label is not None:
                command["whisker"]["label"] = label
        elif chart == "whisker" and line.startswith("      "):
            current_chart_line("whisker")
            command["whisker"]["fliers"].extend(float(token) for token in line.split())
        elif chart == "whisker" and line.startswith("    min="):
            match = match_chart_line(WHISK_FIRST_RE, "whisker")
            command["whisker"].update(
                {"min": match.group(1), "q1": match.group(2), "median": match.group(3)}
            )
        elif chart == "whisker" and line.startswith("    q3="):
            match = match_chart_line(WHISK_SECOND_RE, "whisker")
            command["whisker"].update({"q3": match.group(1), "max": match.group(2)})
        elif chart == "whisker" and line.startswith("    lower_whisker="):
            match = match_chart_line(WHISK_ENDS_RE, "whisker")
            command["whisker"].update(
                {"lower_whisker": match.group(1), "upper_whisker": match.group(2)}
            )
        elif chart == "whisker" and line.startswith("    iqr="):
            match = match_chart_line(WHISK_IQR_RE, "whisker")
            command["whisker"]["iqr"] = match.group(1)
        elif chart == "whisker" and line.startswith("    fliers="):
            match = match_chart_line(WHISK_FLIERS_RE, "whisker")
            count = int(match.group(1))
            command["whisker"]["flier_count"] = count
            rest = match.group(2).strip()
            if count == 0:
                assert rest == "none", line
            else:
                assert rest != "", line
                command["whisker"]["fliers"].extend(float(token) for token in rest.split())
        elif chart == "whisker" and line.startswith("    plot ["):
            match = match_chart_line(WHISK_PLOT_RE, "whisker")
            command["whisker"]["plot"] = match.group(1)
        elif line.startswith("    samples="):
            match = match_chart_line(PROG_META_RE, "progression")
            progression = command["progression"]
            assert progression["samples"] is None, line
            progression["samples"] = int(match.group(1))
            progression["moving_average_width"] = (
                None if match.group(2) == "none" else int(match.group(2))
            )
        elif line.startswith("    min="):
            match = match_chart_line(PROG_RANGE_RE, "progression")
            progression = command["progression"]
            assert progression["min"] is None, line
            progression["min"] = match.group(1)
            progression["max"] = match.group(2)
        elif line.startswith("     index"):
            match_chart_line(PROG_COLS_RE, "progression")
            command["progression"]["has_average_column"] = "moving_avg" in line
        elif "|" in line:
            match = match_chart_line(PROG_ROW_RE, "progression")
            command["progression"]["rows"].append(
                {
                    "index": int(match.group(1)),
                    "sample": match.group(2),
                    "moving_avg": match.group(3),
                    "plot": match.group(4),
                }
            )
        elif line == "":
            continue
        elif table is not None:
            prefix, field, value = split_table_row(line, table)
            if table["expect_command"]:
                assert prefix.strip() != "", line
                command_text = prefix.rstrip(" ")
                match = TABLE_COMMAND_RE.match(command_text)
                assert match is not None, line
                command = {
                    "index": int(match.group(1)),
                    "command": match.group(2) or "",
                    "fields": {},
                }
                assert all(
                    item["index"] != command["index"] for item in current["commands"]
                ), line
                current["commands"].append(command)
                table["expect_command"] = False
                last_field_index = -1
            else:
                assert prefix.strip() == "", line
                assert command is not None, line
            field_index = ALL_TABLE_FIELDS.index(field)
            assert field_index > last_field_index, (field, line)
            last_field_index = field_index
            assert field not in command["fields"], (field, line)
            command["fields"][field] = value
            chart = None
        else:
            raise AssertionError("unexpected output line: %r" % line)
    return sections


def parse_sections(text: str, count: int, label=None) -> list[dict]:
    sections = parse_output(text)
    assert len(sections) == count, (label, len(sections))
    return sections


def run_sections(
    binary: Path,
    args: list[str],
    count: int = 1,
    *,
    cwd: Path | None = None,
    label=None,
    ok: bool = False,
):
    run = (run_ok if ok else run_checked)(binary, args, cwd=cwd, label=label)
    return run, parse_sections(run.stdout, count)


def format_human_number(value: float) -> str:
    if not math.isfinite(value):
        return "N/A"
    if value == 0.0:
        return "0"
    abs_value = abs(value)
    if 1.0e-3 <= abs_value < 1.0e4:
        decimals = max(0, 3 - math.floor(math.log10(abs_value)))
        text = f"{value:.{decimals}f}"
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return "0" if text in ("-0", "+0") or (text.startswith("-0") and set(text[2:]) <= {"0", "."}) else text
    mantissa, exponent = f"{value:.3E}".split("E")
    if "." in mantissa:
        mantissa = mantissa.rstrip("0").rstrip(".")
    return mantissa + "E" + exponent


def parse_human_cell(text: str, suffix: str, expected: float, label: str) -> float:
    assert text != "N/A", (label, text)
    assert text.endswith(suffix), (label, text, suffix)
    number_text = text[: -len(suffix)] if suffix else text
    scientific = bool(HUMAN_SCI_RE.fullmatch(number_text))
    if not scientific:
        assert HUMAN_FIXED_RE.fullmatch(number_text), (label, text)
    assert not re.fullmatch(r"-0(?:\.0+)?", number_text), (label, text)
    number = float(number_text)
    assert math.isfinite(number), (label, text)
    expected_abs = abs(expected)
    if expected_abs == 0.0:
        assert number == 0.0 and not scientific, (label, text, expected)
    else:
        if expected_abs < 1.0e-3 * (1.0 - 1.0e-9) or expected_abs >= 1.0e4 * (1.0 + 1.0e-9):
            assert scientific, (label, text, expected)
        elif 1.0e-3 * (1.0 + 1.0e-9) <= expected_abs < 1.0e4 * (1.0 - 1.0e-9):
            assert not scientific, (label, text, expected)
        assert abs(number - expected) <= 5.05e-4 * expected_abs, (label, text, expected, number)
    return number


def assert_human_close(
    fields: dict, key: str, suffix: str, expected: float, label: str
) -> None:
    assert key in fields, (label, key)
    parse_human_cell(fields[key], suffix, expected, "%s %s" % (label, key))


def parse_real(fields: dict, key: str, suffix: str = "") -> float:
    assert key in fields, key
    value = fields[key]
    assert value != "N/A", key
    assert value.endswith(suffix), (key, value, suffix)
    number_text = value[: -len(suffix)] if suffix else value
    assert HUMAN_FIXED_RE.fullmatch(number_text) or HUMAN_SCI_RE.fullmatch(
        number_text
    ), (key, value)
    assert not re.fullmatch(r"-0(?:\.0+)?", number_text), (key, value)
    number = float(number_text)
    assert math.isfinite(number), (key, value)
    return number


def parse_int(fields: dict, key: str) -> int:
    assert key in fields, key
    value = fields[key]
    assert re.fullmatch(r"-?[0-9]+", value), (key, value)
    return int(value)


def comparison_bar_image(mean: float, global_max: float) -> str:
    if not global_max > 0.0 or not mean > 0.0:
        width = 0
    else:
        width = min(40, max(1, math.floor(mean / global_max * 40)))
    return "#" * width + "." * (40 - width)


def split_comparison_output(text: str) -> tuple[str, str, dict]:
    marker = "\nComparison (metric: "
    assert marker in text, text
    file_part, comp_part = text.split(marker, 1)
    comp_text = "Comparison (metric: " + comp_part
    assert all(ord(char) < 128 for char in comp_text), comp_text
    lines = comp_text.splitlines()
    header = COMPARISON_HEADER_RE.match(lines[0])
    assert header is not None, lines[0]
    section = {"metric": header.group(1), "commands": []}
    current = None
    for line in lines[1:]:
        command_match = COMPARISON_COMMAND_RE.match(line)
        if command_match is not None:
            current = {
                "index": int(command_match.group(1)),
                "command": command_match.group(2),
                "rows": [],
            }
            section["commands"].append(current)
            continue
        row_match = COMPARISON_ROW_RE.match(line)
        assert row_match is not None, line
        assert current is not None, line
        assert re.fullmatch(r"-?[0-9]\.[0-9]+E[+-][0-9]{3}", row_match.group(2)), row_match.group(2)
        current["rows"].append(
            {
                "path": row_match.group(1),
                "mean": row_match.group(2),
                "bar": row_match.group(3),
            }
        )
    return file_part, comp_text, section


def check_comparison_section(
    section: dict,
    metric: str,
    commands: list[str],
    paths: list[str],
    means: list[list[float]],
    label: str,
) -> None:
    assert section["metric"] == metric, (label, section["metric"], metric)
    assert len(section["commands"]) == len(commands), label
    all_means = [value for row in means for value in row]
    global_max = max(all_means)
    for index, command_text in enumerate(commands):
        command = section["commands"][index]
        assert command["index"] == index + 1, label
        assert command["command"] == command_text, (label, command)
        assert len(command["rows"]) == len(paths), label
        for file_index, path in enumerate(paths):
            row = command["rows"][file_index]
            assert row["path"] == path, (label, row["path"], path)
            assert_close(
                float(row["mean"]),
                means[index][file_index],
                "%s mean %d %d" % (label, index + 1, file_index + 1),
            )
            expected_bar = comparison_bar_image(means[index][file_index], global_max)
            assert row["bar"] == expected_bar, (label, row["bar"], expected_bar)


def comparison_svg_y(value: float, low: float, span: float, baseline: int) -> int:
    if not span > 0.0:
        return baseline
    offset = max(0, min(100, math.floor((value - low) / span * 100)))
    return baseline - offset


def check_comparison_svg_file( svg_path: Path, metric: str, commands: list[str], paths: list[str], means: list[list[float]], label: str, svg_labels: list[str] | None = None, ) -> str:
    text = read_svg_text(svg_path, label)
    root, namespace = parse_svg(text, label)
    ncommands = len(commands)
    nfiles = len(paths)
    if svg_labels is None:
        svg_labels = [file_basename(path) for path in paths]
    assert len(svg_labels) == nfiles, (label, len(svg_labels), nfiles)
    panel_height = 78 + nfiles * 14 + 100 + 24
    total_height = 50 + ncommands * panel_height + 20
    assert root.tag == namespace + "svg", root.tag
    assert root.attrib["width"] == "800", root.attrib
    assert root.attrib["height"] == str(total_height), root.attrib
    assert root.attrib["viewBox"] == "0 0 800 %d" % total_height, root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1 and metric in (titles[0].text or ""), label
    groups = root.findall(namespace + "g")
    assert len(groups) == ncommands, (label, len(groups))
    background = root.find(namespace + "rect")
    assert background is not None, label
    assert background.attrib["fill"] == "#ffffff", background.attrib
    lines = root.findall(".//" + namespace + "line")
    assert len(lines) == 2 * ncommands, (label, len(lines))
    slots = [value for row in means for value in row]
    low = min(0.0, min(slots))
    high = max(0.0, max(slots))
    span = high - low
    plot_rects: list[tuple[int, int]] = []
    for command_index, command_text in enumerate(commands):
        top = 50 + command_index * panel_height
        baseline = top + 78 + nfiles * 14 + 100
        if span > 0.0:
            y_candidates = [ ( expected_tick_label(low + span * k / 4.0, metric), comparison_svg_y(low + span * k / 4.0, low, span, baseline), ) for k in range(5) ]
        else:
            y_candidates = [(expected_tick_label(0.0, metric), baseline)]
        plot_left = svg_tick_gutter([item[0] for item in y_candidates])
        plot_width = 760 - plot_left
        plot_rects.append((plot_left, baseline))
        y_ticks = svg_select_y_ticks(y_candidates, plot_left)
        slot_width = max(1, plot_width // max(1, nfiles))
        bar_width = max(1, (slot_width * 3) // 4)

        def bar_geometry(file_index: int) -> tuple[int, int]:
            x = plot_left + file_index * slot_width + (slot_width - bar_width) // 2
            if x + bar_width > 760:
                x = 760 - bar_width
            if x < plot_left:
                x = plot_left
            return x, bar_width

        panel = groups[command_index]
        expected_texts: list[tuple[str, dict[str, str]]] = [ ("Command %d: %s" % (command_index + 1, command_text), svg_text_attrs(40, top + 24, 14)), ("Metric: %s" % metric, svg_text_attrs(40, top + 44, 12)), ("files=%d metric=%s" % (nfiles, metric), svg_text_attrs(40, top + 60, 10)), ]
        expected_texts.extend( ("%d: %s" % (file_index + 1, svg_labels[file_index]), svg_text_attrs(40, top + 78 + file_index * 14, 10)) for file_index in range(nfiles) )
        expected_texts.extend( (tick_label, svg_text_attrs(tick_x, tick_y + 3, 10, anchor="end")) for tick_label, tick_y, tick_x in y_ticks )
        boxes = [ svg_text_box(tick_label, 10, tick_x, tick_y + 3, "end") for tick_label, tick_y, tick_x in y_ticks ]
        bar_labels: list[tuple[int, str, int]] = []
        for file_index in range(nfiles):
            value = means[command_index][file_index]
            x, width = bar_geometry(file_index)
            bar_label = "%d: %s" % (file_index + 1, expected_tick_label(value, metric))
            box = svg_text_box(bar_label, 9, x + width // 2, baseline + 14, "middle")
            collides = box[0] < 0 or box[1] > 1600 or box[2] < 0
            if not collides:
                collides = any( box[0] < other[1] and box[1] > other[0] and box[2] < other[3] and box[3] > other[2] for other in boxes )
            if collides:
                continue
            boxes.append(box)
            bar_labels.append((file_index, bar_label, x + width // 2))
        expected_texts.extend( (bar_label, svg_text_attrs(label_x, baseline + 14, 9, anchor="middle")) for _, bar_label, label_x in bar_labels )
        panel_texts = [ (element.text or "", dict(element.attrib)) for element in panel.findall(namespace + "text") ]
        assert panel_texts == expected_texts, (label, command_index, panel_texts, expected_texts)
        expected_lines = [ {"x1": str(plot_left), "y1": str(baseline), "x2": "760", "y2": str(baseline), "stroke": "#333333", "stroke-width": "1"}, {"x1": str(plot_left), "y1": str(baseline - 100), "x2": str(plot_left), "y2": str(baseline), "stroke": "#333333", "stroke-width": "1"}, ]
        actual_lines = [dict(element.attrib) for element in panel.findall(namespace + "line")]
        assert actual_lines == expected_lines, (label, command_index, actual_lines, expected_lines)
        bar_rects = [rect for rect in panel.findall(namespace + "rect") if rect.attrib.get("fill") == "#4c72b0"]
        assert len(bar_rects) == nfiles, (label, len(bar_rects))
        expected_rects = []
        for file_index in range(nfiles):
            value = means[command_index][file_index]
            y0 = comparison_svg_y(0.0, low, span, baseline)
            ym = comparison_svg_y(value, low, span, baseline)
            x, width = bar_geometry(file_index)
            expected_rects.append( { "x": str(x), "y": str(min(y0, ym)), "width": str(width), "height": str(abs(ym - y0)), "fill": "#4c72b0", } )
        actual_rects = [dict(rect.attrib) for rect in bar_rects]
        assert actual_rects == expected_rects, (label, command_index, actual_rects, expected_rects)
    check_svg_geometry(text, label, plot_rects)
    return text


def _format_comparison_float(value: float) -> str:
    text = "% .16E" % value
    mantissa, exponent = text.strip().split("E")
    sign = "+" if int(exponent) >= 0 else "-"
    return "%sE%s%03d" % (mantissa, sign, abs(int(exponent)))


def _format_chart_float(value: float) -> str:
    text = "% .6E" % value
    mantissa, exponent = text.strip().split("E")
    sign = "+" if int(exponent) >= 0 else "-"
    return "%sE%s%03d" % (mantissa, sign, abs(int(exponent)))


def split_parametrized_output(text: str) -> tuple[str, str]:
    marker = "\nParametrized (parameter: "
    assert marker in text, text
    file_part, param_part = text.split(marker, 1)
    param_text = "Parametrized (parameter: " + param_part
    assert all(ord(char) < 128 for char in param_text), param_text
    return file_part, param_text


def param_terminal_column(value: float, y_min: float, y_max: float, log_y: bool = False) -> int:
    if not y_max > y_min:
        return 0
    if (
        log_y
        and value > 0
        and y_min > 0
        and y_max > 0
        and math.isfinite(value)
        and math.isfinite(y_min)
        and math.isfinite(y_max)
        and math.log(y_max) > math.log(y_min)
    ):
        return max(
            0,
            min(
                31,
                math.floor(
                    (math.log(value) - math.log(y_min)) / (math.log(y_max) - math.log(y_min)) * 31
                ),
            ),
        )
    return max(0, min(31, math.floor((value - y_min) / (y_max - y_min) * 31)))


def expected_parametrized_text(
    parameter_name: str, metric: str, files: list[dict], log_y: bool = False
) -> str:
    all_points = [point for item in files for point in item["points"]]
    y_min = min(mean - stddev for _, _, mean, stddev in all_points)
    y_max = max(mean + stddev for _, _, mean, stddev in all_points)
    lines = ["Parametrized (parameter: %s, metric: %s):" % (parameter_name, metric)]
    for item in files:
        lines.append("  File: %s" % item["path"])
        for index, (command, parameter, mean, stddev) in enumerate(item["points"], start=1):
            lines.append("    Command %d: %s" % (index, command))
            lines.append(
                "      parameter=%s mean=%s stddev=%s"
                % (
                    _format_chart_float(parameter),
                    _format_chart_float(mean),
                    _format_chart_float(stddev),
                )
            )
            chars = ["."] * 32
            low_col = param_terminal_column(mean - stddev, y_min, y_max, log_y=log_y)
            high_col = param_terminal_column(mean + stddev, y_min, y_max, log_y=log_y)
            mean_col = param_terminal_column(mean, y_min, y_max, log_y=log_y)
            for column in range(min(low_col, high_col), max(low_col, high_col) + 1):
                chars[column] = "-"
            chars[mean_col] = "*"
            lines.append("      plot [%s]" % "".join(chars))
    return "\n".join(lines) + "\n"


def parametrized_svg_x( value: float, minimum: float, maximum: float, left: int, width: int, log_x: bool = False ) -> int:
    if not maximum > minimum:
        return left + width // 2
    if ( log_x and value > 0 and minimum > 0 and maximum > 0 and math.isfinite(value) and math.isfinite(minimum) and math.isfinite(maximum) and math.log(maximum) > math.log(minimum) ):
        offset = math.floor( (math.log(value) - math.log(minimum)) / (math.log(maximum) - math.log(minimum)) * width )
    else:
        offset = math.floor((value - minimum) / (maximum - minimum) * width)
    return left + max(0, min(width, offset))


def parametrized_svg_y( value: float, minimum: float, maximum: float, baseline: int, log_y: bool = False ) -> int:
    if not maximum > minimum:
        return baseline - 50
    if ( log_y and value > 0 and minimum > 0 and maximum > 0 and math.isfinite(value) and math.isfinite(minimum) and math.isfinite(maximum) and math.log(maximum) > math.log(minimum) ):
        offset = math.floor( (math.log(value) - math.log(minimum)) / (math.log(maximum) - math.log(minimum)) * 100.0 )
    else:
        offset = math.floor((value - minimum) / (maximum - minimum) * 100.0)
    return baseline - max(0, min(100, offset))


def check_parametrized_svg_file( svg_path: Path, parameter_name: str, metric: str, files: list[dict], label: str, log_x: bool = False, log_y: bool = False, ) -> str:
    text = read_svg_text(svg_path, label)
    root, namespace = parse_svg(text, label)
    total_height = 50 + len(files) * 240 + 20
    assert root.tag == namespace + "svg", root.tag
    assert root.attrib["width"] == "800", root.attrib
    assert root.attrib["height"] == str(total_height), root.attrib
    assert root.attrib["viewBox"] == "0 0 800 %d" % total_height, root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1, label
    title_text = titles[0].text or ""
    assert parameter_name in title_text and metric in title_text, (label, title_text)
    background = root.find(namespace + "rect")
    assert background is not None, label
    assert background.attrib.get("fill") == "#ffffff", background.attrib
    groups = root.findall(namespace + "g")
    assert len(groups) == len(files), (label, len(groups), len(files))
    all_points = [point for item in files for point in item["points"]]
    x_min = min(point[1] for point in all_points)
    x_max = max(point[1] for point in all_points)
    y_min = min(point[2] - point[3] for point in all_points)
    y_max = max(point[2] + point[3] for point in all_points)
    if y_max > y_min:
        if ( log_y and math.isfinite(y_min) and math.isfinite(y_max) and y_min > 0 and y_max > 0 ):
            log_min, log_max = math.log(y_min), math.log(y_max)
            y_values = [math.exp(log_min + (log_max - log_min) * k / 4.0) for k in range(5)]
        else:
            y_values = [y_min + (y_max - y_min) * k / 4.0 for k in range(5)]
        y_labels = [expected_tick_label(value, metric) for value in y_values]
    else:
        y_values = [y_min]
        y_labels = [expected_tick_label(y_min, metric)]
    plot_left = svg_tick_gutter(y_labels)
    plot_width = 760 - plot_left
    if x_max > x_min:
        if ( log_x and math.isfinite(x_min) and math.isfinite(x_max) and x_min > 0 and x_max > 0 ):
            log_min, log_max = math.log(x_min), math.log(x_max)
            x_values = [math.exp(log_min + (log_max - log_min) * k / 4.0) for k in range(5)]
        else:
            x_values = [x_min + (x_max - x_min) * k / 4.0 for k in range(5)]
    else:
        x_values = [x_min]
    x_labels = [format_fixed_tick(value) for value in x_values]
    plot_rects: list[tuple[int, int]] = []
    for file_index, item in enumerate(files):
        top = 50 + file_index * 240
        baseline = top + 200
        plot_rects.append((plot_left, baseline))
        panel = groups[file_index]
        y_candidates = [ (y_labels[k], parametrized_svg_y(y_values[k], y_min, y_max, baseline, log_y=log_y)) for k in range(len(y_values)) ]
        y_ticks = svg_select_y_ticks(y_candidates, plot_left)
        x_candidates = [ (x_labels[k], parametrized_svg_x(x_values[k], x_min, x_max, plot_left, plot_width, log_x=log_x)) for k in range(len(x_values)) ]
        x_ticks = svg_select_x_ticks(x_candidates, baseline + 16)
        file_label = item.get("svg_label", file_basename(item["path"]))
        expected_texts: list[tuple[str, dict[str, str]]] = [ ("File: %s" % file_label, svg_text_attrs(40, top + 24, 14)), ("Parameter: %s Metric: %s" % (parameter_name, metric), svg_text_attrs(40, top + 44, 12)), ("points=%d" % len(item["points"]), svg_text_attrs(40, top + 66, 10, "#333333")), ]
        expected_texts.extend( (label_text, svg_text_attrs(x, y + 3, 10, anchor="end")) for label_text, y, x in y_ticks )
        expected_texts.extend( (label_text, svg_text_attrs(x, baseline + 16, 10, anchor=anchor)) for label_text, x, anchor in x_ticks )
        panel_texts = [ (element.text or "", dict(element.attrib)) for element in panel.findall(namespace + "text") ]
        assert panel_texts == expected_texts, (label, file_index, panel_texts, expected_texts)
        joined = "\n".join(content for content, _ in panel_texts)
        for key in ("x_min=", "y_min=", "parameter=", "command=", "E+"):
            assert key not in joined, (label, file_index, key)
        lines = panel.findall(namespace + "line")
        assert len(lines) == 2 + 3 * len(item["points"]), (label, len(lines))
        expected_lines = [ {"x1": str(plot_left), "y1": str(baseline), "x2": "760", "y2": str(baseline), "stroke": "#333333", "stroke-width": "1"}, {"x1": str(plot_left), "y1": str(baseline - 100), "x2": str(plot_left), "y2": str(baseline), "stroke": "#333333", "stroke-width": "1"}, ]
        circles = panel.findall(namespace + "circle")
        assert len(circles) == len(item["points"]), (label, len(circles))
        expected_circles = []
        for _, parameter, mean, stddev in item["points"]:
            x = parametrized_svg_x(parameter, x_min, x_max, plot_left, plot_width, log_x=log_x)
            y_low = parametrized_svg_y(mean - stddev, y_min, y_max, baseline, log_y=log_y)
            y_high = parametrized_svg_y(mean + stddev, y_min, y_max, baseline, log_y=log_y)
            y_mean = parametrized_svg_y(mean, y_min, y_max, baseline, log_y=log_y)
            cap_left = max(plot_left, x - 5)
            cap_right = min(760, x + 5)
            expected_lines.extend( [ {"x1": str(x), "y1": str(y_low), "x2": str(x), "y2": str(y_high), "stroke": "#333333", "stroke-width": "1"}, {"x1": str(cap_left), "y1": str(y_low), "x2": str(cap_right), "y2": str(y_low), "stroke": "#333333", "stroke-width": "1"}, {"x1": str(cap_left), "y1": str(y_high), "x2": str(cap_right), "y2": str(y_high), "stroke": "#333333", "stroke-width": "1"}, ] )
            expected_circles.append( {"cx": str(x), "cy": str(y_mean), "r": "3", "fill": "#4c72b0"} )
        actual_lines = [dict(element.attrib) for element in lines]
        assert actual_lines == expected_lines, (label, file_index, actual_lines, expected_lines)
        for line in actual_lines:
            assert plot_left <= int(line["x1"]) <= 760, (label, line)
            assert plot_left <= int(line["x2"]) <= 760, (label, line)
        actual_circles = [dict(element.attrib) for element in circles]
        assert actual_circles == expected_circles, (label, file_index, actual_circles, expected_circles)
    check_svg_geometry(text, label, plot_rects)
    return text


def assert_close(actual: float, expected: float, label: str) -> None:
    tolerance = max(1.0e-12, 1.0e-9 * abs(expected))
    assert abs(actual - expected) <= tolerance, "%s: actual %.17g expected %.17g" % (
        label,
        actual,
        expected,
    )


def make_param_result(
    command: str,
    samples: list[float],
    parameter_name: str,
    parameter_value,
    metric: str = "time_wall_clock",
) -> dict:
    return {
        "command": command,
        "parameters": {parameter_name: {"value": parameter_value}},
        "measurements": [{metric: {"value": value, "unit": "second"}} for value in samples],
    }


def make_document(
    results: list[dict],
    metric: str = "time_wall_clock",
    version_key: str = "hyperfine_version",
    version_value: str = "2.0.0",
) -> dict:
    return {
        "schema_version": 2,
        "metadata": {version_key: version_value},
        "primary_metric": metric,
        "results": results,
    }


def time_result(
    command: str,
    values,
    metric: str = "time_wall_clock",
    unit: str | None = "second",
    **extra,
) -> dict:
    if unit is None:
        measurements = [{metric: {"value": value}} for value in values]
    else:
        measurements = [{metric: {"value": value, "unit": unit}} for value in values]
    return {"command": command, **extra, "measurements": measurements}


def time_document(
    commands,
    metric: str = "time_wall_clock",
    unit: str | None = "second",
) -> dict:
    return make_document(
        [time_result(command, values, metric=metric, unit=unit) for command, values in commands],
        metric=metric,
    )


def make_param_document(
    results: list[dict],
    metric: str = "time_wall_clock",
    version_key: str = "hyperfine_version",
    version_value: str = "2.0.0",
) -> dict:
    return make_document(results, metric, version_key, version_value)


def summary_table_unit_suffix(metric: str) -> str:
    if metric.startswith("time_"):
        return " s"
    if metric == "memory_peak_resident":
        return " B"
    match = re.search(r"\[([^\]]+)\]", metric)
    if match is not None and match.group(1):
        return " " + match.group(1)
    return ""


def check_section(
    section: dict,
    expected_file: str,
    expected_version: str,
    expected_metric: str,
    commands: list[str],
    metric_values: dict[str, list[float]],
    label: str,
    display_commands: list[str] | None = None,
    check_welch: bool = True,
) -> None:
    assert section["file"] == expected_file, section["file"]
    assert section["schema"] == 2, section["schema"]
    assert section["version"] == expected_version, section["version"]
    assert section["metric"] == expected_metric, section["metric"]
    assert len(section["commands"]) == len(commands)
    reference = metric_values[commands[0]]
    suffix = summary_table_unit_suffix(expected_metric)
    for index, command_text in enumerate(commands):
        command = section["commands"][index]
        assert command["index"] == index + 1
        display_text = display_commands[index] if display_commands is not None else command_text
        assert command["command"] == display_text, (command["command"], display_text)
        fields = command["fields"]
        values = metric_values[command_text]
        summary = expected_summary(values)
        assert parse_int(fields, "Count") == summary["count"], label
        prefix = "%s mean %d" % (label, index + 1)
        assert_human_close(fields, "Mean", suffix, summary["mean"], prefix)
        assert_human_close(
            fields, "StdDev", suffix, summary["stddev"], "%s stddev %d" % (label, index + 1)
        )
        assert_human_close(
            fields, "Median", suffix, summary["median"], "%s median %d" % (label, index + 1)
        )
        assert_human_close(fields, "Min", suffix, summary["min"], "%s min %d" % (label, index + 1))
        assert_human_close(fields, "Max", suffix, summary["max"], "%s max %d" % (label, index + 1))
        assert parse_int(fields, "Outliers") == summary["outliers"], label
        if summary["ci_lower"] is None:
            assert fields["Ci95Lower"] == "N/A", fields
            assert fields["Ci95Upper"] == "N/A", fields
        else:
            assert_human_close(
                fields, "Ci95Lower", suffix, summary["ci_lower"],
                "%s ci lower %d" % (label, index + 1),
            )
            assert_human_close(
                fields, "Ci95Upper", suffix, summary["ci_upper"],
                "%s ci upper %d" % (label, index + 1),
            )
        if index == 0:
            assert "WelchT" not in fields
            assert "WelchDf" not in fields
            assert "WelchP" not in fields
            assert "CohensD" not in fields
        elif check_welch:
            welch = expected_welch(values, reference)
            d_value = expected_cohens_d(values, reference)
            if welch is None:
                assert fields["WelchT"] == "N/A", fields
                assert fields["WelchDf"] == "N/A", fields
                assert fields["WelchP"] == "N/A", fields
            else:
                assert_human_close(
                    fields, "WelchT", "", welch["t"],
                    "%s welch t %d" % (label, index + 1),
                )
                assert_human_close(
                    fields, "WelchDf", "", welch["df"],
                    "%s welch df %d" % (label, index + 1),
                )
                assert_human_close(
                    fields, "WelchP", "", welch["p"],
                    "%s welch p %d" % (label, index + 1),
                )
            if d_value is None:
                assert fields["CohensD"] == "N/A", fields
            else:
                assert_human_close(
                    fields, "CohensD", "", d_value,
                    "%s cohens d %d" % (label, index + 1),
                )


def check_no_percentiles(sections: list[dict], label: str) -> None:
    for section in sections:
        for command in section["commands"]:
            fields = command["fields"]
            assert not any(field in fields for field in PERCENTILE_FIELDS), (
                label,
                fields,
            )
            keys = list(fields.keys())
            assert keys[: len(SUMMARY_FIELD_ORDER)] == list(SUMMARY_FIELD_ORDER), (
                label,
                keys,
            )


def check_percentiles(
    command: dict, values: list[float], label: str, suffix: str = " s"
) -> None:
    fields = command["fields"]
    keys = list(fields.keys())
    summary_count = len(SUMMARY_FIELD_ORDER)
    assert keys[:summary_count] == list(SUMMARY_FIELD_ORDER), (label, keys)
    percentile_start = summary_count
    percentile_end = percentile_start + len(PERCENTILE_FIELDS)
    assert keys[percentile_start:percentile_end] == list(PERCENTILE_FIELDS), (
        label,
        keys,
    )
    expected = expected_percentiles(values)
    for field in PERCENTILE_FIELDS:
        assert_human_close(fields, field, suffix, expected[field], "%s %s" % (label, field))
    extra = keys[percentile_end:]
    if command["index"] == 1:
        assert extra == [], (label, keys)
    else:
        assert extra == list(WELCH_FIELD_ORDER), (label, keys)


def check_histogram_commands(
    parsed_commands, command_texts, values, bins, label, **kwargs
) -> None:
    for index, command_text in enumerate(command_texts):
        check_histogram(
            parsed_commands[index],
            values[command_text],
            bins,
            "%s %d" % (label, index + 1),
            **kwargs,
        )


def check_log_histogram_commands(
    parsed_commands, command_texts, values, bins, label, **kwargs
) -> None:
    for index, command_text in enumerate(command_texts):
        check_log_histogram(
            parsed_commands[index],
            values[command_text],
            bins,
            "%s %d" % (label, index + 1),
            **kwargs,
        )


def check_progression_commands(
    parsed_commands,
    command_texts,
    values,
    label,
    widths=None,
    width=None,
) -> None:
    for index, command_text in enumerate(command_texts):
        if widths is not None:
            command_width = widths[index]
        elif width == "default":
            command_width = default_moving_average_width(len(values[command_text]))
        else:
            command_width = width
        check_progression(
            parsed_commands[index],
            values[command_text],
            command_width,
            "%s %d" % (label, index + 1),
        )


def check_whisker_commands(parsed_commands, command_texts, values, label) -> None:
    for index, command_text in enumerate(command_texts):
        check_whisker(
            parsed_commands[index],
            values[command_text],
            "%s %d" % (label, index + 1),
        )


def check_percentiles_commands(
    parsed_commands, command_texts, values, label, suffix: str = " s"
) -> None:
    for index, command_text in enumerate(command_texts):
        check_percentiles(
            parsed_commands[index],
            values[command_text],
            "%s %d" % (label, index + 1),
            suffix,
        )


def command_cell_from_prefix(prefix: str) -> str:
    match = TABLE_COMMAND_RE.match(prefix.rstrip(" "))
    assert match is not None, prefix
    return "%s: %s" % (match.group(1), match.group(2) or "")


def render_filtered_table(command_cell: str, rows: list[tuple[str, str]]) -> list[str]:
    if not rows:
        return []
    def pad(text: str, width: int) -> str:
        return text + " " * (width - table_display_width(text))
    cw = max(table_display_width("Command"), table_display_width(command_cell))
    fw = max([table_display_width("Field")] + [table_display_width(f) for f, _ in rows])
    vw = max([table_display_width("Value")] + [table_display_width(v) for _, v in rows])
    rendered = [pad("Command", cw) + "  " + pad("Field", fw) + "  Value", "-" * cw + "  " + "-" * fw + "  " + "-" * vw]
    for index, (field, value) in enumerate(rows):
        rendered.append(pad(command_cell if index == 0 else "", cw) + "  " + pad(field, fw) + "  " + value)
    return rendered


def filter_table_rows(text: str, excluded: set[str]) -> str:
    lines = text.splitlines()
    result: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        header = TABLE_HEADER_RE.match(line)
        if header is not None and index + 1 < len(lines):
            separator = TABLE_SEPARATOR_RE.match(lines[index + 1])
            if separator is not None:
                command_width = len(separator.group(1))
                field_width = len(separator.group(2))
                value_width = len(separator.group(3))
                assert len(header.group(1)) == command_width - 5
                assert len(header.group(2)) == field_width - 3
                table = {
                    "command_width": command_width,
                    "field_width": field_width,
                    "value_width": value_width,
                }
                command_cell = None
                rows: list[tuple[str, str]] = []
                cursor = index + 2
                while cursor < len(lines):
                    candidate = lines[cursor]
                    if candidate == "" or TABLE_HEADER_RE.match(candidate):
                        break
                    if candidate.startswith(("File: ", "Schema: ", "Version: ", "Metric: ")):
                        break
                    try:
                        prefix, field, value = split_table_row(candidate, table)
                    except AssertionError:
                        break
                    if command_cell is None:
                        command_cell = command_cell_from_prefix(prefix)
                    else:
                        assert prefix.strip() == ""
                    if field not in excluded:
                        rows.append((field, value))
                    cursor += 1
                assert command_cell is not None
                result.extend(render_filtered_table(command_cell, rows))
                index = cursor
                continue
        result.append(line)
        index += 1
    return "\n".join(result) + ("\n" if text.endswith("\n") else "")


def without_percentile_lines(text: str) -> str:
    return filter_table_rows(text, set(PERCENTILE_FIELDS))


TIME_SUMMARY_FIELDS = {
    "Mean",
    "StdDev",
    "Median",
    "Min",
    "Max",
    "Ci95Lower",
    "Ci95Upper",
    "P_05",
    "P_25",
    "P_75",
    "P_95",
    "IQR",
}


def strip_time_summary_lines(text: str) -> str:
    return filter_table_rows(text, TIME_SUMMARY_FIELDS)


def parse_time_field(
    fields: dict, key: str, suffix: str, expected: float, label: str
) -> float:
    assert key in fields, key
    return parse_human_cell(fields[key], suffix, expected, label)


def check_time_unit_command(
    command: dict,
    values: list[float],
    milliseconds: bool,
    label: str,
    percentiles: bool = False,
) -> None:
    suffix = " ms" if milliseconds else " s"
    scale = 1000.0 if milliseconds else 1.0
    summary = expected_summary(values)
    fields = command["fields"]
    for field, summary_key in (
        ("Mean", "mean"),
        ("StdDev", "stddev"),
        ("Median", "median"),
        ("Min", "min"),
        ("Max", "max"),
    ):
        parse_time_field(
            fields, field, suffix, summary[summary_key] * scale, "%s %s" % (label, field)
        )
    if summary["ci_lower"] is None:
        assert fields["Ci95Lower"] == "N/A", (label, fields["Ci95Lower"])
        assert fields["Ci95Upper"] == "N/A", (label, fields["Ci95Upper"])
    else:
        parse_time_field(
            fields, "Ci95Lower", suffix, summary["ci_lower"] * scale, "%s Ci95Lower" % label
        )
        parse_time_field(
            fields, "Ci95Upper", suffix, summary["ci_upper"] * scale, "%s Ci95Upper" % label
        )
    if percentiles:
        expected = expected_percentiles(values)
        for field in PERCENTILE_FIELDS:
            parse_time_field(
                fields, field, suffix, expected[field] * scale, "%s %s" % (label, field)
            )


def file_summary_part(text: str) -> str:
    for marker in ("\nComparison (metric: ", "\nParametrized (parameter: "):
        if marker in text:
            return text.split(marker, 1)[0]
    return text


SUMMARY_JSON_REAL_RE = re.compile(r"^-?\d\.\d{16}E[+-]\d{3}$")
SUMMARY_TOP_KEYS = ["schema", "tool", "tool_version", "files"]
SUMMARY_FILE_KEYS = [
    "path",
    "schema_version",
    "version_provider",
    "version",
    "metric",
    "metric_label",
    "commands",
]
SUMMARY_COMMAND_KEYS = [
    "index",
    "display_name",
    "count",
    "mean",
    "stddev",
    "median",
    "min",
    "max",
    "ci95_lower",
    "ci95_upper",
    "outliers",
    "percentiles",
    "welch",
    "cohens_d",
]
SUMMARY_PERCENTILE_KEYS = ["p05", "p25", "p75", "p95", "iqr"]
SUMMARY_WELCH_KEYS = ["t", "df", "p"]


def load_summary_json(path: Path) -> tuple[bytes, dict]:
    raw = path.read_bytes()
    assert raw.endswith(b"\n"), path
    assert not raw.endswith(b"\n\n"), path
    assert b"\r" not in raw, path
    assert b"\t" not in raw, path
    text = raw.decode("utf-8")

    def parse_float(token: str) -> float:
        assert SUMMARY_JSON_REAL_RE.fullmatch(token), token
        return float(token)

    def reject_constant(token: str) -> None:
        raise AssertionError("non-finite JSON constant %s" % token)

    data = json.loads(text, parse_float=parse_float, parse_constant=reject_constant)
    for line in text.splitlines():
        stripped = line.lstrip(" ")
        indent = len(line) - len(stripped)
        assert indent % 2 == 0, line
    return raw, data


def check_summary_command(
    command: dict,
    index: int,
    display_name: str,
    values: list[float],
    reference_values: list[float],
    label: str,
) -> None:
    assert list(command.keys()) == SUMMARY_COMMAND_KEYS, label
    assert command["index"] == index, label
    assert command["display_name"] == display_name, label
    summary = expected_summary(values)
    assert command["count"] == summary["count"], label
    for key in ("mean", "stddev", "median", "min", "max"):
        assert_close(command[key], summary[key], "%s %s" % (label, key))
    assert command["outliers"] == summary["outliers"], label
    if summary["ci_lower"] is None:
        assert command["ci95_lower"] is None, label
        assert command["ci95_upper"] is None, label
    else:
        assert_close(command["ci95_lower"], summary["ci_lower"], label + " ci95_lower")
        assert_close(command["ci95_upper"], summary["ci_upper"], label + " ci95_upper")
    percentiles = expected_percentiles(values)
    assert list(command["percentiles"].keys()) == SUMMARY_PERCENTILE_KEYS, label
    for source_key, json_key in (
        ("P_05", "p05"),
        ("P_25", "p25"),
        ("P_75", "p75"),
        ("P_95", "p95"),
        ("IQR", "iqr"),
    ):
        assert_close(
            command["percentiles"][json_key],
            percentiles[source_key],
            "%s %s" % (label, json_key),
        )
    if index == 1:
        assert command["welch"] is None, label
        assert command["cohens_d"] is None, label
        return
    expected_welch_value = expected_welch(values, reference_values)
    if expected_welch_value is None:
        assert command["welch"] is None, label
    else:
        assert list(command["welch"].keys()) == SUMMARY_WELCH_KEYS, label
        for key in SUMMARY_WELCH_KEYS:
            assert_close(
                command["welch"][key],
                expected_welch_value[key],
                "%s welch %s" % (label, key),
            )
    expected_d = expected_cohens_d(values, reference_values)
    if expected_d is None:
        assert command["cohens_d"] is None, label
    else:
        assert_close(command["cohens_d"], expected_d, label + " cohens_d")


def check_summary_file(
    file_obj: dict,
    path: str,
    provider: str,
    version: str,
    metric: str,
    metric_label: str,
    command_specs: list[tuple[str, list[float]]],
    label: str,
) -> None:
    assert list(file_obj.keys()) == SUMMARY_FILE_KEYS, label
    assert file_obj["path"] == path, label
    assert file_obj["schema_version"] == 2 and isinstance(file_obj["schema_version"], int), label
    assert file_obj["version_provider"] == provider, label
    assert file_obj["version"] == version, label
    assert file_obj["metric"] == metric, label
    assert file_obj["metric_label"] == metric_label, label
    commands = file_obj["commands"]
    assert len(commands) == len(command_specs), label
    reference_values = command_specs[0][1]
    for index, (display_name, values) in enumerate(command_specs, start=1):
        check_summary_command(
            commands[index - 1],
            index,
            display_name,
            values,
            reference_values,
            "%s command %d" % (label, index),
        )


def main() -> int:
    binary = resolve_binary(sys.argv[1] if len(sys.argv) > 1 else None)
    assert binary.is_file(), "missing binary %s" % binary
    legacy_binary = resolve_binary(sys.argv[2]) if len(sys.argv) > 2 else None

    hyperfine_doc, hyperfine_commands, hyperfine_values = hyperfine_fixture()
    hyperfine_display = ["command-%d" % (index + 1) for index in range(len(hyperfine_commands))]
    hyperfart_doc, hyperfart_commands, hyperfart_values = hyperfart_fixture()

    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        hyperfine_path = root / "hyperfine.json"
        hyperfart_path = root / "hyperfart.json"
        write_json(hyperfine_path, hyperfine_doc, indent=2)
        write_json(hyperfart_path, hyperfart_doc, indent=2)

        progression_counts = [1, 4, 5, 9, 10]
        progression_commands = ["progress-%d" % count for count in progression_counts]
        progression_values = {
            command: [float(((index * 3) % 7) + 1) for index in range(count)]
            for command, count in zip(progression_commands, progression_counts)
        }
        progression_doc = make_document(
            [time_result(command, progression_values[command]) for command in progression_commands]
        )
        progression_path = root / "progression.json"
        write_json(progression_path, progression_doc, indent=2)

        whisker_fixtures = [
            ("whisker-1", [1.0, 2.0, 3.0, 4.0, 5.0]),
            ("whisker-2", [1.0, 2.0, 3.0, 4.0, 100.0]),
            ("whisker-3", [1.0, 2.0]),
            ("whisker-4", [5.0, 5.0]),
            ("whisker-5", [7.0]),
            ("whisker-6", [-5.0, -4.0, -3.0]),
            ("whisker-7", [1.0] * 32 + [100.0 + index for index in range(8)]),
        ]
        whisker_commands = [command for command, _ in whisker_fixtures]
        whisker_values = dict(whisker_fixtures)
        whisker_doc = make_document(
            [time_result(command, whisker_values[command]) for command in whisker_commands]
        )
        whisker_path = root / "whisker.json"
        write_json(whisker_path, whisker_doc, indent=2)
        shared_commands = ["shared-low", "shared-high"]
        shared_values = {
            "shared-low": [1.0, 2.0, 3.0, 4.0, 5.0],
            "shared-high": [10.0, 20.0, 30.0, 40.0, 100.0],
        }
        shared_doc = make_document(
            [time_result(command, shared_values[command]) for command in shared_commands]
        )
        shared_path = root / "shared-whisker.json"
        write_json(shared_path, shared_doc, indent=2)

        version_run = run_checked(binary, ["--version"])
        assert version_run.stdout == "hyperfart-plot 0.1.0\n", version_run.stdout
        assert version_run.stderr == "", version_run.stderr

        help_run = run_checked(binary, ["--help"])
        assert (
            "Usage: hyperfart-plot [--metric NAME] "
            "[--time-unit second|millisecond] [--bins N] [--min VALUE] "
            "[--max VALUE] [--histogram] [--log-count] [--progression] "
            "[-w N] "
            "[--moving-average-width N] [--no-moving-average] "
            "[--whisker] [--sort-by median] [--comparison] [--parametrized] "
            "[--log-x] [--log-y|--log-time] [--labels TEXT] "
            "[--benchmark-names TEXT] [--titles TEXT] "
            "[--reference-metrics] [--percentiles] "
            "[--title TEXT] [--summary-json FILE] [--svg FILE] [--html FILE] "
            "[--help] [--version] FILE..."
        ) in help_run.stdout
        for option in (
            "--metric",
            "--time-unit",
            "--bins",
            "--min VALUE",
            "--t-min VALUE",
            "--max VALUE",
            "--t-max VALUE",
            "--histogram",
            "--log-count",
            "--progression",
            "-w N",
            "--moving-average-width",
            "--no-moving-average",
            "--whisker",
            "--sort-by",
            "--comparison",
            "--parametrized",
            "--log-x",
            "--log-y",
            "--log-time",
            "--labels TEXT",
            "--benchmark-names TEXT",
            "--titles TEXT",
            "--reference-metrics",
            "--percentiles",
            "--title TEXT",
            "--summary-json",
            "--svg",
            "--html",
        ):
            assert option in help_run.stdout, option
        assert (
            "  --min VALUE, --t-min VALUE  histogram lower bound; bins span "
            "[VALUE, data maximum] and exclude samples below VALUE "
            "(default: data minimum)" in help_run.stdout
        )
        assert (
            "  --max VALUE, --t-max VALUE  histogram upper bound; bins span "
            "[data minimum, VALUE] and exclude samples above VALUE "
            "(default: data maximum)" in help_run.stdout
        )
        assert (
            "  -w N           moving-average window width, 1..10000 "
            "(default: samples/5)" in help_run.stdout
        )
        assert (
            "  --moving-average-width N  moving-average window width, "
            "1..10000 (default: samples/5)" in help_run.stdout
        )
        assert (
            "  --percentiles  print deterministic ASCII percentiles per command" in help_run.stdout
        )
        assert (
            "  --time-unit second|millisecond  convert time_* summary fields "
            "to seconds or milliseconds" in help_run.stdout
        )
        assert (
            "  --sort-by median  sort whisker panels by median "
            "(requires --whisker)" in help_run.stdout
        )
        assert (
            "  --title TEXT   set the SVG and HTML chart title "
            "(requires --svg or --html)" in help_run.stdout
        )
        assert (
            "  --summary-json FILE  write a deterministic summary JSON file "
            "to FILE" in help_run.stdout
        )
        assert "  --log-count    scale histogram bars by log(count + 1)" in help_run.stdout
        assert (
            "  --log-x        use a logarithmic parameter x axis "
            "(requires --parametrized)" in help_run.stdout
        )
        assert (
            "  --log-y, --log-time  use a logarithmic metric y axis "
            "(requires --parametrized)" in help_run.stdout
        )
        assert (
            "  --labels TEXT  comma-separated histogram and whisker labels "
            "(one per result)" in help_run.stdout
        )
        assert (
            "  --benchmark-names TEXT  comma-separated comparison file "
            "labels (one per file)" in help_run.stdout
        )
        assert (
            "  --titles TEXT  comma-separated parametrized file titles "
            "(one per file)" in help_run.stdout
        )
        assert (
            "  --reference-metrics  use reference metric labels, units, and "
            "MiB scaling (10 metrics)" in help_run.stdout
        )
        assert (
            "  --metric NAME  select NAME from every measurement; repeat for "
            "multiple metrics in command-line order (default: primary_metric)" in help_run.stdout
        )
        assert help_run.stderr == "", help_run.stderr

        check_usage_cases(
            binary,
            (
                ([], "missing files"),
                (["--bogus", str(hyperfine_path)], "unknown option"),
                (["--metric"], "missing metric value"),
            ),
            shape="label",
            stderr_contains="error:",
        )
        print("ok: help, version, and usage exit statuses")

        default_run, sections = run_sections(binary, [str(hyperfine_path)], 1, ok=True)
        check_section(
            sections[0],
            str(hyperfine_path),
            "hyperfine 2.0.0",
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            "hyperfine default metric",
            display_commands=hyperfine_display,
        )
        assert_same_stdout(binary, [str(hyperfine_path)], default_run)
        assert "start_time" not in default_run.stdout
        assert "platform" not in default_run.stdout
        assert "Histogram" not in default_run.stdout
        print("ok: hyperfine 2.0 default metric statistics, Welch, and N/A cases")

        explicit_run, explicit_sections = run_sections(binary, ["--metric", "memory_peak_resident", str(hyperfine_path)], 1)
        check_section(
            explicit_sections[0],
            str(hyperfine_path),
            "hyperfine 2.0.0",
            "memory_peak_resident",
            hyperfine_commands,
            hyperfine_values["memory_peak_resident"],
            "hyperfine explicit metric",
            display_commands=hyperfine_display,
        )
        assert_same_stdout(binary, ["--metric=memory_peak_resident", str(hyperfine_path)], explicit_run)
        print("ok: explicit --metric selection and equals form")

        _, hyperfart_sections = run_sections(binary, [str(hyperfart_path)], 1)
        check_section(
            hyperfart_sections[0],
            str(hyperfart_path),
            "hyperfart 0.1.0",
            "memory_peak_resident",
            hyperfart_commands,
            hyperfart_values["memory_peak_resident"],
            "hyperfart default metric",
        )
        _, hyperfart_time_sections = run_sections(binary, ["--metric", "time_wall_clock", str(hyperfart_path)], 1)
        check_section(
            hyperfart_time_sections[0],
            str(hyperfart_path),
            "hyperfart 0.1.0",
            "time_wall_clock",
            hyperfart_commands,
            hyperfart_values["time_wall_clock"],
            "hyperfart explicit metric",
        )
        print("ok: hyperfart schema 2 fixture and zero-variance N/A cases")

        multi_run, multi_sections = run_sections(binary, [str(hyperfine_path), str(hyperfart_path)], 2)
        check_section(
            multi_sections[0],
            str(hyperfine_path),
            "hyperfine 2.0.0",
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            "multi-file hyperfine section",
            display_commands=hyperfine_display,
        )
        check_section(
            multi_sections[1],
            str(hyperfart_path),
            "hyperfart 0.1.0",
            "memory_peak_resident",
            hyperfart_commands,
            hyperfart_values["memory_peak_resident"],
            "multi-file hyperfart section",
        )
        print("ok: per-file sections and within-file Welch comparisons")

        pct_help_run = assert_same_stdout(binary, ["--percentiles", "--help"], help_run)
        assert pct_help_run.stderr == ""

        expect_usage_error(
            binary,
            ["--percentiles", "--percentiles", str(hyperfine_path)],
            "percentiles duplicate",
            stderr_prefix=(
                "error: option '--percentiles' specified more than once\nUsage: hyperfart-plot "
            ),
            usage=None,
        )
        expect_usage_error(
            binary,
            ["--percentiles=1", str(hyperfine_path)],
            "percentiles equals",
            stderr_prefix="error: unknown option '--percentiles=1'\nUsage: hyperfart-plot ",
            usage=None,
        )

        for pct_default_sections, pct_label in (
            (sections, "default sections"),
            (explicit_sections, "explicit metric sections"),
            (hyperfart_sections, "hyperfart sections"),
            (multi_sections, "multi default sections"),
        ):
            check_no_percentiles(pct_default_sections, pct_label)

        pct_single, pct_single_sections = run_sections(binary, ["--percentiles", str(hyperfine_path)], 1, ok=True)
        check_percentiles_commands(
            pct_single_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], "percentiles hyperfine",
        )
        check_section(
            pct_single_sections[0],
            str(hyperfine_path),
            "hyperfine 2.0.0",
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            "percentiles hyperfine section",
            display_commands=hyperfine_display,
        )
        assert without_percentile_lines(pct_single.stdout) == (default_run.stdout)
        assert_same_stdout(binary, ["--percentiles", str(hyperfine_path)], pct_single)

        pct_multi, pct_multi_sections = run_sections(binary, ["--percentiles", str(hyperfine_path), str(hyperfart_path)], 2, ok=True)
        check_percentiles_commands(
            pct_multi_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], "percentiles multi hyperfine",
        )
        check_percentiles_commands(
            pct_multi_sections[1]["commands"], hyperfart_commands,
            hyperfart_values["memory_peak_resident"], "percentiles multi hyperfart",
            suffix=" B",
        )
        assert without_percentile_lines(pct_multi.stdout) == (multi_run.stdout)
        pct_order = [
            pct_multi.stdout.index("Outliers"),
            pct_multi.stdout.index("P_05"),
            pct_multi.stdout.index("P_25"),
            pct_multi.stdout.index("P_75"),
            pct_multi.stdout.index("P_95"),
            pct_multi.stdout.index("IQR"),
            pct_multi.stdout.index("WelchT"),
        ]
        assert pct_order == sorted(pct_order), pct_order
        assert_same_stdout(binary, ["--percentiles", str(hyperfine_path), str(hyperfart_path)], pct_multi)

        pct_metric, pct_metric_sections = run_sections(binary, ["--percentiles", "--metric", "memory_peak_resident", str(hyperfine_path)], 1)
        check_percentiles_commands(
            pct_metric_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["memory_peak_resident"], "percentiles metric",
            suffix=" B",
        )
        assert without_percentile_lines(pct_metric.stdout) == (explicit_run.stdout)

        _, pct_whisker_sections = run_sections(binary, ["--percentiles", str(whisker_path)], 1)
        check_percentiles_commands(
            pct_whisker_sections[0]["commands"], whisker_commands,
            whisker_values, "percentiles whisker",
        )
        pct_five = pct_whisker_sections[0]["commands"][0]["fields"]
        assert_human_close(pct_five, "P_05", " s", 1.2, "fixed five p05")
        assert_human_close(pct_five, "P_25", " s", 2.0, "fixed five p25")
        assert_human_close(pct_five, "P_75", " s", 4.0, "fixed five p75")
        assert_human_close(pct_five, "P_95", " s", 4.8, "fixed five p95")
        assert_human_close(pct_five, "IQR", " s", 2.0, "fixed five iqr")
        pct_two = pct_whisker_sections[0]["commands"][2]["fields"]
        assert_human_close(pct_two, "P_05", " s", 1.05, "fixed two p05")
        assert_human_close(pct_two, "P_25", " s", 1.25, "fixed two p25")
        assert_human_close(pct_two, "P_75", " s", 1.75, "fixed two p75")
        assert_human_close(pct_two, "P_95", " s", 1.95, "fixed two p95")
        assert_human_close(pct_two, "IQR", " s", 0.5, "fixed two iqr")
        pct_single_value = pct_whisker_sections[0]["commands"][4]["fields"]
        for pct_field in PERCENTILE_FIELDS[:-1]:
            assert_human_close(
                pct_single_value, pct_field, " s", 7.0, "fixed single %s" % pct_field
            )
        assert_human_close(pct_single_value, "IQR", " s", 0.0, "fixed single iqr")

        pct_chart_args = [
            "--histogram",
            "--progression",
            "--whisker",
            "--bins",
            "3",
            str(hyperfine_path),
        ]
        pct_chart_plain = run_checked(binary, pct_chart_args)
        pct_chart_with = run_ok(binary, ["--percentiles", *pct_chart_args])
        assert without_percentile_lines(pct_chart_with.stdout) == (pct_chart_plain.stdout)
        pct_chart_sections = parse_output(pct_chart_with.stdout)
        check_percentiles_commands(
            pct_chart_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], "percentiles charts",
        )

        pct_comp_commands = ["pct-one", "pct-two"]
        pct_comp_values = {
            "pct-one": ([1.0, 2.0, 3.0], [2.0, 4.0, 6.0]),
            "pct-two": ([10.0, 20.0, 30.0], [20.0, 40.0, 60.0]),
        }
        pct_comp_paths = [root / "pct-c1.json", root / "pct-c2.json"]
        for pct_file_index, pct_path in enumerate(pct_comp_paths):
            pct_doc = make_document(
                [
                    time_result(
                        pct_command, pct_comp_values[pct_command][pct_file_index]
                    )
                    for pct_command in pct_comp_commands
                ]
            )
            write_json(pct_path, pct_doc)
        pct_comp_args = ["--comparison", str(pct_comp_paths[0]), str(pct_comp_paths[1])]
        pct_comp_plain = run_checked(binary, pct_comp_args)
        pct_comp_with = run_ok(binary, ["--percentiles", *pct_comp_args])
        assert without_percentile_lines(pct_comp_with.stdout) == (pct_comp_plain.stdout)
        pct_comp_file_part, _, _ = split_comparison_output(pct_comp_with.stdout)
        pct_comp_sections = parse_sections(pct_comp_file_part, 2)
        for pct_file_index, pct_section in enumerate(pct_comp_sections):
            for pct_command_index, pct_command in enumerate(pct_comp_commands):
                check_percentiles(
                    pct_section["commands"][pct_command_index],
                    pct_comp_values[pct_command][pct_file_index],
                    "percentiles comparison %d %d" % (pct_file_index + 1, pct_command_index + 1),
                )

        pct_param_path = root / "pct-param.json"
        pct_param_doc = make_param_document(
            [
                make_param_result("pct-param-one", [1.0, 2.0, 3.0], "p", "1"),
                make_param_result("pct-param-two", [10.0, 20.0, 30.0], "p", "2"),
            ]
        )
        write_json(pct_param_path, pct_param_doc)
        pct_param_args = ["--parametrized", str(pct_param_path)]
        pct_param_plain = run_checked(binary, pct_param_args)
        pct_param_with = run_ok(binary, ["--percentiles", *pct_param_args])
        assert without_percentile_lines(pct_param_with.stdout) == (pct_param_plain.stdout)
        pct_param_file_part, _ = split_parametrized_output(pct_param_with.stdout)
        pct_param_sections = parse_output(pct_param_file_part)
        check_percentiles(
            pct_param_sections[0]["commands"][0],
            [1.0, 2.0, 3.0],
            "percentiles parametrized 1",
        )
        check_percentiles(
            pct_param_sections[0]["commands"][1],
            [10.0, 20.0, 30.0],
            "percentiles parametrized 2",
        )

        pct_svg_plain = root / "pct-histogram-plain.svg"
        pct_svg_with = root / "pct-histogram-with.svg"
        pct_svg_plain_run = run_checked(binary, ["--svg", str(pct_svg_plain), str(hyperfine_path)])
        pct_svg_with_run = assert_same_file_bytes(binary, ["--percentiles", "--svg", str(pct_svg_with), str(hyperfine_path)], pct_svg_with, pct_svg_plain, runner=run_ok)
        assert without_percentile_lines(pct_svg_with_run.stdout) == (pct_svg_plain_run.stdout)
        check_svg(
            pct_svg_with,
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            10,
            "percentiles histogram svg",
            display_commands=hyperfine_display,
        )

        pct_html_plain = root / "pct-histogram-plain.html"
        pct_html_with = root / "pct-histogram-with.html"
        pct_html_plain_run = run_checked(
            binary, ["--html", str(pct_html_plain), str(hyperfine_path)]
        )
        pct_html_with_run = assert_same_file_bytes(binary, ["--percentiles", "--html", str(pct_html_with), str(hyperfine_path)], pct_html_with, pct_html_plain, runner=run_ok)
        assert without_percentile_lines(pct_html_with_run.stdout) == (pct_html_plain_run.stdout)
        check_html_file(
            pct_html_with,
            pct_svg_with,
            "hyperfart-plot histogram: time_wall_clock",
            "percentiles histogram html",
        )

        pct_comp_svg_plain = root / "pct-comparison-plain.svg"
        pct_comp_svg_with = root / "pct-comparison-with.svg"
        pct_comp_svg_inputs = [str(pct_comp_paths[0]), str(pct_comp_paths[1])]
        pct_comp_svg_plain_run = run_checked(
            binary,
            ["--comparison", "--svg", str(pct_comp_svg_plain), *pct_comp_svg_inputs],
        )
        pct_comp_svg_with_run = assert_same_file_bytes(binary, plot_args(
                "--percentiles", "--comparison", "--svg", pct_comp_svg_with, *pct_comp_svg_inputs
            ), pct_comp_svg_with, pct_comp_svg_plain, runner=run_ok)
        assert without_percentile_lines(pct_comp_svg_with_run.stdout) == (
            pct_comp_svg_plain_run.stdout
        )
        pct_comp_svg_file_part, _, _ = split_comparison_output(pct_comp_svg_with_run.stdout)
        pct_comp_svg_sections = parse_sections(pct_comp_svg_file_part, 2)
        for pct_file_index, pct_section in enumerate(pct_comp_svg_sections):
            for pct_command_index, pct_command in enumerate(pct_comp_commands):
                check_percentiles(
                    pct_section["commands"][pct_command_index],
                    pct_comp_values[pct_command][pct_file_index],
                    "percentiles comparison svg %d %d"
                    % (pct_file_index + 1, pct_command_index + 1),
                )

        pct_comp_html_plain = root / "pct-comparison-plain.html"
        pct_comp_html_with = root / "pct-comparison-with.html"
        pct_comp_html_plain_run = run_checked(
            binary,
            ["--comparison", "--html", str(pct_comp_html_plain), *pct_comp_svg_inputs],
        )
        pct_comp_html_with_run = assert_same_file_bytes(binary, plot_args(
                "--percentiles", "--comparison", "--html", pct_comp_html_with, *pct_comp_svg_inputs
            ), pct_comp_html_with, pct_comp_html_plain, runner=run_ok)
        assert without_percentile_lines(pct_comp_html_with_run.stdout) == (
            pct_comp_html_plain_run.stdout
        )
        check_html_file(
            pct_comp_html_with,
            pct_comp_svg_with,
            "hyperfart-plot comparison: time_wall_clock",
            "percentiles comparison html",
        )
        print("ok: deterministic percentiles, ordering, and chart invariance")

        histogram_run, histogram_sections = run_sections(binary, ["--histogram", str(hyperfine_path)], 1, ok=True)
        check_histogram_commands(
            histogram_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], 10, "hyperfine histogram",
        )
        assert_same_stdout(binary, ["--histogram", str(hyperfine_path)], histogram_run)
        bins3_run = run_checked(binary, ["--histogram", "--bins", "3", str(hyperfine_path)])
        bins3_sections = parse_output(bins3_run.stdout)
        check_histogram_commands(
            bins3_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], 3, "hyperfine bins=3 histogram",
        )
        bins_equals_run = run_checked(binary, ["--histogram", "--bins=1", str(hyperfine_path)])
        bins_equals_sections = parse_output(bins_equals_run.stdout)
        check_histogram_commands(
            bins_equals_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], 1, "hyperfine bins=1 histogram",
        )
        _, multi_histogram_sections = run_sections(binary, ["--histogram", str(hyperfine_path), str(hyperfart_path)], 2)
        check_histogram_commands(
            multi_histogram_sections[1]["commands"], hyperfart_commands,
            hyperfart_values["memory_peak_resident"], 10, "hyperfart histogram",
        )
        print("ok: deterministic ASCII terminal histograms and --bins")

        progression_run, progression_sections = run_sections(binary, ["--progression", str(hyperfine_path)], 1, ok=True)
        check_progression_commands(
            progression_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], "hyperfine progression",
            width="default",
        )
        assert_same_stdout(binary, ["--progression", str(hyperfine_path)], progression_run)
        assert_same_stdout(
            binary, ["--progression", str(hyperfine_path)], progression_run, runner=run_ok
        )
        _, multi_progression_sections = run_sections(binary, ["--progression", str(hyperfine_path), str(hyperfart_path)], 2)
        check_progression_commands(
            multi_progression_sections[1]["commands"], hyperfart_commands,
            hyperfart_values["memory_peak_resident"], "hyperfart progression",
            width="default",
        )
        print("ok: deterministic ASCII progression charts, multiple files, env -i")

        default_width_run = run_checked(binary, ["--progression", str(progression_path)])
        default_width_sections = parse_output(default_width_run.stdout)
        expected_default_widths = [
            default_moving_average_width(count) for count in progression_counts
        ]
        assert expected_default_widths == [1, 1, 1, 1, 2], expected_default_widths
        check_progression_commands(
            default_width_sections[0]["commands"], progression_commands,
            progression_values, "default progression width",
            widths=expected_default_widths,
        )
        width_run = run_checked(
            binary,
            ["--progression", "--moving-average-width", "3", str(progression_path)],
        )
        width_sections = parse_output(width_run.stdout)
        check_progression_commands(
            width_sections[0]["commands"], progression_commands,
            progression_values, "width 3 progression", width=3,
        )
        width_equals_run = run_checked(
            binary, ["--progression", "--moving-average-width=1", str(progression_path)]
        )
        width_equals_sections = parse_output(width_equals_run.stdout)
        check_progression_commands(
            width_equals_sections[0]["commands"], progression_commands,
            progression_values, "width=1 progression", width=1,
        )
        no_average_run = run_checked(
            binary, ["--progression", "--no-moving-average", str(progression_path)]
        )
        no_average_sections = parse_output(no_average_run.stdout)
        check_progression_commands(
            no_average_sections[0]["commands"], progression_commands,
            progression_values, "no moving average progression",
        )
        override_run = run_checked(
            binary,
            plot_args(
                "--progression", "--no-moving-average", "--moving-average-width", "10000",
                progression_path
            )
        )
        override_sections = parse_output(override_run.stdout)
        check_progression_commands(
            override_sections[0]["commands"], progression_commands,
            progression_values, "no moving average overrides width",
        )
        print("ok: moving-average defaults, widths, and --no-moving-average")

        short_long_terminal = assert_same_stdout(binary, ["--progression", "--moving-average-width", "3", str(progression_path)], width_run)
        short_forms = (
            (["-w", "3"], "separate"),
            (["-w3"], "attached"),
            (["-w=3"], "equals"),
        )
        for short_args, label in short_forms:
            short_terminal = assert_same_stdout(binary, ["--progression", *short_args, str(progression_path)], short_long_terminal, label=label, runner=run_ok)
            assert_same_stdout(binary, ["--progression", *short_args, str(progression_path)], short_terminal, label=label)
            short_sections = parse_output(short_terminal.stdout)
            check_progression_commands(
                short_sections[0]["commands"], progression_commands,
                progression_values, "%s -w width 3 progression" % label, width=3,
            )

        short_long_svg = root / "short-long-width3.svg"
        short_long_html = root / "short-long-width3.html"
        short_long_svg_run = run_checked(
            binary,
            plot_args(
                "--progression", "--moving-average-width", "3", "--svg", short_long_svg,
                progression_path
            )
        )
        short_long_html_run = run_checked(
            binary,
            plot_args(
                "--progression", "--moving-average-width", "3", "--html", short_long_html,
                progression_path
            )
        )
        for short_args, label in short_forms:
            short_svg = root / ("short-%s-width3.svg" % label)
            assert_same_file_bytes(binary, plot_args("--progression", *short_args, "--svg", short_svg, progression_path), short_svg, short_long_svg, label=label, runner=run_ok, expected_stdout=short_long_svg_run.stdout)
            short_svg_repeat = root / ("short-%s-width3-repeat.svg" % label)
            assert_same_file_bytes(binary, plot_args(
                    "--progression", *short_args, "--svg", short_svg_repeat, progression_path
                ), short_svg_repeat, short_svg, label=label)
            short_html = root / ("short-%s-width3.html" % label)
            assert_same_file_bytes(binary, plot_args("--progression", *short_args, "--html", short_html, progression_path), short_html, short_long_html, label=label, runner=run_ok, expected_stdout=short_long_html_run.stdout)
            short_html_repeat = root / ("short-%s-width3-repeat.html" % label)
            assert_same_file_bytes(binary, plot_args(
                    "--progression", *short_args, "--html", short_html_repeat, progression_path
                ), short_html_repeat, short_html, label=label)
        print("ok: -w short forms match --moving-average-width terminal, SVG, and HTML")

        no_average_long = run_checked(
            binary,
            plot_args(
                "--progression", "--no-moving-average", "--moving-average-width", "3",
                progression_path
            )
        )
        for short_args, label in short_forms:
            no_average_short = assert_same_stdout(binary, plot_args("--progression", "--no-moving-average", *short_args, progression_path), no_average_long, label=label)
            no_average_sections = parse_output(no_average_short.stdout)
            check_progression_commands(
                no_average_sections[0]["commands"], progression_commands,
                progression_values, "%s no-average width 3 progression" % label,
            )
        print("ok: -w validates width and suppresses curve with --no-moving-average")

        default_short_terminal = run_ok(binary, ["--progression", "progression.json"], cwd=root)
        default_short_bytes = default_short_terminal.stdout.encode("utf-8")
        check_pinned_bytes(default_short_bytes, 5304, "4a976e39998707976ce564abd2b19540f4a6df181a4a0504799288e3f8f8a5eb", "default_short_bytes")
        default_short_svg = root / "inc5-default-progression.svg"
        run_checked(
            binary,
            ["--progression", "--svg", str(default_short_svg), str(progression_path)],
        )
        default_short_svg_bytes = default_short_svg.read_bytes()
        check_pinned_bytes(default_short_svg_bytes, 7598, "2c99ab3257a5da6ebdf0f60be614961e4f48a59bd3312fd69537cd265839c0b5", "default_short_svg_bytes")
        default_short_html = root / "inc5-default-progression.html"
        run_checked(
            binary,
            ["--progression", "--html", str(default_short_html), str(progression_path)],
        )
        default_short_html_bytes = default_short_html.read_bytes()
        check_pinned_bytes(default_short_html_bytes, 7712, "2b0221e457a0ae8e2ef2eb3e694551a23a3593574ba5f04d9670cafd7f297533", "default_short_html_bytes")
        print("ok: default progression terminal, SVG, and HTML bytes match pre-change output")

        short_error_cases = (
            (["-w", "3", str(progression_path)], "-w without progression"),
            ( ["--whisker", "-w", "3", str(hyperfine_path)], "-w with whisker without progression", ),
            ( ["--histogram", "-w3", str(hyperfine_path)], "-w attached with histogram without progression", ),
            (["--progression", "-w"], "-w missing value"),
            (["--progression", "-w=", str(progression_path)], "-w empty equals value"),
            (["--progression", "-w", "abc", str(progression_path)], "-w non-integer"),
            ( ["--progression", "-w3x", str(progression_path)], "-w attached non-integer", ),
            (["--progression", "-w", "-1", str(progression_path)], "-w negative"),
            (["--progression", "-w=0", str(progression_path)], "-w equals zero"),
            (["--progression", "-w", "10001", str(progression_path)], "-w over 10000"),
            (["--progression", "-w3", "-w4", str(progression_path)], "-w duplicate"),
            (['--progression', '-w', '3', '--moving-average-width', '4', str(progression_path)], '-w mixed duplicate long'),
            (['--progression', '--moving-average-width', '3', '-w=4', str(progression_path)], 'long mixed duplicate -w'),
            (
                [
                    "--progression",
                    "--no-moving-average",
                    "-w",
                    "0",
                    str(progression_path),
                ],
                "no-moving-average -w still validates width",
            ),
        )
        check_usage_cases(
            binary,
            short_error_cases,
            shape="label",
            stderr_prefix="error:",
            usage="Usage:",
        )
        print("ok: -w validation and progression requirement errors exit 2")

        whisker_run, whisker_sections = run_sections(binary, ["--whisker", str(whisker_path)], 1, ok=True)
        for index, command_text in enumerate(whisker_commands):
            command = whisker_sections[0]["commands"][index]
            assert "histogram" not in command, command_text
            assert "progression" not in command, command_text
            check_whisker(
                command,
                whisker_values[command_text],
                "whisker fixture %d" % (index + 1),
            )
        assert_same_stdout(binary, ["--whisker", str(whisker_path)], whisker_run)
        assert_same_stdout(
            binary, ["--whisker", str(whisker_path)], whisker_run, runner=run_ok
        )
        _, multi_whisker_sections = run_sections(binary, ["--whisker", str(hyperfine_path), str(hyperfart_path)], 2)
        check_whisker_commands(
            multi_whisker_sections[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], "multi-file hyperfine whisker",
        )
        check_whisker_commands(
            multi_whisker_sections[1]["commands"], hyperfart_commands,
            hyperfart_values["memory_peak_resident"], "multi-file hyperfart whisker",
        )
        print("ok: deterministic ASCII whisker charts, fixtures, fliers, multiple files, env -i")

        sorted_whisker_commands = [
            "whisker-6",
            "whisker-7",
            "whisker-3",
            "whisker-1",
            "whisker-2",
            "whisker-4",
            "whisker-5",
        ]
        sorted_whisker_indices = [6, 7, 3, 1, 2, 4, 5]
        sorted_whisker_run, sorted_sections = run_sections(binary, ["--whisker", "--sort-by", "median", str(whisker_path)], 1, ok=True)
        sorted_section = sorted_sections[0]
        assert [command["command"] for command in sorted_section["commands"]] == (whisker_commands)
        for index, command in enumerate(sorted_section["commands"]):
            assert command["index"] == index + 1, command["index"]
        check_whisker_commands(
            sorted_section["commands"], whisker_commands, whisker_values,
            "sorted whisker fixture",
        )
        summary_lines = re.findall(
            r"(?m)^(\d+): (.*?)  +Count  ", sorted_whisker_run.stdout
        )
        assert summary_lines == [
            (str(index + 1), command_text) for index, command_text in enumerate(whisker_commands)
        ], summary_lines
        sorted_whisker_headers = re.findall(
            r"(?m)^  Whisker for Command (\d+) \(samples=(\d+)\):$",
            sorted_whisker_run.stdout,
        )
        assert [int(index) for index, _ in sorted_whisker_headers] == (sorted_whisker_indices), (
            sorted_whisker_headers
        )
        assert [int(samples) for _, samples in sorted_whisker_headers] == [
            len(whisker_values[whisker_commands[index - 1]]) for index in sorted_whisker_indices
        ], sorted_whisker_headers
        assert sorted_whisker_run.stdout.rfind("\nCommand ") < (
            sorted_whisker_run.stdout.find("  Whisker for Command ")
        )
        assert_same_stdout(binary, ["--whisker", "--sort-by=median", str(whisker_path)], sorted_whisker_run, runner=run_ok)
        assert_same_stdout(binary, ["--whisker", "--sort-by", "median", str(whisker_path)], sorted_whisker_run)

        sorted_whisker_svg = root / "sorted-whisker.svg"
        sorted_svg_run = assert_same_stdout(binary, plot_args("--whisker", "--sort-by", "median", "--svg", sorted_whisker_svg, whisker_path), sorted_whisker_run, runner=run_ok)
        check_whisker_svg(
            sorted_whisker_svg,
            "time_wall_clock",
            sorted_whisker_commands,
            whisker_values,
            "sorted whisker svg",
        )
        sorted_whisker_svg_equals = root / "sorted-whisker-equals.svg"
        assert_same_file_bytes(binary, plot_args(
                "--whisker", "--sort-by=median", "--svg", sorted_whisker_svg_equals, whisker_path
            ), sorted_whisker_svg_equals, sorted_whisker_svg, runner=run_ok, expected_stdout=sorted_svg_run.stdout)
        sorted_whisker_svg_repeat = root / "sorted-whisker-repeat.svg"
        assert_same_file_bytes(binary, plot_args(
                "--whisker", "--sort-by", "median", "--svg", sorted_whisker_svg_repeat, whisker_path
            ), sorted_whisker_svg_repeat, sorted_whisker_svg, expected_stdout=sorted_svg_run.stdout)

        sorted_whisker_html = root / "sorted-whisker.html"
        sorted_html_run = assert_same_stdout(binary, plot_args(
                "--whisker", "--sort-by", "median", "--html", sorted_whisker_html, whisker_path
            ), sorted_whisker_run, runner=run_ok)
        check_html_file(
            sorted_whisker_html,
            sorted_whisker_svg,
            "hyperfart-plot whisker: time_wall_clock",
            "sorted whisker html",
        )
        sorted_whisker_html_equals = root / "sorted-whisker-equals.html"
        assert_same_file_bytes(binary, plot_args(
                "--whisker", "--sort-by=median", "--html", sorted_whisker_html_equals, whisker_path
            ), sorted_whisker_html_equals, sorted_whisker_html, runner=run_ok, expected_stdout=sorted_html_run.stdout)
        sorted_whisker_html_repeat = root / "sorted-whisker-repeat.html"
        assert_same_file_bytes(binary, plot_args(
                "--whisker", "--sort-by", "median", "--html", sorted_whisker_html_repeat,
                whisker_path
            ), sorted_whisker_html_repeat, sorted_whisker_html, expected_stdout=sorted_html_run.stdout)
        print(
            "ok: --sort-by median orders whisker terminal, SVG, and HTML "
            "panels stably with equals form and repeat determinism"
        )

        default_whisker_cases = (
            ( ["--whisker", "whisker.json"], None, None, None, "default whisker terminal", ),
            (
                ["--whisker", "--svg", "sort-default-whisker.svg", "whisker.json"],
                root / "sort-default-whisker.svg",
                DEFAULT_WHISKER_SVG_SHA256,
                DEFAULT_WHISKER_SVG_SIZE,
                "default whisker svg",
            ),
            (
                ["--whisker", "--html", "sort-default-whisker.html", "whisker.json"],
                root / "sort-default-whisker.html",
                DEFAULT_WHISKER_HTML_SHA256,
                DEFAULT_WHISKER_HTML_SIZE,
                "default whisker html",
            ),
        )
        for args, target, file_sha256, file_size, label in default_whisker_cases:
            default_run = run_ok(binary, args, cwd=root, label=label)
            terminal_bytes = default_run.stdout.encode("utf-8")
            assert len(terminal_bytes) == DEFAULT_WHISKER_TERMINAL_SIZE, label
            normalized_terminal = TERMINAL_FLOAT_RE.sub(b"<FLOAT>", terminal_bytes)
            assert len(normalized_terminal) == (DEFAULT_WHISKER_TERMINAL_NORMALIZED_SIZE), label
            assert (
                hashlib.sha256(normalized_terminal).hexdigest()
                == DEFAULT_WHISKER_TERMINAL_NORMALIZED_SHA256
            ), label
            if target is not None:
                data = target.read_bytes()
                assert len(data) == file_size, (label, len(data), file_size)
                assert hashlib.sha256(data).hexdigest() == file_sha256, label
        print(
            "ok: default --whisker terminal layout, SVG, and HTML bytes match pre-change reference"
        )

        sort_error_cases = (
            (["--whisker", "--sort-by"], "sort missing", None),
            (["--whisker", "--sort-by=", str(whisker_path)], "sort empty", None),
            ( ["--whisker", "--sort-by", "mean", str(whisker_path)], "sort invalid", None, ),
            ( ["--whisker", "--sort-by", "Median", str(whisker_path)], "sort case sensitive", None, ),
            (['--whisker', '--sort-by', 'median', '--sort-by', 'median', str(whisker_path)], 'sort duplicate', None),
            (['--whisker', '--sort-by=median', '--sort-by', 'median', str(whisker_path)], 'sort equals duplicate', None),
            (["--sort-by", "median", str(whisker_path)], "sort without whisker", None),
            ( ["--sort-by=median", str(whisker_path)], "sort equals without whisker", None, ),
            (
                [
                    "--sort-by",
                    "median",
                    "--svg",
                    str(root / "sort-no-whisker.svg"),
                    str(whisker_path),
                ],
                "sort svg without whisker",
                root / "sort-no-whisker.svg",
            ),
            (
                [
                    "--whisker",
                    "--sort-by",
                    "median",
                    "--svg",
                    str(root / "sort-conflict.svg"),
                    "--histogram",
                    str(whisker_path),
                ],
                "sort selector conflict",
                root / "sort-conflict.svg",
            ),
            (
                [
                    "--whisker",
                    "--sort-by=",
                    "--svg",
                    str(root / "sort-empty.svg"),
                    str(whisker_path),
                ],
                "sort empty svg",
                root / "sort-empty.svg",
            ),
        )
        check_usage_cases(
            binary,
            sort_error_cases,
            cwd=root,
            shape="target",
            stderr_prefix="error: ",
            usage="Usage: ",
        )
        print("ok: --sort-by validation errors exit 2 without output files")

        sorted_hist_run, sorted_hist_sections = run_sections(binary, ["--histogram", "--whisker", "--sort-by", "median", str(whisker_path)], 1, ok=True)
        assert [
            command["command"] for command in sorted_hist_sections[0]["commands"]
        ] == whisker_commands
        check_histogram_commands(
            sorted_hist_sections[0]["commands"], whisker_commands, whisker_values, 10,
            "sorted whisker histogram",
        )
        check_whisker_commands(
            sorted_hist_sections[0]["commands"], whisker_commands, whisker_values,
            "sorted hist whisker",
        )
        sorted_hist_headers = re.findall(
            r"(?m)^  Histogram for Command (\d+) "
            r"\(bins=\d+, samples=\d+\):$",
            sorted_hist_run.stdout,
        )
        assert [int(index) for index in sorted_hist_headers] == list(
            range(1, len(whisker_commands) + 1)
        ), sorted_hist_headers
        sorted_hist_whisker_headers = re.findall(
            r"(?m)^  Whisker for Command (\d+) \(samples=\d+\):$",
            sorted_hist_run.stdout,
        )
        assert [int(index) for index in sorted_hist_whisker_headers] == (sorted_whisker_indices)
        assert sorted_hist_run.stdout.rfind("  Histogram for Command ") < (
            sorted_hist_run.stdout.find("  Whisker for Command ")
        )

        comparison_sorted_run = run_ok(
            binary,
            plot_args(
                "--whisker", "--comparison", "--sort-by", "median", whisker_path, whisker_path
            )
        )
        comparison_default_run = run_checked(
            binary, ["--comparison", str(whisker_path), str(whisker_path)]
        )
        sorted_file_part, sorted_comp_text, _ = split_comparison_output(
            comparison_sorted_run.stdout
        )
        _, default_comp_text, _ = split_comparison_output(comparison_default_run.stdout)
        assert sorted_comp_text == default_comp_text
        sorted_comparison_sections = parse_sections(sorted_file_part, 2)
        for section in sorted_comparison_sections:
            assert [command["command"] for command in section["commands"]] == (whisker_commands)
            check_whisker_commands(
                section["commands"], whisker_commands, whisker_values,
                "sorted comparison whisker",
            )
        assert comparison_sorted_run.stdout.rfind(
            "  Whisker for Command "
        ) < comparison_sorted_run.stdout.index("\nComparison (metric: ")
        print(
            "ok: --sort-by median preserves histogram order and comparison "
            "output outside whisker order"
        )

        both_run, both_sections = run_sections(binary, ["--histogram", "--progression", "--bins", "3", str(hyperfine_path)], 1)
        for index, command_text in enumerate(hyperfine_commands):
            values = hyperfine_values["time_wall_clock"][command_text]
            check_histogram(
                both_sections[0]["commands"][index],
                values,
                3,
                "combined histogram %d" % (index + 1),
            )
            check_progression(
                both_sections[0]["commands"][index],
                values,
                default_moving_average_width(len(values)),
                "combined progression %d" % (index + 1),
            )
            hist_marker = "  Histogram for Command %d " % (index + 1)
            prog_marker = "  Progression for Command %d:" % (index + 1)
            assert both_run.stdout.index(hist_marker) < both_run.stdout.index(prog_marker)
            if index + 1 < len(hyperfine_commands):
                next_command = "\n%d: " % (index + 2)
                assert both_run.stdout.index(prog_marker) < both_run.stdout.index(next_command)
        print("ok: histogram prints before progression per command")

        all_charts_run, all_charts_sections = run_sections(binary, plot_args("--histogram", "--progression", "--whisker", "--bins", "3", hyperfine_path), 1)
        for index, command_text in enumerate(hyperfine_commands):
            values = hyperfine_values["time_wall_clock"][command_text]
            command = all_charts_sections[0]["commands"][index]
            check_histogram(command, values, 3, "all charts histogram %d" % (index + 1))
            check_progression(
                command,
                values,
                default_moving_average_width(len(values)),
                "all charts progression %d" % (index + 1),
            )
            check_whisker(command, values, "all charts whisker %d" % (index + 1))
            hist_marker = "  Histogram for Command %d " % (index + 1)
            prog_marker = "  Progression for Command %d:" % (index + 1)
            whisk_marker = "  Whisker for Command %d " % (index + 1)
            assert all_charts_run.stdout.index(hist_marker) < (
                all_charts_run.stdout.index(prog_marker)
            )
            assert all_charts_run.stdout.index(prog_marker) < (
                all_charts_run.stdout.index(whisk_marker)
            )
            if index + 1 < len(hyperfine_commands):
                next_command = "\n%d: " % (index + 2)
                assert all_charts_run.stdout.index(whisk_marker) < (
                    all_charts_run.stdout.index(next_command)
                )
        print("ok: histogram, progression, and whisker print in order per command")

        svg_path = root / "histogram.svg"
        svg_run, svg_sections = run_sections(binary, ["--svg", str(svg_path), str(hyperfine_path)], 1, ok=True)
        check_svg(
            svg_path,
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            10,
            "hyperfine svg",
            display_commands=hyperfine_display,
        )
        svg_repeat_path = root / "histogram-repeat.svg"
        svg_repeat_run = assert_same_file_bytes(binary, ["--svg", str(svg_repeat_path), str(hyperfine_path)], svg_repeat_path, svg_path)
        run_checked(
            binary,
            ["--bins=3", "--svg=" + str(root / "histogram-3.svg"), str(hyperfine_path)],
        )
        check_svg(
            root / "histogram-3.svg",
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            3,
            "hyperfine svg bins=3",
            display_commands=hyperfine_display,
        )
        svg_hist_run = run_checked(
            binary,
            ["--histogram", "--svg", str(root / "both.svg"), str(hyperfine_path)],
        )
        assert "Histogram for Command 1" in svg_hist_run.stdout
        assert (root / "both.svg").is_file()
        special_doc = time_document([("echo 'a' & <b> \"c\"", [1.0, 2.0])])
        special_path = root / "special.json"
        write_json(special_path, special_doc)
        special_svg = root / "special.svg"
        run_checked(binary, ["--svg", str(special_svg), str(special_path)])
        special_raw = special_svg.read_text(encoding="utf-8")
        for escaped in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
            assert escaped in special_raw, escaped
        check_svg(
            special_svg,
            "time_wall_clock",
            ["echo 'a' & <b> \"c\""],
            {"echo 'a' & <b> \"c\"": [1.0, 2.0]},
            10,
            "special xml svg",
        )
        print("ok: self-contained deterministic SVG histogram and XML escaping")

        equal_values = [3.0, 3.0, 3.0]
        equal_path = root / "hist-equal.json"
        write_json(equal_path, time_document([("equal", equal_values)]))
        equal_linear_svg = root / "hist-equal.svg"
        run_checked(binary, ["--svg", str(equal_linear_svg), str(equal_path)])
        check_svg(
            equal_linear_svg,
            "time_wall_clock",
            ["equal"],
            {"equal": equal_values},
            10,
            "histogram svg all-equal",
        )
        equal_log_svg = root / "hist-equal-log.svg"
        run_checked(
            binary, ["--log-count", "--svg", str(equal_log_svg), str(equal_path)]
        )
        check_log_svg(
            equal_log_svg,
            "time_wall_clock",
            ["equal"],
            {"equal": equal_values},
            10,
            "log histogram svg all-equal",
        )
        zero_values = [1.0, 2.0]
        zero_path = root / "hist-zero.json"
        write_json(zero_path, time_document([("zero", zero_values)]))
        zero_svg = root / "hist-zero.svg"
        run_checked(
            binary,
            [
                "--min", "10", "--max", "20", "--bins", "2",
                "--svg", str(zero_svg), str(zero_path),
            ],
        )
        zero_text = check_svg(
            zero_svg,
            "time_wall_clock",
            ["zero"],
            {"zero": zero_values},
            2,
            "histogram svg zero range",
            lower=10.0,
            upper=20.0,
        )
        assert zero_text.count('text-anchor="end">0</text>') == 1, zero_text
        assert 'font-size="9"' not in zero_text, zero_text
        zero_log_svg = root / "hist-zero-log.svg"
        run_checked(
            binary,
            [
                "--log-count", "--min", "10", "--max", "20", "--bins", "2",
                "--svg", str(zero_log_svg), str(zero_path),
            ],
        )
        check_log_svg(
            zero_log_svg,
            "time_wall_clock",
            ["zero"],
            {"zero": zero_values},
            2,
            "log histogram svg zero range",
            lower=10.0,
            upper=20.0,
        )
        dense_values = [float(index) / 100.0 for index in range(100)]
        dense_path = root / "hist-dense.json"
        write_json(dense_path, time_document([("dense", dense_values)]))
        dense_svg = root / "hist-dense.svg"
        run_checked(
            binary, ["--bins", "100", "--svg", str(dense_svg), str(dense_path)]
        )
        dense_text = check_svg(
            dense_svg,
            "time_wall_clock",
            ["dense"],
            {"dense": dense_values},
            100,
            "histogram svg dense bins",
        )
        dense_labels = dense_text.count(
            'font-size="9" fill="#000000" text-anchor="middle"'
        )
        dense_bars = dense_text.count('fill="#4c72b0"')
        assert 0 < dense_labels < dense_bars, (dense_labels, dense_bars)
        huge_values = [1e12, 1e12 + 1.0]
        huge_path = root / "hist-huge.json"
        write_json(huge_path, time_document([("huge", huge_values)]))
        huge_svg = root / "hist-huge.svg"
        run_checked(binary, ["--svg", str(huge_svg), str(huge_path)])
        huge_text = check_svg(
            huge_svg,
            "time_wall_clock",
            ["huge"],
            {"huge": huge_values},
            10,
            "histogram svg huge ticks",
        )
        assert 'text-anchor="start">1000000000000 s</text>' in huge_text
        assert 'text-anchor="end">1000000000001 s</text>' in huge_text
        huge_memory_path = root / "hist-huge-memory.json"
        write_json(
            huge_memory_path,
            time_document(
                [("huge-memory", huge_values)],
                metric="memory_peak_resident",
                unit="byte",
            ),
        )
        huge_memory_svg = root / "hist-huge-memory.svg"
        run_checked(
            binary, ["--svg", str(huge_memory_svg), str(huge_memory_path)]
        )
        huge_memory_text = check_svg(
            huge_memory_svg,
            "memory_peak_resident",
            ["huge-memory"],
            {"huge-memory": huge_values},
            10,
            "histogram svg huge memory ticks",
        )
        assert 'text-anchor="start">1000000000000 B</text>' in huge_memory_text
        assert 'text-anchor="end">1000000000001 B</text>' in huge_memory_text
        wide_values = [1e100, 2e100]
        wide_path = root / "hist-wide.json"
        write_json(wide_path, time_document([("wide", wide_values)]))
        wide_svg = root / "hist-wide.svg"
        run_checked(binary, ["--svg", str(wide_svg), str(wide_path)])
        wide_text = wide_svg.read_text(encoding="utf-8")
        check_svg_geometry(wide_text, "histogram svg wide ticks")
        wide_root, wide_ns = parse_svg(wide_text, "histogram svg wide ticks")
        wide_x_ticks = [
            element
            for element in wide_root.iter(wide_ns + "text")
            if element.attrib.get("font-size") == "10"
            and element.attrib.get("y") == "236"
        ]
        assert len(wide_x_ticks) == 1, wide_text
        assert wide_x_ticks[0].attrib["x"] == "40"
        assert wide_x_ticks[0].attrib["text-anchor"] == "start"
        assert wide_x_ticks[0].text == expected_tick_label(1e100, "time_wall_clock")
        wide_texts = [element.text or "" for element in wide_root.iter(wide_ns + "text")]
        assert expected_tick_label(2e100, "time_wall_clock") not in wide_texts
        single_wide_values = [1e300, 2e300]
        single_wide_path = root / "hist-single-wide.json"
        write_json(
            single_wide_path, time_document([("single-wide", single_wide_values)])
        )
        single_wide_svg = root / "hist-single-wide.svg"
        run_checked(
            binary, ["--svg", str(single_wide_svg), str(single_wide_path)]
        )
        single_wide_text = single_wide_svg.read_text(encoding="utf-8")
        check_svg_geometry(single_wide_text, "histogram svg single-wide ticks")
        single_wide_root, single_wide_ns = parse_svg(
            single_wide_text, "histogram svg single-wide ticks"
        )
        single_wide_ticks = [
            element
            for element in single_wide_root.iter(single_wide_ns + "text")
            if element.attrib.get("font-size") == "10"
            and element.attrib.get("y") == "236"
        ]
        assert single_wide_ticks == [], single_wide_text
        print(
            "ok: histogram SVG tick, count, dense, huge, and wide-label geometry"
        )

        progression_svg_path = root / "progression.svg"
        _, progression_svg_terminal = run_sections(binary, ["--progression", "--svg", str(progression_svg_path), str(hyperfine_path)], 1, ok=True)
        check_progression_commands(
            progression_svg_terminal[0]["commands"], hyperfine_commands,
            hyperfine_values["time_wall_clock"], "progression svg terminal",
            width="default",
        )
        progression_svg_widths = [
            default_moving_average_width(len(hyperfine_values["time_wall_clock"][command]))
            for command in hyperfine_commands
        ]
        check_progression_svg(
            progression_svg_path,
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            progression_svg_widths,
            "hyperfine progression svg",
            display_commands=hyperfine_display,
        )
        progression_svg_repeat = root / "progression-repeat.svg"
        assert_same_file_bytes(binary, plot_args("--progression", "--svg", progression_svg_repeat, hyperfine_path), progression_svg_repeat, progression_svg_path)
        progression_svg_no_average = root / "progression-no-average.svg"
        run_checked(
            binary,
            plot_args(
                "--progression", "--no-moving-average", "--svg", progression_svg_no_average,
                hyperfine_path
            )
        )
        no_average_svg_text = check_progression_svg(
            progression_svg_no_average,
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            [None] * len(hyperfine_commands),
            "hyperfine progression svg no average",
            display_commands=hyperfine_display,
        )
        assert "<polyline" not in no_average_svg_text
        special_progression_svg = root / "special-progression.svg"
        run_checked(
            binary,
            ["--progression", "--svg", str(special_progression_svg), str(special_path)],
        )
        special_progression_text = check_progression_svg(
            special_progression_svg,
            "time_wall_clock",
            ["echo 'a' & <b> \"c\""],
            {"echo 'a' & <b> \"c\"": [1.0, 2.0]},
            [1],
            "special progression svg",
        )
        for escaped in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
            assert escaped in special_progression_text, escaped
        print("ok: self-contained deterministic SVG progression and escaping")

        whisker_svg_path = root / "whisker.svg"
        whisker_svg_run, whisker_svg_terminal = run_sections(binary, ["--whisker", "--svg", str(whisker_svg_path), str(whisker_path)], 1, ok=True)
        for index, command_text in enumerate(whisker_commands):
            command = whisker_svg_terminal[0]["commands"][index]
            assert "histogram" not in command, command_text
            assert "progression" not in command, command_text
        check_whisker_commands(
            whisker_svg_terminal[0]["commands"], whisker_commands, whisker_values,
            "whisker svg terminal",
        )
        check_whisker_svg(
            whisker_svg_path,
            "time_wall_clock",
            whisker_commands,
            whisker_values,
            "whisker svg",
        )
        whisker_svg_repeat = root / "whisker-repeat.svg"
        whisker_svg_repeat_run = assert_same_file_bytes(binary, ["--whisker", "--svg", str(whisker_svg_repeat), str(whisker_path)], whisker_svg_repeat, whisker_svg_path)
        assert whisker_svg_repeat_run.stdout == whisker_svg_run.stdout

        shared_svg_path = root / "shared-whisker.svg"
        run_checked( binary, ["--whisker", "--svg", str(shared_svg_path), str(shared_path)] )
        shared_svg_text = check_whisker_svg(
            shared_svg_path,
            "time_wall_clock",
            shared_commands,
            shared_values,
            "shared-scale whisker svg",
        )
        shared_root = ET.fromstring(shared_svg_text)
        namespace = "{http://www.w3.org/2000/svg}"
        box_rects = [
            rect
            for rect in shared_root.findall(".//" + namespace + "rect")
            if rect.attrib.get("x") == "320"
        ]
        assert len(box_rects) == 2, len(box_rects)
        assert box_rects[0].attrib["y"] == "244", box_rects[0].attrib
        assert box_rects[0].attrib["height"] == "6", box_rects[0].attrib
        assert box_rects[1].attrib["y"] == "451", box_rects[1].attrib
        assert box_rects[1].attrib["height"] == "20", box_rects[1].attrib
        median_lines = [
            line
            for line in shared_root.findall(".//" + namespace + "line")
            if line.attrib.get("stroke") == "#000000"
        ]
        assert len(median_lines) == 2, len(median_lines)
        assert median_lines[0].attrib["y1"] == "248", median_lines[0].attrib
        assert median_lines[1].attrib["y1"] == "461", median_lines[1].attrib
        flier_circles = shared_root.findall(".//" + namespace + "circle")
        assert len(flier_circles) == 1, len(flier_circles)
        assert flier_circles[0].attrib["cy"] == "390", flier_circles[0].attrib
        print("ok: self-contained deterministic SVG whisker and shared scale")

        custom_whisker_cases = (
            (
                "tight-iqr",
                "time_wall_clock",
                "second",
                {
                    "tight-a": [0.0, 10.0, 10.1, 10.2, 10.3, 100.0],
                    "tight-b": [0.0, 20.0, 20.1, 20.2, 20.3, 100.0],
                },
            ),
            (
                "all-equal",
                "time_wall_clock",
                "second",
                {"equal-a": [5.0, 5.0], "equal-b": [5.0]},
            ),
            (
                "huge-1e100",
                "time_wall_clock",
                "second",
                {"huge-1e100": [1e100, 2e100, 6e100, 10e100]},
            ),
            (
                "huge-1e300",
                "time_wall_clock",
                "second",
                {"huge-1e300": [1e300, 2e300, 6e300, 10e300]},
            ),
            (
                "close-fliers",
                "time_wall_clock",
                "second",
                {"close": [0.0, 1.0, 50.0, 50.0, 50.0, 50.0, 50.0, 99.0, 100.0]},
            ),
        )
        for name, metric, unit, fixture_values in custom_whisker_cases:
            fixture_path = root / (name + ".json")
            write_json(
                fixture_path,
                make_document(
                    [
                        time_result(command, samples, metric=metric, unit=unit)
                        for command, samples in fixture_values.items()
                    ],
                    metric=metric,
                ),
                indent=2,
            )
            fixture_svg = root / (name + ".svg")
            run_checked(binary, ["--whisker", "--svg", str(fixture_svg), str(fixture_path)])
            fixture_text = check_whisker_svg(
                fixture_svg, metric, list(fixture_values), fixture_values, name + " whisker svg"
            )
            fixture_repeat = root / (name + "-repeat.svg")
            assert_same_file_bytes(
                binary,
                ["--whisker", "--svg", str(fixture_repeat), str(fixture_path)],
                fixture_repeat,
                fixture_svg,
            )
            if name == "close-fliers":
                close_root = ET.fromstring(fixture_text)
                cx_values = [circle.attrib["cx"] for circle in close_root.iter(namespace + "circle")]
                assert cx_values == ["400", "410", "390", "400"], cx_values
        print("ok: whisker SVG tight IQR, zero span, huge magnitude, and flier spread fixtures")

        reference_whisker_cases = (
            (
                "reference-time-whisker",
                "time_wall_clock",
                "Wall-clock time [s]",
                "second",
                [1.0, 2.0, 3.0, 4.0, 5.0],
                [1.0, 2.0, 3.0, 4.0, 5.0],
            ),
            (
                "reference-memory-whisker",
                "memory_peak_resident",
                "Peak resident memory [MiB]",
                "byte",
                [1048576.0 * index for index in range(1, 6)],
                [1.0, 2.0, 3.0, 4.0, 5.0],
            ),
            (
                "reference-counter-whisker",
                "cpu_cycles",
                "CPU cycles",
                None,
                [10.0, 20.0, 30.0, 40.0, 50.0],
                [10.0, 20.0, 30.0, 40.0, 50.0],
            ),
        )
        for name, raw_metric, metric_label, unit, raw_values, displayed in reference_whisker_cases:
            reference_path = root / (name + ".json")
            write_json(
                reference_path,
                make_document(
                    [time_result("cmd", raw_values, metric=raw_metric, unit=unit)],
                    metric=raw_metric,
                ),
                indent=2,
            )
            reference_svg = root / (name + ".svg")
            run_checked(
                binary,
                ["--reference-metrics", "--whisker", "--svg", str(reference_svg), str(reference_path)],
            )
            check_whisker_svg(
                reference_svg,
                metric_label,
                ["cmd"],
                {"cmd": displayed},
                name + " svg",
            )
            reference_repeat = root / (name + "-repeat.svg")
            assert_same_file_bytes(
                binary,
                [
                    "--reference-metrics",
                    "--whisker",
                    "--svg",
                    str(reference_repeat),
                    str(reference_path),
                ],
                reference_repeat,
                reference_svg,
            )
        print("ok: --reference-metrics whisker SVG axes use time, MiB, and unitless counter labels")

        control_command = "ctl \u0001 & <x> \"q\" 's'\u001f"
        control_doc = time_document([(control_command, [1.0, 2.0])])
        control_path = root / "control.json"
        write_json(control_path, control_doc)
        control_hist_svg = root / "control-histogram.svg"
        run_checked(binary, ["--svg", str(control_hist_svg), str(control_path)])
        control_prog_svg = root / "control-progression.svg"
        run_checked( binary, ["--progression", "--svg", str(control_prog_svg), str(control_path)] )
        control_whisk_svg = root / "control-whisker.svg"
        run_checked( binary, ["--whisker", "--svg", str(control_whisk_svg), str(control_path)] )
        for control_svg, control_label in (
            (control_hist_svg, "control histogram svg"),
            (control_prog_svg, "control progression svg"),
            (control_whisk_svg, "control whisker svg"),
        ):
            control_data = control_svg.read_bytes()
            control_root = assert_xml_without_control_bytes(control_data, control_label)
            namespace = "{http://www.w3.org/2000/svg}"
            joined = "\n".join(
                element.text or "" for element in control_root.iter(namespace + "text")
            )
            assert "\ufffd" in joined, control_label
            control_text = control_data.decode("utf-8")
            for escaped in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
                assert escaped in control_text, (control_label, escaped)
        print("ok: SVG replaces disallowed control bytes and stays valid XML")

        check_usage_cases(
            binary,
            (
                (["--bins", "0", str(hyperfine_path)], "bins zero"),
                (["--bins", "101", str(hyperfine_path)], "bins over 100"),
                (["--bins=0", str(hyperfine_path)], "bins equals zero"),
                (["--bins=abc", str(hyperfine_path)], "bins non integer"),
                (["--bins=", str(hyperfine_path)], "bins empty"),
                (["--bins", "2", str(hyperfine_path)], "bins without chart"),
                (['--histogram', '--bins', '2', '--bins', '3', str(hyperfine_path)], 'bins duplicate'),
                (['--histogram', '--histogram', str(hyperfine_path)], 'histogram duplicate'),
                (["--histogram", "--bins", str(hyperfine_path)], "bins missing value"),
                (["--svg", str(root / "none.svg")], "svg zero files"),
                (['--svg', str(root / 'multi.svg'), str(hyperfine_path), str(hyperfart_path)], 'svg multiple files'),
                (["--svg"], "svg missing value"),
                (["--svg=", str(hyperfine_path)], "svg empty value"),
                (['--svg', str(root / 'dup.svg'), '--svg', str(root / 'dup2.svg'), str(hyperfine_path)], 'svg duplicate'),
                (['--progression', '--progression', str(hyperfine_path)], 'progression duplicate'),
                (["--whisker", "--whisker", str(hyperfine_path)], "whisker duplicate"),
                (['--bins', '--whisker', str(hyperfine_path)], 'bins with whisker only'),
                (['--whisker', '--bins', '3', str(hyperfine_path)], 'bins with whisker only reversed'),
                (['--whisker', '--svg', str(root / 'whisker-zero.svg')], 'whisker svg zero files'),
                (
                    [
                        "--whisker",
                        "--svg",
                        str(root / "whisker-multi.svg"),
                        str(hyperfine_path),
                        str(hyperfart_path),
                    ],
                    "whisker svg multiple files",
                ),
                (
                    [
                        "--whisker",
                        "--svg",
                        str(root / "whisker-bins.svg"),
                        "--bins",
                        "3",
                        str(hyperfine_path),
                    ],
                    "bins with whisker svg",
                ),
                (
                    [
                        "--histogram",
                        "--whisker",
                        "--svg",
                        str(root / "hist-whisk.svg"),
                        str(hyperfine_path),
                    ],
                    "histogram whisker svg combination",
                ),
                (
                    [
                        "--progression",
                        "--whisker",
                        "--svg",
                        str(root / "prog-whisk.svg"),
                        str(hyperfine_path),
                    ],
                    "progression whisker svg combination",
                ),
                (
                    [
                        "--histogram",
                        "--progression",
                        "--whisker",
                        "--svg",
                        str(root / "all-selectors.svg"),
                        str(hyperfine_path),
                    ],
                    "all three selectors svg combination",
                ),
                (['--whisker', '--moving-average-width', '3', str(hyperfine_path)], 'width without progression with whisker'),
                (
                    ["--whisker", "--no-moving-average", str(hyperfine_path)],
                    "no-moving-average without progression with whisker",
                ),
                (["--whisker", "--svg", "-", str(hyperfine_path)], "whisker svg dash"),
                (['--whisker', '--svg=-', str(hyperfine_path)], 'whisker svg equals dash'),
                (['--progression', '--moving-average-width', '0', str(hyperfine_path)], 'width zero'),
                (['--progression', '--moving-average-width', '10001', str(hyperfine_path)], 'width over 10000'),
                (['--progression', '--moving-average-width=0', str(hyperfine_path)], 'width equals zero'),
                (['--progression', '--moving-average-width=abc', str(hyperfine_path)], 'width non integer'),
                (['--progression', '--moving-average-width=', str(hyperfine_path)], 'width empty'),
                (["--progression", "--moving-average-width"], "width missing value"),
                (['--moving-average-width', '3', str(hyperfine_path)], 'width without progression'),
                (
                    [
                        "--progression",
                        "--moving-average-width",
                        "3",
                        "--moving-average-width",
                        "4",
                        str(hyperfine_path),
                    ],
                    "width duplicate",
                ),
                (
                    [
                        "--progression",
                        "--moving-average-width=3",
                        "--moving-average-width=4",
                        str(hyperfine_path),
                    ],
                    "width equals duplicate",
                ),
                (['--no-moving-average', str(hyperfine_path)], 'no-moving-average without progression'),
                (
                    [
                        "--progression",
                        "--no-moving-average",
                        "--no-moving-average",
                        str(hyperfine_path),
                    ],
                    "no-moving-average duplicate",
                ),
                (
                    [
                        "--progression",
                        "--no-moving-average",
                        "--moving-average-width",
                        "0",
                        str(hyperfine_path),
                    ],
                    "no-moving-average still validates width",
                ),
                (
                    [
                        "--histogram",
                        "--progression",
                        "--svg",
                        str(root / "both-charts.svg"),
                        str(hyperfine_path),
                    ],
                    "histogram progression svg combination",
                ),
                (['--progression', '--bins', '3', str(hyperfine_path)], 'bins with progression only'),
                (
                    [
                        "--progression",
                        "--svg",
                        str(root / "prog-bins.svg"),
                        "--bins",
                        "3",
                        str(hyperfine_path),
                    ],
                    "bins with progression svg",
                ),
                (
                    [
                        "--progression",
                        "--svg",
                        str(root / "prog-multi.svg"),
                        str(hyperfine_path),
                        str(hyperfart_path),
                    ],
                    "progression svg multiple files",
                ),
                (['--progression', '--svg', str(root / 'prog-zero.svg')], 'progression svg zero files'),
                (["--svg", "-", str(hyperfine_path)], "svg dash"),
                (["--svg=-", str(hyperfine_path)], "svg equals dash"),
            ),
            cwd=root,
            shape="label",
            stderr_contains="error:",
            usage="Usage:",
        )
        assert not (root / "-").exists()
        assert not (root / "both-charts.svg").exists()
        assert not (root / "prog-bins.svg").exists()
        assert not (root / "whisker-zero.svg").exists()
        assert not (root / "whisker-multi.svg").exists()
        assert not (root / "whisker-bins.svg").exists()
        assert not (root / "hist-whisk.svg").exists()
        assert not (root / "prog-whisk.svg").exists()
        assert not (root / "all-selectors.svg").exists()
        print("ok: --bins and --svg usage errors exit 2")
        print("ok: progression usage errors exit 2")
        print("ok: whisker usage errors exit 2")

        unwritable = root / "missing-dir" / "out.svg"
        expect_runtime_error(
            binary,
            ["--svg", str(unwritable), str(hyperfine_path)],
            "unwritable svg",
            stderr_contains="Error:",
            target=unwritable,
        )
        invalid_svg = root / "invalid-input.svg"
        expect_runtime_error(
            binary,
            ["--svg", str(invalid_svg), str(root / "missing.json")],
            "invalid svg input",
            stderr_contains="Error:",
            target=invalid_svg,
        )
        print("ok: SVG write and input errors exit 1 without partial output")

        if Path("/dev/full").exists():
            for option in ("--svg", "--html", "--summary-json"):
                failed = run_plot(
                    binary, [option, "/dev/full", str(hyperfine_path)], cwd=root
                )
                assert failed.returncode == 1, (option, failed.returncode)
                assert failed.stdout == "", (option, failed.stdout)
                assert "Error:" in failed.stderr, (option, failed.stderr)
            full_summary = root / "devfull-summary.json"
            failed = run_plot(
                binary,
                [
                    "--svg",
                    "/dev/full",
                    "--summary-json",
                    str(full_summary),
                    str(hyperfine_path),
                ],
                cwd=root,
            )
            assert failed.returncode == 1, failed.returncode
            assert failed.stdout == "", failed.stdout
            assert "Error:" in failed.stderr, failed.stderr
            assert not full_summary.exists(), full_summary
            print("ok: /dev/full SVG, HTML, and summary write failures exit 1 without stdout")
        else:
            print("skip: /dev/full SVG, HTML, and summary write failure cases")

        malformed_path = root / "malformed.json"
        malformed_path.write_text('{"schema_version": 2,', encoding="utf-8")
        trailing_path = root / "trailing.json"
        trailing_path.write_text(json.dumps(hyperfine_doc) + " trailing", encoding="utf-8")
        schema_path = root / "schema1.json"
        schema_one = dict(hyperfine_doc)
        schema_one["schema_version"] = 1
        write_json(schema_path, schema_one)
        nonnumeric_doc = time_document([("a", ["fast"])])
        nonnumeric_path = root / "nonnumeric.json"
        write_json(nonnumeric_path, nonnumeric_doc)

        error_cases = [
            ([str(root / "missing.json")], "missing file", "Error:"),
            ([str(malformed_path)], "malformed json", "Error:"),
            ([str(trailing_path)], "trailing data", "Error:"),
            ([str(schema_path)], "unsupported schema", "Error:"),
            ([str(nonnumeric_path)], "non-numeric metric", "Error:"),
            ( ["--metric", "absent_metric", str(hyperfine_path)], "missing metric", "Error:", ),
        ]
        check_runtime_cases(binary, error_cases, shape="marker")
        print("ok: file, JSON, schema, metric, and value errors exit 1")

        def adversarial_export(
            *,
            schema_token: bytes = b"2",
            metadata: bytes | None = None,
            primary_metric: bytes = b'"time_wall_clock"',
            results: bytes | None = None,
            command: bytes = b'"a"',
            measurements: bytes | None = None,
            value: bytes = b"1.0",
            extra: bytes | None = None,
        ) -> bytes:
            if metadata is None:
                metadata = b'{"hyperfine_version": "2.0.0"}'
            if measurements is None:
                measurements = b'[{"time_wall_clock": {"value": ' + value + b"}}]"
            if results is None:
                results = b'[{"command": ' + command + b', "measurements": ' + measurements + b"}]"
            document = (
                b'{"schema_version": '
                + schema_token
                + b', "metadata": '
                + metadata
                + b', "primary_metric": '
                + primary_metric
                + b', "results": '
                + results
            )
            if extra is not None:
                document += b', "extra": ' + extra
            return document + b"}"

        def nested_json(levels: int, kind: str) -> bytes:
            if kind == "array":
                return b"[" * levels + b"1" + b"]" * levels
            if kind == "object":
                return b'{"a":' * levels + b"1" + b"}" * levels
            opens = [b'{"a":' if index % 2 == 0 else b"[" for index in range(levels)]
            closes = [b"}" if index % 2 == 0 else b"]" for index in range(levels)]
            return b"".join(opens) + b"1" + b"".join(reversed(closes))

        malformed_cases = (
            ( "adv-missing-colon.json", b'{"schema_version" 2}', "expected ':' after object member name", ),
            ( "adv-control.json", b'{"command": "\x01"}', "unescaped control character in string", ),
            ( "adv-invalid-unicode.json", b'{"a": "\\u12g4"}', "invalid unicode escape in string", ),
            ( "adv-bom.json", b"\xef\xbb\xbf" + adversarial_export(), "unexpected character", ),
            ( "adv-trailing-second.json", adversarial_export() + b" {}", "trailing data after JSON value", ),
            ("adv-whitespace.json", b" \t\r\n", "unexpected end of input"),
        )
        for name, data, expected in malformed_cases:
            path = root / name
            path.write_bytes(data)
            target = root / (name + ".svg")
            expect_runtime_error(
                binary,
                ["--svg", str(target), str(path)],
                name,
                cwd=root,
                stderr_prefix="Error:",
                stderr_contains=expected,
                target=target,
            )

        for kind in ("array", "object", "mixed"):
            accepted_depth = root / f"adv-depth64-{kind}.json"
            accepted_depth.write_bytes(adversarial_export(extra=nested_json(63, kind)))
            accepted_run = run_ok(binary, [str(accepted_depth)], cwd=root, label=kind)
            assert "File: " in accepted_run.stdout, (kind, accepted_run.stdout)
            rejected_depth = root / f"adv-depth65-{kind}.json"
            rejected_depth.write_bytes(adversarial_export(extra=nested_json(64, kind)))
            reject_target = root / f"adv-depth65-{kind}.svg"
            expect_runtime_error(
                binary,
                ["--svg", str(reject_target), str(rejected_depth)],
                kind,
                cwd=root,
                stderr_prefix="Error:",
                stderr_contains="maximum nesting depth exceeded",
                target=reject_target,
            )

        escapes_command = (
            b'\\"\\\\\\/\\b\\f\\n\\r\\t\\u0000\\u001F\\u00e9\\u00E9\\uD83D\\uDE00\xc3\xa9\xe9\xff'
        )
        escapes_path = root / "adv-escapes.json"
        escapes_path.write_bytes(adversarial_export(command=b'"' + escapes_command + b'"'))
        escapes_summary = root / "adv-escapes-summary.json"
        escapes_run = subprocess.run(
            [str(binary), "--summary-json", str(escapes_summary), str(escapes_path)],
            capture_output=True,
            timeout=10,
            env=PLOT_ENV,
            cwd=root,
        )
        assert escapes_run.returncode == 0, escapes_run.stderr
        assert escapes_run.stderr == b"", escapes_run.stderr
        decoded_escapes = (
            b'"'
            + b"\\"
            + b"/"
            + b"\x08\x0c\n\r\t\x00\x1f"
            + b"\xc3\xa9" * 2
            + b"\xf0\x9f\x98\x80"
            + b"\xc3\xa9\xe9\xff"
        )
        expected_command_line = b"1: " + decoded_escapes
        assert expected_command_line in escapes_run.stdout, escapes_run.stdout[:300]
        assert b"Count      1\n" in escapes_run.stdout, escapes_run.stdout[:300]
        expected_display_json = (
            b'"\\"\\\\/\\b\\f\\n\\r\\t\\u0000\\u001f'
            b'\xc3\xa9\xc3\xa9\xf0\x9f\x98\x80\xc3\xa9\xe9\xff"'
        )
        summary_data = escapes_summary.read_bytes()
        assert summary_data.endswith(b"\n"), summary_data[-20:]
        display_line = b'          "display_name": ' + expected_display_json + b",\n"
        assert display_line in summary_data, display_line
        assert b"\x00" not in summary_data
        assert b"\x1f" not in summary_data
        assert b"\xff" in summary_data

        exit_one_cases = (
            (
                "adv-schema-fraction.json",
                adversarial_export(schema_token=b"2.000000000000001"),
                "unsupported schema_version",
            ),
            ( "adv-schema-zero.json", adversarial_export(schema_token=b"0"), "unsupported schema_version", ),
            ( "adv-schema-negative.json", adversarial_export(schema_token=b"-2"), "unsupported schema_version", ),
            (
                "adv-schema-bool.json",
                adversarial_export(schema_token=b"true"),
                "field 'schema_version' must be a number",
            ),
            (
                "adv-schema-null.json",
                adversarial_export(schema_token=b"null"),
                "field 'schema_version' must be a number",
            ),
            (
                "adv-numeric-overflow.json",
                adversarial_export(value=b"1.7976931348623159e308"),
                "non-finite number",
            ),
            ( "adv-numeric-fraction.json", adversarial_export(value=b"1.e2"), "invalid number fraction", ),
            ( "adv-numeric-short.json", adversarial_export(value=b"1e+"), "invalid number exponent", ),
            (
                "adv-null-version.json",
                adversarial_export(metadata=b'{"hyperfart_version": null}'),
                "metadata field 'hyperfart_version' must be a string",
            ),
            (
                "adv-null-metric.json",
                adversarial_export(primary_metric=b"null"),
                "field 'primary_metric' must be a string",
            ),
            (
                "adv-null-command.json",
                adversarial_export(command=b"null"),
                "result 1 field 'command' must be a string",
            ),
            ( "adv-null-results.json", adversarial_export(results=b"null"), "field 'results' must be an array", ),
            (
                "adv-null-measurements.json",
                adversarial_export(measurements=b"null"),
                "result 1 field 'measurements' must be an array",
            ),
            ( "adv-empty-results.json", adversarial_export(results=b"[]"), "must contain at least one result", ),
            ( "adv-empty-measurements.json", adversarial_export(measurements=b"[]"), "has no measurements", ),
        )
        for name, data, expected in exit_one_cases:
            path = root / name
            path.write_bytes(data)
            target = root / (name + ".svg")
            expect_runtime_error(
                binary,
                ["--svg", str(target), str(path)],
                name,
                cwd=root,
                stderr_prefix="Error:",
                stderr_contains=expected,
                target=target,
            )

        input_dir = root / "adv-input-dir"
        input_dir.mkdir()
        expect_runtime_error(
            binary,
            [str(input_dir)],
            "input directory",
            cwd=root,
            stderr_prefix="Error:",
            stderr_contains="could not read file",
        )

        empty_target = root / "adv-empty-input.svg"
        expect_runtime_error(
            binary,
            ["--svg", str(empty_target), ""],
            "empty input",
            cwd=root,
            stderr_prefix="Error:",
            stderr_contains="could not open file ''",
            target=empty_target,
        )

        output_dir = root / "adv-output-dir"
        output_dir.mkdir()
        for option in ("--svg", "--html", "--summary-json"):
            expect_runtime_error(
                binary,
                [option, str(output_dir), str(hyperfine_path)],
                option,
                cwd=root,
                stderr_prefix="Error:",
                stderr_contains="for writing",
            )
            assert output_dir.is_dir() and not any(output_dir.iterdir()), (option,)

        if os.geteuid() != 0:
            private_input = root / "adv-mode000.json"
            private_input.write_bytes(adversarial_export())
            private_input.chmod(0)
            private_target = root / "adv-mode000.svg"
            try:
                expect_runtime_error(
                    binary,
                    ["--svg", str(private_target), str(private_input)],
                    "private input",
                    cwd=root,
                    stderr_prefix="Error:",
                    stderr_contains="could not open file",
                    target=private_target,
                )
            finally:
                private_input.chmod(0o644)

            for option, suffix in (
                ("--svg", ".svg"),
                ("--html", ".html"),
                ("--summary-json", ".json"),
            ):
                read_only = root / ("adv-readonly" + suffix)
                read_only.write_bytes(b"keep")
                read_only.chmod(0o444)
                try:
                    expect_runtime_error(
                        binary,
                        [option, str(read_only), str(hyperfine_path)],
                        option,
                        cwd=root,
                        stderr_prefix="Error:",
                        stderr_contains="for writing",
                    )
                finally:
                    read_only.chmod(0o644)
                assert read_only.read_bytes() == b"keep", option

        invalid_option_cases = (
            ("-Z",),
            ("--histogram=1",),
            ("--progression=1",),
            ("--whisker=1",),
            ("--comparison=1",),
            ("--parametrized=1",),
            ("--no-moving-average=1",),
        )
        for index, options in enumerate(invalid_option_cases):
            target = root / f"adv-invalid-option-{index}.svg"
            expect_usage_error(
                binary,
                [*options, "--svg", str(target), str(hyperfine_path)],
                options,
                cwd=root,
                stderr_prefix="error:",
                stderr_contains="unknown option",
                usage="Usage:",
                target=target,
            )
        print("ok: adversarial JSON reader cases")
        print("ok: adversarial CLI filesystem and option errors")

        comparison_commands = ["echo one", "echo two"]
        comp1_doc = time_document(
            [
                (comparison_commands[0], (1.0, 2.0, 3.0)),
                (comparison_commands[1], (10.0, 20.0, 30.0)),
            ]
        )
        comp2_doc = time_document(
            [
                (comparison_commands[0], (2.0, 4.0, 6.0)),
                (comparison_commands[1], (20.0, 40.0, 60.0)),
            ]
        )
        write_json(root / "c1.json", comp1_doc)
        write_json(root / "c2.json", comp2_doc)
        comparison_means = [[2.0, 4.0], [20.0, 40.0]]

        expected_comparison = (
            "Comparison (metric: time_wall_clock):\n"
            "  Command 1: echo one\n"
            "    c1.json  2.0000000000000000E+000 |##......................................\n"
            "    c2.json  4.0000000000000000E+000 |####....................................\n"
            "  Command 2: echo two\n"
            "    c1.json  2.0000000000000000E+001 |####################....................\n"
            "    c2.json  4.0000000000000000E+001 |########################################\n"
        )
        comparison_run = run_ok(binary, ["--comparison", "c1.json", "c2.json"], cwd=root)
        file_part, comp_text, comp_section = split_comparison_output(comparison_run.stdout)
        assert comp_text == expected_comparison, comp_text
        check_comparison_section(
            comp_section,
            "time_wall_clock",
            comparison_commands,
            ["c1.json", "c2.json"],
            comparison_means,
            "two-file comparison",
        )
        assert comparison_run.stdout.count("\n\nComparison (metric: ") == 1
        file_sections = parse_sections(file_part, 2)
        assert file_sections[0]["file"] == "c1.json"
        assert file_sections[1]["file"] == "c2.json"
        assert_same_stdout(binary, ["--comparison", "c1.json", "c2.json"], comparison_run, cwd=root)

        one_file_comparison = run_checked(binary, ["--comparison", "c1.json"], cwd=root)
        _, _, one_section = split_comparison_output(one_file_comparison.stdout)
        check_comparison_section(
            one_section,
            "time_wall_clock",
            comparison_commands,
            ["c1.json"],
            [[2.0], [20.0]],
            "one-file comparison",
        )

        combined_comparison = run_checked(
            binary,
            plot_args(
                "--histogram", "--progression", "--whisker", "--comparison", "c1.json", "c2.json"
            ),
            cwd=root
        )
        combined_file_part, combined_comp_text, _ = split_comparison_output(
            combined_comparison.stdout
        )
        assert combined_comp_text == expected_comparison
        combined_sections = parse_sections(combined_file_part, 2)
        for section in combined_sections:
            for command in section["commands"]:
                assert "histogram" in command
                assert "progression" in command
                assert "whisker" in command
        assert combined_comparison.stdout.index(
            "  Whisker for Command 2 "
        ) < combined_comparison.stdout.index("\nComparison (metric: ")

        comparison_svg = root / "comparison.svg"
        comparison_svg_run = run_ok(
            binary,
            ["--comparison", "--svg", str(comparison_svg), "c1.json", "c2.json"],
            cwd=root,
        )
        svg_file_part, svg_comp_text, _ = split_comparison_output(comparison_svg_run.stdout)
        assert svg_comp_text == expected_comparison
        assert len(parse_output(svg_file_part)) == 2
        svg_text = check_comparison_svg_file(
            comparison_svg,
            "time_wall_clock",
            comparison_commands,
            ["c1.json", "c2.json"],
            comparison_means,
            "two-file comparison svg",
        )
        comparison_svg_repeat = root / "comparison-repeat.svg"
        comparison_svg_repeat_run = assert_same_file_bytes(binary, ["--comparison", "--svg", str(comparison_svg_repeat), "c1.json", "c2.json"], comparison_svg_repeat, comparison_svg, cwd=root)
        assert comparison_svg_repeat_run.stdout == comparison_svg_run.stdout
        svg_root = ET.fromstring(svg_text)
        ns = "{http://www.w3.org/2000/svg}"
        groups = svg_root.findall(ns + "g")
        first_panel_rects = [
            (rect.attrib["x"], rect.attrib["y"], rect.attrib["height"])
            for rect in groups[0].findall(ns + "rect")
        ]
        second_panel_rects = [
            (rect.attrib["x"], rect.attrib["y"], rect.attrib["height"])
            for rect in groups[1].findall(ns + "rect")
        ]
        assert first_panel_rects == [("87", "251", "5"), ("446", "246", "10")], first_panel_rects
        assert second_panel_rects == [("87", "436", "50"), ("446", "386", "100")], (
            second_panel_rects
        )
        assert first_panel_rects[0][1] != "206"

        one_svg = root / "comparison-one.svg"
        one_svg_run = run_checked(
            binary, ["--comparison", "--svg", str(one_svg), "c1.json"], cwd=root
        )
        assert len(parse_output(split_comparison_output(one_svg_run.stdout)[0])) == 1
        check_comparison_svg_file(
            one_svg,
            "time_wall_clock",
            comparison_commands,
            ["c1.json"],
            [[2.0], [20.0]],
            "one-file comparison svg",
        )

        neg_doc = time_document([("signed", (-5.0, -3.0, -1.0))])
        zero_doc = time_document([("signed", [0.0] * 3)])
        write_json(root / "neg1.json", neg_doc)
        write_json(root / "zero1.json", zero_doc)
        signed_svg = root / "signed.svg"
        run_checked(
            binary,
            ["--comparison", "--svg", str(signed_svg), "neg1.json", "zero1.json"],
            cwd=root,
        )
        signed_text = check_comparison_svg_file(
            signed_svg,
            "time_wall_clock",
            ["signed"],
            ["neg1.json", "zero1.json"],
            [[-3.0, 0.0]],
            "signed comparison svg",
        )
        signed_root = ET.fromstring(signed_text)
        signed_rects = signed_root.findall(".//" + ns + "rect")
        signed_bars = [rect for rect in signed_rects if rect.attrib.get("fill") == "#4c72b0"]
        assert [(rect.attrib["y"], rect.attrib["height"]) for rect in signed_bars] == [
            ("156", "100"),
            ("156", "0"),
        ], [rect.attrib for rect in signed_bars]
        all_zero_svg = root / "all-zero.svg"
        run_checked(
            binary,
            ["--comparison", "--svg", str(all_zero_svg), "zero1.json", "zero1.json"],
            cwd=root,
        )
        all_zero_text = check_comparison_svg_file(
            all_zero_svg,
            "time_wall_clock",
            ["signed"],
            ["zero1.json", "zero1.json"],
            [[0.0, 0.0]],
            "zero-span comparison svg",
        )
        all_zero_root = ET.fromstring(all_zero_text)
        all_zero_bars = [
            rect
            for rect in all_zero_root.findall(".//" + ns + "rect")
            if rect.attrib.get("fill") == "#4c72b0"
        ]
        assert [(rect.attrib["y"], rect.attrib["height"]) for rect in all_zero_bars] == [
            ("256", "0"),
            ("256", "0"),
        ], [rect.attrib for rect in all_zero_bars]

        assert_same_stdout(
            binary, ["--comparison", "c1.json", "c2.json"], comparison_run, cwd=root,
            runner=run_ok,
        )

        special_metric = "metric&<m>"
        special_comp_command = "esc & <x> \"q\" 's'\u0001"
        special_comp_doc = time_document(
            [(special_comp_command, [1.0, 2.0])], metric=special_metric, unit=None
        )
        special_name = "esc&file.json"
        write_json(root / special_name, special_comp_doc)
        special_comp_svg = root / "special-comparison.svg"
        run_checked(
            binary,
            ["--comparison", "--svg", str(special_comp_svg), special_name],
            cwd=root,
        )
        special_data = special_comp_svg.read_bytes()
        special_root = assert_xml_without_control_bytes(special_data, "special comparison svg")
        special_raw = special_data.decode("utf-8")
        for escaped in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
            assert escaped in special_raw, escaped
        assert "esc&amp;file.json" in special_raw
        special_joined = "\n".join(element.text or "" for element in special_root.iter(ns + "text"))
        assert "\ufffd" in special_joined
        assert "metric&<m>" in special_joined

        metric_file = make_document(
            [
                {
                    "command": command,
                    "measurements": [
                        {
                            "memory_peak_resident": {"value": memory_value},
                            "time_wall_clock": {"value": value, "unit": "second"},
                        }
                        for value in values
                    ],
                }
                for command, memory_value, values in (
                    (comparison_commands[0], 1024.0, (2.0, 4.0, 6.0)),
                    (comparison_commands[1], 4096.0, (20.0, 40.0, 60.0)),
                )
            ],
            metric="memory_peak_resident",
        )
        write_json(root / "primary-mem.json", metric_file)
        explicit_metric_run = run_checked(
            binary,
            plot_args("--metric", "time_wall_clock", "--comparison", "c1.json", "primary-mem.json"),
            cwd=root
        )
        _, _, explicit_section = split_comparison_output(explicit_metric_run.stdout)
        check_comparison_section(
            explicit_section,
            "time_wall_clock",
            comparison_commands,
            ["c1.json", "primary-mem.json"],
            comparison_means,
            "explicit metric comparison",
        )
        explicit_svg = root / "explicit-metric.svg"
        run_checked(
            binary,
            plot_args(
                "--metric=time_wall_clock", "--comparison", "--svg=" + str(explicit_svg), "c1.json",
                "primary-mem.json"
            ),
            cwd=root
        )
        check_comparison_svg_file(
            explicit_svg,
            "time_wall_clock",
            comparison_commands,
            ["c1.json", "primary-mem.json"],
            comparison_means,
            "explicit metric comparison svg",
        )
        print("ok: deterministic ASCII comparison terminal output and bar scaling")
        print("ok: deterministic self-contained SVG comparison and shared scale")

        mismatched_count_doc = dict(comp1_doc)
        mismatched_count_doc["results"] = comp1_doc["results"][:1]
        write_json(root / "mismatch-count.json", mismatched_count_doc)
        mismatched_order_doc = dict(comp1_doc)
        mismatched_order_doc["results"] = list(reversed(comp1_doc["results"]))
        write_json(root / "mismatch-order.json", mismatched_order_doc)
        mismatched_text_doc = json.loads(json.dumps(comp1_doc))
        mismatched_text_doc["results"][1]["command"] = "echo two!"
        write_json(root / "mismatch-text.json", mismatched_text_doc)

        for extra_args, label, target_name in (
            (['mismatch-count.json'], 'comparison command count mismatch', 'mismatch-count.svg'),
            (['mismatch-order.json'], 'comparison command order mismatch', 'mismatch-order.svg'),
            (['mismatch-text.json'], 'comparison command text mismatch', 'mismatch-text.svg'),
            (['primary-mem.json'], 'comparison conflicting primary metrics', 'mismatch-metric.svg'),
        ):
            target = root / target_name
            failed = run_plot(
                binary,
                ["--comparison", "--svg", str(target), "c1.json", *extra_args],
                cwd=root,
            )
            assert failed.returncode == 1, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert "Error:" in failed.stderr, (label, failed.stderr)
            assert "command list mismatch" in failed.stderr or (
                "different metrics" in failed.stderr
            ), (label, failed.stderr)
            assert not target.exists(), (label, target_name)
        plain_fail = run_plot(binary, ["--comparison", "c1.json", "primary-mem.json"], cwd=root)
        assert plain_fail.returncode == 1, plain_fail.returncode
        assert plain_fail.stdout == "", plain_fail.stdout
        assert "Error:" in plain_fail.stderr, plain_fail.stderr

        option_failures = (
            (["--comparison", "--comparison", "c1.json"], "comparison duplicate", None),
            (["--comparison"], "comparison zero files", None),
            (
                ["--comparison", "--svg", str(root / "comparison-zero.svg")],
                "comparison svg zero files",
                root / "comparison-zero.svg",
            ),
            (
                [
                    "--comparison",
                    "--histogram",
                    "--svg",
                    str(root / "sel1.svg"),
                    "c1.json",
                ],
                "comparison histogram svg",
                root / "sel1.svg",
            ),
            (
                [
                    "--comparison",
                    "--progression",
                    "--svg",
                    str(root / "sel2.svg"),
                    "c1.json",
                ],
                "comparison progression svg",
                root / "sel2.svg",
            ),
            (
                [
                    "--comparison",
                    "--whisker",
                    "--svg",
                    str(root / "sel3.svg"),
                    "c1.json",
                ],
                "comparison whisker svg",
                root / "sel3.svg",
            ),
            (["--comparison", "--bins", "3", "c1.json"], "comparison bins", None),
            (
                [
                    "--comparison",
                    "--svg",
                    str(root / "comp-bins.svg"),
                    "--bins",
                    "3",
                    "c1.json",
                ],
                "comparison svg bins",
                root / "comp-bins.svg",
            ),
            (["--comparison", "--svg", "-", "c1.json"], "comparison svg dash", None),
            ( ["--comparison", "--svg=-", "c1.json"], "comparison svg equals dash", None, ),
        )
        check_usage_cases(
            binary,
            option_failures,
            cwd=root,
            shape="target",
            stderr_contains="error:",
            usage="Usage:",
        )
        assert not (root / "-").exists()
        print("ok: comparison validation and option errors exit as documented")

        param_a_points = [("a-one", 1.0, 10.0, 1.0), ("a-two", 2.0, 20.0, 2.0)]
        param_b_points = [("b-one", 2.0, 30.0, 3.0), ("b-two", 4.0, 40.0, 4.0)]
        assert_close(
            expected_summary([9.0, 10.0, 11.0])["stddev"],
            1.0,
            "parametrized fixture stddev 1",
        )
        assert_close(
            expected_summary([18.0, 20.0, 22.0])["stddev"],
            2.0,
            "parametrized fixture stddev 2",
        )
        assert_close(
            expected_summary([27.0, 30.0, 33.0])["stddev"],
            3.0,
            "parametrized fixture stddev 3",
        )
        assert_close(
            expected_summary([36.0, 40.0, 44.0])["stddev"],
            4.0,
            "parametrized fixture stddev 4",
        )
        param_a_doc = make_param_document(
            [
                make_param_result("a-one", [9.0, 10.0, 11.0], "p", "1"),
                make_param_result("a-two", [18.0, 20.0, 22.0], "p", "2"),
            ]
        )
        param_b_doc = make_param_document(
            [
                make_param_result("b-one", [27.0, 30.0, 33.0], "p", 2),
                make_param_result("b-two", [36.0, 40.0, 44.0], "p", 4),
            ]
        )
        write_json(root / "pa.json", param_a_doc, indent=2)
        write_json(root / "pb.json", param_b_doc, indent=2)
        param_files = [
            {"path": "pa.json", "points": param_a_points},
            {"path": "pb.json", "points": param_b_points},
        ]

        param_one_run = run_ok(binary, ["--parametrized", "pa.json"], cwd=root)
        one_file_part, one_param_text = split_parametrized_output(param_one_run.stdout)
        one_sections = parse_sections(one_file_part, 1)
        assert one_param_text == expected_parametrized_text(
            "p", "time_wall_clock", [{"path": "pa.json", "points": param_a_points}]
        )
        assert "      plot [--*--" in one_param_text

        param_two_run = run_ok(binary, ["--parametrized", "pa.json", "pb.json"], cwd=root)
        two_file_part, two_param_text = split_parametrized_output(param_two_run.stdout)
        two_sections = parse_sections(two_file_part, 2)
        assert two_sections[0]["file"] == "pa.json", two_sections[0]
        assert two_sections[1]["file"] == "pb.json", two_sections[1]
        for section, commands, expected_points in (
            (two_sections[0], ["a-one", "a-two"], param_a_points),
            (two_sections[1], ["b-one", "b-two"], param_b_points),
        ):
            assert len(section["commands"]) == len(commands)
            for index, (command_text, point) in enumerate(zip(commands, expected_points)):
                command = section["commands"][index]
                assert command["command"] == command_text
                fields = command["fields"]
                assert parse_int(fields, "Count") == 3
                assert_human_close(
                    fields, "Mean", " s", point[2],
                    "parametrized summary mean %s" % command_text,
                )
                assert_human_close(
                    fields, "StdDev", " s", point[3],
                    "parametrized summary stddev %s" % command_text,
                )
        assert two_param_text == expected_parametrized_text("p", "time_wall_clock", param_files)
        for plot_text in (
            "      plot [*-..............................]",
            "      plot [.......--*--....................]",
            "      plot [...............---*---..........]",
            "      plot [.......................----*----]",
        ):
            assert plot_text in two_param_text, plot_text
        assert one_param_text != two_param_text
        assert_same_stdout(binary, ["--parametrized", "pa.json", "pb.json"], param_two_run, cwd=root)
        print("ok: deterministic ASCII parametrized terminal output and shared plots")

        grammar_doc = make_param_document(
            [
                make_param_result("g-one", [2.0, 2.0, 2.0], "p", "+2"),
                make_param_result("g-two", [1.0, 1.0, 1.0], "p", -0.5),
            ]
        )
        write_json(root / "grammar.json", grammar_doc)
        grammar_svg = root / "grammar.svg"
        run_checked(
            binary,
            ["--parametrized", "--svg", str(grammar_svg), "grammar.json"],
            cwd=root,
        )
        grammar_text = check_parametrized_svg_file(
            grammar_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "grammar.json",
                    "points": [("g-one", 2.0, 2.0, 0.0), ("g-two", -0.5, 1.0, 0.0)],
                }
            ],
            "parametrized grammar svg",
        )
        grammar_root = ET.fromstring(grammar_text)
        grammar_ns = "{http://www.w3.org/2000/svg}"
        grammar_circles = grammar_root.findall(".//" + grammar_ns + "circle")
        assert [circle.attrib["cx"] for circle in grammar_circles] == ["760", "54"], [
            circle.attrib for circle in grammar_circles
        ]

        dup_doc = make_param_document(
            [
                make_param_result("d-one", [9.0, 10.0, 11.0], "p", "1"),
                make_param_result("d-two", [18.0, 20.0, 22.0], "p", "1"),
            ]
        )
        write_json(root / "dup.json", dup_doc)
        dup_run = run_checked(binary, ["--parametrized", "dup.json"], cwd=root)
        _, dup_param_text = split_parametrized_output(dup_run.stdout)
        assert dup_param_text == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [
                {
                    "path": "dup.json",
                    "points": [("d-one", 1.0, 10.0, 1.0), ("d-two", 1.0, 20.0, 2.0)],
                }
            ],
        )
        dup_svg = root / "dup.svg"
        run_checked( binary, ["--parametrized", "--svg", str(dup_svg), "dup.json"], cwd=root )
        dup_svg_text = check_parametrized_svg_file(
            dup_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "dup.json",
                    "points": [("d-one", 1.0, 10.0, 1.0), ("d-two", 1.0, 20.0, 2.0)],
                }
            ],
            "duplicate parameter svg",
        )
        dup_root = ET.fromstring(dup_svg_text)
        dup_circles = dup_root.findall(".//{http://www.w3.org/2000/svg}circle")
        assert [circle.attrib["cx"] for circle in dup_circles] == ["410", "410"], [
            circle.attrib for circle in dup_circles
        ]

        one_sample_doc = make_param_document([make_param_result("only", [7.0], "p", "5")])
        write_json(root / "one-sample.json", one_sample_doc)
        one_sample_run = run_checked(binary, ["--parametrized", "one-sample.json"], cwd=root)
        _, one_sample_param = split_parametrized_output(one_sample_run.stdout)
        assert one_sample_param == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [{"path": "one-sample.json", "points": [("only", 5.0, 7.0, 0.0)]}],
        )
        assert "      plot [*...............................]" in one_sample_param
        one_sample_svg = root / "one-sample.svg"
        run_checked(
            binary,
            ["--parametrized", "--svg", str(one_sample_svg), "one-sample.json"],
            cwd=root,
        )
        one_sample_text = check_parametrized_svg_file(
            one_sample_svg,
            "p",
            "time_wall_clock",
            [{"path": "one-sample.json", "points": [("only", 5.0, 7.0, 0.0)]}],
            "one sample parametrized svg",
        )
        assert 'width="800" height="310" viewBox="0 0 800 310"' in one_sample_text
        assert (
            '<line x1="400" y1="200" x2="400" y2="200" stroke="#333333" stroke-width="1"/>'
        ) in one_sample_text
        assert (
            one_sample_text.count(
                '<line x1="395" y1="200" x2="405" y2="200" stroke="#333333" stroke-width="1"/>'
            )
            == 2
        )
        assert ('<circle cx="400" cy="200" r="3" fill="#4c72b0"/>') in one_sample_text

        combo1_doc = make_param_document(
            [
                make_param_result("echo one", [1.0, 2.0, 3.0], "p", "1"),
                make_param_result("echo two", [10.0, 20.0, 30.0], "p", "2"),
            ]
        )
        combo2_doc = make_param_document(
            [
                make_param_result("echo one", [2.0, 4.0, 6.0], "p", "3"),
                make_param_result("echo two", [20.0, 40.0, 60.0], "p", "4"),
            ]
        )
        write_json(root / "combo1.json", combo1_doc)
        write_json(root / "combo2.json", combo2_doc)
        combo_run = run_ok(
            binary,
            ["--comparison", "--parametrized", "combo1.json", "combo2.json"],
            cwd=root,
        )
        combo_prefix, combo_param_text = split_parametrized_output(combo_run.stdout)
        combo_file_part, combo_comp_text, combo_comp_section = split_comparison_output(combo_prefix)
        assert combo_param_text == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [
                {
                    "path": "combo1.json",
                    "points": [
                        ("echo one", 1.0, 2.0, 1.0),
                        ("echo two", 2.0, 20.0, 10.0),
                    ],
                },
                {
                    "path": "combo2.json",
                    "points": [
                        ("echo one", 3.0, 4.0, 2.0),
                        ("echo two", 4.0, 40.0, 20.0),
                    ],
                },
            ],
        )
        check_comparison_section(
            combo_comp_section,
            "time_wall_clock",
            ["echo one", "echo two"],
            ["combo1.json", "combo2.json"],
            [[2.0, 4.0], [20.0, 40.0]],
            "parametrized comparison section",
        )
        assert len(parse_output(combo_file_part)) == 2
        assert combo_run.stdout.index("\nComparison (metric: ") < (
            combo_run.stdout.index("\nParametrized (parameter: ")
        )
        assert combo_run.stdout.count("\n\nComparison (metric: ") == 1
        assert combo_run.stdout.count("\n\nParametrized (parameter: ") == 1

        param_svg = root / "parametrized.svg"
        param_svg_run = assert_same_stdout(binary, ["--parametrized", "--svg", str(param_svg), "pa.json", "pb.json"], param_two_run, cwd=root, runner=run_ok)
        param_svg_text = check_parametrized_svg_file(
            param_svg, "p", "time_wall_clock", param_files, "two-file parametrized svg"
        )
        param_root = ET.fromstring(param_svg_text)
        param_ns = "{http://www.w3.org/2000/svg}"
        param_groups = param_root.findall(param_ns + "g")
        assert len(param_groups) == 2, len(param_groups)
        assert param_root.find(param_ns + "title").text == (
            "hyperfart-plot parametrized: p vs time_wall_clock"
        )
        panel1_lines = param_groups[0].findall(param_ns + "line")
        panel2_lines = param_groups[1].findall(param_ns + "line")
        assert [
            (line.attrib["x1"], line.attrib["y1"], line.attrib["x2"], line.attrib["y2"])
            for line in panel1_lines[2:]
        ] == [
            ("60", "250", "60", "245"),
            ("60", "250", "65", "250"),
            ("60", "245", "65", "245"),
            ("293", "225", "293", "213"),
            ("288", "225", "298", "225"),
            ("288", "213", "298", "213"),
        ]
        assert [
            (line.attrib["x1"], line.attrib["y1"], line.attrib["x2"], line.attrib["y2"])
            for line in panel2_lines[2:]
        ] == [
            ("293", "439", "293", "422"),
            ("288", "439", "298", "439"),
            ("288", "422", "298", "422"),
            ("760", "413", "760", "390"),
            ("755", "413", "760", "413"),
            ("755", "390", "760", "390"),
        ]
        panel1_circles = param_groups[0].findall(param_ns + "circle")
        panel2_circles = param_groups[1].findall(param_ns + "circle")
        assert [(circle.attrib["cx"], circle.attrib["cy"]) for circle in panel1_circles] == [
            ("60", "248"),
            ("293", "219"),
        ]
        assert [(circle.attrib["cx"], circle.attrib["cy"]) for circle in panel2_circles] == [
            ("293", "430"),
            ("760", "402"),
        ]
        assert panel1_circles[1].attrib["cx"] == "293"
        assert panel1_circles[1].attrib["cx"] != "760"
        assert panel2_circles[0].attrib["cx"] == "293"
        assert panel2_circles[0].attrib["cx"] != "60"
        assert panel1_circles[1].attrib["cy"] == "219"
        assert panel1_circles[1].attrib["cy"] != "166"

        param_svg_repeat = root / "parametrized-repeat.svg"
        assert_same_file_bytes(binary, ["--parametrized", "--svg", str(param_svg_repeat), "pa.json", "pb.json"], param_svg_repeat, param_svg, cwd=root, expected_stdout=param_svg_run.stdout)

        env_param_svg = root / "parametrized-env.svg"
        assert_same_file_bytes(
            binary,
            ["--parametrized", "--svg", str(env_param_svg), "pa.json", "pb.json"],
            env_param_svg,
            param_svg,
            cwd=root,
            expected_stdout=param_svg_run.stdout,
            runner=run_ok,
        )
        for locale_env in (
            {"PATH": "/nonexistent", "LC_ALL": "C"},
            {"PATH": "/nonexistent", "LC_ALL": "C.UTF-8", "COLUMNS": "40"},
        ):
            locale_run = subprocess.run(
                [str(binary), "--parametrized", "pa.json", "pb.json"],
                capture_output=True,
                text=True,
                timeout=10,
                env=locale_env,
                cwd=root,
            )
            assert locale_run.returncode == 0, locale_run.stderr
            assert locale_run.stdout == param_two_run.stdout
            assert locale_run.stderr == "", locale_run.stderr
        print("ok: deterministic self-contained SVG parametrized and shared scale")

        special_param_metric = "metric&<m>"
        special_param_name = "p&<\"'\u0001"
        special_param_command = "esc & <x> \"q\" 's'\u0001"
        special_param_doc = make_param_document(
            [
                make_param_result(
                    special_param_command,
                    [1.0, 2.0],
                    special_param_name,
                    "1",
                    metric=special_param_metric,
                )
            ],
            metric=special_param_metric,
        )
        special_param_file = "escape&param.json"
        write_json(root / special_param_file, special_param_doc)
        special_param_svg = root / "special-parametrized.svg"
        special_param_run = run_ok(
            binary,
            ["--parametrized", "--svg", str(special_param_svg), special_param_file],
            cwd=root,
        )
        assert "Parametrized (parameter: " in special_param_run.stdout
        special_param_data = special_param_svg.read_bytes()
        special_param_root = assert_xml_without_control_bytes(
            special_param_data, "special parametrized svg"
        )
        special_param_raw = special_param_data.decode("utf-8")
        for escaped in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
            assert escaped in special_param_raw, escaped
        assert "escape&amp;param.json" in special_param_raw
        assert b"\xef\xbf\xbd" in special_param_data
        special_param_joined = "\n".join(
            element.text or ""
            for element in special_param_root.iter("{http://www.w3.org/2000/svg}text")
        )
        assert "\ufffd" in special_param_joined
        assert special_param_metric in special_param_joined
        assert "p&<\"'\ufffd" in special_param_joined
        assert special_param_command not in special_param_joined
        assert special_param_command in special_param_run.stdout

        multi_param_doc = make_param_document([make_param_result("multi", [1.0, 2.0], "p", "1")])
        multi_param_doc["results"][0]["parameters"]["q"] = {"value": "2"}
        write_json(root / "multi-param.json", multi_param_doc)
        multi_param_run = run_ok(binary, ["multi-param.json"], cwd=root)
        assert "Parametrized" not in multi_param_run.stdout
        multi_param_sections = parse_sections(multi_param_run.stdout, 1)
        check_section(
            multi_param_sections[0],
            "multi-param.json",
            "hyperfine 2.0.0",
            "time_wall_clock",
            ["multi"],
            {"multi": [1.0, 2.0]},
            "multi parameter default summary",
        )
        multi_param_fail = run_plot(binary, ["--parametrized", "multi-param.json"], cwd=root)
        assert multi_param_fail.returncode == 1, multi_param_fail.returncode
        assert multi_param_fail.stdout == "", multi_param_fail.stdout
        assert "Error:" in multi_param_fail.stderr
        assert "exactly one parameter" in multi_param_fail.stderr

        param_mem_doc = make_param_document(
            [
                {
                    "command": "mem",
                    "parameters": {"p": {"value": "3"}},
                    "measurements": [
                        {
                            "memory_peak_resident": {"value": 2048.0},
                            "time_wall_clock": {"value": value, "unit": "second"},
                        }
                        for value in (9.0, 10.0, 11.0)
                    ],
                }
            ],
            metric="memory_peak_resident",
        )
        write_json(root / "param-mem.json", param_mem_doc)
        explicit_param_metric_run = run_checked(
            binary,
            plot_args("--parametrized", "--metric", "time_wall_clock", "pa.json", "param-mem.json"),
            cwd=root
        )
        assert (
            "Parametrized (parameter: p, metric: time_wall_clock):"
            in explicit_param_metric_run.stdout
        )
        assert "param-mem.json" in explicit_param_metric_run.stdout

        raw_param_ok = {"time_wall_clock": {"value": 1.0}}
        error_docs = {
            "err-missing.json": make_param_document(
                [{"command": "a", "measurements": [raw_param_ok]}]
            ),
            "err-array.json": make_param_document(
                [{"command": "a", "parameters": [], "measurements": [raw_param_ok]}]
            ),
            "err-zero.json": make_param_document(
                [{"command": "a", "parameters": {}, "measurements": [raw_param_ok]}]
            ),
            "err-multi.json": make_param_document(
                [
                    {
                        "command": "a",
                        "parameters": {"p": {"value": "1"}, "q": {"value": "2"}},
                        "measurements": [raw_param_ok],
                    }
                ]
            ),
            "err-missing-value.json": make_param_document(
                [
                    {
                        "command": "a",
                        "parameters": {"p": {}},
                        "measurements": [raw_param_ok],
                    }
                ]
            ),
            "err-bad-value-object.json": make_param_document(
                [
                    {
                        "command": "a",
                        "parameters": {"p": 2},
                        "measurements": [raw_param_ok],
                    }
                ]
            ),
            "err-nonnumeric.json": make_param_document(
                [
                    {
                        "command": "a",
                        "parameters": {"p": {"value": "fast"}},
                        "measurements": [raw_param_ok],
                    }
                ]
            ),
            "err-whitespace.json": make_param_document(
                [
                    {
                        "command": "a",
                        "parameters": {"p": {"value": " 1"}},
                        "measurements": [raw_param_ok],
                    }
                ]
            ),
            "err-nan.json": make_param_document(
                [
                    {
                        "command": "a",
                        "parameters": {"p": {"value": "NaN"}},
                        "measurements": [raw_param_ok],
                    }
                ]
            ),
            "err-inf.json": make_param_document(
                [
                    {
                        "command": "a",
                        "parameters": {"p": {"value": "Inf"}},
                        "measurements": [raw_param_ok],
                    }
                ]
            ),
            "err-overflow.json": make_param_document(
                [
                    {
                        "command": "a",
                        "parameters": {"p": {"value": "1e999"}},
                        "measurements": [raw_param_ok],
                    }
                ]
            ),
            "err-mismatch-within.json": make_param_document(
                [
                    make_param_result("a", [9.0, 10.0, 11.0], "p", "1"),
                    make_param_result("b", [18.0, 20.0, 22.0], "q", "2"),
                ]
            ),
            "err-mismatch-file.json": make_param_document(
                [make_param_result("c", [9.0, 10.0, 11.0], "q", "1")]
            ),
            "err-metric.json": make_param_document(
                [
                    {
                        "command": "mem",
                        "parameters": {"p": {"value": "1"}},
                        "measurements": [
                            {"memory_peak_resident": {"value": value}}
                            for value in (1024.0, 2048.0, 3072.0)
                        ],
                    }
                ],
                metric="memory_peak_resident",
            ),
        }
        for name, document in error_docs.items():
            write_json(root / name, document)
        error_param_cases = [
            (
                "err-missing.json",
                "missing-parameters",
                ["err-missing.json"],
                "missing required field 'parameters'",
            ),
            ( "err-array.json", "non-object-parameters", ["err-array.json"], "must be an object", ),
            ( "err-zero.json", "zero-parameters", ["err-zero.json"], "exactly one parameter", ),
            ( "err-multi.json", "multiple-parameters", ["err-multi.json"], "exactly one parameter", ),
            ( "err-missing-value.json", "missing-value", ["err-missing-value.json"], "missing field 'value'", ),
            (
                "err-bad-value-object.json",
                "bad-value-object",
                ["err-bad-value-object.json"],
                "must be an object",
            ),
            ( "err-nonnumeric.json", "nonnumeric-string", ["err-nonnumeric.json"], "finite decimal number", ),
            ( "err-whitespace.json", "whitespace-string", ["err-whitespace.json"], "finite decimal number", ),
            ("err-nan.json", "nan-string", ["err-nan.json"], "finite decimal number"),
            ("err-inf.json", "inf-string", ["err-inf.json"], "finite decimal number"),
            ( "err-overflow.json", "overflow-string", ["err-overflow.json"], "finite decimal number", ),
            (
                "err-mismatch-within.json",
                "parameter-name-mismatch-result",
                ["err-mismatch-within.json"],
                "parameter name",
            ),
            (
                "err-mismatch-file.json",
                "parameter-name-mismatch-file",
                ["pa.json", "err-mismatch-file.json"],
                "parameter name",
            ),
            (
                "err-metric.json",
                "parametrized-metric-mismatch",
                ["pa.json", "err-metric.json"],
                "different metrics",
            ),
        ]
        for index, (_, label, args, expected) in enumerate(error_param_cases):
            failed = run_plot(binary, ["--parametrized", *args], cwd=root)
            assert failed.returncode == 1, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert "Error:" in failed.stderr, (label, failed.stderr)
            assert expected in failed.stderr, (label, expected, failed.stderr)
            target = root / ("param-error-%d.svg" % index)
            failed_svg = run_plot(binary, ["--parametrized", "--svg", str(target), *args], cwd=root)
            assert failed_svg.returncode == 1, (label, failed_svg.returncode)
            assert failed_svg.stdout == "", (label, failed_svg.stdout)
            assert "Error:" in failed_svg.stderr, (label, failed_svg.stderr)
            assert expected in failed_svg.stderr, (label, expected, failed_svg.stderr)
            assert not target.exists(), (label, target)

        param_option_failures = (
            ( ["--parametrized", "--parametrized", "pa.json"], "parametrized duplicate", None, ),
            (["--parametrized"], "parametrized zero files", None),
            (['--parametrized', '--svg', str(root / 'param-zero.svg')], 'parametrized svg zero files', root / 'param-zero.svg'),
            (
                [
                    "--parametrized",
                    "--histogram",
                    "--svg",
                    str(root / "param-hist.svg"),
                    "pa.json",
                ],
                "parametrized histogram svg",
                root / "param-hist.svg",
            ),
            (
                [
                    "--parametrized",
                    "--progression",
                    "--svg",
                    str(root / "param-prog.svg"),
                    "pa.json",
                ],
                "parametrized progression svg",
                root / "param-prog.svg",
            ),
            (
                [
                    "--parametrized",
                    "--whisker",
                    "--svg",
                    str(root / "param-whisk.svg"),
                    "pa.json",
                ],
                "parametrized whisker svg",
                root / "param-whisk.svg",
            ),
            (
                [
                    "--parametrized",
                    "--comparison",
                    "--svg",
                    str(root / "param-comp.svg"),
                    "pa.json",
                    "pa.json",
                ],
                "parametrized comparison svg",
                root / "param-comp.svg",
            ),
            (["--parametrized", "--bins", "3", "pa.json"], "parametrized bins", None),
            (
                [
                    "--parametrized",
                    "--svg",
                    str(root / "param-bins.svg"),
                    "--bins",
                    "3",
                    "pa.json",
                ],
                "parametrized svg bins",
                root / "param-bins.svg",
            ),
            ( ["--parametrized", "--svg", "-", "pa.json"], "parametrized svg dash", None, ),
            ( ["--parametrized", "--svg=-", "pa.json"], "parametrized svg equals dash", None, ),
            (['--parametrized', '--moving-average-width', '3', 'pa.json'], 'parametrized width requires progression', None),
            (['--parametrized', '--no-moving-average', 'pa.json'], 'parametrized no-moving-average requires progression', None),
        )
        check_usage_cases(
            binary,
            param_option_failures,
            cwd=root,
            shape="target",
            stderr_contains="error:",
            usage="Usage:",
        )
        assert not (root / "-").exists()
        print("ok: parametrized validation and option errors exit as documented")

        html_chart_cases = (
            (
                "histogram",
                ["--html"],
                ["--svg"],
                [str(hyperfine_path)],
                "hyperfart-plot histogram: time_wall_clock",
                "html histogram",
            ),
            (
                "progression",
                ["--progression", "--html"],
                ["--progression", "--svg"],
                [str(hyperfine_path)],
                "hyperfart-plot progression: time_wall_clock",
                "html progression",
            ),
            (
                "whisker",
                ["--whisker", "--html"],
                ["--whisker", "--svg"],
                [str(whisker_path)],
                "hyperfart-plot whisker: time_wall_clock",
                "html whisker",
            ),
            (
                "comparison",
                ["--comparison", "--html"],
                ["--comparison", "--svg"],
                ["c1.json", "c2.json"],
                "hyperfart-plot comparison: time_wall_clock",
                "html comparison",
            ),
            (
                "parametrized",
                ["--parametrized", "--html"],
                ["--parametrized", "--svg"],
                ["pa.json", "pb.json"],
                "hyperfart-plot parametrized: p vs time_wall_clock",
                "html parametrized",
            ),
        )
        for (
            name,
            html_prefix,
            svg_prefix,
            inputs,
            expected_title,
            label,
        ) in html_chart_cases:
            svg_path = root / ("html-%s.svg" % name)
            html_path = root / ("html-%s.html" % name)
            svg_run = run_ok(binary, [*svg_prefix, str(svg_path), *inputs], cwd=root, label=label)
            html_run = assert_same_stdout(binary, [*html_prefix, str(html_path), *inputs], svg_run, cwd=root, label=label, runner=run_ok)
            assert html_path.is_file(), label
            check_html_file(html_path, svg_path, expected_title, label)
            html_repeat = root / ("html-%s-repeat.html" % name)
            assert_same_file_bytes(
                binary,
                [*html_prefix, str(html_repeat), *inputs],
                html_repeat,
                html_path,
                cwd=root,
                label=label,
                expected_stdout=html_run.stdout,
            )
            env_html = root / ("html-%s-env.html" % name)
            assert_same_file_bytes(
                binary,
                [*html_prefix, str(env_html), *inputs],
                env_html,
                html_path,
                cwd=root,
                label=label,
                expected_stdout=html_run.stdout,
                runner=run_ok,
            )

        html_bins_svg = root / "html-bins.svg"
        html_bins_path = root / "html-bins.html"
        html_bins_svg_run = run_checked(
            binary,
            ["--bins=3", "--svg=" + str(html_bins_svg), str(hyperfine_path)],
            cwd=root,
        )
        html_bins_run = assert_same_stdout(binary, ["--bins=3", "--html=" + str(html_bins_path), str(hyperfine_path)], html_bins_svg_run, cwd=root, runner=run_ok)
        check_html_file(
            html_bins_path,
            html_bins_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "html bins=3",
        )

        special_html_svg = root / "special-metric.svg"
        special_html_path = root / "special-metric.html"
        special_svg_run = run_checked(
            binary, ["--svg", str(special_html_svg), special_param_file], cwd=root
        )
        assert_same_stdout(binary, ["--html", str(special_html_path), special_param_file], special_svg_run, cwd=root)
        check_html_file(
            special_html_path,
            special_html_svg,
            "hyperfart-plot histogram: metric&amp;&lt;m&gt;",
            "special metric html title",
        )
        print("ok: self-contained deterministic HTML charts")

        html_error_cases = (
            (
                [
                    "--html",
                    str(root / "dup1.html"),
                    "--html",
                    str(root / "dup2.html"),
                    str(hyperfine_path),
                ],
                "html duplicate",
                root / "dup1.html",
            ),
            (["--html"], "html missing value", None),
            (["--html=", str(hyperfine_path)], "html empty value", None),
            (["--html", "-", str(hyperfine_path)], "html dash", None),
            (["--html=-", str(hyperfine_path)], "html equals dash", None),
            (
                [
                    "--svg",
                    str(root / "both-svg.svg"),
                    "--html",
                    str(root / "both.html"),
                    str(hyperfine_path),
                ],
                "html svg combined",
                root / "both.html",
            ),
            (
                [
                    "--html",
                    str(root / "sel1.html"),
                    "--histogram",
                    "--progression",
                    str(hyperfine_path),
                ],
                "html histogram progression conflict",
                root / "sel1.html",
            ),
            (
                [
                    "--html",
                    str(root / "sel2.html"),
                    "--progression",
                    "--whisker",
                    str(hyperfine_path),
                ],
                "html progression whisker conflict",
                root / "sel2.html",
            ),
            (
                [
                    "--bins",
                    "3",
                    "--progression",
                    "--html",
                    str(root / "bins-prog.html"),
                    str(hyperfine_path),
                ],
                "html progression bins",
                root / "bins-prog.html",
            ),
            (
                [
                    "--bins",
                    "3",
                    "--whisker",
                    "--html",
                    str(root / "bins-whisk.html"),
                    str(whisker_path),
                ],
                "html whisker bins",
                root / "bins-whisk.html",
            ),
            (
                [
                    "--bins",
                    "3",
                    "--comparison",
                    "--html",
                    str(root / "bins-comp.html"),
                    "c1.json",
                    "c2.json",
                ],
                "html comparison bins",
                root / "bins-comp.html",
            ),
            (
                [
                    "--bins",
                    "3",
                    "--parametrized",
                    "--html",
                    str(root / "bins-param.html"),
                    "pa.json",
                    "pb.json",
                ],
                "html parametrized bins",
                root / "bins-param.html",
            ),
            ( ["--html", str(root / "zero-hist.html")], "html histogram zero files", root / "zero-hist.html", ),
            (
                ["--histogram", "--html", str(root / "zero-hist2.html")],
                "html explicit histogram zero files",
                root / "zero-hist2.html",
            ),
            (
                [
                    "--histogram",
                    "--html",
                    str(root / "multi-hist.html"),
                    str(hyperfine_path),
                    str(hyperfart_path),
                ],
                "html histogram multiple files",
                root / "multi-hist.html",
            ),
            (['--progression', '--html', str(root / 'zero-prog.html')], 'html progression zero files', root / 'zero-prog.html'),
            (
                [
                    "--progression",
                    "--html",
                    str(root / "multi-prog.html"),
                    str(hyperfine_path),
                    str(hyperfart_path),
                ],
                "html progression multiple files",
                root / "multi-prog.html",
            ),
            (['--whisker', '--html', str(root / 'zero-whisk.html')], 'html whisker zero files', root / 'zero-whisk.html'),
            (
                [
                    "--whisker",
                    "--html",
                    str(root / "multi-whisk.html"),
                    str(hyperfine_path),
                    str(hyperfart_path),
                ],
                "html whisker multiple files",
                root / "multi-whisk.html",
            ),
            (['--comparison', '--html', str(root / 'zero-comp.html')], 'html comparison zero files', root / 'zero-comp.html'),
            (
                ["--parametrized", "--html", str(root / "zero-param.html")],
                "html parametrized zero files",
                root / "zero-param.html",
            ),
        )
        check_usage_cases(
            binary,
            html_error_cases,
            cwd=root,
            shape="target",
            stderr_contains="error:",
            usage="Usage:",
        )
        assert not (root / "-").exists()
        assert not (root / "both-svg.svg").exists()
        print("ok: HTML option and input errors exit 2")

        unwritable_html = root / "missing-dir" / "out.html"
        unwritable_html_run = run_plot(
            binary, ["--html", str(unwritable_html), str(hyperfine_path)], cwd=root
        )
        assert unwritable_html_run.returncode == 1, unwritable_html_run.returncode
        assert unwritable_html_run.stdout == "", unwritable_html_run.stdout
        assert "Error:" in unwritable_html_run.stderr, unwritable_html_run.stderr
        assert not unwritable_html.exists()
        invalid_html = root / "invalid-input.html"
        invalid_html_run = run_plot(
            binary, ["--html", str(invalid_html), str(root / "missing.json")], cwd=root
        )
        assert invalid_html_run.returncode == 1, invalid_html_run.returncode
        assert invalid_html_run.stdout == "", invalid_html_run.stdout
        assert "Error:" in invalid_html_run.stderr, invalid_html_run.stderr
        assert not invalid_html.exists()
        invalid_param_html = root / "invalid-param.html"
        invalid_param_html_run = run_plot(
            binary,
            plot_args("--parametrized", "--html", invalid_param_html, "pa.json", "err-metric.json"),
            cwd=root
        )
        assert invalid_param_html_run.returncode == 1, invalid_param_html_run.returncode
        assert invalid_param_html_run.stdout == "", invalid_param_html_run.stdout
        assert "Error:" in invalid_param_html_run.stderr, invalid_param_html_run.stderr
        assert not invalid_param_html.exists()
        print("ok: HTML write and input errors exit 1 without partial output")

        named_commands = ["raw-one", "raw-two"]
        named_display = ["alpha task", "beta task"]
        named_values = {"raw-one": [1.0, 3.0], "raw-two": [2.0, 4.0]}
        named_doc = make_document(
            [
                time_result(command, named_values[command], name=named_display[index])
                for index, command in enumerate(named_commands)
            ]
        )
        named_path = root / "named.json"
        write_json(named_path, named_doc)
        named_other_values = {"other-one": [2.0, 4.0], "other-two": [4.0, 8.0]}
        named_other_doc = make_document(
            [
                time_result(command, named_other_values[command], name=named_display[index])
                for index, command in enumerate(["other-one", "other-two"])
            ]
        )
        write_json(root / "named-other.json", named_other_doc)
        named_mismatch_doc = json.loads(json.dumps(named_doc))
        named_mismatch_doc["results"][1]["name"] = "gamma task"
        write_json(root / "named-mismatch.json", named_mismatch_doc)

        named_charts_run, named_sections = run_sections(binary, ["--histogram", "--progression", "--whisker", "named.json"], 1, cwd=root, ok=True)
        check_section(
            named_sections[0],
            "named.json",
            "hyperfine 2.0.0",
            "time_wall_clock",
            named_commands,
            named_values,
            "named display summary",
            display_commands=named_display,
        )
        assert [command["command"] for command in named_sections[0]["commands"]] == named_display
        assert_same_stdout(binary, ["--histogram", "--progression", "--whisker", "named.json"], named_charts_run, cwd=root)

        named_hist_svg = root / "named-hist.svg"
        run_checked( binary, ["--svg", str(named_hist_svg), "named.json"], cwd=root )
        check_svg(
            named_hist_svg,
            "time_wall_clock",
            named_commands,
            named_values,
            10,
            "named histogram svg",
            display_commands=named_display,
        )
        named_hist_svg_repeat = root / "named-hist-repeat.svg"
        assert_same_file_bytes(binary, ["--svg", str(named_hist_svg_repeat), "named.json"], named_hist_svg_repeat, named_hist_svg, cwd=root)

        named_hist_html = root / "named-hist.html"
        run_checked( binary, ["--html", str(named_hist_html), "named.json"], cwd=root )
        check_html_file(
            named_hist_html,
            named_hist_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "named histogram html",
        )
        named_hist_html_repeat = root / "named-hist-repeat.html"
        assert_same_file_bytes(binary, ["--html", str(named_hist_html_repeat), "named.json"], named_hist_html_repeat, named_hist_html, cwd=root)

        named_prog_svg = root / "named-prog.svg"
        run_checked(
            binary,
            ["--progression", "--svg", str(named_prog_svg), "named.json"],
            cwd=root,
        )
        check_progression_svg(
            named_prog_svg,
            "time_wall_clock",
            named_commands,
            named_values,
            [1, 1],
            "named progression svg",
            display_commands=named_display,
        )

        named_whisk_svg = root / "named-whisk.svg"
        run_checked( binary, ["--whisker", "--svg", str(named_whisk_svg), "named.json"], cwd=root )
        check_whisker_svg(
            named_whisk_svg,
            "time_wall_clock",
            named_commands,
            named_values,
            "named whisker svg",
            display_commands=named_display,
        )

        named_comp_run = run_ok(
            binary, ["--comparison", "named.json", "named-other.json"], cwd=root
        )
        _, _, named_comp_section = split_comparison_output(named_comp_run.stdout)
        check_comparison_section(
            named_comp_section,
            "time_wall_clock",
            named_display,
            ["named.json", "named-other.json"],
            [[2.0, 3.0], [3.0, 6.0]],
            "named comparison section",
        )
        named_comp_svg = root / "named-comparison.svg"
        run_checked(
            binary,
            plot_args("--comparison", "--svg", named_comp_svg, "named.json", "named-other.json"),
            cwd=root
        )
        check_comparison_svg_file(
            named_comp_svg,
            "time_wall_clock",
            named_display,
            ["named.json", "named-other.json"],
            [[2.0, 3.0], [3.0, 6.0]],
            "named comparison svg",
        )

        named_param_doc = make_param_document(
            [
                {
                    **make_param_result("param-raw", [1.0, 2.0, 3.0], "p", "1"),
                    "name": "param display",
                }
            ]
        )
        write_json(root / "named-param.json", named_param_doc)
        named_param_run = run_checked(binary, ["--parametrized", "named-param.json"], cwd=root)
        named_param_file_part, named_param_text = split_parametrized_output(named_param_run.stdout)
        named_param_sections = parse_sections(named_param_file_part, 1)
        assert len(named_param_sections[0]["commands"]) == 1
        assert named_param_sections[0]["commands"][0]["command"] == ("param display")
        assert parse_int(named_param_sections[0]["commands"][0]["fields"], "Count") == 3
        assert named_param_text == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [
                {
                    "path": "named-param.json",
                    "points": [("param display", 1.0, 2.0, 1.0)],
                }
            ],
        )
        named_param_svg = root / "named-param.svg"
        run_checked(
            binary,
            ["--parametrized", "--svg", str(named_param_svg), "named-param.json"],
            cwd=root,
        )
        check_parametrized_svg_file(
            named_param_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "named-param.json",
                    "points": [("param display", 1.0, 2.0, 1.0)],
                }
            ],
            "named parametrized svg",
        )

        named_mismatch_target = root / "named-mismatch.svg"
        named_mismatch_run = run_plot(
            binary,
            plot_args(
                "--comparison", "--svg", named_mismatch_target, "named.json", "named-mismatch.json"
            ),
            cwd=root
        )
        assert named_mismatch_run.returncode == 1, named_mismatch_run.returncode
        assert named_mismatch_run.stdout == "", named_mismatch_run.stdout
        assert "Error:" in named_mismatch_run.stderr, named_mismatch_run.stderr
        assert "command list mismatch" in named_mismatch_run.stderr, named_mismatch_run.stderr
        assert not named_mismatch_target.exists(), named_mismatch_target
        print("ok: result name drives terminal headings, chart labels, and comparison matching")

        def labels_args(*options, file="named.json"):
            return [*options, file]

        def replace_label_headers(text: str, labels: list[str]) -> str:
            normalized = text
            for index, label in enumerate(labels, start=1):
                normalized = normalized.replace(
                    "  Histogram for Command %d: %s (bins=" % (index, label),
                    "  Histogram for Command %d (bins=" % index,
                )
                normalized = normalized.replace(
                    "  Whisker for Command %d: %s (samples=" % (index, label),
                    "  Whisker for Command %d (samples=" % index,
                )
            return normalized

        def check_label_pair(options, labels, file="named.json"):
            plain = run_checked(binary, labels_args(*options, file=file), cwd=root)
            labeled = run_checked(
                binary, labels_args(*options, "--labels", labels, file=file), cwd=root
            )
            assert replace_label_headers(labeled.stdout, labels.split(",")) == plain.stdout
            return plain, labeled

        labels_hist_run = run_ok(
            binary, labels_args("--histogram", "--labels", "A,B"), cwd=root
        )
        assert "  Histogram for Command 1: A (bins=10, samples=2):\n" in labels_hist_run.stdout
        assert "  Histogram for Command 2: B (bins=10, samples=2):\n" in labels_hist_run.stdout
        assert "1: alpha task" in labels_hist_run.stdout
        assert "2: beta task" in labels_hist_run.stdout
        labels_hist_sections = parse_output(labels_hist_run.stdout)
        assert labels_hist_sections[0]["commands"][0]["histogram"]["label"] == "A"
        assert labels_hist_sections[0]["commands"][1]["histogram"]["label"] == "B"
        assert_same_stdout(
            binary, labels_args("--labels=A,B", "--histogram"), labels_hist_run, cwd=root
        )
        assert_same_stdout(
            binary, labels_args("--histogram", "--labels", "A,B"), labels_hist_run, cwd=root
        )

        labels_whisk_run = run_ok(
            binary, labels_args("--whisker", "--labels", "A,B"), cwd=root
        )
        assert "  Whisker for Command 1: A (samples=2):\n" in labels_whisk_run.stdout
        assert "  Whisker for Command 2: B (samples=2):\n" in labels_whisk_run.stdout
        assert "1: alpha task" in labels_whisk_run.stdout
        assert "2: beta task" in labels_whisk_run.stdout
        labels_whisk_sections = parse_output(labels_whisk_run.stdout)
        assert labels_whisk_sections[0]["commands"][0]["whisker"]["label"] == "A"
        assert labels_whisk_sections[0]["commands"][1]["whisker"]["label"] == "B"

        labels_space_run = run_checked(
            binary, labels_args("--histogram", "--labels", "A, B"), cwd=root
        )
        assert "  Histogram for Command 1: A (bins=10, samples=2):\n" in (labels_space_run.stdout)
        assert "  Histogram for Command 2:  B (bins=10, samples=2):\n" in (labels_space_run.stdout)
        labels_distinct_space_run = run_checked(
            binary, labels_args("--histogram", "--labels", "A, A"), cwd=root
        )
        assert "  Histogram for Command 1: A (bins=10, samples=2):\n" in (
            labels_distinct_space_run.stdout
        )
        assert "  Histogram for Command 2:  A (bins=10, samples=2):\n" in (
            labels_distinct_space_run.stdout
        )

        labels_hist_svg = root / "labels-hist.svg"
        run_checked(
            binary, labels_args("--labels", "A,B", "--svg", str(labels_hist_svg)), cwd=root
        )
        check_svg(
            labels_hist_svg,
            "time_wall_clock",
            named_commands,
            named_values,
            10,
            "labels histogram svg",
            display_commands=["A", "B"],
        )
        labels_hist_svg_bytes = labels_hist_svg.read_bytes()
        run_checked(
            binary, labels_args("--labels=A,B", "--svg", str(labels_hist_svg)), cwd=root
        )
        assert labels_hist_svg.read_bytes() == labels_hist_svg_bytes
        labels_hist_html = root / "labels-hist.html"
        run_checked(
            binary, labels_args("--labels", "A,B", "--html", str(labels_hist_html)), cwd=root
        )
        check_html_file(
            labels_hist_html,
            labels_hist_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "labels histogram html",
        )
        labels_hist_html_bytes = labels_hist_html.read_bytes()
        run_checked(
            binary, labels_args("--labels=A,B", "--html", str(labels_hist_html)), cwd=root
        )
        assert labels_hist_html.read_bytes() == labels_hist_html_bytes

        labels_special_svg = root / "labels-special-hist.svg"
        run_checked(
            binary,
            labels_args("--labels", "A & <B>,C", "--svg", str(labels_special_svg)),
            cwd=root,
        )
        labels_special_text = labels_special_svg.read_text(encoding="utf-8")
        assert "Command 1: A &amp; &lt;B&gt;</text>" in labels_special_text
        assert "A & <B>" not in labels_special_text
        labels_special_html = root / "labels-special-hist.html"
        run_checked(
            binary,
            labels_args("--labels", "A & <B>,C", "--html", str(labels_special_html)),
            cwd=root,
        )
        check_html_file(
            labels_special_html,
            labels_special_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "labels special histogram html",
        )
        labels_special_terminal = run_checked(
            binary, labels_args("--histogram", "--labels", "A & <B>,C"), cwd=root
        )
        assert (
            "  Histogram for Command 1: A & <B> (bins=10, samples=2):\n"
            in labels_special_terminal.stdout
        )

        labels_whisk_svg = root / "labels-whisk.svg"
        run_checked(
            binary,
            labels_args("--whisker", "--labels=A,B", "--svg", str(labels_whisk_svg)),
            cwd=root,
        )
        check_whisker_svg(
            labels_whisk_svg,
            "time_wall_clock",
            named_commands,
            named_values,
            "labels whisker svg",
            display_commands=["A", "B"],
        )
        labels_whisk_svg_bytes = labels_whisk_svg.read_bytes()
        run_checked(
            binary,
            labels_args("--whisker", "--labels", "A,B", "--svg", str(labels_whisk_svg)),
            cwd=root,
        )
        assert labels_whisk_svg.read_bytes() == labels_whisk_svg_bytes
        labels_whisk_html = root / "labels-whisk.html"
        run_checked(
            binary,
            labels_args("--whisker", "--labels", "A,B", "--html", str(labels_whisk_html)),
            cwd=root,
        )
        check_html_file(
            labels_whisk_html,
            labels_whisk_svg,
            "hyperfart-plot whisker: time_wall_clock",
            "labels whisker html",
        )
        labels_whisk_html_bytes = labels_whisk_html.read_bytes()
        run_checked(
            binary,
            labels_args("--whisker", "--labels=A,B", "--html", str(labels_whisk_html)),
            cwd=root,
        )
        assert labels_whisk_html.read_bytes() == labels_whisk_html_bytes
        labels_whisk_special_svg = root / "labels-special-whisk.svg"
        run_checked(
            binary,
            labels_args(
                "--whisker", "--labels", "A & <B>,C", "--svg", str(labels_whisk_special_svg)
            ),
            cwd=root,
        )
        assert "Command 1: A &amp; &lt;B&gt;</text>" in labels_whisk_special_svg.read_text(
            encoding="utf-8"
        )

        labels_sort_values = {
            "slow-raw": [10.0, 20.0, 30.0],
            "fast-raw": [1.0, 2.0, 3.0],
        }
        labels_sort_doc = make_document(
            [
                time_result("slow-raw", labels_sort_values["slow-raw"], name="slow name"),
                time_result("fast-raw", labels_sort_values["fast-raw"]),
            ]
        )
        write_json(root / "labels-sort.json", labels_sort_doc)
        labels_sort_terminal = run_checked(
            binary,
            labels_args(
                "--whisker", "--sort-by", "median", "--labels", "SLOW,FAST",
                file="labels-sort.json",
            ),
            cwd=root,
        )
        assert "  Whisker for Command 2: FAST (samples=3):\n" in labels_sort_terminal.stdout
        assert "  Whisker for Command 1: SLOW (samples=3):\n" in labels_sort_terminal.stdout
        assert labels_sort_terminal.stdout.index(
            "  Whisker for Command 2: FAST (samples=3):\n"
        ) < labels_sort_terminal.stdout.index("  Whisker for Command 1: SLOW (samples=3):\n")
        assert "1: slow name" in labels_sort_terminal.stdout
        assert "2: fast-raw" in labels_sort_terminal.stdout
        labels_sort_svg = root / "labels-sort-whisker.svg"
        run_checked(
            binary,
            labels_args(
                "--whisker",
                "--sort-by",
                "median",
                "--labels",
                "SLOW,FAST",
                "--svg",
                str(labels_sort_svg),
                file="labels-sort.json",
            ),
            cwd=root,
        )
        check_whisker_svg(
            labels_sort_svg,
            "time_wall_clock",
            ["fast-raw", "slow-raw"],
            labels_sort_values,
            "labels sorted whisker svg",
            display_commands=["FAST", "SLOW"],
        )
        labels_sort_html = root / "labels-sort-whisker.html"
        run_checked(
            binary,
            labels_args(
                "--whisker",
                "--sort-by",
                "median",
                "--labels",
                "SLOW,FAST",
                "--html",
                str(labels_sort_html),
                file="labels-sort.json",
            ),
            cwd=root,
        )
        check_html_file(
            labels_sort_html,
            labels_sort_svg,
            "hyperfart-plot whisker: time_wall_clock",
            "labels sorted whisker html",
        )

        labels_log_plain, labels_log_labeled = check_label_pair(
            ("--histogram", "--log-count"), "A,B"
        )
        labels_log_sections = parse_output(labels_log_labeled.stdout)
        labels_log_plain_sections = parse_output(labels_log_plain.stdout)
        for index in range(2):
            assert (
                labels_log_sections[0]["commands"][index]["histogram"]["rows"]
                == labels_log_plain_sections[0]["commands"][index]["histogram"]["rows"]
            )

        labels_title_plain_svg = root / "labels-title-plain.svg"
        labels_title_svg = root / "labels-title.svg"
        run_checked(
            binary,
            labels_args(
                "--histogram",
                "--title",
                "Label Title",
                "--svg",
                str(labels_title_plain_svg),
            ),
            cwd=root,
        )
        run_checked(
            binary,
            labels_args(
                "--histogram",
                "--title",
                "Label Title",
                "--labels",
                "A,B",
                "--svg",
                str(labels_title_svg),
            ),
            cwd=root,
        )
        labels_title_text = labels_title_svg.read_text(encoding="utf-8")
        labels_title_plain_text = labels_title_plain_svg.read_text(encoding="utf-8")
        assert "<title>Label Title</title>" in labels_title_text
        assert (
            labels_title_text.replace(
                "Command 1: A</text>", "Command 1: alpha task</text>"
            ).replace("Command 2: B</text>", "Command 2: beta task</text>")
            == labels_title_plain_text
        )

        check_label_pair(
            ("--histogram", "--bins", "3", "--min", "0", "--max", "5"), "A,B"
        )
        labels_bounds_svg_plain = root / "labels-bounds-plain.svg"
        labels_bounds_svg = root / "labels-bounds.svg"
        run_checked(
            binary,
            labels_args(
                "--bins",
                "3",
                "--min",
                "0",
                "--max",
                "5",
                "--svg",
                str(labels_bounds_svg_plain),
            ),
            cwd=root,
        )
        run_checked(
            binary,
            labels_args(
                "--bins",
                "3",
                "--min",
                "0",
                "--max",
                "5",
                "--labels",
                "A,B",
                "--svg",
                str(labels_bounds_svg),
            ),
            cwd=root,
        )
        assert labels_bounds_svg.read_text(encoding="utf-8").replace(
            "Command 1: A</text>", "Command 1: alpha task</text>"
        ).replace(
            "Command 2: B</text>", "Command 2: beta task</text>"
        ) == labels_bounds_svg_plain.read_text(encoding="utf-8")

        check_label_pair(("--histogram", "--progression"), "A,B")
        check_label_pair(("--whisker", "--progression"), "A,B")
        check_label_pair(("--histogram", "--comparison"), "A,B")
        check_label_pair(("--whisker", "--comparison"), "A,B")

        labels_param_doc = make_param_document(
            [make_param_result("param-raw", [1.0, 2.0, 3.0], "p", "1")]
        )
        write_json(root / "labels-param.json", labels_param_doc)
        check_label_pair(("--histogram", "--parametrized"), "P", file="labels-param.json")
        check_label_pair(("--whisker", "--parametrized"), "P", file="labels-param.json")

        labels_default_hist = run_checked(binary, ["--histogram", "named.json"], cwd=root)
        assert "  Histogram for Command 1 (bins=10, samples=2):\n" in labels_default_hist.stdout
        assert "  Histogram for Command 2 (bins=10, samples=2):\n" in labels_default_hist.stdout
        assert "1: alpha task" in labels_default_hist.stdout
        labels_default_whisk_svg = root / "labels-default-whisker.svg"
        run_checked(
            binary,
            labels_args("--whisker", "--svg", str(labels_default_whisk_svg)),
            cwd=root,
        )
        check_whisker_svg(
            labels_default_whisk_svg,
            "time_wall_clock",
            named_commands,
            named_values,
            "labels absent default whisker svg",
            display_commands=named_display,
        )
        assert "Command 1: alpha task</text>" in labels_default_whisk_svg.read_text(
            encoding="utf-8"
        )
        print(
            "ok: --labels labels histogram and whisker panels in terminal, "
            "SVG, and HTML with preserved whitespace, escaping, median sort "
            "reordering, and option combinations"
        )

        labels_error_cases = (
            usage_case(["--histogram", "named.json", "--labels"], "labels missing value", "error: option '--labels' requires a value"),
            usage_case(["--histogram", "--labels", "", "named.json"], "labels empty value", "error: option '--labels' requires a non-empty value"),
            usage_case(["--histogram", "--labels=", "named.json"], "labels equals empty value", "error: option '--labels' requires a non-empty value"),
            usage_case(["--histogram", "--labels", "A,,B", "named.json"], "labels empty middle element", "error: option '--labels' requires non-empty comma-separated labels"),
            usage_case(["--histogram", "--labels", "A,", "named.json"], "labels trailing comma", "error: option '--labels' requires non-empty comma-separated labels"),
            usage_case(["--histogram", "--labels", ",A", "named.json"], "labels leading comma", "error: option '--labels' requires non-empty comma-separated labels"),
            usage_case(["--histogram", "--labels", "A,B", "--labels", "A,B", "named.json"], "labels duplicate option", "error: option '--labels' specified more than once"),
            usage_case(["--histogram", "--labels", "A,B", "--labels=A,B", "named.json"], "labels duplicate mixed option", "error: option '--labels' specified more than once"),
            usage_case(["--histogram", "--labels", "A,A", "named.json"], "labels duplicate string", "error: option '--labels' contains duplicate label 'A'"),
            usage_case(["--histogram", "--labels", "A", "named.json"], "labels count too small", "error: option '--labels' count does not match input result count"),
            usage_case(["--histogram", "--labels", "A,B,C", "named.json"], "labels count too large", "error: option '--labels' count does not match input result count"),
            usage_case(["--histogram", "--svg", "labels-mismatch.svg", "--labels", "A", "named.json"], "labels count mismatch svg", "error: option '--labels' count does not match input result count", root / "labels-mismatch.svg"),
            usage_case(["--histogram", "--html", "labels-mismatch.html", "--labels", "A,B,C", "named.json"], "labels count mismatch html", "error: option '--labels' count does not match input result count", root / "labels-mismatch.html"),
            usage_case(["--histogram", "--labels", "A,B", "named.json", "named.json"], "labels multiple files", "error: option '--labels' requires exactly one input file"),
            usage_case(["--whisker", "--svg", "labels-multi.svg", "--labels", "A,B", "named.json", "named.json"], "labels multiple files svg", "error: option '--labels' requires exactly one input file", root / "labels-multi.svg"),
            usage_case(["--labels", "A,B", "named.json"], "labels alone", "error: option '--labels' requires '--histogram' or '--whisker' output"),
            usage_case(["--progression", "--labels", "A,B", "named.json"], "labels with progression", "error: option '--labels' requires '--histogram' or '--whisker' output"),
            usage_case(["--comparison", "--labels", "A,B", "named.json", "named-other.json"], "labels with comparison", "error: option '--labels' requires '--histogram' or '--whisker' output"),
            usage_case(["--parametrized", "--labels", "P", "labels-param.json"], "labels with parametrized", "error: option '--labels' requires '--histogram' or '--whisker' output"),
            usage_case(["--progression", "--svg", "labels-bad-prog.svg", "--labels", "A,B", "named.json"], "labels with progression svg", "error: option '--labels' requires '--histogram' or '--whisker' output", root / "labels-bad-prog.svg"),
            usage_case(["--progression", "--html", "labels-bad-prog.html", "--labels", "A,B", "named.json"], "labels with progression html", "error: option '--labels' requires '--histogram' or '--whisker' output", root / "labels-bad-prog.html"),
            usage_case(["--comparison", "--svg", "labels-bad-comp.svg", "--labels", "A,B", "named.json", "named-other.json"], "labels with comparison svg", "error: option '--labels' requires '--histogram' or '--whisker' output", root / "labels-bad-comp.svg"),
            usage_case(["--comparison", "--html", "labels-bad-comp.html", "--labels", "A,B", "named.json", "named-other.json"], "labels with comparison html", "error: option '--labels' requires '--histogram' or '--whisker' output", root / "labels-bad-comp.html"),
            usage_case(["--parametrized", "--svg", "labels-bad-param.svg", "--labels", "P", "labels-param.json"], "labels with parametrized svg", "error: option '--labels' requires '--histogram' or '--whisker' output", root / "labels-bad-param.svg"),
            usage_case(["--parametrized", "--html", "labels-bad-param.html", "--labels", "P", "labels-param.json"], "labels with parametrized html", "error: option '--labels' requires '--histogram' or '--whisker' output", root / "labels-bad-param.html"),
            usage_case(["--histogram", "--labels"], "labels missing value without file", "error: option '--labels' requires a value"),
        )
        check_usage_cases(
            binary,
            labels_error_cases,
            cwd=root,
            shape="message_target",
            usage="Usage: hyperfart-plot ",
        )
        print("ok: --labels validation exits 2 with empty stdout, usage, and no chart files")

        def bn_args(*options, files=("named.json", "named-other.json")):
            return ["--comparison", *options, *files]

        bn_third_doc = time_document(
            [
                (comparison_commands[0], (2.0, 3.0, 4.0)),
                (comparison_commands[1], (20.0, 30.0, 40.0)),
            ]
        )
        write_json(root / "bn-third.json", bn_third_doc)

        bn_names = ("--benchmark-names", "baseline,candidate")
        bn_term = run_ok(binary, bn_args(*bn_names), cwd=root)
        bn_file_part, bn_comp_text, bn_section = split_comparison_output(bn_term.stdout)
        check_comparison_section(
            bn_section,
            "time_wall_clock",
            named_display,
            ["baseline", "candidate"],
            [[2.0, 3.0], [3.0, 6.0]],
            "benchmark names named two-file",
        )
        bn_file_sections = parse_sections(bn_file_part, 2)
        assert bn_file_sections[0]["file"] == "named.json"
        assert bn_file_sections[1]["file"] == "named-other.json"
        assert "  Command 1: alpha task\n" in bn_term.stdout
        assert "  Command 2: beta task\n" in bn_term.stdout
        assert "named.json" not in bn_comp_text, bn_comp_text
        assert "named-other.json" not in bn_comp_text, bn_comp_text
        assert_same_stdout(binary, bn_args(*bn_names), bn_term, cwd=root)
        assert_same_stdout(
            binary,
            bn_args("--benchmark-names=baseline,candidate"),
            bn_term,
            cwd=root,
        )

        bn_three = run_ok(
            binary,
            bn_args(
                "--benchmark-names",
                "A,B,C",
                files=("c1.json", "c2.json", "bn-third.json"),
            ),
            cwd=root,
        )
        bn_three_file_part, _, bn_three_section = split_comparison_output(bn_three.stdout)
        check_comparison_section(
            bn_three_section,
            "time_wall_clock",
            comparison_commands,
            ["A", "B", "C"],
            [[2.0, 4.0, 3.0], [20.0, 40.0, 30.0]],
            "benchmark names unnamed three-file",
        )
        assert len(parse_output(bn_three_file_part)) == 3
        assert "    bn-third.json  " not in bn_three.stdout

        bn_mismatch_target = root / "bn-mismatch.svg"
        expect_runtime_error(
            binary,
            bn_args(
                "--svg",
                str(bn_mismatch_target),
                *bn_names,
                files=("named.json", "named-mismatch.json"),
            ),
            "benchmark names mismatch",
            cwd=root,
            stderr_contains=("Error:", "command list mismatch"),
            target=bn_mismatch_target,
        )
        print(
            "ok: --benchmark-names labels terminal comparison rows with "
            "display names and per-file paths unchanged"
        )

        bn_svg = root / "bn-comparison.svg"
        bn_svg_run = run_ok(
            binary, bn_args("--svg", str(bn_svg), *bn_names), cwd=root
        )
        bn_svg_text = check_comparison_svg_file(
            bn_svg,
            "time_wall_clock",
            named_display,
            ["baseline", "candidate"],
            [[2.0, 3.0], [3.0, 6.0]],
            "benchmark names comparison svg",
        )
        assert "1: baseline" in bn_svg_text
        assert "2: candidate" in bn_svg_text
        assert "named.json" not in bn_svg_text
        assert "named-other.json" not in bn_svg_text
        bn_svg_repeat = root / "bn-comparison-repeat.svg"
        bn_svg_repeat_run = assert_same_file_bytes(binary, bn_args("--svg", str(bn_svg_repeat), *bn_names), bn_svg_repeat, bn_svg, cwd=root)
        assert bn_svg_repeat_run.stdout == bn_svg_run.stdout
        bn_svg_eq = root / "bn-comparison-eq.svg"
        run_checked(
            binary,
            bn_args("--svg", str(bn_svg_eq), "--benchmark-names=baseline,candidate"),
            cwd=root,
        )
        assert bn_svg_eq.read_bytes() == bn_svg.read_bytes()

        bn_html = root / "bn-comparison.html"
        bn_html_run = run_ok(
            binary, bn_args("--html", str(bn_html), *bn_names), cwd=root
        )
        bn_html_inline = check_html_file(
            bn_html,
            bn_svg,
            "hyperfart-plot comparison: time_wall_clock",
            "benchmark names comparison html",
        )
        assert "1: baseline" in bn_html_inline
        assert "2: candidate" in bn_html_inline
        assert "named.json" not in bn_html_inline
        assert bn_html_run.stdout == bn_svg_run.stdout

        bn_space = run_checked(
            binary, bn_args("--benchmark-names", "baseline, candidate"), cwd=root
        )
        _, bn_space_comp, bn_space_section = split_comparison_output(bn_space.stdout)
        assert bn_space_section["commands"][0]["rows"][0]["path"] == ("baseline")
        assert bn_space_section["commands"][0]["rows"][1]["path"] == (" candidate")
        assert "     candidate  3.0000000000000000E+000 |" in bn_space_comp
        bn_space_svg = root / "bn-comparison-space.svg"
        run_checked(
            binary,
            bn_args("--svg", str(bn_space_svg), "--benchmark-names", "baseline, candidate"),
            cwd=root,
        )
        bn_space_svg_text = check_comparison_svg_file(
            bn_space_svg,
            "time_wall_clock",
            named_display,
            ["baseline", " candidate"],
            [[2.0, 3.0], [3.0, 6.0]],
            "benchmark names whitespace svg",
        )
        assert "2:  candidate" in bn_space_svg_text

        bn_special = "a & <b> \"c\" 'd'\u0001"
        bn_special_escaped = "a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;\ufffd"
        bn_special_args = ("--benchmark-names", bn_special + ",second")
        bn_special_term = run_checked(binary, bn_args(*bn_special_args), cwd=root)
        assert "\n    " + bn_special + "  2.0000000000000000E+000 |" in bn_special_term.stdout
        bn_special_svg = root / "bn-special.svg"
        run_checked(
            binary, bn_args("--svg", str(bn_special_svg), *bn_special_args), cwd=root
        )
        bn_special_data = bn_special_svg.read_bytes()
        assert_xml_without_control_bytes(bn_special_data, "bn special svg")
        bn_special_raw = bn_special_data.decode("utf-8")
        assert "1: " + bn_special_escaped in bn_special_raw
        assert "2: second" in bn_special_raw
        bn_special_html = root / "bn-special.html"
        run_checked(
            binary, bn_args("--html", str(bn_special_html), *bn_special_args), cwd=root
        )
        bn_special_inline = check_html_file(
            bn_special_html,
            bn_special_svg,
            "hyperfart-plot comparison: time_wall_clock",
            "benchmark names special html",
        )
        assert "1: " + bn_special_escaped in bn_special_inline
        assert "\u0001" not in bn_special_inline
        print(
            "ok: --benchmark-names comparison SVG and HTML labels replace "
            "paths with whitespace preservation and XML escaping"
        )

        bn_one = run_checked(
            binary,
            bn_args("--benchmark-names", "only", files=("named.json",)),
            cwd=root,
        )
        _, bn_one_comp, bn_one_section = split_comparison_output(bn_one.stdout)
        check_comparison_section(
            bn_one_section,
            "time_wall_clock",
            named_display,
            ["only"],
            [[2.0], [3.0]],
            "benchmark names single file",
        )
        assert "named.json" not in bn_one_comp

        bn_title_svg = root / "bn-title.svg"
        run_checked(
            binary,
            bn_args(
                "--svg",
                str(bn_title_svg),
                "--title",
                "Named Title",
                *bn_names,
            ),
            cwd=root,
        )
        bn_title_text = bn_title_svg.read_text(encoding="utf-8")
        assert "<title>Named Title</title>" in bn_title_text
        assert "1: baseline" in bn_title_text
        assert "2: candidate" in bn_title_text
        assert "Command 1: alpha task" in bn_title_text
        assert "Command 2: beta task" in bn_title_text
        assert "files=2 metric=time_wall_clock" in bn_title_text
        assert "named.json" not in bn_title_text

        bn_ind_plain = run_checked(
            binary, ["--histogram", "--progression", "--comparison", "named.json"], cwd=root
        )
        bn_ind_labeled = run_checked(
            binary,
            bn_args(
                "--histogram",
                "--progression",
                "--labels",
                "A,B",
                "--benchmark-names",
                "solo",
                files=("named.json",),
            ),
            cwd=root,
        )
        assert bn_ind_labeled.stderr == "", bn_ind_labeled.stderr
        assert "  Histogram for Command 1: A (bins=10, samples=2):\n" in bn_ind_labeled.stdout
        assert "  Histogram for Command 2: B (bins=10, samples=2):\n" in bn_ind_labeled.stdout
        assert "  Command 1: alpha task\n" in bn_ind_labeled.stdout
        assert "  Command 2: beta task\n" in bn_ind_labeled.stdout
        assert "  Progression for Command 1:\n" in bn_ind_labeled.stdout
        bn_ind_file_part, bn_ind_comp, bn_ind_section = split_comparison_output(
            bn_ind_labeled.stdout
        )
        check_comparison_section(
            bn_ind_section,
            "time_wall_clock",
            named_display,
            ["solo"],
            [[2.0], [3.0]],
            "benchmark names independent labels",
        )
        assert len(parse_output(bn_ind_file_part)) == 1
        assert parse_output(bn_ind_file_part)[0]["file"] == "named.json"
        bn_ind_expected = (
            bn_ind_plain.stdout.replace(
                "  Histogram for Command 1 (bins=",
                "  Histogram for Command 1: A (bins=",
            )
            .replace(
                "  Histogram for Command 2 (bins=",
                "  Histogram for Command 2: B (bins=",
            )
            .replace("    named.json  ", "    solo  ")
        )
        assert bn_ind_labeled.stdout == bn_ind_expected
        print(
            "ok: --benchmark-names combines with --title, --labels, "
            "--histogram, --progression, and single-file comparison"
        )

        bn_error_cases = (
            usage_case(["--comparison", "named.json", "named-other.json", "--benchmark-names"], "benchmark names missing value", "error: option '--benchmark-names' requires a value"),
            usage_case(["--comparison", "--benchmark-names", "", "named.json"], "benchmark names empty value", "error: option '--benchmark-names' requires a non-empty value"),
            usage_case(["--comparison", "--benchmark-names=", "named.json"], "benchmark names equals empty value", "error: option '--benchmark-names' requires a non-empty value"),
            usage_case(["--comparison", "--benchmark-names", "A,,B", "named.json", "named-other.json"], "benchmark names empty middle element", "error: option '--benchmark-names' requires non-empty comma-separated labels"),
            usage_case(["--comparison", "--benchmark-names", "A,", "named.json", "named-other.json"], "benchmark names trailing comma", "error: option '--benchmark-names' requires non-empty comma-separated labels"),
            usage_case(["--comparison", "--benchmark-names", ",A", "named.json", "named-other.json"], "benchmark names leading comma", "error: option '--benchmark-names' requires non-empty comma-separated labels"),
            usage_case(["--comparison", "--benchmark-names", "A,A", "named.json", "named-other.json"], "benchmark names duplicate label", "error: option '--benchmark-names' contains duplicate label 'A'"),
            usage_case(["--comparison", "--benchmark-names", "a,b", "--benchmark-names", "a,b", "named.json", "named-other.json"], "benchmark names duplicate option", "error: option '--benchmark-names' specified more than once"),
            usage_case(["--comparison", "--benchmark-names", "a,b", "--benchmark-names=a,b", "named.json", "named-other.json"], "benchmark names duplicate mixed option", "error: option '--benchmark-names' specified more than once"),
            usage_case(["--comparison", "--benchmark-names", "a", "named.json", "named-other.json"], "benchmark names count too small", "error: option '--benchmark-names' count does not match input file count"),
            usage_case(["--comparison", "--benchmark-names", "a,b,c", "named.json", "named-other.json"], "benchmark names count too large", "error: option '--benchmark-names' count does not match input file count"),
            usage_case(["--comparison", "--benchmark-names", "a"], "benchmark names zero input files", "error: option '--benchmark-names' count does not match input file count"),
            usage_case(["--comparison", "--svg", "bn-count.svg", "--benchmark-names", "a", "named.json", "named-other.json"], "benchmark names count mismatch svg", "error: option '--benchmark-names' count does not match input file count", root / "bn-count.svg"),
            usage_case(["--comparison", "--html", "bn-count.html", "--benchmark-names", "a,b,c", "named.json", "named-other.json"], "benchmark names count mismatch html", "error: option '--benchmark-names' count does not match input file count", root / "bn-count.html"),
            usage_case(["--benchmark-names", "a", "named.json"], "benchmark names alone", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--histogram", "--benchmark-names", "a", "named.json"], "benchmark names with histogram", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--progression", "--benchmark-names", "a", "named.json"], "benchmark names with progression", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--whisker", "--benchmark-names", "a", "named.json"], "benchmark names with whisker", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--parametrized", "--benchmark-names", "a", "named.json"], "benchmark names with parametrized", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--labels", "A,B", "--benchmark-names", "a", "named.json"], "benchmark names with labels", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--log-count", "--benchmark-names", "a", "named.json"], "benchmark names with log count", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--log-x", "--benchmark-names", "a", "named.json"], "benchmark names with log x", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--log-y", "--benchmark-names", "a", "named.json"], "benchmark names with log y", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--log-time", "--benchmark-names", "a", "named.json"], "benchmark names with log time", "error: option '--benchmark-names' requires '--comparison'"),
            usage_case(["--svg", "bn-noncomp.svg", "--benchmark-names", "a", "named.json"], "benchmark names with svg without comparison", "error: option '--benchmark-names' requires '--comparison'", root / "bn-noncomp.svg"),
            usage_case(["--html", "bn-noncomp.html", "--benchmark-names", "a", "named.json"], "benchmark names with html without comparison", "error: option '--benchmark-names' requires '--comparison'", root / "bn-noncomp.html"),
            usage_case(["--histogram", "--svg", "bn-noncomp-sel.svg", "--benchmark-names", "a", "named.json"], "benchmark names with histogram svg without comparison", "error: option '--benchmark-names' requires '--comparison'", root / "bn-noncomp-sel.svg"),
        )
        check_usage_cases(
            binary,
            bn_error_cases,
            cwd=root,
            shape="message_target",
            usage="Usage: hyperfart-plot ",
        )
        print(
            "ok: --benchmark-names validation exits 2 with empty stdout, usage, and no chart files"
        )
        print("ok: --benchmark-names requires comparison across listed option combinations")

        pt_named_a_doc = make_param_document(
            [
                dict(
                    make_param_result("raw-a-one", [9.0, 10.0, 11.0], "p", "1"),
                    name="alpha task",
                ),
                dict(
                    make_param_result("raw-a-two", [18.0, 20.0, 22.0], "p", "2"),
                    name="beta task",
                ),
            ]
        )
        pt_named_b_doc = make_param_document(
            [
                dict(
                    make_param_result("raw-b-one", [27.0, 30.0, 33.0], "p", 2),
                    name="alpha task",
                ),
                dict(
                    make_param_result("raw-b-two", [36.0, 40.0, 44.0], "p", 4),
                    name="beta task",
                ),
            ]
        )
        write_json(root / "pt-named-a.json", pt_named_a_doc)
        write_json(root / "pt-named-b.json", pt_named_b_doc)
        pt_third_doc = make_param_document(
            [
                make_param_result("c-one", [9.0, 10.0, 11.0], "p", "1"),
                make_param_result("c-two", [18.0, 20.0, 22.0], "p", "2"),
            ]
        )
        write_json(root / "pt-third.json", pt_third_doc)

        def t_args(*options, files=("pa.json", "pb.json")):
            return ["--parametrized", *options, *files]

        t_default_term = run_checked(binary, t_args(), cwd=root)
        t_default_term_bytes = t_default_term.stdout.encode("utf-8")
        t_default_term_normalized = TERMINAL_FLOAT_RE.sub(b"<FLOAT>", t_default_term_bytes)
        check_pinned_bytes(t_default_term_normalized, 2159, "75011d2a6b3ae21ecfe5b7869f0214759ff985c9c2a06d431171366e10e2d4d0", "t_default_term_normalized")
        t_default_svg = root / "titles-default.svg"
        assert_same_stdout(binary, t_args("--svg", str(t_default_svg)), t_default_term, cwd=root)
        check_pinned_bytes(t_default_svg.read_bytes(), 3832, "ea6e28052bf2b8efcd578dae6db5db68775ac1cc608408b80819ca24523044b0", "t_default_svg")
        t_default_html = root / "titles-default.html"
        assert_same_stdout(binary, t_args("--html", str(t_default_html)), t_default_term, cwd=root)
        check_pinned_bytes(t_default_html.read_bytes(), 3952, "02cfa60bc12e31cd6dc57ffb8abc2be02a9b0635e585c87a26068380d1741920", "t_default_html")

        t_titles = ("--titles", "baseline,candidate")
        t_term = run_ok(binary, t_args(*t_titles), cwd=root)
        t_file_part, t_param_text = split_parametrized_output(t_term.stdout)
        t_titled_files = [
            {"path": "baseline", "points": param_a_points},
            {"path": "candidate", "points": param_b_points},
        ]
        assert t_param_text == expected_parametrized_text("p", "time_wall_clock", t_titled_files)
        _, t_default_param = split_parametrized_output(t_default_term.stdout)
        assert t_param_text.count("\n") == t_default_param.count("\n")
        t_sections = parse_sections(t_file_part, 2)
        assert t_sections[0]["file"] == "pa.json"
        assert t_sections[1]["file"] == "pb.json"
        assert "File: pa.json\n" in t_file_part
        assert "File: pb.json\n" in t_file_part
        assert "1: a-one" in t_file_part
        assert "2: b-two" in t_file_part
        assert "  File: pa.json" not in t_param_text
        assert "  File: baseline\n" in t_param_text
        assert "  File: candidate\n" in t_param_text
        assert_same_stdout(binary, t_args(*t_titles), t_term, cwd=root)
        assert_same_stdout(
            binary, t_args("--titles=baseline,candidate"), t_term, cwd=root
        )

        t_space = run_checked(
            binary, t_args("--titles", "baseline, candidate"), cwd=root
        )
        _, t_space_param = split_parametrized_output(t_space.stdout)
        assert t_space_param == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [
                {"path": "baseline", "points": param_a_points},
                {"path": " candidate", "points": param_b_points},
            ],
        )
        assert "  File:  candidate\n" in t_space_param

        t_one = run_checked(
            binary, t_args("--titles", "only", files=("pa.json",)), cwd=root
        )
        t_one_file_part, t_one_param = split_parametrized_output(t_one.stdout)
        assert t_one_param == expected_parametrized_text(
            "p", "time_wall_clock", [{"path": "only", "points": param_a_points}]
        )
        t_one_sections = parse_sections(t_one_file_part, 1)
        assert t_one_sections[0]["file"] == "pa.json"

        t_three = run_checked(
            binary,
            t_args(
                "--titles",
                "A,B,C",
                files=("pa.json", "pb.json", "pt-third.json"),
            ),
            cwd=root,
        )
        t_three_file_part, t_three_param = split_parametrized_output(t_three.stdout)
        t_third_points = [("c-one", 1.0, 10.0, 1.0), ("c-two", 2.0, 20.0, 2.0)]
        assert t_three_param == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [
                {"path": "A", "points": param_a_points},
                {"path": "B", "points": param_b_points},
                {"path": "C", "points": t_third_points},
            ],
        )
        t_three_sections = parse_output(t_three_file_part)
        assert [section["file"] for section in t_three_sections] == [
            "pa.json",
            "pb.json",
            "pt-third.json",
        ]

        t_svg = root / "titles.svg"
        t_svg_run = assert_same_stdout(binary, t_args("--svg", str(t_svg), *t_titles), t_term, cwd=root, runner=run_ok)
        t_svg_text = check_parametrized_svg_file(
            t_svg, "p", "time_wall_clock", t_titled_files, "titles parametrized svg"
        )
        assert "File: pa.json" not in t_svg_text
        assert "File: pb.json" not in t_svg_text
        t_svg_repeat = root / "titles-repeat.svg"
        run_checked(
            binary, t_args("--svg", str(t_svg_repeat), *t_titles), cwd=root
        )
        assert t_svg_repeat.read_bytes() == t_svg.read_bytes()
        t_svg_eq = root / "titles-eq.svg"
        run_checked(
            binary,
            t_args("--svg", str(t_svg_eq), "--titles=baseline,candidate"),
            cwd=root,
        )
        assert t_svg_eq.read_bytes() == t_svg.read_bytes()

        t_html = root / "titles.html"
        assert_same_stdout(binary, t_args("--html", str(t_html), *t_titles), t_svg_run, cwd=root, runner=run_ok)
        t_html_inline = check_html_file(
            t_html,
            t_svg,
            "hyperfart-plot parametrized: p vs time_wall_clock",
            "titles parametrized html",
        )
        assert "File: baseline" in t_html_inline
        assert "File: candidate" in t_html_inline
        t_html_repeat = root / "titles-repeat.html"
        run_checked(
            binary, t_args("--html", str(t_html_repeat), *t_titles), cwd=root
        )
        assert t_html_repeat.read_bytes() == t_html.read_bytes()

        t_named_files = [
            {
                "path": "T1",
                "points": [
                    ("alpha task", 1.0, 10.0, 1.0),
                    ("beta task", 2.0, 20.0, 2.0),
                ],
            },
            {
                "path": "T2",
                "points": [
                    ("alpha task", 2.0, 30.0, 3.0),
                    ("beta task", 4.0, 40.0, 4.0),
                ],
            },
        ]
        t_named_args = (
            "--titles",
            "T1,T2",
        )
        t_named_files_arg = ("pt-named-a.json", "pt-named-b.json")
        t_named_svg = root / "titles-named.svg"
        run_checked(
            binary,
            t_args("--svg", str(t_named_svg), *t_named_args, files=t_named_files_arg),
            cwd=root,
        )
        t_named_svg_text = check_parametrized_svg_file(
            t_named_svg,
            "p",
            "time_wall_clock",
            t_named_files,
            "titles named parametrized svg",
        )
        assert "alpha task" not in t_named_svg_text
        assert "beta task" not in t_named_svg_text
        assert "raw-a-one" not in t_named_svg_text
        assert "File: pt-named-a.json" not in t_named_svg_text
        t_named_html = root / "titles-named.html"
        run_checked(
            binary,
            t_args("--html", str(t_named_html), *t_named_args, files=t_named_files_arg),
            cwd=root,
        )
        t_named_inline = check_html_file(
            t_named_html,
            t_named_svg,
            "hyperfart-plot parametrized: p vs time_wall_clock",
            "titles named parametrized html",
        )
        assert "alpha task" not in t_named_inline
        assert "beta task" not in t_named_inline

        t_special = "a & <b> \"c\" 'd'\u0001"
        t_special_escaped = "a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;\ufffd"
        t_special_args = ("--titles", t_special + ",second")
        t_special_term = run_checked(binary, t_args(*t_special_args), cwd=root)
        assert "  File: " + t_special + "\n" in t_special_term.stdout
        assert "  File: second\n" in t_special_term.stdout
        assert "\u0001" in t_special_term.stdout
        t_special_svg = root / "titles-special.svg"
        run_checked(
            binary, t_args("--svg", str(t_special_svg), *t_special_args), cwd=root
        )
        t_special_data = t_special_svg.read_bytes()
        assert_xml_without_control_bytes(t_special_data, "titles special svg")
        t_special_raw = t_special_data.decode("utf-8")
        assert "File: " + t_special_escaped in t_special_raw
        assert "File: second" in t_special_raw
        t_special_html = root / "titles-special.html"
        run_checked(
            binary, t_args("--html", str(t_special_html), *t_special_args), cwd=root
        )
        t_special_inline = check_html_file(
            t_special_html,
            t_special_svg,
            "hyperfart-plot parametrized: p vs time_wall_clock",
            "titles special html",
        )
        assert "File: " + t_special_escaped in t_special_inline
        assert "\u0001" not in t_special_inline

        t_logx_base = root / "titles-logx-base.svg"
        run_checked(
            binary, t_args("--log-x", "--svg", str(t_logx_base)), cwd=root
        )
        t_logx = root / "titles-logx.svg"
        run_checked(
            binary,
            t_args("--log-x", "--svg", str(t_logx), *t_titles),
            cwd=root,
        )
        t_logx_base_text = t_logx_base.read_text(encoding="utf-8")
        t_logx_text = t_logx.read_text(encoding="utf-8")
        assert (
            t_logx_text.replace("File: baseline</text>", "File: pa.json</text>").replace(
                "File: candidate</text>", "File: pb.json</text>"
            )
            == t_logx_base_text
        )
        check_parametrized_svg_file(
            t_logx,
            "p",
            "time_wall_clock",
            t_titled_files,
            "titles log x parametrized svg",
            log_x=True,
        )
        assert_same_stdout(binary, t_args("--log-x", *t_titles), t_term, cwd=root)

        for flag in ("--log-y", "--log-time"):
            flag_name = flag[2:]
            t_logy_base = root / ("titles-%s-base.svg" % flag_name)
            run_checked(binary, t_args(flag, "--svg", str(t_logy_base)), cwd=root)
            t_logy = root / ("titles-%s.svg" % flag_name)
            run_checked(
                binary,
                t_args(flag, "--svg", str(t_logy), *t_titles),
                cwd=root,
            )
            t_logy_base_text = t_logy_base.read_text(encoding="utf-8")
            t_logy_text = t_logy.read_text(encoding="utf-8")
            assert (
                t_logy_text.replace("File: baseline</text>", "File: pa.json</text>").replace(
                    "File: candidate</text>", "File: pb.json</text>"
                )
                == t_logy_base_text
            )
            check_parametrized_svg_file(
                t_logy,
                "p",
                "time_wall_clock",
                t_titled_files,
                "titles %s parametrized svg" % flag,
                log_y=True,
            )
            t_logy_term_base = run_checked(binary, t_args(flag), cwd=root)
            t_logy_term = run_checked(binary, t_args(flag, *t_titles), cwd=root)
            _, t_logy_param_base = split_parametrized_output(t_logy_term_base.stdout)
            _, t_logy_param = split_parametrized_output(t_logy_term.stdout)
            assert (
                t_logy_param.replace("  File: baseline\n", "  File: pa.json\n").replace(
                    "  File: candidate\n", "  File: pb.json\n"
                )
                == t_logy_param_base
            )

        t_combo = run_ok(
            binary,
            [
                "--comparison",
                *t_args(
                    "--benchmark-names",
                    "A,B",
                    "--titles",
                    "T1,T2",
                    files=t_named_files_arg,
                ),
            ],
            cwd=root,
        )
        t_combo_prefix, t_combo_param = split_parametrized_output(t_combo.stdout)
        t_combo_file_part, t_combo_comp_text, t_combo_section = split_comparison_output(
            t_combo_prefix
        )
        check_comparison_section(
            t_combo_section,
            "time_wall_clock",
            ["alpha task", "beta task"],
            ["A", "B"],
            [[10.0, 30.0], [20.0, 40.0]],
            "titles comparison independence",
        )
        assert t_combo_param == expected_parametrized_text("p", "time_wall_clock", t_named_files)
        assert "T1" not in t_combo_comp_text, t_combo_comp_text
        assert "T2" not in t_combo_comp_text, t_combo_comp_text
        assert "alpha task" in t_combo_comp_text
        assert "beta task" in t_combo_comp_text
        t_combo_sections = parse_sections(t_combo_file_part, 2)
        assert t_combo_sections[0]["file"] == "pt-named-a.json"
        assert t_combo_sections[1]["file"] == "pt-named-b.json"
        assert "1: alpha task" in t_combo_file_part
        assert "2: beta task" in t_combo_file_part

        t_comb_base = run_checked(
            binary,
            t_args(
                "--histogram",
                "--progression",
                "--labels",
                "A,B",
                files=("pa.json",),
            ),
            cwd=root,
        )
        t_comb_titled = run_checked(
            binary,
            t_args(
                "--histogram",
                "--progression",
                "--labels",
                "A,B",
                "--titles",
                "only",
                files=("pa.json",),
            ),
            cwd=root,
        )
        assert (
            t_comb_titled.stdout.replace("  File: only\n", "  File: pa.json\n")
            == t_comb_base.stdout
        )
        assert "  Histogram for Command 1: A " in t_comb_titled.stdout
        assert "  Histogram for Command 2: B " in t_comb_titled.stdout
        assert "  Progression for Command 1:\n" in t_comb_titled.stdout
        t_prog_base = run_checked(binary, t_args("--progression"), cwd=root)
        t_prog_titled = run_checked(
            binary, t_args("--progression", *t_titles), cwd=root
        )
        assert (
            t_prog_titled.stdout.replace("  File: baseline\n", "  File: pa.json\n").replace(
                "  File: candidate\n", "  File: pb.json\n"
            )
            == t_prog_base.stdout
        )
        print(
            "ok: --titles labels parametrized terminal, SVG, and HTML File "
            "panels with raw and escaped titles"
        )

        t_title_failures = (
            (['--parametrized', '--titles', 'a', '--title', 'x', 'pa.json'], 'titles with title terminal', None),
            (
                [
                    "--parametrized",
                    "--titles",
                    "baseline,candidate",
                    "--title",
                    "x",
                    "--svg",
                    str(root / "titles-bad-title.svg"),
                    "pa.json",
                    "pb.json",
                ],
                "titles with title svg",
                root / "titles-bad-title.svg",
            ),
        )
        check_usage_cases(
            binary,
            t_title_failures,
            cwd=root,
            shape="target",
            stderr_contains="error: option '--title' cannot be combined with '--parametrized'",
            usage="Usage: hyperfart-plot ",
        )
        print(
            "ok: --titles combines with log axes, comparison benchmark "
            "names, labels, progression, and rejects --title"
        )

        t_error_cases = (
            usage_case(["--parametrized", "--titles"], "titles missing value without file", "error: option '--titles' requires a value"),
            usage_case(["--parametrized", "pa.json", "pb.json", "--titles"], "titles missing value", "error: option '--titles' requires a value"),
            usage_case(["--parametrized", "--titles", "", "pa.json", "pb.json"], "titles empty value", "error: option '--titles' requires a non-empty value"),
            usage_case(["--parametrized", "--titles=", "pa.json", "pb.json"], "titles equals empty value", "error: option '--titles' requires a non-empty value"),
            usage_case(["--parametrized", "--titles", "A,,B", "pa.json", "pb.json"], "titles empty middle element", "error: option '--titles' requires non-empty comma-separated labels"),
            usage_case(["--parametrized", "--titles", "A,", "pa.json", "pb.json"], "titles trailing comma", "error: option '--titles' requires non-empty comma-separated labels"),
            usage_case(["--parametrized", "--titles", ",A", "pa.json", "pb.json"], "titles leading comma", "error: option '--titles' requires non-empty comma-separated labels"),
            usage_case(["--parametrized", "--titles", "A,A", "pa.json", "pb.json"], "titles duplicate label", "error: option '--titles' contains duplicate label 'A'"),
            usage_case(["--parametrized", "--titles", "a,b", "--titles", "a,b", "pa.json", "pb.json"], "titles duplicate option", "error: option '--titles' specified more than once"),
            usage_case(["--parametrized", "--titles", "a,b", "--titles=a,b", "pa.json", "pb.json"], "titles duplicate mixed option", "error: option '--titles' specified more than once"),
            usage_case(["--parametrized", "--titles", "a", "pa.json", "pb.json"], "titles count too small", "error: option '--titles' count does not match input file count"),
            usage_case(["--parametrized", "--titles", "a,b,c", "pa.json", "pb.json"], "titles count too large", "error: option '--titles' count does not match input file count"),
            usage_case(["--parametrized", "--titles", "a"], "titles zero input files", "error: option '--titles' count does not match input file count"),
            usage_case(["--parametrized", "--svg", "titles-count.svg", "--titles", "a", "pa.json", "pb.json"], "titles count mismatch svg", "error: option '--titles' count does not match input file count", root / "titles-count.svg"),
            usage_case(["--parametrized", "--html", "titles-count.html", "--titles", "a,b,c", "pa.json", "pb.json"], "titles count mismatch html", "error: option '--titles' count does not match input file count", root / "titles-count.html"),
            usage_case(["--titles", "a", "pa.json"], "titles alone", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--histogram", "--titles", "a", "pa.json"], "titles with histogram", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--comparison", "--titles", "a", "pa.json"], "titles with comparison", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--progression", "--titles", "a", "pa.json"], "titles with progression", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--whisker", "--titles", "a", "pa.json"], "titles with whisker", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--labels", "A,B", "--titles", "T1", "pa.json"], "titles with labels", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--comparison", "--benchmark-names", "a", "--titles", "T1", "pa.json"], "titles with benchmark names", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--log-count", "--titles", "a", "pa.json"], "titles with log count", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--log-x", "--titles", "a", "pa.json"], "titles with log x", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--log-y", "--titles", "a", "pa.json"], "titles with log y", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--log-time", "--titles", "a", "pa.json"], "titles with log time", "error: option '--titles' requires '--parametrized'"),
            usage_case(["--svg", "titles-nonparam.svg", "--titles", "a", "pa.json"], "titles with svg without parametrized", "error: option '--titles' requires '--parametrized'", root / "titles-nonparam.svg"),
            usage_case(["--html", "titles-nonparam.html", "--titles", "a", "pa.json"], "titles with html without parametrized", "error: option '--titles' requires '--parametrized'", root / "titles-nonparam.html"),
            usage_case(["--histogram", "--svg", "titles-nonparam-hist.svg", "--titles", "a", "pa.json"], "titles with histogram svg without parametrized", "error: option '--titles' requires '--parametrized'", root / "titles-nonparam-hist.svg"),
            usage_case(["--progression", "--html", "titles-nonparam-prog.html", "--titles", "a", "pa.json"], "titles with progression html without parametrized", "error: option '--titles' requires '--parametrized'", root / "titles-nonparam-prog.html"),
        )
        check_usage_cases(
            binary,
            t_error_cases,
            cwd=root,
            shape="message_target",
            usage="Usage: hyperfart-plot ",
        )
        print("ok: --titles validation exits 2 with empty stdout, usage, and no chart files")

        bad_name_doc = make_document([time_result("raw-bad-name", [1.0, 3.0], name=7)])
        write_json(root / "bad-name.json", bad_name_doc)
        bad_name_cases = (
            (["bad-name.json"], None, "bad name default"),
            ( ["--svg", "bad-name.svg", "bad-name.json"], root / "bad-name.svg", "bad name svg", ),
            ( ["--html", "bad-name.html", "bad-name.json"], root / "bad-name.html", "bad name html", ),
        )
        check_runtime_cases(
            binary,
            bad_name_cases,
            cwd=root,
            shape="target_label",
            stderr_contains=(
                "Error:",
                "field 'name' must be a string",
            ),
        )
        print("ok: non-string result name exits 1 without stdout or chart files")

        edge_values = {
            "raw-displayed": [1.0],
            "raw-fallback": [2.0],
            "raw-empty": [3.0],
        }
        edge_commands = list(edge_values)
        edge_display = ["shown name", "raw-fallback", ""]
        edge_doc = make_document(
            [
                time_result("raw-displayed", edge_values["raw-displayed"], name="shown name"),
                time_result("raw-fallback", edge_values["raw-fallback"]),
                time_result("raw-empty", edge_values["raw-empty"], name=""),
            ]
        )
        write_json(root / "display-edge.json", edge_doc)
        edge_run = run_checked(binary, ["display-edge.json"], cwd=root)
        edge_sections = parse_output(edge_run.stdout)
        check_section(
            edge_sections[0],
            "display-edge.json",
            "hyperfine 2.0.0",
            "time_wall_clock",
            edge_commands,
            edge_values,
            "display name fallback and empty",
            display_commands=edge_display,
        )
        assert [command["command"] for command in edge_sections[0]["commands"]] == edge_display
        edge_svg = root / "display-edge.svg"
        run_checked(binary, ["--svg", str(edge_svg), "display-edge.json"], cwd=root)
        check_svg(
            edge_svg,
            "time_wall_clock",
            edge_commands,
            edge_values,
            10,
            "display name fallback svg",
            display_commands=edge_display,
        )
        assert "Command 3: " in edge_svg.read_text(encoding="utf-8")
        print("ok: absent name falls back to command and empty name is used")

        escape_name = "esc & <x> \"q\" 's'\u0001"
        escape_doc = make_document([time_result("raw-escape", [1.0, 2.0], name=escape_name)])
        write_json(root / "escape-name.json", escape_doc)
        escape_svg = root / "escape-name.svg"
        run_checked( binary, ["--svg", str(escape_svg), "escape-name.json"], cwd=root )
        escape_data = escape_svg.read_bytes()
        escape_root = assert_xml_without_control_bytes(escape_data, "escaped name svg")
        escape_text = escape_data.decode("utf-8")
        for escaped in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
            assert escaped in escape_text, escaped
        escape_joined = "\n".join(
            element.text or "" for element in escape_root.iter("{http://www.w3.org/2000/svg}text")
        )
        assert "Command 1: esc & <x> \"q\" 's'\ufffd" in escape_joined, escape_joined
        escape_html = root / "escape-name.html"
        run_checked( binary, ["--html", str(escape_html), "escape-name.json"], cwd=root )
        escape_inline = check_html_file(
            escape_html,
            escape_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "escaped name html",
        )
        assert "Command 1: esc &amp; &lt;x&gt;" in escape_inline
        assert "\ufffd" in escape_inline
        print("ok: named display values are escaped and filtered in SVG and HTML")

        default_doc = time_document([("echo one", (1.0, 3.0)), ("echo two", (2.0, 4.0))])
        write_json(root / "default-invariance.json", default_doc)
        default_inv_terminal = run_checked(binary, ["default-invariance.json"], cwd=root)
        default_inv_terminal_bytes = default_inv_terminal.stdout.encode("utf-8")
        check_pinned_bytes(default_inv_terminal_bytes, 856, "acce78ac60e2149e2ee04ac7265d3411a1db025b0327eba45f9831babd42c18c", "default_inv_terminal_bytes")
        default_inv_svg = root / "default-invariance.svg"
        run_checked( binary, ["--svg", str(default_inv_svg), "default-invariance.json"], cwd=root )
        default_inv_svg_bytes = default_inv_svg.read_bytes()
        check_pinned_bytes(default_inv_svg_bytes, 3603, "82e57e80d76c3d710638be921063c6d866934ed881c1e044c3d4edbb7841b1a0", "default_inv_svg_bytes")
        default_inv_html = root / "default-invariance.html"
        run_checked(
            binary,
            ["--html", str(default_inv_html), "default-invariance.json"],
            cwd=root,
        )
        default_inv_html_bytes = default_inv_html.read_bytes()
        check_pinned_bytes(default_inv_html_bytes, 3715, "b0b7dae18832bc49d36c4a372b7b2c16345133ca2431aadd600dae25de962311", "default_inv_html_bytes")
        print("ok: unnamed terminal, SVG, and HTML bytes match pre-change output")

        time_unit_doc = time_document(
            [
                ("echo alpha", (1.0, 3.0)),
                ("echo beta", (2.0, 4.0)),
                ("echo single", [0.5]),
            ]
        )
        time_unit_path = root / "time-unnamed.json"
        write_json(time_unit_path, time_unit_doc)
        time_unit_commands = ["echo alpha", "echo beta", "echo single"]
        time_unit_values = {
            "echo alpha": [1.0, 3.0],
            "echo beta": [2.0, 4.0],
            "echo single": [0.5],
        }
        time_unit_default = run_ok(binary, ["time-unnamed.json"], cwd=root)
        time_unit_default_bytes = time_unit_default.stdout.encode("utf-8")
        check_pinned_bytes(time_unit_default_bytes, 1360, "b013a7418e87927603e536dca7570a40b9c6a7063605427673be49b793c6a799", "time_unit_default_bytes")
        time_unit_default_svg = root / "tu-default.svg"
        run_checked( binary, ["--svg", "tu-default.svg", "time-unnamed.json"], cwd=root )
        time_unit_default_svg_bytes = time_unit_default_svg.read_bytes()
        check_pinned_bytes(time_unit_default_svg_bytes, 4316, "77602c407e190a6e1c5e20c716ceb2494c7ae84bff200d53191aa73ceea73455", "time_unit_default_svg_bytes")
        time_unit_default_html = root / "tu-default.html"
        run_checked( binary, ["--html", "tu-default.html", "time-unnamed.json"], cwd=root )
        time_unit_default_html_bytes = time_unit_default_html.read_bytes()
        check_pinned_bytes(time_unit_default_html_bytes, 4428, "d44ac0e143f8f7a4bed64830f873f847dd4caee020461bb45df214410f2faddd", "time_unit_default_html_bytes")
        time_unit_default_sections = parse_output(time_unit_default.stdout)

        for option_args, milliseconds, label in (
            (["--time-unit", "second"], False, "time-unit second separate"),
            (["--time-unit=second"], False, "time-unit second equals"),
            (["--time-unit", "millisecond"], True, "time-unit millisecond separate"),
            (["--time-unit=millisecond"], True, "time-unit millisecond equals"),
        ):
            converted = run_ok(binary, [*option_args, "time-unnamed.json"], cwd=root, label=label)
            suffix = " ms" if milliseconds else " s"
            scale = 1000.0 if milliseconds else 1.0
            sections_conv = parse_sections(converted.stdout, 1)
            assert sections_conv[0]["file"] == "time-unnamed.json", label
            assert sections_conv[0]["schema"] == 2, label
            assert sections_conv[0]["version"] == "hyperfine 2.0.0", label
            assert sections_conv[0]["metric"] == "time_wall_clock", label
            for index, command_text in enumerate(time_unit_commands):
                command = sections_conv[0]["commands"][index]
                assert command["command"] == command_text, (label, command)
                check_time_unit_command(
                    command,
                    time_unit_values[command_text],
                    milliseconds,
                    "%s command %d" % (label, index + 1),
                )
                default_command = time_unit_default_sections[0]["commands"][index]
                for field in ("Count", "Outliers"):
                    assert command["fields"][field] == (default_command["fields"][field]), (
                        label,
                        field,
                    )
                for field in WELCH_FIELD_ORDER:
                    if field in default_command["fields"]:
                        assert command["fields"][field] == (default_command["fields"][field]), (
                            label,
                            field,
                        )
                assert (command["fields"]["Ci95Lower"] == "N/A") == (
                    default_command["fields"]["Ci95Lower"] == "N/A"
                ), (label, "Ci95Lower N/A")
            first_fields = sections_conv[0]["commands"][0]["fields"]
            for field, base_value in (
                ("Mean", 2.0),
                ("Median", 2.0),
                ("Min", 1.0),
                ("Max", 3.0),
            ):
                expected_text = format_human_number(base_value * scale) + suffix
                assert first_fields[field] == expected_text, (
                    label,
                    field,
                    first_fields[field],
                    expected_text,
                )
            assert strip_time_summary_lines(converted.stdout) == strip_time_summary_lines(
                time_unit_default.stdout
            ), label
            assert_same_stdout(binary, [*option_args, "time-unnamed.json"], converted, cwd=root, label=label)
        print("ok: --time-unit converts time_* summary fields and is deterministic")

        pct_default_run = run_checked(binary, ["--percentiles", "time-unnamed.json"], cwd=root)
        for option_args, milliseconds, label in (
            (["--time-unit", "second", "--percentiles"], False, "second percentiles"),
            (['--time-unit=millisecond', '--percentiles'], True, 'millisecond percentiles'),
        ):
            pct_run, pct_sections = run_sections(binary, [*option_args, "time-unnamed.json"], 1, cwd=root, label=label, ok=True)
            for index, command_text in enumerate(time_unit_commands):
                command = pct_sections[0]["commands"][index]
                check_time_unit_command(
                    command,
                    time_unit_values[command_text],
                    milliseconds,
                    "%s command %d" % (label, index + 1),
                    percentiles=True,
                )
                default_command = parse_output(pct_default_run.stdout)[0]["commands"][index]
                for field in ("Count", "Outliers"):
                    assert command["fields"][field] == (default_command["fields"][field]), (
                        label,
                        field,
                    )
                for field in WELCH_FIELD_ORDER:
                    if field in default_command["fields"]:
                        assert command["fields"][field] == (default_command["fields"][field]), (
                            label,
                            field,
                        )
            assert strip_time_summary_lines(pct_run.stdout) == strip_time_summary_lines(
                pct_default_run.stdout
            ), label
        print("ok: --time-unit converts optional percentile fields")

        invalid_time_unit_cases = (
            (["--time-unit"], "missing at end"),
            (["--time-unit=", "time-unnamed.json"], "empty equals"),
            (["--time-unit", "minutes", "time-unnamed.json"], "invalid separate"),
            (["--time-unit=nanosecond", "time-unnamed.json"], "invalid equals"),
            (["--time-unit", "Second", "time-unnamed.json"], "case Second"),
            (["--time-unit=MILLISECOND", "time-unnamed.json"], "case MILLISECOND"),
            (['--time-unit', 'second', '--time-unit', 'millisecond', 'time-unnamed.json'], 'duplicate separate'),
            ( ["--time-unit=second", "--time-unit=millisecond", "time-unnamed.json"], "duplicate equals", ),
            ( ["--time-unit", "second", "--time-unit", "time-unnamed.json"], "duplicate with trailing file", ),
        )
        check_usage_cases(
            binary,
            invalid_time_unit_cases,
            cwd=root,
            shape="label",
            stderr_prefix="error: ",
            usage="Usage: hyperfart-plot ",
        )
        print("ok: --time-unit invalid, missing, empty, duplicate, and case errors exit 2")

        instructions_doc = time_document(
            [("echo instructions", [100.0, 200.0])], metric="instructions", unit=None
        )
        write_json(root / "time-unit-instructions.json", instructions_doc)
        non_time_cases = (
            ( ["--time-unit", "second", "time-unnamed.json", "hyperfart.json"], "multi-file one non-time", None, ),
            (
                [
                    "--time-unit=millisecond",
                    "--metric",
                    "memory_peak_resident",
                    "hyperfine.json",
                ],
                "explicit non-time metric",
                None,
            ),
            ( ["--time-unit", "second", "time-unit-instructions.json"], "instructions metric", None, ),
            (['--time-unit', 'second', '--svg', 'tu-non-time.svg', 'hyperfart.json'], 'non-time svg', root / 'tu-non-time.svg'),
            (
                [
                    "--time-unit",
                    "second",
                    "--html",
                    "tu-non-time.html",
                    "hyperfart.json",
                ],
                "non-time html",
                root / "tu-non-time.html",
            ),
        )
        check_usage_cases(
            binary,
            non_time_cases,
            cwd=root,
            shape="target",
            stderr_prefix="error: ",
            usage="Usage: hyperfart-plot ",
        )
        explicit_time = run_checked(
            binary,
            plot_args(
                "--time-unit", "millisecond", "--metric", "time_wall_clock", "hyperfart.json"
            ),
            cwd=root
        )
        explicit_time_sections = parse_output(explicit_time.stdout)
        assert explicit_time_sections[0]["metric"] == "time_wall_clock"
        check_time_unit_command(
            explicit_time_sections[0]["commands"][0],
            hyperfart_values["time_wall_clock"][hyperfart_commands[0]],
            True,
            "explicit time metric override",
        )
        print("ok: --time-unit rejects non-time metrics with exit 2 and no chart file")

        time_unit_b_doc = time_document([("echo gamma", (0.2, 0.6))], metric="time_cpu")
        write_json(root / "time-unit-b.json", time_unit_b_doc)
        multi_unit_default = run_checked(
            binary, ["time-unnamed.json", "time-unit-b.json"], cwd=root
        )
        multi_unit, multi_unit_sections = run_sections(binary, ["--time-unit", "millisecond", "time-unnamed.json", "time-unit-b.json"], 2, cwd=root)
        assert multi_unit_sections[0]["file"] == "time-unnamed.json"
        assert multi_unit_sections[1]["file"] == "time-unit-b.json"
        assert multi_unit_sections[0]["metric"] == "time_wall_clock"
        assert multi_unit_sections[1]["metric"] == "time_cpu"
        for index, command_text in enumerate(time_unit_commands):
            check_time_unit_command(
                multi_unit_sections[0]["commands"][index],
                time_unit_values[command_text],
                True,
                "multi-file section 1 command %d" % (index + 1),
            )
        check_time_unit_command(
            multi_unit_sections[1]["commands"][0],
            [0.2, 0.6],
            True,
            "multi-file section 2 command 1",
        )
        assert strip_time_summary_lines(multi_unit.stdout) == strip_time_summary_lines(
            multi_unit_default.stdout
        )
        print("ok: --time-unit converts each time-metric input file")

        charts_default = run_checked(
            binary,
            plot_args(
                "--histogram", "--progression", "--whisker", "--percentiles", "time-unnamed.json"
            ),
            cwd=root
        )
        charts_unit = run_checked(
            binary,
            plot_args(
                "--time-unit", "millisecond", "--histogram", "--progression", "--whisker",
                "--percentiles", "time-unnamed.json"
            ),
            cwd=root
        )
        for marker in (
            "  Histogram for Command ",
            "  Progression for Command ",
            "  Whisker for Command ",
        ):
            assert marker in charts_default.stdout, marker
            assert marker in charts_unit.stdout, marker
        assert strip_time_summary_lines(charts_unit.stdout) == strip_time_summary_lines(
            charts_default.stdout
        )
        comparison_default_run = run_checked(
            binary, ["--comparison", "time-unnamed.json", "time-unnamed.json"], cwd=root
        )
        comparison_unit_run = run_checked(
            binary,
            plot_args(
                "--time-unit", "second", "--comparison", "time-unnamed.json", "time-unnamed.json"
            ),
            cwd=root
        )
        comparison_default_file, comparison_default_text, _ = split_comparison_output(
            comparison_default_run.stdout
        )
        comparison_unit_file, comparison_unit_text, _ = split_comparison_output(
            comparison_unit_run.stdout
        )
        assert comparison_unit_text == comparison_default_text
        assert strip_time_summary_lines(comparison_unit_file) == (
            strip_time_summary_lines(comparison_default_file)
        )
        param_unit_doc = make_document(
            [
                time_result("echo alpha", (1.0, 3.0), parameters={"mode": {"value": 1.0}}),
                time_result("echo beta", (2.0, 4.0), parameters={"mode": {"value": 2.0}}),
            ]
        )
        write_json(root / "time-unit-param.json", param_unit_doc)
        param_default_run = run_checked(
            binary, ["--parametrized", "time-unit-param.json"], cwd=root
        )
        param_unit_run = run_checked(
            binary,
            ["--time-unit", "millisecond", "--parametrized", "time-unit-param.json"],
            cwd=root,
        )
        param_default_file, param_default_text = split_parametrized_output(param_default_run.stdout)
        param_unit_file, param_unit_text = split_parametrized_output(param_unit_run.stdout)
        assert param_unit_text == param_default_text
        assert strip_time_summary_lines(param_unit_file) == (
            strip_time_summary_lines(param_default_file)
        )
        print(
            "ok: terminal charts, comparison, and parametrized sections stay "
            "identical with --time-unit"
        )

        chart_cases = (
            ("histogram", [], ["time-unnamed.json"]),
            ("progression", ["--progression"], ["time-unnamed.json"]),
            ("whisker", ["--whisker"], ["time-unnamed.json"]),
            ( "comparison", ["--comparison"], ["time-unnamed.json", "time-unnamed.json"], ),
            ("parametrized", ["--parametrized"], ["time-unit-param.json"]),
        )
        for chart_name, selectors, inputs in chart_cases:
            for format_flag, extension in (("--svg", "svg"), ("--html", "html")):
                default_path = root / ("tu-%s-default.%s" % (chart_name, extension))
                unit_path = root / ("tu-%s-unit.%s" % (chart_name, extension))
                default_run = run_checked(
                    binary,
                    [*selectors, format_flag, default_path.name, *inputs],
                    cwd=root,
                    label=(chart_name, format_flag),
                )
                unit_run = assert_same_file_bytes(binary, plot_args(
                        *selectors, format_flag, unit_path.name, "--time-unit", "millisecond",
                        *inputs
                    ), default_path, unit_path, cwd=root, label=(chart_name, format_flag))
                assert strip_time_summary_lines(unit_run.stdout) == (
                    strip_time_summary_lines(default_run.stdout)
                ), (chart_name, format_flag)
                unit_sections = parse_output(file_summary_part(unit_run.stdout))
                assert " ms" in unit_sections[0]["commands"][0]["fields"]["Mean"], (
                    chart_name,
                    format_flag,
                )
                default_sections = parse_output(file_summary_part(default_run.stdout))
                assert " ms" not in default_sections[0]["commands"][0]["fields"]["Mean"], (
                    chart_name,
                    format_flag,
                )
        print("ok: SVG and HTML chart bytes and terminal charts match with and without --time-unit")

    with tempfile.TemporaryDirectory() as min_temp_dir:
        min_root = Path(min_temp_dir)
        min_commands = ["min-a", "min-b", "min-c"]
        min_values = {
            "min-a": [-2.0, 0.0, 1.0, 2.0, 3.0, 4.0],
            "min-b": [5.0, 5.0, 5.0, 5.0],
            "min-c": [-1.0, 0.0, 2.0, 4.0, 8.0],
        }
        min_doc = make_document(
            [time_result(command, min_values[command]) for command in min_commands]
        )
        min_invariance_path = min_root / "min-invariance.json"
        write_json(min_invariance_path, min_doc, indent=2)
        min_second_doc = time_document([("min-d", (-3.0, 0.0, 5.0, 10.0))])
        write_json(min_root / "min-second.json", min_second_doc, indent=2)
        min_high_doc = time_document([("min-high", (10.0, 20.0))])
        write_json(min_root / "min-high.json", min_high_doc, indent=2)
        min_low_doc = time_document([("min-low", (1.0, 2.0))])
        write_json(min_root / "min-low.json", min_low_doc, indent=2)

        min_form_outputs = []
        for alias in (["--min", "0"], ["--min=0"], ["--t-min", "0"], ["--t-min=0"]):
            min_form_run = run_ok(
                binary,
                ["--histogram", "--bins", "4", *alias, "min-invariance.json"],
                cwd=min_root,
                label=alias,
            )
            min_form_outputs.append(min_form_run.stdout)
            min_form_sections = parse_sections(min_form_run.stdout, 1)
            for command_index, command_text in enumerate(min_commands):
                min_command = min_form_sections[0]["commands"][command_index]
                check_histogram(
                    min_command,
                    min_values[command_text],
                    4,
                    "min form %s command %d" % (alias, command_index + 1),
                    lower=0.0,
                )
                expected = expected_histogram(min_values[command_text], 4, 0.0)
                assert min_command["histogram"]["samples"] == len(min_values[command_text])
                assert sum(row["count"] for row in min_command["histogram"]["rows"]) == sum(
                    expected
                )
            assert (
                min_form_sections[0]["commands"][0]["histogram"]["rows"][0]["range"]
                == "[0.000000E+000, 1.000000E+000)"
            )
            assert (
                min_form_sections[0]["commands"][0]["histogram"]["rows"][-1]["range"]
                == "[3.000000E+000, 4.000000E+000]"
            )
            assert [
                row["count"] for row in min_form_sections[0]["commands"][1]["histogram"]["rows"]
            ] == [0, 0, 0, 4]
            assert (
                min_form_sections[0]["commands"][2]["histogram"]["rows"][-1]["range"]
                == "[6.000000E+000, 8.000000E+000]"
            )
        for min_output in min_form_outputs[1:]:
            assert min_output == min_form_outputs[0]
        print(
            "ok: --min/--t-min forms span [lower, data maximum], exclude below, "
            "include endpoints, and keep total sample headers"
        )

        min_inside_run = run_ok(
            binary,
            ["--histogram", "--bins", "2", "--min", "2", "min-invariance.json"],
            cwd=min_root,
        )
        min_inside_sections = parse_output(min_inside_run.stdout)
        for command_index, command_text in enumerate(min_commands):
            check_histogram(
                min_inside_sections[0]["commands"][command_index],
                min_values[command_text],
                2,
                "min inside command %d" % (command_index + 1),
                lower=2.0,
            )
        assert (
            min_inside_sections[0]["commands"][0]["histogram"]["rows"][0]["range"]
            == "[2.000000E+000, 3.000000E+000)"
        )
        assert (
            min_inside_sections[0]["commands"][0]["histogram"]["rows"][-1]["range"]
            == "[3.000000E+000, 4.000000E+000]"
        )

        min_below_run = run_checked(
            binary,
            ["--histogram", "--bins", "5", "--min", "-6", "min-invariance.json"],
            cwd=min_root,
        )
        min_below_sections = parse_output(min_below_run.stdout)
        for command_index, command_text in enumerate(min_commands):
            check_histogram(
                min_below_sections[0]["commands"][command_index],
                min_values[command_text],
                5,
                "min below minimum command %d" % (command_index + 1),
                lower=-6.0,
            )
        assert (
            min_below_sections[0]["commands"][0]["histogram"]["rows"][0]["range"]
            == "[-6.000000E+000, -4.000000E+000)"
        )
        assert (
            min_below_sections[0]["commands"][0]["histogram"]["rows"][-1]["range"]
            == "[2.000000E+000, 4.000000E+000]"
        )

        _, min_multi_sections = run_sections(binary, plot_args(
                "--histogram", "--bins", "2", "--min", "0", "min-invariance.json", "min-second.json"
            ), 2, cwd=min_root)
        min_multi_values = dict(min_values)
        min_multi_values["min-d"] = [-3.0, 0.0, 5.0, 10.0]
        for file_index, section in enumerate(min_multi_sections):
            commands_for_file = min_commands if file_index == 0 else ["min-d"]
            for command_index, command_text in enumerate(commands_for_file):
                check_histogram(
                    section["commands"][command_index],
                    min_multi_values[command_text],
                    2,
                    "min multi file %d command %d" % (file_index + 1, command_index + 1),
                    lower=0.0,
                )
        print(
            "ok: --min combines with --bins, below-data minima, inside ranges, "
            "and multiple files using each command maximum"
        )

        min_progression_default = run_checked(
            binary,
            ["--histogram", "--progression", "min-invariance.json"],
            cwd=min_root,
        )
        min_progression_run = run_checked(
            binary,
            ["--histogram", "--progression", "--min", "0", "min-invariance.json"],
            cwd=min_root,
        )
        min_progression_default_sections = parse_output(min_progression_default.stdout)
        min_progression_sections = parse_output(min_progression_run.stdout)
        for command_index in range(len(min_commands)):
            assert (
                min_progression_sections[0]["commands"][command_index]["progression"]
                == min_progression_default_sections[0]["commands"][command_index]["progression"]
            )
            assert (
                min_progression_sections[0]["commands"][command_index]["histogram"]
                != min_progression_default_sections[0]["commands"][command_index]["histogram"]
            )

        min_comp_default = run_checked(
            binary,
            plot_args("--histogram", "--comparison", "min-invariance.json", "min-invariance.json"),
            cwd=min_root
        )
        min_comp_run = run_checked(
            binary,
            plot_args(
                "--histogram", "--comparison", "--min", "0", "min-invariance.json",
                "min-invariance.json"
            ),
            cwd=min_root
        )
        _, min_comp_default_text, _ = split_comparison_output(min_comp_default.stdout)
        _, min_comp_text, _ = split_comparison_output(min_comp_run.stdout)
        assert min_comp_text == min_comp_default_text
        print("ok: progression and comparison sections stay unchanged with --min")

        min_svg_path = min_root / "min-lower.svg"
        min_svg_repeat_path = min_root / "min-lower-repeat.svg"
        run_ok(
            binary,
            plot_args(
                "--min", "0", "--bins", "4", "--svg", min_svg_path.name, "min-invariance.json"
            ),
            cwd=min_root
        )
        assert_same_file_bytes(binary, plot_args(
                "--min", "0", "--bins", "4", "--svg", min_svg_repeat_path.name,
                "min-invariance.json"
            ), min_svg_path, min_svg_repeat_path, cwd=min_root)
        min_svg_text = check_svg(
            min_svg_path,
            "time_wall_clock",
            min_commands,
            min_values,
            4,
            "min lower svg",
            lower=0.0,
        )
        assert ">0 s</text>" in min_svg_text
        assert ">8 s</text>" in min_svg_text

        min_html_path = min_root / "min-lower.html"
        min_html_repeat_path = min_root / "min-lower-repeat.html"
        run_ok(
            binary,
            plot_args(
                "--min", "0", "--bins", "4", "--html", min_html_path.name, "min-invariance.json"
            ),
            cwd=min_root
        )
        assert_same_file_bytes(binary, plot_args(
                "--min", "0", "--bins", "4", "--html", min_html_repeat_path.name,
                "min-invariance.json"
            ), min_html_path, min_html_repeat_path, cwd=min_root)
        min_html_text = check_html_file(
            min_html_path,
            min_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "min lower html",
        )
        assert ">0 s</text>" in min_html_text
        assert ">8 s</text>" in min_html_text
        print("ok: terminal, SVG, and HTML histogram output applies lower bound deterministically")

        min_default_terminal = run_ok(binary, ["--histogram", "min-invariance.json"], cwd=min_root)
        min_default_terminal_bytes = min_default_terminal.stdout.encode("utf-8")
        check_pinned_bytes(min_default_terminal_bytes, 2863, "695a18829da6797536d90a8068574899dc89c5bebe23d87c15b3722d8b73ed22", "min_default_terminal_bytes")

        min_default_svg_path = min_root / "min-default.svg"
        run_checked(
            binary,
            ["--svg", min_default_svg_path.name, "min-invariance.json"],
            cwd=min_root,
        )
        min_default_svg_bytes = min_default_svg_path.read_bytes()
        check_pinned_bytes(min_default_svg_bytes, 4961, "2e59c2f9a00ebd9b9e38ebbcaa6c1ea529bc4c1c91ce1a8dcc93c7243a02da63", "min_default_svg_bytes")

        min_default_html_path = min_root / "min-default.html"
        run_checked(
            binary,
            ["--html", min_default_html_path.name, "min-invariance.json"],
            cwd=min_root,
        )
        min_default_html_bytes = min_default_html_path.read_bytes()
        check_pinned_bytes(min_default_html_bytes, 5073, "b114847a01bd675e3cb40893529bb54919d66b198602264ef7f1b8c00a151a52", "min_default_html_bytes")
        print("ok: default histogram terminal, SVG, and HTML bytes match pre-change output")

        min_validation_cases = [
            (["--histogram", "--min"], "missing --min value", []),
            (["--histogram", "--t-min"], "missing --t-min value", []),
            (["--histogram", "--min="], "empty --min= value", []),
            (["--histogram", "--t-min="], "empty --t-min= value", []),
            (["--histogram", "--min", ""], "empty separate --min value", []),
            (["--histogram", "--min", "abc", "min-invariance.json"], "invalid --min text", []),
            (["--histogram", "--min=1x", "min-invariance.json"], "invalid --min= text", []),
            (["--histogram", "--min", "1.", "min-invariance.json"], "invalid trailing decimal point", []),
            (["--histogram", "--min", ".5", "min-invariance.json"], "invalid leading decimal point", []),
            (["--histogram", "--min", "nan", "min-invariance.json"], "nan --min", []),
            (["--histogram", "--min=inf", "min-invariance.json"], "inf --min", []),
            (["--histogram", "--t-min", "-inf", "min-invariance.json"], "-inf --t-min", []),
            (["--histogram", "--min", "1e999", "min-invariance.json"], "overflow non-finite --min", []),
            (["--histogram", "--min", "0", "--min", "1", "min-invariance.json"], "duplicate --min", []),
            (["--histogram", "--min=0", "--min=1", "min-invariance.json"], "duplicate --min equals", []),
            (["--histogram", "--t-min", "0", "--t-min", "1", "min-invariance.json"], "duplicate --t-min", []),
            (["--histogram", "--min", "0", "--t-min", "0", "min-invariance.json"], "duplicate mixed aliases", []),
            (["--histogram", "--min=0", "--t-min=0", "min-invariance.json"], "duplicate mixed alias equals", []),
            (["--histogram", "--min", "4", "min-invariance.json"], "lower equal offending command maximum", []),
            (["--histogram", "--min", "10", "min-second.json"], "lower equal single command maximum", []),
            (["--histogram", "--min", "11", "min-second.json"], "lower above single command maximum", []),
            (["--histogram", "--min", "5", "min-high.json", "min-low.json"], "later input file lower too high", []),
            (["--min", "2", "--svg", "min-invalid-lower.svg", "min-low.json"], "svg lower equal maximum writes no file", [min_root / "min-invalid-lower.svg"]),
            (["--min", "2", "--html", "min-invalid-lower.html", "min-low.json"], "html lower equal maximum writes no file", [min_root / "min-invalid-lower.html"]),
            (["--min", "0", "min-invariance.json"], "--min without histogram", []),
            (["--min=0", "min-invariance.json"], "--min= without histogram", []),
            (["--t-min", "0", "min-invariance.json"], "--t-min without histogram", []),
            (["--progression", "--min", "0", "min-invariance.json"], "--min with progression", []),
            (["--whisker", "--min", "0", "min-invariance.json"], "--min with whisker", []),
            (["--comparison", "--min", "0", "min-invariance.json", "min-second.json"], "--min with comparison", []),
            (["--parametrized", "--min", "0", "min-invariance.json"], "--min with parametrized", []),
            (["--progression", "--svg", "min-invalid-prog.svg", "--min", "0", "min-invariance.json"], "--min with progression svg", [min_root / "min-invalid-prog.svg"]),
            (["--whisker", "--svg", "min-invalid-whisk.svg", "--min", "0", "min-invariance.json"], "--min with whisker svg", [min_root / "min-invalid-whisk.svg"]),
            (["--comparison", "--svg", "min-invalid-comp.svg", "--min", "0", "min-invariance.json", "min-second.json"], "--min with comparison svg", [min_root / "min-invalid-comp.svg"]),
            (["--parametrized", "--svg", "min-invalid-param.svg", "--min", "0", "min-invariance.json"], "--min with parametrized svg", [min_root / "min-invalid-param.svg"]),
            (["--histogram", "--progression", "--svg", "min-invalid-conflict-a.svg", "--min", "0", "min-invariance.json"], "--min with conflicting histogram progression svg", [min_root / "min-invalid-conflict-a.svg"]),
            (["--svg", "min-invalid-conflict-b.svg", "--html", "min-invalid-conflict-c.html", "--min", "0", "min-invariance.json"], "--min with conflicting svg html", [min_root / "min-invalid-conflict-b.svg", min_root / "min-invalid-conflict-c.html"]),
            (["--histogram", "--whisker", "--html", "min-invalid-conflict-d.html", "--min", "0", "min-invariance.json"], "--min with conflicting histogram whisker html", [min_root / "min-invalid-conflict-d.html"]),
        ]
        check_usage_cases(
            binary,
            min_validation_cases,
            cwd=min_root,
            shape="target",
            stderr_prefix="error:",
            usage="Usage: hyperfart-plot ",
        )
        print("ok: --min/--t-min validation errors exit 2 without stdout or chart files")

    with tempfile.TemporaryDirectory() as max_temp_dir:
        max_root = Path(max_temp_dir)
        max_commands = ["max-a", "max-b", "max-c", "max-d"]
        max_values = {
            "max-a": [-2.0, 0.0, 1.0, 2.0, 3.0, 4.0],
            "max-b": [5.0, 5.0, 5.0, 5.0],
            "max-c": [-1.0, 0.0, 2.0, 4.0, 8.0],
            "max-d": [-3.0, 0.0, 5.0, 10.0],
        }
        max_doc = make_document(
            [time_result(command, max_values[command]) for command in max_commands]
        )
        write_json(max_root / "invariance.json", max_doc, indent=2)
        max_second_doc = time_document([("max-e", (-4.0, 0.0, 5.0, 12.0))])
        write_json(max_root / "max-second.json", max_second_doc, indent=2)
        max_high_doc = time_document([("max-high", (10.0, 20.0))])
        write_json(max_root / "max-high.json", max_high_doc, indent=2)
        max_low_doc = time_document([("max-low", (1.0, 2.0))])
        write_json(max_root / "max-low.json", max_low_doc, indent=2)
        max_param_doc = make_param_document(
            [
                make_param_result("max-param-a", [1.0, 2.0, 3.0], "p", 1),
                make_param_result("max-param-b", [4.0, 5.0, 6.0], "p", 2),
            ]
        )
        write_json(max_root / "max-param.json", max_param_doc, indent=2)

        max_form_outputs = []
        for alias in (["--max", "6"], ["--max=6"], ["--t-max", "6"], ["--t-max=6"]):
            max_form_run = run_ok(
                binary,
                ["--histogram", "--bins", "4", *alias, "invariance.json"],
                cwd=max_root,
                label=alias,
            )
            max_form_outputs.append(max_form_run.stdout)
            max_form_sections = parse_sections(max_form_run.stdout, 1)
            for command_index, command_text in enumerate(max_commands):
                max_command = max_form_sections[0]["commands"][command_index]
                check_histogram(
                    max_command,
                    max_values[command_text],
                    4,
                    "max form %s command %d" % (alias, command_index + 1),
                    upper=6.0,
                )
                expected = expected_histogram(max_values[command_text], 4, upper=6.0)
                assert max_command["histogram"]["samples"] == len(max_values[command_text])
                assert sum(row["count"] for row in max_command["histogram"]["rows"]) == sum(
                    expected
                )
            max_rows = max_form_sections[0]["commands"][0]["histogram"]["rows"]
            assert [row["count"] for row in max_rows] == [1, 2, 2, 1]
            assert max_rows[0]["range"] == ("[-2.000000E+000, 0.000000E+000)")
            assert max_rows[-1]["range"] == ("[4.000000E+000, 6.000000E+000]")
            max_b_rows = max_form_sections[0]["commands"][1]["histogram"]["rows"]
            assert [row["count"] for row in max_b_rows] == [4, 0, 0, 0]
            assert max_b_rows[0]["range"] == ("[5.000000E+000, 5.250000E+000)")
            assert max_b_rows[-1]["range"] == ("[5.750000E+000, 6.000000E+000]")
        for max_output in max_form_outputs[1:]:
            assert max_output == max_form_outputs[0]
        print(
            "ok: --max/--t-max forms span [data minimum, upper], exclude above, "
            "include lower endpoint, and keep total sample headers"
        )

        combined_form_outputs = []
        for alias in (
            ["--min", "0", "--max", "4"],
            ["--min=0", "--t-max=4"],
            ["--t-min", "0", "--max=4"],
            ["--min=0", "--max=4"],
        ):
            combined_form_run = run_ok(
                binary,
                ["--histogram", "--bins", "4", *alias, "invariance.json"],
                cwd=max_root,
                label=alias,
            )
            combined_form_outputs.append(combined_form_run.stdout)
            combined_sections = parse_sections(combined_form_run.stdout, 1)
            for command_index, command_text in enumerate(max_commands):
                combined_command = combined_sections[0]["commands"][command_index]
                check_histogram(
                    combined_command,
                    max_values[command_text],
                    4,
                    "combined form %s command %d" % (alias, command_index + 1),
                    lower=0.0,
                    upper=4.0,
                )
            combined_a_rows = combined_sections[0]["commands"][0]["histogram"]["rows"]
            assert [row["count"] for row in combined_a_rows] == [1, 1, 1, 2]
            assert combined_a_rows[0]["range"] == ("[0.000000E+000, 1.000000E+000)")
            assert combined_a_rows[-1]["range"] == ("[3.000000E+000, 4.000000E+000]")
            combined_b_rows = combined_sections[0]["commands"][1]["histogram"]["rows"]
            assert [row["count"] for row in combined_b_rows] == [0, 0, 0, 0]
            assert combined_sections[0]["commands"][1]["histogram"]["samples"] == 4
        for combined_output in combined_form_outputs[1:]:
            assert combined_output == combined_form_outputs[0]
        print(
            "ok: combined --min/--max bounds exclude outside, include endpoints, "
            "and allow empty in-range bins"
        )

        max_outside_run = run_ok(
            binary,
            plot_args(
                "--histogram", "--bins", "3", "--min", "11", "--max", "20", "invariance.json"
            ),
            cwd=max_root
        )
        max_outside_sections = parse_output(max_outside_run.stdout)
        for command_index, command_text in enumerate(max_commands):
            outside_command = max_outside_sections[0]["commands"][command_index]
            check_histogram(
                outside_command,
                max_values[command_text],
                3,
                "max outside range command %d" % (command_index + 1),
                lower=11.0,
                upper=20.0,
            )
            assert outside_command["histogram"]["samples"] == len(max_values[command_text])
            assert [row["count"] for row in outside_command["histogram"]["rows"]] == [
                0,
                0,
                0,
            ]
            assert outside_command["histogram"]["rows"][0]["range"] == (
                "[1.100000E+001, 1.400000E+001)"
            )
            assert outside_command["histogram"]["rows"][-1]["range"] == (
                "[1.700000E+001, 2.000000E+001]"
            )
        print("ok: range containing no samples yields all-zero bins with retained headers")

        _, max_multi_sections = run_sections(binary, plot_args(
                "--histogram", "--bins", "4", "--max", "6", "invariance.json", "max-second.json"
            ), 2, cwd=max_root)
        max_multi_values = dict(max_values)
        max_multi_values["max-e"] = [-4.0, 0.0, 5.0, 12.0]
        for file_index, section in enumerate(max_multi_sections):
            commands_for_file = max_commands if file_index == 0 else ["max-e"]
            for command_index, command_text in enumerate(commands_for_file):
                check_histogram(
                    section["commands"][command_index],
                    max_multi_values[command_text],
                    4,
                    "max multi file %d command %d" % (file_index + 1, command_index + 1),
                    upper=6.0,
                )
        max_e_rows = max_multi_sections[1]["commands"][0]["histogram"]["rows"]
        assert [row["count"] for row in max_e_rows] == [1, 1, 0, 1]
        assert max_e_rows[0]["range"] == ("[-4.000000E+000, -1.500000E+000)")
        assert max_e_rows[-1]["range"] == ("[3.500000E+000, 6.000000E+000]")
        print("ok: --max combines with --bins and multiple files using each command data minimum")

        max_progression_default = run_checked(
            binary, ["--histogram", "--progression", "invariance.json"], cwd=max_root
        )
        max_progression_run = run_checked(
            binary,
            ["--histogram", "--progression", "--max", "6", "invariance.json"],
            cwd=max_root,
        )
        max_progression_default_sections = parse_output(max_progression_default.stdout)
        max_progression_sections = parse_output(max_progression_run.stdout)
        for command_index in range(len(max_commands)):
            assert (
                max_progression_sections[0]["commands"][command_index]["progression"]
                == max_progression_default_sections[0]["commands"][command_index]["progression"]
            )
            assert (
                max_progression_sections[0]["commands"][command_index]["histogram"]
                != max_progression_default_sections[0]["commands"][command_index]["histogram"]
            )

        max_comp_default = run_checked(
            binary,
            ["--histogram", "--comparison", "invariance.json", "invariance.json"],
            cwd=max_root,
        )
        max_comp_run = run_checked(
            binary,
            plot_args(
                "--histogram", "--comparison", "--min", "0", "--max", "4", "invariance.json",
                "invariance.json"
            ),
            cwd=max_root
        )
        _, max_comp_default_text, _ = split_comparison_output(max_comp_default.stdout)
        _, max_comp_text, _ = split_comparison_output(max_comp_run.stdout)
        assert max_comp_text == max_comp_default_text

        max_param_default = run_checked(
            binary, ["--histogram", "--parametrized", "max-param.json"], cwd=max_root
        )
        max_param_run = run_checked(
            binary,
            ["--histogram", "--parametrized", "--max", "5", "max-param.json"],
            cwd=max_root,
        )
        _, max_param_default_text = split_parametrized_output(max_param_default.stdout)
        _, max_param_text = split_parametrized_output(max_param_run.stdout)
        assert max_param_text == max_param_default_text
        print(
            "ok: progression, comparison, and parametrized sections stay "
            "unchanged with --max and combined bounds"
        )

        max_svg_path = max_root / "max-upper.svg"
        max_svg_repeat_path = max_root / "max-upper-repeat.svg"
        for svg_target in (max_svg_path, max_svg_repeat_path):
            run_ok(
                binary,
                plot_args("--max", "6", "--bins", "4", "--svg", svg_target.name, "invariance.json"),
                cwd=max_root
            )
        assert max_svg_path.read_bytes() == max_svg_repeat_path.read_bytes()
        max_svg_text = check_svg(
            max_svg_path,
            "time_wall_clock",
            max_commands,
            max_values,
            4,
            "max upper svg",
            upper=6.0,
        )
        assert ">5 s</text>" in max_svg_text
        assert ">6 s</text>" in max_svg_text

        max_combined_svg_path = max_root / "max-combined.svg"
        max_combined_svg_repeat_path = max_root / "max-combined-repeat.svg"
        for svg_target in (max_combined_svg_path, max_combined_svg_repeat_path):
            run_ok(
                binary,
                plot_args(
                    "--min", "0", "--max", "4", "--bins", "4", "--svg", svg_target.name,
                    "invariance.json"
                ),
                cwd=max_root
            )
        assert max_combined_svg_path.read_bytes() == (max_combined_svg_repeat_path.read_bytes())
        max_combined_svg_text = check_svg(
            max_combined_svg_path,
            "time_wall_clock",
            max_commands,
            max_values,
            4,
            "max combined svg",
            lower=0.0,
            upper=4.0,
        )
        assert ">0 s</text>" in max_combined_svg_text
        assert ">4 s</text>" in max_combined_svg_text

        max_html_path = max_root / "max-upper.html"
        max_html_repeat_path = max_root / "max-upper-repeat.html"
        for html_target in (max_html_path, max_html_repeat_path):
            run_ok(
                binary,
                plot_args(
                    "--max", "6", "--bins", "4", "--html", html_target.name, "invariance.json"
                ),
                cwd=max_root
            )
        assert max_html_path.read_bytes() == max_html_repeat_path.read_bytes()
        max_html_text = check_html_file(
            max_html_path,
            max_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "max upper html",
        )
        assert ">5 s</text>" in max_html_text
        assert ">6 s</text>" in max_html_text

        max_combined_html_path = max_root / "max-combined.html"
        max_combined_html_repeat_path = max_root / "max-combined-repeat.html"
        for html_target in (max_combined_html_path, max_combined_html_repeat_path):
            run_ok(
                binary,
                plot_args(
                    "--min", "0", "--max", "4", "--bins", "4", "--html", html_target.name,
                    "invariance.json"
                ),
                cwd=max_root
            )
        assert max_combined_html_path.read_bytes() == (max_combined_html_repeat_path.read_bytes())
        max_combined_html_text = check_html_file(
            max_combined_html_path,
            max_combined_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "max combined html",
        )
        assert ">0 s</text>" in max_combined_html_text
        assert ">4 s</text>" in max_combined_html_text
        print(
            "ok: terminal, SVG, and HTML histogram output applies upper and "
            "combined bounds deterministically"
        )

        max_default_terminal = run_ok(binary, ["--histogram", "invariance.json"], cwd=max_root)
        max_default_terminal_bytes = max_default_terminal.stdout.encode("utf-8")
        check_pinned_bytes(max_default_terminal_bytes, 3988, "f11103236576371b2f05c0f9d56a482a0ce08392915c535efd167a5f1de5638b", "max_default_terminal_bytes")

        max_default_svg_path = max_root / "max-default.svg"
        run_checked(
            binary,
            ["--svg", max_default_svg_path.name, "invariance.json"],
            cwd=max_root,
        )
        max_default_svg_bytes = max_default_svg_path.read_bytes()
        check_pinned_bytes(max_default_svg_bytes, 6803, "a83436a62f739e53a6e9c0a3c77cbc5dca662625f1c6a3ebb2ca8677cb9b38bd", "max_default_svg_bytes")

        max_default_html_path = max_root / "max-default.html"
        run_checked(
            binary,
            ["--html", max_default_html_path.name, "invariance.json"],
            cwd=max_root,
        )
        max_default_html_bytes = max_default_html_path.read_bytes()
        check_pinned_bytes(max_default_html_bytes, 6915, "6d9bff1605a28ec6cd01ea7c502869bbe20ab8bcd0f0a184a88bc8711058773f", "max_default_html_bytes")

        max_min_terminal = run_checked(
            binary,
            ["--histogram", "--bins", "4", "--min", "0", "invariance.json"],
            cwd=max_root,
        )
        max_min_terminal_bytes = max_min_terminal.stdout.encode("utf-8")
        check_pinned_bytes(max_min_terminal_bytes, 2997, "3316db38546e07f0f0272f530d2cde06437047de2395e68fb07c631af6f92219", "max_min_terminal_bytes")

        max_min_svg_path = max_root / "max-min.svg"
        run_checked(
            binary,
            plot_args(
                "--min", "0", "--bins", "4", "--svg", max_min_svg_path.name, "invariance.json"
            ),
            cwd=max_root
        )
        max_min_svg_bytes = max_min_svg_path.read_bytes()
        check_pinned_bytes(max_min_svg_bytes, 5975, "e231b96d4a616aa201a48b36551b84b3af8a81ab42ccc7d82358a543ccc10980", "max_min_svg_bytes")

        max_min_html_path = max_root / "max-min.html"
        run_checked(
            binary,
            plot_args(
                "--min", "0", "--bins", "4", "--html", max_min_html_path.name, "invariance.json"
            ),
            cwd=max_root
        )
        max_min_html_bytes = max_min_html_path.read_bytes()
        check_pinned_bytes(max_min_html_bytes, 6087, "e32df28dbfc0ffe99e9250206d064971427ee428d895ed155f50bb7f6d2720a1", "max_min_html_bytes")
        print("ok: default and --min lower-bound histogram bytes match pre-change pinned hashes")

        max_validation_cases = [
            (["--histogram", "--max"], "missing --max value", []),
            (["--histogram", "--t-max"], "missing --t-max value", []),
            (["--histogram", "--max="], "empty --max= value", []),
            (["--histogram", "--t-max="], "empty --t-max= value", []),
            (["--histogram", "--max", ""], "empty separate --max value", []),
            (["--histogram", "--max", "abc", "invariance.json"], "invalid --max text", []),
            (["--histogram", "--max=1x", "invariance.json"], "invalid --max= text", []),
            (["--histogram", "--max", "1.", "invariance.json"], "invalid trailing decimal point", []),
            (["--histogram", "--max", ".5", "invariance.json"], "invalid leading decimal point", []),
            (["--histogram", "--max", "nan", "invariance.json"], "nan --max", []),
            (["--histogram", "--max=inf", "invariance.json"], "inf --max", []),
            (["--histogram", "--t-max", "-inf", "invariance.json"], "-inf --t-max", []),
            (["--histogram", "--max", "1e999", "invariance.json"], "overflow non-finite --max", []),
            (["--histogram", "--max", "0", "--max", "1", "invariance.json"], "duplicate --max", []),
            (["--histogram", "--max=0", "--max=1", "invariance.json"], "duplicate --max equals", []),
            (["--histogram", "--t-max", "0", "--t-max", "1", "invariance.json"], "duplicate --t-max", []),
            (["--histogram", "--max", "0", "--t-max", "1", "invariance.json"], "duplicate mixed max aliases", []),
            (["--histogram", "--max=0", "--t-max=1", "invariance.json"], "duplicate mixed max alias equals", []),
            (["--histogram", "--max", "1", "max-low.json"], "upper equal data minimum", []),
            (["--histogram", "--max", "0", "max-low.json"], "upper below data minimum", []),
            (["--histogram", "--max", "10", "max-high.json"], "upper equal single command minimum", []),
            (["--histogram", "--max", "5", "max-low.json", "max-high.json"], "later input file upper too low", []),
            (["--max", "1", "--svg", "max-invalid-upper.svg", "max-low.json"], "svg upper equal minimum writes no file", [max_root / "max-invalid-upper.svg"]),
            (["--max", "1", "--html", "max-invalid-upper.html", "max-low.json"], "html upper equal minimum writes no file", [max_root / "max-invalid-upper.html"]),
            (["--histogram", "--min", "4", "--max", "4", "invariance.json"], "min equal max", []),
            (["--histogram", "--min", "5", "--max", "4", "invariance.json"], "min above max", []),
            (["--histogram", "--t-min=2", "--t-max=1", "invariance.json"], "t-min above t-max", []),
            (["--max", "6", "invariance.json"], "--max without histogram", []),
            (["--max=6", "invariance.json"], "--max= without histogram", []),
            (["--t-max", "6", "invariance.json"], "--t-max without histogram", []),
            (["--progression", "--max", "6", "invariance.json"], "--max with progression", []),
            (["--whisker", "--max", "6", "invariance.json"], "--max with whisker", []),
            (["--comparison", "--max", "6", "invariance.json", "max-second.json"], "--max with comparison", []),
            (["--parametrized", "--max", "6", "max-param.json"], "--max with parametrized", []),
            (["--progression", "--svg", "max-invalid-prog.svg", "--max", "6", "invariance.json"], "--max with progression svg", [max_root / "max-invalid-prog.svg"]),
            (["--whisker", "--svg", "max-invalid-whisk.svg", "--max", "6", "invariance.json"], "--max with whisker svg", [max_root / "max-invalid-whisk.svg"]),
            (["--comparison", "--svg", "max-invalid-comp.svg", "--max", "6", "invariance.json", "max-second.json"], "--max with comparison svg", [max_root / "max-invalid-comp.svg"]),
            (["--parametrized", "--svg", "max-invalid-param.svg", "--max", "6", "max-param.json"], "--max with parametrized svg", [max_root / "max-invalid-param.svg"]),
            (["--histogram", "--progression", "--svg", "max-invalid-conflict-a.svg", "--max", "6", "invariance.json"], "--max with conflicting histogram progression svg", [max_root / "max-invalid-conflict-a.svg"]),
            (["--svg", "max-invalid-conflict-b.svg", "--html", "max-invalid-conflict-c.html", "--max", "6", "invariance.json"], "--max with conflicting svg html", [max_root / "max-invalid-conflict-b.svg", max_root / "max-invalid-conflict-c.html"]),
            (["--histogram", "--whisker", "--html", "max-invalid-conflict-d.html", "--max", "6", "invariance.json"], "--max with conflicting histogram whisker html", [max_root / "max-invalid-conflict-d.html"]),
        ]
        check_usage_cases(
            binary,
            max_validation_cases,
            cwd=max_root,
            shape="target",
            stderr_prefix="error:",
            usage="Usage: hyperfart-plot ",
        )
        print("ok: --max/--t-max validation errors exit 2 without stdout or chart files")

    with tempfile.TemporaryDirectory() as title_temp_dir:
        title_root = Path(title_temp_dir)
        write_json(title_root / "hyperfine.json", hyperfine_doc, indent=2)
        write_json(title_root / "progression.json", progression_doc, indent=2)
        write_json(title_root / "whisker.json", whisker_doc, indent=2)
        write_json(title_root / "c1.json", comp1_doc)
        write_json(title_root / "c2.json", comp2_doc)
        write_json(title_root / "pa.json", param_a_doc, indent=2)
        write_json(title_root / "pb.json", param_b_doc, indent=2)
        title_special = "a & b < c > d \" e ' f\u0001"
        title_special_escaped = "a &amp; b &lt; c &gt; d &quot; e &apos; f\ufffd"
        title_special_parsed = title_special.replace("\u0001", "\ufffd")
        title_plain = "baseline vs candidate"
        default_chart_cases = ( ( "histogram", [], ["--histogram"], ["hyperfine.json"], "<title>hyperfart-plot histogram: time_wall_clock</title>", 3265, "843caf6fdf4e87f4dbb3af11fad0daa6054d160178dd2d5f7e447f1463008c22", 5095, "b5abf2550ef8109b4323b11f1940e42753135d2c9b60105bd7fea0cff5f8acfd", 5207, "3237119da6f3468497f975cdbf08e9307556e51c0057c66148a65acb048018a3", ), ( "progression", ["--progression"], ["--progression"], ["progression.json"], "<title>hyperfart-plot progression: time_wall_clock</title>", 5304, "4a976e39998707976ce564abd2b19540f4a6df181a4a0504799288e3f8f8a5eb", 7598, "2c99ab3257a5da6ebdf0f60be614961e4f48a59bd3312fd69537cd265839c0b5", 7712, "2b0221e457a0ae8e2ef2eb3e694551a23a3593574ba5f04d9670cafd7f297533", ), ( "whisker", ["--whisker"], ["--whisker"], ["whisker.json"], "<title>hyperfart-plot whisker: time_wall_clock</title>", 5243, "6795cad419a0ae0d9a110a23e0af91cdf149c72b282b331f51b1939dc0c931b4", 9813, "1ee961b58f22a6ebdcceab94ea36944c130de4aa8b3196d0d1c5a63556f302c4", 9923, "540aa1bfceb2c1be33ae0517aca8d2966a7e2f51239fb82c9981be6b865cc818", ), ( "comparison", ["--comparison"], ["--comparison"], ["c1.json", "c2.json"], "<title>hyperfart-plot comparison: time_wall_clock</title>", 2018, "a82d45e7302bd35d0ea3436ab4ba57922bd4fbded8f9cc53ee564fe141b32de5", 2752, "a3013e4e5dea51eaf0dda25a8c6f4b0fdc156efffd253330036efd1cdbc33aac", 2865, "a81848724fa7ecf805e6c37fd8a6366c8541ad1965638524f8954cee5286c091", ), ( "parametrized", ["--parametrized"], ["--parametrized"], ["pa.json", "pb.json"], "<title>hyperfart-plot parametrized: p vs time_wall_clock</title>", 2159, "75011d2a6b3ae21ecfe5b7869f0214759ff985c9c2a06d431171366e10e2d4d0", 3832, "ea6e28052bf2b8efcd578dae6db5db68775ac1cc608408b80819ca24523044b0", 3952, "02cfa60bc12e31cd6dc57ffb8abc2be02a9b0635e585c87a26068380d1741920", ), )
        default_outputs = {}
        for (
            chart_name,
            chart_opts,
            terminal_chart_opts,
            chart_inputs,
            default_title,
            term_size,
            term_sha,
            svg_size,
            svg_sha,
            html_size,
            html_sha,
        ) in default_chart_cases:
            terminal_run = run_ok(
                binary,
                terminal_chart_opts + chart_inputs,
                cwd=title_root,
                label=chart_name,
            )
            terminal_bytes = terminal_run.stdout.encode("utf-8")
            normalized_terminal = TERMINAL_FLOAT_RE.sub(b"<FLOAT>", terminal_bytes)
            check_pinned_bytes(normalized_terminal, term_size, term_sha, chart_name)
            default_svg = title_root / ("title-default-" + chart_name + ".svg")
            svg_run = run_ok(
                binary,
                chart_opts + ["--svg", str(default_svg)] + chart_inputs,
                cwd=title_root,
                label=chart_name,
            )
            svg_bytes = default_svg.read_bytes()
            check_pinned_bytes(svg_bytes, svg_size, svg_sha, chart_name)
            assert default_title.encode("utf-8") in svg_bytes, chart_name
            default_html = title_root / ("title-default-" + chart_name + ".html")
            html_run = run_ok(
                binary,
                chart_opts + ["--html", str(default_html)] + chart_inputs,
                cwd=title_root,
                label=chart_name,
            )
            html_bytes = default_html.read_bytes()
            check_pinned_bytes(html_bytes, html_size, html_sha, chart_name)
            assert html_bytes.count(default_title.encode("utf-8")) == 2, chart_name
            default_outputs[chart_name] = (
                terminal_bytes,
                svg_bytes,
                html_bytes,
                default_title,
            )
        print(
            "ok: default terminal, SVG, and HTML bytes for all five chart types "
            "match pre-change output"
        )

        for (
            chart_name,
            chart_opts,
            terminal_chart_opts,
            chart_inputs,
            default_title,
            _term_size,
            _term_sha,
            _svg_size,
            _svg_sha,
            _html_size,
            _html_sha,
        ) in default_chart_cases[:4]:
            terminal_bytes, default_svg_bytes, default_html_bytes, _ = default_outputs[chart_name]
            for title_value, title_parsed, title_form in (
                (title_plain, title_plain, "separate"),
                (title_special, title_special_parsed, "equals"),
            ):
                if title_form == "separate":
                    title_args = ["--title", title_value]
                else:
                    title_args = ["--title=" + title_value]
                label = "%s title %s" % (chart_name, title_form)
                if title_parsed == title_plain:
                    expected_escaped = title_plain
                else:
                    expected_escaped = title_special_escaped
                expected_title_line = "<title>" + expected_escaped + "</title>"
                svg_path = title_root / ("title-%s-%s.svg" % (chart_name, title_form))
                svg_run = run_ok(
                    binary,
                    chart_opts + ["--svg", str(svg_path)] + title_args + chart_inputs,
                    cwd=title_root,
                    label=label,
                )
                svg_bytes = svg_path.read_bytes()
                assert svg_bytes.count(b"<title>") == 1, label
                assert (expected_title_line.encode("utf-8") + b"\n") in svg_bytes, label
                assert ("hyperfart-plot " + chart_name + ":").encode("utf-8") not in svg_bytes, (
                    label
                )
                assert b"\x01" not in svg_bytes, label
                svg_root = ET.fromstring(svg_bytes.decode("utf-8"))
                svg_titles = svg_root.findall(ns + "title")
                assert len(svg_titles) == 1, label
                assert (svg_titles[0].text or "") == title_parsed, label
                assert (
                    default_svg_bytes.replace(
                        default_title.encode("utf-8"),
                        expected_title_line.encode("utf-8"),
                    )
                    == svg_bytes
                ), label

                svg_repeat = title_root / ("title-%s-%s-repeat.svg" % (chart_name, title_form))
                svg_repeat_run = run_checked(
                    binary,
                    chart_opts + ["--svg", str(svg_repeat)] + title_args + chart_inputs,
                    cwd=title_root,
                    label=label,
                )
                assert svg_repeat.read_bytes() == svg_bytes, label
                assert svg_repeat_run.stdout == svg_run.stdout, label

                html_path = title_root / ("title-%s-%s.html" % (chart_name, title_form))
                html_run = run_ok(
                    binary,
                    chart_opts + ["--html", str(html_path)] + title_args + chart_inputs,
                    cwd=title_root,
                    label=label,
                )
                check_html_file(html_path, svg_path, expected_escaped, label + " html")
                html_bytes = html_path.read_bytes()
                assert html_bytes.count(b"<title>") == 2, label
                assert (
                    default_html_bytes.replace(
                        default_title.encode("utf-8"),
                        expected_title_line.encode("utf-8"),
                    )
                    == html_bytes
                ), label
                html_repeat = title_root / ("title-%s-%s-repeat.html" % (chart_name, title_form))
                html_repeat_run = run_checked(
                    binary,
                    chart_opts + ["--html", str(html_repeat)] + title_args + chart_inputs,
                    cwd=title_root,
                    label=label,
                )
                assert html_repeat.read_bytes() == html_bytes, label
                assert html_repeat_run.stdout == html_run.stdout, label

                terminal_svg = title_root / ("title-%s-%s-terminal.svg" % (chart_name, title_form))
                terminal_title_run = run_ok(
                    binary,
                    terminal_chart_opts + ["--svg", str(terminal_svg)] + title_args + chart_inputs,
                    cwd=title_root,
                    label=label,
                )
                assert terminal_title_run.stdout.encode("utf-8") == (terminal_bytes), label
        print(
            "ok: --title sets escaped SVG and HTML titles for all four chart "
            "types with unchanged terminal output"
        )

        title_error_cases = [
            (
                ["--svg", "title-invalid-missing.svg", "hyperfine.json", "--title"],
                "missing --title value",
                title_root / "title-invalid-missing.svg",
            ),
            (
                ["--svg", "title-invalid-empty.svg", "--title", "", "hyperfine.json"],
                "empty separate --title value",
                title_root / "title-invalid-empty.svg",
            ),
            (
                ["--svg", "title-invalid-empty-eq.svg", "--title=", "hyperfine.json"],
                "empty equals --title value",
                title_root / "title-invalid-empty-eq.svg",
            ),
            (
                [
                    "--svg",
                    "title-invalid-dup.svg",
                    "--title",
                    "a",
                    "--title",
                    "b",
                    "hyperfine.json",
                ],
                "duplicate separate --title",
                title_root / "title-invalid-dup.svg",
            ),
            (
                [
                    "--svg",
                    "title-invalid-dup-eq.svg",
                    "--title=a",
                    "--title=b",
                    "hyperfine.json",
                ],
                "duplicate equals --title",
                title_root / "title-invalid-dup-eq.svg",
            ),
            (
                [
                    "--svg",
                    "title-invalid-dup-mixed.svg",
                    "--title",
                    "a",
                    "--title=b",
                    "hyperfine.json",
                ],
                "duplicate mixed --title",
                title_root / "title-invalid-dup-mixed.svg",
            ),
            (
                [
                    "--svg",
                    "title-invalid-dup-mixed2.svg",
                    "--title=a",
                    "--title",
                    "b",
                    "hyperfine.json",
                ],
                "duplicate mixed --title equals first",
                title_root / "title-invalid-dup-mixed2.svg",
            ),
            (["--title", "x", "hyperfine.json"], "--title without svg or html", None),
            ( ["--histogram", "--title=x", "hyperfine.json"], "--title equals without svg or html", None, ),
            (
                [
                    "--parametrized",
                    "--svg",
                    "title-invalid-param.svg",
                    "--title",
                    "x",
                    "pa.json",
                ],
                "--title with parametrized svg",
                title_root / "title-invalid-param.svg",
            ),
            (
                [
                    "--parametrized",
                    "--html",
                    "title-invalid-param.html",
                    "--title=x",
                    "pa.json",
                ],
                "--title with parametrized html",
                title_root / "title-invalid-param.html",
            ),
            ( ["--parametrized", "--title", "x", "pa.json"], "--title with parametrized terminal", None, ),
        ]
        check_usage_cases(
            binary,
            title_error_cases,
            cwd=title_root,
            shape="target",
            stderr_prefix="error:",
            usage="Usage: hyperfart-plot ",
            forbidden=(
                title_root / "title-invalid-param.svg",
                title_root / "title-invalid-param.html",
            ),
        )
        print("ok: --title validation errors exit 2 without stdout or chart files")

    with tempfile.TemporaryDirectory() as log_temp_dir:
        log_root = Path(log_temp_dir)
        log_values = {
            "log-a": [0.0] * 15 + [1.0] * 3 + [2.0],
            "log-b": [0.0] * 7 + [1.0] * 3 + [2.0],
            "log-equal": [5.0, 5.0, 5.0],
        }
        log_commands = ["log-a", "log-b"]

        def write_log_doc(path: Path, commands: list[str]) -> None:
            document = make_document(
                [time_result(command, log_values[command]) for command in commands]
            )
            write_json(path, document, indent=2)

        write_log_doc(log_root / "log_a.json", ["log-a"])
        write_log_doc(log_root / "log_b.json", ["log-b"])
        write_log_doc(log_root / "log_multi.json", log_commands)
        write_log_doc(log_root / "log_equal.json", ["log-equal"])

        log_hist_run, log_hist_sections = run_sections(binary, ["--histogram", "--log-count", "--bins", "4", "--max", "4", "log_a.json"], 1, cwd=log_root, ok=True)
        check_log_histogram(
            log_hist_sections[0]["commands"][0],
            log_values["log-a"],
            4,
            "log terminal single file",
            upper=4.0,
        )
        assert_same_stdout(binary, ["--histogram", "--log-count", "--bins", "4", "--max", "4", "log_a.json"], log_hist_run, cwd=log_root)

        default_hist_run = run_ok(
            binary,
            ["--histogram", "--bins", "4", "--max", "4", "log_a.json"],
            cwd=log_root,
        )
        default_hist_bytes = default_hist_run.stdout.encode("utf-8")
        check_pinned_bytes(default_hist_bytes, 682, "74a984e142703d2ecb7bfc3a557071aa1ccf3dc4e6d725d61cf653b29e6732e0", "default_hist_bytes")
        default_hist_sections = parse_output(default_hist_run.stdout)
        default_rows = default_hist_sections[0]["commands"][0]["histogram"]["rows"]
        log_rows = log_hist_sections[0]["commands"][0]["histogram"]["rows"]
        assert len(default_rows) == len(log_rows) == 4
        default_max_count = max(row["count"] for row in default_rows)
        log_max_count = max(row["count"] for row in log_rows)
        for default_row, log_row in zip(default_rows, log_rows):
            assert default_row["index"] == log_row["index"]
            assert default_row["range"] == log_row["range"]
            assert default_row["count"] == log_row["count"]
            assert len(default_row["bar"]) == expected_bar_length(
                default_row["count"], default_max_count
            )
            assert len(log_row["bar"]) == expected_log_bar_length(
                log_row["count"], log_max_count, 40
            )
        assert default_hist_run.stdout != log_hist_run.stdout

        _, multi_log_sections = run_sections(binary, plot_args(
                "--histogram", "--log-count", "--bins", "4", "--max", "4", "log_a.json",
                "log_b.json"
            ), 2, cwd=log_root, ok=True)
        check_log_histogram(
            multi_log_sections[0]["commands"][0],
            log_values["log-a"],
            4,
            "log terminal multi file 1",
            upper=4.0,
        )
        check_log_histogram(
            multi_log_sections[1]["commands"][0],
            log_values["log-b"],
            4,
            "log terminal multi file 2",
            upper=4.0,
        )
        multi_default_run = run_checked(
            binary,
            ["--histogram", "--bins", "4", "--max", "4", "log_a.json", "log_b.json"],
            cwd=log_root,
        )
        multi_default_sections = parse_output(multi_default_run.stdout)
        for default_section, log_section in zip(multi_default_sections, multi_log_sections):
            default_rows = default_section["commands"][0]["histogram"]["rows"]
            log_rows = log_section["commands"][0]["histogram"]["rows"]
            assert [(row["range"], row["count"]) for row in default_rows] == [
                (row["range"], row["count"]) for row in log_rows
            ]

        bounded_run = run_checked(
            binary,
            plot_args(
                "--histogram", "--log-count", "--bins", "4", "--min", "0", "--max", "4",
                "log_a.json"
            ),
            cwd=log_root
        )
        bounded_sections = parse_output(bounded_run.stdout)
        check_log_histogram(
            bounded_sections[0]["commands"][0],
            log_values["log-a"],
            4,
            "log terminal bounded",
            lower=0.0,
            upper=4.0,
        )
        bounded_plain_run = run_checked(
            binary,
            ["--histogram", "--bins", "4", "--min", "0", "--max", "4", "log_a.json"],
            cwd=log_root,
        )
        bounded_plain_sections = parse_output(bounded_plain_run.stdout)
        plain_rows = bounded_plain_sections[0]["commands"][0]["histogram"]["rows"]
        log_rows = bounded_sections[0]["commands"][0]["histogram"]["rows"]
        assert [(row["range"], row["count"]) for row in plain_rows] == [
            (row["range"], row["count"]) for row in log_rows
        ]

        zero_run = run_checked(
            binary,
            plot_args(
                "--histogram", "--log-count", "--bins", "2", "--min", "10", "--max", "20",
                "log_a.json"
            ),
            cwd=log_root
        )
        zero_sections = parse_output(zero_run.stdout)
        zero_rows = zero_sections[0]["commands"][0]["histogram"]["rows"]
        assert [row["count"] for row in zero_rows] == [0, 0]
        assert all(row["bar"] == "" for row in zero_rows)
        check_log_histogram(
            zero_sections[0]["commands"][0],
            log_values["log-a"],
            2,
            "log terminal all-zero range",
            lower=10.0,
            upper=20.0,
        )

        equal_run = run_checked(
            binary, ["--histogram", "--log-count", "log_equal.json"], cwd=log_root
        )
        equal_sections = parse_output(equal_run.stdout)
        equal_command = equal_sections[0]["commands"][0]
        assert equal_command["histogram"]["bins"] == 1
        assert equal_command["histogram"]["rows"][0]["count"] == 3
        assert len(equal_command["histogram"]["rows"][0]["bar"]) == 40
        check_log_histogram(equal_command, log_values["log-equal"], 10, "log terminal all-equal")

        log_svg_path = log_root / "log-multi.svg"
        run_ok(
            binary,
            plot_args(
                "--svg", log_svg_path, "--log-count", "--bins", "4", "--max", "4", "log_multi.json"
            ),
            cwd=log_root
        )
        log_svg_text = check_log_svg(
            log_svg_path,
            "time_wall_clock",
            log_commands,
            log_values,
            4,
            "log svg multi command",
            upper=4.0,
        )
        default_svg_path = log_root / "log-multi-default.svg"
        run_ok(
            binary,
            plot_args("--svg", default_svg_path, "--bins", "4", "--max", "4", "log_multi.json"),
            cwd=log_root
        )
        default_svg_text = default_svg_path.read_text(encoding="utf-8")
        assert log_svg_text != default_svg_text
        assert normalized_log_svg(log_svg_text) == normalized_log_svg(default_svg_text)
        log_svg_repeat = log_root / "log-multi-repeat.svg"
        assert_same_file_bytes(binary, plot_args(
                "--svg", log_svg_repeat, "--log-count", "--bins", "4", "--max", "4",
                "log_multi.json"
            ), log_svg_repeat, log_svg_path, cwd=log_root)

        log_html_path = log_root / "log-multi.html"
        run_ok(
            binary,
            plot_args(
                "--html", log_html_path, "--log-count", "--bins", "4", "--max", "4",
                "log_multi.json"
            ),
            cwd=log_root
        )
        check_html_file(
            log_html_path,
            log_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "log html multi command",
        )
        log_html_repeat = log_root / "log-multi-repeat.html"
        assert_same_file_bytes(binary, plot_args(
                "--html", log_html_repeat, "--log-count", "--bins", "4", "--max", "4",
                "log_multi.json"
            ), log_html_repeat, log_html_path, cwd=log_root)

        log_a_svg_path = log_root / "log-a.svg"
        run_checked(
            binary,
            plot_args(
                "--svg", log_a_svg_path, "--log-count", "--bins", "4", "--max", "4", "log_a.json"
            ),
            cwd=log_root
        )
        check_log_svg(
            log_a_svg_path,
            "time_wall_clock",
            ["log-a"],
            log_values,
            4,
            "log svg single file",
            upper=4.0,
        )
        log_b_html_path = log_root / "log-b.html"
        log_b_svg_path = log_root / "log-b.svg"
        run_checked(
            binary,
            plot_args(
                "--svg", log_b_svg_path, "--log-count", "--bins", "4", "--max", "4", "log_b.json"
            ),
            cwd=log_root
        )
        check_log_svg(
            log_b_svg_path,
            "time_wall_clock",
            ["log-b"],
            log_values,
            4,
            "log svg second file",
            upper=4.0,
        )
        run_checked(
            binary,
            plot_args(
                "--html", log_b_html_path, "--log-count", "--bins", "4", "--max", "4", "log_b.json"
            ),
            cwd=log_root
        )
        check_html_file(
            log_b_html_path,
            log_b_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "log html second file",
        )

        equal_svg_path = log_root / "log-equal.svg"
        run_checked(
            binary,
            ["--svg", str(equal_svg_path), "--log-count", "log_equal.json"],
            cwd=log_root,
        )
        check_log_svg(
            equal_svg_path,
            "time_wall_clock",
            ["log-equal"],
            log_values,
            10,
            "log svg all-equal",
        )

        default_svg_single = log_root / "log-a-default.svg"
        run_checked(
            binary,
            plot_args("--svg", default_svg_single, "--bins", "4", "--max", "4", "log_a.json"),
            cwd=log_root
        )
        check_pinned_bytes(default_svg_single.read_bytes(), 1716, "1495aa93e9688941023f9c0fa3a30b66414204aaa26aeedb3d9cc60879faef5b", "default_svg_single")
        default_html_single = log_root / "log-a-default.html"
        run_checked(
            binary,
            plot_args("--html", default_html_single, "--bins", "4", "--max", "4", "log_a.json"),
            cwd=log_root
        )
        check_pinned_bytes(default_html_single.read_bytes(), 1828, "69a86e45d24249dabf9d1d001e3310af9f394642b5fa589f968971b12b9e354a", "default_html_single")

        combo_plain_run = run_checked(
            binary,
            ["--histogram", "--progression", "--bins", "4", "--max", "4", "log_a.json"],
            cwd=log_root,
        )
        combo_log_run = run_checked(
            binary,
            plot_args(
                "--histogram", "--progression", "--log-count", "--bins", "4", "--max", "4",
                "log_a.json"
            ),
            cwd=log_root
        )
        assert combo_log_run.stdout != combo_plain_run.stdout
        assert without_histogram_lines(combo_log_run.stdout) == (
            without_histogram_lines(combo_plain_run.stdout)
        )
        combo_log_sections = parse_output(combo_log_run.stdout)
        check_log_histogram(
            combo_log_sections[0]["commands"][0],
            log_values["log-a"],
            4,
            "log terminal with progression",
            upper=4.0,
        )

        title_log_svg = log_root / "log-title.svg"
        run_checked(
            binary,
            plot_args(
                "--svg", title_log_svg, "--title", "a & b < c", "--log-count", "--bins", "4",
                "--max", "4", "log_multi.json"
            ),
            cwd=log_root
        )
        title_log_text = check_log_svg(
            title_log_svg,
            "time_wall_clock",
            log_commands,
            log_values,
            4,
            "log svg with title",
            upper=4.0,
        )
        assert "<title>a &amp; b &lt; c</title>" in title_log_text
        title_default_svg = log_root / "log-title-default.svg"
        run_checked(
            binary,
            plot_args(
                "--svg", title_default_svg, "--title", "a & b < c", "--bins", "4", "--max", "4",
                "log_multi.json"
            ),
            cwd=log_root
        )
        assert normalized_log_svg(title_log_text) == normalized_log_svg(
            title_default_svg.read_text(encoding="utf-8")
        )
        title_log_html = log_root / "log-title.html"
        run_checked(
            binary,
            plot_args(
                "--html", title_log_html, "--title", "a & b < c", "--log-count", "--bins", "4",
                "--max", "4", "log_multi.json"
            ),
            cwd=log_root
        )
        check_html_file(title_log_html, title_log_svg, "a &amp; b &lt; c", "log html with title")

        log_error_cases = [
            (
                ["--histogram", "--log-count", "--log-count", "log_a.json"],
                "duplicate --log-count",
                "error: option '--log-count' specified more than once",
                [],
            ),
            (['--log-count=1', 'log_a.json'], '--log-count equals', "error: unknown option '--log-count=1'", []),
            (['--log-count', 'log_a.json'], '--log-count without histogram', "error: option '--log-count' requires", []),
            (
                ["--progression", "--log-count", "log_a.json"],
                "--log-count with progression",
                "error: option '--log-count' requires",
                [],
            ),
            (
                ["--whisker", "--log-count", "log_a.json"],
                "--log-count with whisker",
                "error: option '--log-count' requires",
                [],
            ),
            (
                ["--comparison", "--log-count", "log_a.json", "log_b.json"],
                "--log-count with comparison",
                "error: option '--log-count' requires",
                [],
            ),
            (
                ["--parametrized", "--log-count", "log_a.json"],
                "--log-count with parametrized",
                "error: option '--log-count' requires",
                [],
            ),
            (
                [
                    "--progression",
                    "--svg",
                    "log-invalid-prog.svg",
                    "--log-count",
                    "log_a.json",
                ],
                "--log-count with progression svg",
                "error: option '--log-count' requires",
                [log_root / "log-invalid-prog.svg"],
            ),
            (
                [
                    "--progression",
                    "--html",
                    "log-invalid-prog.html",
                    "--log-count",
                    "log_a.json",
                ],
                "--log-count with progression html",
                "error: option '--log-count' requires",
                [log_root / "log-invalid-prog.html"],
            ),
            (
                [
                    "--parametrized",
                    "--svg",
                    "log-invalid-param.svg",
                    "--log-count",
                    "log_a.json",
                ],
                "--log-count with parametrized svg",
                "error: option '--log-count' requires",
                [log_root / "log-invalid-param.svg"],
            ),
            (
                [
                    "--parametrized",
                    "--html",
                    "log-invalid-param.html",
                    "--log-count",
                    "log_a.json",
                ],
                "--log-count with parametrized html",
                "error: option '--log-count' requires",
                [log_root / "log-invalid-param.html"],
            ),
        ]
        check_usage_cases(
            binary,
            log_error_cases,
            cwd=log_root,
            shape="message_targets",
            stderr_prefix="error:",
            usage="Usage: hyperfart-plot ",
        )

        print(
            "ok: --log-count scales terminal, SVG, and HTML histogram bars "
            "with unchanged counts, labels, titles, progression, and defaults"
        )
        print("ok: --log-count validation errors exit 2 without stdout or chart files")

    with tempfile.TemporaryDirectory() as log_x_temp_dir:
        lx_root = Path(log_x_temp_dir)
        lx_a_points = [("la-one", 1.0, 10.0, 1.0), ("la-ten", 10.0, 20.0, 2.0)]
        lx_b_points = [("lb-ten", 10.0, 30.0, 3.0), ("lb-hundred", 100.0, 40.0, 4.0)]
        lx_a_doc = make_param_document(
            [
                make_param_result("la-one", [9.0, 10.0, 11.0], "p", "1"),
                make_param_result("la-ten", [18.0, 20.0, 22.0], "p", 10),
            ]
        )
        lx_b_doc = make_param_document(
            [
                make_param_result("lb-ten", [27.0, 30.0, 33.0], "p", 10),
                make_param_result("lb-hundred", [36.0, 40.0, 44.0], "p", 100),
            ]
        )
        write_json(lx_root / "lx_a.json", lx_a_doc, indent=2)
        write_json(lx_root / "lx_b.json", lx_b_doc, indent=2)
        lx_single_doc = make_param_document(
            [
                make_param_result("s-one", [9.0, 10.0, 11.0], "p", 1),
                make_param_result("s-ten", [18.0, 20.0, 22.0], "p", 10),
                make_param_result("s-hundred", [36.0, 40.0, 44.0], "p", 100),
            ]
        )
        write_json(lx_root / "lx_single.json", lx_single_doc, indent=2)
        lx_files = [
            {"path": "lx_a.json", "points": lx_a_points},
            {"path": "lx_b.json", "points": lx_b_points},
        ]
        def lx_args(*options, files=("lx_a.json", "lx_b.json")):
            return ["--parametrized", *options, *files]

        lx_terminal_default = run_ok(binary, lx_args(), cwd=lx_root)
        lx_terminal = assert_same_stdout(binary, lx_args("--log-x"), lx_terminal_default, cwd=lx_root, runner=run_ok)
        assert_same_stdout(binary, lx_args("--log-x"), lx_terminal, cwd=lx_root)

        lx_linear_svg = lx_root / "lx-linear.svg"
        run_checked( binary, lx_args("--svg", str(lx_linear_svg)), cwd=lx_root )
        lx_linear_text = check_parametrized_svg_file(
            lx_linear_svg, "p", "time_wall_clock", lx_files, "log-x linear svg"
        )
        lx_svg = lx_root / "lx-log.svg"
        assert_same_stdout(binary, lx_args("--log-x", "--svg", str(lx_svg)), lx_terminal_default, cwd=lx_root, runner=run_ok)
        lx_svg_text = check_parametrized_svg_file(
            lx_svg, "p", "time_wall_clock", lx_files, "log-x svg", log_x=True
        )
        assert lx_svg_text != lx_linear_text
        lx_svg_repeat = lx_root / "lx-log-repeat.svg"
        assert_same_file_bytes(
            binary,
            lx_args("--log-x", "--svg", str(lx_svg_repeat)),
            lx_svg_repeat,
            lx_svg,
            cwd=lx_root,
        )

        lx_svg_root = ET.fromstring(lx_svg_text)
        lx_linear_root = ET.fromstring(lx_linear_text)
        lx_ns = "{http://www.w3.org/2000/svg}"
        lx_groups = lx_svg_root.findall(lx_ns + "g")
        lx_linear_groups = lx_linear_root.findall(lx_ns + "g")
        assert len(lx_groups) == 2
        assert [circle.attrib["cx"] for circle in lx_groups[0].findall(lx_ns + "circle")] == [
            "60",
            "410",
        ]
        assert [circle.attrib["cx"] for circle in lx_groups[1].findall(lx_ns + "circle")] == [
            "410",
            "760",
        ]
        assert [circle.attrib["cy"] for circle in lx_groups[0].findall(lx_ns + "circle")] == [
            circle.attrib["cy"] for circle in lx_linear_groups[0].findall(lx_ns + "circle")
        ]
        assert [circle.attrib["cy"] for circle in lx_groups[1].findall(lx_ns + "circle")] == [
            circle.attrib["cy"] for circle in lx_linear_groups[1].findall(lx_ns + "circle")
        ]
        lx_panel_lines = lx_groups[0].findall(lx_ns + "line")[2:]
        assert [(line.attrib["x1"], line.attrib["x2"]) for line in lx_panel_lines] == [
            ("60", "60"),
            ("60", "65"),
            ("60", "65"),
            ("410", "410"),
            ("405", "415"),
            ("405", "415"),
        ]
        lx_linear_lines = lx_linear_groups[0].findall(lx_ns + "line")[2:]
        assert [(line.attrib["y1"], line.attrib["y2"]) for line in lx_panel_lines] == [
            (line.attrib["y1"], line.attrib["y2"]) for line in lx_linear_lines
        ]
        lx_title = "hyperfart-plot parametrized: p vs time_wall_clock"
        lx_html = lx_root / "lx-log.html"
        assert_same_stdout(binary, lx_args("--log-x", "--html", str(lx_html)), lx_terminal_default, cwd=lx_root, runner=run_ok)
        lx_inline = check_html_file(lx_html, lx_svg, lx_title, "log-x html")
        assert '<circle cx="410"' in lx_inline
        assert lx_html.read_bytes().endswith(b"</body>\n</html>\n")
        lx_html_repeat = lx_root / "lx-log-repeat.html"
        assert_same_file_bytes(
            binary,
            lx_args("--log-x", "--html", str(lx_html_repeat)),
            lx_html_repeat,
            lx_html,
            cwd=lx_root,
        )

        lx_single_svg = lx_root / "lx-single-log.svg"
        run_checked(
            binary,
            lx_args("--log-x", "--svg", str(lx_single_svg), files=("lx_single.json",)),
            cwd=lx_root,
        )
        lx_single_text = check_parametrized_svg_file(
            lx_single_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "lx_single.json",
                    "points": [
                        ("s-one", 1.0, 10.0, 1.0),
                        ("s-ten", 10.0, 20.0, 2.0),
                        ("s-hundred", 100.0, 40.0, 4.0),
                    ],
                }
            ],
            "log-x single file svg",
            log_x=True,
        )
        lx_single_root = ET.fromstring(lx_single_text)
        assert [
            circle.attrib["cx"] for circle in lx_single_root.findall(".//" + lx_ns + "circle")
        ] == ["60", "410", "760"]
        lx_single_errors = lx_single_root.findall(".//" + lx_ns + "line")[2:]
        assert [(line.attrib["x1"], line.attrib["x2"]) for line in lx_single_errors] == [
            ("60", "60"),
            ("60", "65"),
            ("60", "65"),
            ("410", "410"),
            ("405", "415"),
            ("405", "415"),
            ("760", "760"),
            ("755", "760"),
            ("755", "760"),
        ]

        write_json(lx_root / "pa.json", param_a_doc, indent=2)
        write_json(lx_root / "pb.json", param_b_doc, indent=2)
        lx_default_terminal = run_checked(
            binary, ["--parametrized", "pa.json", "pb.json"], cwd=lx_root
        )
        lx_default_terminal_bytes = TERMINAL_FLOAT_RE.sub(
            b"<FLOAT>", lx_default_terminal.stdout.encode("utf-8")
        )
        check_pinned_bytes(lx_default_terminal_bytes, 2159, "75011d2a6b3ae21ecfe5b7869f0214759ff985c9c2a06d431171366e10e2d4d0", "lx_default_terminal_bytes")
        lx_default_svg = lx_root / "lx-default.svg"
        run_checked(
            binary,
            ["--parametrized", "--svg", str(lx_default_svg), "pa.json", "pb.json"],
            cwd=lx_root,
        )
        lx_default_svg_bytes = lx_default_svg.read_bytes()
        check_pinned_bytes(lx_default_svg_bytes, 3832, "ea6e28052bf2b8efcd578dae6db5db68775ac1cc608408b80819ca24523044b0", "lx_default_svg_bytes")
        lx_default_html = lx_root / "lx-default.html"
        run_checked(
            binary,
            ["--parametrized", "--html", str(lx_default_html), "pa.json", "pb.json"],
            cwd=lx_root,
        )
        lx_default_html_bytes = lx_default_html.read_bytes()
        check_pinned_bytes(lx_default_html_bytes, 3952, "02cfa60bc12e31cd6dc57ffb8abc2be02a9b0635e585c87a26068380d1741920", "lx_default_html_bytes")

        lx_nonpositive_linear_doc = make_param_document(
            [
                make_param_result("neg-two", [9.0, 10.0, 11.0], "p", -2),
                make_param_result("zero", [18.0, 20.0, 22.0], "p", 0),
            ]
        )
        write_json(lx_root / "lx_nonpositive_linear.json", lx_nonpositive_linear_doc)
        lx_nonpositive_svg = lx_root / "lx-nonpositive-linear.svg"
        run_checked(
            binary,
            plot_args("--parametrized", "--svg", lx_nonpositive_svg, "lx_nonpositive_linear.json"),
            cwd=lx_root
        )
        lx_nonpositive_text = check_parametrized_svg_file(
            lx_nonpositive_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "lx_nonpositive_linear.json",
                    "points": [("neg-two", -2.0, 10.0, 1.0), ("zero", 0.0, 20.0, 2.0)],
                }
            ],
            "linear non-positive svg",
        )
        lx_nonpositive_root = ET.fromstring(lx_nonpositive_text)
        assert [
            circle.attrib["cx"] for circle in lx_nonpositive_root.findall(".//" + lx_ns + "circle")
        ] == ["60", "760"]

        lx_later_nonpositive_doc = make_param_document(
            [
                make_param_result("positive", [9.0, 10.0, 11.0], "p", 1),
                make_param_result("zero", [18.0, 20.0, 22.0], "p", 0),
            ]
        )
        write_json(lx_root / "lx_later_nonpositive.json", lx_later_nonpositive_doc)
        lx_file2_nonpositive_doc = make_param_document(
            [make_param_result("negative", [9.0, 10.0, 11.0], "p", -1)]
        )
        write_json(lx_root / "lx_file2_nonpositive.json", lx_file2_nonpositive_doc)

        lx_option_failures = [ ( ["--parametrized", "--log-x", "--log-x", "lx_a.json"], "duplicate --log-x", "error: option '--log-x' specified more than once", [], ), (['--parametrized', '--log-x=1', 'lx_a.json'], '--log-x equals', "error: unknown option '--log-x=1'", []), ( ["--log-x"], "--log-x alone", "error: option '--log-x' requires '--parametrized'", [], ), ( ["--log-x", "--histogram", "lx_a.json"], "--log-x with histogram", "error: option '--log-x' requires '--parametrized'", [], ), ( ["--log-x", "--svg", "lx-invalid-svg.svg", "lx_a.json"], "--log-x with svg", "error: option '--log-x' requires '--parametrized'", [lx_root / "lx-invalid-svg.svg"], ), ( ["--log-x", "--html", "lx-invalid-html.html", "lx_a.json"], "--log-x with html", "error: option '--log-x' requires '--parametrized'", [lx_root / "lx-invalid-html.html"], ), ( ["--log-x", "--whisker", "lx_a.json"], "--log-x with whisker", "error: option '--log-x' requires '--parametrized'", [], ), ( ["--log-x", "--progression", "lx_a.json"], "--log-x with progression", "error: option '--log-x' requires '--parametrized'", [], ), ( ["--log-x", "--comparison", "lx_a.json", "lx_b.json"], "--log-x with comparison", "error: option '--log-x' requires '--parametrized'", [], ), ]
        check_usage_cases( binary, lx_option_failures, cwd=lx_root, shape="message_targets", stderr_prefix="error:", usage="Usage: hyperfart-plot ", )

        lx_data_failures = [ ( ["--parametrized", "--log-x", "lx_later_nonpositive.json"], "log-x later result zero", "lx_later_nonpositive.json", None, ), ( [ "--parametrized", "--log-x", "--svg", str(lx_root / "lx-invalid-data-svg.svg"), "lx_later_nonpositive.json", ], "log-x later result zero svg", "lx_later_nonpositive.json", lx_root / "lx-invalid-data-svg.svg", ), ( [ "--parametrized", "--log-x", "--html", str(lx_root / "lx-invalid-data-html.html"), "lx_a.json", "lx_file2_nonpositive.json", ], "log-x second file negative html", "lx_file2_nonpositive.json", lx_root / "lx-invalid-data-html.html", ), ( [ "--parametrized", "--log-x", "--svg", str(lx_root / "lx-invalid-data-file2.svg"), "lx_a.json", "lx_file2_nonpositive.json", ], "log-x second file negative svg", "lx_file2_nonpositive.json", lx_root / "lx-invalid-data-file2.svg", ), ]
        check_runtime_cases( binary, lx_data_failures, cwd=lx_root, shape="file_target", stderr_prefix="Error:", stderr_contains=("non-positive parameter 'p'", "for --log-x"), )

        print( "ok: --log-x maps parametrized SVG and HTML x logarithmically " "with unchanged terminal, y, labels, geometry, and defaults" )
        print( "ok: --log-x validation errors exit 2 without stdout or chart " "files and non-positive parameters exit 1" )

    with tempfile.TemporaryDirectory() as log_y_temp_dir:
        ly_root = Path(log_y_temp_dir)
        ly_a_points = [("lya-one", 1.0, 1.0, 0.5), ("lya-ten", 10.0, 10.0, 5.0)]
        ly_b_points = [ ("lyb-ten", 10.0, 10.0, 5.0), ("lyb-hundred", 100.0, 100.0, 50.0), ]
        ly_a_doc = make_param_document( [ make_param_result("lya-one", [0.5, 1.0, 1.5], "p", 1), make_param_result("lya-ten", [5.0, 10.0, 15.0], "p", 10), ] )
        ly_b_doc = make_param_document( [ make_param_result("lyb-ten", [5.0, 10.0, 15.0], "p", 10), make_param_result("lyb-hundred", [50.0, 100.0, 150.0], "p", 100), ] )
        write_json(ly_root / "ly_a.json", ly_a_doc, indent=2)
        write_json(ly_root / "ly_b.json", ly_b_doc, indent=2)
        ly_files = [ {"path": "ly_a.json", "points": ly_a_points}, {"path": "ly_b.json", "points": ly_b_points}, ]

        def ly_args(*options, files=("ly_a.json", "ly_b.json")):
            return ["--parametrized", *options, *files]

        ly_default_terminal = run_ok(binary, ly_args(), cwd=ly_root)
        ly_default_text = expected_parametrized_text("p", "time_wall_clock", ly_files)
        assert ly_default_terminal.stdout.endswith(ly_default_text), ly_default_terminal.stdout
        ly_default_svg_path = ly_root / "ly-default.svg"
        run_checked( binary, ly_args("--svg", str(ly_default_svg_path)), cwd=ly_root )
        ly_default_svg_text = check_parametrized_svg_file( ly_default_svg_path, "p", "time_wall_clock", ly_files, "log-y default svg" )

        ly_terminal = run_ok(binary, ly_args("--log-y"), cwd=ly_root)
        assert ly_terminal.stdout != ly_default_terminal.stdout
        assert ly_terminal.stdout.endswith( expected_parametrized_text("p", "time_wall_clock", ly_files, log_y=True) ), ly_terminal.stdout
        assert "plot [---*--..........................]" in (ly_terminal.stdout)
        assert "plot [............----*--.............]" in (ly_terminal.stdout)
        assert "plot [.........................---*---]" in (ly_terminal.stdout)
        ly_default_lines = ly_default_terminal.stdout.splitlines()
        ly_log_lines = ly_terminal.stdout.splitlines()
        assert len(ly_default_lines) == len(ly_log_lines)
        for before, after in zip(ly_default_lines, ly_log_lines):
            if "      plot [" in before:
                assert before != after, (before, after)
                plot_chars = after.split("plot [", 1)[1][:-1]
                assert len(plot_chars) == 32, after
            else:
                assert before == after, (before, after)
        assert_same_stdout(binary, ly_args("--log-time"), ly_terminal, cwd=ly_root, runner=run_ok)
        assert_same_stdout(binary, ly_args("--log-y"), ly_terminal, cwd=ly_root)

        ly_svg = ly_root / "ly-log.svg"
        assert_same_stdout(binary, ly_args("--log-y", "--svg", str(ly_svg)), ly_terminal, cwd=ly_root, runner=run_ok)
        ly_svg_text = check_parametrized_svg_file( ly_svg, "p", "time_wall_clock", ly_files, "log-y svg", log_y=True )
        assert ly_svg_text != ly_default_svg_text
        ly_svg_time = ly_root / "ly-log-time.svg"
        assert_same_file_bytes( binary, ly_args("--log-time", "--svg", str(ly_svg_time)), ly_svg_time, ly_svg, cwd=ly_root, )
        ly_svg_repeat = ly_root / "ly-log-repeat.svg"
        assert_same_file_bytes( binary, ly_args("--log-y", "--svg", str(ly_svg_repeat)), ly_svg_repeat, ly_svg, cwd=ly_root, )

        ly_ns = "{http://www.w3.org/2000/svg}"
        ly_svg_root = ET.fromstring(ly_svg_text)
        ly_linear_root = ET.fromstring(ly_default_svg_text)
        assert ly_svg_root.attrib == ly_linear_root.attrib
        assert (ly_svg_root.find(ly_ns + "title").text) == ( ly_linear_root.find(ly_ns + "title").text )
        ly_groups = ly_svg_root.findall(ly_ns + "g")
        ly_linear_groups = ly_linear_root.findall(ly_ns + "g")
        assert len(ly_groups) == len(ly_linear_groups) == 2
        ly_expected_circles = [[('72', '238'), ('134', '198')], [('134', '438'), ('760', '398')]]
        ly_expected_ys = [[('250', '231', '238'), ('210', '191', '198')], [('450', '431', '438'), ('410', '390', '398')]]
        for panel_index, panel in enumerate(ly_groups):
            linear_panel = ly_linear_groups[panel_index]
            circles = panel.findall(ly_ns + "circle")
            linear_circles = linear_panel.findall(ly_ns + "circle")
            assert [ (circle.attrib["cx"], circle.attrib["cy"]) for circle in circles ] == ly_expected_circles[panel_index]
            assert [circle.attrib["cx"] for circle in circles] == [ circle.attrib["cx"] for circle in linear_circles ]
            assert [circle.attrib["cy"] for circle in circles] != [ circle.attrib["cy"] for circle in linear_circles ]
            lines = panel.findall(ly_ns + "line")[2:]
            linear_lines = linear_panel.findall(ly_ns + "line")[2:]
            assert [(line.attrib["x1"], line.attrib["x2"]) for line in lines] == [ (line.attrib["x1"], line.attrib["x2"]) for line in linear_lines ]
            assert [(line.attrib["y1"], line.attrib["y2"]) for line in lines] != [ (line.attrib["y1"], line.attrib["y2"]) for line in linear_lines ]
            for point_index in range(len(circles)):
                base = 3 * point_index
                low_y, high_y, mean_y = ly_expected_ys[panel_index][point_index]
                assert lines[base].attrib["y1"] == low_y
                assert lines[base].attrib["y2"] == high_y
                assert lines[base + 1].attrib["y1"] == low_y
                assert lines[base + 1].attrib["y2"] == low_y
                assert lines[base + 2].attrib["y1"] == high_y
                assert lines[base + 2].attrib["y2"] == high_y
                assert circles[point_index].attrib["cy"] == mean_y
            panel_texts = [element.text or "" for element in panel.iter(ly_ns + "text")]
            linear_texts = [element.text or "" for element in linear_panel.iter(ly_ns + "text")]
            assert panel_texts != linear_texts
            assert any("2.0809 s" in text for text in panel_texts), panel_texts
        for tag in ("g", "line", "circle", "text", "rect"):
            assert len(ly_svg_root.findall(".//" + ly_ns + tag)) == len( ly_linear_root.findall(".//" + ly_ns + tag) )

        ly_title = "hyperfart-plot parametrized: p vs time_wall_clock"
        ly_html = ly_root / "ly-log.html"
        assert_same_stdout(binary, ly_args("--log-y", "--html", str(ly_html)), ly_terminal, cwd=ly_root, runner=run_ok)
        check_html_file(ly_html, ly_svg, ly_title, "log-y html")
        ly_html_time = ly_root / "ly-log-time.html"
        assert_same_file_bytes( binary, ly_args("--log-time", "--html", str(ly_html_time)), ly_html_time, ly_html, cwd=ly_root, )
        ly_html_repeat = ly_root / "ly-log-repeat.html"
        assert_same_file_bytes( binary, ly_args("--log-y", "--html", str(ly_html_repeat)), ly_html_repeat, ly_html, cwd=ly_root, )

        ly_log_x_svg = ly_root / "ly-log-x.svg"
        run_checked( binary, ly_args("--log-x", "--svg", str(ly_log_x_svg)), cwd=ly_root )
        ly_log_x_text = check_parametrized_svg_file( ly_log_x_svg, "p", "time_wall_clock", ly_files, "log-x alone on log-y fixture", log_x=True, )
        assert ly_log_x_text != ly_default_svg_text
        assert ly_log_x_text != ly_svg_text
        ly_log_x_root = ET.fromstring(ly_log_x_text)
        ly_log_x_groups = ly_log_x_root.findall(ly_ns + "g")
        assert [ (circle.attrib["cx"], circle.attrib["cy"]) for circle in ly_log_x_groups[0].findall(ly_ns + "circle") ] == [("72", "250"), ("416", "244")]

        ly_combined_svg = ly_root / "ly-log-xy.svg"
        assert_same_stdout(binary, ly_args("--log-x", "--log-y", "--svg", str(ly_combined_svg)), ly_terminal, cwd=ly_root, runner=run_ok)
        ly_combined_text = check_parametrized_svg_file( ly_combined_svg, "p", "time_wall_clock", ly_files, "log-x log-y combined svg", log_x=True, log_y=True, )
        assert ly_combined_text != ly_log_x_text
        assert ly_combined_text != ly_svg_text
        ly_combined_time_svg = ly_root / "ly-log-x-time.svg"
        assert_same_file_bytes( binary, ly_args("--log-x", "--log-time", "--svg", str(ly_combined_time_svg)), ly_combined_time_svg, ly_combined_svg, cwd=ly_root, )
        ly_combined_root = ET.fromstring(ly_combined_text)
        ly_combined_groups = ly_combined_root.findall(ly_ns + "g")
        assert [ (circle.attrib["cx"], circle.attrib["cy"]) for circle in ly_combined_groups[0].findall(ly_ns + "circle") ] == [("72", "238"), ("416", "198")]
        assert [ (circle.attrib["cx"], circle.attrib["cy"]) for circle in ly_combined_groups[1].findall(ly_ns + "circle") ] == [("416", "438"), ("760", "398")]
        ly_combined_html = ly_root / "ly-log-xy.html"
        run_checked( binary, ly_args("--log-x", "--log-y", "--html", str(ly_combined_html)), cwd=ly_root, )
        check_html_file(ly_combined_html, ly_combined_svg, ly_title, "log-x log-y html")
        ly_nonpositive_doc = make_param_document( [ make_param_result("zero-y", [0.0], "p", 1), make_param_result("neg-y", [-5.0], "p", 2), ] )
        write_json(ly_root / "ly_nonpositive_linear.json", ly_nonpositive_doc)
        run_checked( binary, ly_args(files=("ly_nonpositive_linear.json",)), cwd=ly_root )
        ly_nonpositive_svg = ly_root / "ly-nonpositive-linear.svg"
        run_checked( binary, ly_args("--svg", str(ly_nonpositive_svg), files=("ly_nonpositive_linear.json",)), cwd=ly_root, )
        ly_nonpositive_text = check_parametrized_svg_file( ly_nonpositive_svg, "p", "time_wall_clock", [ { "path": "ly_nonpositive_linear.json", "points": [("zero-y", 1.0, 0.0, 0.0), ("neg-y", 2.0, -5.0, 0.0)], } ], "linear non-positive y svg", )
        assert ly_nonpositive_text != ly_svg_text

        ly_lower_doc = make_param_document( [make_param_result("lower-negative", [-5.0, 5.0, 15.0], "p", 1)] )
        write_json(ly_root / "ly_lower_negative.json", ly_lower_doc)
        ly_later_doc = make_param_document( [ make_param_result("positive", [0.5, 1.0, 1.5], "p", 1), make_param_result("zero-later", [0.0], "p", 2), ] )
        write_json(ly_root / "ly_later_nonpositive.json", ly_later_doc)
        ly_file2_doc = make_param_document([make_param_result("negative-file2", [-5.0], "p", 1)])
        write_json(ly_root / "ly_file2_nonpositive.json", ly_file2_doc)
        ly_nonfinite_doc = make_param_document( [make_param_result("nonfinite-upper", [1.0e308, 0.0], "p", 1)] )
        write_json(ly_root / "ly_nonfinite.json", ly_nonfinite_doc)

        ly_option_failures = []
        for flag in ("--log-y", "--log-time"):
            ly_option_failures.extend( [ ( ["--parametrized", flag, flag, "ly_a.json"], "duplicate %s" % flag, "error: option '--log-y' or '--log-time' specified more than once", [], ), ( ["--parametrized", "%s=1" % flag, "ly_a.json"], "%s equals" % flag, "error: unknown option '%s=1'" % flag, [], ), ([flag], '%s alone' % flag, "error: option '--log-y' or '--log-time' requires '--parametrized'", []), ( [flag, "--histogram", "ly_a.json"], "%s with histogram" % flag, "error: option '--log-y' or '--log-time' requires '--parametrized'", [], ), ( [flag, "--log-count", "ly_a.json"], "%s with log-count" % flag, "error: option '--log-y' or '--log-time' requires '--parametrized'", [], ), ( [flag, "--svg", "ly-invalid-svg.svg", "ly_a.json"], "%s with svg" % flag, "error: option '--log-y' or '--log-time' requires '--parametrized'", [ly_root / "ly-invalid-svg.svg"], ), ( [flag, "--html", "ly-invalid-html.html", "ly_a.json"], "%s with html" % flag, "error: option '--log-y' or '--log-time' requires '--parametrized'", [ly_root / "ly-invalid-html.html"], ), ( [flag, "--whisker", "ly_a.json"], "%s with whisker" % flag, "error: option '--log-y' or '--log-time' requires '--parametrized'", [], ), ( [flag, "--progression", "ly_a.json"], "%s with progression" % flag, "error: option '--log-y' or '--log-time' requires '--parametrized'", [], ), ( [flag, "--comparison", "ly_a.json", "ly_b.json"], "%s with comparison" % flag, "error: option '--log-y' or '--log-time' requires '--parametrized'", [], ), ] )
        ly_option_failures.extend( [ ( ["--parametrized", "--log-y", "--log-time", "ly_a.json"], "mixed --log-y --log-time", "error: option '--log-y' or '--log-time' specified more than once", [], ), ( ["--parametrized", "--log-time", "--log-y", "ly_a.json"], "mixed --log-time --log-y", "error: option '--log-y' or '--log-time' specified more than once", [], ), ] )
        check_usage_cases( binary, ly_option_failures, cwd=ly_root, shape="message_targets", stderr_prefix="error:", usage="Usage: hyperfart-plot ", )

        ly_data_failures = []
        for flag in ("--log-y", "--log-time"):
            ly_data_failures.extend( [ ( ["--parametrized", flag, "ly_lower_negative.json"], "%s negative lower bound" % flag, "ly_lower_negative.json", 1, None, ), ( ["--parametrized", flag, "ly_later_nonpositive.json"], "%s later zero bound" % flag, "ly_later_nonpositive.json", 2, None, ), (['--parametrized', flag, 'ly_nonfinite.json'], '%s non-finite bound' % flag, 'ly_nonfinite.json', 1, None), ( [ "--parametrized", flag, "--svg", str(ly_root / "ly-invalid-data-svg.svg"), "ly_later_nonpositive.json", ], "%s later zero bound svg" % flag, "ly_later_nonpositive.json", 2, ly_root / "ly-invalid-data-svg.svg", ), ( [ "--parametrized", flag, "--html", str(ly_root / "ly-invalid-data-html.html"), "ly_a.json", "ly_file2_nonpositive.json", ], "%s second file negative html" % flag, "ly_file2_nonpositive.json", 1, ly_root / "ly-invalid-data-html.html", ), ( [ "--parametrized", flag, "--svg", str(ly_root / "ly-invalid-data-file2.svg"), "ly_a.json", "ly_file2_nonpositive.json", ], "%s second file negative svg" % flag, "ly_file2_nonpositive.json", 1, ly_root / "ly-invalid-data-file2.svg", ), ] )
        check_runtime_cases( binary, ly_data_failures, cwd=ly_root, shape="result_bounds_target", stderr_prefix="Error:", stderr_contains=("parameter 'p'", "metric 'time_wall_clock'", "for --log-y/--log-time"), )

        print( "ok: --log-y and --log-time map parametrized terminal, SVG, and " "HTML y logarithmically with unchanged x, labels, geometry, " "and defaults" )
        print("ok: --log-x and --log-y/--log-time combine independently")
        print(
            "ok: --log-y/--log-time validation errors exit 2 without stdout "
            "or chart files and non-positive or non-finite y bounds exit 1"
        )

    with tempfile.TemporaryDirectory() as reference_temp_dir:
        ref_root = Path(reference_temp_dir)
        ref_table = {
            "time_wall_clock": ("Wall-clock time [s]", [1.0, 2.0]),
            "time_cpu": ("Total CPU time [s]", [0.1, 0.3]),
            "time_user": ("User CPU time [s]", [0.05, 0.15]),
            "time_system": ("System CPU time [s]", [0.01, 0.03]),
            "memory_peak_resident": (
                "Peak resident memory [MiB]",
                [1048576.0, 2097152.0],
            ),
            "cpu_cycles": ("CPU cycles", [100.0, 200.0]),
            "instructions": ("Completed CPU instructions", [1000.0, 3000.0]),
            "cache_references": ("Cache references", [10.0, 30.0]),
            "cache_misses": ("Cache misses", [1.0, 3.0]),
            "branch_misses": ("Mispredicted branches", [2.0, 6.0]),
        }
        ref_units = {
            metric_name: (
                "second"
                if metric_name.startswith("time_")
                else "byte"
                if metric_name == "memory_peak_resident"
                else None
            )
            for metric_name in ref_table
        }
        ref_measurements = [
            {
                **{
                    metric_name: {
                        "value": raw_values[sample_index],
                        **({"unit": ref_units[metric_name]} if ref_units[metric_name] else {}),
                    }
                    for metric_name, (_, raw_values) in ref_table.items()
                },
                "unknown_metric": {"value": 99.0},
                "exit_code": 0,
            }
            for sample_index in range(2)
        ]
        ref_all_doc = make_document(
            [{"command": "ref-cmd", "measurements": ref_measurements}],
            metric="time_wall_clock",
        )
        ref_all_path = ref_root / "reference-all.json"
        write_json(ref_all_path, ref_all_doc)

        def ref_args(*options, files=(ref_all_path,)):
            return ["--reference-metrics", *options, *(str(path) for path in files)]

        for metric_name, (expected_axis, raw_values) in ref_table.items():
            scale = 1048576.0 if metric_name == "memory_peak_resident" else 1.0
            scaled_values = [value / scale for value in raw_values]
            ref_summary, ref_sections = run_sections(binary, ref_args("--metric", metric_name), 1, label=metric_name, ok=True)
            check_section(
                ref_sections[0],
                str(ref_all_path),
                "hyperfine 2.0.0",
                expected_axis,
                ["ref-cmd"],
                {"ref-cmd": scaled_values},
                "reference summary %s" % metric_name,
            )
            ref_svg_path = ref_root / ("reference-" + metric_name + ".svg")
            assert_same_stdout(
                binary,
                ref_args("--metric", metric_name, "--svg", str(ref_svg_path)),
                ref_summary,
                label=metric_name,
                runner=run_ok,
            )
            ref_svg_text = check_svg(
                ref_svg_path,
                expected_axis,
                ["ref-cmd"],
                {"ref-cmd": scaled_values},
                10,
                "reference svg %s" % metric_name,
            )
            assert (
                "<title>hyperfart-plot histogram: %s</title>" % expected_axis
            ) in ref_svg_text, metric_name
            assert "Metric: %s" % expected_axis in ref_svg_text, metric_name
            ref_html_path = ref_root / ("reference-" + metric_name + ".html")
            assert_same_stdout(
                binary,
                ref_args("--metric", metric_name, "--html", str(ref_html_path)),
                ref_summary,
                label=metric_name,
                runner=run_ok,
            )
            check_html_file(
                ref_html_path,
                ref_svg_path,
                "hyperfart-plot histogram: %s" % expected_axis,
                "reference html %s" % metric_name,
            )

        for unit, milliseconds, expected_metric in (
            ("second", False, "Wall-clock time [s]"),
            ("millisecond", True, "Wall-clock time [ms]"),
        ):
            ref_time_run = run_ok(
                binary, ref_args("--metric", "time_wall_clock", "--time-unit", unit)
            )
            ref_time_sections = parse_output(ref_time_run.stdout)
            assert ref_time_sections[0]["metric"] == expected_metric
            check_time_unit_command(
                ref_time_sections[0]["commands"][0],
                [1.0, 2.0],
                milliseconds,
                "reference time unit %s" % unit,
            )
        ref_time_plain_svg = ref_root / "reference-time-plain.svg"
        ref_time_ms_svg = ref_root / "reference-time-ms.svg"
        run_checked(
            binary,
            ref_args("--metric", "time_wall_clock", "--svg", str(ref_time_plain_svg)),
        )
        ref_time_ms_svg_run = assert_same_file_bytes(
            binary,
            ref_args(
                "--metric",
                "time_wall_clock",
                "--time-unit",
                "millisecond",
                "--svg",
                str(ref_time_ms_svg),
            ),
            ref_time_ms_svg,
            ref_time_plain_svg,
        )
        ref_time_ms_svg_sections = parse_output(ref_time_ms_svg_run.stdout)
        assert ref_time_ms_svg_sections[0]["metric"] == "Wall-clock time [ms]"
        ref_time_ms_svg_text = ref_time_ms_svg.read_text(encoding="utf-8")
        assert "Metric: Wall-clock time [s]" in ref_time_ms_svg_text
        assert "<title>hyperfart-plot histogram: Wall-clock time [s]</title>" in (
            ref_time_ms_svg_text
        )

        ref_raw_memory = run_checked(
            binary, ["--metric", "memory_peak_resident", str(ref_all_path)]
        )
        ref_raw_sections = parse_output(ref_raw_memory.stdout)
        check_section(
            ref_raw_sections[0],
            str(ref_all_path),
            "hyperfine 2.0.0",
            "memory_peak_resident",
            ["ref-cmd"],
            {"ref-cmd": [1048576.0, 2097152.0]},
            "default raw memory metric",
        )

        ref_mem_commands = ["mem-a", "mem-b"]
        ref_mem_mib = {"mem-a": [1.0, 2.0, 3.0, 4.0, 100.0], "mem-b": [4.0, 8.0]}
        ref_mem_bytes = {
            command: [value * 1048576.0 for value in values]
            for command, values in ref_mem_mib.items()
        }
        ref_mem_doc = make_document(
            [
                time_result(
                    command,
                    ref_mem_bytes[command],
                    metric="memory_peak_resident",
                    unit="byte",
                )
                for command in ref_mem_commands
            ],
            metric="memory_peak_resident",
        )
        ref_mem_path = ref_root / "reference-memory.json"
        write_json(ref_mem_path, ref_mem_doc)

        def ref_mem_args(*options):
            return ref_args(*options, files=(ref_mem_path,))

        ref_mem_summary, ref_mem_sections = run_sections(binary, ["--reference-metrics", str(ref_mem_path)], 1, ok=True)
        check_section(
            ref_mem_sections[0],
            str(ref_mem_path),
            "hyperfine 2.0.0",
            "Peak resident memory [MiB]",
            ref_mem_commands,
            ref_mem_mib,
            "reference memory summary",
            check_welch=False,
        )
        ref_mem_default = run_ok(binary, [str(ref_mem_path)])
        ref_mem_default_sections = parse_output(ref_mem_default.stdout)
        assert ref_mem_default_sections[0]["metric"] == "memory_peak_resident"
        for field_key in WELCH_FIELD_ORDER:
            assert_close(
                parse_real(ref_mem_sections[0]["commands"][1]["fields"], field_key),
                parse_real(ref_mem_default_sections[0]["commands"][1]["fields"], field_key),
                "reference memory scale invariant %s" % field_key,
            )
        assert_same_stdout(
            binary, ref_args(files=(ref_mem_path,)), ref_mem_summary
        )

        ref_hist_run = run_checked(
            binary, ref_mem_args("--histogram", "--bins", "4", "--min", "2", "--max", "6")
        )
        ref_hist_sections = parse_output(ref_hist_run.stdout)
        assert ref_hist_sections[0]["metric"] == ("Peak resident memory [MiB]")
        check_histogram_commands(
            ref_hist_sections[0]["commands"], ref_mem_commands, ref_mem_mib, 4,
            "reference memory histogram", lower=2.0, upper=6.0,
        )
        assert (
            ref_hist_sections[0]["commands"][0]["histogram"]["rows"][0]["range"]
            == "[2.000000E+000, 3.000000E+000)"
        )
        assert (
            ref_hist_sections[0]["commands"][0]["histogram"]["rows"][-1]["range"]
            == "[5.000000E+000, 6.000000E+000]"
        )
        run_checked(binary, ref_mem_args("--histogram", "--max", "6"))
        expect_usage_error(
            binary,
            ["--histogram", "--max", "6", str(ref_mem_path)],
            "bounds without reference metrics",
            stderr_prefix="error:",
            usage=None,
        )

        _, ref_prog_sections = run_sections(binary, ref_mem_args("--progression"), 1)
        check_progression_commands(
            ref_prog_sections[0]["commands"], ref_mem_commands, ref_mem_mib,
            "reference memory progression", width="default",
        )

        _, ref_whisk_sections = run_sections(binary, ref_mem_args("--whisker"), 1)
        check_whisker_commands(
            ref_whisk_sections[0]["commands"], ref_mem_commands, ref_mem_mib,
            "reference memory whisker",
        )
        ref_whisk_sorted = run_checked(
            binary, ref_mem_args("--whisker", "--sort-by", "median")
        )
        ref_whisk_sorted_sections = parse_output(ref_whisk_sorted.stdout)
        check_whisker(
            ref_whisk_sorted_sections[0]["commands"][0],
            ref_mem_mib["mem-a"],
            "reference memory sorted whisker first",
        )

        _, ref_pct_sections = run_sections(binary, ref_mem_args("--percentiles"), 1)
        check_percentiles_commands(
            ref_pct_sections[0]["commands"], ref_mem_commands, ref_mem_mib,
            "reference memory percentiles", suffix=" MiB",
        )

        _, ref_log_count_sections = run_sections(
            binary, ref_mem_args("--histogram", "--log-count"), 1
        )
        check_log_histogram_commands(
            ref_log_count_sections[0]["commands"], ref_mem_commands, ref_mem_mib, 10,
            "reference memory log histogram",
        )

        ref_labels_run = run_checked(
            binary, ref_mem_args("--histogram", "--labels", "A,B")
        )
        ref_labels_sections = parse_output(ref_labels_run.stdout)
        assert ref_labels_sections[0]["commands"][0]["histogram"]["label"] == "A"
        assert ref_labels_sections[0]["commands"][1]["histogram"]["label"] == "B"

        def ref_title_args(flag, path):
            return ref_mem_args(
                "--histogram", "--log-count", flag, str(path), "--title", "custom <title>"
            )

        ref_title_svg = ref_root / "reference-title.svg"
        ref_title_html = ref_root / "reference-title.html"
        run_checked(binary, ref_title_args("--svg", ref_title_svg))
        ref_title_svg_text = ref_title_svg.read_text(encoding="utf-8")
        assert "<title>custom &lt;title&gt;</title>" in ref_title_svg_text
        assert "Metric: Peak resident memory [MiB]" in ref_title_svg_text
        run_checked(binary, ref_title_args("--html", ref_title_html))
        check_html_file(
            ref_title_html,
            ref_title_svg,
            "custom &lt;title&gt;",
            "reference custom title html",
        )

        ref_comp_commands = ["comp-a", "comp-b"]
        ref_comp_mib = {
            "comp-a": [[2.0, 4.0], [10.0, 14.0]],
            "comp-b": [[6.0, 8.0], [16.0, 20.0]],
        }
        ref_comp_paths = []
        for file_index in range(2):
            ref_comp_doc = make_document(
                [
                    time_result(
                        command,
                        [value * 1048576.0 for value in ref_comp_mib[command][file_index]],
                        metric="memory_peak_resident",
                        unit="byte",
                    )
                    for command in ref_comp_commands
                ],
                metric="memory_peak_resident",
            )
            ref_comp_path = ref_root / ("reference-comp-%d.json" % file_index)
            write_json(ref_comp_path, ref_comp_doc)
            ref_comp_paths.append(ref_comp_path)
        ref_comp_means = [
            [
                sum(ref_comp_mib[command][file_index]) / len(ref_comp_mib[command][file_index])
                for file_index in range(2)
            ]
            for command in ref_comp_commands
        ]

        def ref_comp_args(*options):
            return ref_args(
                "--comparison", "--benchmark-names", "A,B", *options, files=ref_comp_paths
            )

        ref_comp_run = run_checked(binary, ref_comp_args())
        _, _, ref_comp_section = split_comparison_output(ref_comp_run.stdout)
        check_comparison_section(
            ref_comp_section,
            "Peak resident memory [MiB]",
            ref_comp_commands,
            ["A", "B"],
            ref_comp_means,
            "reference memory comparison",
        )
        ref_comp_svg = ref_root / "reference-comparison.svg"
        run_checked(binary, ref_comp_args("--svg", str(ref_comp_svg)))
        check_comparison_svg_file(
            ref_comp_svg,
            "Peak resident memory [MiB]",
            ref_comp_commands,
            ["A", "B"],
            ref_comp_means,
            "reference memory comparison svg",
        )
        ref_comp_html = ref_root / "reference-comparison.html"
        run_checked(binary, ref_comp_args("--html", str(ref_comp_html)))
        check_html_file(
            ref_comp_html,
            ref_comp_svg,
            "hyperfart-plot comparison: Peak resident memory [MiB]",
            "reference memory comparison html",
        )
        ref_comp_repeat_path = ref_root / "reference-comparison-repeat.svg"
        assert_same_file_bytes(
            binary,
            ref_comp_args("--svg", str(ref_comp_repeat_path)),
            ref_comp_repeat_path,
            ref_comp_svg,
        )

        ref_param_specs = [
            ("A", [("p-one", 1.0, [2.0, 4.0]), ("p-two", 2.0, [6.0, 8.0])]),
            ("B", [("p-one", 3.0, [10.0, 14.0]), ("p-two", 4.0, [16.0, 20.0])]),
        ]
        ref_param_paths = []
        ref_param_files_info = []
        for file_index, (file_title, points) in enumerate(ref_param_specs):
            ref_param_results = []
            ref_param_point_info = []
            for command, parameter, mib_values in points:
                ref_param_results.append(
                    time_result(
                        command,
                        [value * 1048576.0 for value in mib_values],
                        parameters={"p": {"value": parameter}},
                        metric="memory_peak_resident",
                        unit="byte",
                    )
                )
                mean = sum(mib_values) / len(mib_values)
                variance = sum((value - mean) ** 2 for value in mib_values) / (len(mib_values) - 1)
                ref_param_point_info.append((command, parameter, mean, math.sqrt(variance)))
            ref_param_doc = make_document(
                ref_param_results, metric="memory_peak_resident"
            )
            ref_param_path = ref_root / ("reference-param-%d.json" % file_index)
            write_json(ref_param_path, ref_param_doc)
            ref_param_paths.append(ref_param_path)
            ref_param_files_info.append({"path": file_title, "points": ref_param_point_info})
        def ref_param_args(*options):
            return ref_args(
                "--parametrized", "--titles", "A,B", *options, files=ref_param_paths
            )

        ref_param_run = run_checked(binary, ref_param_args("--log-x", "--log-y"))
        _, ref_param_text = split_parametrized_output(ref_param_run.stdout)
        assert ref_param_text == expected_parametrized_text(
            "p", "Peak resident memory [MiB]", ref_param_files_info, log_y=True
        )
        ref_param_svg = ref_root / "reference-parametrized.svg"
        run_checked(
            binary, ref_param_args("--log-x", "--log-y", "--svg", str(ref_param_svg))
        )
        check_parametrized_svg_file(
            ref_param_svg,
            "p",
            "Peak resident memory [MiB]",
            ref_param_files_info,
            "reference memory parametrized svg",
            log_x=True,
            log_y=True,
        )
        ref_param_html = ref_root / "reference-parametrized.html"
        run_checked(
            binary, ref_param_args("--log-x", "--log-y", "--html", str(ref_param_html))
        )
        check_html_file(
            ref_param_html,
            ref_param_svg,
            "hyperfart-plot parametrized: p vs Peak resident memory [MiB]",
            "reference memory parametrized html",
        )
        ref_param_log_time = assert_same_stdout(
            binary, ref_param_args("--log-x", "--log-time"), ref_param_run
        )
        _, ref_param_log_time_text = split_parametrized_output(ref_param_log_time.stdout)
        assert ref_param_log_time_text == ref_param_text

        ref_zero_param_doc = make_document(
            [
                time_result(
                    "zero",
                    [0.0, 0.0],
                    parameters={"p": {"value": 1.0}},
                    metric="memory_peak_resident",
                    unit="byte",
                )
            ],
            metric="memory_peak_resident",
        )
        ref_zero_param_path = ref_root / "reference-param-zero.json"
        write_json(ref_zero_param_path, ref_zero_param_doc)
        expect_runtime_error(
            binary,
            plot_args("--reference-metrics", "--parametrized", "--log-y", ref_zero_param_path),
            "reference zero log-y bounds",
            stderr_prefix="Error:",
            stderr_contains="metric 'memory_peak_resident'",
            stderr_excludes="[MiB]",
        )

        ref_unknown_metric = "metric&<m>"
        ref_unknown_doc = time_document([("cmd", [1.0, 2.0])], metric=ref_unknown_metric, unit=None)
        ref_unknown_path = ref_root / "reference-unknown.json"
        write_json(ref_unknown_path, ref_unknown_doc)
        ref_unknown_with_time_doc = make_document(
            [
                {
                    "command": "cmd",
                    "measurements": [
                        {
                            ref_unknown_metric: {"value": value},
                            "time_wall_clock": {"value": value * 2.0, "unit": "second"},
                        }
                        for value in (1.0, 2.0)
                    ],
                }
            ],
            metric=ref_unknown_metric,
        )
        ref_unknown_with_time_path = ref_root / "reference-unknown-time.json"
        write_json(ref_unknown_with_time_path, ref_unknown_with_time_doc)

        ref_raw_custom = run_checked(binary, [str(ref_unknown_path)])
        ref_raw_custom_sections = parse_output(ref_raw_custom.stdout)
        check_section(
            ref_raw_custom_sections[0],
            str(ref_unknown_path),
            "hyperfine 2.0.0",
            ref_unknown_metric,
            ["cmd"],
            {"cmd": [1.0, 2.0]},
            "default custom metric unchanged",
        )
        ref_raw_custom_svg = ref_root / "reference-unknown.svg"
        run_checked( binary, ["--svg", str(ref_raw_custom_svg), str(ref_unknown_path)] )
        check_svg(
            ref_raw_custom_svg,
            ref_unknown_metric,
            ["cmd"],
            {"cmd": [1.0, 2.0]},
            10,
            "default custom metric svg unchanged",
        )

        ref_unknown_explicit_svg = ref_root / "reference-unknown-explicit.svg"
        expect_usage_error(
            binary,
            plot_args(
                "--reference-metrics", "--metric", "unknown", "--svg",
                ref_unknown_explicit_svg, ref_root / "missing-input.json",
            ),
            "reference unknown explicit metric",
            stderr_prefix="error:",
            stderr_contains="unknown metric 'unknown'",
            stderr_excludes="could not open file",
            usage="Usage:",
            target=ref_unknown_explicit_svg,
        )

        expect_usage_error(
            binary,
            plot_args("--reference-metrics", "--metric", "TIME_WALL_CLOCK", ref_all_path),
            "reference metric case sensitive",
            stderr_prefix="error:",
            stderr_contains="unknown metric 'TIME_WALL_CLOCK'",
            usage=None,
        )

        ref_unknown_primary_svg = ref_root / "reference-unknown-primary.svg"
        expect_usage_error(
            binary,
            plot_args("--reference-metrics", "--svg", ref_unknown_primary_svg, ref_unknown_path),
            "reference unknown primary metric",
            stderr_prefix="error:",
            stderr_contains="unknown metric 'metric&<m>'",
            usage="Usage:",
            target=ref_unknown_primary_svg,
        )

        ref_explicit_known = run_checked(
            binary,
            plot_args(
                "--reference-metrics", "--metric", "time_wall_clock", ref_unknown_with_time_path
            )
        )
        ref_explicit_known_sections = parse_output(ref_explicit_known.stdout)
        assert ref_explicit_known_sections[0]["metric"] == "Wall-clock time [s]"

        expect_runtime_error(
            binary,
            plot_args(
                "--reference-metrics", "--metric", "memory_peak_resident",
                ref_unknown_with_time_path,
            ),
            "reference missing selected metric",
            stderr_prefix="Error:",
            stderr_contains="missing metric 'memory_peak_resident'",
        )

        ref_schema_missing_doc = make_document([time_result("cmd", [1.0], unit=None)])
        ref_schema_missing_doc.pop("primary_metric")
        ref_schema_missing_path = ref_root / "reference-schema-missing.json"
        write_json(ref_schema_missing_path, ref_schema_missing_doc)
        expect_runtime_error(
            binary,
            plot_args("--reference-metrics", ref_schema_missing_path),
            "reference missing primary_metric",
            stderr_prefix="Error:",
            stderr_contains="missing required field 'primary_metric'",
        )

        ref_mix_time_doc = time_document([("mix-cmd", [1.0, 2.0])])
        ref_mix_mem_doc = time_document(
            [("mix-cmd", [3.0 * 1048576.0, 5.0 * 1048576.0])],
            metric="memory_peak_resident",
            unit="byte",
        )
        ref_mix_time_path = ref_root / "reference-mix-time.json"
        ref_mix_mem_path = ref_root / "reference-mix-mem.json"
        write_json(ref_mix_time_path, ref_mix_time_doc)
        write_json(ref_mix_mem_path, ref_mix_mem_doc)
        _, ref_mix_sections = run_sections(binary, ["--reference-metrics", str(ref_mix_time_path), str(ref_mix_mem_path)], 2)
        for section, path, metric, values, label in (
            (
                ref_mix_sections[0],
                ref_mix_time_path,
                "Wall-clock time [s]",
                [1.0, 2.0],
                "reference mixed time summary",
            ),
            (
                ref_mix_sections[1],
                ref_mix_mem_path,
                "Peak resident memory [MiB]",
                [3.0, 5.0],
                "reference mixed memory summary",
            ),
        ):
            check_section(
                section, str(path), "hyperfine 2.0.0", metric, ["mix-cmd"],
                {"mix-cmd": values}, label,
            )
        expect_runtime_error(
            binary,
            plot_args("--reference-metrics", "--comparison", ref_mix_time_path, ref_mix_mem_path),
            "reference mixed comparison metrics",
            stderr_prefix="Error:",
            stderr_contains=(
                "input files select different metrics: 'time_wall_clock' and ",
                "'memory_peak_resident'",
            ),
        )

        ref_param_time_doc = make_document(
            [time_result("x", [1.0, 2.0], parameters={"p": {"value": 1.0}})]
        )
        ref_param_mem_doc = make_document(
            [
                time_result(
                    "x",
                    [1.0 * 1048576.0, 2.0 * 1048576.0],
                    parameters={"p": {"value": 1.0}},
                    metric="memory_peak_resident",
                    unit="byte",
                )
            ],
            metric="memory_peak_resident",
        )
        ref_param_time_path = ref_root / "reference-param-time.json"
        ref_param_mem_path = ref_root / "reference-param-mem.json"
        write_json(ref_param_time_path, ref_param_time_doc)
        write_json(ref_param_mem_path, ref_param_mem_doc)
        expect_runtime_error(
            binary,
            plot_args(
                "--reference-metrics", "--parametrized", ref_param_time_path, ref_param_mem_path
            ),
            "reference mixed parametrized metrics",
            stderr_prefix="Error:",
            stderr_contains=(
                "input files select different metrics: 'time_wall_clock' and ",
                "'memory_peak_resident'",
            ),
        )

        expect_usage_error(
            binary,
            plot_args("--reference-metrics", "--reference-metrics", ref_all_path),
            "reference metrics duplicate",
            stderr_prefix="error:",
            stderr_contains="option '--reference-metrics' specified more than once",
            usage="Usage:",
        )
        ref_equals_target = ref_root / "reference-equals.svg"
        expect_usage_error(
            binary,
            plot_args("--reference-metrics=1", "--svg", ref_equals_target, ref_all_path),
            "reference metrics equals",
            stderr_prefix="error:",
            stderr_contains="unknown option '--reference-metrics=1'",
            usage="Usage:",
            target=ref_equals_target,
        )

        print(
            "ok: --reference-metrics tables, labels, MiB scaling, restrictions, "
            "and option interactions"
        )
        print(
            "ok: default raw metric labels, base units, and custom metric names "
            "remain unchanged without --reference-metrics"
        )

        summary_root = ref_root / "summary-json"
        summary_root.mkdir()
        summary_hyperfine_path = summary_root / "hyperfine.json"
        summary_hyperfart_path = summary_root / "hyperfart.json"
        write_json(summary_hyperfine_path, hyperfine_doc, indent=2)
        write_json(summary_hyperfart_path, hyperfart_doc, indent=2)

        def summary_args(*options):
            return [str(option) if isinstance(option, Path) else option for option in options]

        def run_summary(*options, ok=False):
            return (run_ok if ok else run_checked)(binary, summary_args(*options))

        def run_summary_file(path, *options, files=(summary_hyperfine_path,), ok=False):
            return (run_ok if ok else run_checked)(
                binary, summary_args(*options, "--summary-json", path, *files)
            )

        def run_summary_checked(path, base, *options, files=(summary_hyperfine_path,)):
            run = run_summary_file(path, *options, files=files)
            assert run.stdout == base.stdout
            return load_summary_json(path)

        hyperfine_specs = [
            (hyperfine_display[index], hyperfine_values["time_wall_clock"][command])
            for index, command in enumerate(hyperfine_commands)
        ]
        hyperfart_specs = [
            (command, hyperfart_values["memory_peak_resident"][command])
            for command in hyperfart_commands
        ]
        base_hyperfine = run_summary(summary_hyperfine_path)
        summary_file = summary_root / "hyperfine-file.json"
        summary_equals = summary_root / "hyperfine-equals.json"
        summary_repeat = summary_root / "hyperfine-repeat.json"
        run_file = run_summary_file(summary_file, ok=True)
        assert run_file.stdout == base_hyperfine.stdout
        assert_same_stdout(
            binary,
            summary_args("--summary-json=" + str(summary_equals), summary_hyperfine_path),
            base_hyperfine,
        )
        raw_file, doc_file = load_summary_json(summary_file)
        raw_equals, doc_equals = load_summary_json(summary_equals)
        assert raw_file == raw_equals
        run_checked(
            binary,
            summary_args("--summary-json=" + str(summary_repeat), summary_hyperfine_path),
        )
        raw_repeat, _ = load_summary_json(summary_repeat)
        assert raw_file == raw_repeat
        assert list(doc_file.keys()) == SUMMARY_TOP_KEYS
        assert doc_file["schema"] == "hyperfart-plot-summary/v1"
        assert doc_file["tool"] == "hyperfart-plot"
        assert doc_file["tool_version"] == "0.1.0"
        assert len(doc_file["files"]) == 1
        check_summary_file(
            doc_file["files"][0],
            str(summary_hyperfine_path),
            "hyperfine",
            "2.0.0",
            "time_wall_clock",
            "time_wall_clock",
            hyperfine_specs,
            "hyperfine summary",
        )
        assert b"NaN" not in raw_file and b"Infinity" not in raw_file
        assert b'"mean": 2.0000000000000000E+000' in raw_file

        base_hyperfart = run_summary(summary_hyperfart_path)
        summary_hyperfart = summary_root / "hyperfart-summary.json"
        _, doc_hyperfart = run_summary_checked(
            summary_hyperfart, base_hyperfart, files=(summary_hyperfart_path,)
        )
        assert list(doc_hyperfart.keys()) == SUMMARY_TOP_KEYS
        check_summary_file(
            doc_hyperfart["files"][0], str(summary_hyperfart_path), "hyperfart", "0.1.0",
            "memory_peak_resident", "memory_peak_resident", hyperfart_specs, "hyperfart summary",
        )

        base_multi = run_summary(summary_hyperfine_path, summary_hyperfart_path)
        summary_multi = summary_root / "multi.json"
        _, doc_multi = run_summary_checked(
            summary_multi, base_multi,
            files=(summary_hyperfine_path, summary_hyperfart_path),
        )
        assert list(doc_multi.keys()) == SUMMARY_TOP_KEYS
        assert [item["path"] for item in doc_multi["files"]] == [
            str(summary_hyperfine_path),
            str(summary_hyperfart_path),
        ]
        check_summary_file(
            doc_multi["files"][0], str(summary_hyperfine_path), "hyperfine", "2.0.0",
            "time_wall_clock", "time_wall_clock", hyperfine_specs, "multi hyperfine",
        )
        check_summary_file(
            doc_multi["files"][1], str(summary_hyperfart_path), "hyperfart", "0.1.0",
            "memory_peak_resident", "memory_peak_resident", hyperfart_specs, "multi hyperfart",
        )

        metric_summary = summary_root / "metric-space.json"
        metric_equals = summary_root / "metric-equals.json"
        run_checked(
            binary,
            summary_args(
                "--metric", "memory_peak_resident", "--summary-json", metric_summary,
                summary_hyperfine_path,
            ),
        )
        run_checked(
            binary,
            summary_args(
                "--metric=memory_peak_resident",
                "--summary-json=" + str(metric_equals),
                summary_hyperfine_path,
            ),
        )
        raw_metric, doc_metric = load_summary_json(metric_summary)
        raw_metric_equals, _ = load_summary_json(metric_equals)
        assert raw_metric == raw_metric_equals
        metric_specs = [
            (hyperfine_display[index], hyperfine_values["memory_peak_resident"][command])
            for index, command in enumerate(hyperfine_commands)
        ]
        check_summary_file(
            doc_metric["files"][0], str(summary_hyperfine_path), "hyperfine", "2.0.0",
            "memory_peak_resident", "memory_peak_resident", metric_specs, "explicit metric summary",
        )

        ref_memory_summary = summary_root / "ref-memory.json"
        run_summary_file(
            ref_memory_summary, "--reference-metrics", "--metric", "memory_peak_resident"
        )
        _, doc_ref_memory = load_summary_json(ref_memory_summary)
        ref_memory_specs = [
            (name, [value / 1048576.0 for value in values]) for name, values in metric_specs
        ]
        check_summary_file(
            doc_ref_memory["files"][0], str(summary_hyperfine_path), "hyperfine", "2.0.0",
            "memory_peak_resident", "Peak resident memory [MiB]", ref_memory_specs,
            "reference memory summary",
        )
        ref_time_summary = summary_root / "ref-time.json"
        run_summary_file(
            ref_time_summary, "--reference-metrics", "--metric", "time_wall_clock"
        )
        _, doc_ref_time = load_summary_json(ref_time_summary)
        check_summary_file(
            doc_ref_time["files"][0], str(summary_hyperfine_path), "hyperfine", "2.0.0",
            "time_wall_clock", "Wall-clock time [s]", hyperfine_specs, "reference time summary",
        )

        time_plain = summary_root / "time-plain.json"
        time_second = summary_root / "time-second.json"
        time_ms = summary_root / "time-ms.json"
        for target, extra in (
            (time_plain, []),
            (time_second, ["--time-unit", "second"]),
            (time_ms, ["--time-unit", "millisecond"]),
        ):
            run_summary_file(target, *extra)
        raw_time_plain, _ = load_summary_json(time_plain)
        assert raw_time_plain == load_summary_json(time_second)[0]
        assert raw_time_plain == load_summary_json(time_ms)[0]
        ref_time_ms = summary_root / "ref-time-ms.json"
        run_summary_file(
            ref_time_ms, "--reference-metrics", "--time-unit", "millisecond",
            "--metric", "time_wall_clock",
        )
        _, doc_ref_time_ms = load_summary_json(ref_time_ms)
        assert load_summary_json(ref_time_ms)[0] == load_summary_json(ref_time_summary)[0]
        assert doc_ref_time_ms["files"][0]["metric_label"] == "Wall-clock time [s]"

        pct_off = summary_root / "pct-off.json"
        pct_on = summary_root / "pct-on.json"
        for target, extra in ((pct_off, []), (pct_on, ["--percentiles"])):
            run_summary_file(target, *extra)
        assert load_summary_json(pct_off)[0] == load_summary_json(pct_on)[0]

        summary_compare_doc = json.loads(json.dumps(hyperfine_doc))
        compare_values = {
            command: [value + 1.0 for value in values]
            for command, values in hyperfine_values["time_wall_clock"].items()
        }
        for result in summary_compare_doc["results"]:
            for measurement in result["measurements"]:
                measurement["time_wall_clock"]["value"] += 1.0
        summary_compare_path = summary_root / "compare.json"
        write_json(summary_compare_path, summary_compare_doc, indent=2)
        comparison_summary = summary_root / "comparison.json"
        comp_args = summary_args(
            "--comparison", "--benchmark-names", "baseline,candidate",
            summary_hyperfine_path, summary_compare_path,
        )
        base_comparison = run_checked(binary, comp_args)
        assert_same_stdout(binary, [*comp_args[:3], "--summary-json", str(comparison_summary), *comp_args[3:]], base_comparison)
        _, doc_comparison = load_summary_json(comparison_summary)
        assert list(doc_comparison.keys()) == SUMMARY_TOP_KEYS + ["comparison"]
        comparison = doc_comparison["comparison"]
        assert list(comparison.keys()) == ["metric", "metric_label", "commands", "files"]
        assert comparison["metric"] == "time_wall_clock"
        assert comparison["metric_label"] == "time_wall_clock"
        assert comparison["commands"] == hyperfine_display
        assert len(comparison["files"]) == 2
        expected_means = [
            [
                expected_summary(hyperfine_values["time_wall_clock"][cmd])["mean"]
                for cmd in hyperfine_commands
            ],
            [expected_summary(compare_values[cmd])["mean"] for cmd in hyperfine_commands],
        ]
        for file_index, (expected_path, expected_label) in enumerate(
            (
                (str(summary_hyperfine_path), "baseline"),
                (str(summary_compare_path), "candidate"),
            )
        ):
            item = comparison["files"][file_index]
            assert list(item.keys()) == ["path", "label", "means"]
            assert item["path"] == expected_path
            assert item["label"] == expected_label
            assert len(item["means"]) == len(hyperfine_commands)
            for command_index, expected_mean in enumerate(expected_means[file_index]):
                assert_close(
                    item["means"][command_index], expected_mean,
                    "comparison mean %d %d" % (file_index, command_index),
                )
        comparison_default = summary_root / "comparison-default.json"
        run_summary_file(
            comparison_default, "--comparison",
            files=(summary_hyperfine_path, summary_compare_path),
        )
        _, doc_comparison_default = load_summary_json(comparison_default)
        assert [item["label"] for item in doc_comparison_default["comparison"]["files"]] == [
            str(summary_hyperfine_path),
            str(summary_compare_path),
        ]

        param_doc_1 = make_document(
            [
                time_result(
                    "p10", (1.0, 2.0, 3.0), name="param-ten", parameters={"size": {"value": 10}}
                ),
                time_result(
                    "p20", (2.0, 3.0, 4.0), name="param-twenty", parameters={"size": {"value": 20}}
                ),
            ]
        )
        param_doc_2 = make_document(
            [
                time_result(
                    "p10", (1.5, 2.5, 3.5), name="param-ten", parameters={"size": {"value": 10}}
                ),
                time_result(
                    "p20", (2.5, 3.5, 4.5), name="param-twenty",
                    parameters={"size": {"value": 20}},
                ),
            ]
        )
        param_path_1 = summary_root / "param-1.json"
        param_path_2 = summary_root / "param-2.json"
        write_json(param_path_1, param_doc_1, indent=2)
        write_json(param_path_2, param_doc_2, indent=2)
        param_summary = summary_root / "parametrized.json"
        param_args = summary_args(
            "--parametrized", "--titles", "alpha,beta", param_path_1, param_path_2
        )
        base_param = run_checked(binary, param_args)
        assert_same_stdout(binary, [*param_args[:3], "--summary-json", str(param_summary), *param_args[3:]], base_param)
        _, doc_param = load_summary_json(param_summary)
        assert list(doc_param.keys()) == SUMMARY_TOP_KEYS + ["parametrized"]
        parametrized = doc_param["parametrized"]
        assert list(parametrized.keys()) == [
            "metric", "metric_label", "parameter_name", "files",
        ]
        assert parametrized["metric"] == "time_wall_clock"
        assert parametrized["metric_label"] == "time_wall_clock"
        assert parametrized["parameter_name"] == "size"
        assert len(parametrized["files"]) == 2
        expected_param_rows = [
            (
                str(param_path_1), "alpha",
                [
                    ("param-ten", 10.0, [1.0, 2.0, 3.0]),
                    ("param-twenty", 20.0, [2.0, 3.0, 4.0]),
                ],
            ),
            (
                str(param_path_2), "beta",
                [
                    ("param-ten", 10.0, [1.5, 2.5, 3.5]),
                    ("param-twenty", 20.0, [2.5, 3.5, 4.5]),
                ],
            ),
        ]
        for file_index, (expected_path, expected_label, points) in enumerate(expected_param_rows):
            item = parametrized["files"][file_index]
            assert list(item.keys()) == ["path", "label", "points"]
            assert item["path"] == expected_path
            assert item["label"] == expected_label
            assert len(item["points"]) == len(points)
            for point_index, (display_name, parameter, values) in enumerate(points):
                point = item["points"][point_index]
                assert list(point.keys()) == ["display_name", "parameter", "mean", "stddev"]
                assert point["display_name"] == display_name
                assert_close(
                    point["parameter"], parameter,
                    "parametrized parameter %d %d" % (file_index, point_index),
                )
                summary = expected_summary(values)
                assert_close(
                    point["mean"], summary["mean"],
                    "parametrized mean %d %d" % (file_index, point_index),
                )
                assert_close(
                    point["stddev"], summary["stddev"],
                    "parametrized stddev %d %d" % (file_index, point_index),
                )
        param_default = summary_root / "parametrized-default.json"
        run_summary_file(
            param_default, "--parametrized", files=(param_path_1, param_path_2)
        )
        _, doc_param_default = load_summary_json(param_default)
        assert [item["label"] for item in doc_param_default["parametrized"]["files"]] == [
            str(param_path_1),
            str(param_path_2),
        ]

        param_plain_summary = summary_root / "parametrized-plain.json"
        param_log_summary = summary_root / "parametrized-log.json"
        for target, extra in (
            (param_plain_summary, []),
            (param_log_summary, ["--log-x", "--log-y"]),
        ):
            run_summary_file(
                target, "--parametrized", *extra, "--titles", "alpha,beta",
                files=(param_path_1, param_path_2),
            )
        assert load_summary_json(param_plain_summary)[0] == load_summary_json(param_log_summary)[0]

        title_summary_a = summary_root / "title-a.json"
        title_summary_b = summary_root / "title-b.json"
        title_svg_a = summary_root / "title-a.svg"
        title_svg_b = summary_root / "title-b.svg"
        run_summary_file(title_summary_a, "--svg", title_svg_a, "--title", "Title A")
        run_summary_file(title_summary_b, "--svg", title_svg_b)
        assert load_summary_json(title_summary_a)[0] == load_summary_json(title_summary_b)[0]
        assert title_svg_a.read_bytes() != title_svg_b.read_bytes()

        combo_index = 0
        for chart_args in (
            [],
            ["--histogram"],
            ["--progression"],
            ["--whisker"],
            ["--histogram", "--progression", "--whisker"],
        ):
            combo_index += 1
            combo_base = run_summary(*chart_args, summary_hyperfine_path)
            combo_summary = summary_root / ("combo-%d.json" % combo_index)
            combo_run = run_summary_file(combo_summary, *chart_args)
            assert combo_run.stdout == combo_base.stdout
            assert combo_run.stderr == ""
            load_summary_json(combo_summary)
        for chart_kind in ("--svg", "--html"):
            suffix = "svg" if chart_kind == "--svg" else "html"
            chart_base = summary_root / ("base.%s" % suffix)
            chart_with = summary_root / ("with.%s" % suffix)
            chart_summary = summary_root / ("chart-%s.json" % suffix)
            base_chart_run = run_checked(
                binary, summary_args(chart_kind, chart_base, summary_hyperfine_path)
            )
            with_chart_run = run_summary_file(chart_summary, chart_kind, chart_with)
            assert with_chart_run.stdout == base_chart_run.stdout
            assert chart_with.read_bytes() == chart_base.read_bytes()
            load_summary_json(chart_summary)

        sort_summary = summary_root / "sort-median.json"
        base_sort = run_checked(
            binary, summary_args("--whisker", "--sort-by", "median", summary_hyperfine_path)
        )
        _, doc_sort = run_summary_checked(
            sort_summary, base_sort, "--whisker", "--sort-by", "median"
        )
        assert [
            command["display_name"] for command in doc_sort["files"][0]["commands"]
        ] == hyperfine_display
        assert [command["index"] for command in doc_sort["files"][0]["commands"]] == [
            1, 2, 3, 4,
        ]

        bad_name_path = summary_root / "bad-name.json"
        bad_name_doc = make_document([time_result("x", [1.0], name=5)])
        write_json(bad_name_path, bad_name_doc)
        bad_name_summary = summary_root / "bad-name-summary.json"
        expect_runtime_error(
            binary,
            summary_args("--summary-json", bad_name_summary, bad_name_path),
            "bad name summary",
            stderr_prefix="Error:",
            stderr_contains="name",
            target=bad_name_summary,
        )

        adversarial_a = summary_root / "adversarial-a.json"
        adversarial_b = summary_root / "adversarial-b.json"
        duplicate_cases = (
            [
                "--summary-json",
                str(adversarial_a),
                "--summary-json",
                str(adversarial_b),
                str(summary_hyperfine_path),
            ],
            [
                "--summary-json=" + str(adversarial_a),
                "--summary-json=" + str(adversarial_b),
                str(summary_hyperfine_path),
            ],
            [
                "--summary-json",
                str(adversarial_a),
                "--summary-json=" + str(adversarial_b),
                str(summary_hyperfine_path),
            ],
        )
        for args in duplicate_cases:
            adversarial_a.unlink(missing_ok=True)
            adversarial_b.unlink(missing_ok=True)
            expect_usage_error(
                binary, args, "summary-json duplicate", stderr_prefix="error:",
                stderr_contains="option '--summary-json' specified more than once",
                usage="Usage:", targets=(adversarial_a, adversarial_b),
            )

        invalid_option_cases = (
            (["--summary-json"], "requires a value"),
            (["--summary-json", "", str(summary_hyperfine_path)], "non-empty value"),
            (["--summary-json=", str(summary_hyperfine_path)], "non-empty value"),
            (["--summary-json", str(adversarial_a)], "no input files"),
            (['--bins', '0', '--summary-json', str(adversarial_a), str(summary_hyperfine_path)], 'must be between 1 and 100'),
        )
        for args, expected_error in invalid_option_cases:
            adversarial_a.unlink(missing_ok=True)
            expect_usage_error(
                binary, args, args, stderr_prefix="error:",
                stderr_contains=expected_error, usage="Usage:", target=adversarial_a,
            )

        dash_cases = (
            (["--summary-json", "-", str(summary_hyperfine_path)], "--summary-json -"),
            (["--summary-json=-", str(summary_hyperfine_path)], "--summary-json=-"),
        )
        check_usage_cases(
            binary, dash_cases, cwd=summary_root, shape="label", stderr_prefix="error:",
            stderr_contains="does not accept '-' as a file path", usage="Usage:",
            forbidden=(summary_root / "-",),
        )

        malformed_summary_path = summary_root / "malformed.json"
        malformed_summary_path.write_text('{"schema_version": 2,', encoding="utf-8")
        schema_summary_path = summary_root / "schema3.json"
        write_json(
            schema_summary_path,
            {
                "schema_version": 3,
                "metadata": {"hyperfine_version": "2.0.0"},
                "primary_metric": "time_wall_clock",
                "results": [],
            },
        )
        runtime_failure_cases = (
            (
                "missing input",
                [
                    "--summary-json",
                    str(adversarial_a),
                    str(summary_root / "missing.json"),
                ],
                "Error:",
            ),
            ( "malformed json", ["--summary-json", str(adversarial_a), str(malformed_summary_path)], "Error:", ),
            ( "schema error", ["--summary-json", str(adversarial_a), str(schema_summary_path)], "Error:", ),
            (
                "invalid metric",
                [
                    "--metric",
                    "no_such_metric",
                    "--summary-json",
                    str(adversarial_a),
                    str(summary_hyperfine_path),
                ],
                "Error:",
            ),
            (
                "comparison mismatch",
                [
                    "--comparison",
                    "--summary-json",
                    str(adversarial_a),
                    str(summary_hyperfine_path),
                    str(summary_hyperfart_path),
                ],
                "Error:",
            ),
            (
                "parametrized error",
                [
                    "--parametrized",
                    "--summary-json",
                    str(adversarial_a),
                    str(summary_hyperfart_path),
                ],
                "Error:",
            ),
            (
                "unwritable output",
                [
                    "--summary-json",
                    str(summary_root / "missing-dir" / "summary.json"),
                    str(summary_hyperfine_path),
                ],
                "Error:",
            ),
        )
        for label, args, prefix in runtime_failure_cases:
            adversarial_a.unlink(missing_ok=True)
            expect_runtime_error(
                binary, args, label, stderr_prefix=prefix, target=adversarial_a
            )
        unwritable_target = summary_root / "missing-dir" / "summary.json"
        assert not unwritable_target.exists()

        print(
            "ok: --summary-json deterministic schema, key order, values, "
            "metrics, scaling, and invariance"
        )
        print(
            "ok: --summary-json combination, comparison, parametrized, "
            "sort-order, and display-name coverage"
        )
        print(
            "ok: --summary-json validation, duplicate, path, and write "
            "failure cases exit as documented"
        )

        multi_root = ref_root / "multi-metric"
        multi_root.mkdir()
        multi_metrics = ("time_wall_clock", "memory_peak_resident")
        multi_pair = ("--metric", "time_wall_clock", "--metric", "memory_peak_resident")

        def run_multi(*options, ok=False):
            return (run_ok if ok else run_checked)(binary, summary_args(*options))

        def multi_single_outputs(*options, files=(summary_hyperfine_path,)):
            return [
                run_multi(*options, "--metric", metric_name, *files).stdout
                for metric_name in multi_metrics
            ]

        multi_one = run_multi(*multi_pair, summary_hyperfine_path, ok=True)
        assert multi_one.stdout == "\n".join(multi_single_outputs())
        for variant in (
            multi_pair,
            ("--metric=time_wall_clock", "--metric", "memory_peak_resident"),
            ("--metric", "time_wall_clock", "--metric=memory_peak_resident"),
        ):
            assert_same_stdout(
                binary, summary_args(*variant, summary_hyperfine_path), multi_one
            )
        multi_one_sections = parse_sections(multi_one.stdout, 2)
        for section, metric_name, label in (
            (multi_one_sections[0], "time_wall_clock", "multi metric hyperfine time section"),
            (
                multi_one_sections[1],
                "memory_peak_resident",
                "multi metric hyperfine memory section",
            ),
        ):
            check_section(
                section, str(summary_hyperfine_path), "hyperfine 2.0.0", metric_name,
                hyperfine_commands, hyperfine_values[metric_name], label,
                display_commands=hyperfine_display,
            )

        multi_pct = run_multi("--percentiles", *multi_pair, summary_hyperfine_path)
        assert multi_pct.stdout == "\n".join(multi_single_outputs("--percentiles"))
        multi_pct_sections = parse_sections(multi_pct.stdout, 2)
        for section in multi_pct_sections:
            values = hyperfine_values[section["metric"]]
            for command in section["commands"]:
                command_text = hyperfine_commands[command["index"] - 1]
                check_percentiles(
                    command, values[command_text],
                    "multi metric percentiles %s %s" % (section["metric"], command_text),
                    summary_table_unit_suffix(section["metric"]),
                )

        multi_two = run_multi(
            *multi_pair, summary_hyperfine_path, summary_hyperfart_path
        )
        assert multi_two.stdout == "\n".join(
            [
                *multi_single_outputs(),
                *multi_single_outputs(files=(summary_hyperfart_path,)),
            ]
        )
        multi_two_sections = parse_output(multi_two.stdout)
        for index, (path, version, commands, values, display, label) in enumerate(
            (
                (
                    summary_hyperfine_path, "hyperfine 2.0.0", hyperfine_commands,
                    hyperfine_values, hyperfine_display, "two-file multi metric hyperfine",
                ),
                (
                    summary_hyperfart_path, "hyperfart 0.1.0", hyperfart_commands,
                    hyperfart_values, None, "two-file multi metric hyperfart",
                ),
            )
        ):
            for metric_offset, metric_name in enumerate(multi_metrics):
                section_index = 2 * index + metric_offset
                check_section(
                    multi_two_sections[section_index],
                    str(path),
                    version,
                    metric_name,
                    commands,
                    values[metric_name],
                    "%s %s" % (label, metric_name.split("_")[-1]),
                    display_commands=display,
                )
        assert_same_stdout(
            binary, summary_args(*multi_pair, summary_hyperfine_path, summary_hyperfart_path),
            multi_two,
        )
        print(
            "ok: repeated --metric selection order, mixed forms, repeat "
            "determinism, stats, percentiles, and Welch/Cohen fields"
        )

        multi_missing_input = multi_root / "multi-missing-input.json"
        duplicate_metric_cases = (
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "time_wall_clock",
                str(multi_missing_input),
            ],
            [
                "--metric=time_wall_clock",
                "--metric",
                "time_wall_clock",
                str(multi_missing_input),
            ],
            [
                "--metric",
                "time_wall_clock",
                "--metric=time_wall_clock",
                str(multi_missing_input),
            ],
        )
        for duplicate_args in duplicate_metric_cases:
            expect_usage_error(
                binary, duplicate_args, "metric duplicate",
                stderr_prefix=(
                    "error: option '--metric' contains duplicate metric "
                    "'time_wall_clock'\nUsage: hyperfart-plot "
                ),
                usage=None, stderr_excludes="could not open file",
            )
        for empty_args, expected_message in (
            (["--metric"], "option '--metric' requires a value"),
            (['--metric', '', str(summary_hyperfine_path)], "option '--metric' requires a non-empty value"),
            (['--metric=', str(summary_hyperfine_path)], "option '--metric' requires a non-empty value"),
        ):
            expect_usage_error(
                binary, empty_args, empty_args,
                stderr_prefix="error: %s\nUsage: hyperfart-plot " % expected_message,
                usage=None,
            )
        print(
            "ok: duplicate, mixed-form duplicate, missing, and empty "
            "--metric diagnostics exit 2 before reads"
        )

        missing_result_doc = make_document(
            [
                {
                    "command": "one",
                    "measurements": [
                        {
                            "time_wall_clock": {"value": value, "unit": "second"},
                            "extra_metric": {"value": value + 1.0, "unit": "count"},
                        }
                        for value in (1.0, 2.0)
                    ],
                },
                time_result("two", [3.0]),
            ]
        )
        missing_result_path = multi_root / "missing-result-metric.json"
        write_json(missing_result_path, missing_result_doc)
        preexisting_summary = multi_root / "preexisting-summary.json"
        preexisting_summary.write_text('{"sentinel": true}\n', encoding="utf-8")
        preexisting_bytes = preexisting_summary.read_bytes()
        expect_runtime_error(
            binary,
            summary_args(
                "--metric", "time_wall_clock", "--metric", "extra_metric",
                "--summary-json", preexisting_summary, missing_result_path,
            ),
            "missing result metric",
            stderr_prefix="Error: %s: " % missing_result_path,
            stderr_contains="missing metric 'extra_metric'",
        )
        assert preexisting_summary.read_bytes() == preexisting_bytes
        fresh_summary = multi_root / "missing-metric-summary.json"
        expect_runtime_error(
            binary,
            summary_args(
                "--metric", "time_wall_clock", "--metric", "absent_metric",
                "--summary-json", fresh_summary, summary_hyperfine_path,
            ),
            "missing selected metric",
            stderr_contains="missing metric 'absent_metric'",
            target=fresh_summary,
        )
        one_metric_file_doc = time_document([("only-time", [1.0, 2.0])])
        one_metric_file_path = multi_root / "one-metric-file.json"
        write_json(one_metric_file_path, one_metric_file_doc)
        missing_file_summary = multi_root / "missing-file-metric-summary.json"
        expect_runtime_error(
            binary,
            summary_args(
                "--metric", "time_wall_clock", "--metric", "memory_peak_resident",
                "--summary-json", missing_file_summary, summary_hyperfine_path,
                one_metric_file_path,
            ),
            "missing file metric",
            stderr_prefix="Error: %s: " % one_metric_file_path,
            stderr_contains="missing metric 'memory_peak_resident'",
            target=missing_file_summary,
        )
        print(
            "ok: missing selected metrics exit 1 with empty stdout and no "
            "summary write while preserving preexisting summary files"
        )

        cpu_values = {
            command: [0.001 * (index + 1)] * len(hyperfine_values["time_wall_clock"][command])
            for index, command in enumerate(hyperfine_commands)
        }
        time_default_multi = run_multi(
            "--metric", "time_wall_clock", "--metric", "time_cpu", summary_hyperfine_path
        )
        time_unit_multi = run_multi(
            "--time-unit", "millisecond", "--metric", "time_wall_clock",
            "--metric", "time_cpu", summary_hyperfine_path, ok=True,
        )
        assert strip_time_summary_lines(time_unit_multi.stdout) == (
            strip_time_summary_lines(time_default_multi.stdout)
        )
        time_unit_sections = parse_sections(time_unit_multi.stdout, 2)
        assert [section["metric"] for section in time_unit_sections] == [
            "time_wall_clock", "time_cpu",
        ]
        for section, values_by_command in (
            (time_unit_sections[0], hyperfine_values["time_wall_clock"]),
            (time_unit_sections[1], cpu_values),
        ):
            for index, command_text in enumerate(hyperfine_commands):
                check_time_unit_command(
                    section["commands"][index], values_by_command[command_text], True,
                    "multi time-unit %s %s" % (section["metric"], command_text),
                    percentiles=False,
                )
        time_unit_summary_plain = multi_root / "time-unit-plain.json"
        time_unit_summary_ms = multi_root / "time-unit-ms.json"
        for target, extra in (
            (time_unit_summary_plain, []),
            (time_unit_summary_ms, ["--time-unit", "millisecond"]),
        ):
            run_multi(
                *extra, "--metric", "time_wall_clock", "--metric", "time_cpu",
                "--summary-json", target, summary_hyperfine_path,
            )
        assert (
            load_summary_json(time_unit_summary_plain)[0]
            == (load_summary_json(time_unit_summary_ms)[0])
        )
        bad_time_unit_summary = multi_root / "time-unit-bad.json"
        expect_usage_error(
            binary,
            summary_args(
                "--time-unit", "millisecond", "--metric", "time_wall_clock",
                "--metric", "memory_peak_resident", "--summary-json",
                bad_time_unit_summary, summary_hyperfine_path,
            ),
            "multi time unit non-time metric",
            stderr_prefix=(
                "error: option '--time-unit' can only be used with a time_ "
                "metric; selected metric is 'memory_peak_resident'\n"
                "Usage: hyperfart-plot "
            ),
            usage=None,
            target=bad_time_unit_summary,
        )
        print(
            "ok: multi-metric --time-unit converts every time_ section and "
            "rejects a non-time selection before summary output"
        )

        reference_multi = run_multi(
            "--reference-metrics", *multi_pair, summary_hyperfine_path
        )
        reference_sections = parse_sections(reference_multi.stdout, 2)
        assert [section["metric"] for section in reference_sections] == [
            "Wall-clock time [s]", "Peak resident memory [MiB]",
        ]
        scaled_memory_values = {
            command: [value / 1048576.0 for value in values]
            for command, values in hyperfine_values["memory_peak_resident"].items()
        }
        check_section(
            reference_sections[0], str(summary_hyperfine_path), "hyperfine 2.0.0",
            "Wall-clock time [s]", hyperfine_commands,
            hyperfine_values["time_wall_clock"], "multi reference time section",
            display_commands=hyperfine_display,
        )
        check_section(
            reference_sections[1], str(summary_hyperfine_path), "hyperfine 2.0.0",
            "Peak resident memory [MiB]", hyperfine_commands, scaled_memory_values,
            "multi reference memory section", display_commands=hyperfine_display,
        )
        reference_multi_summary = multi_root / "reference-multi.json"
        reference_multi_with_summary = run_multi(
            "--reference-metrics", *multi_pair, "--summary-json",
            reference_multi_summary, summary_hyperfine_path,
        )
        assert reference_multi_with_summary.stdout == reference_multi.stdout
        _, reference_multi_doc = load_summary_json(reference_multi_summary)
        assert [item["metric_label"] for item in reference_multi_doc["files"]] == [
            "Wall-clock time [s]", "Peak resident memory [MiB]",
        ]
        assert [item["metric"] for item in reference_multi_doc["files"]] == [
            "time_wall_clock", "memory_peak_resident",
        ]
        expect_usage_error(
            binary,
            summary_args(
                "--reference-metrics", "--metric", "time_wall_clock",
                "--metric", "unknown_metric", multi_missing_input,
            ),
            "unknown reference metric",
            stderr_prefix=(
                "error: unknown metric 'unknown_metric' for --reference-metrics\n"
                "Usage: hyperfart-plot "
            ),
            usage=None,
            stderr_excludes="could not open file",
        )
        print(
            "ok: multi-metric --reference-metrics scales and labels each "
            "metric independently and rejects unknown selections before reads"
        )

        multi_summary_a = multi_root / "multi-summary-a.json"
        multi_summary_b = multi_root / "multi-summary-b.json"
        multi_summary_run_a = run_multi(
            "--summary-json", multi_summary_a, *multi_pair,
            summary_hyperfine_path, summary_hyperfart_path, ok=True,
        )
        assert multi_summary_run_a.stdout == multi_two.stdout
        multi_summary_run_b = run_multi(
            "--summary-json", multi_summary_b, *multi_pair,
            summary_hyperfine_path, summary_hyperfart_path,
        )
        raw_summary_a, multi_summary_doc = load_summary_json(multi_summary_a)
        raw_summary_b, _ = load_summary_json(multi_summary_b)
        assert raw_summary_a == raw_summary_b
        assert multi_summary_run_a.stdout == multi_summary_run_b.stdout
        assert list(multi_summary_doc.keys()) == SUMMARY_TOP_KEYS
        assert multi_summary_doc["schema"] == "hyperfart-plot-summary/v1"
        assert "comparison" not in multi_summary_doc
        assert "parametrized" not in multi_summary_doc
        assert len(multi_summary_doc["files"]) == 4
        assert [item["path"] for item in multi_summary_doc["files"]] == [
            str(summary_hyperfine_path),
            str(summary_hyperfine_path),
            str(summary_hyperfart_path),
            str(summary_hyperfart_path),
        ]
        hyperfart_time_specs = [
            (command, hyperfart_values["time_wall_clock"][command])
            for command in hyperfart_commands
        ]
        hyperfart_memory_specs = [
            (command, hyperfart_values["memory_peak_resident"][command])
            for command in hyperfart_commands
        ]
        summary_specs = (
            ( "hyperfine", "2.0.0", "time_wall_clock", hyperfine_specs, "multi summary hyperfine time", ),
            ( "hyperfine", "2.0.0", "memory_peak_resident", metric_specs, "multi summary hyperfine memory", ),
            ( "hyperfart", "0.1.0", "time_wall_clock", hyperfart_time_specs, "multi summary hyperfart time", ),
            (
                "hyperfart",
                "0.1.0",
                "memory_peak_resident",
                hyperfart_memory_specs,
                "multi summary hyperfart memory",
            ),
        )
        for index, (provider, version, metric_name, specs, label) in enumerate(summary_specs):
            file_obj = multi_summary_doc["files"][index]
            check_summary_file(
                file_obj,
                (
                    str(summary_hyperfine_path)
                    if provider == "hyperfine"
                    else str(summary_hyperfart_path)
                ),
                provider, version, metric_name, metric_name, specs, label,
            )
        unwritable_multi_summary = multi_root / "missing-dir" / "multi-summary.json"
        expect_runtime_error(
            binary,
            summary_args(
                *multi_pair, "--summary-json", unwritable_multi_summary,
                summary_hyperfine_path,
            ),
            "multi summary write failure",
            stderr_prefix="Error:",
            target=unwritable_multi_summary,
        )
        print(
            "ok: multi-metric --summary-json keeps v1 keys and writes "
            "file-major metric-major file objects byte-identically"
        )

        conflict_chart_cases = (['--histogram'], ['--progression'], ['--whisker'], ['--comparison'], ['--parametrized'])
        for chart_args in conflict_chart_cases:
            expect_usage_error(
                binary,
                summary_args(*multi_pair, *chart_args, multi_missing_input),
                chart_args,
                stderr_prefix=(
                    "error: option '%s' cannot be combined with multiple "
                    "metrics\nUsage: hyperfart-plot " % chart_args[0]
                ),
                usage=None,
                stderr_excludes="could not open file",
            )
        for chart_option in ("--svg", "--html"):
            chart_target = multi_root / (
                "conflict.svg" if chart_option == "--svg" else "conflict.html"
            )
            chart_target.unlink(missing_ok=True)
            expect_usage_error(
                binary,
                summary_args(
                    *multi_pair, chart_option, chart_target, multi_missing_input
                ),
                chart_option,
                stderr_prefix=(
                    "error: option '%s' cannot be combined with multiple "
                    "metrics\nUsage: hyperfart-plot " % chart_option
                ),
                usage=None,
                stderr_excludes="could not open file",
                target=chart_target,
            )
        combined_svg = multi_root / "combined-conflict.svg"
        combined_summary = multi_root / "combined-conflict-summary.json"
        combined_svg.unlink(missing_ok=True)
        combined_summary.unlink(missing_ok=True)
        expect_usage_error(
            binary,
            summary_args(
                *multi_pair, "--svg", combined_svg, "--summary-json",
                combined_summary, multi_missing_input,
            ),
            "combined conflict",
            stderr_prefix=(
                "error: option '--svg' cannot be combined with multiple metrics\n"
                "Usage: hyperfart-plot "
            ),
            usage=None,
            targets=(combined_svg, combined_summary),
        )
        dependent_cases = (
            (['--bins', '5'], "option '--bins' requires '--histogram' or a histogram '--svg' or '--html' output"),
            ( ["--min", "1"], "option '--min' requires '--histogram' or a histogram '--svg' or '--html' output", ),
            ( ["--max", "2"], "option '--max' requires '--histogram' or a histogram '--svg' or '--html' output", ),
            (['--log-count'], "option '--log-count' requires '--histogram' or a histogram '--svg' or '--html' output"),
            ( ["--labels", "A,B"], "option '--labels' requires '--histogram' or '--whisker' output", ),
            ( ["--benchmark-names", "A,B"], "option '--benchmark-names' requires '--comparison'", ),
            (["--titles", "A,B"], "option '--titles' requires '--parametrized'"),
            (["--log-x"], "option '--log-x' requires '--parametrized'"),
            (["--sort-by", "median"], "option '--sort-by' requires '--whisker'"),
        )
        for dependent_args, expected_message in dependent_cases:
            expect_usage_error(
                binary,
                summary_args(*multi_pair, *dependent_args, multi_missing_input),
                dependent_args,
                stderr_prefix="error: %s\nUsage: hyperfart-plot " % expected_message,
                usage=None,
                stderr_excludes=("could not open file", "multiple metrics"),
            )
        print(
            "ok: multi-metric chart selectors and outputs conflict before "
            "reads while chart-dependent validation keeps existing errors"
        )

        with tempfile.TemporaryDirectory() as f33c_temp_dir:
            f33c_root = Path(f33c_temp_dir)
            abs_a = f33c_root / "param-abs-a.json"
            abs_b = f33c_root / "param-abs-b.json"
            write_json(abs_a, make_param_document([make_param_result("abs-one", [9.0, 10.0, 11.0], "p", "1")]), indent=2)
            write_json(abs_b, make_param_document([make_param_result("abs-two", [18.0, 20.0, 22.0], "p", "2")]), indent=2)
            abs_points_a = [("abs-one", 1.0, 10.0, 1.0)]
            abs_points_b = [("abs-two", 2.0, 20.0, 2.0)]
            abs_term = run_checked(binary, ["--parametrized", str(abs_a), str(abs_b)], cwd=f33c_root)
            assert ("  File: " + str(abs_a) + "\n") in abs_term.stdout
            abs_svg = f33c_root / "abs-param.svg"
            abs_summary = f33c_root / "abs-param-summary.json"
            run_checked(binary, ["--parametrized", "--svg", str(abs_svg), "--summary-json", str(abs_summary), str(abs_a), str(abs_b)], cwd=f33c_root)
            abs_svg_text = check_parametrized_svg_file( abs_svg, "p", "time_wall_clock", [{"path": str(abs_a), "svg_label": "param-abs-a.json", "points": abs_points_a}, {"path": str(abs_b), "svg_label": "param-abs-b.json", "points": abs_points_b}], "absolute parametrized basenames", )
            assert str(f33c_root) not in abs_svg_text
            _, abs_doc = load_summary_json(abs_summary)
            assert [item["path"] for item in abs_doc["parametrized"]["files"]] == [str(abs_a), str(abs_b)]
            assert [item["label"] for item in abs_doc["parametrized"]["files"]] == [str(abs_a), str(abs_b)]
            title_svg = f33c_root / "titles-param.svg"
            title_summary = f33c_root / "titles-param-summary.json"
            run_checked(binary, ["--parametrized", "--titles", "Title A,Title B", "--svg", str(title_svg), "--summary-json", str(title_summary), str(abs_a), str(abs_b)], cwd=f33c_root)
            title_svg_text = check_parametrized_svg_file( title_svg, "p", "time_wall_clock", [{"path": "Title A", "points": abs_points_a}, {"path": "Title B", "points": abs_points_b}], "parametrized supplied titles svg", )
            assert str(f33c_root) not in title_svg_text
            _, title_doc = load_summary_json(title_summary)
            assert [item["path"] for item in title_doc["parametrized"]["files"]] == [str(abs_a), str(abs_b)]
            assert [item["label"] for item in title_doc["parametrized"]["files"]] == ["Title A", "Title B"]
            comp_a = f33c_root / "comp-abs-a.json"
            comp_b = f33c_root / "comp-abs-b.json"
            write_json(comp_a, time_document([("echo one", (1.0, 2.0, 3.0)), ("echo two", (10.0, 20.0, 30.0))]))
            write_json(comp_b, time_document([("echo one", (2.0, 4.0, 6.0)), ("echo two", (20.0, 40.0, 60.0))]))
            abs_comp_term = run_checked(binary, ["--comparison", str(comp_a), str(comp_b)], cwd=f33c_root)
            assert ("    " + str(comp_a) + "  ") in abs_comp_term.stdout
            abs_comp_svg = f33c_root / "abs-comp.svg"
            abs_comp_summary = f33c_root / "abs-comp-summary.json"
            run_checked(binary, ["--comparison", "--svg", str(abs_comp_svg), "--summary-json", str(abs_comp_summary), str(comp_a), str(comp_b)], cwd=f33c_root)
            abs_comp_text = check_comparison_svg_file( abs_comp_svg, "time_wall_clock", ["echo one", "echo two"], ["comp-abs-a.json", "comp-abs-b.json"], [[2.0, 4.0], [20.0, 40.0]], "absolute comparison basenames", )
            assert str(f33c_root) not in abs_comp_text
            _, abs_comp_doc = load_summary_json(abs_comp_summary)
            assert [item["path"] for item in abs_comp_doc["comparison"]["files"]] == [str(comp_a), str(comp_b)]
            assert [item["label"] for item in abs_comp_doc["comparison"]["files"]] == [str(comp_a), str(comp_b)]
            bn_svg = f33c_root / "names-comp.svg"
            bn_summary = f33c_root / "names-comp-summary.json"
            run_checked(binary, ["--comparison", "--benchmark-names", "base, cand", "--svg", str(bn_svg), "--summary-json", str(bn_summary), str(comp_a), str(comp_b)], cwd=f33c_root)
            bn_svg_text = check_comparison_svg_file( bn_svg, "time_wall_clock", ["echo one", "echo two"], ["base", " cand"], [[2.0, 4.0], [20.0, 40.0]], "comparison supplied benchmark names svg", )
            assert str(f33c_root) not in bn_svg_text
            _, bn_doc = load_summary_json(bn_summary)
            assert [item["path"] for item in bn_doc["comparison"]["files"]] == [str(comp_a), str(comp_b)]
            assert [item["label"] for item in bn_doc["comparison"]["files"]] == ["base", " cand"]
            for metric_name, axis, scale, raw_values, expected_unit in ( ("time_wall_clock", "Wall-clock time [s]", 1.0, [1.0, 2.0, 4.0], " s"), ("memory_peak_resident", "Peak resident memory [MiB]", 1048576.0, [1048576.0, 2.0 * 1048576.0, 4.0 * 1048576.0], " MiB"), ("cpu_cycles", "CPU cycles", 1.0, [10.0, 20.0, 40.0], ""), ):
                unit = "second" if metric_name.startswith("time_") else ("byte" if metric_name == "memory_peak_resident" else None)
                ref_path = f33c_root / (metric_name + "-ref.json")
                write_json(ref_path, make_document([time_result("unit-cmd", raw_values, metric=metric_name, unit=unit)], metric=metric_name))
                ref_svg = f33c_root / (metric_name + "-ref.svg")
                run_checked(binary, ["--reference-metrics", "--metric", metric_name, "--progression", "--svg", str(ref_svg), str(ref_path)], cwd=f33c_root)
                ref_text = check_progression_svg(ref_svg, axis, ["unit-cmd"], {"unit-cmd": [value / scale for value in raw_values]}, [1], "reference progression " + metric_name)
                if expected_unit:
                    assert expected_unit + "</text>" in ref_text
                else:
                    assert " s</text>" not in ref_text and " B</text>" not in ref_text and " MiB</text>" not in ref_text
            for case_label, first_values, second_values, expected_means in ( ("signed-zero", [("signed", (-5.0, -3.0, -1.0))], [("signed", (0.0, 0.0, 0.0))], [[-3.0, 0.0]]), ("zero-span", [("signed", (0.0, 0.0, 0.0))], [("signed", (0.0, 0.0, 0.0))], [[0.0, 0.0]]), ):
                files = []
                for suffix, commands in (("a", first_values), ("b", second_values)):
                    path = f33c_root / (case_label + "-" + suffix + ".json")
                    write_json(path, time_document(commands))
                    files.append(path.name)
                case_svg = f33c_root / (case_label + ".svg")
                run_checked(binary, ["--comparison", "--svg", str(case_svg), *files], cwd=f33c_root)
                check_comparison_svg_file(case_svg, "time_wall_clock", ["signed"], files, expected_means, "comparison " + case_label)
            crowd_paths = []
            crowd_means = []
            for index in range(24):
                name = "crowd-%02d.json" % index
                write_json(f33c_root / name, time_document([("crowd-cmd", [1001.0 + index])]))
                crowd_paths.append(name)
                crowd_means.append(1001.0 + index)
            crowd_svg = f33c_root / "crowd-comparison.svg"
            run_checked(binary, ["--comparison", "--svg", str(crowd_svg), *crowd_paths], cwd=f33c_root)
            crowd_text = check_comparison_svg_file(crowd_svg, "time_wall_clock", ["crowd-cmd"], crowd_paths, [crowd_means], "crowding comparison svg")
            assert crowd_text.count('font-size="9"') < len(crowd_paths)
            assert ">0 s</text>" in crowd_text
            long_name = "param_f33c_long_basename_" + "x" * 32 + ".json"
            long_path = f33c_root / long_name
            write_json(long_path, make_param_document([make_param_result("long-one", [1.0, 2.0, 3.0], "p", 0.7), make_param_result("long-two", [4.0, 5.0, 6.0], "p", 1.9), make_param_result("long-three", [7.0, 8.0, 9.0], "p", 3.1)]), indent=2)
            long_files = [{"path": long_name, "points": [("long-one", 0.7, 2.0, 1.0), ("long-two", 1.9, 5.0, 1.0), ("long-three", 3.1, 8.0, 1.0)]}]
            for variant, log_x, log_y in (("linear", False, False), ("logx", True, False), ("logy", False, True), ("logxy", True, True)):
                variant_svg = f33c_root / ("long-" + variant + ".svg")
                args = ["--parametrized", "--svg", str(variant_svg)] + (["--log-x"] if log_x else []) + (["--log-y"] if log_y else []) + [long_name]
                run_checked(binary, args, cwd=f33c_root)
                text = check_parametrized_svg_file(variant_svg, "p", "time_wall_clock", long_files, "long basename " + variant, log_x=log_x, log_y=log_y)
                assert str(f33c_root) not in text
            long_title = "Long title " + "y" * 40
            long_title_svg = f33c_root / "long-title.svg"
            run_checked(binary, ["--parametrized", "--titles", long_title, "--svg", str(long_title_svg), long_name], cwd=f33c_root)
            check_parametrized_svg_file(long_title_svg, "p", "time_wall_clock", [{"path": long_title, "points": long_files[0]["points"]}], "long title parametrized")
            huge_y_path = f33c_root / "huge-y.json"
            write_json(huge_y_path, make_param_document([make_param_result("huge-y", [1.0e100], "p", 1.0)]))
            huge_y_svg = f33c_root / "huge-y.svg"
            run_checked(binary, ["--parametrized", "--svg", str(huge_y_svg), str(huge_y_path)], cwd=f33c_root)
            huge_y_text = check_parametrized_svg_file(huge_y_svg, "p", "time_wall_clock", [{"path": "huge-y.json", "points": [("huge-y", 1.0, 1.0e100, 0.0)]}], "huge y parametrized")
            assert 'text-anchor="end"' not in huge_y_text
            huge_x_path = f33c_root / "huge-x.json"
            write_json(huge_x_path, make_param_document([make_param_result("huge-x", [1.0, 2.0, 3.0], "p", 1.0e300)]))
            huge_x_svg = f33c_root / "huge-x.svg"
            run_checked(binary, ["--parametrized", "--svg", str(huge_x_svg), str(huge_x_path)], cwd=f33c_root)
            huge_x_text = check_parametrized_svg_file(huge_x_svg, "p", "time_wall_clock", [{"path": "huge-x.json", "points": [("huge-x", 1.0e300, 2.0, 1.0)]}], "huge x parametrized")
            assert 'y="266"' not in huge_x_text
            prog_many = [0.13 + index * 0.137 for index in range(25)]
            prog_doc = make_document([ time_result("single", [7.0], name="single display"), time_result("many", prog_many), time_result("flat", [5.0, 5.0, 5.0]), time_result("huge", [1.0e100, 2.0e100]), ])
            prog_path = f33c_root / "f33c-progression.json"
            write_json(prog_path, prog_doc, indent=2)
            prog_svg = f33c_root / "f33c-progression.svg"
            prog_title = "Progression & <title> \"q\""
            run_checked(binary, ["--progression", "--no-moving-average", "--title", prog_title, "--svg", str(prog_svg), str(prog_path)], cwd=f33c_root)
            prog_text = check_progression_svg( prog_svg, "time_wall_clock", ["single", "many", "flat", "huge"], {"single": [7.0], "many": prog_many, "flat": [5.0, 5.0, 5.0], "huge": [1.0e100, 2.0e100]}, [None, None, None, None], "f33c progression fixture", display_commands=["single display", "many", "flat", "huge"], require_metric_in_title=False, )
            assert "<title>" + "Progression &amp; &lt;title&gt; &quot;q&quot;" + "</title>" in prog_text
            assert "100000000000000" not in prog_text
            assert "<polyline" not in prog_text
            print("ok: F33c SVG presentation fixtures: basenames, axes, units, log ticks, crowding, and fallback")

        f33d_root = ref_root / "f33d"
        f33d_root.mkdir()
        long_unit_token = "u" * 20
        long_metric = "weird[" + long_unit_token + "]"
        f33d_names = ["中文名", "e\u0301x", "\U0001F468\u200D\U0001F4BB", "x" * 30]
        f33d_unicode_doc = make_document(
            [time_result("raw-%d" % index, [12.5 + index, 12.6 + index], metric=long_metric, unit=None, name=name) for index, name in enumerate(f33d_names)],
            metric=long_metric,
        )
        f33d_unicode_path = f33d_root / "unicode.json"
        write_json(f33d_unicode_path, f33d_unicode_doc)
        f33d_unicode_run = run_ok(binary, [str(f33d_unicode_path)], cwd=f33d_root)
        f33d_unicode_sections = parse_output(f33d_unicode_run.stdout)
        assert [command["command"] for command in f33d_unicode_sections[0]["commands"]] == f33d_names
        for line in f33d_unicode_run.stdout.splitlines():
            if TABLE_HEADER_RE.match(line) or TABLE_SEPARATOR_RE.match(line):
                assert line.isascii(), line
        assert all(name.encode("utf-8") in f33d_unicode_run.stdout.encode("utf-8") for name in f33d_names)
        assert (" " + long_unit_token) in f33d_unicode_run.stdout and "  " + long_unit_token not in f33d_unicode_run.stdout
        for metric, values, mean_text in (("latency_us", [1.0e-5, 2.0e-5], "1.5E-05"), ("cpu_cycles", [1.0e6, 2.0e6], "1.5E+06")):
            f33d_num_path = f33d_root / (metric + ".json")
            write_json(f33d_num_path, make_document([time_result("c", values, metric=metric, unit=None)], metric=metric))
            f33d_num_sections = parse_output(run_ok(binary, [str(f33d_num_path)], cwd=f33d_root).stdout)
            f33d_num_fields = f33d_num_sections[0]["commands"][0]["fields"]
            assert f33d_num_fields["Mean"] == mean_text, f33d_num_fields
            assert f33d_num_fields["Count"] == "2" and f33d_num_fields["Min"].endswith(("E-05", "E+06"))
        f33d_time_path = f33d_root / "time.json"
        f33d_time_values = {"a": [1.0, 2.0, 3.0], "b": [2.0, 3.0]}
        write_json(f33d_time_path, make_document([time_result(command, values) for command, values in f33d_time_values.items()]))
        f33d_time_run = run_ok(binary, ["--percentiles", "--time-unit", "millisecond", str(f33d_time_path)])
        f33d_time_sections = parse_output(f33d_time_run.stdout)
        assert "Metric: time_wall_clock" in f33d_time_run.stdout
        check_time_unit_command(f33d_time_sections[0]["commands"][0], f33d_time_values["a"], True, "f33d time ms", percentiles=True)
        check_time_unit_command(f33d_time_sections[0]["commands"][1], f33d_time_values["b"], True, "f33d time ms second", percentiles=True)
        for metric, values, expected_metric, expected_mean in (("memory_peak_resident", [1048576.0, 2097152.0], "Peak resident memory [MiB]", "1.5 MiB"), ("cpu_cycles", [1.0e6, 2.0e6], "CPU cycles", "1.5E+06")):
            f33d_ref_path = f33d_root / ("ref-" + metric + ".json")
            write_json(f33d_ref_path, make_document([time_result("c", values, metric=metric, unit=None)], metric=metric))
            f33d_ref_sections = parse_output(run_ok(binary, ["--reference-metrics", str(f33d_ref_path)], cwd=f33d_root).stdout)
            assert f33d_ref_sections[0]["metric"] == expected_metric
            assert f33d_ref_sections[0]["commands"][0]["fields"]["Mean"] == expected_mean
        f33d_summary_plain = f33d_root / "summary-plain.json"
        f33d_summary_pct = f33d_root / "summary-pct.json"
        run_ok(binary, ["--summary-json", str(f33d_summary_plain), str(f33d_time_path)])
        run_ok(binary, ["--percentiles", "--time-unit", "millisecond", "--summary-json", str(f33d_summary_pct), str(f33d_time_path)])
        assert f33d_summary_plain.read_bytes() == f33d_summary_pct.read_bytes()
        f33d_svg_plain = f33d_root / "hist-plain.svg"
        f33d_svg_pct = f33d_root / "hist-pct.svg"
        f33d_html_plain = f33d_root / "hist-plain.html"
        f33d_html_pct = f33d_root / "hist-pct.html"
        run_ok(binary, ["--histogram", "--svg", str(f33d_svg_plain), str(f33d_time_path)])
        run_ok(binary, ["--percentiles", "--time-unit", "millisecond", "--histogram", "--svg", str(f33d_svg_pct), str(f33d_time_path)])
        run_ok(binary, ["--histogram", "--html", str(f33d_html_plain), str(f33d_time_path)])
        run_ok(binary, ["--percentiles", "--time-unit", "millisecond", "--histogram", "--html", str(f33d_html_pct), str(f33d_time_path)])
        assert f33d_svg_plain.read_bytes() == f33d_svg_pct.read_bytes()
        assert f33d_html_plain.read_bytes() == f33d_html_pct.read_bytes()
        f33d_chart_plain = run_ok(binary, ["--histogram", "--progression", "--whisker", str(f33d_time_path)])
        f33d_chart_pct = run_ok(binary, ["--percentiles", "--histogram", "--progression", "--whisker", str(f33d_time_path)])
        assert without_percentile_lines(f33d_chart_pct.stdout) == f33d_chart_plain.stdout
        sibling_hyperfart = binary.parent / "hyperfart"
        if sibling_hyperfart.exists():
            hf_run = run_ok(sibling_hyperfart, ["--version"], cwd=f33d_root)
            assert hf_run.stdout == "hyperfart 0.1.0\n" and "Command        Field" not in hf_run.stdout
        print("ok: F33d aligned tables cover UTF-8, long units, scientific fallback, time-unit, reference metrics, and invariance")

        if legacy_binary is not None:
            assert legacy_binary.is_file(), legacy_binary
            legacy_multi_summary = multi_root / "legacy-multi-summary.json"
            legacy_multi = run_plot(
                legacy_binary,
                plot_args(
                    "--metric", "time_wall_clock", "--metric", "memory_peak_resident",
                    "--summary-json", legacy_multi_summary, summary_hyperfine_path
                )
            )
            assert legacy_multi.returncode == 2, legacy_multi.returncode
            assert legacy_multi.stdout == ""
            assert legacy_multi.stderr.startswith(
                "error: option '--metric' specified more than once\nUsage: hyperfart-plot "
            ), legacy_multi.stderr
            assert not legacy_multi_summary.exists()
            new_multi_summary = multi_root / "new-multi-summary.json"
            _, new_multi_sections = run_sections(binary, plot_args(
                    "--metric", "time_wall_clock", "--metric", "memory_peak_resident",
                    "--summary-json", new_multi_summary, summary_hyperfine_path
                ), 2)
            assert [section["metric"] for section in new_multi_sections] == list(multi_metrics)
            _, new_multi_doc = load_summary_json(new_multi_summary)
            assert len(new_multi_doc["files"]) == 2
            assert [item["metric"] for item in new_multi_doc["files"]] == list(multi_metrics)
            legacy_default = run_plot(legacy_binary, [str(summary_hyperfine_path)])
            current_default = run_plot(binary, [str(summary_hyperfine_path)])
            assert legacy_default.returncode == 0, legacy_default.stderr
            assert current_default.returncode == 0, current_default.stderr
            assert "Command 1: " + hyperfine_display[0] in legacy_default.stdout
            assert "  Mean: " in legacy_default.stdout
            assert "Command 1: " + hyperfine_display[0] not in current_default.stdout
            assert any(TABLE_HEADER_RE.match(line) for line in current_default.stdout.splitlines())
            assert "1: " + hyperfine_display[0] in current_default.stdout
            assert "  Mean: " not in current_default.stdout
            assert legacy_default.stderr == current_default.stderr == ""
            legacy_single_summary = multi_root / "legacy-single.json"
            current_single_summary = multi_root / "current-single.json"
            legacy_explicit = run_plot(
                legacy_binary,
                plot_args(
                    "--metric", "memory_peak_resident", "--summary-json", legacy_single_summary,
                    summary_hyperfine_path
                )
            )
            current_explicit = run_plot(
                binary,
                plot_args(
                    "--metric", "memory_peak_resident", "--summary-json", current_single_summary,
                    summary_hyperfine_path
                )
            )
            assert legacy_explicit.returncode == 0, legacy_explicit.stderr
            assert current_explicit.returncode == 0, current_explicit.stderr
            assert "Command 1: " + hyperfine_display[0] in legacy_explicit.stdout
            assert "  Mean: " in legacy_explicit.stdout
            assert "Command 1: " + hyperfine_display[0] not in current_explicit.stdout
            assert any(TABLE_HEADER_RE.match(line) for line in current_explicit.stdout.splitlines())
            assert "1: " + hyperfine_display[0] in current_explicit.stdout
            assert "  Mean: " not in current_explicit.stdout
            assert legacy_explicit.stderr == current_explicit.stderr == ""
            assert legacy_single_summary.read_bytes() == current_single_summary.read_bytes()
            print(
                "ok: fail-on-old-state legacy binary rejects repeated --metric "
                "while new binary succeeds and single-metric summary JSON bytes match"
            )
        else:
            print(
                "ok: fail-on-old-state comparison skipped (pass a previous "
                "binary path as the second argument to enable)"
            )

    print("passed: hyperfart-plot cli tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
